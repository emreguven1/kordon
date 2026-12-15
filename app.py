#!/usr/bin/env python3
"""Kordon toplayıcısı — izleme verisini tek yerde toplar, kuralları değerlendirir, alarm yollar.

Yalnız Python standart kitaplığı (dış paket yok). Özel ağda (VPN / tailnet) dinlemesi için tasarlandı.

Kaynaklar:
  - GitHub repoları: AYAR/repolar.json + GIZLI/github_token_* (salt-okur, yalnız Metadata izni yeter)
  - Uptime Kuma: KUMA_URL/metrics, GIZLI/kuma_api_key ile
  - Sunucu raporları: sunucular POST /api/rapor ile kendileri gönderir (itme; toplayıcı hiçbir sunucuya
    bağlanmaz). Her sunucunun ayrı jetonu GIZLI/sunucu_jetonlari.json'da.
Kurallar: AYAR/kurallar.json (önemli işler, bilinen hatalar, disk eşikleri, sessiz saatler).
Alarm: GIZLI/telegram_token (yalnız gönderen bot) + TELEGRAM_CHAT_ID. Jeton yoksa "kuru": yalnız kayda yazar.
Kalıcı durum: VERI/sunucular.json, VERI/kalici.json.

Uçlar (POST /api/rapor hariç hepsi salt-okur):
  GET /saglik  /api/panel  /api/ozet  /api/repolar  /api/sunucular  /api/siteler  /api/alarmlar
  GET /api/metin/<komut>  (sohbet botları için hazır metin: durum, alarmlar, kalite, nobet, olaylar, hafta …)
  GET /  (özet sayfası)  /repolar
"""
import base64
import fnmatch
import hmac
import seyir
import kalite
from pathlib import Path
from copy import deepcopy
import math
import json
import os
import re
import threading
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

AYAR = os.environ.get("AYAR", "/ayar")
GIZLI = os.environ.get("GIZLI", "/gizli")
VERI = os.environ.get("VERI", "/veri")
DINLE = os.environ.get("DINLE", "0.0.0.0")
PORT = int(os.environ.get("PORT", "8080"))
KUMA_URL = os.environ.get("KUMA_URL", "http://uptime-kuma:3001").rstrip("/")
ARALIK_REPO = int(os.environ.get("ARALIK_REPO", "900"))
ARALIK_KUMA = int(os.environ.get("ARALIK_KUMA", "60"))
ARALIK_ALARM = int(os.environ.get("ARALIK_ALARM", "60"))
SUNUCU_BAYAT_SN = int(os.environ.get("SUNUCU_BAYAT_SN", "900"))
TELEGRAM_CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID", "").strip()
RAPOR_SINIR = 128 * 1024
TR = timezone(timedelta(hours=3))

kilit = threading.RLock()
durum = {
    "repolar": {"guncelleme": None, "hata": None, "liste": []},
    "siteler": {"guncelleme": None, "hata": None, "liste": []},
    "sunucular": {},
}
# Kalıcı durum (yeniden başlatmada korunur)
kalici = {
    "kalite_iz": {},
    "seyir": {}, "site_seri": {}, "son_teslim": None, "bekleyen": [],
    "son_basari": {},          # sunucu -> servis -> unix
    "disk_gecmis": {},         # sunucu -> yol -> [[unix, bos_gb], ...] saatlik
    "konteyner_beklenen": {},  # sunucu -> [ad, ...] (ilk raporda öğrenilir)
    "alarmlar": {},            # anahtar -> kayıt
    "olaylar": [],             # tek seferlik haberler (yeniden başlama vb.)
    "site_dusus": {},          # site -> art arda düşük okuma sayısı
    "gece_duzelen": [],        # sessiz saatte düzelen önemli alarmlar (sabah özetine)
    "son_ozet_gun": None,
    "giden": [],               # son gönderilen mesajlar (kısa kayıt)
    "aday": {},                # onay süresini bekleyen alarm koşulları: anahtar -> ilk görülme
}

VARSAYILAN_KURAL = {
    "disk_alt_gb": {},
    "disk_varsayilan_alt_gb": 20,
    "disk_kritik_gb": 5,
    "disk_dolma_gun": 7,
    "onemli_isler": {},
    "yedek_isler": {},
    "bilinen_hatalar": [],
    "kalinti_gun": 3,
    "konteyner_haric": ["buildx_buildkit*"],
    "konteyner_beklenen": {},
    "sertifika_gun": 14,
    "site_ardisik": 2,
    "sessiz_saat": [23, 8],
    "kritik_tekrar_saat": 6,
    "gunluk_ozet_saat": 9,
    # Alarm türü -> dakika. Koşul bu kadar sürmeden alarm açılmaz (kritik hariç). Boş: hemen.
    "onay_dk": {},
    # sunucu -> birim -> {"kodlar": [çıkış], "sinir_saat": N, "not": "..."}: bu çıkış kodları hata değil,
    # "henüz hazır değil, sonra yine dene" demektir. Son başarı N saati aşarsa özet alarmı açılır.
    "bekleme_cikis": {},
}


def simdi():
    return datetime.now(timezone.utc)


def iso(t=None):
    return (t or simdi()).strftime("%Y-%m-%dT%H:%M:%SZ")


def gun_once(iso_str):
    if not iso_str:
        return None
    try:
        t = datetime.strptime(iso_str[:19], "%Y-%m-%dT%H:%M:%S").replace(tzinfo=timezone.utc)
    except ValueError:
        return None
    return max(0, int((simdi() - t).total_seconds() // 86400))


def insan_sure(gun):
    if gun is None:
        return "?"
    if gun == 0:
        return "bugün"
    if gun == 1:
        return "dün"
    if gun < 31:
        return "%d gün önce" % gun
    return "%d ay önce" % (gun // 30)


def once(ts):
    """unix zaman → '5 dk önce' / '3 saat önce' / '2 gün önce'."""
    if not ts:
        return "?"
    sn = int(time.time() - ts)
    if sn < 90:
        return "az önce"
    if sn < 5400:
        return "%d dk önce" % (sn // 60)
    if sn < 172800:
        return "%d saat önce" % (sn // 3600)
    return "%d gün önce" % (sn // 86400)


def tr_saat(ts):
    return datetime.fromtimestamp(ts, TR).strftime("%d.%m %H:%M") if ts else "?"


def gizli_oku(ad):
    try:
        with open(os.path.join(GIZLI, ad), encoding="utf-8") as f:
            return f.read().strip()
    except OSError:
        return None


def json_oku(yol, varsayilan):
    try:
        with open(yol, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return varsayilan


def json_yaz(ad, veri):
    os.makedirs(VERI, exist_ok=True)
    gecici = os.path.join(VERI, "%s.%d.tmp" % (ad, threading.get_ident()))
    with open(gecici, "w", encoding="utf-8") as f:
        json.dump(veri, f, ensure_ascii=False)
    os.replace(gecici, os.path.join(VERI, ad))


def kurallar():
    k = dict(VARSAYILAN_KURAL)
    k.update(json_oku(os.path.join(AYAR, "kurallar.json"), {}))
    return k


def birim(ad):
    return ad[:-8] if ad.endswith(".service") else ad


# ---------------------------------------------------------------- GitHub
def github_tokenlari():
    try:
        adlar = sorted(a for a in os.listdir(GIZLI) if a.startswith("github_token"))
    except OSError:
        return []
    return [t for t in (gizli_oku(a) for a in adlar) if t]


def github_get(yol, token):
    rq = urllib.request.Request("https://api.github.com" + yol, headers={
        "Accept": "application/vnd.github+json", "Authorization": "Bearer " + token,
        "X-GitHub-Api-Version": "2022-11-28", "User-Agent": "kordon"})
    with urllib.request.urlopen(rq, timeout=20) as r:
        return json.load(r)


def yerel_ozet(now):
    """Yalnız yerel görevden gelen sınırlı metaveri. 7 gün sonra eski kopyayı kullanma."""
    doc = json_oku(os.path.join(AYAR, "github-ozet.json"), {})
    if not isinstance(doc, dict) or type(doc.get("ts")) is not int:
        return {}, None
    ts = doc["ts"]
    if not -90 <= now - ts <= 604800 or not isinstance(doc.get("liste"), dict):
        return {}, None
    return doc["liste"], ts


def repo_detay(row):
    if not isinstance(row, dict):
        return None
    for field in ("push", "commit"):
        t = row.get(field)
        if t is not None and (not isinstance(t, str) or len(t) != 20 or not t.endswith("Z") or gun_once(t) is None):
            return None
    pr = row.get("pr")
    if type(pr) is not int or not 0 <= pr <= 1000000:
        return None
    status = row.get("kontrol")
    return dict(son_commit=row.get("commit"), acik_pr=pr,
                kontrol=status if status in ("SUCCESS","FAILURE","ERROR","EXPECTED","PENDING") else None)


def repolari_guncelle():
    tanim = json_oku(os.path.join(AYAR, "repolar.json"), [])
    tokenlar = github_tokenlari()
    yerel, ts = yerel_ozet(time.time())
    liste, hatalar = [], []
    for r in tanim:
        ad = r.get("repo", "")
        kayit = {"repo": ad, "kisa_ad": ad.split("/")[-1], "amac": r.get("amac", ""), "sahip": r.get("sahip", ""),
                 "son_hareket": None, "gun_once": None, "ne_zaman": "?", "dil": None, "arsiv": False,
                 "aciklama": None, "url": "https://github.com/" + ad, "erisim": False}
        detay = repo_detay(yerel.get(ad))
        if detay:
            kayit.update(detay, ozet_ts=ts)
        for t in ([] if detay and time.time() - ts <= 2700 else tokenlar):
            try:
                d = github_get("/repos/" + ad, t)
            except urllib.error.HTTPError as e:
                if e.code in (401, 403, 404):
                    continue
                hatalar.append("%s: HTTP %s" % (ad, e.code))
                break
            except Exception as e:  # ağ hatası
                hatalar.append("%s: %s" % (ad, type(e).__name__))
                break
            g = gun_once(d.get("pushed_at"))
            kayit.update(son_hareket=d.get("pushed_at"), gun_once=g, ne_zaman=insan_sure(g), dil=d.get("language"),
                         arsiv=bool(d.get("archived")), aciklama=d.get("description"), erisim=True)
            break
        if not kayit["erisim"] and detay:
            row = yerel[ad]
            g = gun_once(row.get("push"))
            kayit.update(son_hareket=row.get("push"), gun_once=g, ne_zaman=insan_sure(g),
                         dil=kisa(row.get("dil"), 40), arsiv=row.get("arsiv") is True,
                         erisim=True, kaynak="yerel", olcum_ts=ts)
        elif kayit["erisim"]:
            kayit.update(kaynak="sunucu", olcum_ts=int(time.time()))
        liste.append(kayit)
    liste.sort(key=lambda k: k["son_hareket"] or "", reverse=True)
    erisimsiz = [k["repo"] for k in liste if not k["erisim"]]
    if not tokenlar and erisimsiz:
        hatalar.insert(0, "GitHub jetonu yok")
    elif erisimsiz:
        hatalar.append("erişilemeyen: " + ", ".join(erisimsiz))
    with kilit:
        durum["repolar"] = {"guncelleme": iso(), "hata": "; ".join(hatalar) or None, "liste": liste,
                            "erisimsiz": len(erisimsiz), "yerel_ts": ts}


# ---------------------------------------------------------------- Uptime Kuma
ETIKET = re.compile(r'(\w+)="((?:[^"\\]|\\.)*)"')
DURUM_ADI = {0: "düştü", 1: "ayakta", 2: "bekliyor", 3: "bakımda"}


def siteleri_guncelle():
    anahtar = gizli_oku("kuma_api_key")
    if not anahtar:
        with kilit:
            durum["siteler"] = {"guncelleme": iso(), "hata": "Uptime Kuma API anahtarı yok", "liste": []}
        return
    rq = urllib.request.Request(KUMA_URL + "/metrics", headers={
        "Authorization": "Basic " + base64.b64encode((":" + anahtar).encode()).decode()})
    try:
        with urllib.request.urlopen(rq, timeout=15) as r:
            metin = r.read().decode("utf-8", "replace")
    except Exception as e:
        with kilit:
            durum["siteler"]["hata"] = "Uptime Kuma okunamadı: %s" % type(e).__name__
        return
    mon = {}
    for satir in metin.splitlines():
        if not satir.startswith("monitor_"):
            continue
        try:
            sol, deger = satir.rsplit(" ", 1)
            metrik, etiketler = sol.split("{", 1)
            e = dict(ETIKET.findall(etiketler))
            v = float(deger)
        except ValueError:
            continue
        ad = e.get("monitor_name")
        if not ad:
            continue
        m = mon.setdefault(ad, {"ad": ad, "tur": e.get("monitor_type"), "durum": None, "durum_adi": "?",
                                "yanit_ms": None, "sertifika_gun": None})
        if not math.isfinite(v):
            continue
        if metrik == "monitor_status":
            m["durum"] = int(v)
            m["durum_adi"] = DURUM_ADI.get(int(v), "?")
        elif metrik == "monitor_response_time":
            m["yanit_ms"] = int(v)
        elif metrik == "monitor_cert_days_remaining":
            m["sertifika_gun"] = int(v)
    for m in mon.values():
        m["kaynak"] = "Uptime Kuma"
    liste = sorted(mon.values(), key=lambda m: (m["durum"] == 1, m["ad"]))
    with kilit:
        durum["siteler"] = {"guncelleme": iso(), "hata": None, "liste": liste}
        site_kaydet(liste)
        dus = kalici["site_dusus"]
        for m in liste:
            dus[m["ad"]] = dus.get(m["ad"], 0) + 1 if m["durum"] == 0 else 0
        for ad in list(dus):
            if ad not in mon:
                del dus[ad]


# ---------------------------------------------------------------- Sunucu raporları (itme)
def sayi(x, alt=0.0, ust=1e12):
    if isinstance(x, bool) or not isinstance(x, (int, float)):
        return None
    return x if alt <= x <= ust else None


def kisa(x, n=64):
    return x[:n] if isinstance(x, str) else None


SERVIS_ADI = re.compile(r"[\w@.:\\-]{1,160}")
KONTEYNER_ADI = re.compile(r"[\w.-]{1,128}")


def ad_mi(x, desen=SERVIS_ADI):
    return isinstance(x, str) and desen.fullmatch(x) is not None


def rapor_temizle(g):
    """Gelen rapordan yalnız bilinen alanları alır; serbest metin kısa tutulur."""
    diskler = []
    for d in (g.get("diskler") or [])[:8]:
        if isinstance(d, dict):
            diskler.append({"yol": kisa(d.get("yol"), 64), "yuzde": sayi(d.get("yuzde"), 0, 100),
                            "bos_gb": sayi(d.get("bos_gb"), 0)})
    servisler = []
    if isinstance(g.get("servisler"), list):
        for s in g["servisler"][:100]:
            if isinstance(s, dict) and ad_mi(s.get("ad")):
                servisler.append({"ad": s["ad"], "tetikli": bool(s.get("tetikli")), "zaman": sayi(s.get("zaman"))})
    else:  # eski sürüm rapor
        for a in (g.get("hatali_servis_adlari") or [])[:100]:
            if ad_mi(a):
                servisler.append({"ad": a, "tetikli": None, "zaman": None})
    isler = None
    if isinstance(g.get("isler"), list):
        isler = []
        for i in g["isler"][:150]:
            if isinstance(i, dict) and ad_mi(i.get("servis")):
                isler.append({"zamanlayici": i.get("zamanlayici") if ad_mi(i.get("zamanlayici")) else "",
                              "zamanlayici_durum": kisa(i.get("zamanlayici_durum"), 24) or "",
                              "servis": i["servis"], "son_tetik": sayi(i.get("son_tetik")),
                              "sonraki": sayi(i.get("sonraki")), "sonuc": kisa(i.get("sonuc"), 32) or "",
                              "durum": kisa(i.get("durum"), 24) or "", "son_bitis": sayi(i.get("son_bitis")),
                              "degisim": sayi(i.get("degisim")),
                              "cikis": sayi(i.get("cikis"), -1e6, 1e6)})
    konteynerler = None
    if isinstance(g.get("konteynerler"), list):
        konteynerler = []
        for k in g["konteynerler"][:200]:
            if isinstance(k, dict) and ad_mi(k.get("ad"), KONTEYNER_ADI):
                konteynerler.append({"ad": k["ad"], "durum": kisa(k.get("durum"), 16) or "",
                                     "saglik": kisa(k.get("saglik"), 16) or "", "yeniden": sayi(k.get("yeniden")),
                                     "cikis": sayi(k.get("cikis")), "oom": k.get("oom") is True,
                                     "politika": kisa(k.get("politika"), 20), "izle": k.get("izle") if k.get("izle") in ("true","false") else None})
    return {"cpu_yuzde": sayi(g.get("cpu_yuzde"), 0, 100), "diskler": diskler, "yuk1": sayi(g.get("yuk1"), 0, 1e4), "cekirdek": sayi(g.get("cekirdek"), 0, 1e4),
            "bellek_yuzde": sayi(g.get("bellek_yuzde"), 0, 100), "calisma_gun": sayi(g.get("calisma_gun"), 0, 1e5),
            "hatali_servis": len(servisler), "hatali_servis_adlari": [s["ad"] for s in servisler],
            "servisler": servisler, "isler": isler, "konteynerler": konteynerler,
            "kalite": kalite.temizle(g.get("kalite"))}


def rapor_isle(sunucu, r):
    """Rapor geldiğinde kalıcı durumu günceller: son başarılar, disk geçmişi, konteyner tabanı, olaylar."""
    k = kurallar()
    now = time.time()
    with kilit:
        seyir.rapor(kalici, sunucu, r, now)
        if sunucu == kalite.NODE:
            kalite.izle(kalici.setdefault("kalite_iz", {}), r.get("kalite"), now)
        eski = durum["sunucular"].get(sunucu)
        if eski and eski.get("calisma_gun") is not None and r.get("calisma_gun") is not None \
                and r["calisma_gun"] + 0.01 < eski["calisma_gun"]:
            kalici["olaylar"].append({"ts": now, "seviye": "onemli",
                                      "metin": "%s yeniden başladı (önceki açık kalma %.1f gün)"
                                               % (sunucu, eski["calisma_gun"])})
        sb = kalici["son_basari"].setdefault(sunucu, {})
        for i in r.get("isler") or []:
            if i["sonuc"] == "success" and i["durum"] == "inactive" and i["son_bitis"]:
                sb[i["servis"]] = max(sb.get(i["servis"], 0), i["son_bitis"])
        dg = kalici["disk_gecmis"].setdefault(sunucu, {})
        for d in r.get("diskler") or []:
            if d.get("bos_gb") is None or not d.get("yol"):
                continue
            if len(dg) >= 16 and d["yol"] not in dg:
                continue
            seri = dg.setdefault(d["yol"], [])
            if not seri or now - seri[-1][0] >= 3600:
                seri.append([int(now), d["bos_gb"]])
            dg[d["yol"]] = [x for x in seri if now - x[0] <= 15 * 86400]
        if r.get("konteynerler") is not None and sunucu not in kalici["konteyner_beklenen"]:
            kalici["konteyner_beklenen"][sunucu] = sorted(
                c["ad"] for c in r["konteynerler"] if c["durum"] == "running"
                and not any(fnmatch.fnmatch(c["ad"], d) for d in k["konteyner_haric"]))
        durum["sunucular"][sunucu] = r


yazma_kilidi = threading.Lock()


def kalici_kaydet():
    with yazma_kilidi:
        _kaydet()


def _kaydet():
    with kilit:
        veri = json.loads(json.dumps(kalici))
        sn = dict(durum["sunucular"])
    json_yaz("kalici.json", veri)
    json_yaz("sunucular.json", sn)


# ---------------------------------------------------------------- Değerlendirme
def disk_tahmini(sunucu, yol):
    return seyir.tahmin(kalici["disk_gecmis"].get(sunucu, {}).get(yol, []))


def servis_sinifi(sunucu, s, k):
    ad = birim(s["ad"])
    if ad in k["onemli_isler"].get(sunucu, {}):
        return "önemli"
    if ad in k["yedek_isler"].get(sunucu, {}):
        return "yedek"
    for b in k["bilinen_hatalar"]:
        if fnmatch.fnmatch(sunucu, b.get("sunucu", "*")) and fnmatch.fnmatch(ad, b.get("desen", "")):
            return "bilinen"
    if s.get("tetikli") is False and s.get("zaman") and time.time() - s["zaman"] > k["kalinti_gun"] * 86400:
        return "kalıntı"
    return "yeni"


def is_durumu(sunucu, ad, r, k):
    """İzlenen bir işin durumu: (iyi_mi, metin, son_basari)."""
    isler = r.get("isler")
    son = kalici["son_basari"].get(sunucu, {}).get(ad + ".service")
    if isler is None:
        return None, "rapor bekleniyor", son
    i = next((x for x in isler if x["servis"] == ad + ".service"), None) or \
        next((x for x in isler if x["zamanlayici"] == ad + ".timer"), None)
    if i and i["servis"] != ad + ".service":
        son = kalici["son_basari"].get(sunucu, {}).get(i["servis"])
    if not i:
        return False, "zamanlayıcısı yok", son
    if i["zamanlayici_durum"] not in ("active", ""):
        return False, "zamanlayıcı kapalı (%s)" % i["zamanlayici_durum"], son
    if i["durum"] in ("activating", "active", "reloading", "deactivating"):
        # Çalışırken systemd sonucu sıfırlar; sonuç belli olana dek "bilinmiyor" (None) say ki
        # açık alarm yanlışlıkla "düzeldi" sayılmasın (alarm_turu bunları tutar).
        return None, "şu an çalışıyor", son
    if i["durum"] == "failed" or i["sonuc"] not in ("success", ""):
        if i["sonuc"] == "exit-code" and i["cikis"]:
            neden = "çıkış %s" % i["cikis"]
        elif i["sonuc"] == "exit-code":
            neden = "ön kontrolde durdu, asıl iş başlamadı"
        else:
            neden = i["sonuc"] or "hata"
        return False, "başarısız (%s, %s)" % (neden, once(i["son_bitis"] or i.get("degisim"))), son
    if not i["sonuc"]:
        return None, "sonuç alınamadı", son
    aralik = (i["sonraki"] - i["son_tetik"]) if i["sonraki"] and i["son_tetik"] else 86400
    sinir = 1.5 * max(aralik, 3600) + 3600
    if son and time.time() - son > sinir:
        return False, "gecikti (son başarı %s)" % once(son), son
    if not son:
        return None, "başarı kaydı yok", son
    return True, "tamam (%s)" % once(son), son


def sunucu_ozeti(ad, r, k=None):
    k = k or kurallar()
    yas = int(time.time() - r.get("alinma_ts", 0))
    sorun, dikkat = [], []
    if yas > SUNUCU_BAYAT_SN:
        sorun.append("%d dakikadır rapor yok" % (yas // 60))
    diskler = []
    for d in r.get("diskler", []):
        alt = k["disk_alt_gb"].get("%s:%s" % (ad, d.get("yol")), k["disk_varsayilan_alt_gb"])
        tahmin = disk_tahmini(ad, d.get("yol"))
        d2 = dict(d, alt_gb=alt, dolma_gun=tahmin)
        diskler.append(d2)
        if d.get("bos_gb") is not None and d["bos_gb"] < alt:
            sorun.append("%s %s GiB boş (eşik %s)" % (d["yol"], d["bos_gb"], alt))
        elif tahmin is not None and tahmin < k["disk_dolma_gun"]:
            dikkat.append("%s ~%s günde dolar" % (d["yol"], tahmin))
    gruplar = {"önemli": [], "yedek": [], "yeni": [], "bekliyor": [], "bilinen": [], "kalıntı": []}
    zamanlayicili = {i["servis"]: i for i in r.get("isler") or []}
    bekleme = k["bekleme_cikis"].get(ad, {})
    bekleyenler = []
    for s in r.get("servisler") or []:
        sinif = servis_sinifi(ad, s, k)
        b, i = bekleme.get(birim(s["ad"])), zamanlayicili.get(s["ad"])
        if sinif == "yeni" and b and i and i.get("cikis") in b.get("kodlar", []):
            sinif = "bekliyor"
            son = kalici["son_basari"].get(ad, {}).get(s["ad"])
            bekleyenler.append({"ad": birim(s["ad"]), "son_basari": son, "cikis": i["cikis"],
                                "not": b.get("not", ""), "sinir_saat": b.get("sinir_saat", 36)})
        gruplar[sinif].append(birim(s["ad"]))
    isler = []
    for grup in ("onemli_isler", "yedek_isler"):
        for is_ad, bilgi in k[grup].get(ad, {}).items():
            iyi, metin, son = is_durumu(ad, is_ad, r, k)
            timer = next((t for t in r.get("isler") or [] if t["servis"] == is_ad + ".service"
                          or t["zamanlayici"] == is_ad + ".timer"), {})
            if yas > SUNUCU_BAYAT_SN:
                iyi, metin = None, "rapor eski"
            isler.append({"ad": is_ad, "sonraki": timer.get("sonraki"), "cikis": timer.get("cikis"), "tur": "önemli" if grup == "onemli_isler" else "yedek",
                          "sahip": (bilgi or {}).get("sahip", ""), "alarm": (bilgi or {}).get("alarm", True)
                          if grup == "onemli_isler" else False, "iyi": iyi, "metin": metin, "son_basari": son})
    kotu_onemli = [i for i in isler if i["tur"] == "önemli" and i["iyi"] is False]
    kotu_yedek = [i for i in isler if i["tur"] == "yedek" and i["iyi"] is False]
    if kotu_onemli:
        sorun.append("%d önemli iş sorunlu" % len(kotu_onemli))
    if kotu_yedek:
        dikkat.append("%d yedek işi sorunlu" % len(kotu_yedek))
    if gruplar["yeni"]:
        dikkat.append("%d yeni hatalı servis" % len(gruplar["yeni"]))
    konteyner = {"beklenen": 0, "eksik": [], "sagliksiz": [], "toplam": None, "calisan": None}
    kl = r.get("konteynerler")
    if kl is not None:
        beklenen = k["konteyner_beklenen"].get(ad) or kalici["konteyner_beklenen"].get(ad, [])
        # Mevcut tabanı koru. Tek seferlik işleri otomatik olarak izlemeye alma.
        beklenen = set(beklenen)
        for c in kl:
            if c.get("izle") == "false":
                beklenen.discard(c["ad"])
            elif c.get("izle") == "true":
                beklenen.add(c["ad"])
        konteyner["izlenen"] = sorted(beklenen)
        calisan = {c["ad"]: c for c in kl if c["durum"] == "running"}
        konteyner.update(beklenen=len(beklenen), toplam=len(kl), calisan=len(calisan),
                         eksik=[b for b in beklenen if b not in calisan],
                         sagliksiz=[c["ad"] for c in calisan.values() if c["saglik"] == "unhealthy"])
        if konteyner["eksik"]:
            sorun.append("%d konteyner durmuş" % len(konteyner["eksik"]))
        if konteyner["sagliksiz"]:
            sorun.append("%d konteyner sağlıksız" % len(konteyner["sagliksiz"]))
    yuzdeler = [d["yuzde"] for d in diskler if d.get("yuzde") is not None]
    uyarilar = sorun + dikkat
    durum_ = "sorun" if sorun else ("dikkat" if dikkat else "iyi")
    return dict(r, ad=ad, yas_sn=yas, bayat=yas > SUNUCU_BAYAT_SN, diskler=diskler,
                disk_en_dolu=max(yuzdeler) if yuzdeler else None, servis_gruplari=gruplar, izlenen_isler=isler,
                bekleyen_isler=bekleyenler,
                konteyner=konteyner, durum=durum_, uyarilar=uyarilar,
                etiket=("; ".join(uyarilar) if uyarilar else
                        "disk %%%s · yük %s" % (max(yuzdeler) if yuzdeler else "?", r.get("yuk1"))))


def tum_sunucular():
    k = kurallar()
    with kilit:
        return {a: sunucu_ozeti(a, r, k) for a, r in sorted(durum["sunucular"].items())}


SURUYOR = set()  # sonucu henüz belli olmayan anahtarlar (iş çalışıyor / sunucu bayat): açık alarmı kapatma

DUZELME = {"is": "işi yeniden başarılı", "disk": "diskinde yer açıldı", "dolma": "diski artık hızla dolmuyor",
           "sessiz": "yeniden rapor veriyor", "site": "sitesi yeniden ayakta", "sertifika": "sertifikası yenilendi",
           "konteyner": "konteyneri yeniden çalışıyor", "saglik": "konteyneri yeniden sağlıklı",
           "servis": "artık hatalı değil", "kalite": "veri kontrolü normale döndü"}


def kalite_ozeti():
    with kilit:
        son = durum["sunucular"].get(kalite.NODE, {}).get("kalite")
        return kalite.degerlendir(son or kalici.get("kalite_iz", {}).get("son"), time.time(), guncel=bool(son))


def duzelme_metni(anahtar):
    tur, _, geri = anahtar.partition(":")
    return "%s %s" % (geri.replace(":", " · "), DUZELME.get(tur, "düzeldi"))


def beklenen_sunucular():
    """Önceki raporlardan bilinen düğümler, son anlık görüntü kaybolsa da kayıtlıdır."""
    with kilit:
        return sorted(set(kalici["disk_gecmis"]) | set(kalici["son_basari"]) | set(durum["sunucular"]))


def kosullar():
    """Şu an süren alarm koşulları: anahtar -> {seviye, metin}. Seviye: kritik | onemli | ozet."""
    k = kurallar()
    sn = tum_sunucular()
    c = {}
    SURUYOR.clear()
    for ad in set(beklenen_sunucular()) - sn.keys():
        SURUYOR.update(a for a in kalici["alarmlar"] if a.split(":")[1:2] == [ad])
    for ad, s in sn.items():
        if s["bayat"]:
            SURUYOR.update(a for a in list(kalici["alarmlar"]) if a.split(":")[1:2] == [ad])  # eski veriyle düzeldi deme
            c["sessiz:" + ad] = ("kritik", "%s: %d dakikadır rapor gelmiyor (sunucu ya da ağ düşmüş olabilir)"
                                 % (ad, s["yas_sn"] // 60))
            continue  # eski veriyle başka alarm üretme
        yollar = {d["yol"] for d in s["diskler"] if d.get("bos_gb") is not None}
        for anahtar in kalici["alarmlar"]:
            if anahtar.startswith(("disk:"+ad+":", "dolma:"+ad+":")) and anahtar.split(":", 2)[2] not in yollar:
                SURUYOR.add(anahtar)
        for d in s["diskler"]:
            if d.get("bos_gb") is not None and d["bos_gb"] < d["alt_gb"]:
                sev = "kritik" if d["bos_gb"] < k["disk_kritik_gb"] else "onemli"
                c["disk:%s:%s" % (ad, d["yol"])] = (sev, "%s %s diski: %s GiB boş kaldı (%%%s dolu)"
                                                    % (ad, d["yol"], d["bos_gb"], round(d["yuzde"])))
            elif d.get("dolma_gun") is not None and d["dolma_gun"] < k["disk_dolma_gun"]:
                c["dolma:%s:%s" % (ad, d["yol"])] = ("onemli", "%s %s diski bu hızla ~%s günde dolar (%s GiB boş)"
                                                     % (ad, d["yol"], d["dolma_gun"], d["bos_gb"]))
        for i in s["izlenen_isler"]:
            if i["iyi"] is None:
                SURUYOR.add("is:%s:%s" % (ad, i["ad"]))
            if i["iyi"] is False:
                sev = "onemli" if i["tur"] == "önemli" and i["alarm"] else "ozet"
                c["is:%s:%s" % (ad, i["ad"])] = (sev, "%s · %s %s" % (ad, i["ad"], i["metin"]))
        for x in s["servis_gruplari"]["yeni"]:
            c["servis:%s:%s" % (ad, x)] = ("ozet", "%s · %s hatalı" % (ad, x))
        for i in s.get("isler") or []:
            if i.get("durum") in ("activating", "active", "reloading", "deactivating"):
                for tur in ("servis", "is"):  # yeniden denerken alarm kapanıp açılmasın
                    SURUYOR.add("%s:%s:%s" % (tur, ad, birim(i["servis"])))
        for b in s["bekleyen_isler"]:
            if b["son_basari"] and time.time() - b["son_basari"] > b["sinir_saat"] * 3600:
                c["is:%s:%s" % (ad, b["ad"])] = ("ozet", "%s · %s %d saattir tamamlanamadı (son başarı %s%s)" % (
                    ad, b["ad"], (time.time() - b["son_basari"]) // 3600, once(b["son_basari"]),
                    ", " + b["not"] if b["not"] else ""))
        if s.get("konteynerler") is None:
            SURUYOR.update(a for a in kalici["alarmlar"] if a.startswith(("konteyner:"+ad+":","saglik:"+ad+":")))
        for x in s["konteyner"]["eksik"]:
            c["konteyner:%s:%s" % (ad, x)] = ("onemli", "%s · %s konteyneri çalışmıyor" % (ad, x))
        for x in s["konteyner"]["sagliksiz"]:
            c["saglik:%s:%s" % (ad, x)] = ("onemli", "%s · %s konteyneri sağlıksız" % (ad, x))
    with kilit:
        if kalite.NODE in sn and not sn[kalite.NODE]["bayat"]:
            kalite.alarm(kalici.get("kalite_iz"), kalite_ozeti(), c, SURUYOR)
        st = durum["siteler"]
        dus = dict(kalici["site_dusus"])
    for key in kalici["alarmlar"]:
        kind, _, name = key.partition(":")
        if kind in ("site", "sertifika"):
            item = next((m for m in st["liste"] if m["ad"] == name), None)
            if (st["hata"] or not item or (kind == "site" and item["durum"] != 1)
                    or (kind == "sertifika" and item["sertifika_gun"] is None)):
                SURUYOR.add(key)
    if st["hata"]:
        return c
    for m in st["liste"]:
        if dus.get(m["ad"], 0) >= k["site_ardisik"]:
            c["site:" + m["ad"]] = ("kritik", "%s sitesi düştü" % m["ad"])
        g = m.get("sertifika_gun")
        if g is not None and 0 <= g < k["sertifika_gun"]:
            c["sertifika:" + m["ad"]] = ("onemli" if g < 5 else "ozet", "%s sertifikası %d gün sonra bitiyor"
                                         % (m["ad"], g))
    return c


# ---------------------------------------------------------------- Telegram (yalnız gönderme)
def telegram_gonder(metin):
    token = gizli_oku("telegram_token")
    kayit = {"ts": int(time.time()), "ilk_satir": metin.split("\n", 1)[0][:120], "durum": "kuru"}
    if token and TELEGRAM_CHAT_ID:
        rq = urllib.request.Request("https://api.telegram.org/bot%s/sendMessage" % token,
                                    json.dumps({"chat_id": TELEGRAM_CHAT_ID, "text": metin[:4000],
                                                "disable_web_page_preview": True}).encode(),
                                    {"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(rq, timeout=20) as r:
                sonuc = json.load(r)
                if sonuc.get("ok") is not True or not (sonuc.get("result") or {}).get("message_id"):
                    raise ValueError("Telegram onayı yok")
            kayit["durum"] = "gitti"
        except urllib.error.HTTPError as e:  # URL'de jeton var; yalnız kodu yaz
            kayit["durum"] = "hata HTTP %s" % e.code
        except Exception as e:
            kayit["durum"] = "hata %s" % type(e).__name__
    print("telegram %s: %s" % (kayit["durum"], kayit["ilk_satir"]), flush=True)
    with kilit:
        if kayit["durum"] == "gitti":
            kalici["son_teslim"] = kayit["ts"]
        kalici["giden"] = (kalici["giden"] + [kayit])[-30:]
    return kayit["durum"] == "gitti"


def sessiz_mi(k):
    bas, bit = k["sessiz_saat"]
    s = datetime.now(TR).hour
    return (s >= bas or s < bit) if bas > bit else (bas <= s < bit)


def alarm_mesaji(yeni, tekrar, duzelen, olaylar):
    kritik = any(a["seviye"] == "kritik" for a in yeni + tekrar)
    satirlar = []
    toplam = len(yeni) + len(tekrar)
    if toplam:
        satirlar.append(("🔥 Kritik" if kritik else "⚠️ Önemli") + " · %d alarm" % toplam
                        + (", %d düzelme" % len(duzelen) if duzelen else ""))
    elif duzelen:
        satirlar.append("✅ %d alarm kapandı." % len(duzelen))
    elif olaylar:
        satirlar.append("ℹ️ Kordon · yeni bildirim")
    if toplam:
        satirlar.append("Acil müdahale gerekiyor." if kritik else "İnceleme gerektiren durumlar:")
        satirlar.append("")
    for a in yeni:
        satirlar.append("• " + a["metin"])
    for a in tekrar:
        satirlar.append("• (sürüyor, %s başladı) %s" % (once(a["ilk"]), a["metin"]))
    for o in olaylar:
        satirlar.append("• " + o["metin"])
    if duzelen:
        if toplam or olaylar:
            satirlar.append("")
        for a in duzelen:
            sure = max(0, int((time.time() - a["ilk"]) / 60))
            satirlar.append("✅ %s · %d dk" % (duzelme_metni(a["anahtar"]), sure))
    satirlar.append("")
    satirlar.append("/durum · /alarmlar · /olaylar")
    satirlar.append("— Kordon")
    return "\n".join(satirlar)


def alarm_turu():
    k = kurallar()
    now = time.time()
    aktif = kosullar()
    sessiz = sessiz_mi(k)
    yeni, tekrar, duzelen = [], [], []
    onay = k.get("onay_dk") or {}
    with kilit:
        al = kalici["alarmlar"]
        aday = kalici.setdefault("aday", {})
        for anahtar in list(aday):
            if anahtar not in aktif and anahtar not in SURUYOR:
                del aday[anahtar]  # onay süresi dolmadan kendiliğinden geçti: hiç alarm sayılmaz
        for anahtar, (sev, metin) in aktif.items():
            a = al.get(anahtar)
            if not a:
                bekle = onay.get(anahtar.partition(":")[0], 0) * 60
                if bekle and sev != "kritik" and now - aday.setdefault(anahtar, now) < bekle:
                    continue
                ilk = aday.pop(anahtar, now)
                seyir.olay(kalici, anahtar, sev, metin, "acildi", now)
                a = al[anahtar] = {"anahtar": anahtar, "ilk": ilk, "gonderim": None}
            elif sev == "kritik" and a["seviye"] != "kritik":
                a["gonderim"] = None
            a["seviye"], a["metin"], a["son_gorulme"] = sev, metin, now
        for anahtar in list(al):
            a = al[anahtar]
            if anahtar not in aktif:
                if anahtar in SURUYOR:  # iş çalışıyor ya da sunucu susmuş: sonuç belli olana dek tut
                    continue
                seyir.olay(kalici, anahtar, a["seviye"], duzelme_metni(anahtar), "kapandi", now)
                del al[anahtar]
                if a.get("gonderim"):
                    if a["seviye"] == "kritik" or not sessiz:
                        duzelen.append(a)
                    else:
                        kalici["gece_duzelen"] = (kalici["gece_duzelen"] + [a["metin"]])[-20:]
                continue
            if a["seviye"] == "ozet":
                continue
            if not a.get("gonderim"):
                if a["seviye"] == "kritik" or not sessiz:
                    yeni.append(a)
            elif a["seviye"] == "kritik" and now - a["gonderim"] > k["kritik_tekrar_saat"] * 3600:
                tekrar.append(a)
        duzelen += [a for a in kalici["bekleyen"] if a["anahtar"] not in al]
        kalici["bekleyen"] = duzelen[-30:]
        olaylar = [o for o in kalici["olaylar"] if not sessiz or o["seviye"] == "kritik"]
        kalici["olaylar"] = [o for o in kalici["olaylar"] if now - o["ts"] < 86400]
    if yeni or tekrar or duzelen or olaylar:
        if telegram_gonder(alarm_mesaji(yeni, tekrar, duzelen, olaylar)):
            with kilit:
                kalici["bekleyen"] = []
                kalici["olaylar"] = [o for o in kalici["olaylar"] if o not in olaylar]
                for a in yeni + tekrar:
                    if a["anahtar"] in kalici["alarmlar"]:
                        kalici["alarmlar"][a["anahtar"]]["gonderim"] = now
    # Günlük sabah özeti
    bugun = datetime.now(TR).strftime("%Y-%m-%d")
    if datetime.now(TR).hour >= k["gunluk_ozet_saat"] and kalici.get("son_ozet_gun") != bugun:
        ek = "\n\n" + m_hafta() if datetime.now(TR).weekday() == 0 else ""
        if telegram_gonder(gunluk_ozet_metni() + ek):
            with kilit:
                kalici["son_ozet_gun"] = bugun
                kalici["gece_duzelen"] = []
    kalici_kaydet()
    with kilit:
        durum["alarm_turu_ts"] = int(time.time())


# ---------------------------------------------------------------- Metinler (bot ve özet ortak)
ISARET = {"iyi": "✅", "dikkat": "🟡", "sorun": "⚠️"}


def ozet():
    sn = tum_sunucular()
    with kilit:
        rp = durum["repolar"]
        st = durum["siteler"]
        al = list(kalici["alarmlar"].values())
    siteler_ayakta = sum(1 for m in st["liste"] if m["durum"] == 1)
    dusen = [m["ad"] for m in st["liste"] if m["durum"] == 0]
    sorunlu_sunucu = [a for a, s in sn.items() if s["durum"] == "sorun"]
    iyi_sunucu = [a for a, s in sn.items() if s["durum"] == "iyi"]
    son_repo = next((k for k in rp["liste"] if k["gun_once"] is not None), None)
    acil = [a for a in al if a["seviye"] in ("kritik", "onemli")]
    veri = kalite_ozeti()["sayi"]
    eksik = kalici.get("kalite_iz") and (veri["sorun"] or veri["yok"])
    return {
        "guncelleme": iso(),
        "siteler": {"ayakta": siteler_ayakta, "toplam": len(st["liste"]), "dusen": dusen,
                    "metin": "%d/%d" % (siteler_ayakta, len(st["liste"])), "hata": st["hata"]},
        "sunucular": {"iyi": len(iyi_sunucu), "toplam": len(sn), "sorunlu": sorunlu_sunucu,
                      "metin": "%d/%d" % (len(iyi_sunucu), len(sn))},
        "repolar": {"toplam": len(rp["liste"]), "son": son_repo["kisa_ad"] if son_repo else None,
                    "son_ne_zaman": son_repo["ne_zaman"] if son_repo else None, "hata": rp["hata"],
                    "erisimsiz": rp.get("erisimsiz", 0)},
        "alarmlar": {"acil": len(acil), "ozet": len(al) - len(acil),
                     "metin": "%d öncelikli · %d izlemede" % (len(acil), len(al) - len(acil))},
        "genel": "sorun" if (dusen or sorunlu_sunucu or acil) else (
            "iyi" if sn and not al and not st["hata"] and st["liste"] and siteler_ayakta == len(st["liste"])
            and len(iyi_sunucu) == len(sn) and not eksik else "dikkat"),
    }


def disk_satiri(d):
    t = "%s %s GiB boş" % (d["yol"], d["bos_gb"])
    if d.get("dolma_gun") is not None:
        t += " (~%s günde dolar)" % d["dolma_gun"]
    return t


def m_durum():
    o = ozet()
    sn = tum_sunucular()
    bas = {"iyi": "✅ Kordon · Tüm sistemler sağlıklı.",
           "dikkat": "🟡 Kordon · Sistemler ayakta; gözden kaçmaması gereken birkaç konu var.",
           "sorun": "🔥 Kordon · Dikkat gerektiren sistem sorunları var."}[o["genel"]]
    s = [bas, "", "🖥️ Sunucular (%s sağlam)" % o["sunucular"]["metin"]]
    for a, x in sn.items():
        parca = [", ".join(disk_satiri(d) for d in x["diskler"])]
        if x["uyarilar"]:
            parca.append("; ".join(x["uyarilar"]))
        parca.append("rapor %s" % once(x.get("alinma_ts")))
        s.append("%s %s: %s" % (ISARET[x["durum"]], a, " · ".join(p for p in parca if p)))
    if not sn:
        s.append("• Henüz hiçbir sunucudan rapor gelmedi.")
    si = o["siteler"]
    s.append("")
    s.append("🌐 Siteler: okunamadı (%s)" % si["hata"] if si["hata"] else "🌐 Siteler: %s ayakta" % si["metin"])
    for d in si["dusen"]:
        s.append("   ❌ " + d)
    r = o["repolar"]
    s.append("📜 Repolar: son hareket %s (%s)%s" % (r["son"] or "?", r["son_ne_zaman"] or "?",
                                                   " · %d repoya erişim yok" % r["erisimsiz"] if r["erisimsiz"] else ""))
    s.append("🚨 Alarmlar: %s" % o["alarmlar"]["metin"])
    s += ["", "Ayrıntı: /alarmlar · /isler · /disk · /servis · /konteyner"]
    return "\n".join(s)


def m_sunucular():
    sn = tum_sunucular()
    if not sn:
        return "🖥️ Henüz hiçbir sunucudan rapor gelmedi."
    s = ["🖥️ Sunucu durumları:"]
    for a, x in sn.items():
        s += ["", "%s %s (rapor %s)" % (ISARET[x["durum"]], a, once(x.get("alinma_ts")))]
        for u in x["uyarilar"]:
            s.append("   ⚠️ " + u)
        for d in x["diskler"]:
            s.append("   💾 %s: %%%s dolu, %s" % (d["yol"], d["yuzde"], disk_satiri(d).split(" ", 1)[1]))
        s.append("   ⚙️ yük %s / %s çekirdek · bellek %%%s · %s gündür ayakta"
                 % (x.get("yuk1"), x.get("cekirdek"), x.get("bellek_yuzde"), x.get("calisma_gun")))
        kn = x["konteyner"]
        if kn["toplam"] is not None:
            s.append("   🐳 %s konteyner çalışıyor (izlenen %s)" % (kn["calisan"], kn["beklenen"]))
    return "\n".join(s)


def m_disk():
    sn = tum_sunucular()
    s = ["💾 Disk durumları (boş alan ve dolma tahmini):"]
    for a, x in sn.items():
        for d in x["diskler"]:
            isaret = "⚠️" if d["bos_gb"] is not None and d["bos_gb"] < d["alt_gb"] else "•"
            tahmin = ("~%s günde dolar" % d["dolma_gun"]) if d.get("dolma_gun") is not None else \
                "dolma hızı yok ya da veri az"
            s.append("%s %s %s: %s GiB boş (%%%s dolu, eşik %s GiB) · %s"
                     % (isaret, a, d["yol"], d["bos_gb"], d["yuzde"], d["alt_gb"], tahmin))
    s.append("")
    s.append("Tahmin son 7 günün saatlik ölçümünden; en az 1 günlük veri gerekir.")
    return "\n".join(s)


def m_servis():
    sn = tum_sunucular()
    s = ["❗ Hatalı servisler:"]
    for a, x in sn.items():
        g = x["servis_gruplari"]
        s += ["", "🖥️ %s" % a]
        for baslik, anahtar in (("Önemli", "önemli"), ("Yedek", "yedek"), ("Yeni", "yeni")):
            if g[anahtar]:
                s.append("   %s (%d): %s" % (baslik, len(g[anahtar]), ", ".join(g[anahtar][:15])))
        if not (g["önemli"] or g["yedek"] or g["yeni"]):
            s.append("   ✅ Dikkat isteyen hata yok.")
        sessiz = len(g["bilinen"]) + len(g["kalıntı"])
        if sessiz:
            s.append("   🧹 Bilinen/eski kalıntı: %d (alarm vermez; %d bilinen, %d kalıntı)"
                     % (sessiz, len(g["bilinen"]), len(g["kalıntı"])))
    return "\n".join(s)


def m_isler(yalniz_yedek=False):
    sn = tum_sunucular()
    s = ["💾 Yedek işleri:" if yalniz_yedek else "⚙️ İzlenen işler:"]
    var = False
    for a, x in sn.items():
        liste = [i for i in x["izlenen_isler"] if (i["tur"] == "yedek") == yalniz_yedek] if yalniz_yedek \
            else x["izlenen_isler"]
        if not liste:
            continue
        var = True
        s += ["", "🖥️ %s" % a]
        for i in sorted(liste, key=lambda i: (i["iyi"] is not False, i["tur"], i["ad"])):
            isaret = "✅" if i["iyi"] else ("⏳" if i["iyi"] is None else "❌")
            s.append("%s %s — %s%s" % (isaret, i["ad"], i["metin"],
                                       " · " + i["sahip"] if i.get("sahip") else ""))
    if not var:
        s.append("Henüz izlenen iş tanımlı değil.")
    if yalniz_yedek:
        s += ["", "Not: yedek işleri alarm üretmez; burada yalnız görünür."]
    return "\n".join(s)


def m_konteyner():
    sn = tum_sunucular()
    s = ["🐳 Konteyner durumları:"]
    for a, x in sn.items():
        kn = x["konteyner"]
        if kn["toplam"] is None:
            s.append("• %s: konteyner bilgisi gelmiyor" % a)
            continue
        s.append("%s %s: %s çalışıyor / %s toplam · izlenen %s"
                 % ("✅" if not (kn["eksik"] or kn["sagliksiz"]) else "⚠️", a, kn["calisan"], kn["toplam"],
                    kn["beklenen"]))
        for e in kn["eksik"]:
            s.append("   ❌ çalışmıyor: " + e)
        for e in kn["sagliksiz"]:
            s.append("   🤒 sağlıksız: " + e)
    return "\n".join(s)


def m_siteler():
    with kilit:
        si = dict(durum["siteler"])
    if si.get("hata"):
        return "🌐 Site izleyici okunamadı: %s" % si["hata"]
    if not si["liste"]:
        return "🌐 Uptime Kuma'da henüz izlenen site yok."
    s = ["🌐 Site durumları:"]
    for m in si["liste"]:
        isaret = {1: "✅", 0: "❌", 2: "⏳", 3: "🛠️"}.get(m["durum"], "❔")
        parca = [m["durum_adi"]]
        if m["yanit_ms"] is not None:
            parca.append("%s ms" % m["yanit_ms"])
        if m["sertifika_gun"] not in (None, -1):
            parca.append("sertifika %d gün" % m["sertifika_gun"])
        s.append("%s %s: %s" % (isaret, m["ad"], " · ".join(parca)))
    return "\n".join(s)


def m_repolar():
    with kilit:
        r = dict(durum["repolar"])
    s = ["📦 Repo hareketleri · son push sırasıyla"]
    ts = r.get("yerel_ts")
    if ts:
        s.append(("⚠️ Eski ölçüm" if time.time()-ts > 2700 else "GitHub özeti") + " · " + once(ts))
    s.append("")
    for x in r["liste"]:
        if x["erisim"]:
            notlar = [x["kisa_ad"], x["ne_zaman"], x["sahip"] or ""]
            if x.get("acik_pr"):
                notlar.append("%s açık PR" % x["acik_pr"])
            if x.get("kontrol") in ("FAILURE", "ERROR"):
                notlar.append("⚠️ kontrol hatası")
            s.append("• " + " · ".join(filter(None, notlar)))
    kapali = [x["kisa_ad"] for x in r["liste"] if not x["erisim"]]
    if kapali:
        s += ["", "🔒 Erişim yok (%d): %s" % (len(kapali), ", ".join(kapali))]
    return "\n".join(s)


def m_alarmlar():
    with kilit:
        al = sorted(kalici["alarmlar"].values(), key=lambda a: ({"kritik": 0, "onemli": 1}.get(a["seviye"], 2), a["ilk"]))
        giden = list(kalici["giden"])
    if not al:
        s = ["✅ Süren alarm yok."]
    else:
        s = ["🚨 Süren alarmlar:"]
        for a in al:
            isaret = {"kritik": "🔥", "onemli": "⚠️"}.get(a["seviye"], "📝")
            s.append("%s %s · alarm %s açıldı" % (isaret, a["metin"], once(a["ilk"])))
        s.append("")
        s.append("🔥 kritik · ⚠️ anında bildirilir · 📝 yalnız sabah özetinde")
    if giden:
        son = giden[-1]
        s.append("Son bildirim: %s (%s)" % (tr_saat(son["ts"]), son["durum"]))
    return "\n".join(s)


def gunluk_ozet_metni():
    o = ozet()
    sn = tum_sunucular()
    with kilit:
        al = list(kalici["alarmlar"].values())
        gece = list(kalici["gece_duzelen"])
    s = ["📋 Kordon Sabah Özeti · %s · sunucular %s sağlam, siteler %s ayakta"
         % (datetime.now(TR).strftime("%d.%m"), o["sunucular"]["metin"], o["siteler"]["metin"]), ""]
    acil = [a for a in al if a["seviye"] in ("kritik", "onemli")]
    s.append("🔎 /kalite · " + kalite_ozeti()["ozet"])
    if acil:
        s.append("")
        s.append("🚨 Süren alarmlar (%d):" % len(acil))
        s += ["   • " + a["metin"] for a in acil[:6]]
    isler = [(a, i) for a, x in sn.items() for i in x["izlenen_isler"] if i["iyi"] is False]
    if isler:
        s.append("")
        s.append("⚙️ Sorunlu işler (%d): %s" % (len(isler), ", ".join("%s/%s" % (a, i["ad"]) for a, i in isler[:8])))
    yeni = [(a, n) for a, x in sn.items() for n in x["servis_gruplari"]["yeni"]]
    if yeni:
        s.append("")
        s.append("❗ Yeni hatalı servisler (%d): %s" % (len(yeni), ", ".join(n for _, n in yeni[:8])))
    diskler = sorted(((d["bos_gb"] / max(d["alt_gb"], 1), a, d) for a, x in sn.items() for d in x["diskler"]
                      if d.get("bos_gb") is not None), key=lambda t: t[0])
    if diskler:
        _, a, d = diskler[0]
        s.append("")
        s.append("💾 En sıkışık disk: %s %s" % (a, disk_satiri(d)))
    if gece:
        s.append("")
        s.append("🌙 Gece düzelenler: " + "; ".join(gece[:5]))
    with kilit:
        kontroller = durum["siteler"]["liste"]
    if o["siteler"]["hata"] or not kontroller:
        s.append("")
        s.append("🌐 Site ölçümleri eksik.")
    else:
        bozuk_st = ["🌐 %s · %s" % (m["ad"], m["durum_adi"]) for m in kontroller if m["durum"] not in (0, 1)]
        if bozuk_st:
            s.append("")
            s.extend(bozuk_st)
    if o["genel"] == "iyi":
        s.append("")
        s.append("✅ Dikkat isteyen bir şey yok.")
    if o["siteler"]["dusen"]:
        s.append("")
        s.append("🌐 Erişim sorunu · " + ", ".join(o["siteler"]["dusen"]))
    if datetime.now(TR).weekday() == 0:
        temiz = ["%s %d" % (a, len(x["servis_gruplari"]["kalıntı"]) + len(x["servis_gruplari"]["bilinen"]))
                 for a, x in sn.items()]
        s.append("")
        s.append("🧹 Haftalık · bilinen ve eski hata sayısı · %s" % ", ".join(temiz))
    s += ["", "— Kordon"]
    return "\n".join(s)


METINLER = {"durum": m_durum, "sunucular": m_sunucular, "disk": m_disk, "servis": m_servis,
            "isler": m_isler, "yedek": lambda: m_isler(True), "konteyner": m_konteyner,
            "siteler": m_siteler, "repolar": m_repolar, "alarmlar": m_alarmlar, "ozet": gunluk_ozet_metni}


# --------------------------- Salt okunur panel ve nöbet özeti
DOSYALAR = {"/": ("index.html", "text/html; charset=utf-8"),
            "/rehber.js": ("rehber.js", "text/javascript; charset=utf-8"),
            "/rehber.css": ("rehber.css", "text/css; charset=utf-8"),
            "/repolar": ("index.html", "text/html; charset=utf-8"),
            "/panel.css": ("panel.css", "text/css; charset=utf-8"),
            "/panel.js": ("panel.js", "text/javascript; charset=utf-8"),
            # logo index.html içinde, yazı tipleri yerel
            "/favicon.svg": ("favicon.svg", "image/svg+xml"),
            "/f/montserrat-latin.woff2": ("montserrat-latin.woff2", "font/woff2"),
            "/f/montserrat-latin-ext.woff2": ("montserrat-latin-ext.woff2", "font/woff2"),
            "/f/mono-latin.woff2": ("mono-latin.woff2", "font/woff2"),
            "/f/mono-latin-ext.woff2": ("mono-latin-ext.woff2", "font/woff2")}
UZUN_ONBELLEK = ("image/png", "image/webp", "image/svg+xml", "font/woff2")


def site_kaydet(liste):
    ts = int(time.time())
    kaynak = kalici["site_seri"]
    kalici["site_seri"] = {m["ad"]: (kaynak.get(m["ad"], []) + [[ts, m["durum"], m["yanit_ms"]]])[-180:]
                           for m in liste[:12]}


def teslim():
    with kilit:
        return kalici["son_teslim"] or next((g["ts"] for g in reversed(kalici["giden"])
                                             if g["durum"] == "gitti"), None)


def oneriler(sn, al, st):
    sonuc = []
    def ekle(sev, ad, neden, yol):
        sonuc.append(dict(seviye=sev, ad=ad, neden=neden, yol=yol))
    for a in al:
        if a["seviye"] == "kritik":
            ekle("kritik", a["metin"], "Önce kaynağın son ölçümünü doğrula.", "alarmlar")
    for ad in sorted(set(beklenen_sunucular()) - sn.keys()):
        ekle("onemli", ad + " raporu eksik", "Önceki kayıtlarda bulunan sunucudan ölçüm yok.", "devir")
    for ad, s in sn.items():
        if s["bayat"]:
            if not any(a["anahtar"] == "sessiz:"+ad for a in al):
                ekle("kritik", ad + " raporu gecikti", "Son ölçüm " + once(s["alinma_ts"]), "sunucular")
            continue
        for d in s["diskler"]:
            if d.get("bos_gb") is not None and d["bos_gb"] < d["alt_gb"]:
                ekle("onemli", ad+" "+d["yol"]+" · düşük kapasite", "%s GiB boş, eşik %s GiB." %
                     (d["bos_gb"], d["alt_gb"]), "disk")
        for i in s["izlenen_isler"]:
            if i["iyi"] is not False:
                continue
            yedek = i["tur"] == "yedek"
            neden = i["metin"]
            ekle("ozet" if yedek else "onemli", i["ad"], ad+" · "+neden, "yedek" if yedek else "isler")
    if st["hata"] or not st["liste"]:
        ekle("ozet", "Site ölçümleri eksik", "Uptime Kuma bağlantısını kontrol et.", "siteler")
    for m in st["liste"]:
        if m["durum"] != 1 and not any(a["anahtar"] == "site:"+m["ad"] for a in al):
            ekle("ozet", m["ad"]+" · "+m["durum_adi"], m.get("kaynak", "Kuma") +
                 (" · HTTP %s" % m["http"] if m.get("http") else ""), "siteler")
    for a in al:
        if a["seviye"] != "kritik" and a["anahtar"].split(":")[0] not in ("disk","is"):
            ekle(a["seviye"], a["metin"], "Alarm " + once(a["ilk"]) + " açıldı.",
                 "kalite" if a["anahtar"].startswith("kalite:") else "alarmlar")
    return sorted(sonuc, key=lambda x: ["kritik","onemli","ozet"].index(x["seviye"]))


def panel():
    with kilit:
        now = time.time()
        sn = tum_sunucular()
        al = sorted(kalici["alarmlar"].values(), key=lambda a: ({"kritik":0,"onemli":1}.get(a["seviye"],2),a["ilk"]))
        st = durum["siteler"]
        return deepcopy(dict(ts=int(now), sunucular=list(sn.values()), alarmlar=al, siteler=st,
                             alarm_turu_ts=durum.get("alarm_turu_ts"),
                             beklenen_sunucular=beklenen_sunucular(),
                             devir=devir_ozeti(kalici, now), kalite=kalite_ozeti(),
                             repolar=durum["repolar"], seyir=seyir.ozet(kalici, now),
                             site_seri=kalici["site_seri"], oneri=oneriler(sn, al, st),
                             teslim=teslim(), giden=kalici["giden"][-10:], sessiz=sessiz_mi(kurallar())))


def devir_ozeti(kayit, now):
    s = kayit.get("seyir", {})
    bas = s.get("baslangic", now)
    sonuc = {}
    for saat in (1, 8, 24):
        ilk = max(bas, now-saat*3600)
        olaylar = [o for o in s.get("olaylar", []) if ilk <= o["ts"] <= now]
        sonuc[str(saat)] = dict(baslangic=int(ilk), kismi=ilk > now-saat*3600,
                                 acilan=sum(o["tur"] == "acildi" for o in olaylar),
                                 kapanan=sum(o["tur"] == "kapandi" for o in olaylar))
    return sonuc


def m_nobet():
    p = panel()
    s = ["📋 Kordon · Öncelikler", ""]
    devir = p["devir"]["8"]
    s.append("Son 8 saat%s · %d açıldı, %d kapandı, %d açık" %
             (" (kısmi)" if devir["kismi"] else "", devir["acilan"], devir["kapanan"], len(p["alarmlar"])))
    s.append("")
    for i in p["oneri"][:5]:
        s += [{"kritik":"🔥", "onemli":"⚠️", "ozet":"◌"}[i["seviye"]]+" "+i["ad"], i["neden"], ""]
    if not p["oneri"]:
        s.append("Şu an öncelikli bulgu yok." if p["sunucular"] else "Henüz sunuculardan rapor gelmedi.")
    if len(p["oneri"]) > 5:
        s.append("Diğer bulgular için /alarmlar")
    s.append("/kalite · " + p["kalite"]["ozet"])
    s.append("Son Telegram onayı · " + (once(p["teslim"]) if p["teslim"] else "kayıt yok"))
    return "\n".join(s)


def m_olaylar():
    p = panel()
    s = ["📖 Son olaylar ve alarm değişimleri"]
    for a in p["seyir"]["olaylar"][:10]:
        s.append(("✅" if a["tur"] == "kapandi" else "🔔") + " " +
                 datetime.fromtimestamp(a["ts"], TR).strftime("%d.%m %H:%M") + " · " + a["metin"])
    if len(s) == 1:
        s.append("Kayıt başladığından beri alarm açılmadı veya kapanmadı.")
    s.append("Şu an açık · %s" % len(p["alarmlar"]))
    return "\n".join(s)


def m_hafta():
    p = panel()
    h = p["seyir"]["hafta"]
    s = ["🗓 7 günlük Kordon özeti" + (" · kısmi kayıt" if h["kismi"] else ""),
         "Başlangıç · " + datetime.fromtimestamp(h["baslangic"], TR).strftime("%d.%m %H:%M"),
         "%d açıldı · %d kritik · %d kapandı" % (h["acilan"], h["kritik"], h["kapanan"]),
         "Şu an açık · %s" % len(p["alarmlar"])]
    if h["medyan_sure_sn"] is not None:
        s.append("Ortanca çözüm süresi · %.1f dk" % (h["medyan_sure_sn"] / 60))
    for a in h["en_sik"][:3]:
        s.append("• %s × %s" % (a["adet"], a["anahtar"]))
    return "\n".join(s)


METINLER.update(nobet=m_nobet, hafta=m_hafta, olaylar=m_olaylar, kalite=lambda: kalite.metin(kalite_ozeti()))



class Isleyici(BaseHTTPRequestHandler):
    server_version = "kordon"
    sys_version = ""

    def log_message(self, fmt, *args):  # gövde/jeton yazılmaz
        pass

    def yanit(self, kod, govde, tur="application/json; charset=utf-8"):
        b = govde.encode("utf-8") if isinstance(govde, str) else govde
        self.send_response(kod)
        self.send_header("Content-Type", tur)
        self.send_header("Content-Length", str(len(b)))
        self.send_header("Cache-Control", "private, max-age=86400" if tur in UZUN_ONBELLEK else "no-store")
        self.send_header("Cross-Origin-Resource-Policy", "same-origin")
        self.send_header("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "no-referrer")
        if tur.startswith("text/html"):
            self.send_header("Content-Security-Policy", "default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self'; font-src 'self'; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'")
        self.end_headers()
        self.wfile.write(b)

    def j(self, veri, kod=200):
        self.yanit(kod, json.dumps(veri, ensure_ascii=False))

    def do_GET(self):
        yol = self.path.split("?", 1)[0].rstrip("/") or "/"
        if yol == "/saglik":
            son = teslim()
            return self.j({"ok": True, **({"son_basarili_telegram_ts": son} if son else {})})
        if yol == "/api/panel":
            return self.j(panel())
        if yol in DOSYALAR:
            ad, mime = DOSYALAR[yol]
            return self.yanit(200, Path(__file__).with_name(ad).read_bytes(), mime)
        if yol == "/api/ozet":
            return self.j(ozet())
        if yol == "/api/repolar":
            with kilit:
                veri = durum["repolar"]
            return self.j(veri)
        if yol == "/api/siteler":
            with kilit:
                veri = deepcopy(durum["siteler"])
            return self.j(veri)
        if yol == "/api/sunucular":
            return self.j({"liste": list(tum_sunucular().values())})
        if yol == "/api/alarmlar":
            with kilit:
                veri = {"alarmlar": deepcopy(list(kalici["alarmlar"].values())), "giden": kalici["giden"][-10:],
                        "gonderici": "hazır" if gizli_oku("telegram_token") and TELEGRAM_CHAT_ID else "kuru"}
            return self.j(veri)
        if yol.startswith("/api/metin/"):
            f = METINLER.get(yol[len("/api/metin/"):])
            if not f:
                return self.j({"hata": "yok"}, 404)
            return self.j({"metin": f()})
        return self.j({"hata": "yok"}, 404)

    def do_POST(self):
        if self.path != "/api/rapor":
            return self.j({"hata": "yok"}, 404)
        jetonlar = json_oku(os.path.join(GIZLI, "sunucu_jetonlari.json"), {})
        gelen = self.headers.get("Authorization", "")
        gelen = gelen[7:] if gelen.startswith("Bearer ") else ""
        sunucu = None
        for ad, jeton in jetonlar.items():
            if jeton and gelen and hmac.compare_digest(gelen.encode(), str(jeton).encode()):
                sunucu = ad
        if not sunucu:
            return self.j({"hata": "yetkisiz"}, 401)
        try:
            n = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            n = 0
        if n <= 0 or n > RAPOR_SINIR:
            return self.j({"hata": "boyut"}, 413)
        try:
            g = json.loads(self.rfile.read(n))
            if not isinstance(g, dict):
                raise ValueError
        except ValueError:
            return self.j({"hata": "json"}, 400)
        if not isinstance(g.get("diskler"), list) or not g["diskler"] or not all(
            isinstance(d, dict) and isinstance(d.get("yol"), str) and sayi(d.get("yuzde"), 0, 100) is not None
            and sayi(d.get("bos_gb")) is not None for d in g["diskler"]
        ):
            return self.j({"hata": "ölçüm eksik"}, 400)
        r = rapor_temizle(g)
        r["alinma"] = iso()
        r["alinma_ts"] = time.time()
        rapor_isle(sunucu, r)
        try:
            kalici_kaydet()
        except OSError:
            pass
        return self.j({"ok": True, "sunucu": sunucu})

    def do_PUT(self):
        self.j({"hata": "yok"}, 405)

    do_DELETE = do_PATCH = do_PUT


def dongu(fonk, aralik, gecikme=0):
    time.sleep(gecikme)
    while True:
        try:
            fonk()
        except Exception as e:  # döngü asla ölmesin
            print("hata %s: %s" % (fonk.__name__, type(e).__name__), flush=True)
        time.sleep(aralik)


def main():
    durum["sunucular"] = json_oku(os.path.join(VERI, "sunucular.json"), {})
    for k, v in json_oku(os.path.join(VERI, "kalici.json"), {}).items():
        if k in kalici:
            kalici[k] = v
    threading.Thread(target=dongu, args=(repolari_guncelle, ARALIK_REPO), daemon=True).start()
    threading.Thread(target=dongu, args=(siteleri_guncelle, ARALIK_KUMA), daemon=True).start()
    # Alarm turu: siteler ve raporlar bir tur okunsun diye 2 dk sonra başlar.
    threading.Thread(target=dongu, args=(alarm_turu, ARALIK_ALARM, int(os.environ.get("ALARM_GECIKME", "120"))),
                     daemon=True).start()
    s = ThreadingHTTPServer((DINLE, PORT), Isleyici)
    print("kordon %s:%d gonderici=%s" % (DINLE, PORT, "hazır" if gizli_oku("telegram_token") else "kuru"),
          flush=True)
    s.serve_forever()


if __name__ == "__main__":
    main()
