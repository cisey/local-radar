//! Deterministic in-memory pool merging. The caller controls all disk writes.
use serde::{Deserialize,Serialize};
use serde_json::{Map,Value};
use std::collections::HashSet;

#[derive(Debug,Deserialize)]
pub struct MergeRequest {
    pub pool:Map<String,Value>,
    pub records:Vec<Value>,
    pub district:String,
    pub today:String,
    #[serde(default)] pub full_scan:bool,
}
#[derive(Debug,Serialize)]
pub struct MergeResult{
    pub pool:Map<String,Value>,
    pub new:usize,
    pub updated:usize,
    pub missing:usize,
}
fn truthy(v:&Value)->bool{
    match v {Value::Null=>false,Value::Bool(b)=>*b,Value::String(s)=>!s.is_empty(),Value::Array(a)=>!a.is_empty(),Value::Object(o)=>!o.is_empty(),Value::Number(n)=>n.as_f64()!=Some(0.0)}
}
const DETAIL_FIELDS:[&str;3]=["Telefon","Web","Adres2"];
const DETAIL_DATES:&str="Detay Alan Tarihleri";
fn detail_date(row:&Value,field:&str)->Option<crate::civil_date::Date>{
    let value=if let Some(dates)=row.get(DETAIL_DATES).and_then(Value::as_object){
        // An explicit null means the observation date is unknown.
        dates.get(field).unwrap_or(&Value::Null)
    }else{&row["Detay Tarihi"]};
    crate::civil_date::Date::parse(value.as_str()?).ok()
}
fn merge_details(old:&Value,row:&mut Value){
    let mut dates=Map::new();
    for field in DETAIL_FIELDS{
        let old_value=old[field].as_str().filter(|s|!s.trim().is_empty());
        let new_value=row[field].as_str().filter(|s|!s.trim().is_empty());
        let old_date=detail_date(old,field);
        let new_date=detail_date(row,field);
        let keep=old_value.is_some()&&(new_value.is_none()||
            (old_value!=new_value&&old_date.is_some()&&new_date.is_none_or(|d|Some(d)<=old_date)));
        let date=if keep{
            row[field]=old[field].clone();old_date
        }else if new_value.is_some(){if new_value==old_value{new_date.max(old_date)}else{new_date}}
        else{None};
        if row[field].as_str().is_some_and(|s|!s.trim().is_empty()){
            dates.insert(field.into(),date.map(|d|Value::String(d.format())).unwrap_or(Value::Null));
        }
    }
    if let Some(latest)=dates.values().chain([&old["Detay Tarihi"],&row["Detay Tarihi"]]).filter_map(Value::as_str).filter_map(|s|crate::civil_date::Date::parse(s).ok()).max(){row["Detay Tarihi"]=Value::String(latest.format());}
    if !dates.is_empty(){row[DETAIL_DATES]=Value::Object(dates);}
}

/// Merge using the original exact link key and preserve first-seen date and district.
/// Missing records are counted, never deleted.
pub fn merge(req:MergeRequest)->Result<MergeResult,&'static str>{
    let mut pool=req.pool;
    let mut seen=HashSet::new();
    let mut groups=HashSet::new();
    let (mut new,mut updated)=(0,0);
    for mut r in req.records{
        let link=r["Harita Linki"].as_str().ok_or("missing map link")?.to_owned();
        seen.insert(link.clone());
        groups.insert(r["Grup"].as_str().map(str::to_owned));
        let first=if let Some(old)=pool.get(&link).filter(|v|truthy(v)){
            updated+=1;
            merge_details(old,&mut r);
            if truthy(&old["İlçe"]){r["İlçe"]=old["İlçe"].clone();}
            old.get("İlk Görülme").cloned().unwrap_or_else(||Value::String(req.today.clone()))
        }else{new+=1;Value::String(req.today.clone())};
        r["İlk Görülme"]=first;
        r["Son Görülme"]=Value::String(req.today.clone());
        pool.insert(link,r);
    }
    let missing=if req.full_scan&&!req.district.is_empty(){
        pool.iter().filter(|(link,v)|v["İlçe"]==req.district.as_str()&&!seen.contains(*link)
            &&v["Son Görülme"]!=req.today.as_str()&&groups.contains(&v["Grup"].as_str().map(str::to_owned))).count()
    }else{0};
    Ok(MergeResult{pool,new,updated,missing})
}

#[cfg(test)]
mod tests{
    use super::*;
    use serde_json::json;
    #[test]
    fn preserves_dates(){
        let request:MergeRequest=serde_json::from_value(json!({"pool":{"A":{"Harita Linki":"A","İlçe":"Old","İlk Görülme":"01.01.2026"}},"records":[{"Harita Linki":"A","İlçe":"New","Grup":"Kafe"}],"district":"New","today":"16.12.2026"})).unwrap();
        let result=merge(request).unwrap();
        assert_eq!(result.updated,1);assert_eq!(result.pool["A"]["İlçe"],"Old");
        assert_eq!(result.pool["A"]["İlk Görülme"],"01.01.2026");
    }
    #[test]
    fn missing_new_details_do_not_erase_old_observations(){
        let req:MergeRequest=serde_json::from_value(json!({"pool":{"A":{"Harita Linki":"A","Telefon":"123","Web":"https://example.org","Adres2":"Old","Detay Tarihi":"01.01.2026"}},"records":[{"Harita Linki":"A","Telefon":"","Web":null}],"district":"Nizip","today":"16.12.2026"})).unwrap();
        let out=merge(req).unwrap();
        assert_eq!(out.pool["A"]["Telefon"],"123");
        assert_eq!(out.pool["A"]["Web"],"https://example.org");
        assert_eq!(out.pool["A"]["Adres2"],"Old");
        assert_eq!(out.pool["A"]["Detay Tarihi"],"01.01.2026");
        assert_eq!(out.pool["A"]["Detay Alan Tarihleri"]["Telefon"],"01.01.2026");
    }

    #[test]
    fn detail_dates_distinguish_retained_and_new_fields(){
        let req:MergeRequest=serde_json::from_value(json!({"pool":{"A":{"Harita Linki":"A","Telefon":"123","Web":"https://old.example","Detay Tarihi":"01.01.2026"}},"records":[{"Harita Linki":"A","Web":"https://new.example","Detay Tarihi":"16.12.2026"}],"district":"Nizip","today":"16.12.2026"})).unwrap();
        let out=merge(req).unwrap();
        let r=&out.pool["A"];
        assert_eq!(r["Telefon"],"123");
        assert_eq!(r["Web"],"https://new.example");
        assert_eq!(r["Detay Alan Tarihleri"]["Telefon"],"01.01.2026");
        assert_eq!(r["Detay Alan Tarihleri"]["Web"],"16.12.2026");
    }

}
