# -*- coding: utf-8 -*-
"""Local Radar — uçtan uca tarama, kayıt hazırlama, havuz yenileme ve CLI girişi."""
import csv
import tempfile
import os
import time

from . import config, render, scan_state, scraper, storage
from .classify import (
    ANA,
    _tekrarsiz,
    harita_linki,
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
from .text import bilgi_ayikla, kapali_mi, puan_oy

YERLER = {
    "nizip": dict(
        baslik="Nizip · Local Radar", dosya="nizip", il="Gaziantep", ilce="Nizip", merkez=(37.0108, 37.7952),
        yaricap=10, bolgeler=["Nizip Gaziantep"], kategoriler=YEMEK + GEZI + DIGER, bolumler=BOLUMLER,
    ),
    "gaziantep": dict(
        baslik="Gaziantep · Local Radar", dosya="gaziantep", il="Gaziantep", ilce="Gaziantep", merkez=(37.0662, 37.3833),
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
    sources, conflicts = {}, set()
    elenen = []
    for k in kartlar:
        ad0 = (k.get("ad") or "").strip()
        tur, adres, fiyat = bilgi_ayikla(k.get("metin", ""))
        link = harita_linki(k.get("link") or "")
        identity = (ad0, tur, adres)
        if link and sources.setdefault(link, identity) != identity:
            conflicts.add(link)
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
            "Yer": k.get("ad", "").strip(), "İl": ayar.get("il", ""), "İlçe": ayar.get("ilce", ""),
            "Mahalle": mahalle_bul(adres, lat, lon, onbellek, mahalle_aktif),
            "Bölüm": bolum, "Grup": grup, "Puan": puan, "Yorum Sayısı": oy,
            "Güvenilir Skor": round(skor, 3), "_puansiz": puansiz_mi,
            "Tür": tur, "Fiyat": fiyat, "Adres": adres,
            "Enlem": lat, "Boylam": lon,
            "Harita Linki": harita_linki(k.get("link", "") or ""),
        })
        if kayitlar[-1]["Harita Linki"] in conflicts:
            kayitlar[-1]["İnceleme"] = storage.SOURCE_CONFLICT
        elif lat is None or lon is None:
            kayitlar[-1]["İnceleme"] = "Konum eksik veya geçersiz"

    if mahalle_aktif and adaylar:
        m_ = config.MAHALLE_ISTATISTIK
        config.LOG(
            f"Neighborhood source: boundaries {m_['sinir']} · address text {m_['adres']} · "
            f"internet {m_['internet']} · not found {m_['yok']}"
        )
    elif adaylar:
        config.LOG("   ⏹ Mahalle araması kullanıcı tarafından durduruldu.")

    benzersiz = _tekrarsiz(kayitlar, "Güvenilir Skor", "Harita Linki")
    kayitlar = esik_uygula(benzersiz, min_puan, min_oy, esikler=esikler)
    return kayitlar, puansiz


@scan_state.scan_lock()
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
             ekranda_goster=None, ham_kullan=None, devam=False, *, on_complete=None):
    if min_puan is None:
        min_puan = config.MIN_PUAN
    if min_oy is None:
        min_oy = config.MIN_OY
    if mahalle_aktif is None:
        mahalle_aktif = config.MAHALLE_BUL
    if ekranda_goster is None:
        ekranda_goster = config.EKRANDA_GOSTER

    options = (min_puan, min_oy, mahalle_aktif, birlestir)
    if ham_kullan:
        with scan_state.scan_lock():
            tum, legacy = scan_state.raw_cards(ham_kullan, ayar)
            if legacy:
                config.LOG("Unscoped raw data: local preview only, no pool update.")
            return _sonuclar(tum, ayar, durdur, ham_kullan, birlestir and not legacy,
                             min_puan, min_oy, mahalle_aktif, ham=True, preview=legacy)

    with scraper.tarama_oturumu(ayar, devam, options) as session:
        tum = scraper.tara(ayar, ilerleme, durdur, ekranda_goster, devam, oturum=session)
        if not session.complete or durdur():
            config.LOG("Scan paused. Resume with the same settings to keep the saved cards.")
            return None
        ham_yolu = f"{config.DOSYA_HAM_PREFIX}{ayar['dosya']}.json"
        scan_state.save_raw(ham_yolu, ayar, session)
        config.LOG(f"Raw data saved: {ham_yolu} (you can re-process without scanning)")
        ozet = _sonuclar(tum, ayar, durdur, ham_yolu, birlestir,
                         min_puan, min_oy, mahalle_aktif)
        if durdur() or ozet is None:
            return None
        ozet.update(scope=session.scope, searches=len(session.done))
        if on_complete:
            on_complete(ozet)
        session.finish()
        return ozet


def _sonuclar(tum, ayar, durdur, ham_yolu, birlestir, min_puan, min_oy, mahalle_aktif,
              ham=False, preview=False):
    if not tum:
        return {"bos": True, "okunan": 0, "adet": 0, "ham": os.path.abspath(ham_yolu),
                "yeni": 0, "guncellenen": 0, "kayip": 0, "puansiz": 0}

    config.LOG("\n📡 Local Radar · Preparing results...")
    kayitlar, puansiz = kayitlari_hazirla(tum.values(), ayar, min_puan, min_oy, mahalle_aktif, durdur=durdur)
    if durdur():
        return None
    storage.manuel_ekle(kayitlar, ayar, min_oy, ilce_filtre=True)
    kayitlar = esik_uygula(kayitlar, min_puan, min_oy, esikler=config.KATEGORI_ESIKLERI)

    if tum and puansiz / len(tum) > 0.5:
        config.LOG("WARNING: More than half of places had unreadable ratings; Google structure may have changed.")

    yeni = guncellenen = kayip = 0
    if birlestir:
        _, yeni, guncellenen, kayip = storage.havuz_birlestir(
            kayitlar, ayar, tam_tarama=bool(ayar.get("tam_tarama")) and not ham
        )

    root = config.KLASOR_CIKTILAR
    if preview:
        root = os.path.join(root, "legacy-preview")
    slug = ayar["dosya"]
    os.makedirs(root, exist_ok=True)
    klasor = os.path.join(root, time.strftime("%Y%m%d_%H%M") + "_" + slug)
    if os.path.exists(klasor):
        klasor += f"__{time.time_ns()}"

    # The night queue only sees a folder after every requested export returned.
    with tempfile.TemporaryDirectory(dir=root, prefix=".pending-") as stage:
        files = {"csv": f"{slug}_places.csv", "xlsx": f"{slug}_places.xlsx",
                 "json": f"{slug}_places.json", "html": f"{slug}.html", "kml": f"{slug}_places.kml"}
        paths = {k: os.path.join(stage, name) for k, name in files.items()}
        storage.csv_yaz(kayitlar, paths["csv"], storage.HAVUZ_ALANLAR)
        storage.xlsx_yaz(kayitlar, paths["xlsx"], storage.HAVUZ_ALANLAR)
        storage.json_yaz(kayitlar, paths["json"], storage.HAVUZ_ALANLAR)
        mapped = [row for row in kayitlar if not row.get("İnceleme")]
        render.html_yaz(mapped, ayar, paths["html"], yemek_sadece=bool(ayar.get("yemek_sadece")),
                        alisveris_acik=bool(ayar.get("alisveris_acik", True)))
        storage.kml_yaz(mapped, paths["kml"])
        if durdur():
            return None
        os.rename(stage, klasor)

    ozet = {
        **{k: os.path.abspath(os.path.join(klasor, name)) for k, name in files.items()},
        "html_sade": os.path.abspath(os.path.join(klasor, files["html"])),
        "ham": os.path.abspath(ham_yolu), "klasor": os.path.abspath(klasor),
        "okunan": len(tum), "puansiz": puansiz, "adet": len(kayitlar),
        "inceleme": len(kayitlar) - len(mapped),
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
    if ozet.get("bos"):
        print("Scan complete. No cards found. Saved an empty raw result.")
        return
    print("\n📡 LOCAL RADAR · Scan complete")
    print(f"   {ozet['okunan']} places read. {ozet['adet']} passed filters.")
    print(f"   New: {ozet['yeni']}  |  Updated: {ozet['guncellenen']}  |  No longer visible: {ozet.get('kayip', 0)}")
    print(f"   Scan folder : {ozet['klasor']}")
    if ozet.get("hepsi_html"):
        print(f"   Combined guide ({ozet['toplam']} places): {ozet['hepsi_html']}")
