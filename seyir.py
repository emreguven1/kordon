"""Ölçüm geçmişi, alarm günlüğü ve dayanıklı kapasite tahmini.

Toplayıcının kilidi içinde çağrılır. Disk serileri dışında yalnızca
kalici["seyir"] kullanılır. Ağ, dosya erişimi ve ayrı zamanlayıcı yoktur.
Tüm zamanlar Unix saniyesi, boş alanlar GiB cinsindendir.
"""

from bisect import bisect_left
from collections import Counter
from functools import lru_cache
from statistics import median
from time import time


SAAT = 3600
GUN = 24 * SAAT
HAFTA = 7 * GUN
SUNUCU_SINIR = 16
DISK_SINIR = 8
OLAY_SINIR = 512
ORNEK_SN = 300


def _sayi(x, ust=1e12):
    return x if type(x) in (float, int) and 0 <= x <= ust else None


def _metin(x, uzunluk):
    return "".join(c for c in x[:uzunluk] if c.isprintable()) if isinstance(x, str) else ""


def _kayit(kalici, ts):
    s = kalici.setdefault("seyir", {})
    s.setdefault("baslangic", ts)
    return s


def rapor(kalici, sunucu, r, now):
    """Her 5 dakikalık dilimde yalnızca son gözlemi tut. Kayıp veriyi sıfır sayma."""
    ts = int(now)
    seriler = _kayit(kalici, ts).setdefault("gecmis", {})
    if sunucu not in seriler and len(seriler) >= SUNUCU_SINIR:
        return
    seri = seriler.setdefault(sunucu, [])
    if seri and ts < seri[-1]["ts"]:
        return
    kl = r.get("konteynerler")
    satir = {
        "ts": ts,
        "cpu_yuzde": _sayi(r.get("cpu_yuzde"), 100),
        "yuk1": _sayi(r.get("yuk1"), 10000),
        "cekirdek": _sayi(r.get("cekirdek"), 10000),
        "bellek_yuzde": _sayi(r.get("bellek_yuzde"), 100),
        "calisan": sum(c["durum"] == "running" for c in kl) if kl is not None else None,
        "toplam": len(kl) if kl is not None else None,
        "diskler": {
            d["yol"]: _sayi(d.get("bos_gb"))
            for d in (r.get("diskler") or [])[:DISK_SINIR]
            if d.get("yol") and _metin(d["yol"], 64) == d["yol"]
        },
    }
    if seri and ts // ORNEK_SN == seri[-1]["ts"] // ORNEK_SN:
        seri[-1] = satir
    else:
        seri.append(satir)
    seriler[sunucu] = [p for p in seri[-(GUN // ORNEK_SN + 1):] if ts - p["ts"] <= GUN]


def olay(kalici, anahtar, seviye, metin, tur, now):
    """Yalnız açılış ve kapanış geçişlerini kaydet. Kapanış, alarm silinmeden girilir."""
    if tur not in ("acildi", "kapandi") or seviye not in ("kritik", "onemli", "ozet"):
        return
    ts = int(now)
    s = _kayit(kalici, ts)
    liste = s.setdefault("olaylar", [])
    kod = _metin(anahtar, 256)
    sure = None
    if tur == "kapandi":
        ilk = _sayi(kalici.get("alarmlar", {}).get(anahtar, {}).get("ilk"))
        if ilk is None:
            son = next((o for o in reversed(liste) if o["anahtar"] == kod), None)
            if son and son["tur"] == "acildi":
                ilk = son["ts"]
        if ilk is not None and now >= ilk:
            sure = int(now - ilk)
    liste.append({"ts": ts, "anahtar": kod, "seviye": seviye, "tur": tur,
                  "metin": _metin(metin, 320), "sure_sn": sure})
    if len(liste) > OLAY_SINIR:
        # Sayaçlar, kapasite nedeniyle silinen son olaydan önceye uzanmasın.
        s["baslangic"] = max(s["baslangic"], liste[-OLAY_SINIR - 1]["ts"] + 1)
    s["olaylar"] = [o for o in liste[-OLAY_SINIR:] if ts - o["ts"] <= 90 * GUN]


def _hafta(s, olaylar, ts):
    acilan = [o for o in olaylar if o["tur"] == "acildi"]
    sureler = [o["sure_sn"] for o in olaylar if o["sure_sn"] is not None]
    sayac = Counter(o["anahtar"] for o in acilan)
    ilk = max(ts - HAFTA, min(ts, s.get("baslangic", ts)))
    return {
        "baslangic": ilk,
        "kismi": ilk > ts - HAFTA,
        "acilan": len(acilan),
        "kapanan": len(olaylar) - len(acilan),
        "kritik": sum(o["seviye"] == "kritik" for o in acilan),
        "medyan_sure_sn": median(sureler) if sureler else None,
        "en_sik": [{"anahtar": k, "adet": n} for k, n in sayac.most_common(3)],
    }


def _ornekler(gecmis, now):
    """Saatlik geçmişi sınırlı, sıralı ve tekrarsız bir haftalık pencereye indir."""
    if not isinstance(gecmis, (list, tuple)):
        return ()
    saatler = {}
    for x in gecmis[-384:]:  # toplayıcı en çok 15 günlük saatlik seri tutar
        if not isinstance(x, (list, tuple)) or len(x) != 2:
            continue
        ts, bos = _sayi(x[0]), _sayi(x[1])
        if ts is None or bos is None or not now - HAFTA <= ts <= now:
            continue
        saat = int(ts // SAAT)
        if saat not in saatler or ts >= saatler[saat][0]:
            saatler[saat] = (int(ts), bos)
    return tuple(sorted(saatler.values()))


@lru_cache(maxsize=32)
def _egim(seri):
    """Günlük tüketim hızının dayanıklı tahmini. Pozitif değer disk doluyor demek."""
    if len(seri) < 12 or seri[-1][0] - seri[0][0] < GUN:
        return None
    # Yeterli geçmişte gece yazılan geçici yedekleri, bir önceki günün
    # aynı saatine yakın ölçümle kıyasla. Gerçek örnek aralığını kullan.
    if seri[-1][0] - seri[0][0] >= 3 * GUN:
        farklar = []
        zamanlar = [x[0] for x in seri]
        for ts, bos in seri:
            hedef = ts - GUN
            j = bisect_left(zamanlar, hedef)
            yakin = min(seri[max(0, j - 1):j + 1], key=lambda x: abs(x[0] - hedef))
            if abs(yakin[0] - hedef) <= 35 * 60:
                farklar.append((yakin[1] - bos) * GUN / (ts - yakin[0]))
        if len(farklar) >= 24:
            return median(farklar)
    # Kısa veya kesintili seride Theil–Sen. En fazla 169 saat, 14.196 çift.
    # Tam ortadaki tek yazım çiftlerin yarısından fazlasını etkileyebilir.
    # Tüm hareketin çoğu tek aralıktaysa o aralığı aşan çiftleri dışla.
    # İki taraftaki gerçek büyüme hızları ve anlık boş alan korunur.
    adimlar = [abs(a - b) for (_, a), (_, b) in zip(seri, seri[1:])]
    buyuk = max(adimlar)
    parcalar = (seri,)
    if buyuk > sum(adimlar) / 2:
        sinir = adimlar.index(buyuk) + 1
        parcalar = (seri[:sinir], seri[sinir:])
    return median((a - b) * GUN / (t2 - t1)
                  for p in parcalar for i, (t1, a) in enumerate(p) for t2, b in p[i + 1:])


def _hiz(seri, now):
    if not seri or now - seri[-1][0] > 2 * SAAT:
        return None
    return _egim(seri)


def hiz(gecmis, now=None):
    """GiB/gün tüketim. Negatifse alan açılıyor, None ise ölçüm yetersiz."""
    now = time() if now is None else now
    deger = _hiz(_ornekler(gecmis, now), now)
    return round(deger, 3) if deger is not None else None


def tahmin(gecmis, now=None):
    """Dolmaya kalan tahmini gün. Anlık boş alan eşiği ayrıca denetlenmelidir."""
    now = time() if now is None else now
    seri = _ornekler(gecmis, now)
    tuketim = _hiz(seri, now)
    if tuketim is None or tuketim <= 0.05:
        return None
    # Tek bir son ölçümün (ör. geçici dosya) tahmini bozmasını önle.
    # Yakın ölçümleri son gözlem anına taşı, ortanca değeri kullan.
    son = seri[-1][0]
    kalan = median(b - tuketim * (son - t) / GUN for t, b in seri[-5:] if son - t < 6 * SAAT)
    return round(max(0, kalan) / tuketim, 1)


def ozet(kalici, now):
    """Grafikler kronolojik, son 100 alarm geçişi yeniden eskiye sıralıdır."""
    ts = int(now)
    s = kalici.get("seyir", {})
    gecmis = {}
    for ad, seri in s.get("gecmis", {}).items():
        gecmis[ad] = [x for x in seri if 0 <= ts - x["ts"] <= GUN]
    diskler, hizlar = {}, {}
    for ad, suruculer in kalici.get("disk_gecmis", {}).items():
        if len(diskler) >= SUNUCU_SINIR:
            break
        diskler[ad], hizlar[ad] = {}, {}
        for yol, gecen in suruculer.items():
            if len(diskler[ad]) >= DISK_SINIR:
                break
            if not yol or _metin(yol, 64) != yol:
                continue
            seri = _ornekler(gecen, ts)
            if seri:
                diskler[ad][yol] = [list(x) for x in seri]
                h = _hiz(seri, ts)
                hizlar[ad][yol] = round(h, 3) if h is not None else None
    olaylar = [o for o in reversed(s.get("olaylar", [])) if 0 <= ts - o["ts"] <= 90 * GUN]
    hafta = _hafta(s, [o for o in olaylar if ts - o["ts"] < HAFTA], ts)
    return {"gecmis": gecmis, "diskler": diskler, "hizlar": hizlar, "olaylar": olaylar[:100], "hafta": hafta}
