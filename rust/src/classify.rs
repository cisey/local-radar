//! Ordered classification rules mirrored from Python classify.py.
use crate::text::fold;
use regex::Regex;
use std::collections::HashSet;
use std::sync::OnceLock;

type Rule = (&'static str, &'static str, &'static [&'static str]);
const RAW_RULES: &[Rule] = &[
    ("Alışveriş", "Giyim, Teknoloji, Mağaza", &["kale cam", "kale balkon", "kale kapı", "kale cam balkon", "cam balkon", "pvc", "alüminyum doğrama", "doğrama", "kale kilit", "çilingir", "anahtarcı", "hırdavat", "nalbur", "mobilya", "furniture", "halı mağaza", "fıstık halı", "fıstıkçılar halı", "güvenlik sistem", "kamera", "alarm", "elektrik", "elektirik", "iletişim merkezi", "turkcell", "vodafone", "türk telekom"]),
    ("Alışveriş", "Giyim, Teknoloji, Mağaza", &["giyim çarşı", "giyim çarşısı", "giyim mağaza", "ayakkabı çarşı", "tekstil çarşı", "kuyumcu çarşı"]),
    ("Diğer", "Diğer hizmetler", &["internet", "halı yıka", "halı temiz", "emlak", "gayrimenkul", "mezar", "kefalet", "kooperatif"]),
    ("Diğer", "Ulaşım ve Araç", &["otopark", "benzin", "petrol", "akaryakıt", "otogaz", "=shell", "=opet", "=bp", "bpet", "aytemiz", "alpet", "kadoil", "hypco", "sunpet", "=oto", "tamir", "lastik", "çekici", "vinç", "yol yardım", "yolyardım", "araç bakım", "araba yıkama", "oto yıkama", "kurtar", "otogar", "akü"]),
    ("Gezilecek yerler", "Camiler", &["cami", "camii", "mescit", "mescidi"]),
    ("Diğer", "Sağlık ve Bakım", &["=diş", "ortodonti", "veteriner", "klinik", "clinic", "poliklinik", "hastane", "eczane", "doktor", "=dr", "hekim", "sağlık", "medikal", "ortopedi", "diyetisyen", "fizik tedavi", "optik", "fitness", "spor salonu", "spor kulübü", "spor klubu", "gym", "kickboks", "fight", "voleybol", "basketbol", "yüzme", "kuaför", "berber", "barber", "güzellik", "beauty", "lazer", "epilasyon", "cilt bakım", "=salon", "=saloon"]),
    ("Kebap & Et", "Kebap", &["kebap", "kebab", "ciğer", "ciger", "dürüm", "döner", "iskender", "köfteci", "ocakbaşı", "mangal", "kavurma", "et lokantası", "kokoreç", "sakatat", "mumbar", "şırdan"]),
    ("Tatlı & Pastane", "Tatlı", &["baklava", "künefe", "kadayıf", "dondurma", "tatlı", "pastane", "pasta", "katmer", "lokum", "helva", "çikolata", "waffle"]),
    ("Hızlı Atıştırmalık", "Hızlı", &["pide", "lahmacun", "tost", "börek", "çorba", "=paça", "kelle", "nohut", "pizza", "burger", "fast food", "sandviç", "çiğ köf", "tantuni", "büfe", "midye", "kumru"]),
    ("Kafe & Kahvaltı", "Kafe", &["cafe", "kafe", "kahve", "coffee", "=çay", "nargile", "kahvaltı", "simit", "bistro", "كافتريا"]),
    ("Restoran", "Restoran", &["restoran", "restaurant", "lokanta", "ev yemek", "balık", "sofra", "nohutçu", "kelle paça", "beyran", "dinlenme tesisi", "tesisleri"]),
    ("Diğer", "Kargo ve Posta", &["kargo", "=ptt", "yurtiçi", "=aras", "=mng", "sürat", "=dhl", "=ups", "postane"]),
    ("Diğer", "Banka ve ATM", &["banka", "=bank", "=atm", "bankamatik", "ziraat", "=garanti", "halkbank", "vakıfbank", "akbank", "yapı kredi", "=qnb", "denizbank", "kuveyt türk", "=teb", "iş bankası", "is bankasi"]),
    ("Diğer", "Konaklama", &["otel", "konaklama", "pansiyon", "apart", "=hostel", "konukevi", "konuk evi", "öğretmenevi", "öğretmen evi", "uygulama oteli"]),
    ("Diğer", "Evcil Hayvan", &["petshop", "pet shop", "evcil"]),
    ("Diğer", "Çiçekçi", &["çiçekçi", "çiçekcilik", "çiçekçilik", "çiçekevi", "çiçek evi", "flower"]),
    ("Diğer", "Düğün ve Organizasyon", &["düğün", "dugun", "nikah", "organizasyon", "davet evi", "kır düğün", "kır düğünü", "plaza", "garden"]),
    ("Gezilecek yerler", "Eğlence ve Sanat", &["eğlence", "=oyun", "game center", "sinema", "tiyatro", "sanat galeri", "sanat merkezi", "kültür merkezi"]),
    ("Gezilecek yerler", "Gezi ve doğa", &["turistik", "antik", "müze", "seyir", "kamp", "millet bahçesi", "tarihi", "=kale", "=kalesi", "park", "şelale", "mağara", "ören", "plaj", "piknik", "mesire", "hamam", "tarihi çarşı", "bedesten", "kapalı çarşı", "kilise", "sinagog", "kervansaray", "mozaik", "anıt", "=han", "=hanı", "tapınağı", "tapınak", "su kenarı", "bügeti"]),
    ("Alışveriş", "Market, Fırın, Kasap", &["fıstık", "fırın", "unlu", "ekmek", "market", "migros", "carrefour", "=avm", "alışveriş merkezi", "gross", "=bim", "=şok", "=a101", "a-101", "a.101", "kasap", "manav", "kuruyemiş", "baharat", "gıda", "süpermarket", "toptan", "bakkal"]),
    ("Alışveriş", "Giyim, Teknoloji, Mağaza", &["giyim", "ayakkabı", "teknoloji", "elektronik", "telefon mağaza", "=gsm", "bilgisayar", "mağaza", "boyner", "lc waikiki", "defacto", "fulla", "outlet", "teknosa", "vatan bilgisayar", "kuyumc", "pırlanta", "döviz", "kozmetik", "kırtasiye", "kirtasiye", "kitap", "kitab", "oyuncak", "gelinlik", "çeyiz", "dükkan"]),
];

static RULES: OnceLock<Vec<Vec<String>>> = OnceLock::new();
static NOISE: OnceLock<Regex> = OnceLock::new();

/// Classify a place using the original first-match rule ordering.
pub fn siniflandir(ad: &str, tur: &str, fiyat: &str) -> (&'static str, &'static str) {
    let noise = NOISE.get_or_init(|| Regex::new(r#"^(acik|kapali|kapanis|kapanmak uzere|acilis|24 saat acik|yemek yerinde|paket|kapida|siparis|rezervasyon|gel-al|teslimat|saat)|\(0\d|^(?:\+?90[\s-]?)?0?[2-58]\d{2}[\s-]?\d{3}|^444[\s-]?\d{4}|saati|^\d{1,2}:\d{2}$|^[0-9a-z]{4}\+[0-9a-z]{2,}"#).expect("valid noise regex"));
    let tur = if noise.is_match(&fold(tur)) { "" } else { tur };
    let text = fold(&format!("{ad} {tur}"));
    let words: HashSet<&str> = text.split(|c: char| !c.is_ascii_lowercase() && !c.is_ascii_digit())
        .filter(|w| !w.is_empty()).collect();
    let rules = RULES.get_or_init(|| RAW_RULES.iter().map(|(_, _, keys)| keys.iter().map(|k| fold(k)).collect()).collect());
    for ((section, group, _), keys) in RAW_RULES.iter().zip(rules) {
        for key in keys {
            let matches = if let Some(word) = key.strip_prefix('=') {
                words.contains(word)
            } else {
                text.contains(key)
            };
            if matches {
                return (section, group);
            }
        }
    }
    if fiyat.is_empty() { ("Diğer", "Diğer hizmetler") } else { ("Restoran", "Restoran") }
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn precedence_and_boundaries() {
        assert_eq!(siniflandir("Kale Cam Balkon", "", ""), ("Alışveriş", "Giyim, Teknoloji, Mağaza"));
        assert_eq!(siniflandir("Şampiyon Kokoreç", "Kokoreççi", ""), ("Kebap & Et", "Kebap"));
        assert_eq!(siniflandir("Opet", "", ""), ("Diğer", "Ulaşım ve Araç"));
        assert_eq!(siniflandir("Operasyon", "", ""), ("Diğer", "Diğer hizmetler"));
        assert_eq!(siniflandir("Bilinmeyen", "Açık kahve", "₺"), ("Restoran", "Restoran"));
    }
}
