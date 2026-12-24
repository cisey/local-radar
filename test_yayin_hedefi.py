"""Yayın yönlendirme testleri; hiçbir ağ bağlantısı veya veri yayını yapmaz."""
import os
import tempfile
import unittest
from unittest.mock import Mock

from yayin_hedefi import ayarlari_tasi, depo_yolunu_bul, dogrula, YEMEK_DEPO, YEMEK_SITE


class YayinHedefiTest(unittest.TestCase):
    def test_eski_hedefler_kisisel_ayarlari_korur(self):
        for eski in ("https://github.com/cisey/LocalRadar.git",
                     "git@github.com:cisey/lezzet-atlasi.git",
                     "ssh://git@github.com/cisey/LocalRadar"):
            with self.subTest(eski=eski):
                d = {"github_depo": eski, "site_adresi": "http://cisey.github.io/LocalRadar/",
                     "paralel_sayisi": 1, "depo_alt_klasor": "rehberler"}
                sonuc = ayarlari_tasi(d)
                self.assertEqual(sonuc["github_depo"], YEMEK_DEPO)
                self.assertEqual(sonuc["site_adresi"], YEMEK_SITE)
                self.assertEqual(sonuc["paralel_sayisi"], 1)
                self.assertEqual(d["github_depo"], eski)
                self.assertEqual(ayarlari_tasi(sonuc), sonuc)

    def test_ozel_hedef_degisikligi_yok(self):
        ayar = {"github_depo": "https://github.com/other/LocalRadar.git",
                "site_adresi": "https://example.org"}
        self.assertEqual(ayarlari_tasi(ayar), ayar)
        ayar = dict(ayar, github_depo="https://github.com/cisey/localradar")
        self.assertEqual(ayarlari_tasi(ayar)["site_adresi"], "https://example.org")

    def test_kardes_yol_ve_acik_ayar(self):
        with tempfile.TemporaryDirectory() as tmp:
            kok = os.path.join(tmp, "local-radar")
            self.assertEqual(depo_yolunu_bul(kok, {"github_depo": YEMEK_DEPO}),
                             os.path.join(tmp, "yemek"))
            self.assertEqual(depo_yolunu_bul(kok, {"github_depo": YEMEK_DEPO,
                                                  "depo_klasoru": "../custom"}),
                             os.path.join(tmp, "custom"))
            self.assertEqual(depo_yolunu_bul(kok, {"github_depo": "https://github.com/a/b.git"}),
                             os.path.join(kok, "b"))

    def test_git_guvenlik_kontrolleri(self):
        with tempfile.TemporaryDirectory() as tmp:
            os.mkdir(os.path.join(tmp, ".git"))
            sonuc = {
                ("rev-parse", "--show-toplevel"): tmp,
                ("remote", "get-url", "--all", "origin"): "git@github.com:cisey/yemek.git",
                ("remote", "get-url", "--push", "--all", "origin"): YEMEK_DEPO,
                ("symbolic-ref", "--short", "HEAD"): "main",
                ("rev-parse", "--abbrev-ref", "--symbolic-full-name", "@{u}"): "origin/main",
                ("rev-list", "--count", "@{u}..HEAD"): "0",
                ("status", "--porcelain", "--untracked-files=normal"): "",
            }
            def denetle(degisiklik=None):
                cevap = dict(sonuc)
                cevap.update(degisiklik or {})
                git = Mock(side_effect=lambda args, **kw: (0, cevap[tuple(args)]))
                return dogrula(tmp, YEMEK_DEPO, git)

            self.assertEqual(denetle(), "main")
            for komut, deger in (
                (("rev-parse", "--show-toplevel"), os.path.dirname(tmp)),
                (("remote", "get-url", "--all", "origin"), "https://github.com/cisey/LocalRadar.git"),
                (("remote", "get-url", "--push", "--all", "origin"), "https://github.com/cisey/lezzet-atlasi.git"),
                (("remote", "get-url", "--push", "--all", "origin"), YEMEK_DEPO + "\n" + YEMEK_DEPO),
                (("symbolic-ref", "--short", "HEAD"), "dev"),
                (("rev-parse", "--abbrev-ref", "--symbolic-full-name", "@{u}"), "other/main"),
                (("rev-list", "--count", "@{u}..HEAD"), "1"),
                (("status", "--porcelain", "--untracked-files=normal"), " M data/iller/Test.json"),
            ):
                with self.subTest(komut=komut, deger=deger):
                    with self.assertRaises(RuntimeError):
                        denetle({komut: deger})

    def test_bos_hedef_ve_depo_olmayan_yol(self):
        with tempfile.TemporaryDirectory() as tmp:
            git = Mock()
            with self.assertRaises(RuntimeError):
                dogrula(tmp, "", git)
            with self.assertRaises(RuntimeError):
                dogrula(tmp, YEMEK_DEPO, git)
            git.assert_not_called()


if __name__ == "__main__":
    unittest.main()
