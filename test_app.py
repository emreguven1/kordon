"""Toplayıcı bütünleşme sınamaları. Bellekte çalışır, gerçek ağa ve ayarlara dokunmaz."""

from copy import deepcopy
from datetime import datetime
from io import BytesIO
import json
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import app


class Toplayici(unittest.TestCase):
    def setUp(self):
        # Pazartesi, yerel öğle saati. Gün ve geceyi aynı testte ilerletebiliriz.
        self.ts = int(datetime(2026, 12, 14, 12, tzinfo=app.TR).timestamp())
        self.k = deepcopy(app.VARSAYILAN_KURAL)
        self.k["gunluk_ozet_saat"] = 24
        test = self

        class Saat(datetime):
            @classmethod
            def now(cls, tz=None):
                return cls.fromtimestamp(test.ts, tz)

        self.enterContext(patch.multiple(
            app, kalici=deepcopy(app.kalici), durum=deepcopy(app.durum), SURUYOR=set(),
            datetime=Saat, time=SimpleNamespace(time=lambda: self.ts, monotonic=lambda: 1),
            TELEGRAM_CHAT_ID="", KUMA_URL="https://kuma.invalid", SUNUCU_BAYAT_SN=900,
        ))
        self.enterContext(patch.object(app, "kurallar", return_value=self.k))
        self.enterContext(patch.object(app, "gizli_oku", return_value=None))
        self.enterContext(patch.object(app, "json_oku", return_value={"kale": "ornek"}))
        self.yaz = self.enterContext(patch.object(app, "json_yaz"))
        self.ag = self.enterContext(patch.object(app.urllib.request, "urlopen",
                                                 side_effect=AssertionError("Ağ kullanılmaz")))
        self.istemci = self.enterContext(patch.object(app.urllib.request, "build_opener",
                                                      side_effect=AssertionError("Ağ kullanılmaz")))
        self.enterContext(patch("builtins.print"))

    def istek(self, yol, veri=None, kod=200, ham=False):
        # Gerçek başlık ve gövde kodunu ağ soketi açmadan çalıştır.
        h = app.Isleyici.__new__(app.Isleyici)
        h.path, h.request_version = yol, "HTTP/1.1"
        h.command = "GET" if veri is None else "POST"
        h.requestline = f"{h.command} {yol} HTTP/1.1"
        b = json.dumps(veri).encode() if veri is not None else b""
        h.headers = {"Content-Length": str(len(b)), "Authorization": "Bearer ornek"}
        h.rfile, h.wfile = BytesIO(b), BytesIO()
        getattr(h, "do_" + h.command)()
        basliklar, govde = h.wfile.getvalue().split(b"\r\n\r\n", 1)
        self.assertEqual(int(basliklar.split()[1]), kod)
        self.assertIn(b"Content-Length: %d" % len(govde), basliklar)
        if ham:
            return basliklar, govde
        self.assertIn(b"Cache-Control: no-store", basliklar)
        return json.loads(govde)

    def rapor(self, bos=120, **ek):
        g = {"diskler": [{"yol": "/", "bos_gb": bos, "yuzde": 75}],
             "yuk1": 4, "cekirdek": 8, "bellek_yuzde": 64}
        g.update(ek)
        self.assertEqual(self.istek("/api/rapor", g), {"ok": True, "sunucu": "kale"})

    def kuma(self, durum, ms=70, gun=75):
        icerik = "".join('monitor_%s{monitor_name="Magaza",monitor_type="http"} %s\n' % (ad, n)
                         for ad, n in (("status", durum), ("response_time", ms),
                                       ("cert_days_remaining", gun)))
        with patch.object(app, "gizli_oku", return_value="ornek"), \
             patch.object(app.urllib.request, "urlopen", return_value=BytesIO(icerik.encode())):
            app.siteleri_guncelle()

    def test_eksik_izleme_ve_bos_pano(self):
        self.assertEqual(self.istek("/saglik"), {"ok": True})
        self.assertEqual(self.istek("/api/ozet")["genel"], "dikkat")
        p = self.istek("/api/panel")
        self.assertEqual(p["sunucular"], [])
        self.assertIsNone(p["teslim"])
        self.assertTrue(p["seyir"]["hafta"]["kismi"])
        self.assertEqual(p["oneri"][0]["yol"], "siteler")
        self.assertIn("kısmi", app.m_hafta())
        self.assertIn("Kordon", app.m_nobet())
        self.assertIn("Şu an açık", app.m_olaylar())

    def test_basarili_is_bos_veri_ve_kayip_olcum(self):
        ad = "kur-al"
        self.k["onemli_isler"] = {"kale": {ad: {"alarm": True}}}
        kontrol = [{"id": "kur", "ad": "Kur serileri", "is": ad, "durum": "sorun", "metin": "Kur verisi yok"}]
        key = "kalite:kale:" + ad
        with patch.object(app.kalite, "NODE", "kale"):
            for _ in range(2):
                self.ts += 300
                self.rapor(isler=[dict(servis=ad+".service", durum="inactive",
                                       sonuc="success", son_bitis=self.ts-2)],
                           kalite={"ts": self.ts, "kontroller": kontrol})
                app.alarm_turu()
                self.assertNotIn("is:kale:"+ad, app.kalici["alarmlar"])
            self.assertEqual(app.kalici["alarmlar"][key]["seviye"], "onemli")
            self.assertIn("Kur verisi yok", self.istek("/api/metin/kalite")["metin"])
            self.ts += 300
            self.rapor()
            app.alarm_turu()
            self.assertIn(key, app.kalici["alarmlar"])
            self.assertEqual(self.istek("/api/panel")["kalite"]["sayi"]["yok"], 1)

    def test_eski_rapor_ve_istemciler(self):
        self.rapor(hatali_servis_adlari=["eski.service"])
        self.assertEqual(self.istek("/api/sunucular")["liste"][0]["servis_gruplari"]["yeni"], ["eski"])
        self.assertEqual(self.istek("/api/repolar")["liste"], [])
        self.assertEqual(self.istek("/api/siteler")["liste"], [])
        self.assertEqual(self.istek("/api/alarmlar")["alarmlar"], [])
        self.assertEqual(self.istek("/api/ozet")["sunucular"]["toplam"], 1)
        self.assertIsNone(self.istek("/api/panel")["seyir"]["gecmis"]["kale"][0]["cpu_yuzde"])
        for komut in ("durum", "sunucular", "disk", "servis", "isler", "yedek", "konteyner",
                      "siteler", "repolar", "alarmlar", "ozet", "nobet", "olaylar", "hafta"):
            with self.subTest(komut=komut):
                self.assertTrue(self.istek("/api/metin/" + komut)["metin"].strip())
        self.istek("/api/metin/bilinmeyen", kod=404)

    def test_olcum_panel_ve_kayit_tutarliligi(self):
        self.kuma(1)
        self.rapor(cpu_yuzde=62.5, beklenmeyen="iletme",
                   konteynerler=[{"ad": "api", "durum": "running", "yeniden": 1}])
        self.assertEqual(self.istek("/api/ozet")["genel"], "iyi")
        self.assertEqual([c.args[0] for c in self.yaz.call_args_list], ["kalici.json", "sunucular.json"])
        self.assertIn("seyir", self.yaz.call_args_list[0].args[1])
        p = self.istek("/api/panel?ts=1")
        self.assertNotIn("iletme", json.dumps(p))
        self.assertEqual(p["seyir"]["gecmis"]["kale"][0]["cpu_yuzde"], 62.5)
        self.assertEqual(p["seyir"]["gecmis"]["kale"][0]["calisan"], 1)
        self.assertEqual(p["seyir"]["diskler"]["kale"]["/"], [[self.ts, 120]])
        self.assertEqual(p["site_seri"]["Magaza"], [[self.ts, 1, 70]])
        self.assertEqual(p["oneri"], [])
        app.panel()["sunucular"][0]["diskler"].clear()
        self.assertEqual(len(app.panel()["sunucular"][0]["diskler"]), 1)
        self.istek("/api/rapor", {"diskler": []}, kod=400)
        self.assertEqual(app.panel()["sunucular"][0]["cpu_yuzde"], 62.5)

    def test_sabit_dosyalar(self):
        with patch.object(app.Path, "read_bytes", return_value=b"ornek"):
            for yol, tur in (("/", b"text/html"), ("/repolar", b"text/html"),
                             ("/panel.css", b"text/css"), ("/panel.js", b"text/javascript"),
                             ("/favicon.svg", b"image/svg+xml"),
                             ("/rehber.js", b"text/javascript"), ("/rehber.css", b"text/css"),
                             ("/f/montserrat-latin.woff2", b"font/woff2")):
                baslik, govde = self.istek(yol, ham=True)
                self.assertIn(b"Content-Type: " + tur, baslik)
                self.assertEqual(govde, b"ornek")
                self.assertIn(b"Cross-Origin-Resource-Policy: same-origin", baslik)
                if tur == b"text/html":
                    self.assertIn(b"script-src 'self'", baslik)
                    self.assertIn(b"frame-ancestors 'none'", baslik)

    def test_gercek_tamamlanma_beklenir(self):
        self.k["onemli_isler"] = {"kale": {"aktar": {}}}
        is_ = {"servis": "aktar.service", "durum": "failed", "sonuc": "exit-code",
               "cikis": 1, "son_bitis": self.ts - 10, "sonraki": self.ts + 3600}
        with patch.object(app, "telegram_gonder", return_value=True) as gonder:
            self.rapor(isler=[is_])
            app.alarm_turu()
            self.assertEqual(gonder.call_count, 1)
            self.assertEqual(app.ozet()["alarmlar"]["acil"], 1)
            for i in [dict(is_, durum="activating", sonuc="success"), None, dict(is_, durum="inactive", sonuc="")]:
                self.ts += 300
                self.rapor(isler=[i] if i else None)
                app.alarm_turu()
                self.assertIsNone(app.panel()["sunucular"][0]["izlenen_isler"][0]["iyi"])
                self.assertIn("is:kale:aktar", app.kalici["alarmlar"])
                self.assertEqual(gonder.call_count, 1)
            self.ts += 300
            self.rapor(isler=[dict(is_, durum="inactive", sonuc="success", cikis=0, son_bitis=self.ts)])
            app.alarm_turu()
            self.assertEqual(gonder.call_count, 2)
            self.assertIn("yeniden başarılı", gonder.call_args.args[0])
            self.assertNotIn("başarısız", gonder.call_args.args[0])
            self.assertEqual(app.kalici["alarmlar"], {})
            h = app.panel()["seyir"]["hafta"]
            self.assertEqual((h["acilan"], h["kapanan"], h["medyan_sure_sn"]), (1, 1, 1200))
            self.assertIn("20.0 dk", app.m_hafta())
            self.assertIn("yeniden başarılı", app.m_olaylar())

    def test_sunucu_sessizken_alt_alarm_kapanmaz(self):
        self.k["onemli_isler"] = {"kale": {"aktar": {}}}
        self.rapor(isler=[])
        with patch.object(app, "telegram_gonder", return_value=True):
            app.alarm_turu()
            self.ts += 901
            app.alarm_turu()
        self.assertEqual(set(app.kalici["alarmlar"]), {"is:kale:aktar", "sessiz:kale"})
        p = app.panel()
        self.assertTrue(p["sunucular"][0]["bayat"])
        self.assertEqual(p["oneri"][0]["seviye"], "kritik")
        self.assertIsNone(p["sunucular"][0]["izlenen_isler"][0]["iyi"])
        self.assertEqual(p["seyir"]["hafta"]["kapanan"], 0)

    def test_etiket_ve_eksik_konteyner_olcumu(self):
        self.rapor(konteynerler=[{"ad": "api", "durum": "running"}])
        self.rapor(konteynerler=[{"ad": "api", "durum": "exited", "izle": "false"},
                                 {"ad": "db", "durum": "exited", "izle": "true"}])
        with patch.object(app, "telegram_gonder", return_value=True):
            app.alarm_turu()
            self.assertEqual(list(app.kalici["alarmlar"]), ["konteyner:kale:db"])
            self.rapor(konteynerler=None)
            app.alarm_turu()
            self.assertEqual(list(app.kalici["alarmlar"]), ["konteyner:kale:db"])

    def test_yukseltme_ve_bildirimin_yeniden_denenmesi(self):
        with patch.object(app, "telegram_gonder", side_effect=[True, True, False, True]) as gonder:
            self.rapor(bos=10)
            app.alarm_turu()
            self.ts += 300
            self.rapor(bos=3)
            app.alarm_turu()
            self.assertIn("🔥", gonder.call_args.args[0])
            app.alarm_turu()
            self.assertEqual(gonder.call_count, 2)
            self.rapor(bos=100)
            app.alarm_turu()
            self.assertEqual(len(app.kalici["bekleyen"]), 1)
            app.alarm_turu()
            self.assertEqual(app.kalici["bekleyen"], [])
            self.assertEqual(gonder.call_count, 4)
            self.assertEqual(len(app.panel()["seyir"]["olaylar"]), 2)

    def test_gece_yalniz_kritik(self):
        self.ts += 12 * 3600
        with patch.object(app, "telegram_gonder", return_value=True) as gonder:
            self.rapor(bos=10)
            app.alarm_turu()
            gonder.assert_not_called()
            self.rapor(bos=3)
            app.alarm_turu()
            gonder.assert_called_once()
            self.assertIn("🔥", gonder.call_args.args[0])

    def test_onay_suresi_gecici_kosulu_alarm_saymaz(self):
        self.k["onay_dk"] = {"disk": 10, "servis": 30}
        hata = {"ad": "sayfa.service", "tetikli": True, "zaman": self.ts}
        with patch.object(app, "telegram_gonder", return_value=True) as gonder:
            # Beş dakikalık disk düşüşü ve bir sonraki çalışmada düzelen servis hatası iz bırakmaz.
            self.rapor(bos=10, servisler=[hata])
            app.alarm_turu()
            self.ts += 300
            self.rapor(bos=120, servisler=[])
            app.alarm_turu()
            self.assertEqual(app.kalici["alarmlar"], {})
            self.assertEqual(app.kalici["aday"], {})
            self.assertEqual(app.panel()["seyir"]["olaylar"], [])
            gonder.assert_not_called()
            # Süren düşüş onay süresinden sonra açılır, başlangıcı ilk görüldüğü andır.
            self.rapor(bos=10)
            app.alarm_turu()
            basla = self.ts
            self.ts += 600
            self.rapor(bos=10)
            app.alarm_turu()
            self.assertEqual(app.kalici["alarmlar"]["disk:kale:/"]["ilk"], basla)
            gonder.assert_called_once()
            # Kritik eşik beklemez.
            self.rapor(bos=120)
            app.alarm_turu()
            self.rapor(bos=3)
            app.alarm_turu()
            self.assertEqual(app.kalici["alarmlar"]["disk:kale:/"]["seviye"], "kritik")

    def test_bekleme_cikisi_hata_sayilmaz_gecikince_ozet_olur(self):
        self.k["bekleme_cikis"] = {"kale": {"aktar": {"kodlar": [3], "sinir_saat": 36, "not": "kaynak dosya bekleniyor"}}}
        app.kalici["son_basari"] = {"kale": {"aktar.service": self.ts - 3600}}
        servis = {"ad": "aktar.service", "tetikli": True, "zaman": self.ts}
        is_ = {"zamanlayici": "aktar.timer", "zamanlayici_durum": "active", "servis": "aktar.service",
               "durum": "failed", "sonuc": "exit-code", "cikis": 3, "son_bitis": self.ts, "sonraki": self.ts + 1200}
        with patch.object(app, "telegram_gonder", return_value=True) as gonder:
            self.rapor(servisler=[servis], isler=[is_])
            app.alarm_turu()
            g = app.panel()["sunucular"][0]["servis_gruplari"]
            self.assertEqual((g["yeni"], g["bekliyor"]), ([], ["aktar"]))
            self.assertEqual(app.kalici["alarmlar"], {})
            # Çalışırken ve yeniden beklerken kapanıp açılmaz; 36 saati aşınca tek özet alarmı kalır.
            self.ts += 37 * 3600
            self.rapor(servisler=[servis], isler=[is_])
            app.alarm_turu()
            self.assertEqual(list(app.kalici["alarmlar"]), ["is:kale:aktar"])
            self.assertIn("kaynak dosya bekleniyor", app.kalici["alarmlar"]["is:kale:aktar"]["metin"])
            self.rapor(servisler=[], isler=[dict(is_, durum="activating", sonuc="success")])
            app.alarm_turu()
            self.assertEqual(list(app.kalici["alarmlar"]), ["is:kale:aktar"])
            # Başka bir çıkış kodu gerçek hatadır.
            self.rapor(servisler=[servis], isler=[dict(is_, cikis=1)])
            app.alarm_turu()
            self.assertIn("servis:kale:aktar", app.kalici["alarmlar"])
            gonder.assert_not_called()
            self.rapor(servisler=[], isler=[dict(is_, durum="inactive", sonuc="success", cikis=0, son_bitis=self.ts)])
            app.alarm_turu()
            self.assertEqual(app.kalici["alarmlar"], {})

    def test_gozlenemeyen_disk_iyilesmis_sayilmaz(self):
        with patch.object(app, "telegram_gonder", return_value=True) as gonder:
            self.rapor(diskler=[{"yol": "/", "bos_gb": 120, "yuzde": 75},
                                {"yol": "/data", "bos_gb": 3, "yuzde": 99}])
            app.alarm_turu()
            self.rapor()
            app.alarm_turu()
            self.assertIn("disk:kale:/data", app.kalici["alarmlar"])
            self.assertEqual(app.panel()["seyir"]["hafta"]["kapanan"], 0)
            gonder.assert_called_once()
            self.rapor(diskler=[{"yol": "/", "bos_gb": 120, "yuzde": 75},
                                {"yol": "/data", "bos_gb": 72, "yuzde": 78}])
            app.alarm_turu()
            self.assertEqual(app.kalici["alarmlar"], {})
            self.assertEqual(gonder.call_count, 2)

    def test_yetersiz_site_verisi_ve_ozet_alarminda_dikkat(self):
        self.rapor()
        for durum in (2, 3, "NaN"):
            self.kuma(durum)
            self.assertEqual(self.istek("/api/ozet")["genel"], "dikkat")
        self.kuma(1, gun=10)
        app.alarm_turu()
        ozet = self.istek("/api/ozet")
        self.assertEqual(ozet["alarmlar"]["ozet"], 1)
        self.assertEqual(ozet["genel"], "dikkat")

    def test_kuru_deneme_gonderim_sayilmaz(self):
        self.rapor(bos=2)
        app.alarm_turu()
        self.assertIsNone(app.kalici["alarmlar"]["disk:kale:/"]["gonderim"])
        self.assertIsNone(app.teslim())
        self.ag.assert_not_called()
        with patch.object(app, "telegram_gonder", return_value=True) as gonder:
            app.alarm_turu()
            gonder.assert_called_once()
        self.assertEqual(app.kalici["alarmlar"]["disk:kale:/"]["gonderim"], self.ts)

    def test_site_iki_kontrol_ve_gozlem_kesintisi(self):
        with patch.object(app, "telegram_gonder", return_value=True) as gonder:
            self.kuma(0)
            app.alarm_turu()
            gonder.assert_not_called()
            self.kuma(0)
            app.alarm_turu()
            self.assertEqual(app.kalici["alarmlar"]["site:Magaza"]["seviye"], "kritik")
            app.durum["siteler"]["hata"] = "ölçüm yok"
            app.alarm_turu()
            self.kuma(2)
            app.alarm_turu()
            self.assertEqual(gonder.call_count, 1)
            self.assertIn("site:Magaza", app.kalici["alarmlar"])
            self.kuma(1)
            app.alarm_turu()
            self.assertEqual(gonder.call_count, 2)
            self.assertNotIn("site:Magaza", app.kalici["alarmlar"])
            self.istemci.assert_not_called()

    def test_site_serisi_sinirli(self):
        for _ in range(200):
            app.site_kaydet([{"ad": "A", "durum": 1, "yanit_ms": 55}])
        self.assertEqual(len(app.kalici["site_seri"]["A"]), 180)

    def test_telegram_teslim_yalniz_api_onayiyla(self):
        app.kalici["giden"] = [{"ts": self.ts - 120, "durum": "gitti"}]
        with patch.object(app, "TELEGRAM_CHAT_ID", "ornek"), patch.object(app, "gizli_oku", return_value="ornek"):
            self.ag.side_effect = [BytesIO(b'{"ok":false}'), BytesIO(b'{"ok":true}'),
                                   BytesIO(b'{"ok":true,"result":{"message_id":123}}')]
            for _ in range(2):
                self.assertFalse(app.telegram_gonder("Deneme"))
                self.assertEqual(self.istek("/saglik")["son_basarili_telegram_ts"], self.ts - 120)
            self.assertTrue(app.telegram_gonder("Deneme"))
            self.assertEqual(self.istek("/saglik")["son_basarili_telegram_ts"], self.ts)
            self.assertEqual(self.istek("/api/panel")["teslim"], self.ts)

    def test_pazartesi_ozeti_tek_sefer(self):
        self.k["gunluk_ozet_saat"] = 9
        self.rapor()
        self.kuma(1)
        with patch.object(app, "telegram_gonder", return_value=True) as gonder:
            app.alarm_turu()
            app.alarm_turu()
            gonder.assert_called_once()
            self.assertIn("7 günlük Kordon özeti", gonder.call_args.args[0])


if __name__ == "__main__":
    unittest.main()
