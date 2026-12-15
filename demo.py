"""Uydurma verilerle çalışan gösterim sunucusu. Dış ağa çıkmaz, mesaj göndermez.

  python demo.py              → http://127.0.0.1:8080
  PORT=9000 python demo.py

Küçük bir veri ekibinin üç sunucusu canlandırılır: kaynaklardan veri çeken toplama sunucusu, ambar ve
izleme. Raporlar her dakika yenilenir, alarm turu gerçek kurallarla çalışır, geçmiş bir haftalık
olaylarla doldurulur.
"""
import json
import math
import os
import random
import tempfile
import threading
import time
from datetime import datetime, timezone
from http.server import ThreadingHTTPServer
from pathlib import Path

KOK = Path(tempfile.mkdtemp(prefix="kordon-demo-"))
for d in ("ayar", "gizli", "veri"):
    (KOK / d).mkdir()
os.environ.update(AYAR=str(KOK / "ayar"), GIZLI=str(KOK / "gizli"), VERI=str(KOK / "veri"),
                  KALITE_SUNUCU="veri-01")
os.environ.setdefault("DINLE", "127.0.0.1")
os.environ.setdefault("PORT", "8080")
kurallar = json.loads(Path(__file__).with_name("kurallar.ornek.json").read_text(encoding="utf-8"))
kurallar["onay_dk"] = {}  # gösterimde alarmlar beklemeden açılsın
(KOK / "ayar" / "kurallar.json").write_text(json.dumps(kurallar, ensure_ascii=False), encoding="utf-8")

import app  # noqa: E402  ortam değişkenleri içe aktarmadan önce ayarlanmalı
import seyir  # noqa: E402

DK, SAAT, GUN = 60, 3600, 86400
R = random.Random(7)
T0 = time.time()


def gonder(metin):
    """Telegram yerine: mesajı gönderilmiş say, yalnız ilk satırı kaydet."""
    ts = int(time.time())
    with app.kilit:
        app.kalici["son_teslim"] = ts
        app.kalici["giden"] = (app.kalici["giden"] + [
            {"ts": ts, "ilk_satir": metin.split("\n", 1)[0][:120], "durum": "gitti"}])[-30:]
    return True


app.telegram_gonder = gonder


# ---------------------------------------------------------------- sunucular
def zamanlayici(ad, aralik, son_once, now, sonuc="success", durum="inactive", cikis=0):
    bitis = now - son_once
    tetik = bitis - 40
    sonraki = tetik + aralik
    while sonraki < now:
        sonraki += aralik
    return {"zamanlayici": ad + ".timer", "zamanlayici_durum": "active", "servis": ad + ".service",
            "son_tetik": tetik, "sonraki": sonraki, "sonuc": sonuc, "durum": durum,
            "son_bitis": bitis, "degisim": bitis, "cikis": cikis}


def konteyner(ad, saglik="healthy", yeniden=0):
    return {"ad": ad, "durum": "running", "saglik": saglik, "yeniden": yeniden, "cikis": 0, "oom": False,
            "politika": "unless-stopped", "izle": None}


def veri_bos(t):
    """/veri diski: günde ~38 GiB dolar, gece yedeği birkaç saat ek yer tutar."""
    gun_once = (T0 - t) / GUN
    saat = datetime.fromtimestamp(t, app.TR).hour
    return round(236 + 38 * gun_once - (14 if 2 <= saat < 5 else 0) + R.uniform(-0.6, 0.6), 1)


def raporlar(now):
    dalga = math.sin(now / 5400)
    isler_veri = [
        zamanlayici("ham-yukle", 15 * DK, 4 * DK, now),
        zamanlayici("eslestir", SAAT, 40 * DK, now, "exit-code", "failed", 2),
        zamanlayici("donustur", SAAT, 22 * DK, now),
        zamanlayici("ozellik-uret", GUN, 9 * SAAT, now),
        zamanlayici("arama-dizin", 30 * DK, 18 * DK, now, "", "activating"),
        zamanlayici("dis-kaynak-al", 20 * DK, 7 * DK, now, "exit-code", "failed", 3),
        zamanlayici("pg-yedek", GUN, 7 * SAAT, now),
        zamanlayici("dosya-yedek", GUN, 6 * SAAT, now),
        zamanlayici("uzak-kopya", GUN, 5 * SAAT, now, "exit-code", "failed", 255),
        zamanlayici("yedek-dogrula", 7 * GUN, 2 * GUN, now),
    ]
    hatali_veri = [{"ad": a + ".service", "tetikli": t, "zaman": now - s} for a, t, s in (
        ("eslestir", True, 40 * DK), ("dis-kaynak-al", True, 7 * DK), ("uzak-kopya", True, 5 * SAAT),
        ("log-gonder", False, 2 * SAAT), ("eski-aktarim", False, 9 * GUN))]
    return {
        "toplama-01": {"cpu_yuzde": round(32 + 12 * dalga + R.uniform(-3, 3), 1), "yuk1": round(1.6 + R.uniform(0, .8), 2),
                       "cekirdek": 4, "bellek_yuzde": round(61 + R.uniform(-2, 2), 1), "calisma_gun": round(41.2 + (now - T0) / GUN, 2),
                       "diskler": [{"yol": "/", "yuzde": 64.5, "bos_gb": 14.2}, {"yol": "/ham", "yuzde": 71.0, "bos_gb": toplama_bos(now)}],
                       "servisler": [], "isler": [zamanlayici("kaynak-cek", 15 * DK, 6 * DK, now),
                                                  zamanlayici("belge-indir", SAAT, 25 * DK, now),
                                                  zamanlayici("ham-arsiv", GUN, 8 * SAAT, now)],
                       "konteynerler": [konteyner("tarayici"), konteyner("kuyruk"), konteyner("isci-1"),
                                        konteyner("isci-2", yeniden=2), konteyner("pdf-ayiklayici")]},
        "veri-01": {"cpu_yuzde": round(46 + 14 * dalga + R.uniform(-4, 4), 1), "yuk1": round(3.1 + R.uniform(0, 1.2), 2),
                    "cekirdek": 8, "bellek_yuzde": round(71 + R.uniform(-2, 2), 1), "calisma_gun": round(12.4 + (now - T0) / GUN, 2),
                    "diskler": [{"yol": "/", "yuzde": 58.1, "bos_gb": 41.3},
                                {"yol": "/veri", "yuzde": 88.4, "bos_gb": veri_bos(now)}],
                    "servisler": hatali_veri, "isler": isler_veri,
                    "konteynerler": [konteyner("postgres"), konteyner("veri-api"), konteyner("rapor-arayuz"),
                                     konteyner("nesne-depo")]},
        "izleme-01": {"cpu_yuzde": round(6 + R.uniform(-1, 2), 1), "yuk1": round(0.2 + R.uniform(0, .2), 2),
                      "cekirdek": 2, "bellek_yuzde": round(38 + R.uniform(-1, 1), 1), "calisma_gun": round(63.0 + (now - T0) / GUN, 2),
                      "diskler": [{"yol": "/", "yuzde": 41.0, "bos_gb": 22.6}],
                      "servisler": [], "isler": [], "konteynerler": [konteyner("kordon"), konteyner("uptime-kuma")]},
    }


def toplama_bos(t):
    """/ham diski: ham dosyalar arşive taşındıkça doluluk küçük testere dişi çizer."""
    return round(412 - 6 * ((t / SAAT) % 24) / 24 + R.uniform(-1, 1), 1)


def kalite_raporu(ts):
    bugun = datetime.fromtimestamp(ts, app.TR).date().toordinal()
    gunler = [1] * 41
    gunler[12] = gunler[13] = 0  # resmî tatil: kaynak yayın yapmadı
    gunler[-1] = 2               # bugünün kayıtları ambara henüz tam geçmedi
    k = [("satir", "Ham katman ve ambar · satır sayısı", "Aktarım", "ham-yukle", "iyi", "1.284.330 satır · fark yok",
          "Son 41 günün kayıt sayıları iki katmanda karşılaştırıldı."),
         ("eslesme", "Varlık eşleştirme", "Aktarım", "eslestir", "sorun", "214 kayıt iki farklı varlığa bağlı",
          "Aynı kaynak kimliği birden çok varlığa bağlanmış. Eşleştirme işi son turda çıkış 2 ile durdu."),
         ("sira", "Aktarım sırası", "Aktarım", "ham-yukle", "iyi", "İmleç kaynakla aynı",
          "Kaynaktaki son kayıt ile ambarın imleci karşılaştırılır."),
         ("hacim", "Günlük kayıt hacmi", "Tazelik ve hacim", "ham-yukle", "iyi", "18.204 yeni kayıt · ortanca 17.650",
          "28 benzer günün ortancası ve mutlak sapmasıyla kıyaslanır."),
         ("tazelik", "Kaynak tazeliği", "Tazelik ve hacim", "donustur", "iyi", "En geride kalan kaynak 42 dk önce",
          "Her kaynağın son başarılı çekimi izlenir. Sınır 6 saat."),
         ("dis", "Dış kaynak dosyası", "Tazelik ve hacim", "dis-kaynak-al", "bekle", "Bugünün dosyası henüz yayımlanmadı",
          "Kaynak dosyayı genellikle öğleden sonra yayımlar."),
         ("sema", "Şema değişikliği", "Şema ve içerik", "donustur", "iyi", "12 kaynakta değişiklik yok",
          "Kaynak tablolarındaki sütun adları ve tipleri bir önceki günle karşılaştırılır."),
         ("bos", "Boş alan oranı", "Şema ve içerik", "donustur", "iyi", "%0,4 · eşik %2",
          "Zorunlu alanlardaki boş değer oranı."),
         ("yinelenen", "Yinelenen kayıt", "Şema ve içerik", "donustur", "iyi", "0 yinelenen anahtar",
          "Ambar tablolarında birincil anahtar tekrarları sayılır."),
         ("ozellik", "Özellik tablosu", "Yayın", "ozellik-uret", "iyi", "46 sütun · 1,2 milyon satır",
          "Gece üretilen tablo satır ve sütun sayısıyla denetlenir."),
         ("gece", "Gece raporu", "Yayın", "ozellik-uret", "bilgi", "Bu gece planlı rapor yok",
          "Hafta sonu raporu pazartesi üretilir.")]
    return {"ts": int(ts), "kontroller": [dict(zip(("id", "ad", "grup", "is", "durum", "metin", "detay"), x)) for x in k],
            "takvim": {"ad": "Ham katman ve ambar · günlük eşleşme", "kaynak_ad": "Ham katman", "hedef_ad": "Ambar",
                       "kaynak": bugun, "hedef": bugun - 1, "gunler": gunler}}


def raporla(now):
    for ad, g in raporlar(now).items():
        if ad == "veri-01":
            g["kalite"] = kalite_raporu(now)
        r = app.rapor_temizle(g)
        r["alinma"], r["alinma_ts"] = app.iso(), now
        app.rapor_isle(ad, r)


# ---------------------------------------------------------------- siteler ve repolar
SITELER = [("Veri API'si", 1, 96, 61), ("Raporlar", 1, 240, 9), ("Belgeler", 1, 71, 61), ("Blog", 3, None, 88),
           ("Durum sayfası", 1, 58, 61)]


def siteler(now):
    liste = [{"ad": a, "tur": "http", "durum": d, "durum_adi": app.DURUM_ADI[d],
              "yanit_ms": ms and int(ms * R.uniform(.85, 1.2)), "sertifika_gun": s, "kaynak": "Uptime Kuma"}
             for a, d, ms, s in SITELER]
    liste.sort(key=lambda m: (m["durum"] == 1, m["ad"]))
    with app.kilit:
        app.durum["siteler"] = {"guncelleme": app.iso(), "hata": None, "liste": liste}
        app.site_kaydet(liste)


def repolar(now):
    satirlar = [("veri-akislari", "Zamanlanmış veri işleri", "veri", "Python", 0.2, 3, "SUCCESS"),
                ("toplayicilar", "Kaynaklardan veri çeken betikler", "veri", "Python", 0.6, 1, "FAILURE"),
                ("ambar-modelleri", "Ambar tabloları ve dönüşümler", "analitik", "SQL", 1.4, 0, "SUCCESS"),
                ("veri-api", "Veriyi dışarı açan API", "arka uç", "Go", 3.5, 2, "PENDING"),
                ("altyapi", "Sunucu ve dağıtım tanımları", "altyapı", "HCL", 9.0, 0, None)]
    liste = []
    for ad, amac, sahip, dil, gun, pr, kontrol in satirlar:
        t = datetime.fromtimestamp(now - gun * GUN, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        g = app.gun_once(t)
        liste.append({"repo": "kordon-demo/" + ad, "kisa_ad": ad, "amac": amac, "sahip": sahip, "son_hareket": t,
                      "gun_once": g, "ne_zaman": app.insan_sure(g), "dil": dil, "arsiv": False, "aciklama": None,
                      "url": "https://github.com/kordon-demo/" + ad, "erisim": True, "son_commit": t, "acik_pr": pr,
                      "kontrol": kontrol, "kaynak": "sunucu", "olcum_ts": int(now)})
    with app.kilit:
        app.durum["repolar"] = {"guncelleme": app.iso(), "hata": None, "liste": liste, "erisimsiz": 0,
                                "yerel_ts": None}


# ---------------------------------------------------------------- geçmiş
GECMIS = [  # (kaç saat önce açıldı, kaç dakika sürdü, anahtar, seviye, metin)
    (125, 7, "site:Veri API'si", "kritik", "Veri API'si sitesi düştü"),
    (98, 50, "disk:toplama-01:/", "onemli", "toplama-01 / diski: 9.1 GiB boş kaldı (%86 dolu)"),
    (86, 35, "is:toplama-01:kaynak-cek", "onemli", "toplama-01 · kaynak-cek başarısız (çıkış 1)"),
    (68, 4, "konteyner:toplama-01:isci-2", "onemli", "toplama-01 · isci-2 konteyneri çalışmıyor"),
    (50, 180, "is:veri-01:eslestir", "onemli", "veri-01 · eslestir başarısız (çıkış 2)"),
    (33, 12, "saglik:veri-01:postgres", "onemli", "veri-01 · postgres konteyneri sağlıksız"),
    (20, 60, "servis:veri-01:log-gonder", "ozet", "veri-01 · log-gonder hatalı"),
    (15, 25, "is:veri-01:ozellik-uret", "onemli", "veri-01 · ozellik-uret başarısız (çıkış 1)"),
    (11, 16, "sessiz:izleme-01", "kritik", "izleme-01: 17 dakikadır rapor gelmiyor"),
    (6, 80, "kalite:veri-01:ham-yukle", "onemli", "Veri kalitesi · Ham katman ve ambar · satır sayısı · 3.812 satır eksik"),
]
GERI = {"is:veri-01:eslestir": 40 * DK, "dolma:veri-01:/veri": 5 * SAAT, "servis:veri-01:log-gonder": 2 * SAAT,
        "sertifika:Raporlar": 27 * SAAT, "is:veri-01:uzak-kopya": 5 * SAAT, "kalite:veri-01:eslestir": 35 * DK}


def gecmisi_doldur(now):
    k = app.kalici
    k["seyir"] = {"baslangic": int(now - 9 * GUN)}
    for once, sure, anahtar, sev, metin in GECMIS:
        seyir.olay(k, anahtar, sev, metin, "acildi", now - once * SAAT)
        seyir.olay(k, anahtar, sev, app.duzelme_metni(anahtar), "kapandi", now - once * SAAT + sure * DK)
    k["giden"] = [{"ts": int(now - once * SAAT), "ilk_satir": ilk, "durum": "gitti"} for once, ilk in (
        (125, "🔥 Kritik · 1 alarm"), (124.8, "✅ 1 alarm kapandı."), (98, "⚠️ Önemli · 1 alarm"),
        (86, "⚠️ Önemli · 1 alarm, 1 düzelme"), (50, "⚠️ Önemli · 1 alarm"), (47, "✅ 1 alarm kapandı."),
        (33, "⚠️ Önemli · 1 alarm"), (24, "📋 Kordon Sabah Özeti · sunucular 3/3 sağlam, siteler 5/5 ayakta"),
        (11, "🔥 Kritik · 1 alarm"), (10.7, "✅ 1 alarm kapandı."), (6, "⚠️ Önemli · 1 alarm"))]
    bugun = datetime.fromtimestamp(now, app.TR)
    sabah = bugun.replace(hour=9, minute=0, second=4)
    if bugun >= sabah:
        k["giden"].append({"ts": int(sabah.timestamp()), "durum": "gitti",
                           "ilk_satir": "📋 Kordon Sabah Özeti · sunucular 3/3 sağlam, siteler 4/5 ayakta"})
    k["son_ozet_gun"] = bugun.strftime("%Y-%m-%d")
    k["son_teslim"] = k["giden"][-1]["ts"]
    for ad, yollar in (("toplama-01", {"/": lambda t: round(14.2 + .05 * (now - t) / GUN + R.uniform(-.2, .2), 1),
                                       "/ham": toplama_bos}),
                       ("veri-01", {"/": lambda t: round(41.3 + R.uniform(-.4, .4), 1), "/veri": veri_bos}),
                       ("izleme-01", {"/": lambda t: round(22.6 + R.uniform(-.1, .1), 1)})):
        k["disk_gecmis"][ad] = {y: [[int(t), f(t)] for t in range(int(now - 7 * GUN), int(now) - SAAT, SAAT)]
                                for y, f in yollar.items()}
    for t in range(int(now - GUN + 300), int(now) - 300, 300):  # 24 saatlik işlemci ve bellek serisi
        for ad, g in raporlar(t).items():
            seyir.rapor(k, ad, app.rapor_temizle(g), t)
    k["son_basari"]["veri-01"] = {"eslestir.service": now - 100 * DK, "dis-kaynak-al.service": now - 20 * SAAT,
                                  "uzak-kopya.service": now - 29 * SAAT}
    k["site_seri"] = {a: [[int(now - i * 60), d, ms and int(ms * R.uniform(.8, 1.3))] for i in range(179, -1, -1)]
                      for a, d, ms, _ in SITELER}


def geriye_al(now):
    """Açılışta oluşan alarmları gerçekçi açılış saatlerine taşı."""
    with app.kilit:
        for anahtar, fark in GERI.items():
            a = app.kalici["alarmlar"].get(anahtar)
            if a:
                a["ilk"] = now - fark
                if a.get("gonderim"):
                    a["gonderim"] = now - fark + 30
        for o in app.kalici["seyir"]["olaylar"]:
            if o["tur"] == "acildi" and o["anahtar"] in GERI and o["ts"] >= now - 120:
                o["ts"] = int(now - GERI[o["anahtar"]])
        app.kalici["seyir"]["olaylar"].sort(key=lambda o: o["ts"])
        for g in app.kalici["giden"]:  # açılış turunda giden bildirim, en yeni alarmın saatine
            if g["ts"] >= now - 120:
                g["ts"] = int(now - min(GERI.values()) + 30)
        app.kalici["giden"].sort(key=lambda g: g["ts"])
        app.kalici["son_teslim"] = app.kalici["giden"][-1]["ts"]


def dongu():
    while True:
        time.sleep(60)
        try:
            now = time.time()
            raporla(now)
            siteler(now)
            app.alarm_turu()
        except Exception as e:  # gösterim sürsün
            print("demo turu:", type(e).__name__, flush=True)


def main():
    now = time.time()
    gecmisi_doldur(now)
    raporla(now - 300)
    raporla(now)  # kalite sonucunun iki kez görülmesi gerekir
    siteler(now)
    repolar(now)
    app.alarm_turu()
    geriye_al(now)
    threading.Thread(target=dongu, daemon=True).start()
    s = ThreadingHTTPServer((app.DINLE, app.PORT), app.Isleyici)
    print("Kordon gösterimi: http://%s:%d  (veri: %s)" % (app.DINLE, app.PORT, KOK), flush=True)
    s.serve_forever()


if __name__ == "__main__":
    main()
