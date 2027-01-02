"""Local Radar's private station Place ID prototype. No source or public-site writes."""
from __future__ import annotations

import argparse
import collections
import getpass
import hashlib
import json
import math
import os
import re
import tempfile
import unicodedata
import urllib.error
import urllib.request
from pathlib import Path
from typing import Callable

from .file_lock import writer_lock

SOURCE_REVISION = "a13be95061d10cf1a4f6e7626d458fcd351f7812"
SOURCE_ROOT = f"https://raw.githubusercontent.com/cisey/akaryakit-sarj/{SOURCE_REVISION}/"
SOURCES = {
    "yakit": ("istasyonlar_yakit.json", 8461, "d0120c0adee470d2867e646ce91b9f9589870f59bdcb4763f97b022ee4023160"),
    "sarj": ("istasyonlar_sarj.json", 8536, "cccaa488768897dd5a349db5c7e0a7ab8a3bae2efe47f36ccf207880b4ff926d"),
}
PILOT_LIMIT = 50
REQUEST_LIMIT = 100  # fixed lifetime limit per pilot, two requests at most per station
ENDPOINT = "https://places.googleapis.com/v1/places:searchText"
FIELD_MASK = "places.id"  # Never request billable name, location, review or rating fields.
KEY_ENV = "LOCAL_RADAR_MAPS_DEMO_KEY"
FORMAT = "local-radar-station-id-demo-v1"
MAX_INPUT = 10 * 1024 * 1024
MAX_RESPONSE = 128 * 1024
BRANDS = {"OP": "Opet", "PO": "Petrol Ofisi", "SH": "Shell", "TO": "Total", "AY": "Aytemiz",
          "AL": "Alpet", "SU": "Sunpet", "MO": "M Oil", "TP": "TPPD", "KA": "Kadoil"}
KNOWN = {
    ("yakit", "SH", "ÇENESUYU.", "KOCAELİ", "DERİNCE", 40.761624, 29.851381): "ChIJyScTFR5HyxQRqOvUtfdI1wE",
    ("yakit", "PO", "DERİNCE", "KOCAELİ", "DERİNCE", 40.757096, 29.838451): "ChIJ60tk3RlHyxQRaquKVKC6ZJM",
    ("sarj", "zes", "Derince Kipa Kocaeli", "KOCAELİ", "DERİNCE", 40.757598, 29.850741): "ChIJj-4g8BJHyxQROyEU3qitcyY",
    ("yakit", "SH", "25 ARALIK", "GAZİANTEP", "ŞAHİNBEY", 37.039089, 37.379242): "ChIJrVirwprhMRUReAKt_Jit47o",
}
DORU = ("sarj", "LUMİCLE", "27-ŞEHİTKAMİL-MÜCAHİTLER-DORU", "GAZİANTEP", "ŞEHİTKAMİL", 37.080601, 37.364172)
ID_RE = re.compile(r"[A-Za-z0-9_-]{8,512}\Z")


def fold(value: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", value.casefold().replace("ı", "i"))
                   if not unicodedata.combining(c)).strip()


def stable_digest(value) -> str:
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True,
                                     separators=(",", ":")).encode("utf-8")).hexdigest()


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def bounded_request(request, cap, timeout=25):
    # A redirected request must never carry a key to a different host.
    with urllib.request.build_opener(NoRedirect()).open(request, timeout=timeout) as response:
        data = response.read(cap + 1)
    if len(data) > cap:
        raise ValueError("Yanıt boyut sınırını aştı.")
    return data


def atomic_json(path: Path, value) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temp = tempfile.mkstemp(prefix=path.name + ".", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as out:
            json.dump(value, out, ensure_ascii=False, indent=2)
            out.write("\n")
            out.flush()
            os.fsync(out.fileno())
        os.replace(temp, path)
    finally:
        if os.path.exists(temp):
            os.unlink(temp)


def read_bounded(path: Path, limit=MAX_INPUT):
    with path.open("rb") as handle:
        data = handle.read(limit + 1)
    if len(data) > limit:
        raise ValueError("Dosya boyut sınırını aştı.")
    return data


def source_data(source_dir: Path | None = None) -> dict:
    """Use local exact snapshot or read only the user's pinned public repo, not Google."""
    result = {}
    for kind, (name, count, digest) in SOURCES.items():
        if source_dir is None:
            request = urllib.request.Request(SOURCE_ROOT + name, headers={"User-Agent": "Local-Radar-station-pilot/1"})
            raw = bounded_request(request, MAX_INPUT)
        else:
            raw = read_bounded(source_dir / name)
        if hashlib.sha256(raw).hexdigest() != digest:
            raise ValueError(f"{name}: Kaynak sürümü farklı; yeni sürüm ayrı inceleme gerektirir.")
        rows = json.loads(raw)
        if not isinstance(rows, list) or len(rows) != count:
            raise ValueError("Kaynak kayıt sayısı uyuşmuyor.")
        result[kind] = rows
    return result


def row_tuple(kind, row):
    if not isinstance(row, dict) or row.get("tur") != kind:
        raise ValueError("İstasyon türü geçersiz.")
    strings = [row.get(k) for k in ("m", "n", "il", "ic")]
    if not all(isinstance(v, str) and v.strip() and len(v) <= 512 and not any(ord(c) < 32 for c in v) for v in strings):
        raise ValueError("İstasyon kimliği geçersiz.")
    lat, lon = row.get("e"), row.get("b")
    if type(lat) not in (int, float) or type(lon) not in (int, float) or not 35 <= lat <= 43 or not 25 <= lon <= 46:
        raise ValueError("Kaynak koordinatı Türkiye kapsamı dışında.")
    return (kind, *strings, lat, lon)


def inventory(data: dict) -> list[dict]:
    rows = []
    groups = collections.defaultdict(set)
    for kind in SOURCES:
        for index, row in enumerate(data[kind]):
            k, brand, name, city, district, lat, lon = row_tuple(kind, row)
            groups[(lat, lon)].add((city, district))
            # Circularly repeated source rows remain distinct, including raw index and source revision.
            ref = [SOURCE_REVISION, kind, index, stable_digest([k, brand, name, city, district, lat, lon])]
            rows.append({"ref": ref, "kind": k, "brand": BRANDS.get(brand, brand), "brand_code": brand,
                         "name": name, "province": city, "district": district, "lat": lat, "lon": lon,
                         "known_id": KNOWN.get((k, brand, name, city, district, lat, lon)),
                         "coord_review": (k, brand, name, city, district, lat, lon) == DORU})
    for row in rows:
        row["coord_review"] |= len(groups[(row["lat"], row["lon"])]) > 1
    return rows


def select_pilot(rows: list[dict]) -> list[dict]:
    # 25 per province. 4 anchors and review-priority records included, then a varied
    # deterministic sample (four known IDs, source brands, fuel/charge) for accuracy measurement.
    chosen = []
    for city in ("gaziantep", "kocaeli"):
        pool = [r for r in rows if fold(r["province"]) == city]
        priority = sorted(pool, key=lambda r: (not bool(r["known_id"]), not r["coord_review"], r["ref"][3], r["ref"][2]))
        anchors = [r for r in priority if r["known_id"] or r["coord_review"]][:15]
        selected_refs = {tuple(r["ref"]) for r in anchors}
        sample = anchors[:]
        for kind, goal in (("yakit", 13), ("sarj", 12)):
            seen_brands = {fold(r["brand"]) for r in sample if r["kind"] == kind}
            others = [r for r in priority if r["kind"] == kind and tuple(r["ref"]) not in selected_refs]
            while others and sum(r["kind"] == kind for r in sample) < goal and len(sample) < 25:
                at = next((i for i, r in enumerate(others) if fold(r["brand"]) not in seen_brands), 0)
                r = others.pop(at)
                sample.append(r)
                selected_refs.add(tuple(r["ref"]))
                seen_brands.add(fold(r["brand"]))
        sample.extend([r for r in priority if tuple(r["ref"]) not in selected_refs][:25-len(sample)])
        if len(sample) != 25:
            raise ValueError("Pilot için il başına 25 mevcut kayıt gerekli.")
        chosen.extend(sample)
    if len(chosen) != PILOT_LIMIT or len({tuple(r["ref"]) for r in chosen}) != PILOT_LIMIT:
        raise ValueError("Pilot kapsamı geçersiz.")
    return chosen


def prepare(data, output: Path):
    rows = inventory(data)
    selected = select_pilot(rows)
    plan = {"format": FORMAT, "source_revision": SOURCE_REVISION, "mode": "demo_only",
            "publish_approved": False, "field_mask": FIELD_MASK, "inventory_count": len(rows),
            "review_count": sum(r["coord_review"] for r in rows), "pilot_count": len(selected),
            "max_requests": REQUEST_LIMIT, "stations": selected}
    plan["plan_sha256"] = stable_digest(plan)
    output.mkdir(parents=True, exist_ok=True)
    with writer_lock(output / "plan.json"):
        path = output / "plan.json"
        if path.exists():
            if json.loads(read_bounded(path)) != plan:
                raise ValueError("Farklı pilot mevcut; yeni çıktı klasörü seçin.")
        else:
            atomic_json(path, plan)
    return plan


def read_plan(output: Path):
    plan = json.loads(read_bounded(output / "plan.json"))
    if not isinstance(plan, dict):
        raise ValueError("Pilot biçimi geçersiz.")
    digest = plan.get("plan_sha256")
    if (digest != stable_digest({k:v for k,v in plan.items() if k != "plan_sha256"}) or
        plan.get("format") != FORMAT or plan.get("source_revision") != SOURCE_REVISION or
        plan.get("mode") != "demo_only" or plan.get("publish_approved") is not False or
        plan.get("field_mask") != FIELD_MASK or plan.get("max_requests") != REQUEST_LIMIT or
        not isinstance(plan.get("stations"), list) or len(plan["stations"]) != PILOT_LIMIT):
        raise ValueError("Pilot doğrulanamadı.")
    for r in plan["stations"]:
        k = r["kind"]
        t = row_tuple(k, {"tur": k, "m": r["brand_code"], "n": r["name"], "il": r["province"],
                          "ic": r["district"], "e": r["lat"], "b": r["lon"]})
        if (not isinstance(r["ref"], list) or len(r["ref"]) != 4 or r["ref"][:2] != [SOURCE_REVISION,k] or
            type(r["ref"][2]) is not int or not 0 <= r["ref"][2] < SOURCES[k][1] or
            r["ref"][3] != stable_digest(list(t)) or r["brand"] != BRANDS.get(r["brand_code"],r["brand_code"]) or
            type(r["coord_review"]) is not bool or r["known_id"] != KNOWN.get(t)):
            raise ValueError("Pilot kaynak kimliği doğrulanamadı.")
    if len({tuple(r["ref"]) for r in plan["stations"]}) != PILOT_LIMIT:
        raise ValueError("Pilot tekrarlı kayıt içeriyor.")
    return plan


def query_payload(row, phase: int):
    """Two different source-identity searches; never expand to generic bulk discovery."""
    if phase not in (0, 1):
        raise ValueError("İstek aşaması geçersiz.")
    brand, name, district, province = [row[k] for k in ("brand", "name", "district", "province")]
    translate_type = "akaryakıt istasyonu" if row["kind"] == "yakit" else "elektrikli araç şarj istasyonu"
    terms = [brand, name, district, province, translate_type] if phase == 0 else [name, brand, translate_type, district, province]
    payload = {"textQuery": " ".join(dict.fromkeys(terms)), "languageCode": "tr", "regionCode": "TR",
               "includedType": "gas_station" if row["kind"] == "yakit" else "electric_vehicle_charging_station",
               "strictTypeFiltering": True, "pageSize": 5}
    # A suspect pin is never used as location evidence. Reliable-looking source pins
    # are used only for narrowing the second query, not for declaring identity.
    if phase == 1 and not row["coord_review"]:
        lat, lon = row["lat"], row["lon"]
        dy, dx = 0.0055, 0.0055 / max(0.1, math.cos(math.radians(lat)))
        payload["locationRestriction"] = {"rectangle":{"low":{"latitude":lat-dy,"longitude":lon-dx},
                                                         "high":{"latitude":lat+dy,"longitude":lon+dx}}}
    return payload


def fetch_ids(key: str, payload: dict) -> list[str]:
    if not key or any(ord(c) < 33 or ord(c) > 126 for c in key) or len(key) > 256:
        raise ValueError("Demo API anahtarı yok/geçersiz; politikaya uygun anahtar girin.")
    request = urllib.request.Request(ENDPOINT, data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
                                     headers={"Content-Type":"application/json", "X-Goog-Api-Key":key,
                                              "X-Goog-FieldMask":FIELD_MASK}, method="POST")
    try:
        raw = bounded_request(request, MAX_RESPONSE)
    except urllib.error.HTTPError as exc:
        raise RuntimeError(f"Places HTTP {exc.code}; pilot durduruldu.") from None
    except (urllib.error.URLError, OSError, ValueError):
        raise RuntimeError("Places bağlantısı/yanıtı alınamadı; pilot durduruldu.") from None
    try:
        result = json.loads(raw)
        if not isinstance(result, dict) or set(result) - {"places"}:
            raise ValueError
        places = result.get("places", [])
        if not isinstance(places, list) or len(places)>5:
            raise ValueError
        ids = []
        for p in places:
            if not isinstance(p,dict) or set(p)!={"id"} or not isinstance(p["id"],str) or not ID_RE.fullmatch(p["id"]):
                raise ValueError
            ids.append(p["id"])
    except (UnicodeError, ValueError, TypeError, KeyError):
        raise RuntimeError("Beklenmeyen Places yanıtı; ham veri saklanmadı. Pilot durduruldu.") from None
    return sorted(set(ids))


def classify(row, answers):
    left, right = [set(v) for v in answers]
    shared = sorted(left & right)
    if row["coord_review"]:
        return "coordinate_review", shared
    if row["known_id"]:
        return ("anchor_match" if shared == [row["known_id"]] else "anchor_mismatch"), shared
    if len(shared) == 1:
        return "single_candidate_review", shared
    return ("ambiguous" if left or right else "not_found"), shared


def initial_state(plan):
    return {"format":FORMAT,"plan_sha256":plan["plan_sha256"],"publish_approved":False,
            "attempts":0,"rows":[{"status":"pending","answers":[None,None],"attempted":[False,False],
                                  "candidate_ids":[]} for _ in plan["stations"]]}


def validate_state(state, plan):
    if (not isinstance(state,dict) or set(state)!={"format","plan_sha256","publish_approved","attempts","rows"}
        or state["format"]!=FORMAT or state["plan_sha256"]!=plan["plan_sha256"] or state["publish_approved"] is not False
        or type(state["attempts"]) is not int or not 0<=state["attempts"]<=REQUEST_LIMIT
        or not isinstance(state["rows"],list) or len(state["rows"])!=PILOT_LIMIT):
        raise ValueError("Pilot durum dosyası geçersiz.")
    total=0
    for i,r in enumerate(state["rows"]):
        if (not isinstance(r,dict) or set(r)!={"status","answers","attempted","candidate_ids"}
            or not isinstance(r["attempted"],list) or len(r["attempted"])!=2 or any(type(x) is not bool for x in r["attempted"])
            or not isinstance(r["answers"],list) or len(r["answers"])!=2):
            raise ValueError("Pilot satır durumu geçersiz.")
        total+=sum(r["attempted"])
        for sent,ids in zip(r["attempted"],r["answers"]):
            if ids is not None and (not sent or not isinstance(ids,list) or len(ids)>5 or any(not isinstance(x,str) or not ID_RE.fullmatch(x) for x in ids)):
                raise ValueError("Pilot yanıt biçimi geçersiz.")
        if all(x is not None for x in r["answers"]):
            status, candidates=classify(plan["stations"][i],r["answers"])
        else:
            status,candidates=("interrupted" if any(sent and ids is None for sent,ids in zip(r["attempted"],r["answers"])) else "pending"),[]
        if r["status"]!=status or r["candidate_ids"]!=candidates:
            raise ValueError("Pilot durum sonucu doğrulanamadı.")
    if total!=state["attempts"]:
        raise ValueError("İstek sayısı tutarsız; otomatik yeniden deneme yok.")


def run_pilot(output: Path, key: str, *, request: Callable = fetch_ids, stopped: Callable = lambda:False,
              progress: Callable = lambda *_:None, source_loader: Callable = source_data):
    """Private prototype only. Fixed 100-attempt budget, persisted before each attempt."""
    plan=read_plan(output)
    # A self-hashed edited plan cannot override the user-authorized source snapshot.
    pinned_rows=inventory(source_loader())
    if (select_pilot(pinned_rows)!=plan["stations"] or len(pinned_rows)!=plan["inventory_count"] or
            sum(r["coord_review"] for r in pinned_rows)!=plan["review_count"]):
        raise ValueError("Pilot kayıtları sabit kaynaktan farklı; Google sorgusu yapılmadı.")
    path=output/"state.json"
    with writer_lock(path):
        state=json.loads(read_bounded(path)) if path.exists() else initial_state(plan)
        validate_state(state,plan)
        for i,(row,entry) in enumerate(zip(plan["stations"],state["rows"])):
            if stopped():break
            if any(sent and ids is None for sent,ids in zip(entry["attempted"],entry["answers"])):
                # Possibly billed/delivered before interruption: never retry automatically.
                continue
            for phase in (0,1):
                if stopped():break
                if entry["attempted"][phase]:continue
                if state["attempts"]>=REQUEST_LIMIT:break
                entry["attempted"][phase]=True
                entry["status"]="interrupted"
                state["attempts"]+=1
                atomic_json(path,state)  # crash cannot erase a sent attempt
                entry["answers"][phase]=request(key,query_payload(row,phase))
                if all(x is not None for x in entry["answers"]):
                    entry["status"],entry["candidate_ids"]=classify(row,entry["answers"])
                else:entry["status"]="pending"
                validate_state(state,plan)
                atomic_json(path,state)
                progress(i+1,state["attempts"])
        return plan,state


def candidate_collisions(state):
    """IDs proposed for different source rows: review only, never a confirmed match.

    Derive from the existing private state, without rewriting it or making requests.
    Even an otherwise single candidate can point to another operator or facility.
    """
    by_id=collections.defaultdict(set)
    if state:
        for i,row in enumerate(state["rows"]):
            for place_id in row["candidate_ids"]:
                by_id[place_id].add(i)
    return {place_id: tuple(sorted(indices)) for place_id,indices in sorted(by_id.items()) if len(indices)>1}


def summarize(plan,state=None):
    data={"inventory":plan["inventory_count"],"review_count":plan["review_count"],
          "pilot":plan["pilot_count"],"max_requests":plan["max_requests"],"publish_approved":False,
          "scope":dict(collections.Counter((r["province"]+" / "+r["kind"]) for r in plan["stations"])),
          "known_anchors":sum(bool(r["known_id"]) for r in plan["stations"]),
          "coordinate_review":sum(r["coord_review"] for r in plan["stations"])}
    if state:
        data["attempts"]=state["attempts"]
        data["results"]=dict(collections.Counter(r["status"] for r in state["rows"]))
        n=data["results"].get("anchor_match",0)+data["results"].get("anchor_mismatch",0)
        data["anchor_match_rate"]=None if not n else data["results"].get("anchor_match",0)/n
        collisions=candidate_collisions(state)
        affected={i for rows in collisions.values() for i in rows}
        data["candidate_collision_ids"]=len(collisions)
        data["candidate_collision_rows"]=len(affected)
        data["single_candidate_collision_rows"]=sum(state["rows"][i]["status"]=="single_candidate_review" for i in affected)
    return data


def main():
    parser=argparse.ArgumentParser(description="Local Radar · İstasyon Place ID demo pilotu (üretim kapalı)")
    parser.add_argument("action",choices=["prepare","demo","summary"])
    parser.add_argument("--source-dir",type=Path,help="Sabit sürüme ait iki kaynak JSON; verilmezse kendi GitHub deponuzdan salt okunur indirilir.")
    parser.add_argument("--output",type=Path,default=Path("output/station-match-demo-v1"))
    parser.add_argument("--prompt-key",action="store_true",help="Demo anahtarını gizli konsol girişinden al.")
    args=parser.parse_args()
    try:
        if args.action=="prepare":
            plan=prepare(source_data(args.source_dir),args.output)
            result=summarize(plan)
        elif args.action=="demo":
            key=getpass.getpass("Maps Demo Key (gizli, yerelde kalır): ") if args.prompt_key else os.environ.get(KEY_ENV,"")
            if not key:raise ValueError(f"Demo anahtarını {KEY_ENV} değişkeninden ya da --prompt-key ile sağlayın.")
            plan,state=run_pilot(args.output,key,progress=lambda row,n:print(f"Pilot {row}/50 · istek {n}/100",flush=True))
            result=summarize(plan,state)
        else:
            plan=read_plan(args.output)
            path=args.output/"state.json"
            state=json.loads(read_bounded(path)) if path.exists() else None
            if state:validate_state(state,plan)
            result=summarize(plan,state)
        print(json.dumps(result,ensure_ascii=False,indent=2))
    except (ValueError,RuntimeError,OSError,KeyboardInterrupt):
        # Avoid a traceback or potentially secret-bearing foreign exception text.
        print("İşlem durdu; kaynak, pilot, anahtar veya bağlantıyı kontrol edin. Üretime yazma yapılmadı.")
        raise SystemExit(1) from None

if __name__=="__main__":
    main()
