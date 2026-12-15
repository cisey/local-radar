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


def capture(config, workspace):
    from local_radar import scraper, config as settings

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
    original = scraper.arama_yap

    def stopping():
        return stop.exists() or bool(failed)

    def guarded(page, url, cell, should_stop):
        try:
            if stopping() or scraper.engel_var_mi(page):
                raise RuntimeError("capture stopped or access challenge detected")
            result = original(page, url, cell, should_stop)
            if scraper.engel_var_mi(page):
                raise RuntimeError("access challenge detected; stop and review")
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
    args = parser.parse_args()
    config_path = args.config.resolve(strict=True)
    workspace = args.workspace.resolve()
    fixture = args.fixture.resolve(strict=True) if args.fixture else None
    if workspace == ROOT or workspace in ROOT.parents:
        raise ValueError("workspace must be separate from source root")
    config_data = read_json(config_path)
    if not isinstance(config_data, dict):
        raise ValueError("capture config must be an object")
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
        if (workspace / "capture.json").exists():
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
            cards = capture(config_data, workspace)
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
