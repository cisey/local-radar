//! Shared validated input builder for the native desktop preview.
use crate::{bundle,legacy_import};
use serde_json::json;
use std::path::PathBuf;

pub const SECTIONS:&[&str]=&["Kebap & Et","Restoran","Hızlı Atıştırmalık","Tatlı & Pastane","Kafe & Kahvaltı","Gezilecek yerler","Alışveriş","Diğer"];

#[derive(Clone,Debug)]
pub struct Input{
    pub raw:PathBuf,
    pub manual:Option<PathBuf>,
    pub output:PathBuf,
    pub district:String,
    pub latitude:f64,
    pub longitude:f64,
    pub radius:f64,
    pub min_rating:f64,
    pub min_reviews:u64,
    pub food_only:bool,
    pub sections:Vec<String>,
    pub today:String,
}
/// Explicit category thresholds are needed: legacy category defaults override the global floor.
pub fn build(input:Input)->Result<legacy_import::Request,Box<dyn std::error::Error>>{
    if !input.raw.is_file(){return Err("Ham JSON dosyası bulunamadı.".into());}
    if input.manual.as_ref().is_some_and(|p|!p.is_file()){return Err("Manuel kayıt dosyası bulunamadı.".into());}
    if input.output.exists(){return Err("Çıktı klasörü zaten var. Yeni bir klasör seçin.".into());}
    if input.district.trim().is_empty(){return Err("İlçe adı gerekli.".into());}
    if !input.latitude.is_finite()||input.latitude.abs()>85.0||!input.longitude.is_finite()||input.longitude.abs()>180.0
       ||!input.radius.is_finite()||input.radius<=0.0||input.radius>500.0{return Err("Geçerli koordinat ve 0–500 km yarıçap girin.".into());}
    if !(0.0..=5.0).contains(&input.min_rating){return Err("Puan 0–5 arasında olmalı.".into());}
    if input.sections.is_empty()||input.sections.iter().any(|s|!SECTIONS.contains(&s.as_str())){return Err("En az bir geçerli kategori seçin.".into());}
    chrono::NaiveDate::parse_from_str(&input.today,"%d.%m.%Y")?;
    let groups=["Kebap & Et","Restoran","Hızlı Atıştırmalık","Tatlı & Pastane","Kafe & Kahvaltı","Gezilecek yerler","Gezi ve doğa","Eğlence ve Sanat","Camiler","Konaklama","Market, Fırın, Kasap","Giyim, Teknoloji, Mağaza","Sağlık ve Bakım","Düğün ve Organizasyon","Çiçekçi","Ulaşım ve Araç","Banka ve ATM","Kargo ve Posta","Evcil Hayvan","Diğer hizmetler"];
    let thresholds:serde_json::Map<String,serde_json::Value>=groups.iter().map(|g|((*g).to_owned(),json!({"puan":input.min_rating,"oy":input.min_reviews,"puansiz":input.min_rating==0.0&&input.min_reviews==0}))).collect();
    let request:bundle::Request=serde_json::from_value(json!({
       "output_dir":input.output,"title":format!("{} · Local Radar",input.district.trim()),"today":input.today,
       "food_only":input.food_only,"shopping":input.sections.iter().any(|s|s=="Alışveriş"),
       "request":{"district":input.district.trim(),"areas":[[input.latitude,input.longitude,input.radius,null]],
       "sections":input.sections,"min_rating":input.min_rating,"min_reviews":input.min_reviews,"thresholds":thresholds}
    }))?;
    Ok(legacy_import::Request{raw_path:input.raw,manual_path:input.manual,bundle:request})
}

#[cfg(test)]
mod tests{
    use super::*;
    #[test]
    fn validates_and_sets_thresholds(){
        let dir=tempfile::tempdir().unwrap();
        let raw=dir.path().join("raw.json");std::fs::write(&raw,"[]").unwrap();
        let mut i=Input{raw,manual:None,output:dir.path().join("new"),district:"Nizip".into(),latitude:37.01,longitude:37.79,radius:5.0,min_rating:4.0,min_reviews:10,food_only:true,sections:vec!["Restoran".into()],today:"16.12.2026".into()};
        let req=build(i.clone()).unwrap();
        assert_eq!(req.bundle.request.thresholds["Restoran"].puan,4.0);
        i.radius=0.0;assert!(build(i).is_err());
    }
}
