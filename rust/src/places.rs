//! Food subcategories, place identity and stable deduplication.
use crate::text::fold;
use regex::Regex;
use serde_json::Value;
use std::{collections::HashMap, sync::OnceLock};

const FOOD: &[&str] = &["Kebap & Et", "Restoran", "Hızlı Atıştırmalık", "Tatlı & Pastane", "Kafe & Kahvaltı"];
const FOOD_RULES: &[(&str, &[&str])] = &[
    ("Kasap", &["kasap", "sarkuteri", "kasab"]),
    ("Çiğ Köfte", &["cig kofte", "cigkofte"]),
    ("Pide & Lahmacun", &["pide", "lahmacun"]),
    ("Döner & Kebap", &["doner", "kebap", "kebab", "durum", "et lokanta", "et restoran", "et yemek", "ciger", "kofte", "mangal", "et ve tavuk", "kokorec", "sakatat", "mumbar", "sirdan"]),
    ("Kahvaltı", &["kahvalti", "serpme", "brunch"]),
    ("Fast food & Burger & Pizza", &["fast food", "fastfood", "pizza", "burger", "hoagie", "tost", "sandvic", "cajun"]),
    ("Fırın & Tatlı", &["firin", "pastane", "tatli", "baklava", "kunefe", "dondurma", "pasta", "kadayif", "simit", "borek", "gozleme", "katmer", "sikma", "waffle", "puding", "tatlici"]),
    ("Kafe & Kahve", &["kafe", "cafe", "kahve", "kiraathane", "coffee", "starbucks"]),
];
const FISH_TYPES: &[&str] = &["balik restoran", "deniz mahsul", "deniz urun", "kabuklu deniz"];
const FISH_HINTS: &[&str] = &["restor", "lokanta", "balik", "deniz", "meyhane", "kebap", "izgara", "yemek"];
static FISH: OnceLock<Regex> = OnceLock::new();
static NONFOOD: OnceLock<Regex> = OnceLock::new();
static IDENTITY: OnceLock<Regex> = OnceLock::new();

/// Check the legacy fish restaurant rules.
pub fn balik_mi(ad: &str, tur: &str) -> bool {
    let t = fold(tur);
    if FISH_TYPES.iter().any(|k| t.contains(k)) {
        return true;
    }
    let regex = FISH.get_or_init(|| Regex::new(r#"\bbalikci|alabalik|\bbalik\s+(?:lokanta|restoran|restaurant|evi|ekmek|sofra|tava|izgara|pisirici|meyhane|dunya|cesme|pazari|mutfak)|\bbalik\s*&|deniz\s*urun|deniz\s*mahsul"#).expect("valid fish pattern"));
    regex.is_match(&fold(ad)) && (t.is_empty() || FISH_HINTS.iter().any(|k| t.contains(k)))
}

/// Return the existing Lezzet Atlası food subcategory, when applicable.
pub fn yemek_alt(ad: &str, tur: &str, bolum: &str) -> Option<&'static str> {
    let food = FOOD.contains(&bolum);
    if !food && bolum != "Alışveriş" {
        return None;
    }
    if food && balik_mi(ad, tur) {
        return Some("Balık & Deniz Ürünleri");
    }
    let text = fold(&format!("{ad} {tur}"));
    for (category, keywords) in FOOD_RULES {
        if keywords.iter().any(|k| text.contains(k)) {
            return Some(category);
        }
    }
    food.then_some("Türk & Aile Restoranı")
}

/// Match the original exclusion rules for clearly non-food businesses.
pub fn yemek_disi_mi(tur: &str) -> bool {
    NONFOOD.get_or_init(|| Regex::new(r#"evcil hayvan|ayna dukkan|mutfak ekipman|ekipmanlari|produksiyon|isletme yonetimi|danisman|egitim merkezi|parti planlay|organizasyon|toptanci"#).expect("valid exclusion pattern"))
        .is_match(&fold(tur))
}

/// Extract the first place identifier in a Maps URL without network access.
pub fn yer_kimligi(link: &str) -> Option<&str> {
    let re = IDENTITY.get_or_init(|| Regex::new(r"!1s(0x[0-9a-f]+:0x[0-9a-f]+)|!19s(ChIJ[\w-]+)").expect("valid ID pattern"));
    let captures = re.captures(link)?;
    captures.get(1).or_else(|| captures.get(2)).map(|m| m.as_str())
}

/// Keep the most-reviewed entry per identifier at its first position.
/// Unidentified entries and ties preserve the original order.
/// Supports normalized nonnegative integer review counts and missing/null fields.
pub fn tekrarsiz(records: Vec<Value>, review_key: &str, link_key: &str) -> Result<Vec<Value>, &'static str> {
    dedup_inner(records,review_key,link_key,None)
}
pub(crate) fn dedup_rated(records:Vec<Value>,review_key:&str,link_key:&str,rating_key:&str,flag_key:&str)->Result<Vec<Value>,&'static str>{
    dedup_inner(records,review_key,link_key,Some((rating_key,flag_key)))
}
fn dedup_inner(records:Vec<Value>,review_key:&str,link_key:&str,rating:Option<(&str,&str)>)->Result<Vec<Value>,&'static str>{
    let mut positions = HashMap::<String, usize>::new();
    let mut output: Vec<Value> = Vec::new();
    let mut counts: Vec<(bool,u64)> = Vec::new();
    for record in records {
        if !record.is_object() { return Err("record must be an object"); }
        let reviews = match record.get(review_key) {
            None | Some(Value::Null) => 0,
            Some(value) => value.as_u64().ok_or("review count must be a nonnegative integer")?,
        };
        let rated=rating.is_none_or(|(k,f)|crate::guide::compact_rating(&record[k]).is_some()&&record[f].as_bool()!=Some(true)&&record[f].as_u64().unwrap_or(0)==0);
        let priority=(rated,reviews);
        let link = match record.get(link_key) {
            None | Some(Value::Null) => "",
            Some(value) => value.as_str().ok_or("link must be a string")?,
        };
        if let Some(id) = yer_kimligi(link) {
            if let Some(&i) = positions.get(id) {
                if priority > counts[i] {
                    output[i] = record;
                    counts[i] = priority;
                }
                continue;
            }
            positions.insert(id.to_owned(), output.len());
        }
        output.push(record);
        counts.push(priority);
    }
    Ok(output)
}

#[cfg(test)]
mod tests {
    use super::*;
    use serde_json::json;

    #[test]
    fn categories() {
        assert_eq!(yemek_alt("Şampiyon Kokoreç", "Kokoreççi", "Kebap & Et"), Some("Döner & Kebap"));
        assert_eq!(yemek_alt("Balık Evi", "Restoran", "Restoran"), Some("Balık & Deniz Ürünleri"));
        assert_eq!(yemek_alt("Kafe", "", "Diğer"), None);
        assert!(!yemek_disi_mi("Kahve mağazası"));
    }

    #[test]
    fn identity_and_order() {
        let rows = vec![
            json!({"id":1,"link":"!1s0x1:0x2","n":10}),
            json!({"id":2,"n":100}),
            json!({"id":3,"link":"!1s0x1:0x2","n":50}),
            json!({"id":4,"link":"!1s0x1:0x2","n":50}),
        ];
        let result = tekrarsiz(rows, "n", "link").unwrap();
        assert_eq!(result[0]["id"], 3);
        assert_eq!(result[1]["id"], 2);
        assert_eq!(yer_kimligi("!19sChIJabc-def"), Some("ChIJabc-def"));
        assert_eq!(yer_kimligi("unknown"), None);
    }
}
