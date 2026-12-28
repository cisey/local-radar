"""Synthetic category review fixtures, source/report integrity and CLI guards."""
import csv
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from local_radar import konaklama_category_review as cat
from local_radar import konaklama_match as match


def row(name, provider, i, **kwargs):
    out = dict(id=f"fake-{i}", name=name, category=provider, province="Sakarya",
               district="Sapanca", confidence="0.8", sources="Overture;synthetic",
               licenses="CDLA-Permissive-2.0", release="2026-12-16.0")
    out.update(kwargs)
    return out


class CategoryReviewTest(unittest.TestCase):
    def test_source_aware_signals_and_compounds(self):
        cases = [
            ("Örnek Bungalov", "cabin", "Bungalov"),
            ("Örnek Villaları", "holiday_rental_home", "Villa"),
            ("Örnek Dağ Evi", "mountain_hut", "Dağ evi"),
            ("Güneş Pansiyonu", "inn", "Pansiyon"),
            ("Güneş Apart Otel", "holiday_rental_home", "Apart"),
            ("Güneş Apart Hotel", "service_apartment", "Apart"),
            ("Güneş Butik Otel", "lodging", "Butik otel"),
            ("Güneş Tiny House", "cabin", "Tiny House"),
            ("Güneş Tatil Köyü", "resort", "Tatil köyü"),
            ("Güneş Kamp & Karavan", "campground", "Kamp / karavan"),
            ("Güneş Öğretmenevi", "lodging", "Öğretmenevi"),
            ("Güneş Hostel", "lodging", "Hostel"),
        ]
        for name, provider, expected in cases:
            with self.subTest(name=name):
                self.assertEqual(cat.propose(name, provider)[0], expected)

    def test_mixed_weak_and_scope_held(self):
        cases = [
            ("Villa Otel", "inn", "multiple_category_signals"),
            ("Örnek Pansiyon & Apart", "bed_and_breakfast", "multiple_category_signals"),
            ("Örnek Otel & Restorant", "bed_and_breakfast", "mixed_business_signals"),
            ("Örnek Çadır Kamp ve Kafe", "campground", "mixed_business_signals"),
            ("Örnek Restaurant & Cafe", "ski_resort", "mixed_business_signals"),
            ("Örnek Kız Pansiyonu", "lodging", "mixed_business_signals"),
            ("Güneş Villa", "cabin", "provider_type_conflict_or_unsupported"),
            ("Bilinmeyen Marka", "holiday_rental_home", "no_explicit_name_signal"),
            ("Örnek Köpek Oteli", "lodging", "excluded_scope"),
            ("Örnek Apartmanı", "hotel", "excluded_scope"),
            ("Özel Kız Öğrenci Apartı", "lodging", "excluded_scope"),
            ("Örnek Garnizon Misafirhanesi", "lodging", "excluded_scope"),
            ("Güneş Villa", "ski_resort", "provider_type_conflict_or_unsupported"),
        ]
        for name, provider, reason in cases:
            with self.subTest(name=name):
                self.assertEqual(cat.propose(name, provider)[:2], (None, reason))

    def fixture(self, root):
        a = root / "source.csv"
        b = root / "osm.json"
        entries = [row("Güneş Bungalov", "cabin", 1), row("Mavi Villa", "lodging", 2),
                   row("Örnek Otel & Restorant", "lodging", 3), row("Güneş Villa", "cabin", 4),
                   row("Örnek Apartmanı", "hotel", 5), row("Deniz Otel", "hotel", 6),
                   row("=Örnek Villa", "lodging", 7), row("Zambak Villa", "lodging", 8, licenses="unknown"),
                   row("Akasya", "lodging", 9)]
        with a.open("w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=list(entries[0])); w.writeheader(); w.writerows(entries)
        b.write_text(json.dumps([dict(id="osm:node:fake", name="Bambaşka Tesis", category="Otel",
                                      province="Sakarya", district="Sapanca")]), encoding="utf-8")
        data = match.run(a, b, "synthetic", "synthetic", authorized=True)
        p = root / "comparison.json"
        p.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        return a, p, data

    def test_report_preserves_state_and_safe_csv(self):
        with tempfile.TemporaryDirectory() as t:
            root = Path(t)
            a, p, original = self.fixture(root)
            before = a.read_bytes(), p.read_bytes()
            with patch("socket.create_connection", side_effect=AssertionError("network forbidden")), patch("webbrowser.open", side_effect=AssertionError("browser forbidden")):
                summary, rows = cat.review(a, p, authorized=True)
                folder = cat.export(summary, rows, root / "private")
            self.assertEqual(summary["unchanged_comparison_counts"], original["counts"])
            self.assertEqual(summary["suggestion_count"], 3)
            self.assertEqual(summary["unresolved_count"], 4)
            self.assertTrue(all(r["review_required"] and r["match_state"] == "manual_review" for r in rows))
            self.assertTrue(all(not r[k] for r in rows for k in ("category_verified","identity_verified","location_verified","source_link_verified","route_eligible","publish_eligible")))
            self.assertNotIn("Örnek Apartmanı", {r["name"] for r in rows})
            self.assertNotIn("Deniz Otel", {r["name"] for r in rows})
            output = list(csv.DictReader(io.StringIO((folder/"category-review.csv").read_text(encoding="utf-8-sig"))))
            self.assertTrue(any(r["name"].startswith("'=") for r in output))
            self.assertEqual(before, (a.read_bytes(), p.read_bytes()))

    def test_integrity_fail_closed(self):
        with tempfile.TemporaryDirectory() as t:
            root = Path(t)
            a, p, valid = self.fixture(root)
            with self.assertRaises(ValueError): cat.review(a, p)
            for k, value in [("identity_verified", True), ("review_required", False), ("name", "Invented"), ("candidate_row", 2), ("state", "no_match")]:
                data = json.loads(json.dumps(valid))
                data["results"][0][k] = value
                p.write_text(json.dumps(data), encoding="utf-8")
                with self.subTest(field=k), self.assertRaises(ValueError):
                    cat.review(a, p, authorized=True)
            p.write_text(json.dumps(valid), encoding="utf-8")
            a.write_text(a.read_text(encoding="utf-8") + "\n", encoding="utf-8")
            with self.assertRaises(ValueError): cat.review(a, p, authorized=True)

    def test_actual_cli_entrypoint(self):
        with tempfile.TemporaryDirectory() as t:
            root = Path(t)
            a, p, _ = self.fixture(root)
            args = [sys.executable, "-B", "-m", "local_radar.konaklama_category_review",
                    str(a), str(p), "--output", str(root/"out")]
            denied = subprocess.run(args, capture_output=True, text=True, timeout=15)
            self.assertEqual(denied.returncode, 2)
            ok = subprocess.run(args + ["--authorized-local-use"], capture_output=True, text=True, timeout=15)
            self.assertEqual(ok.returncode, 0, ok.stderr)
            self.assertEqual(len(list((root/"out").glob("private-*/category-review.csv"))), 1)


if __name__ == "__main__":
    unittest.main()