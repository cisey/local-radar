# -*- coding: utf-8 -*-
"""Local Radar — Türkçe metin normalizasyonu, ayrıştırma ve temel regex yardımcıları."""
import re

from . import config

GURULTU = re.compile(
    r"^(acik|kapali|kapanis|kapanmak uzere|acilis|24 saat acik|yemek yerinde|paket|kapida|siparis|"
    r"rezervasyon|gel-al|teslimat|saat)|\(0\d|^(?:\+?90[\s-]?)?0?[2-58]\d{2}[\s-]?\d{3}|^444[\s-]?\d{4}|saati|^\d{1,2}:\d{2}$|^[0-9a-z]{4}\+[0-9a-z]{2,}"
)
ADRES = re.compile(r"\d|\b(sk|sok|cd|cad|blv|bulvar|mah|caddesi|sokak)\b")
MAH_RE = re.compile(
    r"(?:^|,\s*)([^,\d]+?)\s+(?:mahallesi|mahalle|mah\.|mah\b|mh\.|mh\b)"
    r"|^([A-ZÇĞİÖŞÜa-zçğıöşü\s]{3,25}?),\s*(?:[^,\d]+\s+(?:cd|cad|caddesi|sk|sok|sokak|blv|bulvar|bulvarı)\b)",
    re.I,
)
_PUA = re.compile(r"[\ue000-\uf8ff]")

_ULUSAL_ZINCIR = (
    "komagene", "mado", "burger king", "mcdonald", "starbucks", "kahve dunyasi", "tavuk dunyasi",
    "domino", "pizza hut", "popeyes", "little caesars", "kfc", "subway", "dunkin", "simit sarayi",
    "baydoner", "arbys", "carls jr", "sbarro", "gloria jeans", "caffe nero", "espresso lab", "usta donerci",
    "kofteci yusuf", "pizza pizza", "burger lab",
)
_ZINCIR_RE = re.compile(r"(?<![a-z0-9])(" + "|".join(re.escape(z) for z in _ULUSAL_ZINCIR) + r")(?![a-z0-9])")


def fold(s):
    s = s.replace("İ", "i").replace("I", "i").lower()
    return s.translate(str.maketrans("ıçğöşüâîû", "icgosuaiu"))


def tr_title(s):
    s = s.replace("İ", "i").replace("I", "ı").lower()
    sonuc = []
    for w in s.split():
        if not w:
            continue
        bas = "İ" if w[0] == "i" else ("I" if w[0] == "ı" else w[0].upper())
        sonuc.append(w.upper() if w == "osb" else bas + w[1:])
    return " ".join(sonuc)


def mahalle_yaz(ad, tur="suburb"):
    if not ad:
        return "Bilinmiyor"
    sonek = r"\s*(mahallesi|mahalle|mah\.?|mh\.?)\s*$"
    soneki_var = bool(re.search(sonek, ad.strip(), flags=re.I))
    temiz = tr_title(re.sub(sonek, "", ad.strip(), flags=re.I).strip())
    temiz = config.MAHALLE_TAKMA_AD.get(temiz, temiz)
    if not temiz:
        return "Bilinmiyor"
    if tur in ("village", "hamlet", "city_district") and not soneki_var:
        return temiz
    return temiz + " Mahallesi"


def puan_oy(yildiz, metin):
    desenler = [
        (yildiz, r"(\d)[,.](\d)\s*(?:yıldız|stars?)\s*([\d.,]+)"),
        (metin, r"(\d)[,.](\d)\s*\(\s*([\d.,]+)\s*\)"),
        ((yildiz or "") + " " + (metin or ""), r"(\d)[,.](\d)\D{0,20}?([\d.,]+)\s*(?:yorum|reviews?)"),
    ]
    for kaynak, desen in desenler:
        m = re.search(desen, kaynak or "", re.I)
        if m:
            try:
                return float(f"{m.group(1)}.{m.group(2)}"), int(re.sub(r"\D", "", m.group(3)))
            except ValueError:
                pass
    return None, None


def bilgi_ayikla(metin):
    parcalar = []
    for satir in (metin or "").replace("\ue88e", "").split("\n"):
        if "·" in satir:
            parcalar += [p.strip() for p in satir.split("·")]
    parcalar = [p for p in parcalar if p]
    fiyat = next((p for p in parcalar if "₺" in p), "")
    kalan = [
        p for p in parcalar
        if "₺" not in p and not re.match(r"^\d[,.]\d\s*\(", p) and not GURULTU.search(fold(p))
    ]
    adres = next((p for p in kalan if ADRES.search(fold(p))), "")
    tur = next((p for p in kalan if p != adres), "")
    return tur, adres, fiyat


def kapali_mi(metin):
    m = fold(metin or "")
    return any(x in m for x in ("kalici olarak kapali", "permanently closed"))


def _ek_de(ad):
    """Yer eki: Gaziantep'te, Kilis'te, Hatay'da, İstanbul'da."""
    l = (ad or "").replace("İ", "i").replace("I", "ı").lower()
    unluler = "aıoueiöüâîû"
    son_unlu = next((c for c in reversed(l) if c in unluler), "e")
    arka = son_unlu in "aıouâû"
    son = l[-1:] or "e"
    t = "t" if (son in "fstkçşhp" and son not in unluler) else "d"
    return f"{ad}'{t}{'a' if arka else 'e'}"


def _ek_e(ad):
    """Yönelme eki: Gaziantep'e, İstanbul'a, Antalya'ya, İzmir'e, Bolu'ya."""
    l = (ad or "").replace("İ", "i").replace("I", "ı").lower()
    unluler = "aıoueiöüâîû"
    son_unlu = next((c for c in reversed(l) if c in unluler), "e")
    arka = son_unlu in "aıouâû"
    kayn = "y" if (l[-1:] in unluler) else ""
    return f"{ad}'{kayn}{'a' if arka else 'e'}"


def _populer_anahtar(ad):
    a = fold(ad or "")
    for ayir in (" - ", "-", "(", " | ", ","):
        a = a.split(ayir)[0]
    return re.sub(r"\s+", " ", a).strip()


def _zincir_mi(ad):
    return bool(_ZINCIR_RE.search(fold(ad or "")))
