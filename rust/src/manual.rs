//! Manual place conversion without touching the original manual_places.json.
use crate::{classify::siniflandir,geo::koordinat,scoring::{Record,guvenilir_skor},text::fold};
use serde_json::{Value,Map,json};
use std::collections::HashSet;

fn text<'a>(v:&'a Value,k:&str)->&'a str{v[k].as_str().unwrap_or("")}
fn rating(v:&Value)->Option<f64>{v.as_f64().or_else(||v.as_str()?.trim().parse().ok()).filter(|x|(0.0..=5.0).contains(x))}
fn reviews(v:&Value)->u64{v.as_u64().or_else(||v.as_str()?.trim().parse().ok()).unwrap_or(0)}
fn quote_plus(s:&str)->String{
    let mut out=String::new();
    for b in s.bytes(){
        if b.is_ascii_alphanumeric()||b"-_.~".contains(&b){out.push(char::from(b));}
        else if b==b' '{out.push('+');}
        else{use std::fmt::Write;write!(&mut out,"%{b:02X}").expect("String write");}
    }
    out
}

/// Convert normalized legacy manual places. Invalid names are skipped.
/// Nonnegative reviews and finite ratings are supported; missing values use zero.
pub fn convert(items:&[Value],district:&str,min_reviews:u64,district_filter:bool)->Vec<Record>{
    let target=district.trim().to_lowercase();
    let mut out=Vec::new();
    for v in items{
        let name=text(v,"ad").trim();
        if name.is_empty(){continue;}
        let local=text(v,"ilce");
        let normalized=local.trim().to_lowercase();
        if district_filter&&!normalized.is_empty()&&normalized!=target{continue;}
        let local=if local.is_empty(){district}else{local};
        let observed=rating(&v["puan"]);
        let invalid_rating=observed.is_none()&&!v["puan"].is_null()&&v["puan"].as_str()!=Some("");
        let (puan,oy)=(observed.unwrap_or(0.0),if invalid_rating{0}else{reviews(&v["yorum"])});
        let kind=text(v,"tur");
        let (section,group)=if !text(v,"bolum").is_empty()&&!text(v,"grup").is_empty(){
            (text(v,"bolum"),text(v,"grup"))
        }else{siniflandir(name,kind,"")};
        let link=text(v,"link");
        let link=if link.is_empty(){format!("https://www.google.com/maps/search/{}",quote_plus(format!("{name} {local}").trim()))}else{link.to_owned()};
        let (mut lat,mut lon)=(v["enlem"].clone(),v["boylam"].clone());
        if lat.is_null()&&!text(v,"link").is_empty(){
            if let Some((a,b))=koordinat(&link){lat=json!(a);lon=json!(b);}
        }
        if crate::storage::coordinate_pair(&lat,&lon).is_none(){lat=Value::Null;lon=Value::Null;}
        let neighborhood=text(v,"mahalle");
        let mut extra=Map::new();
        for (k,val) in [
            ("İlçe",json!(local)),("Mahalle",json!(if neighborhood.is_empty(){"Bilinmiyor"}else{neighborhood})),
            ("Tür",json!(kind)),("Telefon",json!(text(v,"telefon"))),("Fiyat",json!(text(v,"fiyat"))),
            ("Adres",json!(text(v,"adres"))),("Enlem",lat),("Boylam",lon),("Harita Linki",json!(link)),
            ("kaynak",json!("manuel"))
        ]{extra.insert(k.to_owned(),val);}
        out.push(Record{name:name.to_owned(),section:section.to_owned(),group:group.to_owned(),rating:puan,reviews:oy,
            score:guvenilir_skor(puan,oy,min_reviews,invalid_rating),unrated:invalid_rating,extra});
    }
    out
}

/// Merge manual records with legacy folded-name uniqueness, then stable score order.
pub fn merge(records:&mut Vec<Record>,manual:Vec<Record>){
    let id=|r:&Record|r.extra.get("Harita Linki").and_then(Value::as_str).and_then(crate::places::yer_kimligi).map(str::to_owned);
    let mut names:HashSet<String>=records.iter().map(|r|fold(&r.name)).collect();
    let mut ids:HashSet<String>=records.iter().filter_map(id).collect();
    for r in manual{
        let name=fold(&r.name);
        let unique=if let Some(key)=id(&r){ids.insert(key)}else{!names.contains(&name)};
        if unique{names.insert(name);records.push(r);}
    }
    records.sort_by(|a,b|b.score.total_cmp(&a.score));
}

#[cfg(test)]
mod tests{
    use super::*;
    #[test]
    fn manual_link(){
        let rows=convert(&[json!({"ad":"Çay & Kahve","ilce":"Nizip"})],"Nizip",10,true);
        assert_eq!(rows[0].extra["Harita Linki"],"https://www.google.com/maps/search/%C3%87ay+%26+Kahve+Nizip");
        assert_eq!(rows[0].score,4.0);
        let invalid=convert(&[json!({"ad":"Test Kafe","puan":9.8,"yorum":123,"enlem":91.0,"boylam":181.0})],"Nizip",10,true);
        assert!(invalid[0].unrated&&invalid[0].reviews==0);
        assert!(invalid[0].extra["Enlem"].is_null()&&invalid[0].extra["Boylam"].is_null());
    }
}
