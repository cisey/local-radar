# -*- coding: utf-8 -*-
"""Konaklama denetimi sentetik testleri — ağ isteği/yayın yapmaz."""
import csv
import hashlib
import json
import os
import socket
import tempfile
import unittest
from unittest.mock import patch

import konaklama_denetim as kd


def _rec(num, name="Test Otel", typ="otel", province="Kocaeli", district="İzmit",
         kind="node", **overrides):
    rid = f"osm:{kind}:{num}"
    source = {
        "provider": "osm",
        "url": f"https://www.openstreetmap.org/{kind}/{num}",
        "license": "ODbL-1.0",
    }
    data = {
        "id": rid,
        "name": name,
        "type": typ,
        "province": province,
        "district": district,
        "address": "Test Caddesi 1",
        "lat": 40.75,
        "lon": 29.95,
        "location_status": "source_unverified",
        "phone": "+902620000000",
        "website": "https://example.com/otel",
        "certificate_type": None,
        "certificate_status": None,
        "civilian_access": "unknown",
        "features": {"parking": None, "accessibility": None, "family": None},
        "source": source,
        "last_verified": None,
        "duplicate_review": False,
        "district_assignment": {
            "status": "polygon_match",
            "boundary_distance_m": 100.0,
            "osm_declared_district": None,
            "conflict": False,
        },
        "osm_tourism": "hotel",
        "hotel_stars": None,
        "hotel_stars_source": None,
    }
    data.update(overrides)
    return data


def _make_dataset(root, records_41, records_54, qi_41=None, qi_54=None,
                  reviews_41=None, reviews_54=None, favorites=None,
                  districts_41=None, districts_54=None, write_reviews_41=True):
    os.makedirs(os.path.join(root, "osm"), exist_ok=True)
    os.makedirs(os.path.join(root, "reviews"), exist_ok=True)
    provinces = {
        "41": {
            "name": "Kocaeli",
            "districts": districts_41 or ["İzmit", "Gebze", "Kartepe"],
            "center": [40.81, 29.98],
            "osm_available": True,
            "review_available": True,
        },
        "54": {
            "name": "Sakarya",
            "districts": districts_54 or ["Adapazarı", "Sapanca", "Hendek"],
            "center": [40.77, 30.4],
            "osm_available": True,
            "review_available": False,
        },
    }
    qi_41 = qi_41 or {}
    qi_54 = qi_54 or {}
    source_sha = {}
    for code, records in (("41", records_41), ("54", records_54)):
        meta = provinces[code]
        payload = {
            "schema_version": 1,
            "province_code": code,
            "province": meta["name"],
            "dataset": "osm",
            "retrieved_at": "2026-12-23T09:16:06Z",
            "records": records,
            "district_source": {"provider": "test", "license": "ODbL-1.0"},
            "contact_source": {"provider": "test", "license": "ODbL-1.0"},
        }
        raw = (json.dumps(payload, ensure_ascii=False, indent=1) + "\n").encode("utf-8")
        path = os.path.join(root, "osm", f"{code}.json")
        with open(path, "wb") as fh:
            fh.write(raw)
        source_sha[code] = hashlib.sha256(raw).hexdigest()

    all_qi = {"41": qi_41, "54": qi_54}
    dup_total = type_total = flag_total = 0
    for entries in all_qi.values():
        for info in entries.values():
            if "duplicate_reasons" in info:
                dup_total += 1
            if "type" in info:
                type_total += 1
            if "flags" in info:
                flag_total += 1

    def _dump(name, obj):
        with open(os.path.join(root, name), "w", encoding="utf-8") as fh:
            json.dump(obj, fh, ensure_ascii=False, indent=1)

    _dump("provinces.json", provinces)
    _dump("quality-index.json", {
        "schema_version": 1,
        "license": "ODbL-1.0",
        "method": "synthetic-test",
        "counts": {
            "duplicate_ids": dup_total,
            "reclassified": type_total,
            "review_candidates": flag_total,
        },
        "provinces": all_qi,
        "source_sha256": source_sha,
    })
    _dump("favorite-retirements.json", {"schema_version": 1, "records": favorites or {}})
    if reviews_41 is not None or write_reviews_41:
        _dump("reviews/41.json", {"province_code": "41", "reviews": reviews_41 or []})
    if reviews_54 is not None:
        _dump("reviews/54.json", {"province_code": "54", "reviews": reviews_54})
    return root


def _read_json(path):
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def _write_json(path, data):
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(data, fh, ensure_ascii=False, indent=1)


def _audit(tmp, records_41, records_54, **kwargs):
    root = _make_dataset(tmp, records_41, records_54, **kwargs)
    return kd.audit_records(kd.load_inputs(root))


class KonaklamaDenetimTest(unittest.TestCase):
    def test_gecerli_sentetik_girdi_ve_meta(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = _make_dataset(tmp, [_rec(1)], [_rec(2, province="Sakarya", district="Sapanca")])
            inputs = kd.load_inputs(root)
            self.assertEqual(inputs["quality"]["license"], "ODbL-1.0")
            report = kd.audit_records(inputs)
            self.assertEqual(report["summary"]["total"], 2)
            self.assertEqual(report["summary"]["route_eligible"], 0)
            self.assertEqual(report["license"], "ODbL-1.0")
            self.assertIn("OpenStreetMap", report["attribution"])
            self.assertIn(kd.SNAPSHOT_REVISION, report["attribution"])
            self.assertFalse(report["route_eligible"])
            self.assertFalse(report["network_access"])
            paths = {f["path"]: f for f in report["input_files"]}
            self.assertIn("osm/41.json", paths)
            self.assertEqual(paths["osm/41.json"]["records"], 1)
            self.assertEqual(len(paths["osm/41.json"]["sha256"]), 64)

    def test_sema_ve_hash_hatalarinda_fail_closed(self):
        def missing_file(tmp):
            _make_dataset(tmp, [_rec(1)], [])
            os.remove(os.path.join(tmp, "provinces.json"))

        def corrupt_json(tmp):
            _make_dataset(tmp, [_rec(1)], [])
            with open(os.path.join(tmp, "osm", "41.json"), "w", encoding="utf-8") as fh:
                fh.write("{bozuk")

        def hash_mismatch(tmp):
            _make_dataset(tmp, [_rec(1)], [])
            path = os.path.join(tmp, "osm", "41.json")
            data = _read_json(path)
            data["retrieved_at"] = "2026-12-24T00:00:00Z"
            _write_json(path, data)

        def bad_province_name(tmp):
            _make_dataset(tmp, [_rec(1)], [])
            path = os.path.join(tmp, "osm", "41.json")
            data = _read_json(path)
            data["province"] = "Yanlış"
            _write_json(path, data)
            qpath = os.path.join(tmp, "quality-index.json")
            q = _read_json(qpath)
            with open(path, "rb") as fh:
                q["source_sha256"]["41"] = hashlib.sha256(fh.read()).hexdigest()
            _write_json(qpath, q)

        def refresh_hash(tmp, path):
            qpath = os.path.join(tmp, "quality-index.json")
            q = _read_json(qpath)
            with open(path, "rb") as fh:
                q["source_sha256"]["41"] = hashlib.sha256(fh.read()).hexdigest()
            _write_json(qpath, q)

        def bad_osm_id(tmp):
            _make_dataset(tmp, [_rec(1)], [])
            path = os.path.join(tmp, "osm", "41.json")
            data = _read_json(path)
            data["records"][0]["id"] = "osm:node:abc"
            data["records"][0]["source"]["url"] = "https://www.openstreetmap.org/node/abc"
            _write_json(path, data)
            refresh_hash(tmp, path)

        def source_url_mismatch(tmp):
            _make_dataset(tmp, [_rec(1)], [])
            path = os.path.join(tmp, "osm", "41.json")
            data = _read_json(path)
            data["records"][0]["source"]["url"] = "https://example.com/node/1"
            _write_json(path, data)
            refresh_hash(tmp, path)

        def duplicate_id(tmp):
            _make_dataset(tmp, [_rec(1), _rec(1, name="İkinci")], [])

        def bad_district(tmp):
            _make_dataset(tmp, [_rec(1, district="Olmayan")], [])

        def counts_mismatch(tmp):
            _make_dataset(tmp, [_rec(1)], [], qi_41={"osm:node:1": {"duplicate_reasons": ["shared_phone"]}})
            path = os.path.join(tmp, "quality-index.json")
            q = _read_json(path)
            q["counts"]["duplicate_ids"] = 99
            _write_json(path, q)

        def qi_unknown_id(tmp):
            _make_dataset(tmp, [_rec(1)], [], qi_41={"osm:node:999": {"duplicate_reasons": ["shared_phone"]}})

        def review_unknown_id(tmp):
            _make_dataset(tmp, [_rec(1)], [], reviews_41=[{"id": "osm:node:99", "status": "not_lodging"}])

        def missing_reviews_41(tmp):
            _make_dataset(tmp, [_rec(1)], [], write_reviews_41=False)

        def bad_license(tmp):
            _make_dataset(tmp, [_rec(1)], [])
            path = os.path.join(tmp, "quality-index.json")
            q = _read_json(path)
            q["license"] = "All rights reserved"
            _write_json(path, q)

        def bad_favorite(tmp):
            _make_dataset(tmp, [_rec(1)], [])
            _write_json(os.path.join(tmp, "favorite-retirements.json"),
                        {"schema_version": 1, "records": {"osm:kötü:1": {}}})

        for fn in (missing_file, corrupt_json, hash_mismatch, bad_province_name,
                   bad_osm_id, source_url_mismatch, duplicate_id, bad_district,
                   counts_mismatch, qi_unknown_id, review_unknown_id,
                   missing_reviews_41, bad_license, bad_favorite):
            with self.subTest(case=fn.__name__):
                with tempfile.TemporaryDirectory() as tmp:
                    fn(tmp)
                    with self.assertRaises(kd.InputError):
                        kd.load_inputs(tmp)

    def test_fail_closed_cikti_uretmez(self):
        with tempfile.TemporaryDirectory() as tmp:
            bad = os.path.join(tmp, "data")
            out = os.path.join(tmp, "reports")
            with self.assertRaises(kd.InputError):
                kd.dry_run(input_dir=bad, output_root=out)
            self.assertFalse(os.path.exists(out))

    def test_eksik_alanlar_bilinmiyor_ve_silme_yok(self):
        rec = _rec(1, phone=None, website=None, address=None)
        with tempfile.TemporaryDirectory() as tmp:
            report = _audit(tmp, [rec], [])
            self.assertEqual(report["summary"]["total"], 1)
            out = report["records"][0]
            codes = set(out["issue_codes"])
            self.assertTrue({"missing_phone", "missing_website", "missing_address",
                             "location_source_unverified"} <= codes)
            self.assertIsNone(out["phone"])
            self.assertIsNone(out["website"])
            self.assertIsNone(out["address"])
            self.assertEqual(out["bucket"], kd.BUCKET_NORMAL)
            self.assertFalse(out["route_eligible"])
            self.assertFalse(out["active_verified"])
            self.assertFalse(out["lodging_entry_verified"])
            self.assertIn("location_source_unverified", codes)

    def test_dogrulanmis_konum_bile_konaklama_dogrulanmis_sayilmaz(self):
        rec = _rec(1, location_status="verified", last_verified="2026-12-23")
        with tempfile.TemporaryDirectory() as tmp:
            report = _audit(tmp, [rec], [])
            out = report["records"][0]
            self.assertNotIn("location_source_unverified", out["issue_codes"])
            self.assertFalse(out["route_eligible"])
            self.assertFalse(out["active_verified"])
            self.assertFalse(out["lodging_entry_verified"])
            self.assertEqual(report["summary"]["route_eligible"], 0)

    def test_koordinat_eksik_inceleme_ve_google_yok(self):
        rec = _rec(1, lat=None, lon=None)
        with tempfile.TemporaryDirectory() as tmp:
            report = _audit(tmp, [rec], [])
            out = report["records"][0]
            self.assertEqual(out["bucket"], kd.BUCKET_REVIEW)
            self.assertEqual(out["priority"], "P1")
            self.assertIn("coordinates_missing_or_invalid", out["issue_codes"])
            self.assertIsNone(out["google_maps_url"])
            self.assertFalse(out["google_maps_allowed"])
            self.assertEqual(out["osm_url"], "https://www.openstreetmap.org/node/1")

    def test_duplicate_reasons_flags_ve_istisnalar(self):
        recs_41 = [
            _rec(1, name="Duplicate Otel"),
            _rec(2, name="Duplicate Review Otel", duplicate_review=True),
            _rec(3, name="Kapanmış Otel"),
            _rec(4, name="Alt Nokta Otel"),
            _rec(5, name="Kamp Noktası Otel"),
            _rec(6, name="Bilinmeyen Bayrak Otel"),
            _rec(7, name="Öğrenci Yurdu", typ="yurt"),
            _rec(8, name="Kamp Alanı", typ="kamp"),
            _rec(9, name="Karavan Parkı", typ="karavan"),
            _rec(10, name="Polis Evi", typ="polisevi"),
            _rec(11, name="Askeri Otel", typ="otel"),
            _rec(12, name="İnceleme Bekleyen Otel"),
            _rec(13, name="Eski Favori Otel"),
            _rec(14, name="Yurt Gibi Görünen", typ="otel"),
        ]
        qi_41 = {
            "osm:node:1": {"duplicate_reasons": ["same_name_district", "shared_phone"]},
            "osm:node:3": {"flags": ["closure_hint"]},
            "osm:node:4": {"flags": ["subpoi_hint"]},
            "osm:node:5": {"flags": ["camp_point_hint"]},
            "osm:node:6": {"flags": ["yeni_bayrak"]},
        }
        reviews_41 = [
            {"id": "osm:node:10", "status": "not_lodging", "note": "Polis teyidi"},
            {"id": "osm:node:12", "status": "uncertain", "note": "Elle bakılacak"},
        ]
        favorites = {"osm:node:13": {"reason": "retired"}}
        with tempfile.TemporaryDirectory() as tmp:
            report = _audit(tmp, recs_41, [], qi_41=qi_41,
                            reviews_41=reviews_41, favorites=favorites)
            by_id = {r["id"]: r for r in report["records"]}
            self.assertEqual(report["summary"]["total"], len(recs_41))
            for rid in ("osm:node:1", "osm:node:2", "osm:node:3", "osm:node:4",
                        "osm:node:5", "osm:node:6", "osm:node:12", "osm:node:13"):
                out = by_id[rid]
                self.assertEqual(out["bucket"], kd.BUCKET_REVIEW, rid)
                self.assertIsNone(out["google_maps_url"], rid)
                self.assertFalse(out["google_maps_allowed"], rid)
                self.assertTrue(out["osm_url"].startswith("https://www.openstreetmap.org/"))
            self.assertEqual(by_id["osm:node:1"]["duplicate_reasons"],
                             ["same_name_district", "shared_phone"])
            self.assertIn("duplicate_reasons", by_id["osm:node:1"]["issue_codes"])
            self.assertEqual(by_id["osm:node:2"]["bucket"], kd.BUCKET_REVIEW)
            self.assertIn("duplicate_review_flag", by_id["osm:node:2"]["issue_codes"])
            self.assertIn("flag_closure_hint", by_id["osm:node:3"]["issue_codes"])
            self.assertIn("flag_subpoi_hint", by_id["osm:node:4"]["issue_codes"])
            self.assertIn("flag_camp_point_hint", by_id["osm:node:5"]["issue_codes"])
            self.assertIn("unknown_quality_flag", by_id["osm:node:6"]["issue_codes"])
            self.assertEqual(by_id["osm:node:7"]["bucket"], kd.BUCKET_YURT)
            self.assertEqual(by_id["osm:node:7"]["priority"], "P2")
            self.assertIsNone(by_id["osm:node:7"]["google_maps_url"])
            self.assertEqual(by_id["osm:node:8"]["bucket"], kd.BUCKET_NORMAL)
            self.assertNotIn("out_of_scope_type", by_id["osm:node:8"]["issue_codes"])
            self.assertTrue(by_id["osm:node:8"]["google_maps_allowed"])
            self.assertTrue(by_id["osm:node:8"]["google_maps_url"].startswith(
                "https://www.google.com/maps/search/"))
            self.assertEqual(by_id["osm:node:9"]["bucket"], kd.BUCKET_NORMAL)
            self.assertNotIn("out_of_scope_type", by_id["osm:node:9"]["issue_codes"])
            self.assertTrue(by_id["osm:node:9"]["google_maps_allowed"])
            self.assertEqual(by_id["osm:node:10"]["bucket"], kd.BUCKET_OUT)
            self.assertIn("review_not_lodging", by_id["osm:node:10"]["issue_codes"])
            self.assertEqual(by_id["osm:node:10"]["review_status"], "not_lodging")
            self.assertEqual(by_id["osm:node:11"]["bucket"], kd.BUCKET_OUT)
            self.assertIn("sensitive_facility", by_id["osm:node:11"]["issue_codes"])
            self.assertEqual(by_id["osm:node:12"]["bucket"], kd.BUCKET_REVIEW)
            self.assertIn("review_status_uncertain", by_id["osm:node:12"]["issue_codes"])
            self.assertEqual(by_id["osm:node:13"]["bucket"], kd.BUCKET_REVIEW)
            self.assertIn("favorite_retired", by_id["osm:node:13"]["issue_codes"])
            self.assertEqual(by_id["osm:node:14"]["bucket"], kd.BUCKET_YURT)
            self.assertIn("yurt_scope", by_id["osm:node:14"]["issue_codes"])
            self.assertIsNone(by_id["osm:node:14"]["google_maps_url"])
            self.assertEqual(report["summary"]["google_maps_links"], 2)
            self.assertEqual(report["summary"]["route_eligible"], 0)
            for rec in report["records"]:
                self.assertFalse(rec["route_eligible"])
                self.assertFalse(rec["active_verified"])
                self.assertFalse(rec["lodging_entry_verified"])

    def test_yurt_kamp_karavan_ogretmenevi_ve_misafirhane_ayrimi(self):
        recs = [
            _rec(1, name="Kalite Yurdu", typ="otel"),
            _rec(2, name="Kandıra Öğretmenevi", typ="ogretmenevi"),
            _rec(3, name="NEW ADA KONUK EVİ", typ="misafirhane"),
            _rec(4, name="Kocaeli Üniversitesi Konuk Evi", typ="misafirhane"),
            _rec(5, name="TÜVASAŞ Misafirhanesi", typ="misafirhane"),
            _rec(6, name="Kamp Alanı", typ="kamp"),
            _rec(7, name="Karavan Parkı", typ="karavan"),
            _rec(8, name="Kalite Şüpheli Kamp", typ="kamp"),
            _rec(9, name="Yinelenen Karavan", typ="karavan"),
            _rec(10, name="Polis Evi", typ="polisevi"),
            _rec(11, name="Sınır Kampı", typ="kamp", district=None,
                 district_assignment={"status": "boundary_review",
                                      "boundary_distance_m": 15.0,
                                      "osm_declared_district": None,
                                      "conflict": False}),
        ]
        qi_41 = {
            "osm:node:1": {"type": "yurt"},
            "osm:node:8": {"flags": ["camp_point_hint"]},
            "osm:node:9": {"duplicate_reasons": ["same_name_district"]},
        }
        with tempfile.TemporaryDirectory() as tmp:
            report = _audit(tmp, recs, [], qi_41=qi_41)
            by_id = {r["id"]: r for r in report["records"]}
            self.assertEqual(by_id["osm:node:1"]["bucket"], kd.BUCKET_YURT)
            self.assertEqual(by_id["osm:node:1"]["quality_type"], "yurt")
            self.assertIsNone(by_id["osm:node:1"]["google_maps_url"])
            self.assertEqual(by_id["osm:node:2"]["bucket"], kd.BUCKET_REVIEW)
            self.assertIn("institutional_facility", by_id["osm:node:2"]["issue_codes"])
            self.assertIsNone(by_id["osm:node:2"]["google_maps_url"])
            self.assertEqual(by_id["osm:node:3"]["bucket"], kd.BUCKET_NORMAL)
            self.assertNotIn("institutional_facility", by_id["osm:node:3"]["issue_codes"])
            self.assertTrue(by_id["osm:node:3"]["google_maps_allowed"])
            for rid in ("osm:node:4", "osm:node:5"):
                self.assertEqual(by_id[rid]["bucket"], kd.BUCKET_REVIEW, rid)
                self.assertIn("institutional_facility", by_id[rid]["issue_codes"], rid)
                self.assertNotIn("out_of_scope_type", by_id[rid]["issue_codes"], rid)
                self.assertIsNone(by_id[rid]["google_maps_url"], rid)
            self.assertEqual(by_id["osm:node:6"]["bucket"], kd.BUCKET_NORMAL)
            self.assertTrue(by_id["osm:node:6"]["google_maps_allowed"])
            self.assertEqual(by_id["osm:node:7"]["bucket"], kd.BUCKET_NORMAL)
            self.assertTrue(by_id["osm:node:7"]["google_maps_allowed"])
            self.assertEqual(by_id["osm:node:8"]["bucket"], kd.BUCKET_REVIEW)
            self.assertIn("flag_camp_point_hint", by_id["osm:node:8"]["issue_codes"])
            self.assertIsNone(by_id["osm:node:8"]["google_maps_url"])
            self.assertEqual(by_id["osm:node:9"]["bucket"], kd.BUCKET_REVIEW)
            self.assertIn("duplicate_reasons", by_id["osm:node:9"]["issue_codes"])
            self.assertIsNone(by_id["osm:node:9"]["google_maps_url"])
            self.assertEqual(by_id["osm:node:10"]["bucket"], kd.BUCKET_OUT)
            self.assertIn("sensitive_facility", by_id["osm:node:10"]["issue_codes"])
            self.assertIsNone(by_id["osm:node:10"]["google_maps_url"])
            self.assertEqual(by_id["osm:node:11"]["bucket"], kd.BUCKET_REVIEW)
            self.assertIn("district_boundary_review", by_id["osm:node:11"]["issue_codes"])
            self.assertIsNone(by_id["osm:node:11"]["google_maps_url"])
            self.assertEqual(report["summary"]["google_maps_links"], 3)
            self.assertEqual(report["summary"]["route_eligible"], 0)
            for rec in report["records"]:
                self.assertFalse(rec["route_eligible"])
                self.assertFalse(rec["active_verified"])
                self.assertFalse(rec["lodging_entry_verified"])

    def test_isim_ilce_celiskisi_ve_sinir_durumlari(self):
        recs = [
            _rec(1, name="İzmit Otel", district="Gebze"),
            _rec(2, name="Sınır Otel",
                 district_assignment={"status": "boundary_review",
                                      "boundary_distance_m": 12.0,
                                      "osm_declared_district": "Gebze",
                                      "conflict": False}),
            _rec(3, name="Bilinmeyen İlçe", district=None),
            _rec(4, name="Çelişkili Otel",
                 district_assignment={"status": "polygon_match",
                                      "boundary_distance_m": 50.0,
                                      "osm_declared_district": "İzmit",
                                      "conflict": True}),
        ]
        with tempfile.TemporaryDirectory() as tmp:
            report = _audit(tmp, recs, [])
            by_id = {r["id"]: r for r in report["records"]}
            self.assertEqual(by_id["osm:node:1"]["bucket"], kd.BUCKET_REVIEW)
            self.assertIn("name_district_conflict", by_id["osm:node:1"]["issue_codes"])
            self.assertIsNone(by_id["osm:node:1"]["google_maps_url"])
            self.assertEqual(by_id["osm:node:2"]["bucket"], kd.BUCKET_REVIEW)
            self.assertIn("district_boundary_review", by_id["osm:node:2"]["issue_codes"])
            self.assertIn("district_osm_mismatch", by_id["osm:node:2"]["issue_codes"])
            self.assertEqual(by_id["osm:node:3"]["bucket"], kd.BUCKET_REVIEW)
            self.assertIn("district_unknown", by_id["osm:node:3"]["issue_codes"])
            self.assertEqual(by_id["osm:node:4"]["bucket"], kd.BUCKET_REVIEW)
            self.assertIn("district_conflict", by_id["osm:node:4"]["issue_codes"])
            self.assertIsNone(by_id["osm:node:4"]["google_maps_url"])

    def test_quality_type_fail_closed_and_provenance_unverified(self):
        recs = [_rec(101, name="Test Otel", typ="otel"),
                _rec(102, name="Test Konuk Evi", typ="otel"),
                _rec(103, name="Test Pansiyon", typ="otel")]
        quality = {"osm:node:101": {"type": "polisevi"},
                   "osm:node:102": {"type": "ogretmenevi"},
                   "osm:node:103": {"type": "yurt"}}
        with tempfile.TemporaryDirectory() as tmp:
            report = _audit(tmp, recs, [], qi_41=quality)
            self.assertEqual(report["source_revision"], "unknown_unverified")
            self.assertFalse(report["source_revision_verified"])
            self.assertEqual(report["source_provenance"], "user_selected_unverified")
            by_id = {r["id"]: r for r in report["records"]}
            for num, bucket, issue in [(101, kd.BUCKET_OUT, "sensitive_facility"),
                                       (102, kd.BUCKET_REVIEW, "institutional_facility"),
                                       (103, kd.BUCKET_YURT, "yurt_scope")]:
                rec = by_id[f"osm:node:{num}"]
                self.assertEqual(rec["bucket"], bucket)
                self.assertIn(issue, rec["issue_codes"])
                self.assertIsNone(rec["google_maps_url"])
                self.assertFalse(rec["source_revision_verified"])
            self.assertIsNone(by_id["osm:node:101"]["website_url"])
            self.assertIsNone(by_id["osm:node:101"]["osm_url"])

    def test_noncanonical_ip_and_local_dns_rejected(self):
        for host in ("127.1", "0177.0.0.1", "0x7f.0.0.1", "127.0.0.1",
                     "2130706433", "test.local", "device.home.arpa", "corp.internal",
                     "test.invalid", "test.test", "foo.123", "foo_bar.com",
                     "100.64.0.1", "[::ffff:127.0.0.1]", "169.254.169.254"):
            self.assertFalse(kd.guvenli_url(f"https://{host}/"), host)
        self.assertTrue(kd.guvenli_url("https://example.com/"))
        self.assertTrue(kd.guvenli_url("https://8.8.8.8/"))
        self.assertTrue(kd.guvenli_url("https://[2606:4700:4700::1111]/"))

    def test_normal_google_ve_web_sitesi_guvenligi(self):
        recs = [
            _rec(1, name="Güvenli Otel", typ="otel", district="İzmit",
                 website="https://example.com/otel?x=1"),
            _rec(2, name="Kötü Site Otel", website="javascript:alert(1)"),
            _rec(3, name="Kimlikli Site Otel", website="https://user:pass@example.com/x"),
            _rec(4, name="Yerel Site Otel", website="http://localhost/x"),
            _rec(5, name="IP Site Otel", website="http://127.0.0.1/x"),
            _rec(6, name="Dosya Site Otel", website="file:///etc/passwd"),
            _rec(7, name="Satır Site Otel", website="https://example.com/\nfoo"),
        ]
        with tempfile.TemporaryDirectory() as tmp:
            report = _audit(tmp, recs, [])
            by_id = {r["id"]: r for r in report["records"]}
            normal = by_id["osm:node:1"]
            self.assertEqual(normal["bucket"], kd.BUCKET_NORMAL)
            self.assertEqual(normal["website_url"], "https://example.com/otel?x=1")
            self.assertEqual(normal["website_status"], "allowed")
            gurl = normal["google_maps_url"]
            self.assertTrue(gurl.startswith("https://www.google.com/maps/search/?api=1&query="))
            self.assertIn("G%C3%BCvenli+Otel", gurl)
            self.assertIn("otel", gurl)
            self.assertIn("%C4%B0zmit", gurl)
            self.assertIn("Kocaeli", gurl)
            self.assertNotIn("40.75", gurl)
            self.assertNotIn("29.95", gurl)
            for rid in ("osm:node:2", "osm:node:3", "osm:node:4",
                        "osm:node:5", "osm:node:6", "osm:node:7"):
                out = by_id[rid]
                self.assertIsNone(out["website_url"], rid)
                self.assertEqual(out["website_status"], "rejected_unsafe", rid)
                self.assertIn("unsafe_or_invalid_website", out["issue_codes"], rid)
                self.assertEqual(out["bucket"], kd.BUCKET_REVIEW, rid)
                self.assertIsNone(out["google_maps_url"], rid)
            self.assertTrue(kd.guvenli_url("https://example.com/a"))
            self.assertFalse(kd.guvenli_url("ftp://example.com/a"))
            self.assertFalse(kd.guvenli_url("https://10.0.0.1/a"))
            self.assertFalse(kd.guvenli_url("https://example.com:99999/a"))

    def test_csv_formul_enjeksiyonu_ve_utf8_guvenligi(self):
        recs = [
            _rec(1, name="=cmd|' /C calc'!A0", address="+SUM(A1:A2)",
                 phone="-1+1", website=None),
            _rec(2, name="@SUM(1,1)", address="\t=HYPERLINK(\"http://x\")",
                 phone="  =1", district="Gebze",
                 type="+otel"),
        ]
        with tempfile.TemporaryDirectory() as tmp:
            root = _make_dataset(tmp, recs, [])
            report = kd.audit_records(kd.load_inputs(root))
            out_root = os.path.join(tmp, "raporlar")
            dir1, files = kd.write_report(report, out_root)
            dir2, _ = kd.write_report(report, out_root)
            self.assertNotEqual(dir1, dir2)
            self.assertTrue(os.path.isdir(dir1))
            self.assertEqual(sorted(files), sorted([
                "ozet.md", "tesisler.json", "tesisler.csv", "manuel_inceleme_kuyrugu.csv"]))
            for name in ("tesisler.csv", "manuel_inceleme_kuyrugu.csv"):
                with open(os.path.join(dir1, name), encoding="utf-8-sig", newline="") as fh:
                    rows = list(csv.reader(fh))
                self.assertEqual(rows[0][0], "id")
                self.assertEqual(len(rows), 3)
                for row in rows[1:]:
                    for cell in row:
                        stripped = cell.lstrip(" \t")
                        self.assertNotIn(stripped[:1], ("=", "+", "-", "@"), (name, row))
                        self.assertNotIn("\n", cell)
                        self.assertNotIn("\r", cell)
                flat = ";".join(",".join(r) for r in rows)
                self.assertIn("'=cmd|' /C calc'!A0", flat)
                self.assertIn("'+SUM(A1:A2)", flat)
                self.assertIn("'-1+1", flat)
                self.assertIn("'@SUM(1,1)", flat)
            with open(os.path.join(dir1, "tesisler.json"), encoding="utf-8") as fh:
                data = json.load(fh)
            self.assertEqual(data["license"], "ODbL-1.0")
            self.assertIn(kd.SNAPSHOT_REVISION, data["attribution"])
            self.assertEqual(data["summary"]["route_eligible"], 0)
            with open(os.path.join(dir1, "ozet.md"), encoding="utf-8") as fh:
                md = fh.read()
            self.assertIn(kd.SNAPSHOT_REVISION, md)
            self.assertIn("OpenStreetMap", md)
            self.assertNotIn("=cmd|", md)

    def test_erisim_yok_ve_ag_istegi_yok(self):
        with open(kd.__file__, encoding="utf-8") as fh:
            source = fh.read()
        for forbidden in ("urllib.request", "requests", "playwright", "http.client",
                          "socket", "webbrowser", "urlopen", "subprocess"):
            self.assertNotIn(forbidden, source)
        with tempfile.TemporaryDirectory() as tmp:
            root = _make_dataset(tmp, [_rec(1)], [])
            with patch.object(socket, "socket", side_effect=AssertionError("ağ isteği")):
                report = kd.dry_run(input_dir=root, output_root=os.path.join(tmp, "out"))
            self.assertEqual(report["summary"]["total"], 1)
            self.assertTrue(os.path.isfile(os.path.join(report["report_dir"], "ozet.md")))
            self.assertTrue(os.path.isfile(os.path.join(report["report_dir"], "tesisler.csv")))
            self.assertTrue(os.path.isfile(os.path.join(report["report_dir"], "tesisler.json")))

    def test_cli_dry_run_ve_hata_kodu(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = _make_dataset(tmp, [_rec(1, name="Normal Otel")], [])
            out_root = os.path.join(tmp, "raporlar")
            code = kd.main(["--dry-run", "--input-dir", root, "--output-root", out_root])
            self.assertEqual(code, 0)
            dirs = os.listdir(out_root)
            self.assertEqual(len(dirs), 1)
            self.assertTrue(os.path.isfile(os.path.join(out_root, dirs[0], "ozet.md")))
            bad_code = kd.main(["--dry-run", "--input-dir", os.path.join(tmp, "yok"),
                                "--output-root", os.path.join(tmp, "yok-rapor")])
            self.assertEqual(bad_code, 2)


if __name__ == "__main__":
    unittest.main()
