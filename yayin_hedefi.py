"""Yerel yayın deposu seçimi ve Git hedefi doğrulaması; tarama yapmaz."""
import os
import re

YEMEK_DEPO = "https://github.com/cisey/yemek.git"
YEMEK_SITE = "https://cisey.github.io/yemek"
_ESKI_DEPOLAR = {"cisey/localradar", "cisey/lezzet-atlasi"}
_ESKI_SITELER = {
    f"{protokol}://cisey.github.io/{ad}"
    for protokol in ("http", "https")
    for ad in ("localradar", "lezzet-atlasi")
}


def _github_depo(adres):
    adres = str(adres or "").strip().rstrip("/")
    eslesme = re.fullmatch(
        r"(?:https://github\.com/|git@github\.com:|ssh://git@github\.com/)"
        r"([\w.-]+/[\w.-]+)", adres, flags=re.IGNORECASE
    )
    if not eslesme:
        return None
    return eslesme.group(1).lower().removesuffix(".git")


def ayni_depo(bir, iki):
    ilk, ikinci = _github_depo(bir), _github_depo(iki)
    return bool(bir and iki and (ilk == ikinci if ilk and ikinci else bir == iki))


def ayarlari_tasi(ayarlar):
    """Yalnız bilinen iki eski cisey yayın hedefini yeni depoya taşır."""
    if _github_depo(ayarlar.get("github_depo")) not in _ESKI_DEPOLAR:
        return ayarlar
    yeni = dict(ayarlar, github_depo=YEMEK_DEPO)
    adres = str(yeni.get("site_adresi") or "").strip().rstrip("/").lower()
    if not adres or adres in _ESKI_SITELER:
        yeni["site_adresi"] = YEMEK_SITE
    return yeni


def depo_yolunu_bul(kok, ayarlar):
    """Açık ayar öncelikli; cisey/yemek için kardeş klasör, diğerlerinde eski düzen."""
    ayar = str(ayarlar.get("depo_klasoru") or "").strip()
    if ayar:
        return os.path.abspath(os.path.join(kok, os.path.expanduser(ayar)))
    adres = str(ayarlar.get("github_depo") or "")
    if ayni_depo(adres, YEMEK_DEPO):
        return os.path.abspath(os.path.join(kok, os.pardir, "yemek"))
    ad = adres.rstrip("/").split("/")[-1].removesuffix(".git")
    return os.path.abspath(os.path.join(kok, ad or "LocalRadar"))


def dogrula(klasor, hedef, git, *, temiz=True):
    """Ağ isteği yapmadan yayın kökü, fetch/push adresi ve izlenen dalı denetler."""
    if not hedef:
        raise RuntimeError("github_depo ayarlanmamış.")
    if not os.path.exists(os.path.join(klasor, ".git")):
        raise RuntimeError("Yayın klasöründe Git deposu yok.")

    def oku(*args):
        rc, sonuc = git(list(args), cwd=klasor)
        if rc:
            raise RuntimeError("Git hedefi doğrulanamadı: " + " ".join(args))
        return sonuc

    kok = oku("rev-parse", "--show-toplevel")
    if os.path.normcase(os.path.realpath(kok)) != os.path.normcase(os.path.realpath(klasor)):
        raise RuntimeError("Yayın klasörü Git deposunun kökü değil.")
    for arguman in (("remote", "get-url", "--all", "origin"),
                    ("remote", "get-url", "--push", "--all", "origin")):
        adresler = oku(*arguman).splitlines()
        if len(adresler) != 1 or not ayni_depo(adresler[0], hedef):
            raise RuntimeError("origin alma/gönderme adresi ayarlanan yayın deposuyla eşleşmiyor.")
    dal = oku("symbolic-ref", "--short", "HEAD")
    if ayni_depo(hedef, YEMEK_DEPO) and dal != "main":
        raise RuntimeError("Yemek Atlası için main dalı açık olmalı.")
    if oku("rev-parse", "--abbrev-ref", "--symbolic-full-name", "@{u}") != f"origin/{dal}":
        raise RuntimeError("Yayın dalı doğru origin dalını izlemiyor.")
    if oku("rev-list", "--count", "@{u}..HEAD") != "0":
        raise RuntimeError("Gönderilmemiş yerel commit var. Önce elle kontrol edin.")
    if temiz and oku("status", "--porcelain", "--untracked-files=normal"):
        raise RuntimeError("Yayın deposunda kaydedilmemiş değişiklik var. Önce elle kontrol edin.")
    return dal
