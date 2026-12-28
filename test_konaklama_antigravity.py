"""Synthetic regression fixtures for independent five-scenario accommodation audit."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from local_radar.classify import siniflandir
from local_radar import konaklama_match as match
from local_radar.konaklama_queue import category


def entry(name, kind="Otel", point=None, province="Antalya", district="Kaş", **extra):
    row = dict(name=name, category=kind, province=province, district=district, **extra)
    if point is not None:
        row.update(lat=point[0], lon=point[1])
    return row


class AuditRegressionTest(unittest.TestCase):
    def run_match(self, candidate, reference):
        with tempfile.TemporaryDirectory() as temp:
            a, b = Path(temp) / "a.json", Path(temp) / "b.json"
            a.write_text(json.dumps(candidate, ensure_ascii=False), encoding="utf-8")
            b.write_text(json.dumps(reference, ensure_ascii=False), encoding="utf-8")
            with patch("socket.create_connection", side_effect=AssertionError("network forbidden")), \
                    patch("webbrowser.open", side_effect=AssertionError("browser forbidden")):
                report = match.run(a, b, "synthetic", "synthetic", authorized=True)
            self.assertTrue(report["private_local_only"])
            for row in report["results"]:
                self.assertFalse(any(row[k] for k in ("identity_verified", "location_verified",
                                                     "source_link_verified", "route_eligible")))
            return report["results"]

    def test_classifier_excludes_non_lodging_without_breaking_other_categories(self):
        for name, kind in [
            ("Çınar Apartmanı", "Apartman kompleksi"),
            ("Pati Köpek Oteli", "Evcil hayvan pansiyonu"),
            ("Ege Otel Ekipmanları", "Toptancı"),
            ("Özel Yıldız Kız Öğrenci Apartı", "Öğrenci konutu"),
        ]:
            with self.subTest(name=name):
                self.assertNotEqual(siniflandir(name, kind, ""), ("Diğer", "Konaklama"))
        for name, kind in [
            ("Mavi Apart Otel", "Apart"),
            ("Pati Evcil Hayvan Dostu Otel", "Otel"),
            ("Deniz Oteli", "Otel"),
            ("Kaş Öğretmenevi", "Öğretmenevi"),
        ]:
            self.assertEqual(siniflandir(name, kind, ""), ("Diğer", "Konaklama"))
        self.assertEqual(siniflandir("Ege Otel Ekipmanları", "Toptancı", ""),
                         ("Alışveriş", "Market, Fırın, Kasap"))
        self.assertEqual(siniflandir("Pati Köpek Oteli", "Evcil hayvan pansiyonu", ""),
                         ("Diğer", "Evcil Hayvan"))
        self.assertEqual(siniflandir("Mavi Otel Restoranı", "Restoran", ""), ("Restoran", "Restoran"))
        self.assertEqual(siniflandir("Mavi Kafe", "Kafe", ""), ("Kafe & Kahvaltı", "Kafe"))
        self.assertEqual(siniflandir("Tarih Müzesi", "Müze", ""), ("Gezilecek yerler", "Gezi ve doğa"))

    def test_matching_scope_and_ambiguous_restaurant(self):
        rows = [entry("Mavi Otel Restoranı"), entry("Pati Köpek Oteli"),
                entry("Ege Otel Ekipmanları"), entry("Özel Kız Öğrenci Apartı", "Apart"),
                entry("Garnizon Misafirhanesi", "Misafirhane"), entry("Çınar Apartmanı", "Apart"),
                entry("Mavi Apart Otel", "Apart"), entry("Pati Evcil Hayvan Dostu Otel"),
                entry("Kaş Öğretmenevi", "Öğretmenevi"), entry("Deniz Oteli"), entry("Bilinmeyen", "Belirsiz")]
        out = self.run_match(rows, [entry("Başka Tesis")])
        self.assertEqual([r["state"] for r in out], ["manual_review"] + ["excluded"] * 5
                         + ["no_match"] * 4 + ["manual_review"])
        self.assertTrue(out[0]["review_required"])
        self.assertTrue(out[-1]["review_required"])
        for word in ("Polisevleri", "Öğrenci Apartı", "Garnizon Misafirhanesi", "Askerî Misafirhane"):
            self.assertIsNone(category(word))
        self.assertEqual(category("Öğretmenevi"), "Öğretmenevi")

    def test_short_alias_never_escapes_review(self):
        loc = (36.2, 29.64)
        a, b = entry("Mavi Otel", point=loc), entry("Mavi Hotel", point=loc)
        for candidates, references in [([a,b],[a]), ([a],[a,b]), ([a],[b])]:
            out = self.run_match(candidates, references)
            self.assertTrue(all(r["state"] == "manual_review" and r["review_required"] for r in out))

    def test_conflicting_branch_numbers_and_blocks(self):
        for left, right in [("Grand Panorama Otel 2", "Grand Panorama Otel 1"),
                            ("Grand Antalya Otel A Blok", "Grand Antalya Otel B Blok")]:
            for a, b in [(None,None), ((36.2,29.64),(36.20135,29.64))]:
                result, = self.run_match([entry(left, point=a)], [entry(right, point=b)])
                self.assertEqual(result["state"], "manual_review")
                self.assertTrue(result["review_required"])
                self.assertEqual(result["reason"], "different_branch_markers")

    def test_nearby_brands_and_missing_token(self):
        fixtures = [
            ("Sultanahmet Ada Butik Otel", "Sultanahmet Ata Butik Otel",
             (41.0055,28.9760), (41.0062,28.9765), "İstanbul", "Fatih"),
            ("Kuşadası Grand Thermal Resort & Spa", "Kuşadası Royal Thermal Resort & Spa",
             (37.8560,27.2580), (37.8572,27.2592), "Aydın", "Kuşadası"),
            ("Kervansaray Otel", "Kervansarayi Otel", (36.8841,30.7056),
             (36.8841,30.7056), "Antalya", "Kaş"),
        ]
        for left,right,a,b,province,district in fixtures:
            result, = self.run_match([entry(left, point=a, province=province, district=district)],
                                     [entry(right, point=b, province=province, district=district)])
            self.assertEqual(result["state"], "manual_review")
            self.assertTrue(result["review_required"])
            self.assertEqual(result["suggestions"][0]["evidence"]["coordinates"], "near_unverified")
        # Nearby but dissimilar facilities are not matched or suggested.
        a = entry("Kervansaray Otel", point=(36.8841,30.7056))
        b = entry("Mimoza Otel", point=(36.8841,30.7056))
        result, = self.run_match([a],[b])
        self.assertEqual(result["state"], "no_match")
        self.assertEqual(result["suggestions"], [])

    def test_nearby_cells_bounds_and_provider_namespace(self):
        a = entry("Kervansaray Otel", point=(36.8841,30.7056), id="same")
        b = entry("Kervansarayi Otel", point=(36.8841,30.7056), id="same")
        # Dense cells stop rather than silently return no_match or compare quadratically.
        with patch.object(match, "NEARBY_POOL_LIMIT", 1):
            result, = self.run_match([a],[b,entry("Mimoza", point=(36.8841,30.7056))])
            self.assertEqual(result["state"], "manual_review")
        with patch.object(match, "MAX_NEARBY_CHECKS", 0):
            result, = self.run_match([a],[b])
            self.assertEqual(result["state"], "manual_review")
        # Same coords don't cross province/district when name blocking is absent.
        b["district"] = "Muratpaşa"
        result, = self.run_match([a],[b])
        self.assertEqual(result["state"], "manual_review")  # reported same-provider ID => review
        self.assertEqual(result["suggestions"], [])
        b.pop("id")
        result, = self.run_match([a],[b])
        self.assertEqual(result["state"], "no_match")


if __name__ == "__main__":
    unittest.main()
