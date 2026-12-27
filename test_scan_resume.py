"""Offline end-to-end recovery. Subprocesses use only synthetic cards in a temporary cwd."""
from contextlib import contextmanager, ExitStack, closing
import importlib.util
import io
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from unittest.mock import MagicMock, patch

from local_radar import classify, config, pipeline, scan_state, scraper, storage

ROOT = Path(__file__).resolve().parent
PLAN = dict(dosya="Test", il="Sakarya", ilce="Sapanca", merkez=(40.7, 30.2), yaricap=2,
            kategoriler=["otel"], bolgeler=["A", "B", "C"], bolumler=classify.BOLUMLER,
            baslik="Sentetik", tam_tarama=True)


def card(i):
    return dict(ad="Örnek Otel", metin="Otel · Örnek Cad. 1", yildiz="4,7 yıldız 128",
                link=f"https://www.google.com/maps/place/Test/data=!1s0x1:0x{i:x}!3d40.70001!4d30.20001")


@contextmanager
def offline():
    with ExitStack() as stack:
        browser = MagicMock()
        api = MagicMock(sync_playwright=browser)
        stack.enter_context(patch.dict(sys.modules, {"playwright.sync_api": api}))
        for target in ("socket.socket.connect", "socket.getaddrinfo", "webbrowser.open",
                       "urllib.request.urlopen", "local_radar.pipeline.sinirlari_hazirla"):
            stack.enter_context(patch(target, side_effect=AssertionError("offline fixture")))
        stack.enter_context(patch.multiple(config, LOG=lambda *_: None, TEKRAR_ONLEME_GUN=0,
                                            PARALEL=1, VERIMSIZ_ATLA=False, HEPSI_URET=False))
        stack.enter_context(patch.object(scraper, "engel_var_mi", return_value=False))
        timer = stack.enter_context(patch.object(scraper, "time", wraps=time))
        timer.sleep.side_effect = lambda _: time.sleep(.001)
        yield browser


def run_scan(plan=PLAN, **options):
    return pipeline.calistir(plan, lambda *_: None, mahalle_aktif=False, **options)


def child(stage):
    def lookup(page, url, cell, stop, save):
        key = url.split("+")[-1].split("?")[0]
        with open("attempts.txt", "a", encoding="ascii") as stream:
            stream.write(key)
        if key == "B" and stage == "first":
            save([card(11), card(1)])
            os._exit(61)  # After a scroll, before completing B.
        if key == "C" and stage == "second":
            save([card(12)])
            os._exit(62)  # B is now committed, C still pending.
        return [card(1), card(ord(key))]

    with offline(), patch.object(scraper, "arama_yap", side_effect=lookup):
        if stage == "transaction":
            with scraper.tarama_oturumu(PLAN, False) as journal:
                journal.record("otel", [card(1)], scraper._hucre_anahtari("otel", "A", False))
                journal.db.set_trace_callback(
                    lambda sql: os._exit(63) if sql.startswith("UPDATE meta") else None)
                journal.record("otel", [card(2)], scraper._hucre_anahtari("otel", "B", False))
        else:
            run_scan(devam=stage != "first")


class IsolatedTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.addCleanup(os.chdir, os.getcwd())
        os.chdir(folder.name)
        stack = ExitStack()
        self.addCleanup(stack.close)
        self.browser = stack.enter_context(offline())
        stack.enter_context(patch.object(config, "KATEGORI_ESIKLERI", {}))
        stack.enter_context(patch.object(config, "MAHALLE_ISTATISTIK", config.MAHALLE_ISTATISTIK.copy()))

    def subprocess(self, stage, code):
        result = subprocess.run([sys.executable, "-B", str(Path(__file__).resolve()), "--child", stage],
                                cwd=Path.cwd(), capture_output=True, timeout=45)
        self.assertEqual(result.returncode, code, result.stderr.decode(errors="replace"))

    def checkpoint(self):
        path, = Path(config.KLASOR_TARAMA_JSON).glob("scan_resume_*.sqlite3")
        return path

    def interrupted(self):
        with patch.object(scraper, "arama_yap", side_effect=[[card(1)], TimeoutError(), [card(3)]]):
            with self.assertRaisesRegex(RuntimeError, "incomplete"):
                run_scan()
        self.browser.reset_mock()
        return self.checkpoint()


class ResumeTests(IsolatedTest):
    def test_two_process_exits_resume_only_pending_and_keep_partial_cards(self):
        self.subprocess("first", 61)
        self.assertFalse(Path(config.HAVUZ).exists())
        self.subprocess("second", 62)
        self.assertFalse(Path(config.HAVUZ).exists())
        self.subprocess("finish", 0)
        self.assertEqual(Path("attempts.txt").read_text(), "ABBCC")
        expected = {card(i)["link"] for i in (1, 11, 12, 65, 66, 67)}
        self.assertEqual(set(storage.havuz_yukle()), expected)
        self.assertFalse(list(Path("tarama_json").glob("scan_resume*")))
        raw = scan_state.read_json("tarama_json/raw_Test.json")
        self.assertEqual(len(raw), len(expected))
        self.assertTrue(all(c["_b"] == ["otel"] for c in raw))
        output, = Path("output").glob("*/*_places.json")
        self.assertEqual({r["Harita Linki"] for r in scan_state.read_json(output)}, expected)

    def test_exit_mid_transaction_rolls_back_cards_and_search_together(self):
        self.subprocess("transaction", 63)
        with scraper.tarama_oturumu(PLAN, True) as journal:
            self.assertEqual(list(journal.cards), [card(1)["link"]])
            self.assertEqual(list(journal.done), [scraper._hucre_anahtari("otel", "A", False)])

    def test_competing_process_is_refused_and_first_checkpoint_stays_intact(self):
        path = self.interrupted()
        before = path.read_bytes()
        with scan_state.scan_lock():
            result = subprocess.run([sys.executable, "-B", str(Path(__file__).resolve()), "--child", "finish"],
                                    capture_output=True, timeout=30)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn(b"WriterBusy", result.stderr)
        self.assertEqual(before, path.read_bytes())

    def test_retry_cache_isolation_and_no_browser_when_everything_was_saved(self):
        config.TEKRAR_ONLEME_GUN = 30
        config._atomik_json(config.HAM_HAVUZ, {"unrelated": dict(card(99), _g=time.strftime("%Y-%m-%d"))})
        config._atomik_json(config.DEFTER, {"otel|A": {"bitti": True, "t": time.strftime("%Y-%m-%d")}})
        path = self.interrupted()
        with patch.object(scraper, "arama_yap", return_value=[card(2)]) as lookup:
            result = run_scan(devam=True)
            self.assertEqual(lookup.call_count, 1)
            self.assertIn("+B?", lookup.call_args.args[1])
            self.assertEqual((result["okunan"], result["adet"]), (3, 3))
            self.assertFalse(path.exists())
            self.browser.reset_mock()
            cached = run_scan()
            self.browser.assert_not_called()
            self.assertEqual(cached["adet"], 3)
            self.assertNotEqual(result["klasor"], cached["klasor"])
            self.assertTrue(Path(result["json"]).is_file())
            self.assertEqual(set(storage.havuz_yukle()), {card(i)["link"] for i in (1, 2, 3)})
            fresh = run_scan(dict(PLAN, il="Başka", kategoriler=["kafe"]))
            self.assertEqual(fresh["okunan"], 1)
            self.assertEqual(lookup.call_count, 4)
        self.assertIn("unrelated", scan_state.read_json(config.HAM_HAVUZ))

    def test_parameter_changes_cannot_adopt_or_destroy_pending_work(self):
        path = self.interrupted()
        before = path.read_bytes()
        for changes in (dict(il="Başka"), dict(ilce="Başka"), dict(kategoriler=["kafe"]),
                        dict(merkez=(39, 30)), dict(yaricap=7), dict(bolme=False),
                        dict(hucre_km=2), dict(alanlar=[(40, 30, 1, 14)]),
                        dict(bolgeler=["D"]), dict(kategori_esikleri={"Otel": {"oy": 80}})):
            with self.subTest(changes=changes), self.assertRaisesRegex(RuntimeError, "matching"):
                run_scan(dict(PLAN, **changes), devam=True)
        with self.assertRaisesRegex(RuntimeError, "matching"):
            run_scan(devam=True, min_oy=100)
        with self.assertRaisesRegex(RuntimeError, "Unfinished"):
            run_scan()
        self.browser.assert_not_called()
        self.assertEqual(before, path.read_bytes())
        a, b = (scraper._hucre_anahtari("otel", ("sabit", 0, (lat, 30, 1, 15)), True)
                for lat in (39, 40))
        self.assertNotEqual(a, b)

    def test_corrupt_and_partial_checkpoints_fail_before_browser_or_pool(self):
        path = self.interrupted()
        before = path.read_bytes()
        for data in (b"", b"corrupt", before[:len(before)//2]):
            path.write_bytes(data)
            with self.assertRaises(RuntimeError):
                run_scan(devam=True)
            self.assertEqual(path.read_bytes(), data)
        for sql in ("DELETE FROM events WHERE seq=1", "UPDATE meta SET head='wrong'",
                    "UPDATE meta SET header='null'", "UPDATE events SET payload='{}'"):
            path.write_bytes(before)
            with closing(sqlite3.connect(path)) as db, db:
                db.execute(sql)
            damaged = path.read_bytes()
            with self.assertRaises(RuntimeError):
                run_scan(devam=True)
            self.assertEqual(path.read_bytes(), damaged)
        self.browser.assert_not_called()
        self.assertFalse(Path(config.HAVUZ).exists())

    def test_explicit_legacy_preview_only_and_malformed_input_fails_closed(self):
        path = Path("tarama_json/scan_resume_Test.json")
        config._atomik_json(path, {"tum": {card(9)["link"]: card(9)}, "biten": ["otel|A"]})
        before = path.read_bytes()
        for resume in (True, None):
            with self.assertRaisesRegex(RuntimeError, "Legacy"):
                run_scan(devam=resume)
        preview = run_scan(ham_kullan=path)
        self.assertIn("legacy-preview", preview["klasor"])
        self.assertEqual(preview["adet"], 1)
        self.assertFalse(Path(config.HAVUZ).exists())
        self.assertEqual(before, path.read_bytes())
        for bad in ('{', '{"tum": {}, "tum": {}, "biten":[]}', '{"tum": [], "biten":[]}',
                    '{"tum":{"X":{}}, "biten":[]}', '{"tum": {}, "biten": "A"}'):
            path.write_text(bad, encoding="utf-8")
            with self.assertRaises(ValueError):
                run_scan(ham_kullan=path)
        self.browser.assert_not_called()

    def test_cancel_in_scroll_prevents_false_completion_and_overwrite(self):
        stopped = threading.Event()
        raw = Path("tarama_json/raw_Test.json")
        config._atomik_json(raw, [card(99)])
        config._atomik_json(config.HAVUZ, {"old": {"custom": "untouched"}})
        def stop(page, url, cell, is_stopped, save):
            save([card(11)])
            stopped.set()
            return [card(11)]
        with patch.object(scraper, "arama_yap", side_effect=stop):
            self.assertIsNone(run_scan(durdur=stopped.is_set))
        self.assertEqual(scan_state.read_json(raw), [card(99)])
        self.assertEqual(storage.havuz_yukle(), {"old": {"custom": "untouched"}})
        with patch.object(scraper, "arama_yap", return_value=[card(1)]) as lookup:
            result = run_scan(devam=True)
        self.assertEqual(lookup.call_count, 3)
        self.assertEqual(result["adet"], 2)
        self.assertEqual(storage.havuz_yukle()["old"]["custom"], "untouched")

    def test_dense_parent_reconstructs_unscheduled_children_and_multiple_keywords(self):
        plan = dict(PLAN, alanlar=[(40.7, 30.2, 2, 14)], kategoriler=["otel", "otel", "hotel"])
        stop = threading.Event()
        visits = []
        def lookup(page, url, cell, is_stopped, save):
            visits.append(url)
            if len(visits) == 3:
                stop.set()
            return [card(1)]
        with patch.object(scraper, "kok_kareleri", return_value=[(13, 4782, 3081)]), \
             patch.object(scraper, "_kare_alanla_kesisir", return_value=True), \
             patch.object(scraper, "doygun_mu", side_effect=lambda cards, cell: cell[3] == 14), \
             patch.object(scraper, "arama_yap", side_effect=lookup):
            self.assertIsNone(run_scan(plan, durdur=stop.is_set))
            result = run_scan(plan, devam=True)
        self.assertEqual(len(visits), 11)  # 2 parents + 8 children + interrupted child
        self.assertEqual(len(set(visits)), 10)
        self.assertEqual(result["adet"], 1)
        self.assertEqual(scan_state.read_json(result["ham"])[0]["_b"], ["otel", "hotel"])

    def test_failed_export_resumes_without_browser_or_duplicate_pool_rows(self):
        with patch.object(scraper, "arama_yap", return_value=[card(1)]), \
             patch.object(storage, "kml_yaz", side_effect=OSError("synthetic disk failure")):
            with self.assertRaises(OSError):
                run_scan()
        self.checkpoint()
        self.assertFalse(list(Path(config.KLASOR_CIKTILAR).glob("*")))
        self.browser.reset_mock()
        result = run_scan(devam=True)
        self.browser.assert_not_called()
        self.assertEqual(result["adet"], 1)
        self.assertEqual(len(storage.havuz_yukle()), 1)
        for key in ("html", "json", "csv", "kml", "ham"):
            self.assertTrue(Path(result[key]).is_file())

    def test_parallel_worker_failure_retains_checkpoint(self):
        config.PARALEL = 2
        self.browser.side_effect = RuntimeError("synthetic startup failure")
        with self.assertRaisesRegex(RuntimeError, "startup failure"):
            run_scan()
        self.checkpoint()
        self.browser.side_effect = None
        config.PARALEL = 1
        with patch.object(scraper, "arama_yap", return_value=[card(1)]):
            self.assertEqual(run_scan(devam=True)["adet"], 1)

    def test_atomic_failure_does_not_truncate_pool_or_advance_checkpoint(self):
        path = Path(config.HAVUZ)
        path.write_bytes(b'{"saved":{}}')
        for op in ("os.replace", "os.fsync"):
            with patch(op, side_effect=OSError("synthetic")):
                with self.assertRaises(OSError):
                    config._atomik_json(path, {})
            self.assertEqual(path.read_bytes(), b'{"saved":{}}')
            self.assertFalse(list(Path().glob(".radar-*.tmp")))
        path.write_bytes(b'{"cut":')
        with patch.object(scraper, "arama_yap", return_value=[card(1)]):
            with self.assertRaises(ValueError):
                run_scan()
        self.assertEqual(path.read_bytes(), b'{"cut":')
        self.checkpoint()

    def test_both_scroll_paths_checkpoint_before_next_dom_read(self):
        for fast in (True, False):
            with self.subTest(fast=fast), patch.object(config, "HIZLI_KAYDIRMA", fast):
                def evaluate(js):
                    if js == scraper.JS_KARTLAR:
                        return [card(7)]
                    if js == scraper.JS_KAYDIR:
                        raise TimeoutError("interrupted")
                    if js == scraper.JS_SON:
                        return ""
                    return 1
                batches = []
                with self.assertRaises(TimeoutError):
                    scraper.kaydir_ve_topla(MagicMock(evaluate=evaluate), on_batch=batches.append)
                self.assertEqual(batches, [[card(7)]])

    def test_conflicting_url_survives_scroll_retry_replay_and_never_wins_pool(self):
        first = card(5)
        other = dict(first, ad="Başka Restoran", metin="Restoran · Örnek Cad. 9")
        for fast in (True, False):
            page = MagicMock()
            def dom(js):
                if js == scraper.JS_KARTLAR:
                    return [first, other, first]
                return "end of the list" if js == scraper.JS_SON else 1
            page.evaluate.side_effect = dom
            batches = []
            with patch.object(config, "HIZLI_KAYDIRMA", fast):
                self.assertEqual(list(scraper.kaydir_ve_topla(page, on_batch=batches.append)), [first, other])
            self.assertEqual(batches, [[first, other]])
        with patch.object(scraper, "arama_yap", side_effect=[[first], [other], TimeoutError()]):
            with self.assertRaisesRegex(RuntimeError, "incomplete"):
                run_scan()
        with patch.object(scraper, "arama_yap", return_value=[first, other]):
            result = run_scan(devam=True)
        for summary in (result, run_scan(ham_kullan=result["ham"])):
            self.assertEqual((summary["okunan"], summary["adet"], summary["inceleme"]), (2, 2, 2))
            rows = scan_state.read_json(summary["json"])
            self.assertTrue(all(r["İnceleme"] for r in rows))
            self.assertEqual({r["Yer"] for r in rows}, {first["ad"], other["ad"]})
            self.assertNotIn("Başka Restoran", Path(summary["html"]).read_text(encoding="utf8"))
        self.assertEqual(storage.havuz_yukle(), {})

    def test_confirmed_empty_supersedes_old_raw_without_erasing_pool_or_previous_data(self):
        raw = Path("tarama_json/raw_Test.json")
        config._atomik_json(raw, [card(99)])
        config._atomik_json(config.HAVUZ, {"old": {"meta": "keep"}})
        with patch.object(scraper, "arama_yap", return_value=[]):
            result = run_scan()
        self.assertTrue(result["bos"])
        self.assertEqual((result["searches"], result["okunan"]), (3, 0))
        self.assertEqual(scan_state.read_json(raw), [])
        archive, = raw.parent.glob("raw_Test.json.*.previous")
        self.assertEqual(scan_state.read_json(archive), [card(99)])
        meta = scan_state.read_json(str(raw) + ".receipt")
        self.assertEqual((meta["scope"], meta["count"]), (result["scope"], 0))
        self.assertTrue(run_scan(ham_kullan=raw)["bos"])
        self.assertEqual(storage.havuz_yukle(), {"old": {"meta": "keep"}})
        self.assertFalse(list(raw.parent.glob("scan_resume*")))
        config._atomik_json(raw, [card(99)])  # torn raw/receipt replacement
        with self.assertRaisesRegex(ValueError, "Raw results"):
            run_scan(ham_kullan=raw)

    def test_empty_requires_a_search_and_positive_evidence_not_a_failed_selector(self):
        raw = Path("tarama_json/raw_Test.json")
        config._atomik_json(raw, [card(99)])
        with self.assertRaisesRegex(RuntimeError, "No searches"):
            run_scan(dict(PLAN, kategoriler=[]))
        with self.assertRaisesRegex(RuntimeError, "No search cells"):
            run_scan(dict(PLAN, bolgeler=[]))
        page = MagicMock(url="")
        with patch.object(scraper, "google_yapisi_saglikli_mi", return_value={"kart": None}):
            page.evaluate.return_value = "Loading"
            with self.assertRaisesRegex(RuntimeError, "confirmed"):
                scraper.arama_yap(page, "", None, lambda: False)
            page.evaluate.return_value = "Sonuç bulunamadı."
            self.assertEqual(scraper.arama_yap(page, "", None, lambda: False), [])
            with patch.object(scraper, "engel_var_mi", return_value=True), self.assertRaises(RuntimeError):
                scraper.arama_yap(page, "", None, lambda: False)
        self.assertEqual(scan_state.read_json(raw), [card(99)])

    def test_parallel_retries_keep_all_committed_work_and_deduplicate_scrolls(self):
        config.PARALEL = 2
        barrier = threading.Barrier(2, timeout=5)
        def lookup(page, url, cell, stop, save):
            key = url.split("+")[-1].split("?")[0]
            save([card(1), card(ord(key))])
            if key in ("A", "B"):
                barrier.wait()
            if key == "B":
                raise TimeoutError()
            return [card(1), card(ord(key))]
        with patch.object(scraper, "arama_yap", side_effect=lookup):
            with self.assertRaisesRegex(RuntimeError, "incomplete"):
                run_scan()
        config.PARALEL = 1
        with patch.object(scraper, "arama_yap", return_value=[card(1)]) as retry:
            result = run_scan(devam=True)
        self.assertEqual(retry.call_count, 1)
        self.assertIn("+B?", retry.call_args.args[1])
        self.assertEqual((result["okunan"], result["adet"]), (4, 4))

    def test_priority_of_exact_scope_and_cache_expiry(self):
        config.TEKRAR_ONLEME_GUN = 1
        with patch.object(scraper, "arama_yap", return_value=[card(1)]):
            initial = run_scan()
        with self.assertRaisesRegex(ValueError, "area"):
            run_scan(dict(PLAN, il="Başka"), ham_kullan=initial["ham"])
        with patch.object(scan_state.time, "time", return_value=time.time() + 90000), \
             patch.object(scraper, "arama_yap", return_value=[card(2)]) as search:
            refreshed = run_scan()
        self.assertEqual(search.call_count, 3)
        self.assertEqual(scan_state.read_json(refreshed["ham"])[0]["link"], card(2)["link"])

    def test_same_name_different_ids_and_missing_or_rounded_positions_survive(self):
        inputs = [card(1), card(2), dict(card(1), link=card(1)["link"] + "?hl=tr")]
        inputs += [dict(card(i), link=card(i)["link"].split("!3d")[0]) for i in (3, 4)]
        rows, _ = pipeline.kayitlari_hazirla(inputs, PLAN, mahalle_aktif=False)
        self.assertEqual(len(rows), 4)
        self.assertEqual(sum(r["Enlem"] is None for r in rows), 2)
        self.assertTrue(all(r.get("İnceleme") for r in rows if r["Enlem"] is None))
        self.assertIsNone(classify._yer_kimligi("https://example.invalid/maps/place/A/data=!1s0x1:0x1"))
        self.assertNotEqual(classify.harita_linki("https://example.invalid/poi?id=1"),
                            classify.harita_linki("https://example.invalid/poi?id=2"))
        original = dict(rows[0], custom="preserved", **{"İlk Görülme": "01.01.2020"})
        config._atomik_json(config.HAVUZ, {original["Harita Linki"]: original})
        incoming = dict(original, Yer="Conflicting name")
        pool, added, updated, _ = storage.havuz_birlestir([incoming], PLAN)
        self.assertEqual((added, updated), (0, 0))
        self.assertEqual(pool[original["Harita Linki"]], original)
        self.assertTrue(incoming["İnceleme"])
        first = dict(ad="Örnek", ilce="Sapanca", il="Sakarya", link=card(8)["link"])
        for manual in (first, dict(first, ilce="Serdivan"), dict(first, il="Başka"), first):
            storage.manuel_mekan_kaydet(manual)
        self.assertEqual(len(storage.manuel_mekanlari_oku()), 3)
        self.assertEqual(len(storage.manuel_kayitlari_uret(PLAN)), 1)
        storage.manuel_mekan_kaydet(dict(first, link="", mahalle="A"))
        storage.manuel_mekan_kaydet(dict(first, link="", mahalle="B"))
        self.assertEqual(len(storage.manuel_ekle([], PLAN)), 3)

    def test_district_cache_tracks_actual_point_even_when_id_is_reused(self):
        import ilce_ata
        with patch.object(ilce_ata, "indir"), patch.object(ilce_ata, "sinirlari_yukle", return_value=([], None)), \
             patch.object(ilce_ata, "ONBELLEK_DOSYASI", "synthetic.json"), \
             patch.object(ilce_ata, "yer_bul", side_effect=[("Sakarya", "Sapanca", 0),
                                                           ("Sakarya", "Serdivan", 0)]) as lookup:
            resolver = ilce_ata.Atayici({})
            first = {"Harita Linki": card(1)["link"], "Enlem": 40.7, "Boylam": 30.2}
            self.assertEqual(resolver.ata(first)[1], "Sapanca")
            self.assertEqual(resolver.ata(dict(first, Enlem=40.8))[1], "Serdivan")
            for invalid in (True, None, float("nan"), float("inf"), 91):
                self.assertIsNone(resolver.ata(dict(first, Enlem=invalid)))
            self.assertEqual(lookup.call_count, 2)


class DesktopTests(IsolatedTest):
    def test_real_tk_start_then_resume_with_mocked_search_and_location(self):
        import tkinter as tk
        with patch("os.chdir"), patch.object(sys, "path", sys.path.copy()):
            import local_radar_gui as gui
        root = tk.Tk()
        root.withdraw()
        self.addCleanup(root.destroy)
        stack = ExitStack()
        self.addCleanup(stack.close)
        stack.enter_context(patch.multiple(config, HIZLI_YUKLEME=True, HIZLI_KAYDIRMA=True))
        for method in ("showinfo", "showwarning", "showerror"):
            stack.enter_context(patch.object(gui.messagebox, method))
        if os.name == "nt":
            stack.enter_context(patch("winsound.MessageBeep"))
            stack.enter_context(patch("ctypes.windll.kernel32.SetThreadExecutionState"))
        stack.enter_context(patch.object(root, "deiconify"))
        stack.enter_context(patch.object(root, "lift"))
        stack.enter_context(patch.object(root, "attributes"))
        stack.enter_context(patch.object(root, "bell"))
        stack.enter_context(patch.object(gui.g, "alan_bul", return_value=(40.7, 30.2, 2, "synthetic")))
        stack.enter_context(patch.object(scraper, "kok_kareleri", return_value=[(13, 4782, 3081)]))
        app = gui.Pencere(root)
        app.il.set("Sakarya")
        app.ilce.set("Sapanca")
        for var in app.kategoriler.values():
            var.set(False)
        app.ozel_arama.set("otel")
        app.mahalle_bul.set(False)
        app.goster.set(False)

        def start():
            app.baslat.invoke()
            while True:
                kind, *data = app.kuyruk.get(timeout=10)
                if kind == "hata":
                    self.fail(data[0])
                if kind == "bitti":
                    app.bitti(data[0])
                    return data[0]

        def interrupted(page, url, cell, stop, save):
            save([card(1)])
            app.durdur.set()
            return [card(1)]
        try:
            with patch.object(scraper, "arama_yap", side_effect=interrupted):
                self.assertIsNone(start())
            self.checkpoint()
            app.devam.set(True)
            with patch.object(scraper, "arama_yap", return_value=[card(2)]):
                summary = start()
            self.assertEqual(summary["adet"], 2)
            self.assertEqual({r["İl"] for r in scan_state.read_json(summary["json"])}, {"Sakarya"})
            self.assertTrue(app.json_btn.instate(["!disabled"]))
            self.assertTrue(Path(summary["html"]).exists())
        finally:
            root.update_idletasks()
            for callback in root.tk.call("after", "info"):
                root.after_cancel(callback)


class NightFixture(IsolatedTest):
    def setUp(self):
        super().setUp()
        stack = ExitStack()
        self.addCleanup(stack.close)
        stack.enter_context(patch.multiple(config, HIZLI_YUKLEME=True, HIZLI_KAYDIRMA=True))
        # The script normally changes cwd at import. Keep all I/O in this fixture.
        with patch("os.chdir"), patch.object(sys, "path", sys.path.copy()), patch("sys.stdout", io.StringIO()):
            spec = importlib.util.spec_from_file_location("test_night_entry", ROOT / "gece_tarama.py")
            self.night = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(self.night)
        n = self.night
        self.queue_combined = n.il_birlestir_kuyruga_ekle
        n.TEKRAR_ONLEME_GUN = 0
        self.settings = dict(yemek=False, gezi=False, ozel_arama="otel", mahalle_bul=False)
        for name in ("log", "telegram", "depo_hazirla", "hepsi_ertele_kur",
                     "uyku_engelle", "bekleyenleri_yukle", "il_birlestir_kuyruga_ekle"):
            stack.enter_context(patch.object(n, name))
        stack.enter_context(patch.object(n, "alan_hesapla", return_value=(40.7, 30.2, 2)))
        stack.enter_context(patch.object(n, "gui_ayarlari", return_value=self.settings))
        stack.enter_context(patch.object(n, "ilceleri_oku", return_value=[("Sakarya", "Sapanca", None)]))


class EntryTests(NightFixture):
    def test_night_empty_once_and_ack_failure_resumes_before_cleanup(self):
        n = self.night
        with patch.object(scraper, "arama_yap", return_value=[]) as lookup:
            with patch.object(n, "durum_yaz", side_effect=OSError("synthetic failure")):
                n.gece_calistir()
            self.checkpoint()
            self.assertFalse(Path(n.DURUM_DOSYASI).exists())
            calls = lookup.call_count
            self.assertGreater(calls, 0)
            n.gece_calistir()
            self.assertFalse(list(Path("tarama_json").glob("scan_resume*")))
            n.gece_calistir()
            self.assertEqual(lookup.call_count, calls)
        status = n.durum_oku()
        self.assertTrue(n.bitti_mi("Sakarya", "Sapanca", None, status, self.settings))
        self.assertFalse(n.bitti_mi("Sakarya", "Sapanca", None, status, dict(self.settings, ozel_arama="kafe")))
        self.assertFalse(n.bitti_mi("Sakarya", "Sapanca", 7, status, self.settings))
        self.assertEqual(status["yuklenmemis"], {})
        n.il_birlestir_kuyruga_ekle.assert_not_called()

    def test_night_success_queues_once_with_matching_provenance(self):
        n = self.night
        with patch.object(scraper, "arama_yap", return_value=[card(1)]) as lookup:
            n.gece_calistir()
            calls = lookup.call_count
            n.gece_calistir()
            self.assertEqual(lookup.call_count, calls)
        status = n.durum_oku()
        self.assertEqual(status["bitenler"], ["Sapanca"])
        self.assertTrue(Path(status["yuklenmemis"]["Sapanca"]).is_file())
        self.assertEqual(set(n.tarama_klasorleri()), {"Sapanca"})
        n.il_birlestir_kuyruga_ekle.assert_called_once()

    def test_stale_or_corrupt_night_state_cannot_be_overwritten(self):
        n = self.night
        current, stale = n.durum_oku(), n.durum_oku()
        current["bitenler"].append("Existing")
        n.durum_yaz(current)
        with self.assertRaisesRegex(RuntimeError, "değişti"):
            n.durum_yaz(stale)
        self.assertEqual(n.durum_oku()["bitenler"], ["Existing"])
        for data in (b"{", b'{"bitenler":[]}', b'{"bitenler":[],"yuklenmemis":[]}'):
            Path(n.DURUM_DOSYASI).write_bytes(data)
            with self.assertRaises(RuntimeError):
                n.gece_calistir()
            self.assertEqual(Path(n.DURUM_DOSYASI).read_bytes(), data)
        n.depo_hazirla.assert_not_called()

    def test_manual_pool_and_night_writers_exclude_competing_threads(self):
        from concurrent.futures import ThreadPoolExecutor
        from local_radar.file_lock import WriterBusy
        with scan_state.scan_lock(), ThreadPoolExecutor(max_workers=1) as executor:
            for call in (self.night.gece_calistir, lambda: storage.manuel_mekan_kaydet({"ad": "Test"}),
                         lambda: storage.havuz_birlestir([], PLAN)):
                with self.assertRaises(WriterBusy):
                    executor.submit(call).result(timeout=5)
        self.night.depo_hazirla.assert_not_called()
        self.assertFalse(Path(config.MANUEL_DOSYASI).exists())
        self.assertFalse(Path(config.HAVUZ).exists())


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--child":
        child(sys.argv[2])
    else:
        unittest.main()
