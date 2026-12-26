# -*- coding: utf-8 -*-
"""Local Radar - Konaklama denetimi (tamamen çevrimdışı pilot).

Bu modül yalnızca yerel anlık görüntü dosyalarını okur; ağ isteği, tarama,
yayın veya Google sorgusu yapmaz. Çıktılar benzersiz bir rapor klasörüne
yazılır ve hiçbir kayıt otomatik olarak silinmez, birleştirilmez veya
doğrulanmış sayılmaz.
"""
import argparse
import csv
import datetime
import hashlib
import ipaddress
import json
import os
import re
import secrets
import sys
import unicodedata
from urllib.parse import quote_plus, urlsplit

SURUM = "1.0.0"
SNAPSHOT_REVISION = "unknown_unverified"
SOURCE_PROVENANCE = "user_selected_unverified"
LICENSE = "ODbL-1.0"
ATTRIBUTION = (
    "© OpenStreetMap katkıcıları (ODbL 1.0) — Konaklama Atlası anlık görüntüsü "
    + SNAPSHOT_REVISION + " (kaynak beyanı; revizyon doğrulanmadı)"
)
DEFAULT_INPUT_REL = os.path.join("output", "konaklama-pilot-input", "data")
DEFAULT_OUTPUT_REL = os.path.join("output", "konaklama-denetim")
REQUIRED_PROVINCES = ("41", "54")
PROVINCE_NAMES = {"41": "Kocaeli", "54": "Sakarya"}
OSM_ID_RE = re.compile(r"^osm:(node|way|relation):(\d+)$")

BUCKET_NORMAL = "normal_oneri"
BUCKET_REVIEW = "inceleme"
BUCKET_YURT = "yurt"
BUCKET_OUT = "kapsam_disi"
BUCKETS = (BUCKET_NORMAL, BUCKET_REVIEW, BUCKET_YURT, BUCKET_OUT)
BUCKET_LABELS = {
    BUCKET_NORMAL: "Normal öneri (doğrulanmamış)",
    BUCKET_REVIEW: "İncelemeye ayrılan",
    BUCKET_YURT: "Yurt (ayrı kapsam)",
    BUCKET_OUT: "Açık kapsam dışı",
}

PRIORITIES = ("P1", "P2", "P3")
PRIORITY_ORDER = {p: i for i, p in enumerate(PRIORITIES)}
PRIORITY_LABELS = {"P1": "P1 Yüksek", "P2": "P2 Orta", "P3": "P3 Düşük"}

OUT_OF_SCOPE_TYPES = {
    "polisevi",
}
SENSITIVE_TYPES = {"polisevi", "askeri", "jandarma", "karakol"}
SENSITIVE_PHRASES = (
    "polisevi", "polis evi", "askeri", "askeriye", "jandarma", "karakol",
    "emniyet mudurlugu", "ordu evi", "subay lojmani", "kolluk",
)
INSTITUTIONAL_TYPES = {"ogretmenevi"}
PUBLIC_INSTITUTION_PHRASES = (
    "universite", "universitesi", "belediye", "belediyesi", "bakanlik",
    "bakanligi", "milli egitim", "meb", "valilik", "valiligi", "kaymakamlik",
    "kamu", "devlet", "mudurluk", "mudurlugu", "baskanlik", "baskanligi",
    "hastane", "hastanesi", "fakulte", "fakultesi", "kampus", "kyk",
    "tuvasas", "tcdd", "dsi", "karayollari", "vakif", "vakfi",
)
YURT_PHRASES = (
    "yurt", "ogrenci yurdu", "ogrenci yurtlari", "kiz yurdu", "erkek yurdu",
    "yuksek ogrenim yurdu", "kyk",
)
NOT_LODGING_STATUSES = {"not_lodging", "not_lodging_verified", "out_of_scope"}

# Kod -> (varsayılan öncelik, Türkçe açıklama)
ISSUE_META = {
    "name_missing": ("P1", "Tesis adı eksik"),
    "coordinates_missing_or_invalid": ("P1", "Koordinat eksik veya geçersiz"),
    "location_source_unverified": ("P2", "Koordinat kaynağı doğrulanmamış"),
    "duplicate_reasons": ("P1", "Kalite dizininde yinelenme nedeni var"),
    "duplicate_review_flag": ("P1", "Kayıt yinelenme incelemesinde işaretli"),
    "district_unknown": ("P1", "İlçe bilgisi bilinmiyor"),
    "district_conflict": ("P1", "İlçe ataması çelişkili"),
    "district_osm_mismatch": ("P1", "OSM ilçe beyanı ile atanan ilçe farklı"),
    "district_boundary_review": ("P1", "İlçe sınırı incelemesi gerekli"),
    "name_district_conflict": ("P2", "Ad ile ilçe çelişkili görünüyor"),
    "unsafe_or_invalid_website": ("P2", "Site adresi güvenli/geçerli değil"),
    "missing_phone": ("P3", "Kurumsal telefon eksik (bilinmiyor)"),
    "missing_website": ("P3", "Kurumsal site eksik (bilinmiyor)"),
    "missing_address": ("P3", "Adres eksik (bilinmiyor)"),
    "sensitive_facility": ("P1", "Polis/askeri veya kısıtlı tesis olabilir"),
    "institutional_facility": ("P2", "Kamu kurumu/öğretmenevi veya kamu misafirhanesi olabilir; erişim belirsiz"),
    "review_not_lodging": ("P1", "İnceleme kaydı: konaklama değil"),
    "favorite_retired": ("P1", "Favori kaydından çıkarılmış"),
    "yurt_scope": ("P3", "Öğrenci yurdu ayrı kapsamda"),
    "out_of_scope_type": ("P3", "Tür açık kapsam dışında"),
    "flag_closure_hint": ("P1", "Kalite bayrağı: kapanmış olabilir"),
    "flag_nonlodging_hint": ("P1", "Kalite bayrağı: konaklama olmayabilir"),
    "flag_subpoi_hint": ("P1", "Kalite bayrağı: alt nokta olabilir"),
    "flag_camp_point_hint": ("P2", "Kalite bayrağı: kamp noktası olabilir"),
    "unknown_quality_flag": ("P2", "Bilinmeyen kalite bayrağı"),
}


class InputError(ValueError):
    """Girdi doğrulaması başarısız olduğunda fırlatılır (fail-closed)."""


def _fold(text):
    text = str(text).replace("İ", "i").replace("I", "i")
    text = text.translate(str.maketrans("çğıöşüÇĞİÖŞÜ", "cgiosuCGIOSU"))
    text = unicodedata.normalize("NFKD", text)
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    return text.lower()


def _norm_text(text):
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9]+", " ", _fold(text))).strip()


def _norm_type(value):
    return re.sub(r"[^a-z0-9]+", "_", _fold(value)).strip("_")


def _has_phrase(norm_text, phrase):
    p = _norm_text(phrase)
    if not p:
        return False
    return (" " + p + " ") in (" " + norm_text + " ")


def _is_number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def osm_id_parts(record_id):
    if not isinstance(record_id, str):
        raise InputError("OSM kimliği metin olmalı")
    match = OSM_ID_RE.match(record_id)
    if not match:
        raise InputError(f"Geçersiz OSM kimliği: {record_id!r}")
    return match.group(1), match.group(2)


def osm_url_for_id(record_id):
    kind, number = osm_id_parts(record_id)
    return f"https://www.openstreetmap.org/{kind}/{number}"


def guvenli_url(url):
    """HTTP(S) adres biçimini denetler; DNS, yönlendirme ve erişim doğrulamaz."""
    if not isinstance(url, str):
        return False
    u = url.strip()
    if not u or len(u) > 2048:
        return False
    if any(ord(ch) < 32 or ch == "\\" for ch in u):
        return False
    if any(ch.isspace() for ch in u):
        return False
    try:
        parts = urlsplit(u)
    except ValueError:
        return False
    if parts.scheme.lower() not in ("http", "https"):
        return False
    if parts.username or parts.password:
        return False
    host = parts.hostname
    if not host:
        return False
    host_l = host.lower()
    if host_l.startswith(".") or host_l.endswith(".") or ".." in host_l:
        return False
    try:
        ip = ipaddress.ip_address(host_l)
        if not ip.is_global or ip.is_multicast or ip.is_reserved:
            return False
    except ValueError:
        # Browser URL parsers can accept noncanonical numeric IPv4 representations.
        # A numeric/hex last label is not permitted as a DNS fallback.
        try:
            ascii_host = host_l.encode("idna").decode("ascii")
        except UnicodeError:
            return False
        labels = ascii_host.split(".")
        if (len(labels) < 2 or len(ascii_host) > 253
                or any(not re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", label)
                       for label in labels)
                or re.fullmatch(r"(?:[0-9]+|0x[0-9a-f]+)", labels[-1])):
            return False
        blocked = ("localhost", "local", "localdomain", "internal", "home.arpa",
                   "lan", "intranet", "corp", "home", "test", "invalid", "example", "onion")
        if any(ascii_host == suffix or ascii_host.endswith("." + suffix) for suffix in blocked):
            return False
    try:
        port = parts.port
    except ValueError:
        return False
    if port is not None and not (1 <= port <= 65535):
        return False
    return True


def _safe_url_value(url):
    if not isinstance(url, str):
        return None
    u = url.strip()
    return u if guvenli_url(u) else None


def _read_json(path, label):
    if not os.path.isfile(path):
        raise InputError(f"Eksik giriş dosyası: {label}")
    try:
        with open(path, "rb") as fh:
            raw = fh.read()
    except OSError as exc:
        raise InputError(f"Giriş dosyası okunamadı ({label}): {exc}") from exc
    try:
        data = json.loads(raw.decode("utf-8"))
    except Exception as exc:
        raise InputError(f"Bozuk JSON ({label}): {exc}") from exc
    if not isinstance(data, dict):
        raise InputError(f"Kök nesne sözlük olmalı: {label}")
    return data, raw


def _validate_provinces(data):
    if not isinstance(data, dict) or not data:
        raise InputError("provinces.json sözlük olmalı")
    for code in REQUIRED_PROVINCES:
        if code not in data:
            raise InputError(f"provinces.json içinde il yok: {code}")
    for code, meta in data.items():
        if not isinstance(code, str) or not re.match(r"^\d{2}$", code):
            raise InputError(f"Geçersiz il kodu: {code!r}")
        if not isinstance(meta, dict):
            raise InputError(f"İl kaydı sözlük değil: {code}")
        name = meta.get("name")
        districts = meta.get("districts")
        if not isinstance(name, str) or not name.strip():
            raise InputError(f"İl adı eksik: {code}")
        if (not isinstance(districts, list) or not districts or
                any(not isinstance(d, str) or not d.strip() for d in districts)):
            raise InputError(f"İlçe listesi geçersiz: {code}")
        if len(set(districts)) != len(districts):
            raise InputError(f"İlçe listesinde tekrar var: {code}")
        if "center" in meta:
            center = meta["center"]
            if (not isinstance(center, list) or len(center) != 2 or
                    not all(_is_number(x) for x in center)):
                raise InputError(f"İl merkezi geçersiz: {code}")
    if data["41"]["name"] != PROVINCE_NAMES["41"] or data["54"]["name"] != PROVINCE_NAMES["54"]:
        raise InputError("Pilot il adları beklenenle uyuşmuyor (41 Kocaeli, 54 Sakarya)")


def _validate_quality(data, provinces):
    if data.get("schema_version") != 1:
        raise InputError("quality-index.json schema_version 1 değil")
    if data.get("license") != LICENSE:
        raise InputError("quality-index.json lisansı ODbL-1.0 değil")
    if not isinstance(data.get("method"), str) or not data["method"].strip():
        raise InputError("quality-index.json method eksik")
    counts = data.get("counts")
    if not isinstance(counts, dict):
        raise InputError("quality-index.json counts eksik")
    for key in ("duplicate_ids", "reclassified", "review_candidates"):
        if not isinstance(counts.get(key), int) or isinstance(counts.get(key), bool):
            raise InputError(f"quality-index.json counts.{key} sayı değil")
    entries_by_province = data.get("provinces")
    source_sha = data.get("source_sha256")
    if not isinstance(entries_by_province, dict) or not isinstance(source_sha, dict):
        raise InputError("quality-index.json provinces/source_sha256 eksik")
    for code in REQUIRED_PROVINCES:
        if not isinstance(entries_by_province.get(code), dict):
            raise InputError(f"quality-index.json il kaydı yok: {code}")
        digest = source_sha.get(code)
        if not isinstance(digest, str) or not re.match(r"^[0-9a-f]{64}$", digest):
            raise InputError(f"quality-index.json kaynak hash yok/geçersiz: {code}")

    dup_total = type_total = flag_total = 0
    for code, entries in entries_by_province.items():
        if code not in provinces:
            raise InputError(f"quality-index.json bilinmeyen il: {code}")
        if not isinstance(entries, dict):
            raise InputError(f"quality-index.json il girdisi sözlük değil: {code}")
        for rid, info in entries.items():
            osm_id_parts(rid)
            if not isinstance(info, dict) or not info:
                raise InputError(f"quality-index.json kayıt girdisi geçersiz: {rid}")
            if "duplicate_reasons" in info:
                reasons = info["duplicate_reasons"]
                if (not isinstance(reasons, list) or not reasons or
                        any(not isinstance(r, str) or not r.strip() for r in reasons)):
                    raise InputError(f"Geçersiz duplicate_reasons: {rid}")
                dup_total += 1
            if "flags" in info:
                flags = info["flags"]
                if (not isinstance(flags, list) or not flags or
                        any(not isinstance(f, str) or not f.strip() for f in flags)):
                    raise InputError(f"Geçersiz flags: {rid}")
                flag_total += 1
            if "type" in info:
                if not isinstance(info["type"], str) or not info["type"].strip():
                    raise InputError(f"Geçersiz type: {rid}")
                type_total += 1
            if not ({"duplicate_reasons", "flags", "type"} & set(info)):
                raise InputError(f"quality-index.json bilinmeyen girdi alanları: {rid}")
    if (dup_total != counts["duplicate_ids"] or
            type_total != counts["reclassified"] or
            flag_total != counts["review_candidates"]):
        raise InputError("quality-index.json counts toplamları kayıtlarla uyuşmuyor")
    return source_sha


def _validate_osm(code, data, raw, provinces, source_sha):
    if hashlib.sha256(raw).hexdigest() != source_sha[code]:
        raise InputError(f"osm/{code}.json SHA-256 quality-index ile uyuşmuyor")
    if data.get("schema_version") != 1:
        raise InputError(f"osm/{code}.json schema_version 1 değil")
    if data.get("province_code") != code:
        raise InputError(f"osm/{code}.json province_code uyuşmuyor")
    if data.get("province") != provinces[code]["name"]:
        raise InputError(f"osm/{code}.json il adı uyuşmuyor")
    if data.get("dataset") != "osm":
        raise InputError(f"osm/{code}.json dataset osm değil")
    for key in ("district_source", "contact_source"):
        source = data.get(key)
        if not isinstance(source, dict):
            raise InputError(f"osm/{code}.json {key} eksik")
        if source.get("license") != LICENSE:
            raise InputError(f"osm/{code}.json {key} lisansı ODbL-1.0 değil")
    records = data.get("records")
    if not isinstance(records, list):
        raise InputError(f"osm/{code}.json records listesi boş/geçersiz")
    districts = set(provinces[code]["districts"])
    seen = set()
    for rec in records:
        if not isinstance(rec, dict):
            raise InputError(f"osm/{code}.json kayıt sözlük değil")
        for key in ("id", "name", "type", "province", "district", "address",
                    "lat", "lon", "location_status", "phone", "website", "source",
                    "duplicate_review"):
            if key not in rec:
                raise InputError(f"osm/{code}.json kayıt alanı eksik: {key}")
        rid = rec["id"]
        kind, number = osm_id_parts(rid)
        expected_url = f"https://www.openstreetmap.org/{kind}/{number}"
        if rid in seen:
            raise InputError(f"osm/{code}.json tekrarlanan kimlik: {rid}")
        seen.add(rid)
        if rec["name"] is not None and not isinstance(rec["name"], str):
            raise InputError(f"Kayıt adı metin değil: {rid}")
        if not isinstance(rec["type"], str) or not rec["type"].strip():
            raise InputError(f"Kayıt türü geçersiz: {rid}")
        if rec["province"] != provinces[code]["name"]:
            raise InputError(f"Kayıt ili uyuşmuyor: {rid}")
        if rec["district"] is not None:
            if not isinstance(rec["district"], str) or rec["district"] not in districts:
                raise InputError(f"Kayıt ilçesi il listesinde değil: {rid}")
        for key in ("address", "phone", "website"):
            if rec[key] is not None and not isinstance(rec[key], str):
                raise InputError(f"Kayıt {key} alanı metin değil: {rid}")
        for key in ("lat", "lon"):
            val = rec[key]
            if val is not None and not _is_number(val):
                raise InputError(f"Kayıt {key} sayı değil: {rid}")
        if _is_number(rec["lat"]) and not (-90 <= rec["lat"] <= 90):
            raise InputError(f"Enlem aralık dışı: {rid}")
        if _is_number(rec["lon"]) and not (-180 <= rec["lon"] <= 180):
            raise InputError(f"Boylam aralık dışı: {rid}")
        if not isinstance(rec["location_status"], str) or not rec["location_status"].strip():
            raise InputError(f"Kayıt konum durumu geçersiz: {rid}")
        if not isinstance(rec["duplicate_review"], bool):
            raise InputError(f"Kayıt duplicate_review bool değil: {rid}")
        source = rec["source"]
        if not isinstance(source, dict):
            raise InputError(f"Kayıt source sözlük değil: {rid}")
        if source.get("license") != LICENSE:
            raise InputError(f"Kayıt kaynak lisansı ODbL-1.0 değil: {rid}")
        if source.get("provider") != "osm" or source.get("url") != expected_url:
            raise InputError(f"Kayıt OSM kaynağı/URL uyuşmuyor: {rid}")
        assignment = rec.get("district_assignment")
        if assignment is None:
            assignment = {}
        if not isinstance(assignment, dict):
            raise InputError(f"district_assignment sözlük değil: {rid}")
        osm_declared = assignment.get("osm_declared_district")
        if osm_declared is not None and (not isinstance(osm_declared, str) or not osm_declared.strip()):
            raise InputError(f"osm_declared_district geçersiz: {rid}")
        if "conflict" in assignment and not isinstance(assignment["conflict"], bool):
            raise InputError(f"district_assignment.conflict bool değil: {rid}")
    return seen


def _validate_reviews(code, data, known_ids):
    if data.get("province_code") != code:
        raise InputError(f"reviews/{code}.json province_code uyuşmuyor")
    reviews = data.get("reviews")
    if not isinstance(reviews, list):
        raise InputError(f"reviews/{code}.json reviews listesi değil")
    result = {}
    for item in reviews:
        if not isinstance(item, dict):
            raise InputError(f"reviews/{code}.json kayıt sözlük değil")
        rid = item.get("id")
        if rid not in known_ids:
            raise InputError(f"reviews/{code}.json bilinmeyen OSM kimliği: {rid!r}")
        if rid in result:
            raise InputError(f"reviews/{code}.json tekrarlanan kimlik: {rid}")
        status = item.get("status")
        if not isinstance(status, str) or not status.strip():
            raise InputError(f"reviews/{code}.json durum geçersiz: {rid}")
        for key in ("note", "source_url", "reviewed_at"):
            val = item.get(key)
            if val is not None and not isinstance(val, str):
                raise InputError(f"reviews/{code}.json {key} metin değil: {rid}")
        source_url = item.get("source_url")
        if source_url and not guvenli_url(source_url):
            raise InputError(f"reviews/{code}.json kaynak URL güvenli değil: {rid}")
        result[rid] = dict(item)
    return result


def _validate_favorites(data):
    if data.get("schema_version") != 1:
        raise InputError("favorite-retirements.json schema_version 1 değil")
    records = data.get("records")
    if not isinstance(records, dict):
        raise InputError("favorite-retirements.json records sözlük değil")
    for rid in records:
        osm_id_parts(rid)
    return set(records.keys())


def load_inputs(input_dir):
    """Girdi anlık görüntüsünü okur ve şema/hash/kimlik açısından doğrular."""
    input_dir = os.path.abspath(input_dir)
    files = []

    provinces, raw = _read_json(os.path.join(input_dir, "provinces.json"), "provinces.json")
    _validate_provinces(provinces)
    files.append({"path": "provinces.json", "sha256": hashlib.sha256(raw).hexdigest()})

    quality, raw = _read_json(os.path.join(input_dir, "quality-index.json"), "quality-index.json")
    source_sha = _validate_quality(quality, provinces)
    files.append({"path": "quality-index.json", "sha256": hashlib.sha256(raw).hexdigest()})

    favorites, raw = _read_json(
        os.path.join(input_dir, "favorite-retirements.json"), "favorite-retirements.json")
    retired_ids = _validate_favorites(favorites)
    files.append({"path": "favorite-retirements.json", "sha256": hashlib.sha256(raw).hexdigest()})

    osm_data = {}
    review_data = {}
    all_seen = set()
    for code in REQUIRED_PROVINCES:
        rel = f"osm/{code}.json"
        osm, raw = _read_json(os.path.join(input_dir, "osm", f"{code}.json"), rel)
        seen = _validate_osm(code, osm, raw, provinces, source_sha)
        overlap = all_seen & seen
        if overlap:
            raise InputError(f"İller arasında tekrarlanan OSM kimliği: {sorted(overlap)[0]}")
        all_seen |= seen
        files.append({
            "path": rel,
            "sha256": hashlib.sha256(raw).hexdigest(),
            "records": len(osm["records"]),
        })
        quality_ids = set(quality["provinces"][code].keys())
        missing_in_osm = quality_ids - seen
        if missing_in_osm:
            raise InputError(
                f"quality-index.json içindeki kimlik osm/{code}.json'da yok: "
                f"{sorted(missing_in_osm)[0]}")
        osm_data[code] = {"meta": {k: v for k, v in osm.items() if k != "records"},
                          "records": osm["records"], "sha256": files[-1]["sha256"]}
        review_rel = f"reviews/{code}.json"
        review_path = os.path.join(input_dir, "reviews", f"{code}.json")
        review_required = code == "41" or bool(provinces[code].get("review_available"))
        if review_required or os.path.exists(review_path):
            review, raw = _read_json(review_path, review_rel)
            review_data[code] = _validate_reviews(code, review, seen)
            files.append({"path": review_rel, "sha256": hashlib.sha256(raw).hexdigest()})

    return {
        "input_dir": input_dir,
        "provinces": provinces,
        "quality": quality,
        "reviews": review_data,
        "retired_ids": retired_ids,
        "osm": osm_data,
        "files": files,
    }


def _add_issue(issues, seen_codes, code, severity=None, detail=""):
    base_severity = ISSUE_META.get(code, ("P2", code))[0]
    issues.append({
        "code": code,
        "severity": severity or base_severity,
        "detail": str(detail or ""),
    })
    seen_codes.add(code)


def _google_maps_url(rec):
    name = (rec.get("name") or "").strip()
    typ = (rec.get("type") or "").strip()
    district = (rec.get("district") or "").strip()
    province = (rec.get("province") or "").strip()
    if not (name and typ and district and province):
        return None
    query = f"{name}, {typ}, {district}, {province}"
    return "https://www.google.com/maps/search/?api=1&query=" + quote_plus(query, safe="")


def _audit_one(code, rec, quality_entry, review_entry, retired_ids, provinces):
    issues = []
    seen_codes = set()
    name = rec.get("name")
    rec_type = rec.get("type")
    type_norm = _norm_type(rec_type)
    qi_type = (quality_entry or {}).get("type")
    qi_type_norm = _norm_type(qi_type) if isinstance(qi_type, str) else None
    dup_reasons = sorted(set((quality_entry or {}).get("duplicate_reasons", []) or []))
    flags = sorted(set((quality_entry or {}).get("flags", []) or []))
    name_norm = _norm_text(name or "")

    types = {type_norm, qi_type_norm} - {None}
    is_yurt = (bool(types & {"yurt", "ogrenci_yurdu"}) or
               any(_has_phrase(name_norm, p) for p in YURT_PHRASES))
    sensitive = (bool(types & SENSITIVE_TYPES) or
                 any(_has_phrase(_norm_text(t), p) for t in types for p in SENSITIVE_PHRASES) or
                 any(_has_phrase(name_norm, p) for p in SENSITIVE_PHRASES))
    is_institutional = (
        bool(types & INSTITUTIONAL_TYPES) or
        any(_has_phrase(_norm_text(t), p) for t in types for p in ("ogretmenevi", "ogretmen evi", "kamu misafirhanesi", "kamu konuk evi")) or
        (bool(types & {"misafirhane", "konuk_evi", "konukevi"}) and
         any(_has_phrase(name_norm, p) for p in PUBLIC_INSTITUTION_PHRASES))
    )
    is_out_type = bool(types & OUT_OF_SCOPE_TYPES)
    review_status = None
    review_note = None
    is_reviewed_not_lodging = False
    if review_entry:
        review_status = str(review_entry.get("status") or "").strip()
        review_note = review_entry.get("note")
        is_reviewed_not_lodging = _norm_type(review_status) in NOT_LODGING_STATUSES

    if is_yurt:
        _add_issue(issues, seen_codes, "yurt_scope", detail=rec_type)
    if is_out_type:
        _add_issue(issues, seen_codes, "out_of_scope_type", detail=rec_type)
    if sensitive:
        _add_issue(issues, seen_codes, "sensitive_facility", detail=rec_type)
    if is_institutional:
        _add_issue(issues, seen_codes, "institutional_facility", detail=rec_type)
    if review_entry:
        if is_reviewed_not_lodging:
            _add_issue(issues, seen_codes, "review_not_lodging", detail=review_status)
        else:
            rcode = "review_status_" + _norm_type(review_status)
            _add_issue(issues, seen_codes, rcode, severity="P1", detail=review_status)
    if rec.get("id") in retired_ids:
        _add_issue(issues, seen_codes, "favorite_retired", detail="favorite-retirements")

    if dup_reasons:
        _add_issue(issues, seen_codes, "duplicate_reasons", detail=";".join(dup_reasons))
    if rec.get("duplicate_review") is True:
        _add_issue(issues, seen_codes, "duplicate_review_flag", detail="duplicate_review=true")
    for flag in flags:
        fcode = "flag_" + _norm_type(flag)
        if fcode not in ISSUE_META:
            _add_issue(issues, seen_codes, "unknown_quality_flag", detail=flag)
            fcode = "flag_" + _norm_type(flag)
            _add_issue(issues, seen_codes, fcode, detail=flag)
        else:
            _add_issue(issues, seen_codes, fcode, detail=flag)

    if not isinstance(name, str) or not name.strip():
        _add_issue(issues, seen_codes, "name_missing", detail="name")

    lat, lon = rec.get("lat"), rec.get("lon")
    coords_valid = (_is_number(lat) and _is_number(lon) and
                    -90 <= lat <= 90 and -180 <= lon <= 180)
    if not coords_valid:
        _add_issue(issues, seen_codes, "coordinates_missing_or_invalid",
                   detail=f"lat={lat!r}, lon={lon!r}")
    location_status = rec.get("location_status")
    if location_status != "verified":
        _add_issue(issues, seen_codes, "location_source_unverified",
                   detail=str(location_status))

    district = rec.get("district")
    assignment = rec.get("district_assignment") or {}
    osm_declared = assignment.get("osm_declared_district")
    if district is None:
        _add_issue(issues, seen_codes, "district_unknown", detail="district=null")
    if assignment.get("conflict") is True:
        _add_issue(issues, seen_codes, "district_conflict", detail="conflict=true")
    if assignment.get("status") == "boundary_review":
        _add_issue(issues, seen_codes, "district_boundary_review",
                   detail=str(assignment.get("boundary_distance_m")))
    if osm_declared and osm_declared != district:
        _add_issue(issues, seen_codes, "district_osm_mismatch",
                   detail=f"osm={osm_declared}; atanan={district}")
    name_district_conflict = False
    if isinstance(name, str) and name.strip() and district:
        mentioned = [d for d in provinces[code]["districts"]
                     if _has_phrase(name_norm, d)]
        if mentioned and district not in mentioned:
            name_district_conflict = True
            _add_issue(issues, seen_codes, "name_district_conflict",
                       detail=f"ad={'/'.join(mentioned)}; ilce={district}")

    phone = rec.get("phone")
    address = rec.get("address")
    raw_website = rec.get("website")
    has_phone = isinstance(phone, str) and bool(phone.strip())
    has_address = isinstance(address, str) and bool(address.strip())
    has_website = isinstance(raw_website, str) and bool(raw_website.strip())
    safe_website = _safe_url_value(raw_website) if has_website else None
    website_status = "missing"
    if has_website:
        if safe_website:
            website_status = "allowed"
        else:
            website_status = "rejected_unsafe"
            _add_issue(issues, seen_codes, "unsafe_or_invalid_website",
                       detail="website_url")
    if not has_phone:
        _add_issue(issues, seen_codes, "missing_phone", detail="phone=null/empty")
    if not has_website:
        _add_issue(issues, seen_codes, "missing_website", detail="website=null/empty")
    if not has_address:
        _add_issue(issues, seen_codes, "missing_address", detail="address=null/empty")

    review_needed = bool(
        dup_reasons or rec.get("duplicate_review") or flags or
        review_entry is not None or rec.get("id") in retired_ids or
        not coords_valid or not isinstance(name, str) or not name.strip() or
        district is None or assignment.get("conflict") is True or
        assignment.get("status") == "boundary_review" or
        (osm_declared and osm_declared != district) or
        name_district_conflict or sensitive or is_institutional or
        (has_website and not safe_website)
    )
    if is_out_type or sensitive or is_reviewed_not_lodging:
        bucket = BUCKET_OUT
    elif is_yurt:
        bucket = BUCKET_YURT
    elif review_needed:
        bucket = BUCKET_REVIEW
    else:
        bucket = BUCKET_NORMAL

    priority = min((item["severity"] for item in issues if item["severity"] in PRIORITY_ORDER),
                   key=lambda x: PRIORITY_ORDER[x], default="P3")

    google_url = _google_maps_url(rec) if bucket == BUCKET_NORMAL else None
    osm_url = osm_url_for_id(rec["id"]) if not (sensitive or is_out_type) else None
    if sensitive or is_out_type:
        safe_website = None
        website_status = "withheld_scope"
    raw_review_source = review_entry.get("source_url") if review_entry else None
    review_source = _safe_url_value(raw_review_source) if raw_review_source and not (sensitive or is_out_type) else None

    return {
        "id": rec["id"],
        "name": name,
        "type": rec_type,
        "province_code": code,
        "province": rec.get("province"),
        "district": district,
        "address": address,
        "phone": phone,
        "website": safe_website,
        "website_status": website_status,
        "lat": lat,
        "lon": lon,
        "location_status": location_status,
        "district_status": assignment.get("status"),
        "district_osm_declared": osm_declared,
        "duplicate_review": bool(rec.get("duplicate_review")),
        "duplicate_reasons": dup_reasons,
        "flags": flags,
        "quality_type": qi_type,
        "review_status": review_status,
        "review_note": review_note,
        "review_source_url": review_source,
        "bucket": bucket,
        "priority": priority,
        "issues": issues,
        "issue_codes": [item["code"] for item in issues],
        "route_eligible": False,
        "active_verified": False,
        "lodging_entry_verified": False,
        "civilian_access": rec.get("civilian_access", "unknown"),
        "certificate_status": rec.get("certificate_status"),
        "last_verified": rec.get("last_verified"),
        "osm_url": osm_url,
        "website_url": safe_website,
        "google_maps_url": google_url,
        "google_maps_allowed": bool(google_url),
        "network_action": "none",
        "license": LICENSE,
        "attribution": ATTRIBUTION,
        "source_revision": SNAPSHOT_REVISION,
        "source_provenance": SOURCE_PROVENANCE,
        "source_revision_verified": False,
    }


def audit_records(inputs):
    quality = inputs["quality"]
    provinces = inputs["provinces"]
    records = []
    for code in REQUIRED_PROVINCES:
        qi_entries = quality["provinces"][code]
        review_entries = inputs["reviews"].get(code, {})
        for rec in inputs["osm"][code]["records"]:
            records.append(_audit_one(
                code, rec, qi_entries.get(rec["id"]),
                review_entries.get(rec["id"]), inputs["retired_ids"], provinces))
    records.sort(key=lambda r: (
        PRIORITY_ORDER.get(r["priority"], 9),
        0 if r["bucket"] == BUCKET_REVIEW else 1,
        r["province_code"], (r["district"] or ""), _fold(r["name"] or ""), r["id"],
    ))

    by_bucket = {b: 0 for b in BUCKETS}
    by_priority = {p: 0 for p in PRIORITIES}
    by_issue = {}
    by_province = {}
    for code in REQUIRED_PROVINCES:
        by_province[code] = {
            "name": provinces[code]["name"],
            "total": 0,
            "by_bucket": {b: 0 for b in BUCKETS},
            "by_priority": {p: 0 for p in PRIORITIES},
            "google_maps_links": 0,
        }
    for rec in records:
        by_bucket[rec["bucket"]] += 1
        by_priority[rec["priority"]] += 1
        for issue_code in rec["issue_codes"]:
            by_issue[issue_code] = by_issue.get(issue_code, 0) + 1
        prov = by_province[rec["province_code"]]
        prov["total"] += 1
        prov["by_bucket"][rec["bucket"]] += 1
        prov["by_priority"][rec["priority"]] += 1
        if rec["google_maps_allowed"]:
            prov["google_maps_links"] += 1

    summary = {
        "total": len(records),
        "by_bucket": by_bucket,
        "by_priority": by_priority,
        "by_issue": dict(sorted(by_issue.items())),
        "by_province": by_province,
        "google_maps_links": sum(1 for r in records if r["google_maps_allowed"]),
        "osm_links": sum(1 for r in records if r["osm_url"]),
        "website_links": sum(1 for r in records if r["website_url"]),
        "route_eligible": 0,
        "network_actions": 0,
    }
    return {
        "schema_version": 1,
        "mode": "offline_dry_run",
        "version": SURUM,
        "source_revision": SNAPSHOT_REVISION,
        "source_provenance": SOURCE_PROVENANCE,
        "source_revision_verified": False,
        "license": LICENSE,
        "attribution": ATTRIBUTION,
        "route_eligible": False,
        "network_access": False,
        "input_files": inputs["files"],
        "record_counts": {code: len(inputs["osm"][code]["records"])
                          for code in REQUIRED_PROVINCES},
        "summary": summary,
        "records": records,
    }


def _csv_cell(value):
    if value is None:
        return ""
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (list, tuple)):
        value = ";".join(str(v) for v in value)
    text = str(value)
    text = text.replace("\r\n", " ").replace("\r", " ").replace("\n", " ")
    text = "".join(ch for ch in text if ch == "\t" or ord(ch) >= 32)
    stripped = text.lstrip(" \t")
    if text[:1] in ("=", "+", "-", "@", "\t", "\r") or stripped[:1] in ("=", "+", "-", "@"):
        text = "'" + text
    return text


CSV_COLUMNS = [
    "id", "ad", "tur", "il", "ilce", "durum", "oncelik",
    "route_eligible", "sorun_kodlari", "duplicate_reasons", "flags",
    "adres", "telefon", "web_sitesi", "google_haritalar", "google_izinli",
    "osm_baglantisi", "enlem", "boylam", "konum_durumu", "ilce_durumu",
    "inceleme_durumu", "inceleme_notu", "kaynak_revizyon", "lisans", "atf",
]


def _csv_row(rec):
    return [
        rec["id"], rec["name"], rec["type"], rec["province"], rec["district"],
        rec["bucket"], rec["priority"], rec["route_eligible"],
        rec["issue_codes"], rec["duplicate_reasons"], rec["flags"],
        rec["address"], rec["phone"], rec["website"], rec["google_maps_url"],
        rec["google_maps_allowed"], rec["osm_url"], rec["lat"], rec["lon"],
        rec["location_status"], rec["district_status"], rec["review_status"],
        rec["review_note"], SNAPSHOT_REVISION, LICENSE, ATTRIBUTION,
    ]


def _atomik_metin(path, text):
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8", newline="") as fh:
        fh.write(text)
        fh.flush()
        try:
            os.fsync(fh.fileno())
        except OSError:
            pass
    os.replace(tmp, path)


def _csv_text(records):
    import io
    buffer = io.StringIO(newline="")
    writer = csv.writer(buffer, quoting=csv.QUOTE_ALL, lineterminator="\n")
    writer.writerow(CSV_COLUMNS)
    for rec in records:
        writer.writerow([_csv_cell(v) for v in _csv_row(rec)])
    return "\ufeff" + buffer.getvalue()


def _md_escape(value):
    return (str(value).replace("\\", "\\\\").replace("|", "\\|")
            .replace("\r", " ").replace("\n", " "))


def _md_table(headers, rows):
    lines = ["| " + " | ".join(_md_escape(h) for h in headers) + " |",
             "| " + " | ".join("---" for _ in headers) + " |"]
    for row in rows:
        lines.append("| " + " | ".join(_md_escape(v) for v in row) + " |")
    return "\n".join(lines)


def _issue_label(code):
    if code in ISSUE_META:
        return ISSUE_META[code][1]
    if code.startswith("flag_"):
        return "Kalite bayrağı: " + code[5:]
    if code.startswith("review_status_"):
        return "İnceleme durumu: " + code[len("review_status_"):]
    return code


def _ozet_md(report):
    summary = report["summary"]
    lines = [
        "# Konaklama Denetimi — Çevrimdışı Dry Run Özeti",
        "",
        f"- Üretim zamanı: {report['generated_at']}",
        f"- Mod: `{report['mode']}` (ağ isteği yok, yayın yok)",
        f"- Kaynak revizyonu: `{SNAPSHOT_REVISION}` (girdi kaynağı bağımsız doğrulanmadı)",
        "- Dosya SHA-256 değerleri içerik bütünlüğü içindir; bağımsız yayın revizyonu kanıtı değildir.",
        f"- Lisans/atıf: {ATTRIBUTION}",
        "- `route_eligible`: tüm kayıtlarda `false` (aktiflik/konaklama girişi doğrulanmadı)",
        "- Eksik değerler bilinmiyor kabul edilir; otomatik silme, birleştirme veya doğrulama yoktur.",
        "",
        "## Girdi dosyaları",
        "",
    ]
    file_rows = [[f["path"], f["sha256"], f.get("records", "-")] for f in report["input_files"]]
    lines.append(_md_table(["Dosya", "SHA-256", "Kayıt"], file_rows))
    lines += ["", "## Kayıt adetleri", "",
              _md_table(["İl", "Kod", "Toplam", "Normal öneri", "İnceleme", "Yurt", "Kapsam dışı", "Google linki"],
                        [[v["name"], code, v["total"],
                          v["by_bucket"][BUCKET_NORMAL], v["by_bucket"][BUCKET_REVIEW],
                          v["by_bucket"][BUCKET_YURT], v["by_bucket"][BUCKET_OUT],
                          v["google_maps_links"]]
                         for code, v in summary["by_province"].items()])]
    total_row = [[
        "Toplam", "", summary["total"],
        summary["by_bucket"][BUCKET_NORMAL],
        summary["by_bucket"][BUCKET_REVIEW],
        summary["by_bucket"][BUCKET_YURT],
        summary["by_bucket"][BUCKET_OUT],
        summary["google_maps_links"],
    ]]
    lines.append(_md_table(
        ["Kapsam", "Kod", "Toplam", "Normal öneri", "İnceleme", "Yurt", "Kapsam dışı", "Google linki"],
        total_row))
    lines += ["", "## Durum ve öncelik dağılımı", ""]
    lines.append(_md_table(["Durum", "Adet"],
                           [[BUCKET_LABELS[b], summary["by_bucket"][b]] for b in BUCKETS]))
    lines.append("")
    lines.append(_md_table(["Öncelik", "Adet"],
                           [[PRIORITY_LABELS[p], summary["by_priority"][p]] for p in PRIORITIES]))
    lines += ["", "## Kalite sorunları (kayıt sayısı)", ""]
    issue_rows = []
    for code, count in summary["by_issue"].items():
        sev = ISSUE_META.get(code, ("P2", ""))[0]
        issue_rows.append([code, sev, _issue_label(code), count])
    lines.append(_md_table(["Kod", "Öncelik", "Açıklama", "Adet"], issue_rows))
    lines += [
        "",
        "## Bağlantı güvenliği",
        "",
        f"- OpenStreetMap kaynak bağlantısı: {summary['osm_links']} kayıt",
        f"- İzinli/güvenli site bağlantısı: {summary['website_links']} kayıt",
        f"- Google Haritalar bağlantısı yalnızca normal öneri kayıtları için üretildi: {summary['google_maps_links']}",
        "- Şüpheli/istisna, yurt, kapsam dışı ve inceleme kayıtlarında Google Haritalar bağlantısı yoktur.",
        "- Google bağlantıları yalnız bireysel kullanıcı tıklaması içindir; otomatik istek, kazıma, yorum/puan/Place ID veya fiyat sorgusu yoktur.",
        "",
        "## Rapor dosyaları",
        "",
        "- `ozet.md` — bu özet",
        "- `tesisler.json` — tüm kayıtlar ve meta veriler",
        "- `tesisler.csv` — UTF-8 (BOM) güvenli CSV, formül enjeksiyonuna karşı kaçışlı",
        "- `manuel_inceleme_kuyrugu.csv` — öncelik sıralı tesis inceleme kuyruğu",
        "",
    ]
    return "\n".join(lines)


def write_report(report, output_root, now=None):
    """Benzersiz rapor klasörüne özet MD, JSON ve güvenli CSV dosyalarını yazar."""
    now = now or datetime.datetime.now()
    os.makedirs(output_root, exist_ok=True)
    stamp = now.strftime("%Y%m%d_%H%M%S")
    report_dir = None
    for _ in range(25):
        candidate = os.path.join(output_root, f"{stamp}_{secrets.token_hex(3)}")
        try:
            os.makedirs(candidate, exist_ok=False)
            report_dir = candidate
            break
        except FileExistsError:
            continue
    if report_dir is None:
        raise RuntimeError("Benzersiz rapor klasörü oluşturulamadı")
    report = dict(report)
    if "generated_at" not in report:
        report["generated_at"] = now.isoformat(timespec="seconds")
    report["output_files"] = ["ozet.md", "tesisler.json", "tesisler.csv", "manuel_inceleme_kuyrugu.csv"]
    _atomik_metin(os.path.join(report_dir, "ozet.md"), _ozet_md(report))
    _atomik_metin(os.path.join(report_dir, "tesisler.json"),
                  json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    csv_text = _csv_text(report["records"])
    _atomik_metin(os.path.join(report_dir, "tesisler.csv"), csv_text)
    _atomik_metin(os.path.join(report_dir, "manuel_inceleme_kuyrugu.csv"), csv_text)
    return report_dir, report["output_files"]


def dry_run(input_dir=None, output_root=None, project_root=None, now=None):
    """Tek çevrimdışı dry run: doğrula, denetle ve benzersiz klasöre yaz."""
    root = os.path.abspath(project_root or os.path.dirname(os.path.abspath(__file__)))
    in_dir = input_dir or os.path.join(root, DEFAULT_INPUT_REL)
    out_root = output_root or os.path.join(root, DEFAULT_OUTPUT_REL)
    inputs = load_inputs(in_dir)
    report = audit_records(inputs)
    now = now or datetime.datetime.now()
    report["generated_at"] = now.isoformat(timespec="seconds")
    report_dir, output_files = write_report(report, out_root, now=now)
    report["report_dir"] = report_dir
    report["output_files"] = output_files
    return report


def main(argv=None):
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass
    parser = argparse.ArgumentParser(
        description="Local Radar - çevrimdışı konaklama denetimi (ağ isteği/yayın yapmaz)")
    parser.add_argument("--dry-run", action="store_true",
                        help="Çevrimdışı denetimi çalıştır ve yerel rapor üret (varsayılan davranış)")
    parser.add_argument("--input-dir", default=None,
                        help="Anlık görüntü veri klasörü (varsayılan: output/konaklama-pilot-input/data)")
    parser.add_argument("--output-root", default=None,
                        help="Rapor kök klasörü (varsayılan: output/konaklama-denetim)")
    parser.add_argument("--json", action="store_true", help="Özeti JSON olarak da yazdır")
    args = parser.parse_args(argv)
    try:
        report = dry_run(input_dir=args.input_dir, output_root=args.output_root)
    except InputError as exc:
        print("HATA (fail-closed): " + str(exc), file=sys.stderr)
        return 2
    summary = report["summary"]
    try:
        shown_dir = os.path.relpath(report["report_dir"], os.getcwd())
    except ValueError:
        shown_dir = os.path.basename(report["report_dir"])
    print("Konaklama denetimi — çevrimdışı dry run tamamlandı")
    print(f"Rapor: {shown_dir}")
    print(f"Kaynak revizyonu: {SNAPSHOT_REVISION} · Lisans: {LICENSE}")
    print(f"Toplam kayıt: {summary['total']} "
          f"(41: {summary['by_province']['41']['total']}, 54: {summary['by_province']['54']['total']})")
    print("Durum: " + ", ".join(f"{b}={summary['by_bucket'][b]}" for b in BUCKETS))
    print("Öncelik: " + ", ".join(f"{p}={summary['by_priority'][p]}" for p in PRIORITIES))
    print(f"Google Haritalar bağlantısı: {summary['google_maps_links']} · "
          f"Site bağlantısı: {summary['website_links']} · route_eligible: 0")
    if args.json:
        print(json.dumps({
            "report_dir": shown_dir,
            "source_revision": SNAPSHOT_REVISION,
            "source_provenance": SOURCE_PROVENANCE,
            "source_revision_verified": False,
            "license": LICENSE,
            "summary": summary,
        }, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
