"""Offline district/category planning; never imports identifiable facility fields."""
import csv
import json
import os
import re
import tempfile
import unicodedata
from pathlib import Path

MAX_BYTES = 20 * 1024 * 1024
MAX_COUNT = 100000
STATUSES = ("Bekliyor", "İnceleniyor", "İncelendi", "Atlandı")
CATEGORIES = ("Otel", "Motel", "Apart", "Pansiyon", "Tatil köyü", "Bungalov",
              "Kamp / karavan", "Misafirhane", "Öğretmenevi", "Diğer / inceleme")
DEFAULT_PATH = Path("output/konaklama-plan/queue.json")

def fold(value):
    return " ".join("".join(c for c in unicodedata.normalize("NFKD", value.casefold().replace("ı", "i"))
                            if not unicodedata.combining(c)).split())

def category(value):
    s = fold(value)
    if re.search(r"\b(yurt|yurdu|yurtlari|kyk|polisevi|polis|askeri|askeriye|jandarma|karakol|orduevi|ordu evi)\b", s):
        return None
    aliases = {
        "otel": "Otel", "hotel": "Otel", "butik otel": "Otel", "motel": "Motel",
        "apart": "Apart", "apart otel": "Apart", "apart hotel": "Apart",
        "pansiyon": "Pansiyon", "hostel": "Pansiyon", "tatil koyu": "Tatil köyü",
        "bungalov": "Bungalov", "dag evi": "Bungalov", "kamp": "Kamp / karavan",
        "kamping": "Kamp / karavan", "karavan": "Kamp / karavan",
        "misafirhane": "Misafirhane", "konukevi": "Misafirhane",
        "ogretmenevi": "Öğretmenevi", "ogretmen evi": "Öğretmenevi",
    }
    return aliases.get(s, "Diğer / inceleme")

def location(value):
    value = " ".join(unicodedata.normalize("NFC", value).split())
    if not value or len(value) > 80 or any(not(c.isalpha() or c in " -'") for c in value):
        raise ValueError("Geçersiz il veya ilçe.")
    return value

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
        summary = {"Il", "Ilce", "Tesis_Turu", "Eslesmeyen_Aday"}.issubset(fields)
        candidates = {"Sehir", "Ilce", "TesisTur", "TGA_Satir"}.issubset(fields)
        if summary == candidates:
            raise ValueError("Desteklenen aday veya ilçe öncelik CSV başlığı gerekli.")
        for index, row in enumerate(reader, 1):
            if index > MAX_COUNT or None in row or any(v is None for v in row.values()):
                raise ValueError("CSV yapısı veya kayıt sınırı geçersiz.")
            il = location(row["Il" if summary else "Sehir"])
            ilce = location(row["Ilce"])
            raw_type = row["Tesis_Turu" if summary else "TesisTur"]
            if not raw_type.strip() or len(raw_type) > 160:
                raise ValueError("Geçersiz tesis türü.")
            tur = category(raw_type)
            if summary:
                raw = row["Eslesmeyen_Aday"].strip()
                if not re.fullmatch(r"[0-9]{1,6}", raw) or not 1 <= int(raw) <= MAX_COUNT:
                    raise ValueError("Geçersiz aday sayısı.")
                count = int(raw)
                identity = (fold(il), fold(ilce), fold(raw_type))
            else:
                identity = row["TGA_Satir"].strip()
                if not re.fullmatch(r"[0-9]{1,10}", identity):
                    raise ValueError("Geçersiz aday satır kimliği.")
                count = 1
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
            or location(r["il"]) != r["il"] or location(r["ilce"]) != r["ilce"]
            or r["tur"] not in CATEGORIES or r["durum"] not in STATUSES
            or type(r["adet"]) is not int or not 1 <= r["adet"] <= MAX_COUNT or key(r) in seen):
            raise ValueError("Geçersiz yerel kuyruk kaydı.")
        seen.add(key(r))
    if sum(r["adet"] for r in rows) > MAX_COUNT:
        raise ValueError("Geçersiz yerel toplam.")
    return rows

def load(path=DEFAULT_PATH):
    path = Path(path)
    if not path.exists():
        return []
    if path.stat().st_size > MAX_BYTES:
        raise ValueError("Yerel kuyruk çok büyük.")
    return validate(json.loads(path.read_text(encoding="utf-8")))

def save(rows, path=DEFAULT_PATH):
    validate(rows)
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent,
                                         prefix=".queue-", suffix=".tmp", delete=False) as stream:
            tmp = Path(stream.name)
            json.dump(rows, stream, ensure_ascii=False)
        os.replace(tmp, path)
    finally:
        if tmp and tmp.exists():
            tmp.unlink()

def preserve_status(old, new):
    prior = {key(r): r for r in old}
    # Changed count requires manual review anew.
    return [dict(r, durum=prior[key(r)]["durum"]) if key(r) in prior
            and prior[key(r)]["adet"] == r["adet"] else r for r in new]

def filtered(rows, il="", ilce="", tur="", durum=""):
    return [r for r in rows if all(not v or r[k] == v for k, v in
                                  (("il", il), ("ilce", ilce), ("tur", tur), ("durum", durum)))]

def manual_term(row):
    # Never sends/imports specific names or source URL. Unknown/institutional categories held.
    if row["tur"] in ("Diğer / inceleme", "Öğretmenevi", "Misafirhane"):
        return ""
    return f'{row["il"]} {row["ilce"]} {row["tur"]}'
