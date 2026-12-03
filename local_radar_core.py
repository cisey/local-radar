# -*- coding: utf-8 -*-
"""Local Radar — geriye dönük uyumluluk cephesi (facade).

Çekirdek motor artık `local_radar/` paketi altında 8 modüle bölünmüştür:
  config, text, classify, geo, storage, render, scraper, pipeline

Bu dosya eski `import local_radar_core as g` çağrılarını (GUI, gece_tarama,
testler ve LocalRadar betikleri) tek satır kırılmadan destekler; çalışma
zamanı atamalarını (`g.PARALEL = 2`, `g.LOG = ...`, `g.html_yaz = ...`)
canlı olarak ilgili alt modüle yönlendirir.
"""
import os
import sys
import types

_KOK = os.path.dirname(os.path.abspath(__file__))
if _KOK not in sys.path:
    sys.path.insert(0, _KOK)

from local_radar import classify, config, geo, pipeline, render, scraper, storage, text

_MODULLER = (pipeline, scraper, render, storage, geo, classify, text, config)

# Çalışma zamanında dışarıdan değiştirilebilen / sarmalanabilen canlı öznitelikler
_CANLI_HEDEF = {
    # config çalışma zamanı bayrakları
    "SECIM": config, "MIN_PUAN": config, "MIN_OY": config, "EKRANDA_GOSTER": config,
    "MAHALLE_BUL": config, "IZGARA_AKTIF": config, "SABIT_IZGARA": config, "HUCRE_KM": config,
    "MAHALLE_TAKMA_AD": config, "YENI_GUN": config, "LOG": config, "SURUM": config,
    "ARA_KAYIT_SIKLIGI": config, "DOLU_ESIK": config, "MAKS_YIGIN": config,
    "HIZLI_YUKLEME": config, "HIZLI_KAYDIRMA": config, "PARALEL": config,
    "TEKRAR_ONLEME_GUN": config, "VERIMSIZ_ATLA": config, "YOKLAMA_ESIK_ARAMA": config,
    "ALAN_DISI_ORAN": config, "HEPSI_URET": config, "KATEGORI_ESIKLERI": config,
    "SINIRLAR": config, "MAHALLE_ISTATISTIK": config, "_SINIR_OTURUM_HATA": config,
    # gece_tarama.hepsi_ertele_kur() tarafından sarmalanabilen dışa aktarım fonksiyonları
    "csv_yaz": storage, "xlsx_yaz": storage, "json_yaz": storage, "kml_yaz": storage,
    "html_yaz": render,
}

# Sabit ve fonksiyonları cephe isim alanına aktar (canlı anahtarlar hariç; onlar __getattr__ ile okunur)
_EXPORT_ADLARI = set(_CANLI_HEDEF)
for _m in reversed(_MODULLER):
    for _ad, _val in vars(_m).items():
        if _ad.startswith("__") or _ad in _CANLI_HEDEF:
            continue
        if isinstance(_val, types.ModuleType):
            continue
        globals()[_ad] = _val
        _EXPORT_ADLARI.add(_ad)


def __getattr__(ad):
    hedef = _CANLI_HEDEF.get(ad)
    if hedef is not None:
        return getattr(hedef, ad)
    for m in _MODULLER:
        if hasattr(m, ad):
            return getattr(m, ad)
    raise AttributeError(f"module {__name__!r} has no attribute {ad!r}")


def __dir__():
    return sorted(_EXPORT_ADLARI)


class _CepheModulu(types.ModuleType):
    def __setattr__(self, ad, deger):
        hedef = _CANLI_HEDEF.get(ad)
        if hedef is not None:
            setattr(hedef, ad, deger)
            return
        super().__setattr__(ad, deger)


_bu = sys.modules.get(__name__)
if _bu is not None:
    _bu.__class__ = _CepheModulu


if __name__ == "__main__":
    pipeline.main()
