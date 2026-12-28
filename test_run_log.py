"""Offline tests for durable diagnostic logging. All locations and cards are synthetic."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import tempfile
import unittest
import os
from queue import Queue
from types import SimpleNamespace
from unittest.mock import patch

from local_radar.run_log import ScanRunLog
from local_radar import config, scraper
from test_scan_resume import IsolatedTest, PLAN, card, offline, run_scan


class RunLogTests(unittest.TestCase):
    def test_unique_utf8_single_line_records_under_threads(self):
        with tempfile.TemporaryDirectory() as tmp:
            a, b = ScanRunLog(tmp), ScanRunLog(tmp)
            self.assertNotEqual(a.path, b.path)
            with ThreadPoolExecutor(max_workers=4) as executor:
                self.assertTrue(all(executor.map(a.write, (f"İzmit {i}\nsonuç" for i in range(40)))))
            lines = a.path.read_text(encoding="utf-8").splitlines()
            self.assertEqual(len(lines), 40)
            self.assertEqual(len(set(lines)), 40)
            self.assertTrue(all(line.startswith("[") and "İzmit" in line and r"\nsonuç" in line for line in lines))
            self.assertEqual(b.path.read_text(encoding="utf-8"), "")

    def test_gui_producer_persists_before_ui_consumes_event(self):
        cwd = os.getcwd()
        try:
            from local_radar_gui import Pencere
        finally:
            os.chdir(cwd)
        with tempfile.TemporaryDirectory() as tmp:
            run = ScanRunLog(tmp)
            fake = SimpleNamespace(scan_log=run, kuyruk=Queue())
            fake._persist_scan_log = lambda message: Pencere._persist_scan_log(fake, message)
            Pencere._scan_event(fake, "SEARCH_START test")
            self.assertIn("SEARCH_START test", run.path.read_text(encoding="utf-8"))
            self.assertEqual(fake.kuyruk.get_nowait(), ("log", "SEARCH_START test"))

    def test_reports_write_failure_once(self):
        with tempfile.TemporaryDirectory() as tmp:
            log = ScanRunLog(tmp)
            log.path.unlink()
            log.path.mkdir()
            self.assertFalse(log.write("first"))
            self.assertTrue(log.failed)
            self.assertIsNone(log.write("second"))


class ScanEventTests(IsolatedTest):
    def test_start_and_result_identify_same_search_and_timing(self):
        events = []
        plan = dict(PLAN, bolgeler=["A"])
        with offline(), patch.object(config, "LOG", events.append), patch.object(scraper, "arama_yap", return_value=[card(1)]):
            run_scan(plan)
        starts = [line for line in events if line.startswith("SEARCH_START")]
        ends = [line for line in events if line.startswith("SEARCH_COMPLETE")]
        self.assertEqual(len(starts), 1)
        self.assertEqual(len(ends), 1)
        self.assertIn(starts[0].replace("SEARCH_START ", ""), ends[0])
        self.assertRegex(ends[0], r"seconds=\d+\.\d{2}")
        self.assertIn("found=1 new=1", ends[0])
        self.assertNotIn("www.google.com", ends[0])

    def test_incomplete_is_not_complete_and_identifies_attempt(self):
        events = []
        plan = dict(PLAN, bolgeler=["A"])
        with offline(), patch.object(config, "LOG", events.append), patch.object(scraper, "arama_yap", side_effect=RuntimeError("synthetic")):
            with self.assertRaises(RuntimeError):
                run_scan(plan)
        starts = [line for line in events if line.startswith("SEARCH_START")]
        incomplete = [line for line in events if line.startswith("SEARCH_INCOMPLETE")]
        self.assertEqual(len(starts), 1)
        self.assertEqual(len(incomplete), 1)
        self.assertIn(starts[0].replace("SEARCH_START ", ""), incomplete[0])
        self.assertIn("error=RuntimeError", incomplete[0])
        self.assertFalse(any(line.startswith("SEARCH_COMPLETE") for line in events))


if __name__ == "__main__":
    unittest.main()
