"""One local commit point for exports, raw data, pool and the night acknowledgement.

The folder writer lock serializes staging and recovery. Before the directory
rename no live file changes. Afterwards an interruption leaves a redo manifest.
Every replacement is idempotent and the checkpoint is retired last.
"""
from contextlib import contextmanager
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import shutil
import tempfile
import threading

from . import config


_local = threading.local()


def digest(path, *, sync=False):
    with open(path, "r+b" if sync else "rb") as stream:
        if sync:
            os.fsync(stream.fileno())
        result = sha256()
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            result.update(block)
        return result.hexdigest()


def _previous(path):
    return digest(path) if path.exists() else None


def _pending():
    return Path(config.KLASOR_TARAMA_JSON) / ".scan-commit"


def pending():
    return _pending().exists()


def _target(name):
    """A damaged manifest must never write outside the application's output set."""
    path = Path(name)
    root = Path.cwd().resolve()
    if path.is_absolute() or path.drive or ".." in path.parts or not path.resolve().is_relative_to(root):
        raise ValueError("Unsafe output path")
    if name in {config.HAVUZ, config.MANUEL_DOSYASI, config.DOSYA_ELENENLER, config.DOSYA_HEPSI_CSV,
                config.DOSYA_HEPSI_XLSX, config.DOSYA_HEPSI_HTML, config.DOSYA_HEPSI_JSON,
                config.DOSYA_HEPSI_KML, "gece_durum.json"}:
        return path
    if path == Path(config.KLASOR_TARAMA_JSON) / "scan_quarantine.json":
        return path
    if path.parent == Path(config.KLASOR_TARAMA_JSON) and re.fullmatch(
            r"raw_[\w-]+\.json(?:\.[a-f0-9]{24}\.previous)?(?:\.receipt)?", path.name):
        return path
    folder = path.parent
    output = Path(config.KLASOR_CIKTILAR)
    match = re.fullmatch(r"\d{8}_\d{4}_([\w-]+?)(?:__\d{19})?", folder.name)
    if (match and folder.parent in (output, output / "legacy-preview")
            and path.name in {match[1] + suffix for suffix in
                              ("_places.csv", "_places.xlsx", "_places.json", "_places.kml", ".html")}):
        return path
    raise ValueError("Unexpected scan output path")


def _seal(data):
    return sha256(json.dumps(data, sort_keys=True, allow_nan=False).encode()).hexdigest()


def _retirement(meta):
    if not meta:
        return
    name, checksum, cache = meta
    if not re.fullmatch(r"scan_resume_[\w-]+\.[a-f0-9]{24}\.sqlite3", name) or type(cache) is not bool:
        raise ValueError("Invalid completed checkpoint")
    path = Path(config.KLASOR_TARAMA_JSON) / name
    target = path.with_name(name.replace("scan_resume_", "scan_cache_", 1))
    if path.exists():
        if path.is_symlink() or digest(path) != checksum:
            raise ValueError("Completed checkpoint has changed")
        return path, target if cache else None
    if cache and digest(target) != checksum:
        raise ValueError("Completed cache has changed")


def _prune_abandoned():
    parent = Path(config.KLASOR_TARAMA_JSON).resolve()
    for folder in parent.glob(".scan-build-*"):
        marker = folder / ".owner"
        if (folder.resolve().parent == parent and not folder.is_symlink()
                and marker.is_file() and marker.read_text(encoding="ascii") == folder.name):
            shutil.rmtree(folder)


def recover():
    """Must run under the same folder lock, before any new read/modify/write."""
    root = _pending()
    _prune_abandoned()
    if not root.exists():
        return None
    try:
        if root.is_symlink():
            raise ValueError("Invalid pending directory")
        with (root / "manifest").open(encoding="utf8") as stream:
            record = json.load(stream)
        data = record["data"]
        if record["seal"] != _seal(data) or data["version"] != 1 or not data["files"]:
            raise ValueError("Damaged output manifest")
        work = []
        for name, (checksum, previous) in data["files"].items():
            target = _target(name)
            source = root / name
            if (not source.resolve().is_relative_to(root.resolve())
                    or digest(source if source.exists() else target) != checksum):
                raise ValueError("Missing or changed output")
            if source.exists():
                if _previous(target) != previous:
                    raise ValueError("Live output changed during recovery")
                work.append((source, target))
        retirement = _retirement(data["checkpoint"])
        for source, target in work:
            target.parent.mkdir(parents=True, exist_ok=True)
            os.replace(source, target)
        if retirement:
            checkpoint, cache = retirement
            if cache:
                os.replace(checkpoint, cache)
            else:
                checkpoint.unlink()
        # A crash during cleanup cannot damage a replayable manifest.
        with tempfile.TemporaryDirectory(dir=root.parent, prefix=".scan-done-") as cleanup:
            os.replace(root, Path(cleanup) / "done")
        return data["summary"]
    except (ValueError, TypeError, OSError, KeyError, AttributeError, RecursionError) as exc:
        raise RuntimeError("Cannot finish a committed scan. Keep the output journal and retry.") from exc


class _Batch:
    def __init__(self, root):
        self.root = root
        self.files = {}
        self.checkpoint = None

    def target(self, destination):
        name = Path(destination).resolve().relative_to(Path.cwd().resolve()).as_posix()
        target = _target(name)
        staged = self.root / target
        if name not in self.files:
            staged.parent.mkdir(parents=True, exist_ok=True)
            self.files[name] = staged, _previous(target)
        return str(staged)

    def commit(self, summary=None, stopped=lambda: False):
        files = {}
        for name, (staged, previous) in self.files.items():
            if _previous(_target(name)) != previous:
                raise RuntimeError("An output changed while the scan was being prepared.")
            if not staged.stat().st_size:
                raise RuntimeError("An output writer produced an empty file.")
            files[name] = [digest(staged, sync=True), previous]
        data = dict(version=1, files=files, checkpoint=self.checkpoint, summary=summary)
        config._atomik_json(self.root / "manifest", dict(data=data, seal=_seal(data)))
        if stopped():
            return False
        os.rename(self.root, _pending())  # single durable decision for the whole batch
        recover()
        return True


@contextmanager
def batch():
    if getattr(_local, "active", None) or _pending().exists():
        raise RuntimeError("A scan output transaction is already pending.")
    with tempfile.TemporaryDirectory(dir=config.KLASOR_TARAMA_JSON, prefix=".scan-build-") as root:
        (Path(root) / ".owner").write_text(Path(root).name, encoding="ascii")
        _local.active = _Batch(Path(root))
        try:
            yield _local.active
        finally:
            _local.active = None


def read_path(destination):
    """Read our own staged updates without registering a new output."""
    tx = getattr(_local, "active", None)
    if tx:
        name = Path(destination).as_posix()
        if name in tx.files:
            return tx.files[name][0]
    return Path(destination)


def path(destination):
    tx = getattr(_local, "active", None)
    return tx.target(destination) if tx else destination


def retire(checkpoint, cache):
    tx = getattr(_local, "active", None)
    if tx:
        tx.checkpoint = [checkpoint.name, digest(checkpoint), cache]
        return True
    return False
