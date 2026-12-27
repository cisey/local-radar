"""Local scan journal. Only the export pipeline can acknowledge a complete scan."""
from contextlib import closing, contextmanager
import hashlib
import json
import os
import re
from pathlib import Path
import sqlite3
import shutil
import tempfile
import time
import threading

from . import config, scan_output
from .file_lock import writer_lock


def _encode(value):
    return json.dumps(value, ensure_ascii=False, allow_nan=False, sort_keys=True, separators=(",", ":"))


def _digest(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def plan_digest(plan):
    return _digest(_encode(plan))


def signature(ayar, filters=None):
    # Parallelism and browser visibility may change when recovering a worker.
    scan = [config.SABIT_IZGARA, config.HUCRE_KM, config.DOLU_ESIK, config.MAKS_YIGIN,
            config.HIZLI_YUKLEME, config.HIZLI_KAYDIRMA, config.ALAN_DISI_ORAN,
            config.VERIMSIZ_ATLA, config.TEKRAR_ONLEME_GUN]
    return plan_digest(["scan-v2", ayar, filters, scan])


def _unique(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("Duplicate JSON key")
    return obj


def read_json(path):
    with open(path, encoding="utf-8-sig") as stream:
        return json.load(stream, object_pairs_hook=_unique)


def _validate_card(card):
    if (not isinstance(card, dict) or not all(isinstance(card.get(k), str)
            for k in ("link", "ad", "metin", "yildiz")) or not card["link"].strip()
            or not isinstance(card.get("_b", []), list)
            or any(not isinstance(k, str) for k in card.get("_b", []))):
        raise ValueError("Invalid raw card")


def observation(card):
    """Identical observations can recur on every scroll, including after a retry."""
    return tuple(card[k] for k in ("link", "ad", "metin", "yildiz"))


def _card_key(card, cards, pending):
    # Preserve the historical URL key for the first observation. A different
    # observation of that URL must survive collection, journal replay and import.
    link = card["link"]
    previous = pending.get(link, cards.get(link))
    if previous is None or observation(previous) == observation(card):
        return link
    return observation(card)


def _location(ayar):
    # A raw re-filter may change thresholds, but cannot relabel a different area.
    fields = ("il", "ilce", "merkez", "alanlar", "yaricap", "bolgeler")
    return plan_digest([ayar.get("mahalleler") or [], *(ayar.get(k) for k in fields)])


def save_raw(path, ayar, session, summary=None, night=False):
    data = list(session.cards.values())
    saved = Path(f"{path}.receipt")
    old = read_json(saved) if saved.exists() else {}
    if not isinstance(old, dict) or (saved.exists() and not Path(path).exists()):
        raise ValueError("Invalid raw receipt. File preserved.")
    digest = plan_digest(data)
    if Path(path).exists():
        prior = read_json(path)
        previous = plan_digest(prior)
        if saved.exists() and (old.get("digest") != previous or
                               (old.get("schema") != 1 and not valid_receipt(old))):
            raise ValueError("Prior raw results do not match the receipt. Files preserved.")
        if prior and (previous != digest or old.get("scope") != session.scope):
            archive = f"{path}.{plan_digest([previous, old])[:24]}.previous"
            for source, target in ((Path(path), Path(archive)), (saved, Path(archive + ".receipt"))):
                if source.exists():
                    if not target.exists():
                        shutil.copyfile(source, scan_output.path(target))
                    elif scan_output.digest(target) != scan_output.digest(source):
                        raise ValueError("Conflicting raw archive. Files preserved.")
    receipt = {"schema": 2, "scope": session.scope, "location": _location(ayar),
               "started": session.started, "searches": len(session.done),
               "count": len(data), "digest": digest, "slug": ayar["dosya"],
               "province": ayar.get("il"), "district": ayar.get("ilce"), "night": night}
    staged = scan_output.path(path)
    config._atomik_json(staged, data)
    receipt["raw_sha256"] = scan_output.digest(staged)
    # Retain a per-slug backup as well as the independent, folder-wide ledger.
    held = _held_keys(old.get("held", []))
    if summary:
        held.update(summary.get("_held", []))
        summary["_held"] = sorted(held)
    quarantine_sources(held)
    receipt["held"] = sorted(held)
    if summary and summary.get("adet", 0) > summary.get("inceleme", 0):
        receipt["folder"] = Path(summary["klasor"]).name
        for key in ("json", "html"):
            receipt[key + "_sha256"] = scan_output.digest(scan_output.path(summary[key]))
    receipt["seal"] = plan_digest(receipt)
    config._atomik_json(scan_output.path(saved), receipt)
    return receipt["seal"]


def valid_receipt(meta):
    return (isinstance(meta, dict) and meta.get("schema") == 2
            and meta.get("seal") == plan_digest({k: v for k, v in meta.items() if k != "seal"}))


def _quarantine():
    return Path(config.KLASOR_TARAMA_JSON) / "scan_quarantine.json"


def _held_keys(values):
    if not isinstance(values, list) or not all(
            isinstance(v, str) and re.fullmatch("[a-f0-9]{64}", v) for v in values):
        raise ValueError("Invalid source quarantine")
    return set(values)


def disputed_sources():
    """Only negative evidence. A later observation cannot grant clearance."""
    path = scan_output.read_path(_quarantine())
    try:
        if path.exists():
            record = read_json(path)
            if (not isinstance(record, dict) or record.get("schema") != 1
                    or record.get("seal") != plan_digest(["quarantine-v1", record["held"]])):
                raise ValueError("Invalid source quarantine")
            return _held_keys(record["held"])

        # Upgrade pre-ledger scans, including a conflict superseded by an empty scan.
        held = set()
        for receipt in path.parent.glob("raw_*.receipt"):
            meta = read_json(receipt)
            if isinstance(meta, dict) and meta.get("schema") == 1 and "held" not in meta:
                continue
            if not valid_receipt(meta):
                raise ValueError("Invalid historical receipt")
            held.update(_held_keys(meta.get("held", [])))
        return held
    except (ValueError, KeyError, TypeError, OSError, RecursionError) as exc:
        raise RuntimeError("Cannot verify source quarantine. Preserve the records for review.") from exc


def quarantine_sources(keys):
    """Under the scan lock. No automatic release, even for the same scope or URL."""
    path = _quarantine()
    previous = disputed_sources()
    held = previous.union(keys)
    if held != previous or not scan_output.read_path(path).exists():
        values = sorted(held)
        config._atomik_json(scan_output.path(path), {
            "schema": 1, "held": values, "seal": plan_digest(["quarantine-v1", values])})
    return held


def raw_cards(path, ayar=None):
    with scan_lock():
        return _raw_cards(path, ayar)


def _raw_cards(path, ayar=None):
    """Legacy {tum, biten} files have no scan scope. Allow explicit local replay only."""
    data = read_json(path)
    receipt = Path(f"{path}.receipt")
    if receipt.exists():
        meta = read_json(receipt)
        if (not isinstance(meta, dict) or (meta.get("schema") != 1 and not valid_receipt(meta))
                or not isinstance(data, list)
                or meta.get("digest") != plan_digest(data) or meta.get("count") != len(data)
                or (ayar is not None and meta.get("location") != _location(ayar))):
            raise ValueError("Raw results do not match their saved scan or selected area.")
    legacy = isinstance(data, dict)
    if legacy:
        cards, done = data.get("tum"), data.get("biten")
        if (set(data) != {"tum", "biten"} or not isinstance(cards, dict)
                or not isinstance(done, list) or not all(isinstance(k, str) for k in done)
                or len(set(done)) != len(done)):
            raise ValueError("Invalid legacy checkpoint")
        for key, card in cards.items():
            _validate_card(card)
            if key != card["link"]:
                raise ValueError("Invalid legacy card key")
        return cards, True
    if not isinstance(data, list):
        raise ValueError("Expected a raw card list")
    cards = {}
    for card in data:
        _validate_card(card)
        key = _card_key(card, cards, {})
        cards[key] = card
    return cards, not receipt.exists()


_owner = threading.local()


@contextmanager
def scan_lock():
    """Allow nested calls by the owning thread only, including the night queue."""
    path = (Path(config.KLASOR_TARAMA_JSON) / "scan").resolve()
    token = (os.getpid(), path)
    previous = getattr(_owner, "token", None)
    if previous == token:
        yield
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    with writer_lock(path):
        _owner.token = token
        try:
            _owner.recovered = scan_output.recover()
            yield
        finally:
            _owner.recovered = None
            _owner.token = previous


def recovered_result(scope):
    result = getattr(_owner, "recovered", None)
    if result and result.get("scope") == scope:
        _owner.recovered = None
        return result


class Journal:
    """One transaction per batch, including its completion and subdivision decision."""

    def __init__(self, ayar, filters, devam):
        self.scope = signature(ayar, filters)
        self.requested = set(ayar["kategoriler"])
        stem = f"{config.DOSYA_ARA_KAYIT_PREFIX}{ayar['dosya']}"
        self.path = Path(f"{stem}.{self.scope[:24]}.sqlite3")
        self.cache = self.path.with_name(f"scan_cache_{ayar['dosya']}.{self.scope[:24]}.sqlite3")
        self.cached = self.complete = False
        self.cards, self.done = {}, {}
        self.keywords = None
        self.db = None
        if self.path.exists():
            if devam is False:
                raise RuntimeError("Unfinished scan found. Select 'Resume incomplete scan'.")
        elif devam is True or (devam is None and Path(stem + ".json").exists()):
            raise RuntimeError("No matching checkpoint. Check the scan settings. "
                               "Legacy JSON can only be opened as raw data.")
        elif config.TEKRAR_ONLEME_GUN > 0 and self.cache.exists():
            self.cached = True

    def _create(self, keywords):
        # A crash during initialization must not leave a zero-byte resume file.
        header = _encode([self.scope, time.time(), keywords])
        with tempfile.NamedTemporaryFile(dir=self.path.parent, suffix=".tmp", delete=False) as f:
            tmp = Path(f.name)
        try:
            with closing(sqlite3.connect(tmp)) as db, db:
                db.execute("CREATE TABLE meta(header TEXT, head TEXT)")
                db.execute("CREATE TABLE events(seq INTEGER PRIMARY KEY, payload TEXT)")
                db.execute("INSERT INTO meta VALUES (?, ?)", (header, _digest(header)))
            os.replace(tmp, self.path)
        finally:
            tmp.unlink(missing_ok=True)

    def open(self, keywords):
        if not self.cached and not self.path.exists():
            self._create(keywords)
        source = self.cache if self.cached else self.path
        mode = "ro" if self.cached else "rw"
        self.db = sqlite3.connect(source.resolve().as_uri() + "?mode=" + mode,
                                  uri=True, check_same_thread=False)
        if not self.cached:
            self.db.execute("PRAGMA synchronous=FULL")
        (header, head), = self.db.execute("SELECT header, head FROM meta")
        scope, started, self.keywords = json.loads(header)
        if (scope != self.scope or type(started) not in (int, float) or not 0 < started < float("inf")
                or not isinstance(self.keywords, list) or not self.keywords
                or not all(isinstance(k, str) and k in self.requested for k in self.keywords)
                or len(set(self.keywords)) != len(self.keywords)):
            raise ValueError("Invalid scan header")
        if self.cached and not 0 <= time.time() - started <= config.TEKRAR_ONLEME_GUN * 86400:
            self.db.close()
            self.cached = False
            self.open(keywords)
            return
        self.started = started
        self.head = _digest(header)
        for (payload,) in self.db.execute("SELECT payload FROM events ORDER BY seq"):
            self.head = _digest(self.head + payload)
            key, split, changes = json.loads(payload)
            if type(split) is not bool or not isinstance(changes, list):
                raise ValueError("Invalid scan event")
            for card in changes:
                _validate_card(card)
                if not card.get("_b") or not set(card["_b"]).issubset(self.requested):
                    raise ValueError("Invalid card categories")
                self.cards[_card_key(card, self.cards, {})] = card
            if key is not None:
                if not isinstance(key, str) or key in self.done:
                    raise ValueError("Invalid completed search")
                self.done[key] = split
        if self.head != head:
            raise ValueError("Incomplete scan journal")

    def record(self, category, batch, key=None, split=False):
        """Under the worker lock. A partial batch never marks a search as finished."""
        changes = {}
        for card in batch:
            _validate_card(card)
            link = _card_key(card, self.cards, changes)
            previous = changes.get(link, self.cards.get(link))
            if previous is None:
                changes[link] = dict(card, _b=[category])
            elif category not in previous["_b"]:
                changes[link] = dict(previous, _b=previous["_b"] + [category])
        if key is None and not changes:
            return 0
        payload = _encode([key, split, list(changes.values())])
        head = _digest(self.head + payload)
        with self.db:
            self.db.execute("INSERT INTO events(payload) VALUES (?)", (payload,))
            self.db.execute("UPDATE meta SET head=?", (head,))
        self.head = head
        added = len(changes.keys() - self.cards.keys())
        self.cards.update(changes)
        if key is not None:
            self.done[key] = split
        return added

    def finish(self):
        if not self.complete or not self.done:
            raise RuntimeError("Cannot acknowledge an incomplete scan.")
        if not self.cached:
            self.db.close()
            if scan_output.retire(self.path, config.TEKRAR_ONLEME_GUN > 0):
                return
            if config.TEKRAR_ONLEME_GUN > 0:
                os.replace(self.path, self.cache)
            else:
                self.path.unlink()


@contextmanager
def journal(ayar, keywords, devam, filters=None):
    with scan_lock():
        config.json_eskileri_tasi()
        state = Journal(ayar, filters, devam)
        if not keywords and not state.path.exists():
            raise RuntimeError("No searches scheduled. Existing results preserved.")
        try:
            try:
                state.open(keywords)
            except (ValueError, TypeError, sqlite3.Error, RecursionError) as exc:
                raise RuntimeError("Cannot read scan checkpoint. Original file preserved.") from exc
            yield state
        finally:
            if state.db is not None:
                state.db.close()
