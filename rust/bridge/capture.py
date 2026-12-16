"""Isolated transitional capture adapter. CI uses local fixtures only.

Live mode is explicitly selected, uses the existing Python scanner and one
browser, stops on a detected block or search error, and never publishes.
"""
import argparse
import hashlib
import json
import math
import os
import pathlib
import sys
import tempfile
from collections import Counter
from urllib.parse import urlsplit, unquote, unquote_plus, quote_plus

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def atomic_json(path, value):
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=path.parent, delete=False) as f:
        tmp = pathlib.Path(f.name)
        try:
            json.dump(value, f, ensure_ascii=False)
            f.flush()
            os.fsync(f.fileno())
        except BaseException:
            f.close()
            tmp.unlink(missing_ok=True)
            raise
    try:
        os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)


def validate_cards(cards):
    if not isinstance(cards, list) or not cards:
        raise ValueError("capture must contain a nonempty card list")
    for card in cards:
        if not isinstance(card, dict) or not isinstance(card.get("link"), str) or not card["link"].strip():
            raise ValueError("capture contains an invalid card")
    return cards


def scheduled_count(config, limit):
    """Offline preflight; no browser imports or network calls."""
    from local_radar.geo import arama_sayisi_tahmini
    if type(limit) is not int or limit < 1:
        raise ValueError("invalid scheduled search limit")
    if config.get("fixed_grid") is not True or config.get("split") is not False:
        raise ValueError("scheduled hybrid requires fixed grid without splitting")
    areas, categories, width = config["areas"], config["categories"], config["cell_km"]
    if not isinstance(areas, list) or not 1 <= len(areas) <= 20:
        raise ValueError("invalid scheduled areas")
    for a in areas:
        if not isinstance(a, list) or len(a) != 4 or any(type(v) not in (int, float) or not math.isfinite(v) for v in a[:3]):
            raise ValueError("invalid scheduled area")
        if abs(a[0]) > 85 or abs(a[1]) > 180 or not 0 < a[2] <= 50:
            raise ValueError("scheduled area outside bound")
    if not isinstance(categories, list) or not 1 <= len(categories) <= 20 or any(not isinstance(k, str) or not k or k.strip() != k or len(k.encode('utf-8')) > 200 for k in categories) or len(set(categories)) != len(categories):
        raise ValueError("invalid scheduled keywords")
    if type(width) not in (int, float) or not 0.2 <= width <= 20:
        raise ValueError("invalid scheduled cell width")
    count = arama_sayisi_tahmini(areas, len(categories), width)
    if count != limit:
        raise ValueError(f"reviewed search count {limit} differs from Python plan {count}")
    return count


def search_key(url, *, legacy):
    """Compare query, centre (1e-7 degrees), zoom and language; reject other targets."""
    parts = urlsplit(url)
    segments = parts.path.split("/")
    if (parts.scheme != "https" or parts.netloc != "www.google.com" or
            parts.query != "hl=tr" or parts.fragment or len(segments) != 5 or
            segments[:3] != ["", "maps", "search"] or not segments[4].startswith("@")):
        raise ValueError("unexpected scheduled search URL")
    keyword = (unquote_plus if legacy else unquote)(segments[3], errors="strict")
    lat, lon, zoom = segments[4][1:].split(",")
    if not zoom.endswith("z"):
        raise ValueError("invalid search zoom")
    lat, lon = float(lat), float(lon)
    z = int(zoom[:-1])
    if not keyword or not math.isfinite(lat) or not math.isfinite(lon) or abs(lat)>90 or abs(lon)>180 or not 0<=z<=23:
        raise ValueError("invalid scheduled search target")
    return keyword, round(lat, 7), round(lon, 7), z

def planned_urls(config):
    from local_radar.geo import sabit_izgara_hucreleri
    return ["https://www.google.com/maps/search/" + quote_plus(k) + f"/@{c[0]},{c[1]},{c[3]}z?hl=tr"
            for c in sabit_izgara_hucreleri(config["areas"],config["cell_km"]) for k in config["categories"]]

def approved_plan(config, limit, urls):
    scheduled_count(config, limit)
    if not isinstance(urls,list) or len(urls)!=limit or any(not isinstance(u,str) for u in urls):
        raise ValueError("missing approved search list")
    approved = Counter(search_key(u,legacy=False) for u in urls)
    actual = Counter(search_key(u,legacy=True) for u in planned_urls(config))
    if approved != actual or any(n!=1 for n in approved.values()):
        raise ValueError("approved search targets differ from Python grid")
    return approved

def capture(config, workspace, scheduled_limit=None, approved_urls=None):
    from local_radar import scraper, config as settings
    remaining = approved_plan(config, scheduled_limit, approved_urls) if scheduled_limit is not None else None

    areas = config["areas"]
    if not isinstance(areas, list) or not areas:
        raise ValueError("explicit capture areas required")
    for area in areas:
        if len(area) != 4 or not all(isinstance(x, (int, float)) and math.isfinite(x) for x in area[:3]):
            raise ValueError("invalid capture area")
        if abs(area[0]) > 85 or abs(area[1]) > 180 or not 0 < area[2] <= 500:
            raise ValueError("capture coordinates/radius out of bounds")
    categories = config["categories"]
    if not isinstance(categories, list) or not categories or any(not isinstance(k, str) or not k.strip() for k in categories):
        raise ValueError("explicit search categories required")

    # All legacy relative files resolve within this separate workspace.
    settings.PARALEL = 1
    settings.TEKRAR_ONLEME_GUN = 0
    settings.VERIMSIZ_ATLA = False
    settings.HIZLI_YUKLEME = False
    settings.HIZLI_KAYDIRMA = False
    settings.LOG = lambda *args, **kwargs: print(*args, file=sys.stderr, flush=True, **kwargs)
    stop = workspace / "STOP"
    failed = []
    attempted = 0
    succeeded = 0
    original = scraper.arama_yap

    def stopping():
        return stop.exists() or bool(failed)

    def guarded(page, url, cell, should_stop):
        nonlocal attempted, succeeded
        try:
            if stopping() or scraper.engel_var_mi(page):
                raise RuntimeError("capture stopped or access challenge detected")
            if scheduled_limit is not None and attempted >= scheduled_limit:
                raise RuntimeError("scheduled search budget exceeded")
            if remaining is not None:
                target = search_key(url, legacy=True)
                if remaining[target] != 1:
                    raise RuntimeError("search not in approved plan or already attempted")
                del remaining[target]
            attempted += 1
            result = original(page, url, cell, should_stop)
            if scraper.engel_var_mi(page):
                raise RuntimeError("access challenge detected; stop and review")
            succeeded += 1
            return result
        except Exception as exc:
            failed.append(str(exc))
            raise

    scraper.arama_yap = guarded
    settings_dict = {
        "dosya": "capture", "alanlar": areas, "kategoriler": categories,
        "bolgeler": [], "bolme": bool(config.get("split", True)),
        "sabit_izgara": bool(config.get("fixed_grid", False)),
        "hucre_km": float(config.get("cell_km", 1.0)),
    }
    try:
        result = scraper.tara(
            settings_dict,
            lambda i, n, m: print(f"[{i}/{n}] {m}", file=sys.stderr, flush=True),
            stopping, ekranda_goster=True, devam=config["_resume"],
        )
        cards = list((result or {}).values())
        if stopping():
            atomic_json(workspace / "partial.json", cards)
            raise RuntimeError("capture stopped; partial cards and resume data retained")
        if scheduled_limit is not None and (succeeded != scheduled_limit or remaining):
            atomic_json(workspace / "partial.json", cards)
            raise RuntimeError("scheduled capture did not complete every reviewed search")
        if scheduled_limit is not None and isinstance(result, dict) and not cards:
            atomic_json(workspace / "capture-status.json", {"status": "completed_empty", "planned": scheduled_limit, "completed": succeeded})
            return []
        return validate_cards(cards)
    finally:
        scraper.arama_yap = original


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", required=True, type=pathlib.Path)
    parser.add_argument("--workspace", required=True, type=pathlib.Path)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--fixture", type=pathlib.Path)
    mode.add_argument("--live", action="store_true")
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--scheduled-max-searches", type=int)
    parser.add_argument("--approved-searches", type=pathlib.Path)
    args = parser.parse_args()
    config_path = args.config.resolve(strict=True)
    workspace = args.workspace.resolve()
    fixture = args.fixture.resolve(strict=True) if args.fixture else None
    if workspace == ROOT or workspace in ROOT.parents:
        raise ValueError("workspace must be separate from source root")
    config_data = read_json(config_path)
    if not isinstance(config_data, dict):
        raise ValueError("capture config must be an object")
    approved_urls = None
    if args.approved_searches is not None and args.scheduled_max_searches is None:
        raise ValueError("approved plan requires scheduled mode")
    if args.scheduled_max_searches is not None:
        if not args.live or args.resume or args.approved_searches is None:
            raise ValueError("scheduled capture requires fresh live mode")
        approved_urls = read_json(args.approved_searches)
        approved_plan(config_data, args.scheduled_max_searches, approved_urls)
    digest = hashlib.sha256(config_path.read_bytes()).hexdigest()
    signature = {"config_sha256": digest, "mode": "fixture" if fixture else "live"}
    if fixture:
        signature["fixture_sha256"] = hashlib.sha256(fixture.read_bytes()).hexdigest()
    if args.resume:
        if read_json(workspace / "capture-settings.json") != signature:
            raise ValueError("resume settings do not match original capture")
    else:
        workspace.mkdir(parents=True, exist_ok=False)
    lock = workspace / ".capture.lock"
    fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    os.close(fd)
    original_cwd = pathlib.Path.cwd()
    try:
        if (workspace / "capture.json").exists() or (workspace / "capture-status.json").exists():
            raise ValueError("completed capture exists; use import-bundle instead")
        if (workspace / "STOP").exists():
            raise ValueError("STOP marker exists; review before resuming")
        if not args.resume:
            atomic_json(workspace / "capture-settings.json", signature)
        os.chdir(workspace)
        if fixture:
            cards = validate_cards(read_json(fixture))
        else:
            config_data["_resume"] = args.resume
            cards = capture(config_data, workspace, args.scheduled_max_searches, approved_urls)
        if not cards:
            # A fully checked scheduled plan, but no exportable cards. Distinct
            # exit code and status evidence; never produce a normal bundle.
            sys.exit(3)
        atomic_json(workspace / "capture.json", cards)
    finally:
        os.chdir(original_cwd)
        lock.unlink(missing_ok=True)


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"Capture error: {exc}", file=sys.stderr, flush=True)
        sys.exit(1)
