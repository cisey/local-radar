import csv
import tempfile
import subprocess
import sys
from unittest.mock import patch
import unittest
from pathlib import Path
from local_radar import konaklama_queue as q

class QueueTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.folder = Path(self.tmp.name)
        self.csv = self.folder / "sample.csv"
        self.state = self.folder / "queue.json"

    def write(self, header, rows):
        with self.csv.open("w", encoding="utf-8-sig", newline="") as f:
            w = csv.writer(f)
            w.writerow(header)
            w.writerows(rows)
        return self.csv

    def test_summary_aggregate_and_status(self):
        self.write(["Il", "Ilce", "Tesis_Turu", "Eslesmeyen_Aday", "Arama_Onerisi", "Durum"],
                   [["Sakarya", "Sapanca", "Otel", 3, "private-source", "private-status"],
                    ["sakarya", "sapanca", "Hotel", 2, "private-source", "private-status"],
                    ["Kocaeli", "Kandıra", "Bungalov", 4, "private-source", "private-status"],
                    ["Kocaeli", "Kandıra", "Öğrenci Yurdu", 5, "private-source", "private-status"],
                    ["Kocaeli", "Kandıra", "Polisevi", 6, "private-source", "private-status"]])
        rows, excluded = q.read_csv(self.csv)
        self.assertEqual(excluded, 11)
        self.assertEqual([r["adet"] for r in rows], [5, 4])
        self.assertEqual(len(q.filtered(rows, il="Sakarya", ilce="Sapanca", tur="Otel")), 1)
        rows[0]["durum"] = "İncelendi"
        q.save(rows, self.state)
        self.assertEqual(q.load(self.state), rows)
        self.assertNotIn("private-source", self.state.read_text(encoding="utf-8"))
        fresh, _ = q.read_csv(self.csv)
        self.assertTrue(all(r["durum"] == "Bekliyor" for r in fresh))

    def test_facility_candidate_csv_rejected(self):
        self.write(["TGA_Satir", "Sehir", "Ilce", "TesisTur", "TesisAdi", "BelgeNo", "Durum"],
                   [["1", "Kocaeli", "İzmit", "Apart Otel", "private-name", "private-123", "unmatched"],
                    ["2", "Kocaeli", "İzmit", "Otel", "private-name", "private-123", "matched"]])
        with self.assertRaises(ValueError):
            q.read_csv(self.csv)
        self.assertFalse(self.state.exists())

    def test_distinct_categories(self):
        self.write(["Il", "Ilce", "Tesis_Turu", "Eslesmeyen_Aday", "Arama_Onerisi", "Durum"],
                   [["Kocaeli", "İzmit", tur, 1, "private", "private"]
                    for tur in ("Otel", "Butik Otel", "Pansiyon", "Hostel", "Bungalov", "Dağ Evi")])
        rows, excluded = q.read_csv(self.csv)
        self.assertEqual(excluded, 0)
        self.assertEqual({r["tur"] for r in rows}, {"Otel", "Butik otel", "Pansiyon", "Hostel", "Bungalov", "Dağ evi"})
        q.save(rows, self.state)
        self.assertNotIn("private", self.state.read_text(encoding="utf-8"))

    def test_invalid_csv_and_duplicates(self):
        for records in ([["Kocaeli", "İzmit", "Otel", -1]],
                        [["../x", "İzmit", "Otel", 2]],
                        [["Kocaeli", "İzmit", "Otel", 2], ["KOCAELİ", "İZMİT", "OTEL", 2]],
                        [["Kocaeli", "İzmit", "Otel"]]):
            self.write(["Il", "Ilce", "Tesis_Turu", "Eslesmeyen_Aday", "Arama_Onerisi", "Durum"], [r+["",""] for r in records])
            with self.assertRaises(ValueError):
                q.read_csv(self.csv)
        self.write(["TGA_Satir", "Sehir", "Ilce", "TesisTur"],
                   [["1", "Kocaeli", "İzmit", "Otel"], ["1", "Sakarya", "Sapanca", "Otel"]])
        with self.assertRaises(ValueError):
            q.read_csv(self.csv)

    def test_canonical_location_rejects_unknown_person_and_wrong_province(self):
        for il, ilce in (("Test Kişi", "İzmit"), ("Kocaeli", "Test Kişi"), ("Kocaeli", "Sapanca")):
            self.write(["Il", "Ilce", "Tesis_Turu", "Eslesmeyen_Aday", "Arama_Onerisi", "Durum"],
                       [[il, ilce, "Otel", 1, "", ""]])
            with self.assertRaises(ValueError):
                q.read_csv(self.csv)
        self.write(["Il", "Ilce", "Tesis_Turu", "Eslesmeyen_Aday", "Arama_Onerisi", "Durum"],
                   [["KOCAELI", "izmit", "Otel", 1, "", ""]])
        rows, _ = q.read_csv(self.csv)
        self.assertEqual((rows[0]["il"], rows[0]["ilce"]), ("Kocaeli", "İzmit"))
        rows[0]["ilce"] = "Test Kişi"
        with self.assertRaises(ValueError):
            q.save(rows, self.state)

    def test_all_canonical_province_district_pairs(self):
        count = 0
        for province, districts in q.IL_ILCE.items():
            for district in districts.split(","):
                district = district.strip()
                self.assertEqual(q.canonical_location(province, district), (province, district))
                count += 1
        self.assertEqual(len(q.IL_ILCE), 81)
        self.assertEqual(count, 974)
        self.assertEqual(q.canonical_location("Samsun", "19 Mayıs"), ("Samsun", "19 Mayıs"))
        for province, district in (("Samsun", "19 Mayıs; test"), ("Samsun", "19 Mayıs/../x"),
                                   ("Samsun", "99 Mayıs"), ("Samsun", "19 Mayıs 1"),
                                   ("Samsun", "19 Mayıs=cmd"), ("Kocaeli", "19 Mayıs")):
            with self.subTest(province=province, district=district):
                with self.assertRaises(ValueError):
                    q.canonical_location(province, district)

    def test_camp_area_priority_alias(self):
        self.write(["Il", "Ilce", "Tesis_Turu", "Eslesmeyen_Aday", "Arama_Onerisi", "Durum"],
                   [["Kocaeli", "Kandıra", "kamp alanı", 16, "", ""]])
        rows, excluded = q.read_csv(self.csv)
        self.assertEqual(excluded, 0)
        self.assertEqual(rows[0]["tur"], "Kamp / karavan")
        self.assertEqual(rows[0]["adet"], 16)

    def test_unknown_and_institutional_review(self):
        self.assertEqual(q.category("ÖĞRETMENEVİ"), "Öğretmenevi")
        self.assertEqual(q.category("TATİL KÖYÜ"), "Tatil köyü")
        self.assertEqual(q.category("Bilinmeyen tesis"), "Diğer / inceleme")
        for tur in ("Diğer / inceleme", "Öğretmenevi", "Misafirhane"):
            self.assertEqual(q.manual_term({"il":"Kocaeli","ilce":"İzmit","tur":tur}), "")

    def test_stale_snapshot_conflict_and_explicit_reload(self):
        rows = [{"il": "Kocaeli", "ilce": "İzmit", "tur": "Otel", "adet": 4, "durum": "Bekliyor"},
                {"il": "Sakarya", "ilce": "Sapanca", "tur": "Hostel", "adet": 2, "durum": "Bekliyor"}]
        rev = q.save(rows, self.state)
        first, rev_a = q.load_snapshot(self.state)
        second, rev_b = q.load_snapshot(self.state)
        self.assertEqual(rev_a, rev)
        first[0]["durum"] = "İncelendi"
        rev2 = q.save(first, self.state, expected_revision=rev_a)
        second[1]["durum"] = "Atlandı"
        snapshot = self.state.read_bytes()
        with self.assertRaises(q.QueueConflict):
            q.save(second, self.state, expected_revision=rev_b)
        self.assertEqual(self.state.read_bytes(), snapshot)
        fresh, now = q.load_snapshot(self.state)
        self.assertEqual(now, rev2)
        fresh[1]["durum"] = "Atlandı"
        q.save(fresh, self.state, expected_revision=now)
        self.assertEqual(q.progress(q.load(self.state))["İncelendi"], {"groups": 1, "candidates": 4})
        self.assertEqual(q.progress(q.load(self.state))["Atlandı"], {"groups": 1, "candidates": 2})

    def test_lock_blocks_second_process_and_replace_failure_preserves_state(self):
        rows = [{"il": "Kocaeli", "ilce": "İzmit", "tur": "Otel", "adet": 1, "durum": "Bekliyor"}]
        rev = q.save(rows, self.state)
        old = self.state.read_bytes()
        code = ("from pathlib import Path; from local_radar import konaklama_queue as q; "
                "import sys; path=Path(sys.argv[1]); rows, rev=q.load_snapshot(path); "
                "q.save(rows, path, expected_revision=rev)")
        with q._writer_lock(self.state):
            child = subprocess.run([sys.executable, "-B", "-c", code, str(self.state)],
                                   capture_output=True, text=True, timeout=10)
            self.assertNotEqual(child.returncode, 0)
            self.assertIn("QueueConflict", child.stderr)
        self.assertEqual(self.state.read_bytes(), old)
        rows[0]["durum"] = "İncelendi"
        with patch("local_radar.konaklama_queue.os.replace", side_effect=OSError("simulated replace failure")):
            with self.assertRaises(OSError):
                q.save(rows, self.state, expected_revision=rev)
        self.assertEqual(self.state.read_bytes(), old)
        self.assertEqual(list(self.folder.glob(".queue-*.tmp")), [])
        q.save(rows, self.state, expected_revision=rev)
        self.assertEqual(q.load(self.state)[0]["durum"], "İncelendi")

    def test_new_file_race_and_deleted_snapshot(self):
        rows = [{"il": "Kocaeli", "ilce": "İzmit", "tur": "Otel", "adet": 1, "durum": "Bekliyor"}]
        self.assertEqual(q.load_snapshot(self.state), ([], None))
        rev = q.save(rows, self.state)
        with self.assertRaises(q.QueueConflict):
            q.save(rows, self.state, expected_revision=None)
        self.state.unlink()
        with self.assertRaises(q.QueueConflict):
            q.save(rows, self.state, expected_revision=rev)
        self.assertFalse(self.state.exists())

    def test_bad_state_never_overwrites(self):
        self.state.write_text("private malformed", encoding="utf-8")
        with self.assertRaises(ValueError):
            q.load(self.state)
        self.assertEqual(self.state.read_text(encoding="utf-8"), "private malformed")
        with self.assertRaises(ValueError):
            q.save([{"il": "Kocaeli", "ilce": "İzmit", "tur": "Otel",
                     "adet": True, "durum": "Bekliyor"}], self.state)
        self.assertEqual(self.state.read_text(encoding="utf-8"), "private malformed")

if __name__ == "__main__":
    unittest.main()
