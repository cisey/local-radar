# -*- coding: utf-8 -*-
"""Local Radar — koordinat, slippy-tile ızgara, Nominatim/Overpass ve mahalle tespiti."""
import json
import math
import re
import time
import urllib.parse
import urllib.request

from . import config
from .text import MAH_RE, fold, mahalle_yaz

GORUNUM_PX = 700
ZOOM_MAKS = 17

BILINEN_YERLER = {
    "nizip": (37.0108, 37.7952, 10.0),
    "gaziantep": (37.0662, 37.3833, 10.0),
}
ILCE_MIN_YARICAP = 3.0
ILCE_VARSAYILAN_YARICAP = 8.0


def valid_point(lat, lon):
    return (type(lat) in (int, float) and type(lon) in (int, float)
            and -90 <= lat <= 90 and -180 <= lon <= 180 and (lat, lon) != (0, 0))


def koordinat(link):
    # The /@ viewport is not a place coordinate. Reject multiple conflicting pins.
    pairs = set(re.findall(r"!3d(-?\d+(?:\.\d+)?)!4d(-?\d+(?:\.\d+)?)(?=!|[/?&#]|$)", link or ""))
    if len(pairs) == 1:
        lat, lon = map(float, pairs.pop())
        if valid_point(lat, lon):
            return lat, lon
    return None, None


def mesafe_km(a, b):
    p1, p2 = math.radians(a[0]), math.radians(b[0])
    dp, dl = p2 - p1, math.radians(b[1] - a[1])
    h = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * 6371 * math.asin(math.sqrt(h))


def nominatim(lat, lon):
    url = "https://nominatim.openstreetmap.org/reverse?" + urllib.parse.urlencode(
        {"format": "jsonv2", "lat": lat, "lon": lon, "zoom": 16, "addressdetails": 1, "accept-language": "tr"}
    )
    istek = urllib.request.Request(url, headers={"User-Agent": "local-radar/1.1 (+https://github.com/cisey/local-radar)"})
    for _ in range(2):
        try:
            with urllib.request.urlopen(istek, timeout=15) as r:
                adr = json.load(r).get("address", {})
            for anahtar in ("suburb", "neighbourhood", "quarter", "village", "hamlet", "city_district"):
                if adr.get(anahtar):
                    return [adr[anahtar], anahtar]
            return None
        except Exception:
            time.sleep(5)
    return None


def kenar_km(lat, zoom):
    return GORUNUM_PX * 156.543 * math.cos(math.radians(lat)) / (2 ** zoom)


def zoom_sec(yaricap, lat=37.0):
    for z in range(ZOOM_MAKS, 7, -1):
        if kenar_km(lat, z) >= 2 * yaricap * 1.02:
            return z
    return 8


def yer_bul(*sorgular):
    for sorgu in sorgular:
        url = "https://nominatim.openstreetmap.org/search?" + urllib.parse.urlencode(
            {"q": sorgu, "format": "jsonv2", "limit": 1, "accept-language": "tr", "countrycodes": "tr"}
        )
        istek = urllib.request.Request(url, headers={"User-Agent": "local-radar/1.1 (+https://github.com/cisey/local-radar)"})
        try:
            with urllib.request.urlopen(istek, timeout=15) as r:
                sonuc = json.load(r)
        except Exception:
            sonuc = []
        if sonuc:
            s0 = sonuc[0]
            gu, ku, ba, do = [float(x) for x in s0["boundingbox"]]
            yaricap = min(max(mesafe_km((gu, ba), (ku, do)) / 2 * 1.1, 1.0), 12.0)
            return float(s0["lat"]), float(s0["lon"]), round(yaricap, 1)
        time.sleep(1.1)
    return None


def alan_bul(ad, sorgular, ilce_geneli=True):
    if ilce_geneli and fold(ad) in BILINEN_YERLER:
        e, b, r = BILINEN_YERLER[fold(ad)]
        return e, b, r, "built-in table"
    s = yer_bul(*sorgular)
    if not s:
        return None
    e, b, r = s
    if ilce_geneli and r < ILCE_MIN_YARICAP:
        return e, b, ILCE_VARSAYILAN_YARICAP, f"area too small ({r} km), expanded to {ILCE_VARSAYILAN_YARICAP} km"
    return e, b, r, "map service"


def izgara_noktalari(enlem, boylam, yaricap, aktif=True):
    if not aktif or yaricap <= 2.0:
        return [(enlem, boylam, yaricap)]
    adim = max(1.8, yaricap * 0.55)
    pts = []
    for _ in range(4):
        pts = []
        dy = adim * 0.87
        cosl = max(math.cos(math.radians(enlem)), 0.2)
        j, yy = 0, -yaricap
        while yy <= yaricap + 1e-9:
            xx = -yaricap + (adim / 2 if j % 2 else 0)
            while xx <= yaricap + 1e-9:
                if xx * xx + yy * yy <= yaricap * yaricap:
                    pts.append((enlem + yy / 111.0, boylam + xx / (111.0 * cosl), adim * 0.8))
                xx += adim
            yy += dy
            j += 1
        if len(pts) <= 30:
            return pts
        adim *= 1.25
    return pts


def izgara_genislet(alanlar, aktif=True):
    sonuc = []
    for (en, bo, r, _z) in alanlar:
        for (e2, b2, r2) in izgara_noktalari(en, bo, r, aktif):
            sonuc.append((e2, b2, r2, zoom_sec(r2)))
    return sonuc


def _arama_anahtari(kat, yer, alanli):
    if alanli:
        return f"{kat}|{round(yer[0], 4)},{round(yer[1], 4)}"
    return f"{kat}|{yer}"


def _kare_disi(la, lo, h, pay=1.1):
    dy = abs(la - h[0]) * 111.0
    dx = abs(lo - h[1]) * 111.0 * max(math.cos(math.radians(h[0])), 0.2)
    return dy > h[2] * pay or dx > h[2] * pay


def _dis_orani(kartlar, hucre):
    kon = dis = 0
    for k in kartlar:
        la, lo = koordinat(k["link"])
        if la is None:
            continue
        kon += 1
        if _kare_disi(la, lo, hucre):
            dis += 1
    return (dis / kon) if kon else 0.0


def _tile_xy(lat, lon, t):
    n = 2 ** t
    x = int((lon + 180.0) / 360.0 * n)
    y = int((1.0 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2.0 * n)
    return min(max(x, 0), n - 1), min(max(y, 0), n - 1)


def _tile_sinir(t, x, y):
    n = 2 ** t

    def enlem(yy):
        return math.degrees(math.atan(math.sinh(math.pi * (1 - 2.0 * yy / n))))
    return enlem(y + 1), x / n * 360.0 - 180.0, enlem(y), (x + 1) / n * 360.0 - 180.0


def tile_hucre(t, x, y):
    s, w, n_, e = _tile_sinir(t, x, y)
    lat, lon = (s + n_) / 2.0, (w + e) / 2.0
    return (lat, lon, 40075.0 * math.cos(math.radians(lat)) / (2 ** t) / 2.0, t + 1)


def _kare_alanla_kesisir(tid, alanlar):
    s, w, n_, e = _tile_sinir(*tid)
    for a in alanlar:
        dy = max(0.0, s - a[0], a[0] - n_) * 111.0
        dx = max(0.0, w - a[1], a[1] - e) * 111.0 * max(math.cos(math.radians(a[0])), 0.2)
        if math.hypot(dx, dy) <= a[2]:
            return True
    return False


def kok_seviye(alanlar):
    sev = []
    for a in alanlar:
        kenar = 40075.0 * math.cos(math.radians(a[0])) / (2 * a[2])
        sev.append(int(math.floor(math.log2(max(kenar, 1.0)))))
    return max(8, min(ZOOM_MAKS - 1, min(sev)))


def kok_kareleri(alanlar, t):
    kareler = set()
    for a in alanlar:
        cosl = max(math.cos(math.radians(a[0])), 0.2)
        dlat, dlon = a[2] / 111.0, a[2] / (111.0 * cosl)
        x0, y1 = _tile_xy(a[0] - dlat, a[1] - dlon, t)
        x1, y0 = _tile_xy(a[0] + dlat, a[1] + dlon, t)
        for x in range(x0, x1 + 1):
            for y in range(y0, y1 + 1):
                if _kare_alanla_kesisir((t, x, y), alanlar):
                    kareler.add((t, x, y))
    return sorted(kareler)


def kare_bol(tid):
    t, x, y = tid
    return [(t + 1, 2 * x + i, 2 * y + j) for i in (0, 1) for j in (0, 1)]


def _sabit_izgara_zoomu(alanlar, hucre_km):
    hucre_km = max(0.2, float(hucre_km or config.HUCRE_KM))
    ort_lat = sum(a[0] for a in alanlar) / max(len(alanlar), 1)
    cosl = max(math.cos(math.radians(ort_lat)), 0.2)
    for t in range(8, 23):
        kenar = 40075.0 * cosl / (2 ** t)
        if kenar <= hucre_km:
            return t
    return 22


def sabit_izgara_hucreleri(alanlar, hucre_km):
    if not alanlar:
        return []
    t = _sabit_izgara_zoomu(alanlar, hucre_km)
    return [tile_hucre(*tid) for tid in kok_kareleri(alanlar, t)]


def arama_sayisi_tahmini(alanlar, kelime_sayisi, hucre_km):
    return len(sabit_izgara_hucreleri(alanlar, hucre_km)) * max(0, int(kelime_sayisi or 0))


# ---------- Overpass mahalle sınırları ----------
def _halkalar_olustur(uyeler):
    parcalar = []
    for m in uyeler:
        if m.get("type") == "way" and m.get("role", "outer") in ("outer", "") and m.get("geometry"):
            parcalar.append([(p["lat"], p["lon"]) for p in m["geometry"]])
    halkalar = []
    while parcalar:
        halka = parcalar.pop(0)
        degisti = True
        while halka[0] != halka[-1] and degisti:
            degisti = False
            for i, w in enumerate(parcalar):
                if w[0] == halka[-1]:
                    halka = halka + w[1:]
                elif w[-1] == halka[-1]:
                    halka = halka + w[::-1][1:]
                elif w[-1] == halka[0]:
                    halka = w[:-1] + halka
                elif w[0] == halka[0]:
                    halka = w[::-1][:-1] + halka
                else:
                    continue
                parcalar.pop(i)
                degisti = True
                break
        if len(halka) >= 4 and halka[0] == halka[-1]:
            halkalar.append(halka)
    return halkalar


def _halka_alani(h):
    return abs(sum(h[i][1] * h[i + 1][0] - h[i + 1][1] * h[i][0] for i in range(len(h) - 1))) / 2.0


def _icinde_mi(lat, lon, halka):
    ic = False
    for i in range(len(halka) - 1):
        (y1, x1), (y2, x2) = halka[i], halka[i + 1]
        if (y1 > lat) != (y2 > lat) and lon < (x2 - x1) * (lat - y1) / (y2 - y1) + x1:
            ic = not ic
    return ic


def sinirlari_isle(veri):
    sonuc = []
    for e in veri.get("elements", []):
        etiket = e.get("tags", {})
        ad = etiket.get("name", "")
        if not ad:
            continue
        mahalle_gibi = (
            etiket.get("admin_level") in ("9", "10")
            or "mahalle" in fold(ad)
            or etiket.get("place") in ("suburb", "neighbourhood", "quarter", "village", "hamlet")
        )
        if not mahalle_gibi:
            continue

        if e.get("type") == "relation":
            halkalar = _halkalar_olustur(e.get("members", []))
            if not halkalar:
                continue
            tum_nokta = [p for h in halkalar for p in h]
            kutu = (
                min(p[0] for p in tum_nokta), min(p[1] for p in tum_nokta),
                max(p[0] for p in tum_nokta), max(p[1] for p in tum_nokta),
            )
            sonuc.append({
                "ad": ad, "tip": "poligon", "halkalar": halkalar, "kutu": kutu,
                "alan": sum(_halka_alani(h) for h in halkalar),
            })
        elif e.get("type") == "node" and "lat" in e and "lon" in e:
            sonuc.append({"ad": ad, "tip": "nokta", "lat": float(e["lat"]), "lon": float(e["lon"])})
    return sonuc


def _overpass_indir(s, w, n, e):
    sunucular = (
        "https://overpass-api.de/api/interpreter",
        "https://overpass.kumi.systems/api/interpreter",
        "https://overpass.private.coffee/api/interpreter",
    )
    bbox = f"{s:.4f},{w:.4f},{n:.4f},{e:.4f}"
    sorgular = (
        ("mahalle_full", f'[out:json][timeout:25];('
                         f'rel["boundary"="administrative"]["admin_level"="10"]({bbox});'
                         f'node["place"~"^(suburb|neighbourhood|quarter|village)$"]({bbox});'
                         f');out geom;'),
        ("mahalle_node", f'[out:json][timeout:15];'
                         f'node["place"~"^(suburb|neighbourhood|quarter|village)$"]({bbox});'
                         f'out body;'),
    )
    hatalar = []
    for etiket, sorgu in sorgular:
        for sunucu in sunucular:
            try:
                istek = urllib.request.Request(
                    sunucu,
                    data=urllib.parse.urlencode({"data": sorgu}).encode(),
                    headers={"User-Agent": "local-radar/1.1 (+https://github.com/cisey/local-radar)"},
                )
                with urllib.request.urlopen(istek, timeout=20) as r:
                    ham = r.read()
                if not ham:
                    continue
                veri = json.loads(ham.decode("utf-8"))
                eleman = len(veri.get("elements", [])) if isinstance(veri, dict) else 0
                if eleman > 0:
                    config.LOG(f"   Overpass başarılı ({etiket}, {sunucu}): {eleman} mahalle verisi indi.")
                    return veri, None
            except Exception as ex:
                hatalar.append(f"{sunucu} -> {type(ex).__name__}")
    return None, " | ".join(hatalar) if hatalar else "bilinmeyen hata"


def sinirlari_hazirla(alanlar):
    config.SINIRLAR = []
    for k in config.MAHALLE_ISTATISTIK:
        config.MAHALLE_ISTATISTIK[k] = 0
    if not alanlar:
        return 0
    if config._SINIR_OTURUM_HATA:
        config.LOG("   Boundary servers failed earlier in this session; skipping download.")
        return 0
    kuzey = max(a[0] + a[2] / 111.0 for a in alanlar) + 0.01
    guney = min(a[0] - a[2] / 111.0 for a in alanlar) - 0.01
    cosl = max(math.cos(math.radians(alanlar[0][0])), 0.2)
    dogu = max(a[1] + a[2] / (111.0 * cosl) for a in alanlar) + 0.01
    bati = min(a[1] - a[2] / (111.0 * cosl) for a in alanlar) - 0.01

    if (kuzey - guney) > config.SINIR_MAKS_DERECE or (dogu - bati) > config.SINIR_MAKS_DERECE:
        config.LOG("   WARNING: area too large, boundaries not downloaded; falling back to per-query lookup.")
        return 0

    anahtar = f"{guney:.2f},{bati:.2f},{kuzey:.2f},{dogu:.2f}"
    onbellek = config._json_oku(config.SINIR_DOSYASI, {})
    kayit = onbellek.get(anahtar)
    veri = None

    if isinstance(kayit, dict):
        yas = config._gun_farki(kayit.get("t", ""))
        if kayit.get("hata") and yas <= config.SINIR_ONBELLEK_HATA_GUN:
            config.LOG(f"   Boundary download failed within last {config.SINIR_ONBELLEK_HATA_GUN} days; skipping retry.")
            return 0
        if kayit.get("veri") is not None and yas <= config.SINIR_ONBELLEK_BASARILI_GUN:
            veri = kayit.get("veri")

    if veri is None:
        config.LOG("Downloading neighborhood boundaries (one-time)...")
        veri, hata = _overpass_indir(guney, bati, kuzey, dogu)
        if veri is None:
            onbellek[anahtar] = {
                "t": time.strftime("%Y-%m-%d"),
                "veri": None,
                "hata": True,
                "mesaj": (hata or "")[:240],
            }
            config._json_yaz(config.SINIR_DOSYASI, onbellek)
            config.LOG(f"   Boundaries failed: {hata} — falling back to per-query.")
            config._SINIR_OTURUM_HATA = True
            return 0
        onbellek[anahtar] = {"t": time.strftime("%Y-%m-%d"), "veri": veri, "hata": False}
        config._json_yaz(config.SINIR_DOSYASI, onbellek)

    config.SINIRLAR = sinirlari_isle(veri)
    config.LOG(
        f"   {len(config.SINIRLAR)} neighborhood boundaries ready."
        if config.SINIRLAR else "   No neighborhood boundary found; using fallback."
    )
    return len(config.SINIRLAR)


def _sinirdan_mahalle(lat, lon):
    en_iyi = None
    for s in config.SINIRLAR:
        if s.get("tip") != "poligon":
            continue
        k = s["kutu"]
        if not (k[0] <= lat <= k[2] and k[1] <= lon <= k[3]):
            continue
        if any(_icinde_mi(lat, lon, h) for h in s["halkalar"]):
            if en_iyi is None or s["alan"] < en_iyi["alan"]:
                en_iyi = s
    if en_iyi:
        return en_iyi["ad"]

    en_yakin_ad, min_mesafe = None, 1.8
    for s in config.SINIRLAR:
        if s.get("tip") == "nokta":
            d = mesafe_km((lat, lon), (s["lat"], s["lon"]))
            if d < min_mesafe:
                min_mesafe = d
                en_yakin_ad = s["ad"]
    return en_yakin_ad


def mahalle_bul(adres, lat, lon, onbellek, aktif=True):
    m = MAH_RE.search(adres or "")
    if m:
        config.MAHALLE_ISTATISTIK["adres"] += 1
        return mahalle_yaz(m.group(1))

    if not aktif or lat is None:
        config.MAHALLE_ISTATISTIK["yok"] += 1
        return "Bilinmiyor"

    if config.SINIRLAR:
        ad = _sinirdan_mahalle(lat, lon)
        if ad:
            config.MAHALLE_ISTATISTIK["sinir"] += 1
            return mahalle_yaz(ad, "suburb")

    parcalar = [p.strip() for p in (adres or "").split(",") if p.strip()]
    if parcalar:
        ilk = parcalar[0]
        yasakli = ("trabzon", "yomra", "ortahisar", "türkiye", "turkey", "no:", "kat:")
        if len(ilk) <= 35 and not any(x in ilk.lower() for x in yasakli):
            config.MAHALLE_ISTATISTIK["adres"] += 1
            return mahalle_yaz(ilk)

    config.MAHALLE_ISTATISTIK["yok"] += 1
    return "Bilinmiyor"
