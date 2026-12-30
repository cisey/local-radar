# -*- coding: utf-8 -*-
"""Local Radar — sabitler, dosya yolları, çalışma zamanı ayarları ve atomik I/O yardımcıları."""
import glob
import json
import os
import shutil
import time
import tempfile

# ======================= ÇALIŞMA ZAMANI AYARLARI =======================
SECIM = "nizip"
MIN_PUAN = 0
MIN_OY = 0
EKRANDA_GOSTER = True
MAHALLE_BUL = True
IZGARA_AKTIF = True
SABIT_IZGARA = False
HUCRE_KM = 1.0
MAHALLE_TAKMA_AD = {"Fatih Sultan Mehmet": "Fatih Sultan"}
YENI_GUN = 30
LOG = print
SURUM = "2026-12-30-v2.0.4-LocalRadar"

# Tarama ve performans ayarları (GUI ve gece_tarama tarafından çalışma zamanında güncellenebilir)
ARA_KAYIT_SIKLIGI = 5
DOLU_ESIK = 100
MAKS_YIGIN = 1500
HIZLI_YUKLEME = True
HIZLI_KAYDIRMA = True
PARALEL = 1
TEKRAR_ONLEME_GUN = 0
VERIMSIZ_ATLA = False
YOKLAMA_ESIK_ARAMA = 8
ALAN_DISI_ORAN = 0.8
SINIR_ONBELLEK_BASARILI_GUN = 365
SINIR_ONBELLEK_HATA_GUN = 2
SINIR_MAKS_DERECE = 1.0
SON_ISARETLERI = ("sonuna ulastiniz", "end of the list", "reached the end")
HEPSI_URET = False

# ======================= DOSYA ADLAR ve YOLLAR =======================
DOSYA_HAVUZ = "pool.json"
DOSYA_MAHALLE_ONBELLEK = "neighborhood_cache.json"
DOSYA_MANUEL = "manual_places.json"
DOSYA_SECICI = "working_selectors.json"
DOSYA_DEFTER = "scan_ledger.json"
DOSYA_HAM_HAVUZ = "raw_pool.json"
DOSYA_VERIM = "keyword_efficiency.json"
DOSYA_SINIR = "neighborhood_boundaries.json"
DOSYA_AYARLAR = "settings.json"
DOSYA_PROFILLER = "profiles.json"
DOSYA_HATA_LOG = "error_log.txt"
DOSYA_ELENENLER = "excluded_places.csv"
DOSYA_VERIM_RAPOR = "efficiency_report.txt"
DOSYA_TANI = "diagnostic"
DOSYA_TARAMA_HATA = "scan_error.png"

KLASOR_CIKTILAR = "output"
DOSYA_HEPSI_CSV = "local_radar_all.csv"
DOSYA_HEPSI_XLSX = "local_radar_all.xlsx"
DOSYA_HEPSI_JSON = "local_radar_all.json"
DOSYA_HEPSI_HTML = "local_radar_all.html"
DOSYA_HEPSI_HTML_SADE = "local_radar_all.html"
DOSYA_HEPSI_KML = "local_radar_all.kml"

KLASOR_TARAMA_JSON = "tarama_json"
DOSYA_HAM_PREFIX = KLASOR_TARAMA_JSON + "/raw_"
DOSYA_ARA_KAYIT_PREFIX = KLASOR_TARAMA_JSON + "/scan_resume_"

# Geriye dönük iç takma adlar
HAVUZ = DOSYA_HAVUZ
ONBELLEK_DOSYASI = DOSYA_MAHALLE_ONBELLEK
MANUEL_DOSYASI = DOSYA_MANUEL
SECICI_DOSYASI = DOSYA_SECICI
DEFTER = DOSYA_DEFTER
HAM_HAVUZ = DOSYA_HAM_HAVUZ
VERIM_DOSYASI = DOSYA_VERIM
SINIR_DOSYASI = DOSYA_SINIR

# Paylaşılan oturum durumları
KATEGORI_ESIKLERI = {}
SINIRLAR = []
MAHALLE_ISTATISTIK = {"sinir": 0, "adres": 0, "internet": 0, "yok": 0}
_SINIR_OTURUM_HATA = False

# Kök klasör ve şablon klasörü
PROJE_KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SABLON_KLASORU = os.path.join(PROJE_KOK, "templates")


# ======================= ATOMİK I/O ve TARİH YARDIMCILARI =======================
def _atomik_metin(yol, icerik):
    klasor = os.path.dirname(yol) or "."
    os.makedirs(klasor, exist_ok=True)
    gecici = yol + ".tmp"
    with open(gecici, "w", encoding="utf-8") as f:
        f.write(icerik)
    os.replace(gecici, yol)


def _atomik_json(yol, veri, indent=None):
    """Önce geçici dosyaya yazar, sonra yerine koyar: yazma yarıda kesilirse eski dosya bozulmaz."""
    klasor = os.path.dirname(yol) or "."
    os.makedirs(klasor, exist_ok=True)
    gecici = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=klasor,
                                         prefix=".radar-", suffix=".tmp", delete=False) as f:
            gecici = f.name
            json.dump(veri, f, ensure_ascii=False, indent=indent, allow_nan=False)
            f.flush()
            os.fsync(f.fileno())
        os.replace(gecici, yol)
        gecici = None
    finally:
        if gecici is not None:
            try:
                os.unlink(gecici)
            except FileNotFoundError:
                pass


def _json_oku(yol, varsayilan):
    try:
        with open(yol, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return varsayilan


def _json_yaz(yol, veri):
    try:
        _atomik_json(yol, veri)
    except Exception:
        pass


def _gun_farki(tarih):
    try:
        return (time.time() - time.mktime(time.strptime(tarih, "%Y-%m-%d"))) / 86400.0
    except Exception:
        return 1e9


def json_eskileri_tasi():
    """Ana klasördeki eski raw_*.json ve scan_resume_*.json dosyalarını tarama_json klasörüne taşır."""
    n = 0
    try:
        for desen in ("raw_*.json", "scan_resume_*.json"):
            for yol in glob.glob(desen):
                if yol == DOSYA_HAM_HAVUZ:
                    continue
                hedef = os.path.join(KLASOR_TARAMA_JSON, os.path.basename(yol))
                if os.path.exists(hedef):
                    continue
                os.makedirs(KLASOR_TARAMA_JSON, exist_ok=True)
                shutil.move(yol, hedef)
                n += 1
    except Exception:
        pass
    return n
