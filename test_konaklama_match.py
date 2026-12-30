import csv
import json
import os
import tempfile
import tkinter as tk
import subprocess
import sys
import runpy
import time
import unittest
from pathlib import Path
from unittest.mock import patch
from local_radar import konaklama_match as match

def entry(name, district="Sapanca", category="Otel", province="Sakarya", **extra):
    return dict(name=name, province=province, district=district, category=category, **extra)

class MatchTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name).resolve()
        self.a, self.b = self.root / "a.json", self.root / "b.csv"

    def run_match(self, a, b):
        self.a.write_text(json.dumps(a, ensure_ascii=False), encoding="utf-8")
        fields = list(b[0])
        with self.b.open("w", encoding="utf-8-sig", newline="") as file:
            writer = csv.DictWriter(file, fieldnames=fields)
            writer.writeheader()
            writer.writerows(b)
        with patch("socket.create_connection", side_effect=AssertionError("network forbidden")), patch("webbrowser.open", side_effect=AssertionError("browser forbidden")):
            return match.run(self.a, self.b, "synthetic permitted", "synthetic reference", authorized=True)

    def test_exact_alias_fuzzy_cross_duplicate_no_match_excluded(self):
        a = [entry("İnci Otel"), entry("Zümrüt Otel"), entry("Deniz Yıldızı Otel"),
             entry("Mercan Otel"), entry("Narin Otel"), entry("Bulunamaz Örnek"), entry("Polisevi"), entry("Narin Otel")]
        b = [entry("Inci Otel"), entry("Zümrüt Hotel"), entry("Deniz Yıldızları Hotel"),
             entry("Mercan Otel", district="Serdivan"), entry("Narin Otel")]
        result = self.run_match(a,b)
        self.assertEqual([r["state"] for r in result["results"]], ["exact_unique","alias_candidate","fuzzy_candidate",
            "manual_review","manual_review","no_match","excluded","manual_review"])
        self.assertTrue(all(not r["identity_verified"] and not r["route_eligible"] for r in result["results"]))
        self.assertEqual(sum(result["counts"].values()),len(a))

    def test_category_conflict_duplicates_unknown(self):
        result = self.run_match([entry("Akasya"),entry("Sardunya"),entry("Mimoza",category="belirsiz")],
            [entry("Akasya",category="Pansiyon"),entry("Sardunya"),entry("Sardunya"),entry("Mimoza")])
        self.assertEqual(result["counts"]["manual_review"],3)

    def test_no_leak_and_csv_formula(self):
        result = self.run_match([entry("=example", phone="PRIVATE_PHONE", coordinates="PRIVATE_COORD", rating="PRIVATE_RAT")],
                                [entry("example", phone="PRIVATE_PHONE", coordinates="PRIVATE_COORD", rating="PRIVATE_RAT")])
        self.assertNotIn("PRIVATE_",json.dumps(result))
        previous = Path.cwd()
        try:
            os.chdir(self.root)
            out = match.export(result)
            self.assertTrue(out.resolve().is_relative_to((self.root / "output").resolve()))
            with (out / "comparison.csv").open(encoding="utf-8-sig",newline="") as f:
                self.assertEqual(next(csv.DictReader(f))["name"],"'=example")
            self.assertNotEqual(out,match.export(result))
        finally:
            os.chdir(previous)

    def test_invalid_input_and_authorization(self):
        self.a.write_text('[{"name":"X","name":"Y"}]',encoding="utf-8")
        with self.assertRaises(ValueError): match.read_input(self.a,"test")
        self.a.write_text(json.dumps([entry("X",district="fake")]),encoding="utf-8")
        with self.assertRaises(ValueError): match.read_input(self.a,"test")
        with self.assertRaises(ValueError): match.run(self.a,self.b,"test","test")
        self.a.write_text(json.dumps([entry("X",district="19 Mayıs",province="Samsun")]),encoding="utf-8")
        self.assertEqual(match.read_input(self.a,"test")[0][0]["district"],"19 Mayıs")

    def test_real_window_launcher_and_local_matching(self):
        import local_radar_gui as app
        # Run actual .pyw entry, intercept only the mainloop to execute a synthetic GUI interaction.
        self.a.write_text(json.dumps([entry("Zümrüt Otel")]),encoding="utf-8")
        self.b.write_text("name,province,district,category\nZümrüt Hotel,Sakarya,Sapanca,Otel\n",encoding="utf-8")
        script = Path(app.__file__).with_name("local_radar_window.pyw")
        def find(widget, text):
            for child in widget.winfo_children():
                if "text" in child.keys() and child.cget("text") == text:
                    return child
                found = find(child, text)
                if found:
                    return found
        def loop(root):
            root.update()
            button = find(root, "Yerel eşleştirme") or find(root, "Local matching")
            self.assertIsNotNone(button)
            button.invoke()
            root.update()
            from tkinter import Toplevel
            window = next(w for w in root.winfo_children() if isinstance(w, Toplevel))
            self.assertTrue(window.winfo_ismapped())
            for aid in root.tk.call("after", "info"):
                root.after_cancel(aid)
            root.destroy()
        original = Path.cwd()
        try:
            with patch.object(tk.Tk, "mainloop", loop), patch("sys.argv",[str(script)]), \
                 patch("socket.create_connection",side_effect=AssertionError("network forbidden")), \
                 patch("webbrowser.open",side_effect=AssertionError("browser forbidden")):
                with self.assertRaises(SystemExit) as result:
                    runpy.run_path(str(script),run_name="__main__")
                self.assertEqual(result.exception.code,0)
        finally:
            os.chdir(original)

    def test_tk_compare_filters_and_detail(self):
        from local_radar.konaklama_match_ui import MatchWindow
        self.a.write_text(json.dumps([entry("Zümrüt Otel"),entry("Bulunamaz Örnek",district="Serdivan")]),encoding="utf-8")
        self.b.write_text("name,province,district,category\nZümrüt Hotel,Sakarya,Sapanca,Otel\n",encoding="utf-8")
        root = tk.Tk()
        try:
            for language in ("tr","en"):
                ui = MatchWindow(root,language)
                ui.window.geometry("660x460")
                root.update()
                for var, path in zip(ui.paths,(self.a,self.b)): var.set(str(path))
                for var in ui.labels: var.set("synthetic authorized")
                ui.authorized.set(True)
                with patch("socket.create_connection",side_effect=AssertionError("network forbidden")):
                    ui.run_btn.invoke()
                    cutoff=time.monotonic()+5
                    while ui.busy and time.monotonic()<cutoff:
                        root.update()
                        time.sleep(.02)
                self.assertFalse(ui.busy)
                self.assertEqual(ui.report["counts"]["alias_candidate"],1)
                self.assertEqual(len(ui.tree.get_children()),2)
                ui.filters["district"][0].set("Sapanca")
                ui.refresh()
                self.assertEqual(len(ui.tree.get_children()),1)
                ui.tree.selection_set("1")
                ui.detail()
                self.assertIn("Zümrüt Hotel",ui.details.get())
                ui.window.destroy()
        finally:
            root.destroy()

    def test_cli(self):
        self.a.write_text(json.dumps([entry("Zümrüt Otel")]), encoding="utf-8")
        self.b.write_text("name,province,district,category\nZümrüt Hotel,Sakarya,Sapanca,Otel\n", encoding="utf-8")
        env = dict(os.environ, PYTHONPATH=str(Path(__file__).parent))
        result = subprocess.run([sys.executable,"-B","-m","local_radar.konaklama_match",str(self.a),str(self.b),
            "--candidate-source","synthetic", "--reference-source","synthetic reference","--authorized-local-use"],
            cwd=self.root,env=env,capture_output=True,text=True,timeout=15)
        self.assertEqual(result.returncode,0,result.stderr)
        report = next((self.root/"output"/"konaklama-match").glob("*/comparison.json"))
        self.assertEqual(json.loads(report.read_text(encoding="utf-8"))["counts"]["alias_candidate"],1)

    def test_overture_projection_scope_and_geojson(self):
        self.a.write_text(json.dumps([entry("Zümrüt Otel"),entry("Zümrüt Otel",district="Serdivan")]),encoding="utf-8")
        self.b.write_text("id,name,category,confidence,lon,lat,sources,licenses,operating_status,release,verified_location\n"
                          "GERS-FAKE,Zümrüt Otel,hotel,0.8,12.34,56.78,Synthetic,CC0,unknown,2026-12-16.0,false\n",encoding="utf-8")
        result=match.run(self.a,self.b,"candidate","reference",authorized=True,reference_scope=("Sakarya","Sapanca"), reference_scope_confirmed=True)
        self.assertEqual([r["state"] for r in result["results"]],["manual_review","manual_review"])
        self.assertEqual(result["results"][0]["reason"],"declared_scope_exact_unique_unverified")
        self.assertEqual(result["results"][0]["reference_location_origin"],"declared_scope")
        self.assertTrue(result["reference_source"]["scope_confirmed_by_user"])
        self.assertFalse(result["reference_source"]["scope_verified"])
        item=result["results"][0]["suggestions"][0]["source_details"]
        self.assertEqual(item["reported_gers_id"],"GERS-FAKE")
        self.assertEqual(item["source_confidence"],0.8)
        self.assertEqual(item["licenses"],"CC0")
        self.assertFalse(item["provenance_verified"])
        self.assertEqual(result["reference_source"]["declared_scope"],["Sakarya","Sapanca"])
        self.assertNotIn("12.34",json.dumps(result))
        self.assertNotIn("56.78",json.dumps(result))
        g=self.root/"reference.geojson"
        g.write_text(json.dumps({"type":"FeatureCollection","features":[{"type":"Feature",
            "id":"GERS-FAKE","properties":{"name":"Zümrüt Otel","category":"hotel","confidence":0.8,
            "sources":["Synthetic"],"licenses":["CC0"],"release":"2026-12-16.0"},
            "geometry":{"type":"Point","coordinates":[12.34,56.78]}}]}),encoding="utf-8")
        result2=match.run(self.a,g,"candidate","reference",authorized=True,reference_scope=("Sakarya","Sapanca"), reference_scope_confirmed=True)
        self.assertEqual(result2["results"][0]["suggestions"],result["results"][0]["suggestions"])
        with self.assertRaises(ValueError):
            match.run(self.a,g,"candidate","reference",authorized=True)
        with self.assertRaises(ValueError):
            match.run(self.a,g,"candidate","reference",authorized=True,reference_scope=("Sakarya","Sapanca"))
        mixed=self.root/"mixed.json"
        mixed.write_text(json.dumps([entry("A"),{"name":"B","category":"Otel"}]),encoding="utf-8")
        with self.assertRaises(ValueError):
            match.run(self.a,mixed,"candidate","reference",authorized=True,reference_scope=("Sakarya","Sapanca"),reference_scope_confirmed=True)

    def test_many_to_one_and_duplicate_source_id(self):
        result = self.run_match([entry("Zümrüt Otel"),entry("Zümrüt Hotel")],[entry("Zümrüt Hotel")])
        self.assertEqual(result["counts"]["manual_review"],2)
        result = self.run_match([entry("Zümrüt Otel")],[entry("Zümrüt Otel",id="SYN-ID"),entry("Mimoza",id="SYN-ID")])
        self.assertEqual(result["results"][0]["reason"],"duplicate_reference_source_id")
        self.assertEqual(result["results"][0]["suggestions"][0]["reference_source_id"],"SYN-ID")

    def test_deep_json_fails_closed(self):
        self.a.write_text("["*3000+"0"+"]"*3000,encoding="utf-8")
        with self.assertRaises(ValueError):
            match.read_input(self.a,"synthetic")

    def test_separate_evidence_and_conflicting_ids_require_review(self):
        left = entry("Zümrüt Otel", id="fixture-id", lat=40.70001, lon=30.20001,
                     link="PRIVATE_LINK", phone="PRIVATE_PHONE")
        right = dict(left, lat=40.70002)
        report = self.run_match([left], [right])
        result = report["results"][0]
        evidence = result["suggestions"][0]["evidence"]
        self.assertEqual(evidence, {"name": "exact", "id": "same_reported_id", "coordinates": "near_unverified",
                                    "same_area": True, "same_category": True})
        self.assertTrue(result["review_required"])
        self.assertFalse(any(result[k] for k in ("identity_verified", "location_verified",
                                                 "source_link_verified", "route_eligible")))
        for value in ("PRIVATE_", "40.7000", "30.2000"):
            self.assertNotIn(value, json.dumps(report))
        for changes, reason in (({"id": "other"}, "different_reported_ids"),
                                ({"lat": 40.9}, "coordinates_far"),
                                ({"lat": "nan"}, "coordinates_invalid"),
                                ({"lat": 30, "lon": 40}, "coordinates_invalid"),
                                ({"lat": ""}, "coordinates_invalid"),
                                ({"category": "Restaurant"}, "category_mismatch_or_unknown")):
            with self.subTest(changes=changes):
                result = self.run_match([left], [dict(right, **changes)])["results"][0]
                self.assertEqual((result["state"], result["reason"]), ("manual_review", reason))
        by_name = self.run_match([entry("Zümrüt Otel")], [entry("Zümrüt Otel")])["results"][0]
        self.assertEqual(by_name["suggestions"][0]["evidence"]["coordinates"], "not_provided")
        self.assertTrue(by_name["review_required"])
        missing = self.run_match([left], [entry("Zümrüt Otel")])["results"][0]
        self.assertEqual(missing["reason"], "coordinates_incomplete")

    def test_distance_threshold_does_not_verify_identity_or_route(self):
        a = entry("Örnek Otel", id="synthetic", lat=40.7, lon=30.2)
        for metres, evidence, state in ((249, "near_unverified", "exact_unique"),
                                         (251, "far", "manual_review")):
            with self.subTest(metres=metres):
                b = dict(a, lat=a["lat"] + metres / 111195)
                row = self.run_match([a], [b])["results"][0]
                self.assertEqual(row["suggestions"][0]["evidence"]["coordinates"], evidence)
                self.assertEqual(row["state"], state)
                self.assertTrue(row["review_required"])
                self.assertFalse(any(row[key] for key in ("identity_verified", "location_verified",
                                                          "source_link_verified", "route_eligible")))

    def test_alias_other_area_wrong_kind_and_id_collision(self):
        for candidate, refs in [
            (entry("Kurgusal Otel"), [entry("Kurgusal Otel"), entry("Kurgusal Hotel")]),
            (entry("Kurgusal Otel"), [entry("Kurgusal Hotel"), entry("Kurgusal Otel", "Serdivan")]),
            (entry("Kurgusal Otel"), [entry("Kurgusal Otel", "İzmit", province="Kocaeli")]),
            (entry("Kurgusal Restaurant"), [entry("Kurgusal Restaurant")]),
            (entry("Kurgusal Otel", id="A"), [entry("Kurgusal Otel", id="B"), entry("Başka Otel", id="A")]),
        ]:
            with self.subTest(candidate=candidate, refs=refs):
                row = self.run_match([candidate], refs)["results"][0]
                self.assertEqual(row["state"], "manual_review")
                self.assertTrue(row["review_required"])
        similar = self.run_match([entry("Kurgusal Otel")], [entry("Kurgusal Hotel", "Serdivan")])
        self.assertEqual(similar["results"][0]["state"], "no_match")

    def test_geojson_coordinates_are_transient_and_duplicate_ids_fail(self):
        name = "Sentetik Otel"
        self.a.write_text(json.dumps([entry(name, lat=40.70001, lon=30.20001)]), encoding="utf-8")
        other = self.root / "ref.geojson"
        feature = {"type": "Feature", "id": "one", "properties": entry(name),
                   "geometry": {"type": "Point", "coordinates": [30.2, 40.9]}}
        def compare():
            other.write_text(json.dumps({"type": "FeatureCollection", "features": [feature]}), encoding="utf-8")
            return match.run(self.a, other, "a", "b", authorized=True)["results"][0]
        self.assertEqual(compare()["reason"], "coordinates_far")
        feature["properties"]["id"] = "two"
        with self.assertRaisesRegex(ValueError, "Conflicting"):
            compare()

    def test_duplicate_stress_30k(self):
        a=[entry("Zümrüt Otel") for _ in range(15000)]
        b=[entry("Zümrüt Hotel") for _ in range(15000)]
        start=time.perf_counter()
        result=self.run_match(a,b)
        print(f"30k duplicate rows: {time.perf_counter()-start:.2f}s")
        self.assertEqual(result["counts"]["manual_review"],15000)
        self.assertEqual(result["results"][0]["suggestion_count"],15000)
        self.assertEqual(len(result["results"][0]["suggestions"]),5)

    def test_global_fuzzy_budget_adversarial_30k(self):
        a=[entry(f"Common Candidate {i}") for i in range(29000)]
        b=[entry(f"Common Reference {i}") for i in range(1000)]
        start=time.perf_counter()
        with patch.object(match,"SequenceMatcher",wraps=match.SequenceMatcher) as scores:
            result=self.run_match(a,b)
            self.assertLessEqual(scores.call_count,match.MAX_FUZZY_COMPARISONS)
            self.assertEqual(scores.call_count,result["fuzzy_work"]["comparisons"])
        self.assertTrue(result["fuzzy_work"]["budget_exhausted"])
        self.assertLessEqual(result["fuzzy_work"]["work_units"],match.MAX_FUZZY_WORK)
        incomplete=[r for r in result["results"] if r["reason"]=="fuzzy_budget_exhausted_incomplete"]
        self.assertTrue(incomplete)
        self.assertTrue(all(r["state"]=="manual_review" and r["suggestion_count"] is None for r in incomplete))
        print(f"30k adversarial fuzzy rows, {result['fuzzy_work']['comparisons']} scoring calls, {time.perf_counter()-start:.2f}s")

    def test_duplicate_fuzzy_candidates_skip_scoring(self):
        a=[entry("Common Candidate") for _ in range(200)]
        b=[entry(f"Common Reference {i}") for i in range(200)]
        with patch.object(match,"SequenceMatcher",side_effect=AssertionError("duplicate scoring prohibited")):
            result=self.run_match(a,b)
        self.assertEqual(result["counts"]["manual_review"],200)
        self.assertEqual(result["fuzzy_work"]["comparisons"],0)

    def test_30k_rows_synthetic(self):
        a = [entry(f"Lodging {i} Otel") for i in range(15000)]
        b = [entry(f"Lodging {i} Otel") for i in range(15000)]
        start = time.perf_counter()
        result = self.run_match(a,b)
        print(f"30k synthetic rows: {time.perf_counter()-start:.2f}s")
        self.assertEqual(result["counts"]["exact_unique"],15000)

if __name__ == "__main__":
    unittest.main()
