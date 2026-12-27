# -*- coding: utf-8 -*-
"""Local Radar — havuz, manuel mekanlar ve çoklu format (CSV/JSON/KML/XLSX) dışa aktarım."""
import csv
import html
import json
import os
import time
import urllib.parse

from . import config, scan_state
from .classify import kayit_anahtari, siniflandir
from .geo import koordinat
from .text import fold

SOURCE_CONFLICT = "Bağlantı aynı, mekân bilgileri çelişkili"

ALANLAR = [
    "Yer", "İlçe", "Mahalle", "Bölüm", "Grup", "Puan", "Yorum Sayısı", "Güvenilir Skor",
    "Tür", "Fiyat", "Adres", "Enlem", "Boylam", "Harita Linki",
]
HAVUZ_ALANLAR = ALANLAR + ["İlk Görülme", "Son Görülme", "Telefon", "Web", "Adres2", "Detay Tarihi", "İl", "İnceleme"]


def _cikti_satiri(r):
    satir = dict(r)
    if satir.get("_puansiz"):
        satir["Puan"] = "puansız"
        satir["Yorum Sayısı"] = "puansız"
        satir["Güvenilir Skor"] = ""
    return satir


def _yeni_mi(tarih):
    try:
        return (time.time() - time.mktime(time.strptime(tarih, "%d.%m.%Y"))) <= config.YENI_GUN * 86400
    except Exception:
        return False


# ---------- Manuel mekanlar ----------
def manuel_mekanlari_oku():
    if not os.path.exists(config.MANUEL_DOSYASI):
        return []
    try:
        with open(config.MANUEL_DOSYASI, "r", encoding="utf-8") as f:
            veri = json.load(f)
    except Exception:
        return []
    return veri if isinstance(veri, list) else []


def manuel_kayitlari_uret(ayar, min_oy=None, ilce_filtre=True):
    if min_oy is None:
        min_oy = config.MIN_OY
    hedef = (ayar.get("ilce") or "").strip().lower()
    kayitlar = []
    for m in manuel_mekanlari_oku():
        if not isinstance(m, dict):
            continue
        ad = (m.get("ad") or "").strip()
        if not ad:
            continue
        m_ilce = (m.get("ilce") or "").strip().lower()
        if ilce_filtre and m_ilce and m_ilce != hedef:
            continue
        if ilce_filtre and m.get("il") and fold(m["il"]) != fold(ayar.get("il", "")):
            continue
        try:
            puan = float(m.get("puan", 0) or 0)
        except (TypeError, ValueError):
            puan = 0.0
        try:
            oy = int(m.get("yorum", 0) or 0)
        except (TypeError, ValueError):
            oy = 0
        tur_m = m.get("tur", "")
        if m.get("bolum") and m.get("grup"):
            bolum_m, grup_m = m["bolum"], m["grup"]
        else:
            bolum_m, grup_m = siniflandir(ad, tur_m, "")
        ilce_m = m.get("ilce") or ayar.get("ilce", "")
        link_m = m.get("link", "") or (
            "https://www.google.com/maps/search/" + urllib.parse.quote_plus((ad + " " + ilce_m).strip())
        )
        en_m, bo_m = m.get("enlem"), m.get("boylam")
        if en_m is None and m.get("link"):
            en_m, bo_m = koordinat(m["link"])
        payda = oy + max(min_oy, 10)
        skor = (oy / payda) * puan + (max(min_oy, 10) / payda) * 4.0
        kayitlar.append({
            "Yer": ad,
            "İl": m.get("il", ""),
            "İlçe": m.get("ilce") or ayar.get("ilce", ""),
            "Mahalle": m.get("mahalle") or "Bilinmiyor",
            "Bölüm": bolum_m,
            "Grup": grup_m,
            "Puan": puan,
            "Yorum Sayısı": oy,
            "Güvenilir Skor": round(skor, 3),
            "Tür": tur_m,
            "Telefon": m.get("telefon", ""),
            "Fiyat": m.get("fiyat", ""),
            "Adres": m.get("adres", ""),
            "Enlem": en_m,
            "Boylam": bo_m,
            "Harita Linki": link_m,
            "kaynak": "manuel",
        })
    return kayitlar


def manuel_ekle(kayitlar, ayar, min_oy=None, ilce_filtre=True):
    if min_oy is None:
        min_oy = config.MIN_OY
    mevcut = {kayit_anahtari(r) for r in kayitlar}
    for r in manuel_kayitlari_uret(ayar, min_oy, ilce_filtre):
        if kayit_anahtari(r) in mevcut:
            continue
        kayitlar.append(r)
        mevcut.add(kayit_anahtari(r))
    kayitlar.sort(key=lambda x: -x.get("Güvenilir Skor", 0))
    return kayitlar


@scan_state.scan_lock()
def manuel_mekan_kaydet(veri):
    def key(m):
        return (fold(m["ad"]), *(m.get(k) for k in ("il", "ilce", "mahalle", "tur", "link", "adres", "enlem", "boylam")))

    try:
        liste = scan_state.read_json(config.MANUEL_DOSYASI)
    except FileNotFoundError:
        liste = []
    if not isinstance(liste, list):
        raise ValueError("Invalid manual records. File preserved.")
    for m in liste:
        if key(m) == key(veri):
            m.update(veri)
            break
    else:
        liste.append(veri)
    config._atomik_json(config.MANUEL_DOSYASI, liste, indent=1)
    return len(liste)


# ---------- Havuz ----------
def havuz_yukle():
    return config._json_oku(config.HAVUZ, {})


@scan_state.scan_lock()
def havuz_birlestir(kayitlar, ayar, tam_tarama=False):
    bugun = time.strftime("%d.%m.%Y")
    try:
        havuz = scan_state.read_json(config.HAVUZ)
    except FileNotFoundError:
        havuz = {}
    if not isinstance(havuz, dict) or any(not isinstance(row, dict) for row in havuz.values()):
        raise ValueError("Invalid pool. File preserved.")
    yeni = guncellenen = 0
    bu_linkler, conflicts = {}, set()
    for r in kayitlar:
        link = r["Harita Linki"]
        evidence = kayit_anahtari(r)
        previous = bu_linkler.setdefault(link, evidence)
        if not link or r.get("İnceleme") or previous != evidence:
            conflicts.add(link)
    for r in kayitlar:
        if r["Harita Linki"] in conflicts:
            r.setdefault("İnceleme", SOURCE_CONFLICT)
            continue
        eski = havuz.get(r["Harita Linki"])
        if eski is not None:
            # Legacy pool rows had no province. Only allow an exact point and
            # otherwise identical observation to acquire that missing field.
            original = eski
            if "İl" not in eski and eski.get("Enlem") is not None and eski.get("Boylam") is not None:
                original = {**eski, "İl": r.get("İl")}
            if kayit_anahtari(original) != kayit_anahtari(r):
                config.LOG("Conflicting place details. Kept the pool entry and exported the new row for review.")
                r["İnceleme"] = SOURCE_CONFLICT
                continue
            guncellenen += 1
            r["İlk Görülme"] = eski.get("İlk Görülme", bugun)
        else:
            yeni += 1
            r["İlk Görülme"] = bugun
        r["Son Görülme"] = bugun
        havuz[r["Harita Linki"]] = {**(eski or {}), **r}

    if yeni or guncellenen:
        config._atomik_json(config.HAVUZ, havuz)

    kayip = 0
    if tam_tarama and ayar.get("ilce"):
        taranan_gruplar = {r.get("Grup") for r in kayitlar}
        kayip = sum(
            1 for link, v in havuz.items()
            if v.get("İlçe") == ayar["ilce"] and link not in bu_linkler
            and (not ayar.get("il") or v.get("İl") == ayar["il"])
            and v.get("Son Görülme") != bugun and v.get("Grup") in taranan_gruplar
        )
    return havuz, yeni, guncellenen, kayip


# ---------- Çoklu format dışa aktarım ----------
def csv_yaz(kayitlar, yol, alanlar=None):
    alanlar = alanlar or ALANLAR
    with open(yol, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=alanlar, extrasaction="ignore", restval="")
        w.writeheader()
        w.writerows([_cikti_satiri(r) for r in kayitlar])


def json_yaz(kayitlar, yol, alanlar=None):
    alanlar = alanlar or HAVUZ_ALANLAR
    satirlar = []
    for r in kayitlar:
        duz = dict(r)
        puansiz = bool(duz.get("_puansiz"))
        satir = {a: duz.get(a, "") for a in alanlar}
        if puansiz:
            satir["Puan"] = None
            satir["Yorum Sayısı"] = None
            satir["Güvenilir Skor"] = None
            satir["_puansiz"] = True
        satirlar.append(satir)
    config._atomik_json(yol, satirlar, indent=2)
    return yol


def kml_yaz(kayitlar, yol):
    def esc(v):
        return html.escape(str(v or ""), quote=True)

    placemarks = []
    for r in kayitlar:
        try:
            lat = float(r.get("Enlem"))
            lon = float(r.get("Boylam"))
        except (TypeError, ValueError):
            continue

        aciklama = " · ".join([
            str(r.get("Bölüm", "") or ""),
            ("puansız" if r.get("_puansiz") else f"Puan: {r.get('Puan', '')}"),
            ("" if r.get("_puansiz") else f"Yorum: {r.get('Yorum Sayısı', '')}"),
            str(r.get("Grup", "") or ""),
        ]).strip(" ·")
        if r.get("Adres"):
            aciklama += ("\nAdres: " + str(r.get("Adres")))

        placemarks.append(
            "<Placemark>"
            f"<name>{esc(r.get('Yer', ''))}</name>"
            f"<description>{esc(aciklama)}</description>"
            "<Point>"
            f"<coordinates>{lon:.7f},{lat:.7f},0</coordinates>"
            "</Point>"
            "</Placemark>"
        )

    kml = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<kml xmlns="http://www.opengis.net/kml/2.2">\n'
        '<Document>\n'
        '<name>Local Radar</name>\n'
        + "\n".join(placemarks)
        + '\n</Document>\n</kml>\n'
    )
    config._atomik_metin(yol, kml)
    return yol


def xlsx_yaz(kayitlar, yol, alanlar=None):
    alanlar = alanlar or ALANLAR
    try:
        from openpyxl import Workbook
        from openpyxl.styles import Alignment, Font, PatternFill
        from openpyxl.utils import get_column_letter
    except ImportError:
        config.LOG("openpyxl is required for Excel output. Install: pip install openpyxl")
        return None

    wb = Workbook()
    ws = wb.active
    ws.title = "Places"
    ws.append(alanlar)

    baslik_dolgu = PatternFill("solid", fgColor="1A73E8")
    for hucre in ws[1]:
        hucre.font = Font(bold=True, color="FFFFFF")
        hucre.fill = baslik_dolgu
        hucre.alignment = Alignment(vertical="center")

    yesil = (PatternFill("solid", fgColor="C6EFCE"), Font(color="006100", bold=True))
    sari = (PatternFill("solid", fgColor="FFEB9C"), Font(color="9C0006", bold=True))
    kirmizi = (PatternFill("solid", fgColor="FFC7CE"), Font(color="9C0006", bold=True))

    puan_sutun = alanlar.index("Puan") + 1
    link_sutun = alanlar.index("Harita Linki") + 1
    for r in kayitlar:
        rr = _cikti_satiri(r)
        ws.append([rr.get(a, "") for a in alanlar])
        satir = ws.max_row
        p = ws.cell(row=satir, column=puan_sutun)
        try:
            deger = float(p.value)
            dolgu, yazi = yesil if deger >= 4.5 else (sari if deger >= 4.0 else kirmizi)
            p.fill, p.font = dolgu, yazi
        except (TypeError, ValueError):
            pass
        link = ws.cell(row=satir, column=link_sutun)
        if link.value:
            link.hyperlink = link.value
            link.font = Font(color="1A73E8", underline="single")

    genislik = {
        "Yer": 34, "İlçe": 12, "Mahalle": 20, "Bölüm": 16, "Grup": 18, "Puan": 8,
        "Yorum Sayısı": 12, "Güvenilir Skor": 13, "Tür": 18, "Fiyat": 10, "Adres": 42,
        "Enlem": 11, "Boylam": 11, "Harita Linki": 40, "İlk Görülme": 12, "Son Görülme": 12,
    }
    for i, a in enumerate(alanlar, 1):
        ws.column_dimensions[get_column_letter(i)].width = genislik.get(a, 14)
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = f"A1:{get_column_letter(len(alanlar))}{ws.max_row}"
    wb.save(yol)
    return yol
