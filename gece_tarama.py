"""
Local Radar - Gece Taraması (sıralı ilçe kuyruğu)

local_radar_core.py ile AYNI klasöre koy, çift tıklayıp çalıştır.
- gece_ilceler.txt içindeki ilçeleri sırayla tarar (her biri ayrı HTML).
- Her ilçe bitince verileri ayarlar.json içindeki site deposuna yükler.
- Kategori / puan / yorum ayarlarını Local Radar penceresinde en son
  kullandığın ayarlardan (settings.json) alır.
- Biten ilçeler gece_durum.json'a yazılır; tekrar çalıştırınca atlanır.
  Bir ilçeyi yeniden taratmak istersen adını gece_durum.json içinden sil.
- Her şey gece_log.txt dosyasına yazılır.
"""
import os, sys, re, json, time, shutil, subprocess, traceback, datetime
from copy import deepcopy
from contextlib import contextmanager
from functools import lru_cache
from pathlib import Path
import urllib.request, urllib.parse, urllib.error

from yayin_hedefi import ayarlari_tasi, depo_yolunu_bul, dogrula

KLASOR = os.path.dirname(os.path.abspath(__file__))
os.chdir(KLASOR)
sys.path.insert(0, KLASOR)

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

import local_radar_core as g
from local_radar import scan_output, scan_state

# ======================= AYARLAR =======================
ILCE_DOSYASI = "gece_ilceler.txt"
DURUM_DOSYASI = "gece_durum.json"
LOG_DOSYASI = "gece_log.txt"
VARSAYILAN_IL = "İstanbul"          # listede "İl/İlçe" yazılmamışsa kullanılır
BITIS_SAATI = None                   # None = sınırsız çalışır. Sabah durması için saat yaz (ör. 8)
EKRANDA_GOSTER = True                # tarayıcı penceresi açık çalışsın (Google engelini azaltır)
MIN_YARICAP_KM = 2.0                 # çok küçük ilçelerde en az bu yarıçap
PARALEL_SAYISI = 1                   # Aynı anda kaç tarayıcı penceresi çalışsın (1 = tek pencere, 2 = iki kat hızlı, 3 = daha riskli)
GERCEK_ILCE_ATA = True               # il rehberlerinde ilçeyi koordinattan bul (ayarlar.json: gercek_ilce_ata)
TEKRAR_ONLEME_GUN = 60               # Bu kadar gün içinde taranmış arama karelerini tekrar arama (0 = kapalı)
ENGEL_BEKLEME_DAKIKA = [30, 60]      # Google engellerse bu kadar bekleyip devam eder
GITHUB_DEPO = ""                                           # sitenin deposu; ayarlar.json içinden gelir
DEPO_KLASORU = os.path.join(KLASOR, "LocalRadar")          # bilgisayarda indirileceği klasör
DEPO_ALT_KLASOR = "rehberler"                              # HTML'lerin duracağı klasör (depo içinde)
# =======================================================

ISTANBUL = ["Adalar", "Arnavutköy", "Ataşehir", "Avcılar", "Bağcılar", "Bahçelievler", "Bakırköy",
            "Başakşehir", "Bayrampaşa", "Beşiktaş", "Beykoz", "Beylikdüzü", "Beyoğlu", "Büyükçekmece",
            "Çatalca", "Çekmeköy", "Esenler", "Esenyurt", "Eyüpsultan", "Fatih", "Gaziosmanpaşa",
            "Güngören", "Kadıköy", "Kağıthane", "Kartal", "Küçükçekmece", "Maltepe", "Pendik",
            "Sancaktepe", "Sarıyer", "Silivri", "Sultanbeyli", "Sultangazi", "Şile", "Şişli", "Tuzla",
            "Ümraniye", "Üsküdar", "Zeytinburnu"]


HEPSI_SONUNDA_YENILE = False   # kuyruk bitince "HEPSİ" dosyaları (local_radar_all.*) bir kere yenilenir


@contextmanager
def hepsi_ertele_kur():
    """Gece, havuzu her ilçede kaydet. HEPSİ çıktısını yalnız kuyruk sonunda hazırla."""
    enabled = g.HEPSI_URET
    g.HEPSI_URET = False
    try:
        yield enabled
    finally:
        g.HEPSI_URET = enabled


def log(m):
    satir =f"[{datetime.datetime.now():%d.%m %H:%M:%S}] {m}"
    try:
        print(satir, flush=True)
    except Exception:
        pass
    try:
        with open(LOG_DOSYASI, "a", encoding="utf-8") as f:
            f.write(satir + "\n")
    except Exception:
        pass


# ---------- Telegram bildirimi ----------
TELEGRAM_DOSYASI = "telegram_ayar.json"          # {"token": "...", "chat_id": "..."}  (aynı klasörde)
GA_KODU = ""        # Google Analytics ölçüm kimliği (ayarlar.json'dan)
SITE_ADRESI = ""    # sitenin adresi (ayarlar.json'dan)


# ---------- Kişisel ayarlar (ayarlar.json) ----------
# Bu dosya sana özeldir, GitHub'a yüklenmez. Yoksa şablondan oluşturulur.
AYAR_DOSYASI = "ayarlar.json"
_AYAR_VARSAYILAN = {
    "github_depo": "",            # örn. https://github.com/KULLANICI/DEPO.git
    "depo_klasoru": "",            # mevcut yayın deposunun mutlak/Local Radar’a göre göreli yolu
    "depo_alt_klasor": "rehberler",
    "site_adresi": "",            # örn. https://KULLANICI.github.io/DEPO
    "ga_kodu": "",                # Google Analytics ölçüm kimliği (boşsa eklenmez)
    "varsayilan_il": "İstanbul",
    "bitis_saati": None,
    "ekranda_goster": True,
    "paralel_sayisi": 1,
    "gercek_ilce_ata": True,       # il rehberlerinde mekanın ilçesini koordinattan bul (shapely gerekir)
    "tekrar_onleme_gun": 60,      # 0 yaparsan daha önce taranmış kareler de yeniden taranır
}


def _yemek_atlasina_gecir(ayarlar):
    """Eski cisey yayın hedeflerini taşır; kişisel ayarların geri kalanı korunur."""
    yeni = ayarlari_tasi(ayarlar)
    if yeni == ayarlar:
        return ayarlar
    gecici = AYAR_DOSYASI + ".tmp"
    try:
        with open(gecici, "w", encoding="utf-8") as f:
            json.dump(yeni, f, ensure_ascii=False, indent=2)
        os.replace(gecici, AYAR_DOSYASI)
    except OSError as hata:
        raise RuntimeError(f"Yemek Atlası ayarları kaydedilemedi: {hata}") from hata
    print("Yayın hedefi Yemek Atlası olarak güncellendi: cisey/yemek")
    return yeni


def _ayarlari_yukle():
    global GITHUB_DEPO, DEPO_ALT_KLASOR, SITE_ADRESI, GA_KODU, VARSAYILAN_IL
    global BITIS_SAATI, EKRANDA_GOSTER, PARALEL_SAYISI, DEPO_KLASORU, TEKRAR_ONLEME_GUN, GERCEK_ILCE_ATA
    if not os.path.exists(AYAR_DOSYASI):
        try:
            with open(AYAR_DOSYASI, "w", encoding="utf-8") as f:
                json.dump(_AYAR_VARSAYILAN, f, ensure_ascii=False, indent=2)
            print(f"{AYAR_DOSYASI} bulunamadı, boş şablon oluşturuldu. GitHub/site bilgilerini oraya yaz.")
        except Exception:
            pass
        d = {}
    else:
        try:
            d = json.load(open(AYAR_DOSYASI, encoding="utf-8"))
        except Exception as e:
            print(f"{AYAR_DOSYASI} okunamadı ({e}); varsayılanlar kullanılıyor.")
            d = {}
    d = _yemek_atlasina_gecir(d)
    GITHUB_DEPO = d.get("github_depo", GITHUB_DEPO) or ""
    DEPO_ALT_KLASOR = d.get("depo_alt_klasor", DEPO_ALT_KLASOR)
    SITE_ADRESI = (d.get("site_adresi", SITE_ADRESI) or "").rstrip("/")
    GA_KODU = d.get("ga_kodu", GA_KODU) or ""
    VARSAYILAN_IL = d.get("varsayilan_il", VARSAYILAN_IL)
    BITIS_SAATI = d.get("bitis_saati", BITIS_SAATI)
    EKRANDA_GOSTER = d.get("ekranda_goster", EKRANDA_GOSTER)
    PARALEL_SAYISI = d.get("paralel_sayisi", PARALEL_SAYISI)
    TEKRAR_ONLEME_GUN = d.get("tekrar_onleme_gun", TEKRAR_ONLEME_GUN)
    GERCEK_ILCE_ATA = bool(d.get("gercek_ilce_ata", True))
    DEPO_KLASORU = depo_yolunu_bul(KLASOR, d)


_ayarlari_yukle()
ADETLER = {}                                      # slug -> bulunan yer sayısı (mesaj için)
_SESSIZ = {"acik": False}                         # True iken Telegram mesajı gönderilmez


def telegram(mesaj, sessiz_hata=True):
    """Telegram'a mesaj atar. Ayar dosyası yoksa ya da internet yoksa programı asla durdurmaz."""
    if _SESSIZ["acik"]:
        return False
    try:
        ayar = json.load(open(TELEGRAM_DOSYASI, encoding="utf-8"))
        token, chat_id = str(ayar["token"]).strip(), str(ayar["chat_id"]).strip()
    except Exception:
        return False
    try:
        veri = urllib.parse.urlencode({"chat_id": chat_id, "text": mesaj,
                                       "disable_web_page_preview": "true"}).encode()
        with urllib.request.urlopen(
                urllib.request.Request(f"https://api.telegram.org/bot{token}/sendMessage", data=veri),
                timeout=20) as r:
            return r.status == 200
    except Exception as e:
        if not sessiz_hata:
            print("Telegram hatası:", e)
        return False


def telegram_chat_id_bul():
    """Dosyadaki token ile bota gelen mesajlara bakar, senin chat_id'ni bulup dosyaya yazar."""
    try:
        ayar = json.load(open(TELEGRAM_DOSYASI, encoding="utf-8"))
        token = str(ayar["token"]).strip()
    except Exception:
        print(f"{TELEGRAM_DOSYASI} okunamadı. Dosyada \"token\" satırı dolu olmalı.")
        return
    try:
        with urllib.request.urlopen(f"https://api.telegram.org/bot{token}/getUpdates", timeout=20) as r:
            veri = json.load(r)
    except urllib.error.HTTPError as e:
        if e.code in (401, 404):
            print("Token yanlış görünüyor. BotFather'dan token'ı yeniden kopyala (tamamını, iki nokta dahil).")
        else:
            print("Telegram hatası:", e)
        return
    except Exception as e:
        print("Telegram'a ulaşılamadı:", e)
        return
    idler = []
    for u in veri.get("result", []):
        m = u.get("message") or u.get("edited_message") or u.get("my_chat_member") or {}
        c = m.get("chat") or {}
        if c.get("type") == "private" and c.get("id"):
            idler.append(str(c["id"]))
    if not idler:
        print("Bota hiç mesaj gelmemiş görünüyor. Telegram'da botunu aç, Başlat'a bas, 'merhaba' yaz, sonra tekrar dene.")
        return
    ayar["chat_id"] = idler[-1]
    with open(TELEGRAM_DOSYASI, "w", encoding="utf-8") as f:
        json.dump(ayar, f, ensure_ascii=False)
    print(f"Chat numaran bulundu ve {TELEGRAM_DOSYASI} dosyasına yazıldı: {idler[-1]}\n")
    telegram_testi()


def telegram_testi():
    if not os.path.exists(TELEGRAM_DOSYASI):
        print(f"{TELEGRAM_DOSYASI} bulunamadı. Aynı klasörde bu adla bir dosya olmalı.")
        return
    ok = telegram("✅ Local Radar gece taraması: Telegram bağlantısı çalışıyor.", sessiz_hata=False)
    print("Mesaj gönderildi, Telegram'ı kontrol et." if ok else
          "Mesaj gitmedi. Token ve chat_id doğru mu, bota Telegram'da /start yazdın mı?")


# ---------- durum ----------
class _GeceDurumu(dict):
    revision = None


def _is_digest(value):
    return isinstance(value, str) and re.fullmatch("[a-f0-9]{64}", value)


def _valid_approval(value):
    return (isinstance(value, dict) and isinstance(value.get("key"), str)
            and _is_digest(value.get("settings")) and _is_digest(value.get("receipt"))
            and isinstance(value.get("held", []), list) and all(map(_is_digest, value.get("held", []))))


@scan_state.scan_lock()
def durum_oku():
    try:
        d = scan_state.read_json(DURUM_DOSYASI)
    except FileNotFoundError:
        return _GeceDurumu(bitenler=[], yuklenmemis={}, tarama_ayarlari={})
    except (OSError, ValueError, RecursionError) as exc:
        raise RuntimeError("Gece durumu okunamadı. Dosya korunuyor.") from exc
    if (not isinstance(d, dict) or not isinstance(d.get("bitenler"), list)
            or not all(isinstance(k, str) and k for k in d["bitenler"])
            or not isinstance(d.get("yuklenmemis"), dict)
            or not all(isinstance(v, str) and v for v in d["yuklenmemis"].values())
            or not isinstance(d.get("tarama_onaylari", {}), dict)
            or not all(map(_valid_approval, d.get("tarama_onaylari", {}).values()))
            or not isinstance(d.get("birlesik_onaylari", {}), dict)
            or not all(map(_is_digest, d.get("birlesik_onaylari", {}).values()))
            or not isinstance(d.get("birlesik_bekleyen", {}), dict)
            or not all(isinstance(v, str) and v for v in d.get("birlesik_bekleyen", {}).values())
            or not isinstance(d.get("tarama_ayarlari", {}), dict)
            or not all(map(_is_digest, d.get("tarama_ayarlari", {}).values()))):
        raise RuntimeError("Gece durumu geçersiz. Dosya korunuyor.")
    result = _GeceDurumu(d)
    result.revision = scan_state.plan_digest(d)
    result.setdefault("tarama_ayarlari", {})
    return result


@scan_state.scan_lock()
def durum_yaz(d):
    if getattr(d, "revision", None) != durum_oku().revision:
        raise RuntimeError("Gece durumu değişti. Güncel dosyayı yeniden yükleyin.")
    g._atomik_json(scan_output.path(DURUM_DOSYASI), d, indent=1)
    if isinstance(d, _GeceDurumu):
        d.revision = scan_state.plan_digest(d)


# ---------- ilçe listesi ----------
def ilceleri_oku():
    KONUM.clear()
    if not os.path.exists(ILCE_DOSYASI):
        with open(ILCE_DOSYASI, "w", encoding="utf-8") as f:
            f.write("# Her satıra bir ilçe yaz. Sırayla taranır. Başına # koyarsan atlanır.\n")
            f.write("# Başka ilden eklemek için: Gaziantep/Şehitkamil\n\n")
            f.write("\n".join(ISTANBUL) + "\n")
    sonuc = []
    for satir in open(ILCE_DOSYASI, encoding="utf-8-sig"):
        s = satir.split("#")[0].strip()
        if not s:
            continue
        km = None
        konum = None
        if "@" in s:                      # ör. Konya/Yunak:8@38.8167,31.7333  -> merkezi elle ver
            s, konum_yazi = s.rsplit("@", 1)
            s = s.strip()
            try:
                _p = [x for x in re.split(r"[,; ]+", konum_yazi.strip()) if x]
                konum = (float(_p[0].replace(",", ".")), float(_p[1].replace(",", ".")))
            except (ValueError, IndexError):
                konum = None
        if ":" in s:                      # ör. Hatay/Erzin:8  -> yarıçapı 8 km yap
            s, km_yazi = s.rsplit(":", 1)
            s = s.strip()
            try:
                km = float(km_yazi.strip().replace(",", "."))
            except ValueError:
                km = None
        if "/" in s:
            il, ilce = [x.strip() for x in s.split("/", 1)]
        else:
            il, ilce = VARSAYILAN_IL, s
        sonuc.append((il, ilce, km))
        if konum:
            KONUM[(il, ilce)] = konum
    sayac = {}
    for il, ilce, _km in sonuc:
        sayac.setdefault(_temiz(ilce), set()).add(il)
    CAKISAN.clear()
    CAKISAN.update(k for k, v in sayac.items() if len(v) > 1)
    return sonuc


KONUM = {}       # listede elle verilen merkezler: (il, ilçe) -> (enlem, boylam)
CAKISAN = set()   # listede birden fazla ilde geçen ilçe adları (ör. Merkez, Yenişehir)


def _temiz(s):
    return re.sub(r"[^a-zA-Z0-9_]+", "", g.fold(s).replace(" ", "_")).title()


# Birden fazla ilde aynı adı taşıyan ilçeler: sitedeki liste yanlış ile koymasın diye
# bunlarda dosya adının başına il yazılır (Diyarbakir_Yenisehir gibi). Diğerleri sade kalır.
AYNI_AD = {"Aksu", "Altinyayla", "Aydincik", "Ayvacik", "Bayat", "Bozkurt", "Edremit", "Eregli",
           "Golbasi", "Gonen", "Kale", "Kemalpasa", "Kemer", "Koprubasi", "Ortakoy", "Ovacik",
           "Pazar", "Pinarbasi", "Saray", "Ulubey", "Yenice", "Yenipazar", "Yenisehir",
           "Yesilyurt", "Merkez"}


def slug_yap(ilce, il=None):
    """Dosya adı: ilçe adı tek başına (Kahta). Sadece ortak adlılarda il öne gelir."""
    taban = _temiz(ilce)
    if il and il != VARSAYILAN_IL and _temiz(il) != taban and taban in AYNI_AD:
        return _temiz(il) + "_" + taban
    return taban


def eski_slug(ilce, il=None):
    """Bu gece kullanılan eski adlandırma (Hatay_Defne); biten ilçeleri tekrar taramamak için."""
    taban = _temiz(ilce)
    if not il or il == VARSAYILAN_IL or _temiz(il) == taban:
        return taban
    return _temiz(il) + "_" + taban


def anahtar_yap(il, ilce, km=None):
    """gece_durum.json'daki kayıt adı. Yarıçaplı satırlar ayrı sayılır (Erzin@8),
    böylece daha önce küçük alanla taranmış ilçe, yeni yarıçapla yeniden taranır."""
    a = slug_yap(ilce, il)
    return a + ("@%g" % km) if km else a


def gece_imzasi(il, ilce, km, s):
    ayarlar = {k: s.get(k) for k in ("izgara", "sabit_izgara", "hucre_km", "hizli", "puan", "oy",
                                       "mahalle_bul", "kategori_esikleri", "alisveris", "tumu")}
    return scan_state.plan_digest([il, ilce, km, KONUM.get((il, ilce)), kategorileri_hazirla(s),
                                 ayarlar, TEKRAR_ONLEME_GUN])


def bitti_mi(il, ilce, km, durum, s=None):
    key = anahtar_yap(il, ilce, km)
    if key not in durum["bitenler"]:
        if km or eski_slug(ilce, il) not in durum["bitenler"]:
            return False
        key = eski_slug(ilce, il)
    saved = durum.get("tarama_ayarlari", {}).get(key)
    if s is None:
        return True
    if not saved:
        # Never silently restart a potentially expensive legacy queue.
        log(f"   {key}: eski tamamlanma kaydı, ayarları bilinmiyor. Tekrar için kuyruk kaydını gözden geçirin.")
        return True
    return saved == gece_imzasi(il, ilce, km, s)


# ---------- Local Radar ayarları (pencerede en son seçtiklerin) ----------
def gui_ayarlari():
    try:
        return json.load(open("settings.json", encoding="utf-8"))
    except Exception:
        return {}


def kategorileri_hazirla(s):
    yemek = s.get("yemek", True)
    gezi = s.get("gezi", True)
    kat, bol = [], []
    if s.get("tumu"):
        kat, bol = list(g.TUMU), list(g.BOLUMLER)
    else:
        def ekle(b):
            if b not in bol:
                bol.append(b)
        if yemek:
            kat += g.YEMEK + ["kasap"]
            for b in ["Kebap & Et", "Restoran", "Hızlı Atıştırmalık", "Tatlı & Pastane", "Kafe & Kahvaltı", "Alışveriş"]:
                ekle(b)
        if gezi:
            kat += g.GEZI
            ekle("Gezilecek yerler")
        if s.get("alisveris"):
            kat += g.ALISVERIS
            ekle("Alışveriş")
        for anahtar, liste in (("saglik", g.SAGLIK), ("oto", g.OTO), ("konaklama", g.KONAKLAMA), ("banka", g.BANKA)):
            if s.get(anahtar):
                kat += liste
                ekle("Diğer")
    ozel = [x.strip() for x in str(s.get("ozel_arama", "")).split(",") if x.strip()]
    if ozel:
        kat += ozel
        bol = list(g.BOLUMLER)
    diger = [s.get(k) for k in ("gezi", "alisveris", "saglik", "oto", "konaklama", "banka")]
    yemek_sadece = bool(yemek and not any(diger) and not s.get("tumu") and not ozel)
    return kat, bol, yemek_sadece


def sayi(deger, varsayilan, tur=float):
    try:
        return tur(str(deger).replace(",", "."))
    except Exception:
        return varsayilan


# ---------- git / GitHub ----------
def git(args, cwd=None, etkilesim=False, zaman=180):
    env = os.environ.copy()
    if not etkilesim:
        env["GIT_TERMINAL_PROMPT"] = "0"
        env["GCM_INTERACTIVE"] = "never"
    kw = {}
    if os.name == "nt":
        kw["creationflags"] = subprocess.CREATE_NO_WINDOW
    try:
        p = subprocess.run(["git"] + args, cwd=cwd, env=env, capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=zaman, **kw)
        return p.returncode, (p.stdout + p.stderr).strip()
    except FileNotFoundError:
        return 127, "git bulunamadı (git-scm.com adresinden kurulmalı)"
    except Exception as e:
        return 1, str(e)


def _depo_dogrula(temiz=True):
    """Yanlış çalışma klasörü, remote veya dalda yazmayı/yüklemeyi önler."""
    try:
        return dogrula(DEPO_KLASORU, GITHUB_DEPO, git, temiz=temiz)
    except RuntimeError as hata:
        log(f"   Yayın işlemi durduruldu: {hata}")
        return None


def depo_hazirla(etkilesim=False):
    if not GITHUB_DEPO:
        log("ayarlar.json içinde github_depo boş; GitHub adımları atlandı.")
        return False
    if not os.path.exists(os.path.join(DEPO_KLASORU, ".git")):
        if os.path.exists(DEPO_KLASORU) and (
            not os.path.isdir(DEPO_KLASORU) or os.listdir(DEPO_KLASORU)
        ):
            log("Yayın yolu boş değil ve Git deposu değil; dosyalara dokunulmadı.")
            return False
        log("GitHub deposu bilgisayara indiriliyor (bir kereye mahsus)...")
        rc, out = git(["clone", GITHUB_DEPO, DEPO_KLASORU], etkilesim=etkilesim, zaman=300)
        if rc != 0:
            log(f"   Depo indirilemedi: {out[:300]}")
            return False
    return _depo_dogrula() is not None


def depo_guncelle():
    dal = _depo_dogrula()
    if dal is None:
        return False
    rc, out = git(["pull", "--ff-only", "origin", dal], cwd=DEPO_KLASORU)
    if rc:
        log(f"   Git pull başarısız; veri değiştirilmedi: {out[:300]}")
        return False
    return _depo_dogrula() is not None


def _depo_modulleri():
    """Doğrulanmış yayın deposundaki veri/rehber modüllerini yükler."""
    if DEPO_KLASORU not in sys.path:
        sys.path.insert(0, DEPO_KLASORU)
    import ortak as _ortak
    import veri_cikar as _vc
    import rehber_uret as _ru
    return _ortak, _vc, _ru


def _git_json_gonder(dosya_yollari, mesaj):
    """Yalnızca belirtilen JSON/şablon kaynak dosyalarını commit edip GitHub'a gönderir (`git add -A` kullanmaz)."""
    dal = _depo_dogrula(temiz=False)
    if dal is None:
        return False
    rc, _ = git(["diff", "--cached", "--quiet"], cwd=DEPO_KLASORU)
    if rc != 0:
        log("   Önceden hazırlanmış Git değişiklikleri var; bunlara dokunulmadı.")
        return False
    mevcutlar = [p for p in dosya_yollari if os.path.exists(os.path.join(DEPO_KLASORU, p))]
    if not mevcutlar:
        return True
    rc_add, out_add = git(["add", "--"] + mevcutlar, cwd=DEPO_KLASORU)
    if rc_add != 0:
        log(f"   git add başarısız oldu: {out_add[:300]}")
        return False
    rc_fark, _ = git(["diff", "--cached", "--quiet"], cwd=DEPO_KLASORU)
    if rc_fark == 0:
        log("   Değişen JSON/şablon verisi yok, yükleme atlandı.")
        return True
    rc_cm, out_cm = git(
        ["-c", "user.name=Local Radar", "-c", "user.email=local-radar@users.noreply.github.com",
         "commit", "--only", "-m", mesaj, "--"] + mevcutlar,
        cwd=DEPO_KLASORU,
    )
    if rc_cm != 0:
        log(f"   git commit başarısız oldu: {out_cm[:300]}")
        return False
    rc, out = git(["push", "origin", f"HEAD:refs/heads/{dal}"], cwd=DEPO_KLASORU, zaman=600)
    if rc != 0:
        log(f"   GitHub'a yüklenemedi; yerel commit korundu, elle kontrol edin: {out[:300]}")
        return False
    return True


def _html_yukleme_kaydi_oku(slug, html_yolu, _ortak):
    dosya_adi = slug if slug.lower().endswith(".html") else (slug + ".html")
    il_slug, il_adi, ilce_adi, tur = _ortak.rehber_il_ilce_bul(dosya_adi)
    if not il_slug:
        bul = il_bul(slug.replace("-Tum-Ilceler", ""))
        if not bul:
            return None
        il_slug, il_adi = _temiz(bul), bul
        tur = "tum" if dosya_adi.endswith("-Tum-Ilceler.html") else "ilce"
        ilce_adi = None if tur == "tum" else slug.split("_")[-1]
    ad, baslik, tarih, boyut_kb, v_dict = _ortak.html_meta_ve_v_oku(html_yolu)
    if v_dict is None:
        return None
    return {
        "slug": slug,
        "dosya": dosya_adi,
        "il_slug": il_slug,
        "il_adi": il_adi,
        "ilce": ilce_adi,
        "tur": tur,
        "ad": ad or (il_adi if tur == "tum" else (ilce_adi or slug)),
        "baslik": baslik or (f"{il_adi} · Tüm İlçeler" if tur == "tum" else f"{ilce_adi or slug} · Local Radar"),
        "tarih": tarih or time.strftime("%d.%m.%Y"),
        "boyut_kb": boyut_kb,
        "V": v_dict,
    }


def yukle(slug, html_yolu):
    """Tek bir yerel HTML çıktısındaki veriyi `LocalRadar/data/iller/<Il>.json` katmanına işler ve GitHub'a gönderir."""
    durum_gecici = {"yuklenmemis": {slug: html_yolu}}
    return bekleyenleri_yukle(durum_gecici, kaydet=False)


@scan_state.scan_lock()
def bekleyenleri_yukle(durum, kaydet=True):
    """Bekleyen tüm il/ilçe tarama çıktılarını tek bir JSON + Git commit'inde birleştirip gönderir."""
    bekleyen = list(_approved_queue(durum, explicit=not kaydet))
    if len(bekleyen) < len(durum["yuklenmemis"]):
        log("   Onayı veya kaynakları doğrulanamayan çıktılar bekletiliyor.")
    if not bekleyen:
        return not durum["yuklenmemis"]
    if not depo_hazirla():
        return False
    if not depo_guncelle():
        return False
    try:
        _ortak, _vc, _ = _depo_modulleri()
    except Exception as e:
        log(f"   LocalRadar veri modülleri yüklenemedi: {e}")
        return False

    il_gruplari = {}
    islenen_sluglar = []
    for slug, yol in bekleyen:
        try:
            k = _html_yukleme_kaydi_oku(slug, yol, _ortak)
        except Exception as e:
            log(f"   Veri okunamadı ({slug}): {e}")
            continue
        if not k:
            log(f"   Eşleştirilemeyen veya bozuk çıktı atlandı: {slug}")
            continue
        gr = il_gruplari.setdefault((k["il_slug"], k["il_adi"]), {"tum": None, "ilceler": []})
        if k["tur"] == "tum":
            gr["tum"] = k
        else:
            gr["ilceler"].append(k)
        islenen_sluglar.append(slug)

    if not islenen_sluglar:
        return False

    degisen_jsonlar = []
    for (il_slug, il_adi), gr in il_gruplari.items():
        try:
            _vc.il_json_guncelle(
                il_slug,
                il_adi=il_adi,
                tum_guncelleme=gr["tum"],
                ilce_guncellemeleri=gr["ilceler"],
                indeks_guncelle=False,
            )
            degisen_jsonlar.append(f"data/iller/{il_slug}.json")
        except Exception as e:
            log(f"   JSON verisi güncellenemedi ({il_adi}): {e}")
            return False

    _vc.indeks_jsonlardan_uret(indeks_guncelle=False)
    etiket = ", ".join(islenen_sluglar[:4]) + (f" +{len(islenen_sluglar) - 4}" if len(islenen_sluglar) > 4 else "")
    hedefler = degisen_jsonlar + ["data/ilce_listesi.json"]
    if not _git_json_gonder(hedefler, f"{etiket} verisi güncellendi (JSON)"):
        return False

    for slug in islenen_sluglar:
        durum["yuklenmemis"].pop(slug, None)
        if kaydet:
            durum_yaz(durum)
        log(f"   ✔ GitHub JSON katmanına yüklendi: {slug}")
        if kaydet:
            adet = ADETLER.get(slug)
            telegram(f"✅ {slug.replace('-Tum-Ilceler', ' · Tüm İlçeler (birleşik)').replace('_', ' ')} GitHub'a yüklendi"
                     + (f" ({adet} yer)" if adet is not None else "")
                     + f"\n{SITE_ADRESI}/rehberler/{slug}.html")
    return True


# ---------- İl bazında birleşik rehber ("Hatay · Tüm İlçeler") ----------
# Elle hazırladığın "Tüm İlçeler" dosyaları olan iller: otomatik üretim bunlara DOKUNMAZ.
# Bunları da otomatik üretilenle değiştirmek istersen küme içindeki adı sil: MANUEL_TUM_KORU = set()
MANUEL_TUM_KORU = {"Kilis"}   # Kilis: elle hazırlanan birleşik rehber (Kilis-Merkez dahil) korunur

IL_ILCE = json.loads(r'''{"Adana": ["Aladağ", "Ceyhan", "Çukurova", "Feke", "İmamoğlu", "Karaisalı", "Karataş", "Kozan", "Pozantı", "Saimbeyli", "Sarıçam", "Seyhan", "Tufanbeyli", "Yumurtalık", "Yüreğir"], "Adıyaman": ["Besni", "Çelikhan", "Gerger", "Gölbaşı", "Kahta", "Merkez", "Samsat", "Sincik", "Tut"], "Afyonkarahisar": ["Başmakçı", "Bayat", "Bolvadin", "Çay", "Çobanlar", "Dazkırı", "Dinar", "Emirdağ", "Evciler", "Hocalar", "İhsaniye", "İscehisar", "Kızılören", "Merkez", "Sandıklı", "Sinanpaşa", "Sultandağı", "Şuhut"], "Ağrı": ["Diyadin", "Doğubayazıt", "Eleşkirt", "Hamur", "Merkez", "Patnos", "Taşlıçay", "Tutak"], "Aksaray": ["Ağaçören", "Eskil", "Gülağaç", "Güzelyurt", "Merkez", "Ortaköy", "Sarıyahşi", "Sultanhanı"], "Amasya": ["Göynücek", "Gümüşhacıköy", "Hamamözü", "Merkez", "Merzifon", "Suluova", "Taşova"], "Ankara": ["Akyurt", "Altındağ", "Ayaş", "Bala", "Beypazarı", "Çamlıdere", "Çankaya", "Çubuk", "Elmadağ", "Etimesgut", "Evren", "Gölbaşı", "Güdül", "Haymana", "Kahramankazan", "Kalecik", "Keçiören", "Kızılcahamam", "Mamak", "Nallıhan", "Polatlı", "Pursaklar", "Sincan", "Şereflikoçhisar", "Yenimahalle"], "Antalya": ["Akseki", "Aksu", "Alanya", "Demre", "Döşemealtı", "Elmalı", "Finike", "Gazipaşa", "Gündoğmuş", "İbradı", "Kaş", "Kemer", "Kepez", "Konyaaltı", "Korkuteli", "Kumluca", "Manavgat", "Muratpaşa", "Serik"], "Ardahan": ["Çıldır", "Damal", "Göle", "Hanak", "Merkez", "Posof"], "Artvin": ["Ardanuç", "Arhavi", "Borçka", "Hopa", "Kemalpaşa", "Merkez", "Murgul", "Şavşat", "Yusufeli"], "Aydın": ["Bozdoğan", "Buharkent", "Çine", "Didim", "Efeler", "Germencik", "İncirliova", "Karacasu", "Karpuzlu", "Koçarlı", "Köşk", "Kuşadası", "Kuyucak", "Nazilli", "Söke", "Sultanhisar", "Yenipazar"], "Balıkesir": ["Altıeylül", "Ayvalık", "Balya", "Bandırma", "Bigadiç", "Burhaniye", "Dursunbey", "Edremit", "Erdek", "Gömeç", "Gönen", "Havran", "İvrindi", "Karesi", "Kepsut", "Manyas", "Marmara", "Savaştepe", "Sındırgı", "Susurluk"], "Bartın": ["Amasra", "Kurucaşile", "Merkez", "Ulus"], "Batman": ["Beşiri", "Gercüş", "Hasankeyf", "Kozluk", "Merkez", "Sason"], "Bayburt": ["Aydıntepe", "Demirözü", "Merkez"], "Bilecik": ["Bozüyük", "Gölpazarı", "İnhisar", "Merkez", "Osmaneli", "Pazaryeri", "Söğüt", "Yenipazar"], "Bingöl": ["Adaklı", "Genç", "Karlıova", "Kiğı", "Merkez", "Solhan", "Yayladere", "Yedisu"], "Bitlis": ["Adilcevaz", "Ahlat", "Güroymak", "Hizan", "Merkez", "Mutki", "Tatvan"], "Bolu": ["Dörtdivan", "Gerede", "Göynük", "Kıbrıscık", "Mengen", "Merkez", "Mudurnu", "Seben", "Yeniçağa"], "Burdur": ["Ağlasun", "Altınyayla", "Bucak", "Çavdır", "Çeltikçi", "Gölhisar", "Karamanlı", "Kemer", "Merkez", "Tefenni", "Yeşilova"], "Bursa": ["Büyükorhan", "Gemlik", "Gürsu", "Harmancık", "İnegöl", "İznik", "Karacabey", "Keles", "Kestel", "Mudanya", "Mustafakemalpaşa", "Nilüfer", "Orhaneli", "Orhangazi", "Osmangazi", "Yenişehir", "Yıldırım"], "Çanakkale": ["Ayvacık", "Bayramiç", "Biga", "Bozcaada", "Çan", "Eceabat", "Ezine", "Gelibolu", "Gökçeada", "Lapseki", "Merkez", "Yenice"], "Çankırı": ["Atkaracalar", "Bayramören", "Çerkeş", "Eldivan", "Ilgaz", "Kızılırmak", "Korgun", "Kurşunlu", "Merkez", "Orta", "Şabanözü", "Yapraklı"], "Çorum": ["Alaca", "Bayat", "Boğazkale", "Dodurga", "İskilip", "Kargı", "Laçin", "Mecitözü", "Merkez", "Oğuzlar", "Ortaköy", "Osmancık", "Sungurlu", "Uğurludağ"], "Denizli": ["Acıpayam", "Babadağ", "Baklan", "Bekilli", "Beyağaç", "Bozkurt", "Buldan", "Çal", "Çameli", "Çardak", "Çivril", "Güney", "Honaz", "Kale", "Merkezefendi", "Pamukkale", "Sarayköy", "Serinhisar", "Tavas"], "Diyarbakır": ["Bağlar", "Bismil", "Çermik", "Çınar", "Çüngüş", "Dicle", "Eğil", "Ergani", "Hani", "Hazro", "Kayapınar", "Kocaköy", "Kulp", "Lice", "Silvan", "Sur", "Yenişehir"], "Düzce": ["Akçakoca", "Cumayeri", "Çilimli", "Gölyaka", "Gümüşova", "Kaynaşlı", "Merkez", "Yığılca"], "Edirne": ["Enez", "Havsa", "İpsala", "Keşan", "Lalapaşa", "Meriç", "Merkez", "Süloğlu", "Uzunköprü"], "Elazığ": ["Ağın", "Alacakaya", "Arıcak", "Baskil", "Harput", "Karakoçan", "Keban", "Kovancılar", "Maden", "Merkez", "Palu", "Sivrice"], "Erzincan": ["Çayırlı", "İliç", "Kemah", "Kemaliye", "Merkez", "Otlukbeli", "Refahiye", "Tercan", "Üzümlü"], "Erzurum": ["Aşkale", "Aziziye", "Çat", "Hınıs", "Horasan", "İspir", "Karaçoban", "Karayazı", "Köprüköy", "Narman", "Oltu", "Olur", "Palandöken", "Pasinler", "Pazaryolu", "Şenkaya", "Tekman", "Tortum", "Uzundere", "Yakutiye"], "Eskişehir": ["Alpu", "Beylikova", "Çifteler", "Günyüzü", "Han", "İnönü", "Mahmudiye", "Mihalgazi", "Mihalıççık", "Odunpazarı", "Sarıcakaya", "Seyitgazi", "Sivrihisar", "Tepebaşı"], "Gaziantep": ["Araban", "İslahiye", "Karkamış", "Nizip", "Nurdağı", "Oğuzeli", "Şahinbey", "Şehitkamil", "Yavuzeli"], "Giresun": ["Alucra", "Bulancak", "Çamoluk", "Çanakçı", "Dereli", "Doğankent", "Espiye", "Eynesil", "Görele", "Güce", "Keşap", "Merkez", "Piraziz", "Şebinkarahisar", "Tirebolu", "Yağlıdere"], "Gümüşhane": ["Kelkit", "Köse", "Kürtün", "Merkez", "Şiran", "Torul"], "Hakkari": ["Çukurca", "Derecik", "Merkez", "Şemdinli", "Yüksekova"], "Hatay": ["Altınözü", "Antakya", "Arsuz", "Belen", "Defne", "Dörtyol", "Erzin", "Hassa", "İskenderun", "Kırıkhan", "Kumlu", "Payas", "Reyhanlı", "Samandağ", "Yayladağı"], "Iğdır": ["Aralık", "Karakoyunlu", "Merkez", "Tuzluca"], "Isparta": ["Aksu", "Atabey", "Eğirdir", "Gelendost", "Gönen", "Keçiborlu", "Merkez", "Senirkent", "Sütçüler", "Şarkikaraağaç", "Uluborlu", "Yalvaç", "Yenişarbademli"], "İstanbul": ["Adalar", "Arnavutköy", "Ataşehir", "Avcılar", "Bağcılar", "Bahçelievler", "Bakırköy", "Başakşehir", "Bayrampaşa", "Beşiktaş", "Beykoz", "Beylikdüzü", "Beyoğlu", "Büyükçekmece", "Çatalca", "Çekmeköy", "Esenler", "Esenyurt", "Eyüpsultan", "Fatih", "Gaziosmanpaşa", "Güngören", "Kadıköy", "Kağıthane", "Kartal", "Küçükçekmece", "Maltepe", "Pendik", "Sancaktepe", "Sarıyer", "Silivri", "Sultanbeyli", "Sultangazi", "Şile", "Şişli", "Tuzla", "Ümraniye", "Üsküdar", "Zeytinburnu"], "İzmir": ["Aliağa", "Balçova", "Bayındır", "Bayraklı", "Bergama", "Beydağ", "Bornova", "Buca", "Çeşme", "Çiğli", "Dikili", "Foça", "Gaziemir", "Güzelbahçe", "Karabağlar", "Karaburun", "Karşıyaka", "Kemalpaşa", "Kınık", "Kiraz", "Konak", "Menderes", "Menemen", "Narlıdere", "Ödemiş", "Seferihisar", "Selçuk", "Tire", "Torbalı", "Urla"], "Kahramanmaraş": ["Afşin", "Andırın", "Çağlayancerit", "Dulkadiroğlu", "Ekinözü", "Elbistan", "Göksun", "Nurhak", "Onikişubat", "Pazarcık", "Türkoğlu"], "Karabük": ["Eflani", "Eskipazar", "Merkez", "Ovacık", "Safranbolu", "Yenice"], "Karaman": ["Ayrancı", "Başyayla", "Ermenek", "Kazımkarabekir", "Merkez", "Sarıveliler"], "Kars": ["Akyaka", "Arpaçay", "Digor", "Kağızman", "Merkez", "Sarıkamış", "Selim", "Susuz"], "Kastamonu": ["Abana", "Ağlı", "Araç", "Azdavay", "Bozkurt", "Cide", "Çatalzeytin", "Daday", "Devrekani", "Doğanyurt", "Hanönü", "İhsangazi", "İnebolu", "Küre", "Merkez", "Pınarbaşı", "Seydiler", "Şenpazar", "Taşköprü", "Tosya"], "Kayseri": ["Akkışla", "Bünyan", "Develi", "Felahiye", "Hacılar", "İncesu", "Kocasinan", "Melikgazi", "Özvatan", "Pınarbaşı", "Sarıoğlan", "Sarız", "Talas", "Tomarza", "Yahyalı", "Yeşilhisar"], "Kilis": ["Elbeyli", "Merkez", "Musabeyli", "Polateli"], "Kırıkkale": ["Bahşılı", "Balışeyh", "Çelebi", "Delice", "Karakeçili", "Keskin", "Merkez", "Sulakyurt", "Yahşihan"], "Kırklareli": ["Babaeski", "Demirköy", "Kofçaz", "Lüleburgaz", "Merkez", "Pehlivanköy", "Pınarhisar", "Vize"], "Kırşehir": ["Akçakent", "Akpınar", "Boztepe", "Çiçekdağı", "Kaman", "Merkez", "Mucur"], "Kocaeli": ["Başiskele", "Çayırova", "Darıca", "Derince", "Dilovası", "Gebze", "Gölcük", "İzmit", "Kandıra", "Karamürsel", "Kartepe", "Körfez"], "Konya": ["Ahırlı", "Akören", "Akşehir", "Altınekin", "Beyşehir", "Bozkır", "Cihanbeyli", "Çeltik", "Çumra", "Derbent", "Derebucak", "Doğanhisar", "Emirgazi", "Ereğli", "Güneysınır", "Hadim", "Halkapınar", "Hüyük", "Ilgın", "Kadınhanı", "Karapınar", "Karatay", "Kulu", "Meram", "Sarayönü", "Selçuklu", "Seydişehir", "Taşkent", "Tuzlukçu", "Yalıhüyük", "Yunak"], "Kütahya": ["Altıntaş", "Aslanapa", "Çavdarhisar", "Domaniç", "Dumlupınar", "Emet", "Gediz", "Hisarcık", "Merkez", "Pazarlar", "Simav", "Şaphane", "Tavşanlı"], "Malatya": ["Akçadağ", "Arapgir", "Arguvan", "Battalgazi", "Darende", "Doğanşehir", "Doğanyol", "Hekimhan", "Kale", "Kuluncak", "Pütürge", "Yazıhan", "Yeşilyurt"], "Manisa": ["Ahmetli", "Akhisar", "Alaşehir", "Demirci", "Gölmarmara", "Gördes", "Kırkağaç", "Köprübaşı", "Kula", "Salihli", "Sarıgöl", "Saruhanlı", "Selendi", "Soma", "Şehzadeler", "Turgutlu", "Yunusemre"], "Mardin": ["Artuklu", "Dargeçit", "Derik", "Kızıltepe", "Mazıdağı", "Midyat", "Nusaybin", "Ömerli", "Savur", "Yeşilli"], "Mersin": ["Akdeniz", "Anamur", "Aydıncık", "Bozyazı", "Çamlıyayla", "Erdemli", "Gülnar", "Mezitli", "Mut", "Silifke", "Tarsus", "Toroslar", "Yenişehir"], "Muğla": ["Bodrum", "Dalaman", "Datça", "Fethiye", "Kavaklıdere", "Köyceğiz", "Marmaris", "Menteşe", "Milas", "Ortaca", "Seydikemer", "Ula", "Yatağan"], "Muş": ["Bulanık", "Hasköy", "Korkut", "Malazgirt", "Merkez", "Varto"], "Nevşehir": ["Acıgöl", "Avanos", "Derinkuyu", "Gülşehir", "Hacıbektaş", "Kozaklı", "Merkez", "Ürgüp"], "Niğde": ["Altunhisar", "Bor", "Çamardı", "Çiftlik", "Merkez", "Ulukışla"], "Ordu": ["Akkuş", "Altınordu", "Aybastı", "Çamaş", "Çatalpınar", "Çaybaşı", "Fatsa", "Gölköy", "Gülyalı", "Gürgentepe", "İkizce", "Kabadüz", "Kabataş", "Korgan", "Kumru", "Mesudiye", "Perşembe", "Ulubey", "Ünye"], "Osmaniye": ["Bahçe", "Düziçi", "Hasanbeyli", "Kadirli", "Merkez", "Sumbas", "Toprakkale"], "Rize": ["Ardeşen", "Çamlıhemşin", "Çayeli", "Derepazarı", "Fındıklı", "Güneysu", "Hemşin", "İkizdere", "İyidere", "Kalkandere", "Merkez", "Pazar"], "Sakarya": ["Adapazarı", "Akyazı", "Arifiye", "Erenler", "Ferizli", "Geyve", "Hendek", "Karapürçek", "Karasu", "Kaynarca", "Kocaali", "Pamukova", "Sapanca", "Serdivan", "Söğütlü", "Taraklı"], "Samsun": ["19 Mayıs", "Alaçam", "Asarcık", "Atakum", "Ayvacık", "Bafra", "Canik", "Çarşamba", "Havza", "İlkadım", "Kavak", "Ladik", "Salıpazarı", "Tekkeköy", "Terme", "Vezirköprü", "Yakakent"], "Siirt": ["Baykan", "Eruh", "Kurtalan", "Merkez", "Pervari", "Şirvan", "Tillo"], "Sinop": ["Ayancık", "Boyabat", "Dikmen", "Durağan", "Erfelek", "Gerze", "Merkez", "Saraydüzü", "Türkeli"], "Sivas": ["Akıncılar", "Altınyayla", "Divriği", "Doğanşar", "Gemerek", "Gölova", "Gürün", "Hafik", "İmranlı", "Kangal", "Koyulhisar", "Merkez", "Suşehri", "Şarkışla", "Ulaş", "Yıldızeli", "Zara"], "Şanlıurfa": ["Akçakale", "Birecik", "Bozova", "Ceylanpınar", "Eyyübiye", "Halfeti", "Haliliye", "Harran", "Hilvan", "Karaköprü", "Siverek", "Suruç", "Viranşehir"], "Şırnak": ["Beytüşşebap", "Cizre", "Güçlükonak", "İdil", "Merkez", "Silopi", "Uludere"], "Tekirdağ": ["Çerkezköy", "Çorlu", "Ergene", "Hayrabolu", "Kapaklı", "Malkara", "Marmaraereğlisi", "Muratlı", "Saray", "Süleymanpaşa", "Şarköy"], "Tokat": ["Almus", "Artova", "Başçiftlik", "Erbaa", "Merkez", "Niksar", "Pazar", "Reşadiye", "Sulusaray", "Turhal", "Yeşilyurt", "Zile"], "Trabzon": ["Akçaabat", "Araklı", "Arsin", "Beşikdüzü", "Çarşıbaşı", "Çaykara", "Dernekpazarı", "Düzköy", "Hayrat", "Köprübaşı", "Maçka", "Of", "Ortahisar", "Sürmene", "Şalpazarı", "Tonya", "Vakfıkebir", "Yomra"], "Tunceli": ["Çemişgezek", "Hozat", "Mazgirt", "Merkez", "Nazımiye", "Ovacık", "Pertek", "Pülümür"], "Uşak": ["Banaz", "Eşme", "Karahallı", "Merkez", "Sivaslı", "Ulubey"], "Van": ["Bahçesaray", "Başkale", "Çaldıran", "Çatak", "Edremit", "Erciş", "Gevaş", "Gürpınar", "İpekyolu", "Muradiye", "Özalp", "Saray", "Tuşba"], "Yalova": ["Altınova", "Armutlu", "Çınarcık", "Çiftlikköy", "Merkez", "Termal"], "Yozgat": ["Akdağmadeni", "Aydıncık", "Boğazlıyan", "Çandır", "Çayıralan", "Çekerek", "Kadışehri", "Merkez", "Saraykent", "Sarıkaya", "Sorgun", "Şefaatli", "Yenifakılı", "Yerköy"], "Zonguldak": ["Alaplı", "Çaycuma", "Devrek", "Ereğli", "Gökçebey", "Kilimli", "Kozlu", "Merkez"]}''')


def _nrm(s):
    return re.sub(r"[^a-z0-9]", "", g.fold(str(s)).lower())


_IL_ADI, _PREFIXLI, _TEK = {}, {}, {}


def _tablolari_kur():
    sira = [i for i in IL_ILCE if i != "Gaziantep"] + ["Gaziantep"]   # aynı adlı ilçede Gaziantep öncelikli
    for il in sira:
        _IL_ADI[_nrm(il)] = il
        for ilce in IL_ILCE[il]:
            _PREFIXLI[_nrm(il) + _nrm(ilce)] = il
            if _nrm(ilce) != "merkez":
                _TEK[_nrm(ilce)] = il


_tablolari_kur()


def il_bul(slug):
    """Tarama klasörünün adından (Hatay_Defne, Kahta, Usak...) ilini bulur. Mahalle taramaları (Nizip_Mimar_Sinan gibi) None döner."""
    n = _nrm(slug)
    return _PREFIXLI.get(n) or _IL_ADI.get(n) or _TEK.get(n)


@lru_cache(maxsize=4096)
def _file_digest(path, version):
    return scan_output.digest(path)


def _digest(path):
    st = path.stat()
    return _file_digest(path, (st.st_ino, st.st_mtime_ns, st.st_ctime_ns, st.st_size))


def _confirmed(durum):
    """Only the current raw receipt may designate an export. Never guess from timestamps."""
    result = {}
    for path in Path(g.KLASOR_TARAMA_JSON).glob("raw_*.json.receipt"):
        try:
            meta = scan_state.read_json(path)
            if not scan_state.valid_receipt(meta) or not meta.get("folder"):
                continue
            slug = meta["slug"]
            folder = meta["folder"]
            if (not re.fullmatch(r"[\w-]+", slug) or path.name != f"raw_{slug}.json.receipt"
                    or not re.fullmatch(r"\d{8}_\d{4}_" + re.escape(slug) + r"(?:__\d{19})?", folder)
                    or not re.fullmatch("[a-f0-9]{64}", meta["scope"])
                    or meta["count"] <= 0 or meta["searches"] <= 0
                    or type(meta["night"]) is not bool):
                continue
            if il_bul(slug) and (_nrm(il_bul(slug)) != _nrm(meta["province"])
                                 or _nrm(slug) not in {_nrm(meta["district"]),
                                                       _nrm(meta["province"]) + _nrm(meta["district"])}):
                continue
            if meta["night"]:
                approval = durum.get("tarama_onaylari", {}).get(slug, {})
                key = approval.get("key")
                if (key not in durum["bitenler"] or approval.get("receipt") != meta["seal"]
                        or not approval.get("settings")
                        or approval["settings"] != durum["tarama_ayarlari"].get(key)):
                    continue
            base = Path(g.KLASOR_CIKTILAR) / folder
            data, html = base / f"{slug}_places.json", base / f"{slug}.html"
            if (_digest(path.with_suffix("")) == meta["raw_sha256"]
                    and _digest(data) == meta["json_sha256"] and _digest(html) == meta["html_sha256"]):
                result[slug] = (str(data), str(html), meta["seal"], meta["night"])
        except (ValueError, KeyError, OSError, TypeError, AttributeError, RecursionError):
            continue
    return result


@scan_state.scan_lock()
def tarama_klasorleri():
    """slug -> doğrulanmış son taramanın özel JSON tablosu."""
    return {slug: record[0] for slug, record in _confirmed(durum_oku()).items()}


def _disputed(durum):
    held = g.current_disputes()
    # An unreadable/replaced receipt must not silently clear a known conflict.
    for approval in durum.get("tarama_onaylari", {}).values():
        held.update(approval.get("held", []))
    return held


def _combined_proof(slug, path, confirmed, disputed):
    province = _nrm(slug.removesuffix("-Tum-Ilceler"))
    sources = {s: r[2] for s, r in confirmed.items() if il_bul(s) and _nrm(il_bul(s)) == province}
    if len(sources) < 2:
        return None
    held = set()
    if disputed:
        for district in sources:
            for r in _satirlar_oku(district, confirmed[district][0]):
                key = g.source_digest(r)
                if key in disputed:
                    held.add(key)
    return scan_state.plan_digest([slug, sources, sorted(held), _digest(Path(path))])


def _approved_queue(durum, *, explicit=False):
    saved = durum_oku()
    if not durum["yuklenmemis"] or (not explicit and durum != saved):
        return
    confirmed = _confirmed(saved)
    disputed = _disputed(saved)
    for slug, path in durum["yuklenmemis"].items():
        if not os.path.isfile(path):
            continue
        if slug.endswith("-Tum-Ilceler"):
            expected = Path(g.KLASOR_CIKTILAR) / "birlesik" / (slug + ".html")
            proof = saved.get("birlesik_onaylari", {}).get(slug)
            if (proof and Path(path).resolve() == expected.resolve()
                    and proof == _combined_proof(slug, path, confirmed, disputed)):
                yield slug, path
        elif (slug in confirmed and (explicit or confirmed[slug][3])
              and Path(path).resolve() == Path(confirmed[slug][1]).resolve()):
            if not disputed or not any(g.source_digest(row) in disputed
                                       for row in _satirlar_oku(slug, confirmed[slug][0])):
                yield slug, path


# ---------- Gerçek ilçe ataması (koordinat + ilçe sınırları) ----------
_ATAYICI = {"nesne": None, "denendi": False}
_SATIR_ONBELLEK = {}           # slug -> ilçe taramasının satırları (bellekte)
_CAPRAZ = {"hazir": False, "il_ekstra": {}, "havuz": {}}


def _atayici():
    if not GERCEK_ILCE_ATA:
        return None
    if not _ATAYICI["denendi"]:
        _ATAYICI["denendi"] = True
        try:
            import ilce_ata
            _ATAYICI["nesne"] = ilce_ata.Atayici(IL_ILCE)
        except Exception as e:
            print(f"   Gerçek ilçe ataması kapalı ({e}). 'pip install shapely' gerekebilir; eski yöntemle devam ediliyor.")
    return _ATAYICI["nesne"]


def _satirlar_oku(slug, yol):
    mtime = _digest(Path(yol))
    kayit = _SATIR_ONBELLEK.get(slug)
    if kayit is None or kayit[0] != yol or kayit[1] != mtime:
        # Keep the original visible rows in this cache. The queue must see
        # newly quarantined sources in old HTML and withhold the whole page.
        rows = g.map_rows(scan_state.read_json(yol), disputed=())
        for r in rows:
            if r.get("_puansiz"):
                r["Puan"], r["Yorum Sayısı"], r["Güvenilir Skor"] = 0.0, 0, 0.0
        _SATIR_ONBELLEK[slug] = (yol, mtime, rows)
        _CAPRAZ["hazir"] = False
    return _SATIR_ONBELLEK[slug][2]


def _capraz_hazirla():
    """Bütün ilçe taramalarındaki mekanların gerçek ilini bulur; başka ile ait olanları o ilin listesine koyar."""
    sources = tarama_klasorleri()
    if _CAPRAZ["hazir"] and _CAPRAZ.get("sources") == sources:
        return
    _CAPRAZ.update(hazir=False, sources=sources, il_ekstra={}, havuz={})
    at = _atayici()
    if not at:
        return
    print("   Gerçek ilçe ataması hazırlanıyor (ilk seferde birkaç dakika sürebilir)...")
    import ilce_ata
    ekstra, havuz = {}, {}
    for slug, yol in sources.items():
        kaynak_il = il_bul(slug)
        if not kaynak_il:
            continue
        for r in _satirlar_oku(slug, yol):
            v = at.ata(r)
            if not v:
                continue
            il2, ilce2, kat = v
            r["_gil"], r["_gilce"], r["_gkat"] = il2, ilce2, kat
            if kat != "uzak":                              # ilçe rehberleri için: (il, ilçe) -> mekanlar
                kayit = havuz.setdefault((_nrm(il2), ilce_ata.ilce_anahtar(il2, ilce2)), {})
                yid = g.kayit_anahtari(r) or id(r)
                eski = kayit.get(yid)
                if eski is None or (r.get("Yorum Sayısı") or 0) > (eski.get("Yorum Sayısı") or 0):
                    kayit[yid] = r
            if kat != "uzak" and _nrm(il2) != _nrm(kaynak_il):
                ekstra.setdefault(_nrm(il2), []).append(r)
    at.kaydet()
    _CAPRAZ["il_ekstra"] = ekstra
    _CAPRAZ["havuz"] = havuz
    _CAPRAZ["hazir"] = True


@scan_state.scan_lock()
def il_birlestir(il):
    """İlin tüm ilçe taramalarını tek rehberde toplar, aynı mekanı bir kez yazar.
    En az 2 ilçe yoksa None. Başarılıysa (slug, html_yolu, yer_sayisi) döner."""
    n_il = _nrm(il)
    paylar = {s: y for s, y in tarama_klasorleri().items() if il_bul(s) and _nrm(il_bul(s)) == n_il}
    if len(paylar) < 2:
        return None

    _capraz_hazirla()
    gercek = bool(_atayici())
    satirlar, merkezler = {}, {}
    for slug, yol in paylar.items():
        rows = list(_satirlar_oku(slug, yol))
        if gercek:                                       # gerçek ile göre süz, ilçe adını düzelt
            temiz = []
            for r in rows:
                if "_gil" in r:
                    if r["_gkat"] == "uzak" or _nrm(r["_gil"]) != n_il:
                        continue                         # yurt dışı/bozuk ya da başka ile ait
                    r = dict(r, **{"İlçe": r["_gilce"]})
                temiz.append(r)
            rows = temiz
        satirlar[slug] = rows
        nok = [(r["Enlem"], r["Boylam"]) for r in rows
               if isinstance(r.get("Enlem"), (int, float)) and isinstance(r.get("Boylam"), (int, float))]
        merkezler[slug] = (sum(a for a, _ in nok) / len(nok), sum(b for _, b in nok) / len(nok)) if nok else None

    if gercek:                                           # başka illerin taramalarında bulunan bu ile ait mekanlar
        ek = [dict(r, **{"İlçe": r["_gilce"]}) for r in _CAPRAZ["il_ekstra"].get(n_il, [])]
        if ek:
            satirlar["_ekstra"] = ek

    def uzaklik(slug, r):
        if slug == "_ekstra":
            return 1e9                                   # aynı mekan zaten varsa onun kaydı kalsın
        m = merkezler.get(slug)
        if not m or not isinstance(r.get("Enlem"), (int, float)):
            return 0.0
        return g.mesafe_km(m, (r["Enlem"], r["Boylam"]))

    # Yalnız aynı bağlantı, ad, ilçe, tür ve koordinattaki tekrarlar.
    secilen = {}
    for slug, rows in satirlar.items():
        for r in rows:
            anahtar = g.kayit_anahtari(r) or id(r)
            d = uzaklik(slug, r)
            if anahtar not in secilen or d < secilen[anahtar][1]:
                secilen[anahtar] = (r, d)
    kayitlar = sorted((r for r, _d in secilen.values()), key=lambda x: -float(x.get("Güvenilir Skor") or 0))

    kayitlar = g.map_rows((dict(r) for r in kayitlar), _disputed(durum_oku()))
    if not kayitlar:
        return None
    klasor = os.path.join(g.KLASOR_CIKTILAR, "birlesik")
    os.makedirs(klasor, exist_ok=True)
    slug_b = _temiz(il) + "-Tum-Ilceler"
    yol_b = os.path.join(klasor, slug_b + ".html")
    g.html_yaz(kayitlar, {"baslik": f"{il} · Tüm İlçeler"}, yol_b, yemek_sadece=True, alisveris_acik=False)
    return slug_b, yol_b, len(kayitlar)


def ilce_rehberlerini_duzelt():
    """Menü 9: her ilçe rehberini, gerçekten o ilçede olan mekanlarla yeniden kurar (koordinat + ilçe sınırı)."""
    if not depo_hazirla():
        print("Depo hazırlanamadı.")
        return
    if not _atayici():
        print("Gerçek ilçe ataması kullanılamıyor (shapely yüklü mü? 'pip install shapely').")
        return
    import ilce_ata
    if not depo_guncelle():
        return
    _capraz_hazirla()
    _ortak, _vc, _ = _depo_modulleri()
    hedef_klasor = os.path.join(g.KLASOR_CIKTILAR, "duzeltilmis")
    os.makedirs(hedef_klasor, exist_ok=True)
    harita = _ilce_dosya_haritasi(merkez=True)

    mevcut_rehberler = {}
    for d_adi, meta, v_dict in _ortak.rehberleri_oku(_ortak.DATA_IL_KLASOR):
        if not d_adi.endswith("-Tum-Ilceler.html") and d_adi in harita:
            mevcut_rehberler[d_adi] = (meta, v_dict)

    uretilen, atlanan, satirlar = {}, [], []
    disputed = _disputed(durum_oku())
    for ad in sorted(mevcut_rehberler, key=str.lower):
        meta, eski_v = mevcut_rehberler[ad]
        il, ilce = harita[ad]
        anahtar = (_nrm(il), ilce_ata.ilce_anahtar(il, ilce))
        rows = [dict(r, **{"İlçe": r["_gilce"]}) for r in _CAPRAZ["havuz"].get(anahtar, {}).values()]
        rows = g.map_rows(rows, disputed)
        eski_say = len(eski_v.get("I", []))
        kategoriler = list(eski_v.get("O", {}).keys())
        baslik = meta.get("baslik") or f"{ilce} · Local Radar"
        if not rows:
            atlanan.append(ad)
            satirlar.append(f"{ad}: {eski_say} -> 0  (bu ilçede mekan bulunamadı, DOKUNULMADI)")
            continue
        yol = os.path.join(hedef_klasor, ad)
        yeni_v = g.rehber_verisi_hazirla(
            rows,
            yemek_sadece=(kategoriler == ["Yemek"]),
            alisveris_acik=("Alışveriş" in kategoriler),
        )
        g.html_veriden_yaz(yeni_v, baslik, yol)
        yeni_say = len(yeni_v.get("I", []))
        if yeni_say < 20 and eski_say >= 20:
            atlanan.append(ad)
            satirlar.append(f"{ad}: {eski_say} -> {yeni_say}  (DOKUNULMADI: gerçek ilçesinde 20'den az mekan var, yeniden taranmalı)")
            continue
        uretilen[ad] = (il, ilce, baslik, yeni_v)
        satirlar.append(f"{ad}: {eski_say} -> {yeni_say}" + ("   (20'nin altında)" if yeni_say < 20 else ""))
    rapor_yolu = os.path.join(KLASOR, "ilce_duzeltme_raporu.txt")
    with open(rapor_yolu, "w", encoding="utf-8") as f:
        f.write("İlçe rehberi düzeltme önizlemesi (eski mekan sayısı -> yeni)\n\n" + "\n".join(satirlar))
    print(f"\n{len(uretilen)} ilçe rehberi yeniden kuruldu, {len(atlanan)} tanesine dokunulmadı.")
    print(f"Önizleme dosyaları: {hedef_klasor}   (tarayıcıda açıp bakabilirsin)")
    print(f"Eski -> yeni sayılar: {rapor_yolu}")
    if not uretilen:
        return
    if input("\nBunlar GitHub JSON katmanına yüklensin mi? (e/h): ").strip().lower() not in ("e", "evet"):
        print("Yüklenmedi. Beğenmezsen hiçbir şey değişmedi.")
        return
    if not depo_guncelle():
        return
    il_bazli = {}
    tarih = time.strftime("%d.%m.%Y")
    for ad, (il, ilce, baslik, yeni_v) in uretilen.items():
        il_slug = _temiz(il)
        il_bazli.setdefault((il_slug, il), []).append({
            "dosya": ad,
            "ilce": ilce,
            "ad": ilce,
            "baslik": baslik,
            "tarih": tarih,
            "V": yeni_v,
        })
    degisen_jsonlar = []
    for (il_slug, il_adi), guncellemeler in il_bazli.items():
        _vc.il_json_guncelle(il_slug, il_adi=il_adi, ilce_guncellemeleri=guncellemeler, indeks_guncelle=False)
        degisen_jsonlar.append(f"data/iller/{il_slug}.json")
    _vc.indeks_jsonlardan_uret(indeks_guncelle=False)
    ok = _git_json_gonder(
        degisen_jsonlar + ["data/ilce_listesi.json"],
        "İlçe rehberleri gerçek ilçe sınırlarına göre güncellendi (JSON)",
    )
    print("GitHub'a yüklendi." if ok else "Yükleme başarısız.")


@scan_state.scan_lock()
def il_birlestir_kuyruga_ekle(il, durum):
    """İlin birleşik rehberini yerelde hazırlar ve `durum['yuklenmemis']` kuyruğuna ekler."""
    if _nrm(il) in {_nrm(x) for x in MANUEL_TUM_KORU}:
        return
    try:
        b = il_birlestir(il)
        if not b:
            return
        slug_b, yol_b, adet = b
        log(f"   {il} birleşik rehberi hazırlandı: {adet} yer (aynı mekanlar tek kez)")
        ADETLER[slug_b] = adet
        proof = _combined_proof(slug_b, yol_b, _confirmed(durum), _disputed(durum))
        if not proof:
            return False
        saved = deepcopy(durum)
        saved["yuklenmemis"][slug_b] = os.path.abspath(yol_b)
        saved.setdefault("birlesik_onaylari", {})[slug_b] = proof
        durum_yaz(saved)
        durum.update(saved)
        durum.revision = saved.revision
    except Exception:
        log(f"   {il} birleşik rehberi hazırlanamadı (ilçe taramaları etkilenmedi):\n" + traceback.format_exc())
        return False


def _birlesik_bekleyenleri_hazirla(durum):
    # Persist the follow-up in the district commit, so a crash after the ack
    # cannot skip the province or require another browser search.
    pending = durum.get("birlesik_bekleyen", {})
    if not pending:
        return
    confirmed = _confirmed(durum)
    for slug, il in list(pending.items()):
        if slug not in confirmed or _nrm(il_bul(slug)) != _nrm(il):
            continue
        if il_birlestir_kuyruga_ekle(il, durum) is not False:
            durum["birlesik_bekleyen"].pop(slug, None)
            durum_yaz(durum)


def il_birlestir_ve_yukle(il, durum):
    """Gece döngüsünden çağrılır: ilin birleşik rehberini yeniler, GitHub'a gönderir."""
    il_birlestir_kuyruga_ekle(il, durum)
    bekleyenleri_yukle(durum)


def tum_illeri_birlestir():
    """Menü 3: şimdiye kadar taranan bütün illerin birleşik verisini `data/iller/*.json` katmanında günceller ve yükler."""
    if not depo_hazirla():
        print("Depo hazırlanamadı.")
        return
    if not depo_guncelle():
        return
    _ortak, _vc, _ = _depo_modulleri()
    _SESSIZ["acik"] = True
    iller = sorted({il_bul(s) for s in tarama_klasorleri() if il_bul(s)}, key=lambda x: _nrm(x))
    degisen_jsonlar = []
    tarih = time.strftime("%d.%m.%Y")
    for il in iller:
        if _nrm(il) in {_nrm(x) for x in MANUEL_TUM_KORU}:
            print(f"{il}: elle yaptığın dosya korundu, atlandı.")
            continue
        try:
            b = il_birlestir(il)
        except Exception:
            print(f"{il}: HATA\n{traceback.format_exc()}")
            continue
        if not b:
            print(f"{il}: tek ilçe var, birleşik rehber gerekmiyor.")
            continue
        slug_b, yol_b, adet = b
        ad, baslik, tar, boyut_kb, v_dict = _ortak.html_meta_ve_v_oku(yol_b)
        il_slug = _temiz(il)
        _vc.il_json_guncelle(
            il_slug,
            il_adi=il,
            tum_guncelleme={
                "dosya": slug_b + ".html",
                "ad": ad or il,
                "baslik": baslik or f"{il} · Tüm İlçeler",
                "tarih": tar or tarih,
                "boyut_kb": boyut_kb,
                "V": v_dict,
            },
            indeks_guncelle=False,
        )
        degisen_jsonlar.append(f"data/iller/{il_slug}.json")
        print(f"{il}: {adet} yer -> data/iller/{il_slug}.json güncellendi.")
    if degisen_jsonlar:
        _vc.indeks_jsonlardan_uret(indeks_guncelle=False)
        print("\nGitHub'a yükleniyor...")
        _git_json_gonder(
            degisen_jsonlar + ["data/ilce_listesi.json"],
            f"{len(degisen_jsonlar)} ilin birleşik verisi güncellendi (JSON)",
        )
    _SESSIZ["acik"] = False
    print(f"\nBitti. {len(degisen_jsonlar)} ilin birleşik verisi hazırlandı.")


def analytics_ekle_hepsine():
    """Menü 6: depodaki bütün rehber sayfalarına Google Analytics kodunu ekler ve GitHub'a yükler."""
    if not GA_KODU:
        print("ayarlar.json içinde ga_kodu boş; Analytics eklenmedi.")
        return
    if not depo_hazirla():
        print("Depo hazırlanamadı.")
        return
    if not depo_guncelle():
        return
    klasor = os.path.join(DEPO_KLASORU, DEPO_ALT_KLASOR) if DEPO_ALT_KLASOR else DEPO_KLASORU
    etiket = ('<script async src="https://www.googletagmanager.com/gtag/js?id=' + GA_KODU + '"></script>'
              '<script>window.dataLayer=window.dataLayer||[];function gtag(){dataLayer.push(arguments);}'
              "gtag('js',new Date());gtag('config','" + GA_KODU + "');</script>")
    eklenen = atlanan = 0
    degisen = []
    for ad in sorted(os.listdir(klasor)):
        if not ad.lower().endswith(".html") or ad.lower() == "index.html":
            continue
        yol = os.path.join(klasor, ad)
        try:
            with open(yol, encoding="utf-8") as f:
                h = f.read()
            if GA_KODU in h:
                atlanan += 1
                continue
            h = h.replace("<head>", "<head>" + etiket, 1) if "<head>" in h else etiket + h
            with open(yol, "w", encoding="utf-8") as f:
                f.write(h)
            degisen.append(os.path.relpath(yol, DEPO_KLASORU))
            eklenen += 1
        except Exception as e:
            print(f"{ad}: atlandı ({e})")
    print(f"{eklenen} sayfaya kod eklendi, {atlanan} sayfada zaten vardı.")
    if not eklenen:
        return
    ok = _git_json_gonder(degisen, "Analytics kodu eklendi")
    print("GitHub'a yüklendi." if ok else "Yükleme başarısız.")


def en_iyi_ekle_hepsine():
    """Menü 4: şablonları (`templates/`) LocalRadar deposuna senkronize eder ve yerel önizleme HTML'lerini derler."""
    if not depo_hazirla():
        print("Depo hazırlanamadı.")
        return
    if not depo_guncelle():
        return
    hedef_sablon = os.path.join(DEPO_KLASORU, "templates")
    os.makedirs(hedef_sablon, exist_ok=True)
    senkron = []
    for s_ad in ("rehber.html", "populer.html"):
        kaynak = os.path.join(g.SABLON_KLASORU, s_ad)
        hedef = os.path.join(hedef_sablon, s_ad)
        if os.path.isfile(kaynak):
            shutil.copyfile(kaynak, hedef)
            senkron.append(f"templates/{s_ad}")
    _, _, _ru = _depo_modulleri()
    r_say, _, _ = _ru.derle(rehber_uret_aktif=True, populer_uret_aktif=False, indeks_guncelle=False)
    print(f"Şablonlar senkronize edildi; yerelde {r_say} rehber HTML güncel şablondan derlendi.")
    ok = _git_json_gonder(
        senkron + ["data/ilce_listesi.json"],
        "Rehber şablonları güncellendi",
    )
    print("GitHub kontrolü tamamlandı." if ok else "GitHub yüklemesi başarısız.")


# Bir ilçe için "Neler yenir?" sayfası şu durumlarda üretilir (hangisi sağlanırsa):
POPULER_ILCE_MIN_MEKAN = 400        # 1) ilçe büyükse: rehberde en az bu kadar mekan var
POPULER_ILCE_MIN_POPULER = 15       # 2) küçük ama ünlüyse: en az 15 mekanın puanı 4,0+ ve yorumu 300+ olsun
POPULER_ILCE_YORUM = 300
POPULER_ILCE_ZORUNLU = {"Safranbolu", "Urgup", "Avanos", "Selcuk", "Kas", "Ayvalik", "Foca", "Cesme",
                        "Bodrum", "Marmaris", "Fethiye", "Amasra", "Sile", "Alacati", "Goreme", "Kekova"}
# 3) listeye eklediğin ilçeler (yukarıdaki POPULER_ILCE_ZORUNLU) küçük de olsa her zaman üretilir (dosya adı, il öneki olmadan)


def _populer_ilce_uygun(h, ad):
    """İlçe rehberi 'Neler yenir?' sayfası için uygun mu?"""
    if ad.replace(".html", "").split("_")[-1] in POPULER_ILCE_ZORUNLU:
        return True
    if h.count('"l": "http') >= POPULER_ILCE_MIN_MEKAN:
        return True
    i = h.find("const V=")
    if i < 0:
        return False
    try:
        veri = json.JSONDecoder().raw_decode(h[i + 8:])[0]
    except Exception:
        return False
    n = 0
    for x in veri.get("I", []):
        try:
            if not x.get("u") and float(str(x.get("p", "0")).replace(",", ".")) >= 4.0 and (x.get("y") or 0) >= POPULER_ILCE_YORUM:
                n += 1
        except ValueError:
            pass
    return n >= POPULER_ILCE_MIN_POPULER


def _ilce_dosya_haritasi(merkez=False):
    """Dosya adı -> (il, ilçe). Hem yeni hem eski adlandırmayı tanır.
    merkez=True: il adıyla duran merkez ilçe rehberlerini de (Isparta.html -> Isparta/Merkez) tanır."""
    harita = {}
    for il, ilceler in IL_ILCE.items():
        for ilce in ilceler:
            harita[slug_yap(ilce, il) + ".html"] = (il, ilce)
            harita.setdefault(eski_slug(ilce, il) + ".html", (il, ilce))
            harita.setdefault(f"{_temiz(il)}-{_temiz(ilce)}.html", (il, ilce))
        if merkez and "Merkez" in ilceler:
            harita.setdefault(_temiz(il) + ".html", (il, "Merkez"))
    return harita


def populer_sayfalar_uret():
    """'Neler yenir?' sayfalarını `LocalRadar/data/iller/*.json` kaynağından yerel olarak derler (`rehber_uret.py`)."""
    if not depo_hazirla():
        print("Depo hazırlanamadı.")
        return
    if not depo_guncelle():
        return
    kaynak_sablon = os.path.join(g.SABLON_KLASORU, "populer.html")
    hedef_sablon = os.path.join(DEPO_KLASORU, "templates", "populer.html")
    os.makedirs(os.path.dirname(hedef_sablon), exist_ok=True)
    if os.path.isfile(kaynak_sablon):
        shutil.copyfile(kaynak_sablon, hedef_sablon)
    _, _, _ru = _depo_modulleri()
    _, il_say, ilce_say = _ru.derle(rehber_uret_aktif=False, populer_uret_aktif=True, indeks_guncelle=False)
    print(f"{il_say} il + {ilce_say} ilçe için 'Neler yenir?' sayfası üretildi (populer/ klasörü).")
    _git_json_gonder(["templates/populer.html"], "Neler yenir? şablonu güncellendi")


def eksik_illeri_listele():
    """Menü 6: 'Tüm İlçeler' rehberi henüz olmayan illeri ve her biri için taranmış/taranmamış ilçeleri yazar."""
    if not depo_hazirla():
        print("Depo hazırlanamadı.")
        return
    if not depo_guncelle():
        return
    ilce_listesi_yol = os.path.join(DEPO_KLASORU, "data", "ilce_listesi.json")
    if os.path.isfile(ilce_listesi_yol):
        with open(ilce_listesi_yol, encoding="utf-8") as fh:
            dosyalar = {r["f"].lower() for r in json.load(fh).get("rehberler", [])}
    else:
        klasor = os.path.join(DEPO_KLASORU, DEPO_ALT_KLASOR) if DEPO_ALT_KLASOR else DEPO_KLASORU
        dosyalar = {x.lower() for x in os.listdir(klasor)} if os.path.isdir(klasor) else set()
    eksik = [il for il in IL_ILCE if (_temiz(il) + "-Tum-Ilceler.html").lower() not in dosyalar]
    print(f"\n{len(IL_ILCE) - len(eksik)} ilin 'Tüm İlçeler' rehberi var, {len(eksik)} ilin yok.\n")
    for il in eksik:
        ilceler = IL_ILCE[il]
        var = [i for i in ilceler if any(d.startswith(_temiz(i).lower()) for d in dosyalar)]
        print(f"- {il}: {len(var)}/{len(ilceler)} ilçe taranmış" + (f" ({', '.join(var)})" if var else ""))
    if eksik:
        print("\nBunlar için gece taramasına 'İl/İlçe:15' satırı ekleyebilirsin (örn. " + f"{eksik[0]}/{IL_ILCE[eksik[0]][0]}:15)")


# ---------- tarama ----------
def alan_hesapla(il, ilce, km=None):
    if (il, ilce) in KONUM:
        e, b = KONUM[(il, ilce)]
        return e, b, (km or MIN_YARICAP_KM)
    if g.fold(ilce) in g.BILINEN_YERLER:
        e, b, r = g.BILINEN_YERLER[g.fold(ilce)]
        return e, b, (km or r)
    for _ in range(3):
        s = g.yer_bul(f"{ilce}, {il}", f"{ilce} ilçesi, {il}")
        if s:
            e, b, r = s
            r = km or max(r, MIN_YARICAP_KM)
            try:                                           # bulunan nokta ilçenin dışındaysa sınırdan düzelt
                at = _atayici()
                a2 = at.alan(il, ilce) if at else None
                if a2 and not at.icinde_mi(a2[3], e, b):
                    log(f"   UYARI: Haritadan bulunan nokta {ilce} sınırının dışında; ilçe sınırından merkez alınıyor.")
                    e, b = a2[0], a2[1]
                    r = km or min(25.0, max(MIN_YARICAP_KM, a2[2]))
            except Exception:
                pass
            return e, b, r
        time.sleep(10)
    return None


def bekle(dakika, bitis_mi):
    bitis = time.time() + dakika * 60
    while time.time() < bitis:
        if bitis_mi():
            return
        time.sleep(20)


def ilce_tara(il, ilce, slug, s, bitis_mi, km=None, *, on_complete=None):
    alan = alan_hesapla(il, ilce, km)
    if not alan:
        raise RuntimeError(f"'{ilce}, {il}' konumu bulunamadı.")
    enlem, boylam, r = alan
    alanlar = [(enlem, boylam, r, g.zoom_sec(r))]
    log(f"   Alan: {enlem:.4f}, {boylam:.4f} · yarıçap {r} km · {max(1, int(PARALEL_SAYISI))} pencere · tekrar önleme {TEKRAR_ONLEME_GUN} gün")

    kategoriler, bolumler, yemek_sadece = kategorileri_hazirla(s)
    if s.get("tumu"):
        log("   UYARI: Pencerede 'TÜMÜNÜ ARA' seçili; her ilçe çok uzun sürebilir.")

    g.HIZLI_YUKLEME = g.HIZLI_KAYDIRMA = bool(s.get("hizli", True))
    g.PARALEL = max(1, int(PARALEL_SAYISI))
    g.TEKRAR_ONLEME_GUN = max(0, int(TEKRAR_ONLEME_GUN))
    g.VERIMSIZ_ATLA = False

    ayar = dict(
        baslik=f"{ilce} · Local Radar", dosya=slug, il=il, ilce=ilce,
        merkez=alanlar[0][:2], yaricap=alanlar[0][2], alanlar=alanlar, bolgeler=[""],
        kategoriler=kategoriler, bolumler=bolumler,
        tam_tarama=True, bolme=bool(s.get("izgara", True)),
        sabit_izgara=bool(s.get("sabit_izgara")), hucre_km=sayi(s.get("hucre_km", 1.0), 1.0),
        kategori_esikleri=s.get("kategori_esikleri") or {},
        yemek_sadece=yemek_sadece,
        alisveris_acik=bool(s.get("alisveris") or s.get("tumu")),
    )
    g.esikleri_yukle(ayar)

    def ilerleme(i, n, m):
        if i % 10 == 1 or i == n:
            log(f"   [{i}/{n}] {m}")

    devam = None  # Continue only the exact matching job, otherwise start independently.
    atlanan = 0
    for deneme in range(len(ENGEL_BEKLEME_DAKIKA) + 2):
        try:
            return g.calistir(
                ayar, ilerleme, bitis_mi, birlestir=True,
                min_puan=sayi(s.get("puan", 0), 0.0), min_oy=sayi(s.get("oy", 0), 0, int),
                mahalle_aktif=bool(s.get("mahalle_bul", True)), ekranda_goster=EKRANDA_GOSTER,
                ham_kullan=None, devam=devam, on_complete=on_complete,
            )
        except RuntimeError as e:
            mesaj = str(e)
            engel = "blocking" in mesaj.lower() or "captcha" in mesaj.lower()
            if engel and g.PARALEL > 1 and not atlanan:
                g.PARALEL = 1
                atlanan = 1
                devam = True
                log("   Çoklu pencerede sorun çıktı: bekleme yapmadan tek pencereyle devam ediliyor.")
                continue
            if not engel or (deneme - atlanan) >= len(ENGEL_BEKLEME_DAKIKA):
                raise
            dk = ENGEL_BEKLEME_DAKIKA[deneme - atlanan]
            log(f"   Google engeli göründü. {dk} dakika beklenip kaldığı yerden devam edilecek.")
            telegram(f"⏸️ {ilce}: Google engeli çıktı, {dk} dakika bekleyip devam edecek.")
            bekle(dk, bitis_mi)
            if bitis_mi():
                return None
            devam = True
    return None


def uyku_engelle(ac):
    if os.name != "nt":
        return
    try:
        import ctypes
        ctypes.windll.kernel32.SetThreadExecutionState(0x80000000 | 0x00000001 | 0x00000002 if ac else 0x80000000)
    except Exception:
        pass


@scan_state.scan_lock()
def gece_calistir():
    with hepsi_ertele_kur() as enabled:
        return _gece_calistir(enabled)


def _gece_calistir(enabled):
    g.LOG = log
    bu_calismada_biten = 0
    ilceler = ilceleri_oku()
    durum = durum_oku()
    s = gui_ayarlari()

    bitis = None
    if BITIS_SAATI is not None:
        simdi = datetime.datetime.now()
        bitis = simdi.replace(hour=int(BITIS_SAATI), minute=0, second=0, microsecond=0)
        if bitis <= simdi:
            bitis += datetime.timedelta(days=1)
        log(f"Durma zamanı: {bitis:%d.%m %H:%M}")
    bitis_mi = lambda: bool(bitis and datetime.datetime.now() >= bitis)

    kalan = [(il, ilce, km) for il, ilce, km in ilceler if not bitti_mi(il, ilce, km, durum, s)]
    log(f"Sırada {len(kalan)} ilçe var (listede toplam {len(ilceler)}).")
    telegram(f"📡 Gece taraması başladı. Sırada {len(kalan)} ilçe var.")
    depo_ok = depo_hazirla()
    if not depo_ok:
        log("GitHub deposu hazır değil; taramalar yapılacak, yükleme sonra denenecek.")

    uyku_engelle(True)
    try:
        _birlesik_bekleyenleri_hazirla(durum)
        bekleyenleri_yukle(durum)
        for sira, (il, ilce, km) in enumerate(kalan, 1):
            if bitti_mi(il, ilce, km, durum, s):
                continue
            if bitis_mi():
                log("Sabah oldu, yeni ilçe başlatılmıyor.")
                break
            slug = slug_yap(ilce, il)
            anahtar = anahtar_yap(il, ilce, km)
            if km:
                log(f"━━ {ilce} ({il}) taraması başlıyor ━━  [yarıçap {km:g} km ile yeniden tarama]")
            else:
                log(f"━━ {ilce} ({il}) taraması başlıyor ━━")
            telegram(f"🔎 {ilce} ({il}) taraması başladı. [{sira}/{len(kalan)}]"
                     + (f" (yarıçap {km:g} km ile yeniden tarama)" if km else ""))
            def kaydet(ozet):
                # A failed night-state write must leave the journal resumable.
                saved = deepcopy(durum)
                if anahtar not in saved["bitenler"]:
                    saved["bitenler"].append(anahtar)
                saved["tarama_ayarlari"][anahtar] = gece_imzasi(il, ilce, km, s)
                approvals = saved.setdefault("tarama_onaylari", {})
                held = set(approvals.get(slug, {}).get("held", []))
                held.update(ozet.get("_held", []))
                scan_state.quarantine_sources(held)
                approvals[slug] = {
                    "key": anahtar, "receipt": ozet["receipt"], "settings": saved["tarama_ayarlari"][anahtar],
                    "held": sorted(held)}
                if not ozet.get("bos") and ozet["adet"] > ozet.get("inceleme", 0):
                    saved["yuklenmemis"][slug] = ozet["html"]
                    saved.setdefault("birlesik_bekleyen", {})[slug] = il
                else:
                    saved.get("birlesik_bekleyen", {}).pop(slug, None)
                durum_yaz(saved)
                if scan_state.read_json(scan_output.path(DURUM_DOSYASI)) != saved:
                    raise RuntimeError("Gece kaydı doğrulanamadı.")

            t0 = time.time()
            try:
                ozet = ilce_tara(il, ilce, slug, s, bitis_mi, km, on_complete=kaydet)
                if ozet:
                    durum = durum_oku()
            except Exception:
                if scan_output.pending():
                    raise
                log("   HATA, bu ilçe atlanıyor:\n" + traceback.format_exc())
                telegram(f"⚠️ {ilce} ({il}) taranırken hata oldu, atlandı. Ayrıntı gece_log.txt içinde.")
                continue
            if not ozet and bitis_mi():
                log(f"   {ilce} yarım kaldı; bir sonraki çalıştırmada devam edecek.")
                break
            if not ozet:
                log(f"   {ilce} için sonuç çıkmadı, atlanıyor.")
                continue
            bu_calismada_biten += 1
            if ozet.get("bos") or ozet["adet"] <= ozet.get("inceleme", 0):
                log(f"   {ilce} tamamlandı. Yayımlanabilir kayıt yok, mevcut rehber korunuyor.")
                continue
            log(f"   {ilce} bitti: {ozet['adet']} yer ({(time.time() - t0) / 3600:.1f} saat)")
            telegram(f"📍 {ilce} ({il}) taraması bitti: {ozet['adet']} yer, "
                     f"{(time.time() - t0) / 60:.0f} dakika sürdü. GitHub'a yükleniyor...")
            ADETLER[slug] = ozet["adet"]
            _birlesik_bekleyenleri_hazirla(durum)
            bekleyenleri_yukle(durum)
        bekleyenleri_yukle(durum)
        if HEPSI_SONUNDA_YENILE and bu_calismada_biten and not bitis_mi():
            try:
                log("HEPSİ dosyaları (local_radar_all.*) bir kere yenileniyor, birkaç dakika sürebilir...")
                g.HEPSI_URET = enabled
                g.MIN_PUAN = sayi(s.get("puan", 0), 0.0)
                g.MIN_OY = sayi(s.get("oy", 0), 0, int)
                n = g.hepsi_yenile({})
                log(f"HEPSİ dosyaları hazır ({n} yer).")
            except Exception:
                log("HEPSİ yenilenemedi (taramalar etkilenmedi):\n" + traceback.format_exc())
    finally:
        uyku_engelle(False)
    kalan_son = [i for l, i, k in ilceler if not bitti_mi(l, i, k, durum, s)]
    log(f"Bitti. Tamamlanan: {len(durum['bitenler'])} · Kalan: {len(kalan_son)}")
    telegram(f"🏁 Gece taraması bitti. Bu çalışmada {bu_calismada_biten} ilçe tamamlandı, listede kalan: {len(kalan_son)}.")
    if durum["yuklenmemis"]:
        log("Yüklenemeyen dosyalar var; bir sonraki çalıştırmada tekrar denenecek.")


def github_giris_testi():
    print("GitHub giriş testi. Bir tarayıcı penceresi açılırsa GitHub hesabınla giriş yap.\n")
    if not depo_hazirla(etkilesim=True):
        return
    dal = _depo_dogrula()
    if dal is None:
        return
    rc, out = git(["push", "--dry-run", "origin", f"HEAD:refs/heads/{dal}"], cwd=DEPO_KLASORU, etkilesim=True, zaman=300)
    print(out or "(çıktı yok)")
    print("\nBAŞARILI: giriş çalışıyor." if rc == 0 else "\nSORUN VAR: yukarıdaki mesajı bana gönder.")


def hepsini_sirayla():
    """Menü 10: 5 → 7 → 8'i sırayla çalıştırır. Biri hata verirse yazar ve sıradakine geçer. Bitince Telegram'a haber verir."""
    adimlar = [("Tüm İlçeler rehberleri", tum_illeri_birlestir),
               ("Rehber sayfalarını güncelleme", en_iyi_ekle_hepsine),
               ("'Neler yenir?' sayfaları", populer_sayfalar_uret)]
    sonuc = []
    for ad, fonk in adimlar:
        print(f"\n===== {ad} başlıyor =====")
        try:
            fonk()
            sonuc.append(f"✅ {ad}")
        except Exception:
            print(traceback.format_exc())
            sonuc.append(f"⚠️ {ad}: hata oldu (ayrıntı pencerede)")
    ozet = "Local Radar toplu işlem bitti:\n" + "\n".join(sonuc)
    print("\n" + ozet)
    try:
        telegram(ozet)
    except Exception:
        pass


def kurulum_menusu():
    print("\nKurulum ve testler\n")
    print("  1 = GitHub giriş testi (ilk kurulumda bir kere)")
    print("  2 = Telegram deneme mesajı")
    print("  3 = Telegram chat numaramı otomatik bul ve dosyaya yaz")
    print("  Enter = geri dön\n")
    sec = input("Seçim: ").strip()
    if sec == "1":
        github_giris_testi()
    elif sec == "2":
        telegram_testi()
    elif sec == "3":
        telegram_chat_id_bul()


def ilce_ata_raporu():
    """Menü 8: GitHub'daki rehber klasöründen mekanların gerçek ilçesini hesaplar, sadece rapor üretir."""
    try:
        import ilce_ata
    except Exception as e:
        print(f"ilce_ata.py bulunamadı ya da açılamadı: {e}\nBu dosya gece_tarama.py ile aynı klasörde olmalı.")
        return
    if not depo_hazirla():
        print("Depo hazırlanamadı.")
        return
    if not depo_guncelle():
        return
    klasor = os.path.join(DEPO_KLASORU, DEPO_ALT_KLASOR) if DEPO_ALT_KLASOR else DEPO_KLASORU
    try:
        ilce_ata.rapor(klasor, IL_ILCE, _ilce_dosya_haritasi(merkez=True), cikti_klasoru=KLASOR)
    except ImportError:
        print("Bir paket eksik. Komut satırına şunu yaz:  pip install shapely")
    except Exception:
        print("Rapor hatası:\n" + traceback.format_exc())


def _menu_goster():
    print("\nLocal Radar · Gece Taraması\n")
    print("  1 = Gece taramasını başlat")
    print("  2 = TÜM güncellemeleri yap (Tüm İlçeler rehberleri → rehber sayfaları → Neler yenir?) ve Telegram'a haber ver")
    print("  3 = Sadece 'Tüm İlçeler' birleşik rehberlerini oluştur")
    print("  4 = Sadece mevcut rehber sayfalarını güncelle")
    print("  5 = Sadece 'Neler yenir?' sayfalarını üret (iller + büyük ilçeler)")
    print("  6 = Eksik illeri listele (Tüm İlçeler rehberi olmayan iller)")
    print("  7 = Kurulum ve testler (GitHub giriş, Telegram)")
    print("  8 = İlçe ataması RAPORU (sınır verisini indirir, rehberlere HİÇBİR ŞEY yazmaz)")
    print("  9 = İlçe rehberlerini gerçek ilçelerine göre YENİDEN KUR (önce önizleme, sonra yükleme sorar)")
    print("  0 = Çıkış\n")


def _gece_calistir_guvenli():
    try:
        gece_calistir()
    except KeyboardInterrupt:
        log("Kullanıcı durdurdu.")
    except Exception:
        log("BEKLENMEYEN HATA:\n" + traceback.format_exc())


def main():
    if "--yayin-hedefi" in sys.argv:
        print(f"Yayın deposu: {GITHUB_DEPO or '(ayarlanmamış)'}")
        print(f"Yerel yayın klasörü: {DEPO_KLASORU}")
        print(f"Site adresi: {SITE_ADRESI or '(ayarlanmamış)'}")
        dal = _depo_dogrula()
        if dal is None:
            raise SystemExit(1)
        print(f"Yayın dalı: {dal} (origin); yerel hedef kontrolü başarılı. Yükleme yapılmadı.")
        return
    # Kısayol/zamanlanmış görev parametreleri: tek seferlik çalışır
    if "--baslat" in sys.argv:
        _gece_calistir_guvenli()
        return
    if "--giris" in sys.argv:
        github_giris_testi()
        input("\nKapatmak için Enter'a bas...")
        return
    # Normal kullanım: iş bitince menüye döner, 0 ile çıkılır
    while True:
        _menu_goster()
        secim = input("Seçim (0-9): ").strip()
        try:
            if secim == "0":
                return
            elif secim == "7":
                kurulum_menusu()
            elif secim == "8":
                ilce_ata_raporu()
            elif secim == "9":
                ilce_rehberlerini_duzelt()
            elif secim == "6":
                eksik_illeri_listele()
            elif secim == "5":
                populer_sayfalar_uret()
            elif secim == "4":
                en_iyi_ekle_hepsine()
            elif secim == "3":
                tum_illeri_birlestir()
            elif secim == "2":
                hepsini_sirayla()
            elif secim == "1":
                _gece_calistir_guvenli()
            else:
                print("Geçersiz seçim, 0-9 arası bir sayı yaz.")
        except KeyboardInterrupt:
            print("\nDurduruldu.")
        except Exception:
            print("HATA:\n" + traceback.format_exc())
        print("\n" + "-" * 50)


if __name__ == "__main__":
    main()
