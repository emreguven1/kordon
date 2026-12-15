"""Yalnız yapay, yerel örnekler. python -m unittest test_seyir"""

import json
import unittest

import seyir
from seyir import GUN, HAFTA, SAAT


SIMDI = 1800000000


def seri(saat=168, tuketim=10, kalan=60):
    return [[SIMDI - i * SAAT, kalan + i * tuketim / 24] for i in reversed(range(saat + 1))]


class DiskTest(unittest.TestCase):
    def test_yetersiz_bayat_sabit_ve_bosalan(self):
        for g in ([], seri(23), seri()[::40], seri()[:-3]):
            self.assertIsNone(seyir.tahmin(g, SIMDI))
            self.assertIsNone(seyir.hiz(g, SIMDI))
        for tuketim in (0, -10, 0.01):
            g = seri(tuketim=tuketim)
            self.assertIsNone(seyir.tahmin(g, SIMDI))
            self.assertEqual(seyir.hiz(g, SIMDI), tuketim)

    def test_kisa_seri_ve_son_an_uc_degeri(self):
        g = seri(24)
        g[-1][1] = 1
        g[12][1] = 1500
        self.assertEqual(seyir.tahmin(g, SIMDI), 6.0)
        self.assertEqual(seyir.hiz(g, SIMDI), 10.0)
        self.assertEqual(seyir.tahmin(seri(kalan=0), SIMDI), 0.0)

    def test_her_gece_gecici_yedek_ve_tek_yazim(self):
        g = seri()
        for i in range(0, len(g), 24):
            for nokta in g[i:i + 3]:
                nokta[1] -= 40
        self.assertEqual(seyir.hiz(g, SIMDI), 10.0)
        self.assertEqual(seyir.tahmin(g, SIMDI), 6.0)
        g = seri(tuketim=0)
        for x in g[80:]:
            x[1] -= 30
        self.assertIsNone(seyir.tahmin(g, SIMDI))

    def test_kisa_serinin_ortasinda_kalici_adim(self):
        for saat in (24, 36, 48, 71):
            for hiz in (0, 2):
                g = seri(saat, tuketim=hiz, kalan=100)
                for x in g[saat // 2:]:
                    x[1] -= 60
                self.assertEqual(seyir.hiz(g, SIMDI), hiz)
                self.assertEqual(seyir.tahmin(g, SIMDI), 20 if hiz else None)

    def test_raporun_uc_kapasite_senaryosu(self):
        for kalan, hiz, yazim, gecici in ((86.1, 2, 0, 0), (74.3, 0.1, 25, 0), (78, 1, 15, 8)):
            g = seri(tuketim=hiz, kalan=kalan + yazim)
            for i, x in enumerate(g):
                if i >= 120:
                    x[1] -= yazim
                if i % 24 in (2, 3):
                    x[1] -= gecici
            self.assertEqual(seyir.hiz(g, SIMDI), hiz)
            self.assertAlmostEqual(seyir.tahmin(g, SIMDI), kalan / hiz, delta=0.1)

    def test_duzensiz_aralik_gercek_zaman_ve_veri_ayiklama(self):
        g = [[SIMDI - i * 3900, 60 + i * 3900 / GUN * 10] for i in reversed(range(141))]
        g += [None, [], {}, [SIMDI + 1, 0], ["", 1], [SIMDI, float("nan")],
              [SIMDI, True], [SIMDI, -1], [SIMDI - HAFTA - 1, 2]]
        g.reverse()
        self.assertEqual(seyir.hiz(g, SIMDI), 10.0)
        self.assertEqual(seyir.tahmin(g, SIMDI), 6.0)
        self.assertIsNone(seyir.tahmin([[SIMDI, 1]] * 50000, SIMDI))

    def test_eski_kayitlarla_uyum(self):
        k = {"disk_gecmis": {"veri-01": {"/": seri(360), "/arsiv": seri(1)}}}
        x = seyir.ozet(k, SIMDI)
        self.assertEqual(x["diskler"]["veri-01"]["/"], seri())
        self.assertEqual(x["hizlar"]["veri-01"], {"/": 10, "/arsiv": None})
        self.assertEqual(x["gecmis"], {})
        self.assertTrue(x["hafta"]["kismi"])
        self.assertNotIn("seyir", k)


class GecmisTest(unittest.TestCase):
    def test_veri_minimizasyonu_ve_kayip_olcumler(self):
        k = {}
        rapor = {"cpu_yuzde": 71.25, "bellek_yuzde": 47, "yuk1": 3.7, "cekirdek": 8,
                 "konteynerler": [{"ad": "gizli", "durum": "running"}, {"durum": "exited"}],
                 "diskler": [{"yol": "/", "bos_gb": 65.3}, {"yol": None}, {"yol": "/bozuk\n"}],
                 "anahtar": "gizli"}
        seyir.rapor(k, "veri-01", rapor, SIMDI)
        seyir.rapor(k, "veri-01", {"konteynerler": [], "cpu_yuzde": 0}, SIMDI + 300)
        seyir.rapor(k, "veri-01", {"cpu_yuzde": 999, "bellek_yuzde": float("inf")}, SIMDI + 600)
        yazi = json.dumps(k, allow_nan=False)
        self.assertNotIn("gizli", yazi)
        a, b, c = seyir.ozet(json.loads(yazi), SIMDI + 600)["gecmis"]["veri-01"]
        self.assertEqual(a, {"ts": SIMDI, "cpu_yuzde": 71.25, "bellek_yuzde": 47, "yuk1": 3.7,
                             "cekirdek": 8, "calisan": 1, "toplam": 2, "diskler": {"/": 65.3}})
        self.assertEqual((b["calisan"], b["cpu_yuzde"]), (0, 0))
        self.assertEqual((c["calisan"], c["cpu_yuzde"], c["bellek_yuzde"]), (None, None, None))

    def test_dilim_boyut_ve_eskime(self):
        k = {}
        for i in range(900):
            seyir.rapor(k, "veri-01", {}, SIMDI + i * 300)
        son = SIMDI + 899 * 300
        seyir.rapor(k, "veri-01", {"yuk1": 5}, son + 10)
        seyir.rapor(k, "veri-01", {"yuk1": 9}, son - 300)
        self.assertEqual(len(k["seyir"]["gecmis"]["veri-01"]), 288)
        self.assertEqual(k["seyir"]["gecmis"]["veri-01"][-1]["yuk1"], 5)
        self.assertEqual(seyir.ozet(k, son + GUN + 11)["gecmis"]["veri-01"], [])
        for i in range(100):
            seyir.rapor(k, str(i), {}, son)
        self.assertEqual(len(k["seyir"]["gecmis"]), seyir.SUNUCU_SINIR)


class OlayTest(unittest.TestCase):
    def test_kapanis_ve_haftalik_ozet(self):
        k = {"alarmlar": {"eski": {"ilk": SIMDI - 200}}}
        seyir.rapor(k, "veri-01", {}, SIMDI - HAFTA)
        seyir.olay(k, "eski", "onemli", "bitti", "kapandi", SIMDI - 100)
        seyir.olay(k, "site:a", "kritik", "site", "acildi", SIMDI - 80)
        seyir.olay(k, "site:a", "kritik", "düzeldi", "kapandi", SIMDI - 20)
        seyir.olay(k, "site:a", "kritik", "site", "acildi", SIMDI - 10)
        seyir.olay(k, "b", "ozet", "bilinmiyor", "kapandi", SIMDI)
        seyir.olay(k, "gecersiz", "ozet", "hatalı", "eksik", SIMDI)
        x = seyir.ozet(k, SIMDI)
        self.assertEqual(x["hafta"], {
            "acilan": 2, "kapanan": 3, "kritik": 2, "medyan_sure_sn": 80,
            "en_sik": [{"anahtar": "site:a", "adet": 2}],
            "kismi": False, "baslangic": SIMDI - HAFTA,
        })
        self.assertIsNone(x["olaylar"][0]["sure_sn"])
        self.assertEqual(x["olaylar"][-1]["sure_sn"], 100)
        self.assertEqual(seyir.ozet(k, SIMDI + HAFTA)["hafta"]["kapanan"], 0)
        self.assertEqual(seyir.ozet(k, SIMDI + 91 * GUN)["olaylar"], [])

    def test_gunluk_sinir_ve_kismi_hafta(self):
        k = {}
        seyir.rapor(k, "veri-01", {}, SIMDI - HAFTA)
        for i in range(620):
            seyir.olay(k, str(i), "onemli", "a\nb" * 500, "acildi", SIMDI + i)
        x = seyir.ozet(k, SIMDI + 620)
        self.assertEqual(len(k["seyir"]["olaylar"]), seyir.OLAY_SINIR)
        self.assertEqual(len(x["olaylar"]), 100)
        self.assertEqual(x["olaylar"][0]["anahtar"], "619")
        self.assertLessEqual(len(x["olaylar"][0]["metin"]), 320)
        self.assertNotIn("\n", x["olaylar"][0]["metin"])
        self.assertTrue(x["hafta"]["kismi"])
        self.assertEqual(x["hafta"]["acilan"], seyir.OLAY_SINIR)


if __name__ == "__main__":
    unittest.main()
