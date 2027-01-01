"""Offline synthetic regressions for LR-01 and LR-02 (no browser or source network)."""
import csv
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from openpyxl import load_workbook
from local_radar import config, pipeline, render, storage
from test_scan_resume import PLAN, card, offline

GOOD = "https://www.google.com/maps/place/Test/data=!1s0x1:0x10?hl=tr"
GOOD_URLS = [GOOD, "https://www.google.com/maps/search/Test+Yer",
             "https://google.com/maps?cid=123", "https://maps.google.com/?q=Test",
             "https://www.google.com.tr/maps/place/Ankara"]
BAD_URLS = ["=1+1", "javascript:/*synthetic*/0", "data:text/plain,synthetic", "file:///tmp/test",
            "//www.google.com/maps/place/Test", "http://www.google.com/maps/place/Test",
            "https://www.google.com.invalid/maps/place/Test",
            "https://www.google.com@invalid.example/maps/place/Test",
            "https://user@www.google.com/maps/place/Test",
            "https://www.google.com:8443/maps/place/Test",
            "https://www.google.com/url?q=https://example.invalid",
            "https://www.google.com/maps/place/%2e%2e/%2e%2e/url?q=synthetic",
            "https://www.google.com/maps/place/Test\\..\\..\\url",
            "https://www.google.com/maps/place/%2f..%2f..%2furl",
            "https://www.google.com/maps/place/Test\n", " https://www.google.com/maps/place/Test"]
FORMULAS = ["=1+1", "+1+1", "-1+1", "@SUM(1,1)", " \t=1+1", "\n1+1", "\r+1", "＝1+1", "\ufeff=1+1"]


def row(name, link=GOOD):
    return {"Yer": name, "İlçe": "Test", "Mahalle": "Merkez", "Bölüm": "Kebap & Et",
            "Grup": "Kebap", "Tür": "Kebapçı", "Puan": 4.5, "Yorum Sayısı": 12,
            "Güvenilir Skor": 4.1, "Enlem": 40.7, "Boylam": 30.2, "Harita Linki": link}


def item(name, link):
    return {"n": name, "c": "Test", "m": "Merkez", "p": "4,7", "y": 120,
            "u": 0, "s": 4.6, "t": "Kebapçı", "A": "Yemek", "S": "Döner & Kebap",
            "l": link, "e": 40.7, "b": 30.2}


class ExportSecurityTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.cwd = Path.cwd()
        os.chdir(self.tmp.name)
        self.addCleanup(self.tmp.cleanup)
        self.addCleanup(os.chdir, self.cwd)

    def test_xlsx_strings_are_literal_and_numeric_cells_stay_numeric(self):
        rows = [dict(row(s), Adres=s, Telefon=s, Web=s) for s in FORMULAS + ["Normal yer", "#REF!"]]
        storage.xlsx_yaz(rows, "safe.xlsx", storage.HAVUZ_ALANLAR)
        with self.subTest("roundtrip"):
            book = load_workbook("safe.xlsx", data_only=False)
            self.addCleanup(book.close)
            sheet = book.active
            # XML 1.0 parsers normalize CR/CRLF to LF; some openpyxl
            # writers instead encode CR as a character reference. Neither
            # changes the requirement that the cell remain a literal string.
            def normalized_text(value):
                return value.replace("\r\n", "\n").replace("\r", "\n")

            for i, original in enumerate(rows, 2):
                with self.subTest(text=original["Yer"]):
                    self.assertEqual(normalized_text(sheet.cell(i, 1).value), normalized_text(original["Yer"]))
                    self.assertEqual(sheet.cell(i, 1).data_type, "s")
                    self.assertEqual(sheet.cell(i, 6).value, 4.5)
                    self.assertEqual(sheet.cell(i, 6).data_type, "n")
                    for field in ("Adres", "Telefon", "Web"):
                        cell = sheet.cell(i, storage.HAVUZ_ALANLAR.index(field) + 1)
                        self.assertEqual((normalized_text(cell.value), cell.data_type),
                                         (normalized_text(original[field]), "s"))
            self.assertTrue(all(c.data_type != "f" for cells in sheet for c in cells))

    def test_csv_formula_like_strings_neutralized_without_mutating_json(self):
        rows = [row(s) for s in FORMULAS + ["Normal yer", 'Virgül, "tırnak"']]
        storage.csv_yaz(rows, "safe.csv")
        storage.json_yaz(rows, "raw.json")
        with open("safe.csv", encoding="utf-8-sig", newline="") as stream:
            exported = list(csv.DictReader(stream))
        for i, original in enumerate(FORMULAS):
            with self.subTest(text=original):
                self.assertEqual(exported[i]["Yer"], "'" + original)
                self.assertEqual(exported[i]["Puan"], "4.5")
        self.assertEqual([r["Yer"] for r in exported[-2:]], ["Normal yer", 'Virgül, "tırnak"'])
        self.assertEqual([r["Yer"] for r in json.loads(Path("raw.json").read_text())], [r["Yer"] for r in rows])
        self.assertEqual([r["Yer"] for r in rows], FORMULAS + ["Normal yer", 'Virgül, "tırnak"'])

    def test_excluded_csv_neutralizes_external_place_name(self):
        synthetic = dict(card(1), ad="=1+1", metin="Kalıcı olarak kapalı")
        with offline(), patch.object(config, "DOSYA_ELENENLER", "excluded.csv"):
            rows, _ = pipeline.kayitlari_hazirla([synthetic], PLAN, min_puan=6, mahalle_aktif=False)
        self.assertEqual(rows, [])
        with open("excluded.csv", encoding="utf-8-sig", newline="") as stream:
            exported = list(csv.DictReader(stream))
        self.assertEqual(exported[0]["Yer"], "'=1+1")

    def test_xlsx_links_are_clickable_only_for_allowed_maps_urls(self):
        rows = [row(f"Good {i}", link) for i, link in enumerate(GOOD_URLS)]
        rows += [row(f"Bad {i}", link) for i, link in enumerate(BAD_URLS)]
        storage.xlsx_yaz(rows, "links.xlsx")
        book = load_workbook("links.xlsx", data_only=False)
        self.addCleanup(book.close)
        sheet = book.active
        link_col = storage.ALANLAR.index("Harita Linki") + 1
        for i, original in enumerate(rows, 2):
            c = sheet.cell(i, link_col)
            self.assertEqual(c.value, original["Harita Linki"])
            if original["Yer"].startswith("Good"):
                self.assertIsNotNone(c.hyperlink)
                self.assertEqual(c.hyperlink.target, original["Harita Linki"])
            else:
                self.assertIsNone(c.hyperlink, original["Harita Linki"])
                self.assertEqual(c.data_type, "s")

    def test_public_guide_omits_unsafe_urls_and_keeps_valid_rows(self):
        rows = [row(f"Good {i}", link) for i, link in enumerate(GOOD_URLS)]
        rows += [row(f"Bad {i}", link) for i, link in enumerate(BAD_URLS)]
        actual = render.rehber_verisi_hazirla(rows)
        self.assertEqual({x["l"] for x in actual["I"]}, set(GOOD_URLS))
        # Raw URLs remain visible in private JSON for manual review.
        self.assertTrue(all(r.get("İnceleme") == storage.UNSAFE_MAP_URL for r in rows[len(GOOD_URLS):]))
        storage.kml_yaz(rows, "public.kml")
        kml = Path("public.kml").read_text()
        self.assertEqual(kml.count("<Placemark>"), len(GOOD_URLS))
        self.assertNotIn("Bad ", kml)
        storage.json_yaz(rows, "private.json")
        self.assertEqual({x["Harita Linki"] for x in json.loads(Path("private.json").read_text())},
                         set(GOOD_URLS + BAD_URLS))

    def test_legacy_and_popular_export_do_not_bypass_url_validation(self):
        # Distinct trusted URLs so existing duplicate/conflict rules are not the reason for filtering.
        items = [item(f"Good {i}", f"https://www.google.com/maps/place/Good{i}") for i in range(7)]
        items += [item(f"Bad synthetic {i}", link) for i, link in enumerate(BAD_URLS)]
        source = {"O": {"Yemek": ["Döner & Kebap"]}, "I": items}
        html = render.render_rehber(source, "Sentetik")
        legacy = json.JSONDecoder().raw_decode(html.split("const V=", 1)[1])[0]
        self.assertEqual({x["n"] for x in legacy["I"]}, {x["n"] for x in items[:7]})
        popular = render.populer_sayfa(source, "Test.html", ad="Test")
        self.assertIsNotNone(popular)
        self.assertIn("https://www.google.com/maps/place/", popular)
        self.assertNotIn("Bad synthetic", popular)
        self.assertNotIn("javascript:", popular)


if __name__ == "__main__":
    unittest.main()
