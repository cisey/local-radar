# -*- coding: utf-8 -*-
"""Local Radar — arama kelimeleri, kategori sınıflandırma, eşik filtreleme ve tekilleştirme."""
import re
from urllib.parse import parse_qsl, urlsplit, urlunsplit, urlencode

from . import config
from .text import GURULTU, fold
from .konaklama_queue import excluded_lodging

# ---------- Arama anahtar kelimeleri ----------
YEMEK = [
    "restoran", "kebapçı", "lahmacun", "kahvaltı", "kafe", "pastane",
    "baklava", "tatlıcı", "dönerci", "lokanta", "çiğ köfte", "beyran",
    "katmer", "kahve", "dondurma", "fast food", "pizza", "tavuk döner",
    "burger", "pideci", "çorbacı", "balık restoranı", "kokoreç",
]

GEZI = [
    "gezilecek yer", "turistik yer", "tarihi yer", "müze", "kale", "tarihi han",
    "çarşı", "bedesten", "hamam", "cami", "kilise", "park", "mesire alanı",
    "seyir terası", "sinema", "tiyatro", "sanat galerisi",
]

ALISVERIS = [
    "market", "süpermarket", "fırın", "kasap", "manav", "kuruyemiş", "avm",
    "giyim", "teknoloji mağazası", "kuyumcu", "kırtasiye", "fıstık",
]

SAGLIK = ["hastane", "diş hekimi", "eczane", "veteriner", "klinik", "spor salonu", "kuaför", "berber"]
OTO = ["oto tamir", "lastikçi", "otopark", "benzin istasyonu", "çekici"]
KONAKLAMA = ["otel", "pansiyon", "apart"]
BANKA = ["banka", "atm", "kargo"]
DIGER = ALISVERIS + SAGLIK + OTO + KONAKLAMA + BANKA + ["düğün salonu", "çiçekçi", "petshop"]

KATEGORI_GRUPLARI = {
    "yemek": YEMEK, "gezi": GEZI, "alisveris": ALISVERIS, "saglik": SAGLIK,
    "oto": OTO, "konaklama": KONAKLAMA, "banka": BANKA,
}
TUMU = list(dict.fromkeys(YEMEK + GEZI + DIGER))

MODLAR = {
    "Hızlı (yemek ve gezi, tek parça)": dict(kategoriler=YEMEK[:10] + GEZI[:8], izgara=False),
    "Normal (yemek ve gezi, ızgaralı)": dict(kategoriler=YEMEK + GEZI + ["kasap"], izgara=True),
    "Kapsamlı (her şey, ızgaralı)": dict(kategoriler=TUMU, izgara=True),
}

# ---------- Sınıflandırma kuralları ----------
_HAM_KURALLAR = [
    ("Alışveriş", "Giyim, Teknoloji, Mağaza",
     ["kale cam", "kale balkon", "kale kapı", "kale cam balkon",
      "cam balkon", "pvc", "alüminyum doğrama", "doğrama", "kale kilit", "çilingir", "anahtarcı",
      "hırdavat", "nalbur", "mobilya", "furniture", "halı mağaza", "fıstık halı", "fıstıkçılar halı",
      "güvenlik sistem", "kamera", "alarm", "elektrik", "elektirik",
      "iletişim merkezi", "turkcell", "vodafone", "türk telekom"]),
    ("Alışveriş", "Giyim, Teknoloji, Mağaza",
     ["giyim çarşı", "giyim çarşısı", "giyim mağaza", "ayakkabı çarşı",
      "tekstil çarşı", "kuyumcu çarşı"]),
    ("Diğer", "Diğer hizmetler",
     ["internet", "halı yıka", "halı temiz", "emlak", "gayrimenkul", "mezar", "kefalet", "kooperatif"]),
    ("Diğer", "Ulaşım ve Araç",
     ["otopark", "benzin", "petrol", "akaryakıt", "otogaz", "=shell", "=opet", "=bp", "bpet",
      "aytemiz", "alpet", "kadoil", "hypco", "sunpet", "=oto", "tamir", "lastik", "çekici",
      "vinç", "yol yardım", "yolyardım", "araç bakım", "araba yıkama", "oto yıkama",
      "kurtar", "otogar", "akü"]),
    ("Gezilecek yerler", "Camiler", ["cami", "camii", "mescit", "mescidi"]),
    ("Diğer", "Sağlık ve Bakım",
     ["=diş", "ortodonti", "veteriner", "klinik", "clinic", "poliklinik", "hastane", "eczane",
      "doktor", "=dr", "hekim", "sağlık", "medikal", "ortopedi", "diyetisyen", "fizik tedavi", "optik",
      "fitness", "spor salonu", "spor kulübü", "spor klubu", "gym", "kickboks", "fight",
      "voleybol", "basketbol", "yüzme", "kuaför", "berber", "barber", "güzellik", "beauty",
      "lazer", "epilasyon", "cilt bakım", "=salon", "=saloon"]),
    ("Kebap & Et", "Kebap",
     ["kebap", "kebab", "ciğer", "ciger", "dürüm", "döner", "iskender", "köfteci",
      "ocakbaşı", "mangal", "kavurma", "et lokantası", "kokoreç", "sakatat", "mumbar", "şırdan"]),
    ("Tatlı & Pastane", "Tatlı",
     ["baklava", "künefe", "kadayıf", "dondurma", "tatlı", "pastane", "pasta",
      "katmer", "lokum", "helva", "çikolata", "waffle"]),
    ("Hızlı Atıştırmalık", "Hızlı",
     ["pide", "lahmacun", "tost", "börek", "çorba", "=paça", "kelle", "nohut",
      "pizza", "burger", "fast food", "sandviç", "çiğ köf", "tantuni", "büfe", "midye", "kumru"]),
    ("Kafe & Kahvaltı", "Kafe",
     ["cafe", "kafe", "kahve", "coffee", "=çay", "nargile", "kahvaltı",
      "simit", "bistro", "كافتريا"]),
    ("Restoran", "Restoran",
     ["restoran", "restaurant", "lokanta", "ev yemek", "balık", "sofra",
      "nohutçu", "kelle paça", "beyran", "dinlenme tesisi", "tesisleri"]),
    ("Diğer", "Kargo ve Posta",
     ["kargo", "=ptt", "yurtiçi", "=aras", "=mng", "sürat", "=dhl", "=ups", "postane"]),
    ("Diğer", "Banka ve ATM",
     ["banka", "=bank", "=atm", "bankamatik", "ziraat", "=garanti", "halkbank", "vakıfbank", "akbank",
      "yapı kredi", "=qnb", "denizbank", "kuveyt türk", "=teb", "iş bankası", "is bankasi"]),
    ("Diğer", "Konaklama",
     ["otel", "konaklama", "pansiyon", "apart", "=hostel", "konukevi", "konuk evi",
      "öğretmenevi", "öğretmen evi", "uygulama oteli"]),
    ("Diğer", "Evcil Hayvan", ["petshop", "pet shop", "evcil"]),
    ("Diğer", "Çiçekçi", ["çiçekçi", "çiçekcilik", "çiçekçilik", "çiçekevi", "çiçek evi", "flower"]),
    ("Diğer", "Düğün ve Organizasyon",
     ["düğün", "dugun", "nikah", "organizasyon", "davet evi", "kır düğün", "kır düğünü", "plaza", "garden"]),
    ("Gezilecek yerler", "Eğlence ve Sanat",
     ["eğlence", "=oyun", "game center", "sinema", "tiyatro",
      "sanat galeri", "sanat merkezi", "kültür merkezi"]),
    ("Gezilecek yerler", "Gezi ve doğa",
     ["turistik", "antik", "müze", "seyir", "kamp", "millet bahçesi",
      "tarihi", "=kale", "=kalesi", "park", "şelale", "mağara", "ören",
      "plaj", "piknik", "mesire", "hamam", "tarihi çarşı", "bedesten",
      "kapalı çarşı", "kilise", "sinagog", "kervansaray", "mozaik",
      "anıt", "=han", "=hanı", "tapınağı", "tapınak", "su kenarı", "bügeti"]),
    ("Alışveriş", "Market, Fırın, Kasap",
     ["fıstık", "fırın", "unlu", "ekmek", "market", "migros", "carrefour",
      "=avm", "alışveriş merkezi", "gross", "=bim", "=şok", "=a101", "a-101", "a.101",
      "kasap", "manav", "kuruyemiş", "baharat", "gıda", "süpermarket", "toptan", "bakkal"]),
    ("Alışveriş", "Giyim, Teknoloji, Mağaza",
     ["giyim", "ayakkabı", "teknoloji", "elektronik", "telefon mağaza", "=gsm",
      "bilgisayar", "mağaza", "boyner", "lc waikiki", "defacto", "fulla", "outlet",
      "teknosa", "vatan bilgisayar", "kuyumc", "pırlanta", "döviz", "kozmetik", "kırtasiye", "kirtasiye",
      "kitap", "kitab", "oyuncak", "gelinlik", "çeyiz", "dükkan"]),
]

ANA = {
    "Kebap & Et": "Yemek", "Restoran": "Yemek", "Hızlı Atıştırmalık": "Yemek",
    "Tatlı & Pastane": "Yemek", "Kafe & Kahvaltı": "Yemek", "Gezilecek yerler": "Gezilecek yerler",
    "Alışveriş": "Alışveriş", "Diğer": "Diğer",
}
BOLUMLER = list(ANA.keys())
YEMEK_BOLUMLER = BOLUMLER[:5]
ANA_SIRA = ["Yemek", "Gezilecek yerler", "Alışveriş", "Diğer"]

KURALLAR = [
    (b, g, [("=" + fold(k[1:]) if k.startswith("=") else fold(k)) for k in kw])
    for b, g, kw in _HAM_KURALLAR
]

ALT_SIRA = {
    "Yemek": ["Kebap & Et", "Restoran", "Hızlı Atıştırmalık", "Tatlı & Pastane", "Kafe & Kahvaltı"],
    "Gezilecek yerler": ["Gezi ve doğa", "Camiler", "Eğlence ve Sanat"],
    "Alışveriş": ["Market, Fırın, Kasap", "Giyim, Teknoloji, Mağaza"],
    "Diğer": [
        "Sağlık ve Bakım", "Ulaşım ve Araç", "Konaklama", "Banka ve ATM",
        "Kargo ve Posta", "Düğün ve Organizasyon", "Çiçekçi", "Evcil Hayvan", "Diğer hizmetler",
    ],
}

VARSAYILAN_ESIKLER = {
    k: {"puan": 0.0, "oy": 0, "puansiz": True}
    for k in [
        "Kebap & Et", "Restoran", "Hızlı Atıştırmalık", "Tatlı & Pastane", "Kafe & Kahvaltı",
        "Gezilecek yerler", "Eğlence ve Sanat", "Camiler", "Konaklama", "Market, Fırın, Kasap",
        "Giyim, Teknoloji, Mağaza", "Sağlık ve Bakım", "Düğün ve Organizasyon", "Çiçekçi",
        "Ulaşım ve Araç", "Banka ve ATM", "Kargo ve Posta", "Evcil Hayvan", "Diğer hizmetler",
    ]
}
config.KATEGORI_ESIKLERI = {k: dict(v) for k, v in VARSAYILAN_ESIKLER.items()}


def _esik_cozumle(veri, varsayilan_puan, varsayilan_oy, varsayilan_puansiz=False):
    if not isinstance(veri, dict):
        return float(varsayilan_puan), int(varsayilan_oy), bool(varsayilan_puansiz)
    try:
        puan = float(veri.get("puan", varsayilan_puan))
    except (TypeError, ValueError):
        puan = float(varsayilan_puan)
    try:
        oy = int(veri.get("oy", varsayilan_oy))
    except (TypeError, ValueError):
        oy = int(varsayilan_oy)
    puansiz = bool(veri.get("puansiz", varsayilan_puansiz))
    return puan, oy, puansiz


def esikleri_yukle(ayar=None):
    taban = {k: dict(v) for k, v in VARSAYILAN_ESIKLER.items()}
    aday = (ayar or {}).get("kategori_esikleri") if isinstance(ayar, dict) else None
    if isinstance(aday, dict):
        for grup, deger in aday.items():
            vp, vo, vz = _esik_cozumle(taban.get(grup), config.MIN_PUAN, config.MIN_OY, False)
            p, o, z = _esik_cozumle(deger, vp, vo, vz)
            taban[str(grup)] = {"puan": p, "oy": o, "puansiz": z}
    config.KATEGORI_ESIKLERI = taban
    return config.KATEGORI_ESIKLERI


def esik_al(grup, varsayilan_puan, varsayilan_oy, esikler=None):
    tablo = esikler if isinstance(esikler, dict) else config.KATEGORI_ESIKLERI
    kayit = tablo.get(grup) if isinstance(tablo, dict) else None
    return _esik_cozumle(kayit, varsayilan_puan, varsayilan_oy, False)


def _esik_grubu(kayit):
    bolum = kayit.get("Bölüm", "")
    ana = ANA.get(bolum, "Diğer")
    return bolum if ana == "Yemek" else (kayit.get("Grup") or bolum)


def _grup_sira(kayit):
    bolum = kayit.get("Bölüm", "")
    ana = ANA.get(bolum, "Diğer")
    alt = bolum if ana == "Yemek" else (kayit.get("Grup") or bolum)
    try:
        i_ana = ANA_SIRA.index(ana)
    except ValueError:
        i_ana = len(ANA_SIRA)
    alt_liste = ALT_SIRA.get(ana, [])
    try:
        i_alt = alt_liste.index(alt)
    except ValueError:
        i_alt = len(alt_liste)
    return i_ana, i_alt, fold(kayit.get("Yer", ""))


def esik_uygula(kayitlar, varsayilan_puan, varsayilan_oy, esikler=None):
    tablo = esikler if isinstance(esikler, dict) else config.KATEGORI_ESIKLERI
    sonuc = []
    for r in kayitlar:
        grup = _esik_grubu(r)
        min_p, min_o, puansiz_izin = esik_al(grup, varsayilan_puan, varsayilan_oy, tablo)
        puansiz = bool(r.get("_puansiz"))
        if puansiz and not puansiz_izin:
            continue
        if not puansiz:
            try:
                puan = float(r.get("Puan", 0) or 0)
            except (TypeError, ValueError):
                puan = 0.0
            try:
                oy = int(r.get("Yorum Sayısı", 0) or 0)
            except (TypeError, ValueError):
                oy = 0
            if puan < min_p or oy < min_o:
                continue
        sonuc.append(r)

    def _sirala(r):
        puansiz = 1 if r.get("_puansiz") else 0
        try:
            puan = float(r.get("Puan", 0) or 0)
        except (TypeError, ValueError):
            puan = 0.0
        try:
            oy = int(r.get("Yorum Sayısı", 0) or 0)
        except (TypeError, ValueError):
            oy = 0
        return (_grup_sira(r), puansiz, -puan, -oy, -float(r.get("Güvenilir Skor", 0) or 0))

    return sorted(sonuc, key=_sirala)


def siniflandir(ad, tur, fiyat):
    if GURULTU.search(fold(tur or "")):
        tur = ""
    m = fold(ad + " " + tur)
    kelimeler = set(re.findall(r"[a-z0-9]+", m))
    for bolum, grup, kws in KURALLAR:
        if grup == "Konaklama":
            # Do not let a hotel-like substring override the remaining rules
            # for non-lodging facilities. Turkish possessive forms still count.
            if excluded_lodging(m):
                continue
            if re.search(r"\b(?:otel(?:i|leri)?|hotel(?:s)?|konaklama|"
                         r"pansiyon(?:u|lari)?|apart(?:i|otel)?|hostel|"
                         r"konukevi|konuk evi|ogretmenevi|ogretmen evi)\b", m):
                return bolum, grup
            continue
        for k in kws:
            if k.startswith("="):
                if k[1:] in kelimeler:
                    return bolum, grup
            else:
                if k in m:
                    return bolum, grup
    if fiyat:
        return "Restoran", "Restoran"
    return "Diğer", "Diğer hizmetler"


# ---------- Yemek alt kategorileri & mekan tekilleştirme ----------
YEMEK_ALT_SIRA = [
    "Döner & Kebap", "Çiğ Köfte", "Pide & Lahmacun", "Fast food & Burger & Pizza",
    "Türk & Aile Restoranı", "Balık & Deniz Ürünleri", "Kafe & Kahve", "Kahvaltı", "Fırın & Tatlı", "Kasap",
]
_YEMEK_ALT_KURAL = [
    ("Kasap", ["kasap", "sarkuteri", "kasab"]),
    ("Çiğ Köfte", ["cig kofte", "cigkofte"]),
    ("Pide & Lahmacun", ["pide", "lahmacun"]),
    ("Döner & Kebap", ["doner", "kebap", "kebab", "durum", "et lokanta", "et restoran", "et yemek",
                       "ciger", "kofte", "mangal", "et ve tavuk", "kokorec", "sakatat", "mumbar", "sirdan"]),
    ("Kahvaltı", ["kahvalti", "serpme", "brunch"]),
    ("Fast food & Burger & Pizza", ["fast food", "fastfood", "pizza", "burger", "hoagie", "tost", "sandvic", "cajun"]),
    ("Fırın & Tatlı", ["firin", "pastane", "tatli", "baklava", "kunefe", "dondurma", "pasta", "kadayif",
                       "simit", "borek", "gozleme", "katmer", "sikma", "waffle", "puding", "tatlici"]),
    ("Kafe & Kahve", ["kafe", "cafe", "kahve", "kiraathane", "coffee", "starbucks"]),
]

BALIK_ALT = "Balık & Deniz Ürünleri"
_BALIK_TUR = ("balik restoran", "deniz mahsul", "deniz urun", "kabuklu deniz")
_BALIK_AD = re.compile(
    r"\bbalikci|alabalik|\bbalik\s+(?:lokanta|restoran|restaurant|evi|ekmek|sofra|tava|izgara|"
    r"pisirici|meyhane|dunya|cesme|pazari|mutfak)|\bbalik\s*&|deniz\s*urun|deniz\s*mahsul"
)
_BALIK_TUR_ISARET = ("restor", "lokanta", "balik", "deniz", "meyhane", "kebap", "izgara", "yemek")

_KIMLIK_RE = re.compile(r"(?:!1s(0x[0-9a-f]+:0x[0-9a-f]+)|!19s(ChIJ[\w-]+))(?=!|/|$)")
_YEMEK_DISI_TUR = re.compile(
    r"evcil hayvan|ayna dukkan|mutfak ekipman|ekipmanlari|produksiyon|isletme yonetimi|"
    r"danisman|egitim merkezi|parti planlay|organizasyon|toptanci"
)

POPULER_KATEGORILER = [
    "Döner & Kebap", "Çiğ Köfte", "Pide & Lahmacun", "Türk & Aile Restoranı",
    "Balık & Deniz Ürünleri", "Kahvaltı", "Fırın & Tatlı", "Kafe & Kahve", "Fast food & Burger & Pizza",
]
POPULER_KISA = {
    "Döner & Kebap": "🥙 Kebap", "Çiğ Köfte": "🌯 Çiğ köfte", "Pide & Lahmacun": "🍕 Pide",
    "Türk & Aile Restoranı": "🍲 Restoran", "Balık & Deniz Ürünleri": "🐟 Balık", "Kahvaltı": "🍳 Kahvaltı",
    "Fırın & Tatlı": "🍯 Tatlı", "Kafe & Kahve": "☕ Kafe", "Fast food & Burger & Pizza": "🍔 Fast food",
}
POPULER_MIN_PUAN = 4.0
_LEZZET = [
    ("beyran", "Beyran"), ("paca", "Paça"), ("katmer", "Katmer"), ("kusleme", "Küşleme"), ("ciger", "Ciğer"),
    ("kunefe", "Künefe"), ("baklava", "Baklava"), ("lahmacun", "Lahmacun"), ("kelle", "Kelle"),
    ("iskembe", "İşkembe"), ("corba", "Çorba"), ("durum", "Dürüm"), ("simit", "Simit"), ("borek", "Börek"),
    ("yuvalama", "Yuvalama"), ("ali nazik", "Ali Nazik"), ("kaburga", "Kaburga"), ("tantuni", "Tantuni"),
    ("ic kofte", "İçli köfte"), ("sikma", "Sıkma"), ("manti", "Mantı"), ("pide", "Pide"), ("kahvalti", "Kahvaltı"),
    ("kokorec", "Kokoreç"),
]


def balik_mi(ad, tur):
    t = fold(tur or "")
    if any(k in t for k in _BALIK_TUR):
        return True
    return bool(_BALIK_AD.search(fold(ad or ""))) and (not t or any(k in t for k in _BALIK_TUR_ISARET))


def yemek_alt(r):
    bolum = r.get("Bölüm", "")
    if not (ANA.get(bolum) == "Yemek" or bolum == "Alışveriş"):
        return None
    if ANA.get(bolum) == "Yemek" and balik_mi(r.get("Yer", ""), r.get("Tür", "")):
        return BALIK_ALT
    m = fold(f"{r.get('Yer', '')} {r.get('Tür', '') or ''}")
    for alt, kws in _YEMEK_ALT_KURAL:
        if any(k in m for k in kws):
            return alt
    return "Türk & Aile Restoranı" if ANA.get(bolum) == "Yemek" else None


def _yer_kimligi(link):
    """A reported Maps token is a source hint, never independent verification."""
    try:
        parts = urlsplit(link or "")
    except ValueError:
        return None
    if (parts.scheme != "https" or parts.netloc.lower() not in
            {"www.google.com", "google.com", "maps.google.com", "www.google.com.tr"}
            or not parts.path.startswith("/maps/place/")):
        return None
    tokens = {a or b for a, b in _KIMLIK_RE.findall(parts.path)}
    return next(iter(tokens)) if len(tokens) == 1 else None


def harita_linki(link):
    # Only discard presentation parameters. Query-only links may carry the ID.
    if not _yer_kimligi(link):
        return link
    parts = urlsplit(link)
    query = [(k, v) for k, v in parse_qsl(parts.query, keep_blank_values=True)
             if k not in {"hl", "entry", "g_ep", "authuser"}]
    return urlunsplit(parts._replace(query=urlencode(query)))


def kayit_anahtari(r):
    link = r.get("Harita Linki")
    if not link:
        return None
    point = (r.get("Enlem"), r.get("Boylam"))
    neighborhood = r.get("Mahalle") if None in point else None
    return (harita_linki(link), fold(r.get("Yer") or ""), r.get("İl") or "", r.get("İlçe"),
            r.get("Tür"), point, neighborhood, r.get("Adres") or "", r.get("Bölüm"), r.get("Grup"))


def _tekrarsiz(kayitlar, yorum_anahtari, link_anahtari):
    """Yalnız aynı kaynaktaki uyumlu tekrarları tekilleştirir, sırayı korur."""
    konum, cikti = {}, []
    for r in kayitlar:
        link = r.get(link_anahtari, "")
        if link_anahtari == "Harita Linki":
            k = kayit_anahtari(r)
        elif _yer_kimligi(link):
            k = (harita_linki(link), r.get("c"), r.get("t"), r.get("e"), r.get("b"))
        else:
            k = None
        if k is None:
            cikti.append(r)
        elif k not in konum:
            konum[k] = len(cikti)
            cikti.append(r)
        elif (r.get(yorum_anahtari) or 0) > (cikti[konum[k]].get(yorum_anahtari) or 0):
            cikti[konum[k]] = r
    return cikti


def yemek_disi_mi(tur):
    """Google türü yemek dışı bir işletmeyi gösteriyorsa True (Kahve/Şarküteri/Mangal mağazası ELENMEZ)."""
    return bool(_YEMEK_DISI_TUR.search(fold(tur or "")))
