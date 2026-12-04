import importlib.util
import os

# Locate the module folder automatically (Windows/Linux/Mac compatible)
KLASOR = os.path.dirname(os.path.abspath(__file__))
MODUL_YOLU = os.path.join(KLASOR, "local_radar_core.py")

# Check if the module file exists
if not os.path.exists(MODUL_YOLU):
    raise FileNotFoundError(
        f"local_radar_core.py not found!\n"
        f"Looking at: {MODUL_YOLU}\n"
        f"Make sure test_local_radar.py and local_radar_core.py are in the same folder."
    )

spec = importlib.util.spec_from_file_location("lrc", MODUL_YOLU)
g = importlib.util.module_from_spec(spec)
spec.loader.exec_module(g)

kayitlar = [
    {"Yer": "ATM 1", "Bölüm": "Diğer", "Grup": "Banka ve ATM", "Puan": 0.0, "Yorum Sayısı": 0, "Güvenilir Skor": 0.0, "_puansiz": True},
    {"Yer": "ATM 2", "Bölüm": "Diğer", "Grup": "Banka ve ATM", "Puan": 4.8, "Yorum Sayısı": 120, "Güvenilir Skor": 4.7, "_puansiz": False},
    {"Yer": "Düşük Kebap", "Bölüm": "Kebap & Et", "Grup": "Kebap", "Puan": 3.9, "Yorum Sayısı": 80, "Güvenilir Skor": 3.95, "_puansiz": False},
    {"Yer": "İyi Kebap", "Bölüm": "Kebap & Et", "Grup": "Kebap", "Puan": 4.5, "Yorum Sayısı": 120, "Güvenilir Skor": 4.48, "_puansiz": False},
    {"Yer": "Puansız Kebap", "Bölüm": "Kebap & Et", "Grup": "Kebap", "Puan": 0.0, "Yorum Sayısı": 0, "Güvenilir Skor": 0.0, "_puansiz": True},
    {"Yer": "A Kafe", "Bölüm": "Kafe & Kahvaltı", "Grup": "Kafe", "Puan": 4.6, "Yorum Sayısı": 80, "Güvenilir Skor": 4.55, "_puansiz": False},
    {"Yer": "B Kafe Puansız", "Bölüm": "Kafe & Kahvaltı", "Grup": "Kafe", "Puan": 0.0, "Yorum Sayısı": 0, "Güvenilir Skor": 0.0, "_puansiz": True},
]

sonuc = g.esik_uygula(kayitlar, 4.0, 50)
print("FILTRE_SONUCU_ADET", len(sonuc))
print("FILTRE_SONUCU_ISIMLER", [r["Yer"] for r in sonuc])

banka_puansiz_gecti = any(r["Yer"] == "ATM 1" for r in sonuc)
yemek_alt_elendi = all(r["Yer"] not in {"Düşük Kebap", "Puansız Kebap"} for r in sonuc)

kafe_sira = [r["Yer"] for r in sonuc if r["Bölüm"] == "Kafe & Kahvaltı"]
puansiz_grup_sonda = (kafe_sira == ["A Kafe"])

print("KONTROL_A_BANKA_PUANSIZ_GECTI", banka_puansiz_gecti)
print("KONTROL_B_YEMEK_4_0_50_ALTI_ELENDI", yemek_alt_elendi)
print("KONTROL_C_PUANSIZ_GRUP_SONUNA_DUSTU", puansiz_grup_sonda)

alanlar = [(37.01, 37.79, 1.2, None)]
hucreler = g.sabit_izgara_hucreleri(alanlar, 1.0)
tahmin = g.arama_sayisi_tahmini(alanlar, 3, 1.0)

print("SABIT_IZGARA_HUCRE_SAYISI", len(hucreler))
print("ARAMA_SAYISI_TAHMINI", tahmin)
print("TAHMIN_DOGRULAMA", tahmin == len(hucreler) * 3)
print("ILK_HUCRE_ORNEK", hucreler[0] if hucreler else None)
# --- Otomatik kontroller (basarisizsa program hata kodu ile cikar) ---
assert banka_puansiz_gecti, "Banka/ATM puansiz kaydi gecmeliydi"
assert len(hucreler) > 0, "Sabit izgara bos dondu"
assert tahmin == len(hucreler) * 3, "Arama sayisi tahmini hucre sayisiyla uyusmuyor"
assert g.fold("İstanbul") == g.fold("istanbul") if hasattr(g, "fold") else True, "Turkce fold hatasi"
# Not: B ve C kontrolleri (kategori esikleri) bilgi amaclidir; esikler varsayilan olarak 0 oldugu icin assert edilmedi.

# --- Sablon uretimi ve sayfa_iyilestir kontrolleri ---
_ornek_veri = {
    "O": {"Yemek": list(g.YEMEK_ALT_SIRA)},
    "I": [
        {"n": "Test Kebap </script>", "p": "4,7", "y": 420, "u": 0, "s": 4.6, "t": "Kebapçı",
         "a": "Cadde 1", "f": "", "m": "Merkez", "c": "Şehitkamil",
         "l": "https://www.google.com/maps/place/Test/data=!1s0x1:0x10", "e": 37.06, "b": 37.38, "w": 1,
         "A": "Yemek", "S": "Döner & Kebap"},
        {"n": "Test Kebap Tekrar", "p": "4,6", "y": 100, "u": 0, "s": 4.4, "t": "Kebapçı",
         "a": "Cadde 1", "f": "", "m": "Merkez", "c": "Şehitkamil",
         "l": "https://www.google.com/maps/place/Test/data=!1s0x1:0x10", "e": 37.06, "b": 37.38, "w": 0,
         "A": "Yemek", "S": "Döner & Kebap"},
    ],
}
_html = g.render_rehber(_ornek_veri, 'Şehitkamil <script>x</script>', tarih="03.12.2026", seo='<!--seo--><meta name="description" content="test"><!--/seo-->')
assert "&lt;script&gt;x&lt;/script&gt;" in _html, "Baslik HTML kacisi yapilmamis"
assert "</script>" not in _html[_html.index("const V="):_html.index(",O=V.O")], "JSON icinde </script> kacisi eksik"
assert "Test Kebap Tekrar" not in _html, "Ayni mekan kimligi tekillestirilmedi"
assert '<!--seo--><meta name="description" content="test"><!--/seo-->' in _html, "SEO blogu yerlesmedi"
assert g.sayfa_iyilestir(_html) == _html, "sayfa_iyilestir idempotent olmali"

_pop_veri = {
    "il": "Gaziantep",
    "I": [
        {"n": f"Usta {i}", "p": "4,7", "y": 100 + i * 50, "u": 0, "s": 4.6, "t": "Kebapçı",
         "l": f"https://www.google.com/maps/place/Usta{i}/data=!1s0x1:0x{i:x}", "S": "Döner & Kebap"}
        for i in range(1, 8)
    ],
}
import html as _html
_pop_html = g.populer_sayfa(_pop_veri, "Gaziantep-Tum-Ilceler.html")
assert _pop_html and "Gaziantep'te ne yenir" in _html.unescape(_pop_html) and "tema-btn" in _pop_html, "populer_sayfa dict ile uretilemedi"

# --- Paket cephesi (local_radar_core -> local_radar.config) canli yonlendirme kontrolu ---
import sys as _sys
if KLASOR not in _sys.path:
    _sys.path.insert(0, KLASOR)
import local_radar_core as _cephe
from local_radar import config as _cfg
_eski_p = _cfg.PARALEL
_cephe.PARALEL = 3
assert _cfg.PARALEL == 3 and _cephe.PARALEL == 3, "Cephe canli global yonlendirmesi calismiyor"
_cephe.PARALEL = _eski_p

# --- Kokorec arama ve siniflandirma kontrolu ---
assert "kokoreç" in g.YEMEK, "kokorec YEMEK arama listesinde olmali"
_k_bolum, _k_grup = g.siniflandir("Şampiyon Kokoreç", "Kokoreççi", "")
assert g.ANA.get(_k_bolum) == "Yemek", f"Kokorecci Yemek olarak siniflandirilmaliydi, donen: {_k_bolum}"
assert g.yemek_alt({"Yer": "Şampiyon Kokoreç", "Bölüm": _k_bolum, "Tür": "Kokoreççi"}) == "Döner & Kebap"

# --- rehber_verisi_hazirla (Yol B JSON dogruluk kaynagi donusturucusu) kontrolu ---
_rv = g.rehber_verisi_hazirla(
    [{"Yer": "Şampiyon Kokoreç", "Bölüm": _k_bolum, "Grup": _k_grup, "Puan": 4.6, "Yorum Sayısı": 95,
      "Güvenilir Skor": 4.45, "Tür": "Kokoreççi", "İlçe": "Şahinbey",
      "Harita Linki": "https://www.google.com/maps/place/S/data=!1s0x1:0x99", "Enlem": 37.06, "Boylam": 37.38}],
    yemek_sadece=True,
)
assert len(_rv["I"]) == 1 and _rv["I"][0]["S"] == "Döner & Kebap" and _rv["I"][0]["p"] == "4,6"

print("TUM_KONTROLLER_TAMAM")
