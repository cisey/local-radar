"""Offline district/category planning; never imports identifiable facility fields."""
import csv
import hashlib
from contextlib import contextmanager
import json
import os
import re
import tempfile
import unicodedata
from pathlib import Path
from .locations import IL_ILCE

MAX_BYTES = 20 * 1024 * 1024
MAX_COUNT = 100000
STATUSES = ("Bekliyor", "İnceleniyor", "İncelendi", "Atlandı")
CATEGORIES = ("Otel", "Butik otel", "Motel", "Apart", "Pansiyon", "Hostel", "Tatil köyü", "Bungalov", "Dağ evi",
              "Kamp / karavan", "Misafirhane", "Öğretmenevi", "Diğer / inceleme")
DEFAULT_PATH = Path("output/konaklama-plan/queue.json")
SUMMARY_FIELDS = {"Il", "Ilce", "Tesis_Turu", "Eslesmeyen_Aday", "Arama_Onerisi", "Durum"}

def fold(value):
    return " ".join("".join(c for c in unicodedata.normalize("NFKD", value.casefold().replace("ı", "i"))
                            if not unicodedata.combining(c)).split())

def category(value):
    s = fold(value)
    if re.search(r"\b(yurt|yurdu|yurtlari|kyk|polisevi|polis|askeri|askeriye|jandarma|karakol|orduevi|ordu evi)\b", s):
        return None
    aliases = {
        "otel": "Otel", "hotel": "Otel", "butik otel": "Butik otel", "motel": "Motel",
        "apart": "Apart", "apart otel": "Apart", "apart hotel": "Apart",
        "pansiyon": "Pansiyon", "hostel": "Hostel", "tatil koyu": "Tatil köyü",
        "bungalov": "Bungalov", "dag evi": "Dağ evi", "kamp": "Kamp / karavan", "kamp alani": "Kamp / karavan",
        "kamping": "Kamp / karavan", "karavan": "Kamp / karavan",
        "misafirhane": "Misafirhane", "konukevi": "Misafirhane",
        "ogretmenevi": "Öğretmenevi", "ogretmen evi": "Öğretmenevi",
    }
    return aliases.get(s, "Diğer / inceleme")

def location(value):
    value = " ".join(unicodedata.normalize("NFC", value).split())
    if not value or len(value) > 80 or any(not(c.isalpha() or c in "0123456789 -'") for c in value):
        raise ValueError("Geçersiz il veya ilçe.")
    return value

def canonical_location(il, ilce):
    provinces = {fold(name): name for name in IL_ILCE}
    province = provinces.get(fold(location(il)))
    if province is None:
        raise ValueError("İl, Local Radar il listesinde bulunamadı.")
    districts = {fold(name.strip()): name.strip() for name in IL_ILCE[province].split(",")}
    district = districts.get(fold(location(ilce)))
    if district is None:
        raise ValueError("İlçe, seçilen ilin Local Radar ilçe listesinde bulunamadı.")
    return province, district

def key(row):
    return (fold(row["il"]), fold(row["ilce"]), row["tur"])

def read_csv(path):
    path = Path(path)
    if path.stat().st_size > MAX_BYTES:
        raise ValueError("CSV boyut sınırı aşıldı.")
    grouped, seen = {}, set()
    excluded = 0
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream, strict=True)
        fields = reader.fieldnames or []
        if len(set(fields)) != len(fields):
            raise ValueError("Yinelenen CSV başlığı.")
        # The facility-level matching file contains matched, rejected and other rows.
        # Accept only the already grouped unmatched-candidate priority export.
        if set(fields) != SUMMARY_FIELDS:
            raise ValueError("Yalnız ilçe-tür öncelik CSV dosyası desteklenir (Eslesmeyen_Aday).")
        for index, row in enumerate(reader, 1):
            if index > MAX_COUNT or None in row or any(v is None for v in row.values()):
                raise ValueError("CSV yapısı veya kayıt sınırı geçersiz.")
            il, ilce = canonical_location(row["Il"], row["Ilce"])
            raw_type = row["Tesis_Turu"]
            if not raw_type.strip() or len(raw_type) > 160:
                raise ValueError("Geçersiz tesis türü.")
            tur = category(raw_type)
            raw = row["Eslesmeyen_Aday"].strip()
            if not re.fullmatch(r"[0-9]{1,6}", raw) or not 1 <= int(raw) <= MAX_COUNT:
                raise ValueError("Geçersiz eşleşmeyen aday sayısı.")
            count = int(raw)
            identity = (fold(il), fold(ilce), fold(raw_type))
            if identity in seen:
                raise ValueError("Yinelenen kaynak satırı; önce CSV'yi düzeltin.")
            seen.add(identity)
            if not tur:
                excluded += count
                continue
            new = {"il": il, "ilce": ilce, "tur": tur, "adet": 0, "durum": STATUSES[0]}
            group = grouped.setdefault(key(new), new)
            group["adet"] += count
        if sum(r["adet"] for r in grouped.values()) + excluded > MAX_COUNT:
            raise ValueError("Toplam aday sınırı aşıldı.")
    if not grouped:
        raise ValueError("Planlanabilir aday bulunamadı.")
    return sorted(grouped.values(), key=lambda r: (-r["adet"], key(r))), excluded

def validate(rows):
    if not isinstance(rows, list) or len(rows) > MAX_COUNT:
        raise ValueError("Geçersiz yerel kuyruk.")
    seen = set()
    for r in rows:
        if (not isinstance(r, dict) or set(r) != {"il", "ilce", "tur", "adet", "durum"}
            or canonical_location(r["il"], r["ilce"]) != (r["il"], r["ilce"])
            or r["tur"] not in CATEGORIES or r["durum"] not in STATUSES
            or type(r["adet"]) is not int or not 1 <= r["adet"] <= MAX_COUNT or key(r) in seen):
            raise ValueError("Geçersiz yerel kuyruk kaydı.")
        seen.add(key(r))
    if sum(r["adet"] for r in rows) > MAX_COUNT:
        raise ValueError("Geçersiz yerel toplam.")
    return rows

class QueueConflict(RuntimeError):
    """Another planner has changed or is updating this local file."""


def _read_bytes(path):
    try:
        with path.open("rb") as stream:
            data = stream.read(MAX_BYTES + 1)
    except FileNotFoundError:
        return None
    if len(data) > MAX_BYTES:
        raise ValueError("Yerel kuyruk çok büyük.")
    return data


def _revision(data):
    return hashlib.sha256(data).hexdigest() if data is not None else None


def load_snapshot(path=DEFAULT_PATH):
    data = _read_bytes(Path(path))
    if data is None:
        return [], None
    return validate(json.loads(data.decode("utf-8"))), _revision(data)


def load(path=DEFAULT_PATH):
    return load_snapshot(path)[0]


@contextmanager
def _writer_lock(path):
    # Permanent lock file; OS releases lock on process exit. Do not unlink:
    # unlinking it could permit locking a different physical file.
    lock_path = path.with_name(path.name + ".lock")
    with lock_path.open("a+b") as lock:
        lock.seek(0, os.SEEK_END)
        if not lock.tell():
            lock.write(b"0")
            lock.flush()
        lock.seek(0)
        if os.name == "nt":
            import msvcrt
            try:
                msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
            except OSError as exc:
                raise QueueConflict("Yerel kuyruk başka bir pencerede kaydediliyor.") from exc
            try:
                yield
            finally:
                lock.seek(0)
                msvcrt.locking(lock.fileno(), msvcrt.LK_UNLCK, 1)
        else:
            import fcntl
            try:
                fcntl.flock(lock.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            except OSError as exc:
                raise QueueConflict("Yerel kuyruk başka bir pencerede kaydediliyor.") from exc
            try:
                yield
            finally:
                fcntl.flock(lock.fileno(), fcntl.LOCK_UN)


def save(rows, path=DEFAULT_PATH, expected_revision=None):
    """Create a new plan or replace only the exact snapshot previously loaded."""
    validate(rows)
    data = json.dumps(rows, ensure_ascii=False).encode("utf-8")
    if len(data) > MAX_BYTES:
        raise ValueError("Yerel kuyruk çok büyük.")
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with _writer_lock(path):
        current = _read_bytes(path)
        if _revision(current) != expected_revision:
            raise QueueConflict("Yerel kuyruk değişti; yeniden yükleyin.")
        tmp = None
        try:
            with tempfile.NamedTemporaryFile(mode="wb", dir=path.parent, prefix=".queue-",
                                             suffix=".tmp", delete=False) as stream:
                tmp = Path(stream.name)
                stream.write(data)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(tmp, path)
        finally:
            if tmp and tmp.exists():
                tmp.unlink()
    return _revision(data)


def progress(rows):
    result = {status: {"groups": 0, "candidates": 0} for status in STATUSES}
    for row in rows:
        bucket = result[row["durum"]]
        bucket["groups"] += 1
        bucket["candidates"] += row["adet"]
    return result


def filtered(rows, il="", ilce="", tur="", durum=""):
    return [r for r in rows if all(not v or r[k] == v for k, v in
                                  (("il", il), ("ilce", ilce), ("tur", tur), ("durum", durum)))]

def manual_term(row):
    # Never sends/imports specific names or source URL. Unknown/institutional categories held.
    if row["tur"] in ("Diğer / inceleme", "Öğretmenevi", "Misafirhane"):
        return ""
    return f'{row["il"]} {row["ilce"]} {row["tur"]}'
