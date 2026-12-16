//! Offline raw-card pipeline; existing browser capture and publication are not invoked.
use crate::{boundaries::Boundary,classify::siniflandir,geo::{koordinat,mesafe_km},grid::Area,
    parsing::{bilgi_ayikla,mahalle_bul,puan_oy},scoring::{esik_uygula,guvenilir_skor,Record,Threshold},
    text::{fold,kapali_mi}};
use serde::{Deserialize,Serialize};
use serde_json::{json,Map,Value};
use std::collections::HashMap;

#[derive(Debug,Deserialize)]
pub struct RawCard{
    #[serde(default)] pub ad:String,
    #[serde(default)] pub yildiz:String,
    #[serde(default)] pub metin:String,
    #[serde(default)] pub link:String,
}
#[derive(Debug,Deserialize)]
pub struct Request{
    #[serde(default)] pub cards:Vec<RawCard>,
    #[serde(default)] pub manual_places:Vec<Value>,
    pub areas:Vec<Area>,
    pub sections:Vec<String>,
    pub district:String,
    pub min_rating:f64,
    pub min_reviews:u64,
    #[serde(default)] pub thresholds:HashMap<String,Threshold>,
    #[serde(default)] pub neighborhood_active:bool,
    #[serde(default)] pub boundaries:Vec<Boundary>,
}
#[derive(Debug,Serialize)]
pub struct Prepared{
    pub records:Vec<Record>,
    pub unrated:usize,
}
const FOOD:&[&str]=&["Kebap & Et","Restoran","Hızlı Atıştırmalık","Tatlı & Pastane","Kafe & Kahvaltı"];
const DEFAULT_GROUPS:&[&str]=&["Kebap & Et","Restoran","Hızlı Atıştırmalık","Tatlı & Pastane","Kafe & Kahvaltı","Gezilecek yerler","Eğlence ve Sanat","Camiler","Konaklama","Market, Fırın, Kasap","Giyim, Teknoloji, Mağaza","Sağlık ve Bakım","Düğün ve Organizasyon","Çiçekçi","Ulaşım ve Araç","Banka ve ATM","Kargo ve Posta","Evcil Hayvan","Diğer hizmetler"];

fn key(r:&Record)->String{
    if let Some(id)=r.extra.get("Harita Linki").and_then(Value::as_str).and_then(crate::places::yer_kimligi){return format!("id|{id}");}
    let name=fold(&r.name);
    let lat=r.extra.get("Enlem").and_then(Value::as_f64);
    let lon=r.extra.get("Boylam").and_then(Value::as_f64);
    if let (Some(a),Some(b))=(lat,lon){
        let round=|v:f64|(v*1000.0).round_ties_even() as i64;
        return format!("{}|{}|{}",name,round(a),round(b));
    }
    format!("{}|m|{}",name,r.extra.get("Mahalle").and_then(Value::as_str).unwrap_or(""))
}

/// Prepare normalized records with original exclusions and deterministic order.
/// Caller supplies cached boundaries; no network, output files or global state.
pub fn prepare(request:Request)->Prepared{
    prepare_inner(request,|_|{})
}
#[derive(Debug,Serialize)]
pub struct Excluded{
    #[serde(rename="Yer")] pub name:String,
    #[serde(rename="Puan")] pub rating:Option<f64>,
    #[serde(rename="Yorum")] pub reviews:Option<u64>,
    #[serde(rename="Neden elendi")] pub reason:String,
}
#[derive(Debug,Serialize)]
pub struct Audit{
    pub prepared:Prepared,
    pub excluded:Vec<Excluded>,
}
/// Same preparation, with the original per-card exclusion reasons.
/// Duplicates and final manual-record filtering are not included, matching Python.
pub fn prepare_audit(request:Request)->Audit{
    let mut excluded=Vec::new();
    let prepared=prepare_inner(request,|row|excluded.push(row));
    Audit{prepared,excluded}
}
fn prepare_inner(request:Request,mut excluded:impl FnMut(Excluded))->Prepared{
    let fallback=Threshold{puan:request.min_rating,oy:request.min_reviews,puansiz:false};
    let default=Threshold{puan:0.0,oy:0,puansiz:true};
    let mut thresholds:HashMap<String,Threshold>=DEFAULT_GROUPS.iter().map(|s|(s.to_string(),default)).collect();
    thresholds.extend(request.thresholds);
    let aliases=HashMap::from([("Fatih Sultan Mehmet".to_owned(),"Fatih Sultan".to_owned())]);
    let mut records:Vec<Record>=Vec::new();
    let mut positions:HashMap<String,usize>=HashMap::new();
    let mut unrated=0;
    for card in request.cards{
        let reject=|rating:Option<(f64,u64)>,reason:String|Excluded{name:card.ad.trim().to_owned(),rating:rating.map(|r|r.0),reviews:rating.map(|r|r.1),reason};
        if kapali_mi(&card.metin){excluded(reject(None,"kalıcı olarak kapalı".into()));continue;}
        let rating=puan_oy(&card.yildiz,&card.metin);
        let coords=koordinat(&card.link);
        if coords.is_some_and(|p|!request.areas.iter().any(|a|mesafe_km((a.0,a.1),p)<=a.2)){excluded(reject(rating,"seçilen alanın dışında".into()));continue;}
        let (kind,address,price)=bilgi_ayikla(&card.metin);
        let (section,group)=siniflandir(&card.ad,&kind,&price);
        let threshold=thresholds.get(if FOOD.contains(&section){section}else{group}).copied().unwrap_or(fallback);
        if rating.is_none(){unrated+=1;}
        if !rating.map_or(threshold.puansiz,|(r,n)|r>=threshold.puan&&n>=threshold.oy){
            let reason=if rating.is_none(){"puan/yorum okunamadı".to_owned()}else{format!("eşiğin altında (en az {:?} puan / {} yorum)",threshold.puan,threshold.oy)};
            excluded(reject(rating,reason));continue;
        }
        if !request.sections.iter().any(|s|s==section){excluded(reject(rating,format!("seçili kategorilerde değil ({section})")));continue;}
        let (r,n)=rating.unwrap_or((0.0,0));
        let neighborhood=mahalle_bul(&address,coords,request.neighborhood_active,&request.boundaries,&aliases);
        let mut extra=Map::new();
        for (k,v) in [
            ("İlçe",json!(request.district)),("Mahalle",json!(neighborhood)),("Tür",json!(kind)),
            ("Fiyat",json!(price)),("Adres",json!(address)),("Enlem",json!(coords.map(|p|p.0))),
            ("Boylam",json!(coords.map(|p|p.1))),("Harita Linki",json!(card.link.split('?').next().unwrap_or("")))
        ]{extra.insert(k.to_owned(),v);}
        let record=Record{name:card.ad.trim().to_owned(),section:section.into(),group:group.into(),rating:r,reviews:n,
            score:guvenilir_skor(r,n,request.min_reviews,rating.is_none()),unrated:rating.is_none(),extra};
        let k=key(&record);
        if let Some(&i)=positions.get(&k){
            if record.score>records[i].score{records[i]=record;}
        }else{positions.insert(k,records.len());records.push(record);}
    }
    let mut records=esik_uygula(records,fallback,&thresholds);
    if !request.manual_places.is_empty(){
        let manual=crate::manual::convert(&request.manual_places,&request.district,request.min_reviews,true);
        crate::manual::merge(&mut records,manual);
        records=esik_uygula(records,fallback,&thresholds);
    }
    Prepared{records,unrated}
}

#[cfg(test)]
mod tests{
    use super::*;
    #[test]
    fn same_name_nearby_distinct_ids_survive(){
        let req:Request=serde_json::from_value(json!({"cards":[
            {"ad":"Kafe","yildiz":"4,7 yıldız 123","metin":"Kafe · Fatih Mah.","link":"!3d37.01000!4d37.79000!1s0x1:0x2"},
            {"ad":"Kafe","yildiz":"4,8 yıldız 123","metin":"Kafe · Fatih Mah.","link":"!3d37.01001!4d37.79001!1s0x1:0x3"}],
            "areas":[[37.01,37.79,5,null]],"sections":["Kafe & Kahvaltı"],"district":"Nizip","min_rating":0,"min_reviews":0})).unwrap();
        let prepared=prepare(req);
        assert_eq!(prepared.records.len(),2);
        assert_ne!(prepared.records[0].extra["Harita Linki"],prepared.records[1].extra["Harita Linki"]);
    }
}
