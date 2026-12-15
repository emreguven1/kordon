"""GitHub veri sınırı, zaman penceresi ve kayıp rapor senaryoları."""
import json
from unittest import TestCase
from unittest.mock import patch

import app
import repo_sync


class Devriye(TestCase):
    def setUp(self):
        self.now = 1_800_000_000
        self.repo = "ornek/api"
        self.row = {"pr": 3, "push": "2026-11-22T10:01:33Z", "commit": "2026-11-21T11:02:14Z",
                    "kontrol": "SUCCESS", "dil": "Python", "arsiv": False}
        self.doc = {"ts": self.now, "liste": {self.repo: self.row, "haric": self.row}}
        self.enterContext(patch.object(app, "durum", {"sunucular": {}}))
        self.enterContext(patch.object(app.time, "time", return_value=self.now))
        self.enterContext(patch.object(app, "json_oku", side_effect=lambda path, default:
                                        [{"repo": self.repo}] if path.endswith("repolar.json") else self.doc))
        self.enterContext(patch.object(app, "github_tokenlari", return_value=["ornek"]))
        self.git = self.enterContext(patch.object(app, "github_get", side_effect=AssertionError("Ağ kullanılmaz")))

    def test_yalniz_izinli_alanlar(self):
        response = {"r0": {"nameWithOwner": self.repo, "description": "gönderme",
                           "pullRequests": {"totalCount": 4, "title": "gönderme"},
                           "defaultBranchRef": {"target": {"committedDate": self.row["commit"],
                                                           "statusCheckRollup": {"state": "SUCCESS"}}}},
                    "r1": {"nameWithOwner": "someone/another"}}
        out = repo_sync.summary(response, (self.repo,))
        self.assertEqual(list(out["liste"]), [self.repo])
        self.assertNotIn("gönderme", json.dumps(out, ensure_ascii=False))
        self.assertEqual(out["liste"][self.repo]["pr"], 4)
        self.assertEqual(out["liste"][self.repo]["kontrol"], "SUCCESS")

    def test_ozet_varsa_yeniden_sorgulama_yok(self):
        app.repolari_guncelle()
        self.git.assert_not_called()
        repos = app.durum["repolar"]
        self.assertEqual(len(repos["liste"]), 1)
        self.assertEqual(repos["erisimsiz"], 0)
        self.assertEqual(repos["liste"][0]["son_commit"], self.row["commit"])
        self.assertIn("3 açık PR", app.m_repolar())

    def test_bayat_olcum_uyarisi(self):
        self.doc["ts"] -= 3600
        self.git.side_effect = TimeoutError
        app.repolari_guncelle()
        self.assertIn("Eski ölçüm", app.m_repolar())
        self.assertEqual(app.durum["repolar"]["liste"][0]["olcum_ts"], self.doc["ts"])

    def test_ana_kaynak_geri_gelince(self):
        self.doc["ts"] -= 7200
        self.git.side_effect = None
        self.git.return_value = {"pushed_at": "2026-12-02T04:00:00Z"}
        app.repolari_guncelle()
        repo = app.durum["repolar"]["liste"][0]
        self.assertEqual(repo["kaynak"], "sunucu")
        self.assertGreater(repo["olcum_ts"], repo["ozet_ts"])

    def test_sure_ve_bicim_sinirlari(self):
        for age in (-200, 604801):
            self.doc["ts"] = self.now-age
            self.assertEqual(app.yerel_ozet(self.now), ({},None))
        for row in (None, [], {"pr":-1}, {"pr":True}, {"pr":0,"push":"bugün"}):
            self.assertIsNone(app.repo_detay(row))
        self.assertIsNone(app.repo_detay({"pr": 1, "kontrol":"unknown"})["kontrol"])

    def test_tam_ve_kismi_donem(self):
        events = [{"ts": self.now-age, "tur": tur} for age,tur in
                  [(45,"acildi"), (3650,"kapandi"), (40000,"acildi")]]
        data = {"seyir":{"baslangic":self.now-48000,"olaylar":events}}
        reports = app.devir_ozeti(data, self.now)
        self.assertFalse(reports["1"]["kismi"])
        self.assertEqual(reports["1"]["kapanan"],0)
        self.assertEqual(reports["8"]["kapanan"],1)
        self.assertEqual(reports["24"]["acilan"],2)
        self.assertTrue(reports["24"]["kismi"])

    def test_eksik_sunucu_gecmisi_korunur(self):
        key = "is:kale:aktar"
        with patch.object(app,"kalici",{"disk_gecmis":{"kale":{}}, "son_basari":{},
                                      "alarmlar":{key:{}}, "site_dusus":{}}), patch.object(app,"kurallar",return_value=app.VARSAYILAN_KURAL), patch.object(app,"SURUYOR",set()):
            app.durum["siteler"] = {"liste":[],"hata":None}
            app.kosullar()
            self.assertIn(key,app.SURUYOR)
            self.assertEqual(app.oneriler({},[],app.durum["siteler"])[0]["yol"],"devir")
