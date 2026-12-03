# -*- coding: utf-8 -*-
"""Local Radar — uçtan uca tarama, kayıt hazırlama, havuz yenileme ve CLI girişi."""
import csv
import json
import os
import time

from . import config, render, scraper, storage
from .classify import (
    ANA,
    BOLUMLER,
    DIGER,
    GEZI,
    YEMEK,
    YEMEK_BOLUMLER,
    esik_al,
    esik_uygula,
    esikleri_yukle,
    siniflandir,
)
from .geo import koordinat, mahalle_bul, mesafe_km, sinirlari_hazirla
from .text import bilgi_ayikla, fold, kapali_mi, puan_oy

YERLER = {
    "nizip": dict(
        baslik="Nizip · Local Radar", dosya="nizip", ilce="Nizip", merkez=(37.0108, 37.7952),
        yaricap=10, bolgeler=["Nizip Gaziantep"], kategoriler=YEMEK + GEZI + DIGER, bolumler=BOLUMLER,
    ),
    "gaziantep": dict(
        baslik="Gaziantep · Local Radar", dosya="gaziantep", ilce="Gaziantep", merkez=(37.0662, 37.3833),
        yaricap=15, bolgeler=["Şahinbey Gaziantep", "Şehitkamil Gaziantep", "Gaziantep Kalesi çevresi"],
        kategoriler=YEMEK + GEZI, bolumler=YEMEK_BOLUMLER + ["Gezilecek yerler"],
    ),
}


def kayitlari_hazirla(kartlar, ayar, min_puan=None, min_oy=None, mahalle_aktif=None, durdur=lambda: False):
    if min_puan is None:
        min_puan = config.MIN_PUAN
    if min_oy is None:
        min_oy = config.MIN_OY
    if mahalle_aktif is None:
        mahalle_aktif = config.MAHALLE_BUL

    onbellek = config._json_oku(config.ONBELLEK_DOSYASI, {})
    alanlar = ayar.get("alanlar") or [(ayar["merkez"][0], ayar["merkez"][1], ayar["yaricap"], None)]
    esikler = esikleri_yukle(ayar)

    adaylar, puansiz, kapali = [], 0, 0
    elenen = []
    for k in kartlar:
        ad0 = (k.get("ad") or "").strip()
        if kapali_mi(k.get("metin", "")):
            kapali += 1
            elenen.append((ad0, "", "", "kalıcı olarak kapalı"))
            continue

        puan_ham, oy_ham = puan_oy(k.get("yildiz", ""), k.get("metin", ""))
        puan_var = puan_ham is not None and oy_ham is not None
        puan = float(puan_ham or 0.0)
        oy = int(oy_ham or 0)

        lat, lon = koordinat(k.get("link", ""))
        if lat is not None and not any(mesafe_km((a[0], a[1]), (lat, lon)) <= a[2] for a in alanlar):
            elenen.append((ad0, puan if puan_var else "", oy if puan_var else "", "seçilen alanın dışında"))
            continue

        tur, adres, fiyat = bilgi_ayikla(k.get("metin", ""))
        bolum, grup = siniflandir(k.get("ad", ""), tur, fiyat)
        esik_grup = bolum if ANA.get(bolum, "Diğer") == "Yemek" else grup
        mp, mo, puansiz_izin = esik_al(esik_grup, min_puan, min_oy, esikler)

        if not puan_var:
            puansiz += 1
            if not puansiz_izin:
                elenen.append((ad0, "", "", "puan/yorum okunamadı"))
                continue
            puan, oy = 0.0, 0
        elif puan < mp or oy < mo:
            elenen.append((ad0, puan, oy, f"eşiğin altında (en az {mp} puan / {mo} yorum)"))
            continue

        if bolum not in ayar["bolumler"]:
            elenen.append((ad0, puan if puan_var else "", oy if puan_var else "", f"seçili kategorilerde değil ({bolum})"))
            continue

        adaylar.append((k, puan, oy, lat, lon, tur, adres, fiyat, bolum, grup, not puan_var))

    config.LOG(f"[Core version {config.SURUM}] {len(kartlar)} cards processed, {len(adaylar)} passed filters.")
    ozet_n = {}
    for _, _, _, neden in elenen:
        anahtar = neden.split(" (")[0]
        ozet_n[anahtar] = ozet_n.get(anahtar, 0) + 1
    if ozet_n:
        config.LOG("Exclusion reasons: " + " · ".join(f"{n}: {s}" for n, s in sorted(ozet_n.items(), key=lambda x: -x[1])))
    if kapali:
        config.LOG(f"{kapali} permanently closed places excluded")
    puansiz_listede = sum(1 for a in adaylar if a[-1])
    if puansiz:
        config.LOG(f"Rating/review unreadable: {puansiz} · added as no-rating: {puansiz_listede}")
    try:
        with open(config.DOSYA_ELENENLER, "w", newline="", encoding="utf-8-sig") as f:
            w = csv.writer(f)
            w.writerow(["Yer", "Puan", "Yorum", "Neden elendi"])
            w.writerows(elenen)
    except Exception:
        pass

    if mahalle_aktif and adaylar:
        sinirlari_hazirla(ayar.get("alanlar"))

    kayitlar = []
    for i, (k, puan, oy, lat, lon, tur, adres, fiyat, bolum, grup, puansiz_mi) in enumerate(adaylar, 1):
        if durdur():
            config.LOG("   ⏹ Kullanıcı tarafından durduruldu (kalan yerler mahallesiz eklenecek).")
            mahalle_aktif = False
        if mahalle_aktif and i % 10 == 0:
            config.LOG(f"   Neighborhood lookup: {i}/{len(adaylar)}")
        if puansiz_mi:
            skor = 0.0
        else:
            w_ = max(min_oy, 10)
            skor = (oy / (oy + w_)) * puan + (w_ / (oy + w_)) * 4.0
        kayitlar.append({
            "Yer": k.get("ad", "").strip(), "İlçe": ayar.get("ilce", ""),
            "Mahalle": mahalle_bul(adres, lat, lon, onbellek, mahalle_aktif),
            "Bölüm": bolum, "Grup": grup, "Puan": puan, "Yorum Sayısı": oy,
            "Güvenilir Skor": round(skor, 3), "_puansiz": puansiz_mi,
            "Tür": tur, "Fiyat": fiyat, "Adres": adres,
            "Enlem": lat, "Boylam": lon,
            "Harita Linki": (k.get("link", "") or "").split("?")[0],
        })

    if mahalle_aktif and adaylar:
        m_ = config.MAHALLE_ISTATISTIK
        config.LOG(
            f"Neighborhood source: boundaries {m_['sinir']} · address text {m_['adres']} · "
            f"internet {m_['internet']} · not found {m_['yok']}"
        )
    elif adaylar:
        config.LOG("   ⏹ Mahalle araması kullanıcı tarafından durduruldu.")

    benzersiz = {}
    for r in kayitlar:
        if r["Enlem"] is not None:
            anahtar = (fold(r["Yer"]), round(r["Enlem"], 3), round(r["Boylam"], 3))
        else:
            anahtar = (fold(r["Yer"]), r["Mahalle"])
        mevcut = benzersiz.get(anahtar)
        if not mevcut:
            benzersiz[anahtar] = r
            continue
        if float(r.get("Güvenilir Skor", 0) or 0) > float(mevcut.get("Güvenilir Skor", 0) or 0):
            benzersiz[anahtar] = r

    kayitlar = esik_uygula(list(benzersiz.values()), min_puan, min_oy, esikler=esikler)
    return kayitlar, puansiz


def hepsi_yenile(ayar=None):
    if not config.HEPSI_URET:
        return 0
    ayar = ayar or {}
    hepsi = sorted(storage.havuz_yukle().values(), key=lambda x: -x.get("Güvenilir Skor", 0))
    storage.manuel_ekle(hepsi, ayar, config.MIN_OY, ilce_filtre=False)
    hepsi = esik_uygula(hepsi, config.MIN_PUAN, config.MIN_OY, esikler=config.KATEGORI_ESIKLERI)
    if not hepsi:
        return 0
    ilceler = sorted({r.get("İlçe", "") for r in hepsi if r.get("İlçe")})
    a2 = dict(ayar, baslik="Local Radar" + (" · " + ", ".join(ilceler) if ilceler else ""))
    storage.csv_yaz(hepsi, config.DOSYA_HEPSI_CSV, storage.HAVUZ_ALANLAR)
    storage.xlsx_yaz(hepsi, config.DOSYA_HEPSI_XLSX, storage.HAVUZ_ALANLAR)
    storage.json_yaz(hepsi, config.DOSYA_HEPSI_JSON, storage.HAVUZ_ALANLAR)
    render.html_yaz(hepsi, a2, config.DOSYA_HEPSI_HTML)
    storage.kml_yaz(hepsi, config.DOSYA_HEPSI_KML)
    return len(hepsi)


def calistir(ayar, ilerleme=lambda i, n, m: print(f"[{i}/{n}] {m}"), durdur=lambda: False,
             birlestir=True, min_puan=None, min_oy=None, mahalle_aktif=None,
             ekranda_goster=None, ham_kullan=None, devam=False):
    if min_puan is None:
        min_puan = config.MIN_PUAN
    if min_oy is None:
        min_oy = config.MIN_OY
    if mahalle_aktif is None:
        mahalle_aktif = config.MAHALLE_BUL
    if ekranda_goster is None:
        ekranda_goster = config.EKRANDA_GOSTER

    ham_yolu = f"{config.DOSYA_HAM_PREFIX}{ayar['dosya']}.json"
    if ham_kullan:
        config.LOG(f"Scan skipped, reading raw data: {ham_kullan}")
        try:
            with open(ham_kullan, encoding="utf-8") as f:
                kartlar = json.load(f)
            if isinstance(kartlar, dict):
                kartlar = list(kartlar.get("tum", {}).values())
        except Exception as e:
            raise RuntimeError(f"Raw data could not be read: {e}")
        tum = {k["link"]: k for k in kartlar}
    else:
        tum = scraper.tara(ayar, ilerleme, durdur, ekranda_goster, devam)
        if not tum:
            return None
        try:
            config._atomik_json(ham_yolu, list(tum.values()))
            config.LOG(f"Raw data saved: {ham_yolu} (you can re-process without scanning)")
        except Exception:
            pass
    if not tum:
        return None

    config.LOG("\n📡 Local Radar · Preparing results...")
    kayitlar, puansiz = kayitlari_hazirla(tum.values(), ayar, min_puan, min_oy, mahalle_aktif, durdur=durdur)
    storage.manuel_ekle(kayitlar, ayar, min_oy, ilce_filtre=True)
    kayitlar = esik_uygula(kayitlar, min_puan, min_oy, esikler=config.KATEGORI_ESIKLERI)

    if tum and puansiz / len(tum) > 0.5:
        config.LOG("WARNING: More than half of places had unreadable ratings; Google structure may have changed.")

    yeni = guncellenen = kayip = 0
    if birlestir:
        _, yeni, guncellenen, kayip = storage.havuz_birlestir(
            kayitlar, ayar, tam_tarama=bool(ayar.get("tam_tarama")) and not ham_kullan
        )

    klasor = os.path.join(config.KLASOR_CIKTILAR, time.strftime("%Y%m%d_%H%M") + "_" + ayar["dosya"])
    os.makedirs(klasor, exist_ok=True)
    slug = ayar["dosya"]
    csv_yolu = os.path.join(klasor, f"{slug}_places.csv")
    xlsx_yolu = os.path.join(klasor, f"{slug}_places.xlsx")
    yemek_sadece = bool(ayar.get("yemek_sadece"))
    alisveris_acik = bool(ayar.get("alisveris_acik", True))
    html_yolu = os.path.join(klasor, f"{slug}.html")
    kml_yolu = os.path.join(klasor, f"{slug}_places.kml")
    json_yolu = os.path.join(klasor, f"{slug}_places.json")

    storage.csv_yaz(kayitlar, csv_yolu, storage.HAVUZ_ALANLAR)
    storage.xlsx_yaz(kayitlar, xlsx_yolu, storage.HAVUZ_ALANLAR)
    storage.json_yaz(kayitlar, json_yolu, storage.HAVUZ_ALANLAR)
    render.html_yaz(kayitlar, ayar, html_yolu, yemek_sadece=yemek_sadece, alisveris_acik=alisveris_acik)
    storage.kml_yaz(kayitlar, kml_yolu)

    ozet = {
        "csv": os.path.abspath(csv_yolu), "xlsx": os.path.abspath(xlsx_yolu),
        "json": os.path.abspath(json_yolu), "html": os.path.abspath(html_yolu),
        "html_sade": os.path.abspath(html_yolu), "kml": os.path.abspath(kml_yolu),
        "ham": os.path.abspath(ham_yolu), "klasor": os.path.abspath(klasor),
        "okunan": len(tum), "puansiz": puansiz, "adet": len(kayitlar),
        "yeni": yeni, "guncellenen": guncellenen, "kayip": kayip,
    }

    if birlestir and config.HEPSI_URET:
        hepsi = sorted(storage.havuz_yukle().values(), key=lambda x: -x["Güvenilir Skor"])
        storage.manuel_ekle(hepsi, ayar, min_oy, ilce_filtre=False)
        hepsi = esik_uygula(hepsi, min_puan, min_oy, esikler=config.KATEGORI_ESIKLERI)
        ilceler = sorted({r.get("İlçe", "") for r in hepsi if r.get("İlçe")})
        a2 = dict(ayar, baslik="Local Radar" + (" · " + ", ".join(ilceler) if ilceler else ""))
        storage.csv_yaz(hepsi, config.DOSYA_HEPSI_CSV, storage.HAVUZ_ALANLAR)
        storage.xlsx_yaz(hepsi, config.DOSYA_HEPSI_XLSX, storage.HAVUZ_ALANLAR)
        storage.json_yaz(hepsi, config.DOSYA_HEPSI_JSON, storage.HAVUZ_ALANLAR)
        render.html_yaz(hepsi, a2, config.DOSYA_HEPSI_HTML)
        storage.kml_yaz(hepsi, config.DOSYA_HEPSI_KML)
        ozet.update(
            hepsi_csv=os.path.abspath(config.DOSYA_HEPSI_CSV),
            hepsi_xlsx=os.path.abspath(config.DOSYA_HEPSI_XLSX),
            hepsi_json=os.path.abspath(config.DOSYA_HEPSI_JSON),
            hepsi_html=os.path.abspath(config.DOSYA_HEPSI_HTML),
            hepsi_html_sade=os.path.abspath(config.DOSYA_HEPSI_HTML),
            hepsi_kml=os.path.abspath(config.DOSYA_HEPSI_KML),
            toplam=len(hepsi),
        )

    return ozet


def main():
    ozet = calistir(YERLER[config.SECIM])
    if not ozet:
        print("\nNo places were read. Check the messages above.")
        return
    print("\n📡 LOCAL RADAR · Scan complete")
    print(f"   {ozet['okunan']} places read. {ozet['adet']} passed filters.")
    print(f"   New: {ozet['yeni']}  |  Updated: {ozet['guncellenen']}  |  No longer visible: {ozet.get('kayip', 0)}")
    print(f"   Scan folder : {ozet['klasor']}")
    if ozet.get("hepsi_html"):
        print(f"   Combined guide ({ozet['toplam']} places): {ozet['hepsi_html']}")
