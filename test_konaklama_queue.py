import csv
import tempfile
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
        self.write(["Il", "Ilce", "Tesis_Turu", "Eslesmeyen_Aday", "Arama_Onerisi"],
                   [["Sakarya", "Sapanca", "Otel", 3, "private-source"],
                    ["sakarya", "sapanca", "Butik Otel", 2, "private-source"],
                    ["Kocaeli", "Kandıra", "Bungalov", 4, "private-source"],
                    ["Kocaeli", "Kandıra", "Öğrenci Yurdu", 5, "private-source"],
                    ["Kocaeli", "Kandıra", "Polisevi", 6, "private-source"]])
        rows, excluded = q.read_csv(self.csv)
        self.assertEqual(excluded, 11)
        self.assertEqual([r["adet"] for r in rows], [5, 4])
        self.assertEqual(len(q.filtered(rows, il="Sakarya", ilce="Sapanca", tur="Otel")), 1)
        rows[0]["durum"] = "İncelendi"
        q.save(rows, self.state)
        self.assertEqual(q.load(self.state), rows)
        self.assertNotIn("private-source", self.state.read_text(encoding="utf-8"))
        fresh, _ = q.read_csv(self.csv)
        self.assertEqual(q.preserve_status(rows, fresh)[0]["durum"], "İncelendi")
        fresh[0]["adet"] += 1
        self.assertEqual(q.preserve_status(rows, fresh)[0]["durum"], "Bekliyor")

    def test_candidate_csv_never_persists_facility(self):
        self.write(["TGA_Satir", "Sehir", "Ilce", "TesisTur", "TesisAdi", "BelgeNo", "OSM_Aday_ID"],
                   [["1", "Kocaeli", "İzmit", "Apart Otel", "private-name", "private-123", "private-id"]])
        rows, _ = q.read_csv(self.csv)
        q.save(rows, self.state)
        self.assertEqual(rows[0]["tur"], "Apart")
        self.assertEqual(q.manual_term(rows[0]), "Kocaeli İzmit Apart")
        self.assertNotIn("private", self.state.read_text(encoding="utf-8"))

    def test_invalid_csv_and_duplicates(self):
        for records in ([["Kocaeli", "İzmit", "Otel", -1]],
                        [["../x", "İzmit", "Otel", 2]],
                        [["Kocaeli", "İzmit", "Otel", 2], ["KOCAELİ", "İZMİT", "OTEL", 2]],
                        [["Kocaeli", "İzmit", "Otel"]]):
            self.write(["Il", "Ilce", "Tesis_Turu", "Eslesmeyen_Aday"], records)
            with self.assertRaises(ValueError):
                q.read_csv(self.csv)
        self.write(["TGA_Satir", "Sehir", "Ilce", "TesisTur"],
                   [["1", "Kocaeli", "İzmit", "Otel"], ["1", "Sakarya", "Sapanca", "Otel"]])
        with self.assertRaises(ValueError):
            q.read_csv(self.csv)

    def test_unknown_and_institutional_review(self):
        self.assertEqual(q.category("ÖĞRETMENEVİ"), "Öğretmenevi")
        self.assertEqual(q.category("TATİL KÖYÜ"), "Tatil köyü")
        self.assertEqual(q.category("Bilinmeyen tesis"), "Diğer / inceleme")
        for tur in ("Diğer / inceleme", "Öğretmenevi", "Misafirhane"):
            self.assertEqual(q.manual_term({"il":"Kocaeli","ilce":"İzmit","tur":tur}), "")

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
