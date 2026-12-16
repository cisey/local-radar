//! Offline parsing of existing raw scan cards and neighborhood addresses.
use crate::{boundaries::{Boundary,sinirdan_mahalle},text::{fold,tr_title}};
use regex::Regex;
use std::{collections::HashMap,sync::OnceLock};

static RATINGS: OnceLock<[Regex;3]> = OnceLock::new();
static NOISE: OnceLock<Regex> = OnceLock::new();
static ADDRESS: OnceLock<Regex> = OnceLock::new();
static RATING_PREFIX: OnceLock<Regex> = OnceLock::new();
static NEIGHBORHOOD: OnceLock<Regex> = OnceLock::new();
static SUFFIX: OnceLock<Regex> = OnceLock::new();

/// A review count is an integer or consistently grouped thousands. Do not
/// convert malformed punctuation into a different observation.
fn review_count(token:&str)->Option<u64>{
    if token.bytes().all(|b|b.is_ascii_digit()){return token.parse().ok();}
    let sep=if token.contains('.') {'.'}else{','};
    let mut groups=token.split(sep);
    let first=groups.next()?;
    if !(1..=3).contains(&first.len())||!first.bytes().all(|b|b.is_ascii_digit()){return None;}
    if !groups.all(|g|g.len()==3&&g.bytes().all(|b|b.is_ascii_digit())){return None;}
    token.replace(sep,"").parse().ok()
}
/// Read star labels and review counts in legacy priority order.
pub fn puan_oy(stars:&str, text:&str)->Option<(f64,u64)>{
    let patterns=RATINGS.get_or_init(||[
        Regex::new(r"(?i)(?:^|[^\p{N}.,+\p{Pd}−⁻₋➖﹣＋﹢⁺₊])([+\p{Pd}−⁻₋➖﹣＋﹢⁺₊]?[0-9]+[,.][0-9])\s*(?:yıldız|stars?)\s*([\d.,]+)").unwrap(),
        Regex::new(r"(?i)(?:^|[^\p{N}.,+\p{Pd}−⁻₋➖﹣＋﹢⁺₊])([+\p{Pd}−⁻₋➖﹣＋﹢⁺₊]?[0-9]+[,.][0-9])\s*\(\s*([\d.,]+)\s*\)").unwrap(),
        Regex::new(r"(?i)(?:^|[^\p{N}.,+\p{Pd}−⁻₋➖﹣＋﹢⁺₊])([+\p{Pd}−⁻₋➖﹣＋﹢⁺₊]?[0-9]+[,.][0-9])[^\p{N}.,+\p{Pd}−⁻₋➖﹣＋﹢⁺₊]\D{0,19}?([\d.,]+)\s*(?:yorum|reviews?)").unwrap(),
    ]);
    let combined=format!("{stars} {text}");
    for (regex,source) in patterns.iter().zip([stars,text,combined.as_str()]){
        if let Some(m)=regex.captures(source){
            // Only ASCII plus or a digit may begin a valid positive token.
            if !m[1].starts_with(|c:char|c.is_ascii_digit()||c=='+'){return None;}
            let rating=m[1].replace(',',".").parse::<f64>().ok()?;
            if !(0.0..=5.0).contains(&rating){return None;}
            // A placeholder without any digits may fall through to the next
            // legacy source. Malformed numeric counts must fail closed.
            if !m[2].chars().any(char::is_numeric){continue;}
            return review_count(&m[2]).map(|n|(rating,n));
        }
    }
    None
}

/// Extract type, address and price from dot-delimited card lines.
pub fn bilgi_ayikla(text:&str)->(String,String,String){
    let cleaned=text.replace('\u{e88e}',"");
    let parts:Vec<_>=cleaned.split('\n').filter(|s|s.contains('·')).flat_map(|s|s.split('·'))
        .map(str::trim).filter(|s|!s.is_empty()).collect();
    let price=parts.iter().find(|s|s.contains('₺')).copied().unwrap_or("");
    let noise=NOISE.get_or_init(||Regex::new(r#"^(acik|kapali|kapanis|kapanmak uzere|acilis|24 saat acik|yemek yerinde|paket|kapida|siparis|rezervasyon|gel-al|teslimat|saat)|\(0\d|^(?:\+?90[\s-]?)?0?[2-58]\d{2}[\s-]?\d{3}|^444[\s-]?\d{4}|saati|^\d{1,2}:\d{2}$|^[0-9a-z]{4}\+[0-9a-z]{2,}"#).unwrap());
    let address=ADDRESS.get_or_init(||Regex::new(r#"\d|\b(sk|sok|cd|cad|blv|bulvar|mah|caddesi|sokak)\b"#).unwrap());
    let prefix=RATING_PREFIX.get_or_init(||Regex::new(r"^\d[,.]\d\s*\(").unwrap());
    let remaining:Vec<_>=parts.into_iter().filter(|p|!p.contains('₺')&&!prefix.is_match(p)&&!noise.is_match(&fold(p))).collect();
    let addr=remaining.iter().find(|s|address.is_match(&fold(s))).copied().unwrap_or("");
    let kind=remaining.iter().find(|&&s|s!=addr).copied().unwrap_or("");
    (kind.to_owned(),addr.to_owned(),price.to_owned())
}

/// Normalize a neighborhood name, honoring explicit aliases.
pub fn mahalle_yaz(name:&str,kind:&str,aliases:&HashMap<String,String>)->String{
    let suffix=SUFFIX.get_or_init(||Regex::new(r"(?i)\s*(mahallesi|mahalle|mah\.?|mh\.?)\s*$").unwrap());
    let name=name.trim();
    let has_suffix=suffix.is_match(name);
    let clean=tr_title(suffix.replace(name,"").trim());
    let clean=aliases.get(&clean).unwrap_or(&clean);
    if clean.is_empty(){return "Bilinmiyor".into();}
    if ["village","hamlet","city_district"].contains(&kind)&&!has_suffix{return clean.clone();}
    format!("{clean} Mahallesi")
}

/// Offline neighborhood selection: address, cached polygon/node, then address fallback.
/// Preserves the legacy second capture behavior (unknown if group one is absent).
pub fn mahalle_bul(address:&str,coords:Option<(f64,f64)>,active:bool,boundaries:&[Boundary],aliases:&HashMap<String,String>)->String{
    let re=NEIGHBORHOOD.get_or_init(||Regex::new(r#"(?i)(?:^|,\s*)([^,\d]+?)\s+(?:mahallesi|mahalle|mah\.|mah\b|mh\.|mh\b)|^([A-ZÇĞİÖŞÜa-zçğıöşü\s]{3,25}?),\s*(?:[^,\d]+\s+(?:cd|cad|caddesi|sk|sok|sokak|blv|bulvar|bulvarı)\b)"#).unwrap());
    if let Some(m)=re.captures(address){
        return mahalle_yaz(m.get(1).map_or("",|s|s.as_str()),"suburb",aliases);
    }
    if let (true,Some((lat,lon)))=(active,coords){
        if let Some(name)=sinirdan_mahalle(lat,lon,boundaries){return mahalle_yaz(name,"suburb",aliases);}
        if let Some(first)=address.split(',').map(str::trim).find(|s|!s.is_empty()){
            let lower=first.to_lowercase();
            if first.chars().count()<=35 && !["trabzon","yomra","ortahisar","türkiye","turkey","no:","kat:"].iter().any(|s|lower.contains(s)){
                return mahalle_yaz(first,"suburb",aliases);
            }
        }
    }
    "Bilinmiyor".into()
}

#[cfg(test)]
mod tests{
    use super::*;
    #[test]
    fn unicode_signs_and_grouped_review_counts(){
        for rating in ["−4,8","－4,8","﹣4,8","–4,8","⁻4,8","−0,0","＋4,8"]{
            assert_eq!(puan_oy(&format!("{rating} yıldız 123"),""),None);
            assert_eq!(puan_oy("",&format!("{rating} (123)")),None);
            assert_eq!(puan_oy("",&format!("{rating} · 123 yorum")),None);
        }
        for (count,expected) in [("0",Some(0)),("123",Some(123)),("1234",Some(1234)),("1.234",Some(1234)),("1,234,567",Some(1234567)),("1.234.567",Some(1234567)),("12,,3",None),("12.34",None),("1,234.567",None),(".123",None),("123,",None),("1..234",None)]{
            let expected=expected.map(|n|(4.8,n));
            assert_eq!(puan_oy(&format!("4,8 yıldız {count}"),""),expected,"{count}");
            assert_eq!(puan_oy("",&format!("4,8 ({count})")),expected,"{count}");
            assert_eq!(puan_oy("",&format!("4,8 · {count} yorum")),expected,"{count}");
        }
    }
    #[test]
    fn parse(){
        assert_eq!(puan_oy("4,7 yıldız 1.234",""),Some((4.7,1234)));
        assert_eq!(puan_oy("","4.5 (200)"),Some((4.5,200)));
        assert_eq!(puan_oy("","yok"),None);
        assert_eq!(puan_oy("9,8 yıldız 123",""),None);
        assert_eq!(puan_oy("5,1 yıldız 123",""),None);
        for (rating,expected) in [("0,0",Some((0.0,123))),("4,8",Some((4.8,123))),("5,0",Some((5.0,123))),("14,8",None),("-4,8",None),("-0,0",None),("4,88",None),("4,8.9",None)]{
            assert_eq!(puan_oy(&format!("{rating} yıldız 123"),""),expected);
            assert_eq!(puan_oy("",&format!("{rating} (123)")),expected);
            assert_eq!(puan_oy("",&format!("{rating} · 123 yorum")),expected);
        }
        assert_eq!(bilgi_ayikla("Kebapçı · Atatürk Cd. 12 · ₺100 · Açık"),("Kebapçı".into(),"Atatürk Cd. 12".into(),"₺100".into()));
    }
}
