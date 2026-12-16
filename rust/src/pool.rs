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
            for field in ["Telefon","Web","Adres2","Detay Tarihi"]{
                if !truthy(&r[field])&&truthy(&old[field]){r[field]=old[field].clone();}
            }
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
    }

}
