import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from local_radar import station_match as m


def fixture():
    rows={"yakit":[],"sarj":[]}
    for city in ("GAZİANTEP","KOCAELİ"):
        for kind in rows:
            for i in range(35):
                rows[kind].append({"tur":kind,"m":"SH" if kind=="yakit" else "zes",
                    "n":f"TEST {city} {i}","il":city,"ic":"TEST",
                    "e":36.1+i*.01+(1 if city=="KOCAELİ" else 0),
                    "b":29.1+(0.2 if kind=="sarj" else 0)})
    return rows


class StationPilotTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.path=Path(self.tmp.name)
        self.data=fixture()
        self.plan=m.prepare(self.data,self.path)

    def tearDown(self):
        self.tmp.cleanup()

    def test_50_stratified_and_deterministic(self):
        self.assertEqual(m.prepare(self.data,self.path),self.plan)
        result=m.summarize(self.plan)
        self.assertEqual(result["pilot"],50)
        self.assertEqual(result["max_requests"],100)
        self.assertEqual(result["scope"], {"GAZİANTEP / yakit":13,"GAZİANTEP / sarj":12,
                                            "KOCAELİ / yakit":13,"KOCAELİ / sarj":12})
        self.assertFalse(result["publish_approved"])

    def test_review_bad_coordinates_and_source_ref(self):
        self.data["yakit"][0]["e"]=self.data["yakit"][-1]["e"]
        self.data["yakit"][0]["b"]=self.data["yakit"][-1]["b"]
        rows=m.inventory(self.data)
        self.assertEqual(sum(r["coord_review"] for r in rows),2)
        bad=next(r for r in rows if r["coord_review"])
        self.assertNotIn("locationRestriction",m.query_payload(bad,1))
        good=next(r for r in rows if not r["coord_review"])
        self.assertIn("locationRestriction",m.query_payload(good,1))
        self.assertEqual(m.classify(bad,[["ChIJ000000"],["ChIJ000000"]])[0],"coordinate_review")

    def test_private_only_and_no_retry(self):
        calls=[]
        def fake(key,payload):
            calls.append(payload.copy())
            return ["ChIJ000000"]
        plan,state=m.run_pilot(self.path,"dummy-private-key",request=fake,source_loader=lambda:self.data)
        self.assertEqual(len(calls),100)
        self.assertEqual(state["attempts"],100)
        self.assertTrue(all(r["status"]=="single_candidate_review" for r in state["rows"]))
        self.assertEqual(m.summarize(plan,state)["candidate_collision_rows"],50)
        self.assertEqual(m.summarize(plan,state)["single_candidate_collision_rows"],50)
        self.assertFalse(state["publish_approved"])
        self.assertNotIn("dummy-private-key",(self.path/"state.json").read_text())
        m.run_pilot(self.path,"dummy-private-key",request=fake,source_loader=lambda:self.data)
        self.assertEqual(len(calls),100)

    def test_cross_row_duplicate_candidate_is_not_identity_proof(self):
        rows=[{"status":"single_candidate_review","candidate_ids":["ChIJ000000"]},
              {"status":"ambiguous","candidate_ids":["ChIJ000000","ChIJ111111"]},
              {"status":"single_candidate_review","candidate_ids":["ChIJ222222"]},
              {"status":"coordinate_review","candidate_ids":["ChIJ111111","ChIJ111111"]}]
        state={"rows":rows,"attempts":8,"publish_approved":False}
        original=json.dumps(state,sort_keys=True)
        self.assertEqual(m.candidate_collisions(state),{"ChIJ000000":(0,1),"ChIJ111111":(1,3)})
        result=m.summarize(self.plan,state)
        self.assertEqual(result["candidate_collision_ids"],2)
        self.assertEqual(result["candidate_collision_rows"],3)
        self.assertEqual(result["single_candidate_collision_rows"],1)
        self.assertEqual(json.dumps(state,sort_keys=True),original)
        self.assertFalse(result["publish_approved"])
        self.assertEqual(m.candidate_collisions(None),{})

    def test_interruption_is_counted_before_send(self):
        def fail(key,payload):
            state=json.loads((self.path/"state.json").read_text())
            self.assertEqual(state["attempts"],1)
            self.assertEqual(state["rows"][0]["status"],"interrupted")
            raise RuntimeError("network error")
        with self.assertRaises(RuntimeError):
            m.run_pilot(self.path,"dummy",request=fail,source_loader=lambda:self.data)
        calls=[]
        _,state=m.run_pilot(self.path,"dummy",request=lambda key,payload:calls.append(payload) or [],
                             source_loader=lambda:self.data)
        self.assertEqual(len(calls),98)
        self.assertEqual(state["attempts"],99)
        self.assertEqual(state["rows"][0]["status"],"interrupted")

    def test_modified_source_or_plan_cannot_trigger_network(self):
        state=json.loads((self.path/"plan.json").read_text())
        state["stations"][0]["name"]="DIFFERENT"
        row=state["stations"][0]
        row["ref"][3]=m.stable_digest([row["kind"],row["brand_code"],row["name"],row["province"],
                                        row["district"],row["lat"],row["lon"]])
        state["plan_sha256"]=m.stable_digest({k:v for k,v in state.items() if k!="plan_sha256"})
        m.atomic_json(self.path/"plan.json",state)
        with self.assertRaises(ValueError):
            m.run_pilot(self.path,"dummy",request=lambda *_:self.fail("unexpected request"),source_loader=lambda:self.data)

    def test_fixed_ids_only_endpoint_and_no_raw_fields(self):
        captured=[]
        def fake(r,cap):
            captured.append(r)
            return b'{"places":[{"id":"ChIJ000000"}]}'
        with patch.object(m,"bounded_request",side_effect=fake):
            self.assertEqual(m.fetch_ids("example-key",{"textQuery":"Test"}),["ChIJ000000"])
        r=captured[0]
        self.assertEqual(r.full_url,"https://places.googleapis.com/v1/places:searchText")
        self.assertEqual(r.get_header("X-goog-fieldmask"),"places.id")
        with patch.object(m,"bounded_request",return_value=b'{"places":[{"id":"ChIJ000000","displayName":{}}]}'):
            with self.assertRaises(RuntimeError):m.fetch_ids("example-key",{"textQuery":"Test"})

    def test_anchors_and_uncertain(self):
        r={"coord_review":False,"known_id":"ChIJ000000"}
        self.assertEqual(m.classify(r,[["ChIJ000000"],["ChIJ000000","ChIJ111111"]]),("anchor_match",["ChIJ000000"]))
        self.assertEqual(m.classify(r,[["ChIJ111111"],["ChIJ111111"]])[0],"anchor_mismatch")
        r["known_id"]=None
        self.assertEqual(m.classify(r,[["ChIJ000000"],["ChIJ111111"]])[0],"ambiguous")


    def test_tk_pilot_window_no_network_and_no_saved_key(self):
        import tkinter as tk
        from local_radar.station_match_ui import StationMatchWindow
        try:
            root=tk.Tk()
        except tk.TclError:
            self.skipTest("Native Tk display unavailable; CI exercises Windows/Xvfb.")
        root.withdraw()
        try:
            with patch.object(Path,"cwd",return_value=self.path):
                window=StationMatchWindow(root,"tr")
            window.output=self.path
            window.load_saved()
            root.update()
            self.assertEqual(len(window.tree.get_children()),50)
            self.assertEqual(window.key_entry.cget("show"),"*")
            self.assertEqual(str(window.run_button.cget("state")),"normal")
            m.run_pilot(self.path,"dummy",request=lambda *_:["ChIJ000000"],source_loader=lambda:self.data)
            window.load_saved()
            root.update()
            self.assertEqual(window.tree.item("0","values")[3],"Çakışma · incele")
            self.assertEqual(str(window.run_button.cget("state")),"disabled")
            self.assertIn("50 çakışan kayıt",window.info.get())
            window.key.set("test-private-key")
            window.close()
            self.assertNotIn("test-private-key",(self.path/"plan.json").read_text())
        finally:
            root.destroy()

if __name__=="__main__":unittest.main()
