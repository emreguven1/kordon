"""Veri kalitesi: rapor ajanının gönderdiği kontrol sonuçlarını doğrular, özetler ve alarma çevirir.

Kontrolün kendisi (SQL sayımı, dosya taraması…) veriyi tutan sunucuda çalışır; toplayıcıya yalnız
sonuç gelir. Beklenen biçim:

  {"ts": 1765800000,
   "kontroller": [{"id": "siparis", "ad": "Sipariş aktarımı", "grup": "Aktarım", "is": "siparis-aktar",
                   "durum": "iyi", "metin": "12.482 satır · fark yok", "detay": "…"}],
   "takvim": {"ad": "Sipariş · günlük eşleşme", "kaynak_ad": "MySQL · kaynak", "hedef_ad": "PostgreSQL · ambar",
              "kaynak": 739600, "hedef": 739598, "gunler": [1, 1, 0, …]}}   # 41 gün, eskiden yeniye

durum: iyi | sorun | bekle | bilgi | yok.  gunler: 0 kayıt yok, 1 eşit, 2 hedefte eksik, 3 farklı, 4 yalnız hedefte.
"""
import os
import re
from datetime import date, datetime, timezone, timedelta

TR = timezone(timedelta(hours=3))
NODE = os.environ.get("KALITE_SUNUCU", "veri-01")
DURUMLAR = ("iyi", "sorun", "bekle", "bilgi", "yok")
KIMLIK = re.compile(r"[\w.-]{1,40}")
GUN_SAYISI = 41


def _metin(x, n):
    return "".join(c for c in x[:n] if c.isprintable()) if isinstance(x, str) else ""


def _gun_no(x):
    return x if type(x) is int and 1 <= x <= date.max.toordinal() else None


def gun(n):
    return date.fromordinal(n).strftime("%d.%m.%Y") if n else "kayıt yok"


def saat(t):
    return datetime.fromtimestamp(t, TR).strftime("%d.%m %H:%M")


def temizle(raw):
    """Gelen sonuçtan yalnız bilinen alanları alır; metinler kısaltılır, bilinmeyen durum atılır."""
    if not isinstance(raw, dict) or type(raw.get("ts")) is not int or not 0 < raw["ts"] < 10**10:
        return {}
    satirlar, gorulen = [], set()
    for k in (raw.get("kontroller") or [])[:40]:
        if not isinstance(k, dict) or not isinstance(k.get("id"), str) or not KIMLIK.fullmatch(k["id"]):
            continue
        if k["id"] in gorulen or k.get("durum") not in DURUMLAR:
            continue
        gorulen.add(k["id"])
        is_ad = k.get("is") if isinstance(k.get("is"), str) and KIMLIK.fullmatch(k["is"]) else ""
        satirlar.append({"id": k["id"], "ad": _metin(k.get("ad"), 60) or k["id"], "grup": _metin(k.get("grup"), 30),
                         "is": is_ad, "durum": k["durum"], "metin": _metin(k.get("metin"), 120),
                         "detay": _metin(k.get("detay"), 320)})
    takvim = None
    t = raw.get("takvim")
    if isinstance(t, dict):
        gunler = t.get("gunler")
        if isinstance(gunler, list) and len(gunler) == GUN_SAYISI and all(type(d) is int and 0 <= d <= 4 for d in gunler):
            takvim = {"ad": _metin(t.get("ad"), 60), "kaynak_ad": _metin(t.get("kaynak_ad"), 40),
                      "hedef_ad": _metin(t.get("hedef_ad"), 40), "kaynak": _gun_no(t.get("kaynak")),
                      "hedef": _gun_no(t.get("hedef")), "gunler": gunler}
    return {"ts": raw["ts"], "kontroller": satirlar, "takvim": takvim}


def degerlendir(raw, now, guncel=True):
    """guncel=False: son raporda kalite sonucu yoktu; elde kalan eski sonuç "bilinmiyor" olarak gösterilir."""
    m = temizle(raw)
    ts = m.get("ts")
    fresh = guncel and ts is not None and -90 <= now - ts <= 900
    rows = []
    for k in m.get("kontroller", []):
        row = dict(id=k["id"], ad=k["ad"], grup=k["grup"], is_ad=k["is"], durum=k["durum"], metin=k["metin"],
                   detay=k["detay"])
        if not fresh:
            row.update(durum="yok", metin="Güncel rapor yok", detay="Rapor ajanını ve son rapor zamanını kontrol edin.")
        rows.append(row)
    counts = {k: sum(x["durum"] == k for x in rows) for k in DURUMLAR}
    summary = " · ".join(f"{counts[k]} {label}" for k, label in (
        ("sorun", "sorun"), ("yok", "bilinmiyor"), ("bekle", "bekliyor"), ("iyi", "uygun"), ("bilgi", "plansız"))
        if counts[k]) or "kontrol yok"
    t = m.get("takvim") if fresh else None
    days = []
    if t:
        start = datetime.fromtimestamp(ts, TR).date().toordinal() - (GUN_SAYISI - 1)
        days = [[gun(start + i), v] for i, v in enumerate(t["gunler"])]
    return dict(ts=ts, guncel=fresh, sunucu=NODE, liste=rows, sayi=counts, ozet=summary, gunler=days,
                takvim_ad=t["ad"] if t else None, kaynak_ad=t["kaynak_ad"] if t else None,
                hedef_ad=t["hedef_ad"] if t else None,
                kaynak=gun(t["kaynak"]) if t else None, hedef=gun(t["hedef"]) if t else None)


def izle(state, raw, now):
    """Her kontrolün son iki ölçümünü sayar; alarm için aynı sonucun iki kez görülmesi gerekir.

    state: {"ts", "kayip", "son": son geçerli sonuç, "satir": {id: [durum, ardışık sayı]}}
    """
    m = temizle(raw)
    if m:
        if m["ts"] > state.get("son", {}).get("ts", 0):
            state["son"] = m
        q = degerlendir(m, now)
    else:
        q = degerlendir(state.get("son"), now, guncel=False)
    if not state.get("satir") and not q["guncel"]:
        return
    if q["guncel"] and q["ts"] <= state.get("ts", 0):
        return
    if q["guncel"]:
        state["ts"] = q["ts"]
    else:
        if now - state.get("kayip", 0) < 120:
            return
        state["kayip"] = now
    satir = state.setdefault("satir", {})
    for x in q["liste"]:
        status, n = satir.get(x["id"], [None, 0])
        satir[x["id"]] = [x["durum"], min(2, n + 1) if status == x["durum"] else 1]


def alarm(state, q, active, hold):
    """İki ayrı ölçüm. İş alarmı varsa aynı olayı ikinci defa bildirme."""
    satir = (state or {}).get("satir")
    if not satir:
        return
    missing = []
    for job in dict.fromkeys(x["is_ad"] or x["id"] for x in q["liste"]):
        key = "kalite:" + NODE + ":" + job
        faults = []
        for x in (x for x in q["liste"] if (x["is_ad"] or x["id"]) == job):
            confirmed = satir.get(x["id"]) == [x["durum"], 2]
            if x["durum"] == "yok" and confirmed:
                missing.append(x["ad"])
            if x["durum"] == "sorun" and confirmed:
                faults.append(x["ad"] + " · " + x["metin"])
            if x["durum"] not in ("iyi", "bilgi"):
                hold.add(key)
        if faults:
            job_key = "is:" + NODE + ":" + job
            active[key] = ("ozet" if job_key in active else "onemli", "Veri kalitesi · " + " / ".join(faults))
    key = "kalite:" + NODE + ":ölçüm"
    if missing:
        active[key] = ("onemli", "Kalite ölçümü eksik · " + ", ".join(missing))
    elif q["sayi"]["yok"]:
        hold.add(key)


def metin(q):
    s = ["🔎 Kordon · Veri kalitesi", q["ozet"]]
    if q["ts"]:
        s.append("Ölçüm · " + saat(q["ts"]) + " TSİ")
    if q["takvim_ad"]:
        fark = sum(v > 1 for _, v in q["gunler"])
        s.append("%s · %s" % (q["takvim_ad"], "%d gün farklı" % fark if fark else "%d gün eşit" % len(q["gunler"])))
    s.append("")
    for x in q["liste"]:
        s.append({"iyi": "✅", "sorun": "⚠️", "bekle": "⏳", "bilgi": "◌", "yok": "❔"}[x["durum"]]
                 + " " + x["ad"] + " · " + x["metin"])
    return "\n".join(s)
