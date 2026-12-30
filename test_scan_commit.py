"""Offline regressions for export, night acknowledgement and review boundaries."""
import hashlib
import os
from pathlib import Path
import subprocess
import sys
import threading
import unittest
from unittest.mock import patch

import test_scan_resume as fixtures
from test_scan_resume import PLAN, card, run_scan
from local_radar import config, pipeline, render, scan_output, scan_state, scraper, storage


def snapshot():
    return {str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in Path().rglob("*") if p.is_file() and not any(
        part.startswith(".scan-") for part in p.parts) and (
        p.name.startswith(("raw_", "local_radar_all.")) or p.parts[0] == "output"
        or p.name in {config.HAVUZ, config.DOSYA_ELENENLER, "gece_durum.json"})}


def completed(plan, number, **options):
    with patch.object(scraper, "arama_yap", return_value=[card(number)]):
        return run_scan(plan, **options)


def crash(stage):
    original = os.replace

    def replace(source, target):
        original(source, target)
        if stage == "pool" and Path(target).resolve() == Path(config.HAVUZ).resolve():
            os._exit(72)

    def ack(_):
        os._exit(71)

    with fixtures.offline(), patch("os.replace", side_effect=replace):
        completed(PLAN, 1, on_complete=ack if stage == "ack" else None)


class ExportTests(fixtures.IsolatedTest):
    def test_same_scope_cancel_or_failure_preserves_all_previous_outputs(self):
        config.HEPSI_URET = True
        first = completed(PLAN, 99)
        previous = snapshot()
        kml = storage.kml_yaz
        for i, failure in enumerate(("cancel", "export", "combined", "ack", "ack_cancel")):
            stopped = threading.Event()

            def writer(rows, path):
                kml(rows, path)
                if failure == "cancel":
                    stopped.set()
                if failure == "export" or (failure == "combined" and Path(path).name == config.DOSYA_HEPSI_KML):
                    raise OSError(failure)

            def ack(summary):
                self.assertEqual(snapshot(), previous)
                if failure == "ack":
                    raise OSError("ack")
                stopped.set()

            with self.subTest(failure=failure), patch.object(storage, "kml_yaz", side_effect=writer):
                def attempt():
                    return completed(PLAN, 1, durdur=stopped.is_set, on_complete=ack, devam=i > 0)
                if "cancel" in failure:
                    self.assertIsNone(attempt())
                else:
                    with self.assertRaisesRegex(OSError, failure):
                        attempt()
                self.assertEqual(snapshot(), previous)
                self.checkpoint()
        self.browser.reset_mock()
        last = run_scan(devam=True)
        self.browser.assert_not_called()
        self.assertEqual(last["scope"], first["scope"])
        self.assertEqual(len(list(Path("output").glob("*/*_places.json"))), 2)
        self.assertEqual(len(storage.havuz_yukle()), 2)
        archived, = Path("tarama_json").glob("*.previous")
        self.assertEqual(hashlib.sha256(archived.read_bytes()).hexdigest(), previous[str(Path(first["ham"]).relative_to(Path.cwd()))])
        self.assertEqual(scan_state.raw_cards(archived, PLAN)[0].keys(), {card(99)["link"]})

    def test_exit_before_and_after_commit_recovers_once(self):
        completed(PLAN, 99)
        previous = snapshot()
        for stage, code in (("ack", 71), ("pool", 72)):
            result = subprocess.run([sys.executable, "-B", __file__, stage], capture_output=True, timeout=45)
            self.assertEqual(result.returncode, code, result.stderr.decode(errors="replace"))
            if stage == "ack":
                self.assertEqual(snapshot(), previous)
                self.checkpoint()
                self.browser.reset_mock()
                run_scan(devam=True)
                self.browser.assert_not_called()
                completed(PLAN, 99)
            else:
                self.browser.reset_mock()
                restored = run_scan(devam=True)
                self.browser.assert_not_called()
                self.assertEqual(restored["adet"], 1)
                self.assertEqual(len(list(Path("output").glob("*/*_places.json"))), 4)
                self.assertEqual(len(storage.havuz_yukle()), 2)
                self.assertFalse(list(Path("tarama_json").glob("scan_resume*")))
                self.assertEqual(set(scan_state.raw_cards(restored["ham"], PLAN)[0]), {card(1)["link"]})
                with self.assertRaisesRegex(RuntimeError, "matching"):
                    run_scan(devam=True)

    def test_combined_manual_pool_conflict_is_private_in_both_export_paths(self):
        config.HEPSI_URET = True
        initial = completed(PLAN, 1)
        link = card(1)["link"]
        storage.manuel_mekan_kaydet(dict(ad="Sentetik Restoran", tur="Restoran", il="Sakarya",
                                          ilce="Sapanca", enlem=40.70001, boylam=30.20001,
                                          link=link, puan=4.5, yorum=100))
        before = Path(config.HAVUZ).read_bytes()
        self.assertEqual(pipeline.hepsi_yenile(), 2)
        self.assertEqual(Path(config.HAVUZ).read_bytes(), before)

        def verify():
            rows = scan_state.read_json(config.DOSYA_HEPSI_JSON)
            self.assertEqual(len(rows), 2)
            self.assertEqual({r["Harita Linki"] for r in rows}, {link})
            self.assertTrue(all(r["İnceleme"] for r in rows))
            self.assertNotIn("<Placemark>", Path(config.DOSYA_HEPSI_KML).read_text(encoding="utf8"))
            for row in rows:
                self.assertNotIn(row["Yer"], Path(config.DOSYA_HEPSI_HTML).read_text(encoding="utf8"))

        verify()
        summary = completed(PLAN, 1)
        self.assertEqual(summary["inceleme"], 2)
        verify()
        self.assertTrue(Path(initial["json"]).exists())

    def test_legacy_readers_hold_both_conflicting_observations_and_invalid_points(self):
        rows, _ = pipeline.kayitlari_hazirla([card(1)], PLAN, mahalle_aktif=False)
        row, = rows
        for other in (dict(row, Yer="Başka"), dict(row, Bölüm="Restoran"),
                      dict(row, Tür="Restoran"), dict(row, İnceleme="Kontrol"),
                      dict(row, Enlem=90.1), dict(row, Boylam=None)):
            with self.subTest(other=other["Yer"]):
                pair = [row.copy(), other]
                self.assertEqual(render.rehber_verisi_hazirla(pair)["I"], [])
                storage.kml_yaz(pair, "read.kml")
                self.assertNotIn("<Placemark>", Path("read.kml").read_text(encoding="utf8"))


    def test_compact_legacy_html_keeps_neither_side_of_a_conflict(self):
        item = dict(n="Örnek Otel", t="Otel", l=card(5)["link"], e=40.7, b=30.2, c="Sapanca", y=5)
        pair = [item, dict(item, n="Farklı Restoran", t="Restoran")]
        self.assertEqual(render._veri_temizle({"I": pair})["I"], [])
        self.assertEqual(render._veri_temizle({"I": [item]})["I"], [item])

    def test_corrupt_redo_manifest_or_staged_file_blocks_all_readers_until_repaired(self):
        completed(PLAN, 99)
        before = snapshot()
        recover = scan_output.recover
        def stall():
            if scan_output.pending():
                raise RuntimeError("power loss")
            return recover()
        with patch.object(scan_output, "recover", side_effect=stall), self.assertRaisesRegex(RuntimeError, "power loss"):
            completed(PLAN, 1)
        root = Path("tarama_json/.scan-commit")
        for path in (root / "manifest", root / config.HAVUZ, Path(config.HAVUZ), self.checkpoint()):
            original = path.read_bytes()
            path.write_bytes(b"{")
            changed = snapshot()
            for action in (storage.havuz_yukle, lambda: run_scan(devam=True),
                           lambda: scan_state.raw_cards("tarama_json/raw_Test.json")):
                with self.assertRaisesRegex(RuntimeError, "committed scan"):
                    action()
            self.assertEqual(snapshot(), changed)
            self.checkpoint()
            path.write_bytes(original)
            self.assertEqual(snapshot(), before)
        self.browser.reset_mock()
        self.assertEqual(run_scan(devam=True)["adet"], 1)
        self.browser.assert_not_called()
        self.assertFalse(root.exists())
        self.assertEqual(len(list(Path("output").glob("*/*_places.json"))), 2)

    def test_legacy_pool_url_alias_and_manual_category_cannot_bypass_hold(self):
        initial = completed(PLAN, 1)
        row, = scan_state.read_json(initial["json"])
        link = row["Harita Linki"]
        old = dict(row, Yer="Eski Restoran", **{"Harita Linki": link + "?hl=en"})
        config._atomik_json(config.HAVUZ, {old["Harita Linki"]: old})
        result = completed(PLAN, 1)
        self.assertEqual(result["inceleme"], 1)
        self.assertEqual(storage.havuz_yukle(), {old["Harita Linki"]: old})
        self.assertNotIn("<Placemark>", Path(result["kml"]).read_text(encoding="utf8"))
        for category in ("Konaklama", "Restoran"):
            storage.manuel_mekan_kaydet(dict(ad="Kaynak", il="Sakarya", ilce="Sapanca", tur="tesis",
                                              link=link, bolum=category, grup="Örnek"))
        records = storage.manuel_ekle([], PLAN)
        self.assertEqual(len(records), 2)
        self.assertTrue(all(r.get("İnceleme") for r in records))

    def test_truncated_writer_output_never_replaces_previous_results(self):
        completed(PLAN, 99)
        before = snapshot()
        with patch.object(storage, "kml_yaz", side_effect=lambda rows, path: Path(path).write_bytes(b"")):
            with self.assertRaisesRegex(RuntimeError, "empty file"):
                completed(PLAN, 1)
        self.assertEqual(snapshot(), before)
        self.checkpoint()

    def test_confirmed_empty_requires_ack_before_superseding_a_successful_scan(self):
        completed(PLAN, 9)
        before = snapshot()
        with patch.object(scraper, "arama_yap", return_value=[]):
            with self.assertRaisesRegex(OSError, "ack"):
                run_scan(on_complete=unittest.mock.Mock(side_effect=OSError("ack")))
        self.assertEqual(snapshot(), before)
        self.browser.reset_mock()
        result = run_scan(devam=True)
        self.browser.assert_not_called()
        self.assertTrue(result["bos"])
        self.assertEqual(scan_state.read_json(result["ham"]), [])
        self.assertEqual(set(storage.havuz_yukle()), {card(9)["link"]})


    def test_quarantine_survives_empty_filtered_other_scope_positive_and_restart(self):
        config.HEPSI_URET = True
        completed(PLAN, 1)
        old_pool = Path(config.HAVUZ).read_bytes()
        conflict = dict(card(1), ad="Farklı Restoran", metin="Restoran · Örnek Cad.")
        with patch.object(scraper, "arama_yap", return_value=[conflict]):
            self.assertEqual(run_scan()["inceleme"], 1)
        held = scan_state.disputed_sources()
        self.assertEqual(len(held), 1)
        with patch.object(scraper, "arama_yap", return_value=[]):
            self.assertTrue(run_scan()["bos"])
        self.assertEqual(Path(config.HAVUZ).read_bytes(), old_pool)
        self.assertEqual(scan_state.disputed_sources(), held)
        pipeline.hepsi_yenile()
        self.assertNotIn("<Placemark>", Path(config.DOSYA_HEPSI_KML).read_text(encoding="utf8"))
        self.assertTrue(scan_state.read_json(config.DOSYA_HEPSI_JSON)[0]["İnceleme"])
        self.assertEqual(completed(dict(PLAN, bolumler=[]), 1)["adet"], 0)
        self.assertEqual(completed(dict(PLAN, kategoriler=["hotel"]), 2)["inceleme"], 0)
        result = completed(PLAN, 1)
        self.assertEqual((result["inceleme"], result["guncellenen"]), (1, 0))
        self.assertNotIn("<Placemark>", Path(result["kml"]).read_text(encoding="utf8"))
        self.assertEqual(scan_state.disputed_sources(), held)
        code = """from test_scan_resume import offline, config, pipeline, scan_state
from pathlib import Path
with offline():
    config.HEPSI_URET = True
    pipeline.hepsi_yenile()
    assert len(scan_state.disputed_sources()) == 1
    assert Path(config.DOSYA_HEPSI_KML).read_text(encoding='utf8').count('<Placemark>') == 1
    assert all(r['İnceleme'] for r in scan_state.read_json(config.DOSYA_HEPSI_JSON)
               if '0x1!3d' in r['Harita Linki'])
"""
        proc = subprocess.run([sys.executable, "-B", "-c", code], cwd=Path.cwd(), timeout=30,
                              env={**os.environ, "PYTHONPATH": str(fixtures.ROOT)}, capture_output=True)
        self.assertEqual(proc.returncode, 0, proc.stderr.decode(errors="replace"))

    def test_migrate_archived_conflict_and_refuse_corrupt_quarantine(self):
        completed(PLAN, 1)
        with patch.object(scraper, "arama_yap", return_value=[dict(card(1), ad="Other")]):
            run_scan()
        with patch.object(scraper, "arama_yap", return_value=[]):
            run_scan()
        ledger = Path("tarama_json/scan_quarantine.json")
        held = scan_state.disputed_sources()
        self.assertEqual(len(held), 1)
        # Model the previous version's lost hold in its latest, valid receipt.
        ledger.unlink()
        receipt = Path("tarama_json/raw_Test.json.receipt")
        meta = scan_state.read_json(receipt)
        meta.pop("seal")
        meta["held"] = []
        meta["seal"] = scan_state.plan_digest(meta)
        config._atomik_json(receipt, meta)
        config.HEPSI_URET = True
        pipeline.hepsi_yenile()
        self.assertEqual(scan_state.disputed_sources(), held)
        self.assertTrue(ledger.is_file())
        for content in (b"{", b'{"schema":2,"held":[],"seal":"changed"}'):
            receipt.write_bytes(content)
            pipeline.hepsi_yenile()
            self.assertNotIn("<Placemark>", Path(config.DOSYA_HEPSI_KML).read_text(encoding="utf8"))
        prior = snapshot()
        record = scan_state.read_json(ledger)
        record["held"] = []
        config._atomik_json(ledger, record)
        with self.assertRaisesRegex(RuntimeError, "quarantine"):
            pipeline.hepsi_yenile()
        with self.assertRaisesRegex(RuntimeError, "quarantine"):
            storage.manuel_mekan_kaydet(dict(ad="Başka", link=card(1)["link"]))
        self.assertFalse(Path(config.MANUEL_DOSYASI).exists())
        self.assertEqual(snapshot(), prior)

    def test_failed_conflict_ack_does_not_commit_quarantine(self):
        completed(PLAN, 1)
        with patch.object(scraper, "arama_yap", return_value=[dict(card(1), ad="Other")]):
            with self.assertRaises(OSError):
                run_scan(on_complete=unittest.mock.Mock(side_effect=OSError("ack")))
        self.assertEqual(scan_state.disputed_sources(), set())
        self.assertEqual(run_scan(devam=True)["inceleme"], 1)
        self.assertEqual(len(scan_state.disputed_sources()), 1)


class DiscoveryTests(fixtures.NightFixture):
    def test_orphan_unacknowledged_or_changed_output_never_reaches_province(self):
        n = self.night
        n.GERCEK_ILCE_ATA = False
        first = completed(dict(PLAN, dosya="Sapanca"), 99)
        second = dict(PLAN, dosya="Serdivan", ilce="Serdivan")
        with self.assertRaisesRegex(OSError, "ack"):
            completed(second, 1, on_complete=unittest.mock.Mock(side_effect=OSError("ack")))
        self.assertEqual(set(n.tarama_klasorleri()), {"Sapanca"})
        self.assertIsNone(n.il_birlestir("Sakarya"))
        self.checkpoint()
        self.browser.reset_mock()
        approved = run_scan(second, devam=True)
        self.browser.assert_not_called()
        orphan = Path("output/20991231_2359_Serdivan/Serdivan_places.json")
        config._atomik_json(orphan, [{"Yer": "uncommitted"}])
        orphan_html = orphan.with_name("Serdivan.html")
        orphan_html.write_text("orphan", encoding="utf8")
        self.assertEqual(list(n._approved_queue({"yuklenmemis": {"Serdivan": str(orphan_html)}},
                                                explicit=True)), [])
        selected = n.tarama_klasorleri()
        self.assertEqual(Path(selected["Serdivan"]).resolve(), Path(approved["json"]).resolve())
        self.assertEqual(Path(selected["Sapanca"]).resolve(), Path(first["json"]).resolve())
        self.assertEqual(n.il_birlestir("Sakarya")[2], 2)
        Path(approved["json"]).write_bytes(b"[]")
        self.assertEqual(set(n.tarama_klasorleri()), {"Sapanca"})
        self.assertIsNone(n.il_birlestir("Sakarya"))

    def test_failed_night_ack_after_write_and_missing_ack_cannot_publish(self):
        n = self.night
        original = n.durum_yaz

        def broken(status):
            original(status)
            raise OSError("ack")

        with patch.object(scraper, "arama_yap", return_value=[card(1)]) as lookup:
            with patch.object(n, "durum_yaz", side_effect=broken):
                n.gece_calistir()
            self.assertEqual(n.tarama_klasorleri(), {})
            self.assertFalse(Path(n.DURUM_DOSYASI).exists())
            self.assertFalse(Path(config.HAVUZ).exists())
            self.checkpoint()
            calls = lookup.call_count
            n.gece_calistir()
            n.gece_calistir()
            self.assertEqual(lookup.call_count, calls)
        self.assertEqual(set(n.tarama_klasorleri()), {"Sapanca"})
        self.assertEqual(len(list(Path("output").glob("*/*_places.json"))), 1)
        stale = n.durum_oku()
        Path(n.DURUM_DOSYASI).unlink()
        self.assertEqual(n.tarama_klasorleri(), {})
        self.assertEqual(list(n._approved_queue(stale)), [])


    def test_province_and_queue_bind_both_district_receipts_and_filter_conflicts(self):
        n = self.night
        n.GERCEK_ILCE_ATA = False
        n.ilceleri_oku.return_value = [("Sakarya", "Sapanca", None), ("Sakarya", "Serdivan", None)]
        scan = n.ilce_tara
        def district(il, ilce, *args, **kwargs):
            number = 5 if ilce == "Sapanca" else 7
            cards = [dict(card(x), ad=f"Kebap {ilce} {x}", metin="Kebapçı · Örnek Cad.")
                     for x in (number, 101)]
            with patch.object(scraper, "arama_yap", return_value=cards):
                return scan(il, ilce, *args, **kwargs)
        with patch.object(n, "ilce_tara", side_effect=district):
            n.gece_calistir()
        state = n.durum_oku()
        self.queue_combined("Sakarya", state)
        group = "Sakarya-Tum-Ilceler"
        # The previously built Sapanca HTML still contains a now-disputed source.
        self.assertEqual({k for k, _ in n._approved_queue(state)}, {group, "Serdivan"})
        page = Path(state["yuklenmemis"][group]).read_text(encoding="utf8")
        self.assertNotIn("Sapanca 101", page)
        self.assertNotIn("Serdivan 101", page)
        self.assertIn("Sapanca 5", page)
        self.assertIn("Serdivan 7", page)
        self.assertEqual(n.ADETLER[group], 2)
        receipt = Path("tarama_json/raw_Serdivan.json.receipt")
        original = receipt.read_bytes()
        changed = scan_state.read_json(receipt)
        changed["scope"] = "a" * 64
        config._atomik_json(receipt, changed)
        self.assertEqual(set(n.tarama_klasorleri()), {"Sapanca"})
        self.assertEqual(list(n._approved_queue(state)), [])
        self.assertIsNone(n.il_birlestir("Sakarya"))
        receipt.write_bytes(original)
        state["tarama_onaylari"]["Serdivan"]["receipt"] = "0" * 64
        n.durum_yaz(state)
        self.assertEqual(set(n.tarama_klasorleri()), {"Sapanca"})
        self.assertEqual(list(n._approved_queue(state)), [])

    def test_night_replays_ack_if_interrupted_during_promotion_without_searching_twice(self):
        n = self.night
        original = os.replace
        def interrupted(src, dst):
            if Path(dst).resolve() == Path(n.DURUM_DOSYASI).resolve():
                raise OSError("interrupted ack promotion")
            original(src, dst)
        with patch.object(scraper, "arama_yap", return_value=[card(1)]) as lookup:
            with patch("os.replace", side_effect=interrupted), self.assertRaisesRegex(RuntimeError, "committed"):
                n.gece_calistir()
            self.assertTrue(scan_output.pending())
            self.checkpoint()
            calls = lookup.call_count
            n.gece_calistir()
            n.gece_calistir()
            self.assertEqual(lookup.call_count, calls)
        self.assertFalse(scan_output.pending())
        n.il_birlestir_kuyruga_ekle.assert_called_once()
        self.assertEqual(n.durum_oku()["birlesik_bekleyen"], {})
        self.assertEqual(set(n.tarama_klasorleri()), {"Sapanca"})
        self.assertEqual(len(list(Path("output").glob("*/*_places.json"))), 1)
        self.assertEqual([slug for slug, _ in n._approved_queue(n.durum_oku())], ["Sapanca"])

    def test_later_manual_conflict_blocks_old_district_and_province_pages(self):
        n = self.night
        n.GERCEK_ILCE_ATA = False
        with patch.object(scraper, "arama_yap", return_value=[card(1)]):
            n.gece_calistir()
        completed(dict(PLAN, dosya="Serdivan", ilce="Serdivan"), 2)
        state = n.durum_oku()
        self.queue_combined("Sakarya", state)
        self.assertEqual(len(list(n._approved_queue(state))), 2)
        storage.manuel_mekan_kaydet(dict(ad="Çelişkili", tur="Restoran", il="Sakarya",
                                          ilce="Sapanca", link=card(1)["link"]))
        self.assertEqual(list(n._approved_queue(state)), [])
        self.assertEqual(n.il_birlestir("Sakarya")[2], 1)

    def test_empty_receipt_hides_previous_exports_without_deleting_them(self):
        n = self.night
        plan = dict(PLAN, dosya="Sapanca")
        previous = completed(plan, 1)
        self.assertEqual(set(n.tarama_klasorleri()), {"Sapanca"})
        with patch.object(scraper, "arama_yap", return_value=[]):
            self.assertTrue(run_scan(plan)["bos"])
        self.assertTrue(Path(previous["json"]).exists())
        self.assertEqual(n.tarama_klasorleri(), {})


    def test_night_empty_ack_keeps_conflict_out_of_district_and_province(self):
        n = self.night
        n.GERCEK_ILCE_ATA = False
        completed(dict(PLAN, dosya="Serdivan", ilce="Serdivan"), 1)
        completed(dict(PLAN, dosya="Hendek", ilce="Hendek"), 2)
        with patch.object(scraper, "arama_yap", return_value=[dict(card(1), ad="Başka")]):
            n.gece_calistir()
        held = n.durum_oku()["tarama_onaylari"]["Sapanca"]["held"]
        self.assertEqual(len(held), 1)
        self.settings["ozel_arama"] = "hotel"
        with patch.object(scraper, "arama_yap", return_value=[]):
            n.gece_calistir()
        self.assertEqual(n.durum_oku()["tarama_onaylari"]["Sapanca"]["held"], held)
        self.assertEqual(n.il_birlestir("Sakarya")[2], 1)
        self.assertEqual(completed(dict(PLAN, dosya="Serdivan", ilce="Serdivan"), 1)["inceleme"], 1)

    def test_manual_conflict_cannot_be_cleared_by_later_input(self):
        completed(PLAN, 1)
        storage.manuel_mekan_kaydet(dict(ad="Başka", tur="Restoran", link=card(1)["link"],
                                          il="Sakarya", ilce="Sapanca"))
        config._atomik_json(config.MANUEL_DOSYASI, [])
        self.assertEqual(len(scan_state.disputed_sources()), 1)
        self.assertEqual(completed(PLAN, 1)["inceleme"], 1)
        config.HEPSI_URET = True
        pipeline.hepsi_yenile()
        self.assertNotIn("<Placemark>", Path(config.DOSYA_HEPSI_KML).read_text(encoding="utf8"))


if __name__ == "__main__":
    crash(sys.argv[1])
