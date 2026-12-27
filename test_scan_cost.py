"""Repeatable offline cost probe. No browser, rendering, network, or personal input."""
from contextlib import ExitStack
import json
import os
from pathlib import Path
import statistics
import tempfile
import time
import unittest
from unittest.mock import patch

from local_radar import config, konaklama_match, pipeline, scan_output, scan_state, scraper, storage
from test_scan_resume import PLAN, card, offline


def measure(size):
    with tempfile.TemporaryDirectory() as folder, ExitStack() as stack:
        stack.callback(os.chdir, os.getcwd())
        os.chdir(folder)
        browser = stack.enter_context(offline())
        stack.enter_context(patch.object(config, "KATEGORI_ESIKLERI", {}))
        stack.enter_context(patch.object(config, "MAHALLE_ISTATISTIK", config.MAHALLE_ISTATISTIK.copy()))
        areas = [str(i) for i in range(size // 100)]
        plan = dict(PLAN, bolgeler=areas)
        cards = [dict(card(i), ad=f"Örnek {i} Otel") for i in range(size)]
        candidates = [dict(name=c["ad"], province="Sakarya", district="Sapanca",
                           category="Otel", lat=40.70001, lon=30.20001) for c in cards]
        reference = [dict(c, category="hotel", lat=40.70002) for c in candidates]
        for path, data in (("a.json", candidates), ("b.json", reference)):
            Path(path).write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")

        t0 = time.perf_counter()
        with scraper.tarama_oturumu(plan, False) as journal:
            for index, area in enumerate(areas):
                key = scraper._hucre_anahtari("otel", area, False)
                batch = cards[100 * index:100 * (index + 1)]
                journal.record("otel", batch[:50])
                journal.record("otel", batch[50:])
                journal.record("otel", batch, key)
            events, = journal.db.execute("SELECT count(*) FROM events").fetchone()
            storage_bytes = journal.path.stat().st_size
        t1 = time.perf_counter()
        with scraper.tarama_oturumu(plan, True) as journal:
            restored = scraper.tara(plan, oturum=journal)
            assert journal.complete and len(journal.done) == len(areas)
            assert len(restored) == size and events == 3 * len(areas)
            browser.assert_not_called()
            t2 = time.perf_counter()
            with scan_output.batch() as batch:
                rows, _ = pipeline.kayitlari_hazirla(restored.values(), plan, mahalle_aktif=False)
                pool, new, updated, _ = storage.havuz_birlestir(rows, plan)
                assert len(rows) == len(pool) == new == size and not updated
                scan_state.save_raw("tarama_json/raw_Test.json", plan, journal)
                journal.finish()
                batch.commit()
            assert not journal.path.exists() and not scan_output.pending()
        t3 = time.perf_counter()
        report = konaklama_match.run("a.json", "b.json", "synthetic", "synthetic reference", authorized=True)
        t4 = time.perf_counter()
        assert report["counts"]["exact_unique"] == size and report["fuzzy_work"]["comparisons"] == 0
        assert all(r["review_required"] and not r["identity_verified"] for r in report["results"])
        return dict(cards=size, events=events, bytes=storage_bytes, write_s=t1-t0, resume_s=t2-t1,
                    prepare_pool_raw_s=t3-t2, match_s=t4-t3)


def benchmark(repeats):
    results = []
    for n in (1000, 10000):
        samples = [measure(n) for _ in range(repeats)]
        stats = {k: round(statistics.median(s[k] for s in samples), 4) for k in samples[0]}
        print(json.dumps(stats), flush=True)
        results.append(stats)
    return results


class CostTests(unittest.TestCase):
    def test_linear_journal_and_zero_replayed_searches(self):
        small, large = benchmark(1)
        # Deterministic work bounds, not flaky machine-dependent latency limits.
        self.assertEqual(large["events"], 10 * small["events"])
        self.assertLess(large["bytes"], 13 * small["bytes"])


if __name__ == "__main__":
    benchmark(3)
