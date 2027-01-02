# -*- coding: utf-8 -*-
"""Local Radar — temiz şablon tabanlı HTML rehber ve 'Neler yenir?' üreticisi."""
import html
import json
import math
import os
import re
import time

from . import config
from .classify import (
    ALT_SIRA,
    ANA,
    BALIK_ALT,
    POPULER_KATEGORILER,
    POPULER_KISA,
    POPULER_MIN_PUAN,
    YEMEK_ALT_SIRA,
    _LEZZET,
    _tekrarsiz,
    balik_mi,
    yemek_alt,
    yemek_disi_mi,
)
from .export_safety import allowed_maps_url
from .storage import _yeni_mi, map_rows
from .text import _PUA, _ek_de, _ek_e, _populer_anahtar, _zincir_mi, fold

_SABLON_KLASORU = config.SABLON_KLASORU
_SABLON_ONBELLEK = {}


def _sablon_oku(ad):
    if ad not in _SABLON_ONBELLEK:
        yol = os.path.join(_SABLON_KLASORU, ad)
        with open(yol, encoding="utf-8") as f:
            _SABLON_ONBELLEK[ad] = f.read()
    return _SABLON_ONBELLEK[ad]


def _map_items(items):
    """Legacy embedded guide data needs the same evidence checks as table rows."""
    rows = [{"Yer": x.get("n"), "Harita Linki": x.get("l"), "İlçe": x.get("c"),
             "Bölüm": x.get("A"), "Grup": x.get("S"), "Tür": x.get("t"),
             "Enlem": x.get("e"), "Boylam": x.get("b"), "Adres": x.get("a"),
             "İnceleme": x.get("İnceleme"), "item": x} for x in items]
    return [r["item"] for r in map_rows(rows)]


def _veri_temizle(veri):
    """Rehber verisini tekilleştirir, yemek-dışı/PUA kayıtları temizler, balık kategorisini günceller."""
    yemek = veri.get("O", {}).get("Yemek")
    ogeler = []
    for x in _map_items(veri.get("I", [])):
        if yemek_disi_mi(x.get("t", "")):
            continue
        item = dict(x)
        for k in ("n", "t"):
            v = item.get(k)
            if v and _PUA.search(v):
                item[k] = _PUA.sub("", v).strip()
        if yemek and "Türk & Aile Restoranı" in yemek:
            if item.get("A") == "Yemek" and item.get("S") != BALIK_ALT and balik_mi(item.get("n", ""), item.get("t", "")):
                item["S"] = BALIK_ALT
        ogeler.append(item)
    ogeler = _tekrarsiz(ogeler, "y", "l")
    o_dict = veri.get("O", {})
    if yemek and "Türk & Aile Restoranı" in yemek and BALIK_ALT not in yemek:
        if any(x.get("S") == BALIK_ALT for x in ogeler):
            yeni_yemek = list(yemek)
            yeni_yemek.insert(yeni_yemek.index("Türk & Aile Restoranı") + 1, BALIK_ALT)
            o_dict = dict(o_dict, Yemek=yeni_yemek)
    return {"O": o_dict, "I": ogeler}


def render_rehber(veri, baslik, tarih=None, seo="", il_link="", populer_banner=""):
    """Veri sözlüğünden (`{"O": ..., "I": [...]}`) templates/rehber.html ile tek seferde temiz HTML üretir."""
    temiz = _veri_temizle(veri)
    tarih = tarih or time.strftime("%d.%m.%Y")
    veri_json = json.dumps(temiz, ensure_ascii=False).replace("</", "<\\/")
    return (
        _sablon_oku("rehber.html")
        .replace("__BASLIK__", html.escape(str(baslik)))
        .replace("__SEO__", seo or "")
        .replace("__IL_LINK__", il_link or "")
        .replace("__POPULER_BANNER__", populer_banner or "")
        .replace("__TARIH__", html.escape(str(tarih)))
        .replace("__DATA__", veri_json)
    )


def html_veriden_yaz(veri, baslik, yol, tarih=None, seo=""):
    """JSON/dict rehber verisinden doğrudan HTML dosyası yazar (atomik)."""
    config._atomik_metin(yol, render_rehber(veri, baslik, tarih=tarih, seo=seo))
    return yol


def sayfa_iyilestir(h):
    """Mevcut bir rehber HTML'inden gömülü veriyi çıkarıp güncel şablonla sıfırdan yeniden üretir."""
    i = h.find("const V=")
    if i < 0:
        return h
    try:
        veri = json.JSONDecoder().raw_decode(h[i + len("const V="):])[0]
    except Exception:
        return h
    m_t = re.search(r"<title>(.*?)</title>", h, re.S)
    baslik = html.unescape(m_t.group(1).strip()) if m_t else "Local Radar"
    m_tar = re.search(r"Veri tarihi:\s*(\d{2}\.\d{2}\.\d{4})", h)
    tarih = m_tar.group(1) if m_tar else time.strftime("%d.%m.%Y")
    seo_parca = []
    m_seo = re.search(r"<!--seo-->.*?<!--/seo-->", h, re.S)
    if m_seo:
        seo_parca.append(m_seo.group(0))
    m_ld = re.search(r"<!--ld-->.*?<!--/ld-->", h, re.S)
    if m_ld:
        seo_parca.append(m_ld.group(0))
    return render_rehber(veri, baslik, tarih=tarih, seo="".join(seo_parca))


def populer_sayfa(h, dosya_adi, ad=None, ust=None, seo=""):
    """Rehber HTML'sinden veya doğrudan veri dict'inden 'Neler yenir?' sayfası üretir (templates/populer.html)."""
    if isinstance(h, dict):
        veri = h
        il = ad or h.get("il") or dosya_adi.replace("-Tum-Ilceler", "").replace(".html", "").replace("-", " ")
    else:
        i = h.find("const V=")
        if i < 0:
            return None
        try:
            veri = json.JSONDecoder().raw_decode(h[i + 8:])[0]
        except Exception:
            return None
        m = re.search(r"<title>([^<·–-]+)", h)
        il = ad or (m.group(1).strip() if m else dosya_adi.replace("-Tum-Ilceler", "").replace("-", " "))

    hepsi = []
    for raw in veri.get("I", []):
        if raw.get("S") not in POPULER_KATEGORILER or raw.get("u") or not allowed_maps_url(raw.get("l")):
            continue
        x = dict(raw)
        try:
            x["_p"] = float(str(x.get("p", "0")).replace(",", "."))
        except ValueError:
            continue
        x["n"] = _PUA.sub("", x.get("n") or "").strip()
        x["t"] = _PUA.sub("", x.get("t") or "").strip()
        hepsi.append(x)
    iyi40 = sum(1 for x in hepsi if x["_p"] >= POPULER_MIN_PUAN)
    taban = POPULER_MIN_PUAN if iyi40 >= 12 else 3.8
    kayit = [x for x in hepsi if x["_p"] >= taban]
    dusuk = sorted([x for x in hepsi if x["_p"] < taban], key=lambda x: -(x.get("y") or 0))
    if len(kayit) < 5:
        return None
    mx = max(x.get("y") or 1 for x in kayit)
    esik = max(30, round(mx * 0.08))
    C_ort = sum(x["_p"] for x in kayit) / len(kayit)
    mm = max(20, min(250, round(mx * 0.05)))

    def skor(x):
        v = x.get("y") or 0
        rb = (v * x["_p"] + mm * C_ort) / (v + mm)
        return rb * math.log(v + 10)

    for x in hepsi:
        x["_z"] = _zincir_mi(x["n"])
    kayit.sort(key=lambda x: (x["_z"], -skor(x)))
    e = lambda t: html.escape(str(t or ""), quote=True)

    def etiketler(x):
        a = fold(f"{x['n']} {x['t']}")
        bulunan = [etiket for k, etiket in _LEZZET if k in a][:3]
        return "".join(f"<s>{e(t)}</s>" for t in bulunan)

    def kart(x, sira):
        y = x.get("y") or 0
        gen = 100 if mx <= 100 else max(8, min(100, round(100 * math.log(max(y, 100) / 100) / math.log(mx / 100))))
        rozet = " 💎" if x["_p"] >= 4.7 else ""
        zin = '<s class="z">Ulusal zincir</s>' if x["_z"] else ""
        return (
            f'<a class="k" href="{e(x["l"])}" target="_blank" rel="noopener">'
            f'<span class="no">{sira}</span><span class="g"><b>{e(x["n"])}</b>'
            f'<small>{e(x.get("t"))}</small><span class="et">{zin}{etiketler(x)}</span><i style="width:{gen}%"></i></span>'
            f'<span class="r"><em>⭐ {e(x["p"])}{rozet}</em><u>{format(y, ",").replace(",", ".")} yorum</u></span></a>'
        )

    nitelikli = sum(1 for x in kayit if (x.get("y") or 0) >= esik and not x["_z"])
    boyut = 12 if nitelikli >= 40 else (8 if nitelikli >= 20 else 6)
    efsane, sayac, marka_s = [], {}, {}
    for x in sorted((x for x in kayit if not x["_z"]), key=lambda x: -skor(x)):
        if len(efsane) >= boyut:
            break
        mk = _populer_anahtar(x.get("n"))
        if sayac.get(x["S"], 0) >= 4 or marka_s.get(mk, 0) >= 2:
            continue
        sayac[x["S"]] = sayac.get(x["S"], 0) + 1
        marka_s[mk] = marka_s.get(mk, 0) + 1
        efsane.append(x)
    devam = []
    if boyut == 12:
        secildi = {id(x) for x in efsane}
        sayac2, marka2 = dict(sayac), dict(marka_s)
        for x in sorted((x for x in kayit if not x["_z"]), key=lambda x: -skor(x)):
            if len(devam) >= 18:
                break
            mk = _populer_anahtar(x.get("n"))
            if id(x) in secildi or sayac2.get(x["S"], 0) >= 8 or marka2.get(mk, 0) >= 2:
                continue
            sayac2[x["S"]] = sayac2.get(x["S"], 0) + 1
            marka2[mk] = marka2.get(mk, 0) + 1
            devam.append(x)
    devam_html = ""
    if len(devam) >= 3:
        devam_html = (
            f'<details class="dev"><summary>▼ Devamını göster ({len(efsane) + 1}–{len(efsane) + len(devam)})</summary>'
            + "".join(kart(x, len(efsane) + n + 1) for n, x in enumerate(devam))
            + "</details>"
        )
    bol = [(
        "kacirma", "🔥 Kaçırma",
        f'<section id="kacirma"><h2>🔥 Şehrin klasikleri: en çok konuşulan {len(efsane)} mekan</h2>'
        + "".join(kart(x, n + 1) for n, x in enumerate(efsane)) + devam_html + "</section>",
    )]
    for sn, kat in enumerate(POPULER_KATEGORILER):
        tum = [x for x in kayit if x["S"] == kat]
        if not tum:
            continue
        kmax = max(x.get("y") or 0 for x in tum)
        ke = max(min(esik, round(kmax * 0.30)), min(100, esik))
        ic = [x for x in tum if (x.get("y") or 0) >= ke][:20]
        if len(ic) >= 2:
            sid = f"k{sn}"
            bol.append((
                sid, POPULER_KISA.get(kat, kat),
                f'<section id="{sid}"><h2>{e(kat)}</h2>'
                + "".join(kart(x, n + 1) for n, x in enumerate(ic)) + "</section>",
            ))
    dl = dusuk[:8]
    tb = str(taban).replace(".", ",")
    tek = "4,0'ın" if taban == 4.0 else "3,8'in"
    if len(dl) >= 2:
        bol.append((
            "dusuk", "⚠️ Puanı düşük",
            f'<section id="dusuk"><h2>⚠️ Çok popüler ama puanı {tek} altında</h2>'
            '<p class="not">Yorum sayısı yüksek, fakat memnuniyet puanı düşük kalan meşhur duraklar. Gitmeden önce güncel yorumlara göz atmanda fayda var.</p>'
            + "".join(kart(x, n + 1) for n, x in enumerate(dl)) + "</section>",
        ))
    tarih = time.strftime("%d.%m.%Y")
    ilde = _ek_de(il)
    ile = _ek_e(il)
    cipler = "".join(f'<a href="#{sid}">{e(etiket)}</a>' for sid, etiket, _ in bol)
    govde = "".join(b for _, _, b in bol)
    return (
        _sablon_oku("populer.html")
        .replace("__ILDE__", e(ilde))
        .replace("__ILE__", e(ile))
        .replace("__IL__", e(il))
        .replace("__IL_LINK__", "")
        .replace("__UST_ON__", e(ust + " · " if ust else ""))
        .replace("__REHBER__", e(dosya_adi))
        .replace("__TB__", tb)
        .replace("__TARIH__", tarih)
        .replace("__CIPLER__", cipler)
        .replace("__GOVDE__", govde)
        .replace("__SEO__", seo or "")
    )


def rehber_verisi_hazirla(kayitlar, yemek_sadece=False, alisveris_acik=True):
    """Ham mekan satırlarını (`Yer`, `Puan`, ...) şablon/JSON uyumlu `{"O": ..., "I": [...]}` sözlüğüne çevirir."""
    ogeler = []
    kasap_var = False
    balik_var = False
    for r in _tekrarsiz(map_rows(kayitlar), "Yorum Sayısı", "Harita Linki"):
        bolum = r["Bölüm"]
        if ANA.get(bolum) == "Yemek" and yemek_disi_mi(r.get("Tür", "")):
            continue
        alt = yemek_alt(r)
        if yemek_sadece:
            if alt is None:
                continue
            ana, sub = "Yemek", alt
        else:
            if bolum == "Alışveriş" and alt is None and not alisveris_acik:
                continue
            ana = ANA.get(bolum, "Diğer")
            sub = bolum if ana == "Yemek" else r["Grup"]
            if alt in ("Kasap", BALIK_ALT):
                ana, sub = "Yemek", alt
        if sub == "Kasap":
            kasap_var = True
        if sub == BALIK_ALT:
            balik_var = True
        ogeler.append({
            "n": r["Yer"], "p": str(r["Puan"]).replace(".", ","), "y": r["Yorum Sayısı"],
            "u": 1 if r.get("_puansiz") else 0,
            "s": r["Güvenilir Skor"],
            "t": r.get("Tür", ""), "a": r.get("Adres", ""), "f": r.get("Fiyat", ""),
            "m": r.get("Mahalle", "Bilinmiyor"), "c": r.get("İlçe", ""), "l": r["Harita Linki"],
            "e": r.get("Enlem"), "b": r.get("Boylam"),
            "w": 1 if _yeni_mi(r.get("İlk Görülme", "")) else 0,
            "A": ana, "S": sub,
        })

    if yemek_sadece:
        O = {"Yemek": list(YEMEK_ALT_SIRA)}
    else:
        O = {k: list(v) for k, v in ALT_SIRA.items()}
        if kasap_var:
            O["Yemek"].append("Kasap")
        if balik_var:
            O["Yemek"].append(BALIK_ALT)
    return _veri_temizle({"O": O, "I": ogeler})


def html_yaz(kayitlar, ayar, yol, sade=False, yemek_sadece=False, alisveris_acik=True):
    veri = rehber_verisi_hazirla(kayitlar, yemek_sadece=yemek_sadece, alisveris_acik=alisveris_acik)
    html_veriden_yaz(veri, ayar["baslik"], yol)
