//! Merge explicitly supplied, previously collected detail fields offline.
//! Exact canonical link only, no name-based guesses, network or publishing.
use chrono::NaiveDate;
use serde::{Deserialize,Serialize};
use serde_json::{json,Value};
use std::{collections::{BTreeMap,HashMap,HashSet},io::Write,path::{Path,PathBuf}};
type Error=Box<dyn std::error::Error>;
const FIELDS:[&str;3]=["Telefon","Web","Adres2"];

#[derive(Debug,Deserialize)]
pub struct Detail{
    pub link:String,
    #[serde(rename="Detay Tarihi")] pub date:String,
    #[serde(default,rename="Telefon")] pub phone:String,
    #[serde(default,rename="Web")] pub website:String,
    #[serde(default,rename="Adres2")] pub address:String,
}
#[derive(Debug,Deserialize)]
pub struct Request{
    pub records:Vec<Value>,
    pub details:Vec<Detail>,
}
#[derive(Debug,Serialize)]
pub struct Decision{
    pub detail_index:usize,
    pub record_index:Option<usize>,
    pub status:&'static str,
    pub changed_fields:Vec<&'static str>,
}
#[derive(Debug,Serialize)]
pub struct Report{
    pub records:Vec<Value>,
    pub decisions:Vec<Decision>,
    pub updated:usize,
}
fn date(s:&str)->Result<NaiveDate,Error>{
    Ok(NaiveDate::parse_from_str(s,"%d.%m.%Y")?)
}
fn key(link:&str)->Option<&str>{
    let key=link.trim().split('?').next()?;
    let u=reqwest::Url::parse(key).ok()?;
    if u.scheme()!="https"||u.host_str()!=Some("www.google.com")||u.port().is_some()||!u.username().is_empty()||u.password().is_some()||!u.path().starts_with("/maps/place/"){return None;}
    Some(key)
}
fn web_ok(s:&str)->bool{
    reqwest::Url::parse(s).is_ok_and(|u|matches!(u.scheme(),"http"|"https")&&u.host_str().is_some()&&u.username().is_empty()&&u.password().is_none())
}
/// Keep original record order and every non-detail field. Missing observations
/// cannot erase existing values. Same-date contradictory values are not guessed.
pub fn merge(req:Request)->Result<Report,Error>{
    if req.records.len()>500_000||req.details.len()>100_000{return Err("detail import size limit".into());}
    let mut records=req.records;
    let mut index:HashMap<String,Vec<usize>>=HashMap::new();
    for (i,r) in records.iter().enumerate(){
        if !r.is_object(){return Err("record must be an object".into());}
        if let Some(k)=r["Harita Linki"].as_str().and_then(key){index.entry(k.to_owned()).or_default().push(i);}
    }
    let mut observed=HashSet::new();
    let mut duplicate=HashSet::new();
    for d in &req.details{
        if let Some(k)=key(&d.link){
            if !observed.insert(k){duplicate.insert(k);}
        }
    }
    let mut decisions=Vec::with_capacity(req.details.len());
    let mut updated=0;
    for (i,d) in req.details.iter().enumerate(){
        let mut result=Decision{detail_index:i,record_index:None,status:"invalid_link",changed_fields:Vec::new()};
        let Some(k)=key(&d.link)else{decisions.push(result);continue};
        if duplicate.contains(k){result.status="duplicate_detail";decisions.push(result);continue;}
        let Some(ids)=index.get(k)else{result.status="unmatched";decisions.push(result);continue};
        if ids.len()!=1{result.status="ambiguous_record";decisions.push(result);continue;}
        let ri=ids[0];result.record_index=Some(ri);
        let Ok(observed_date)=date(&d.date)else{result.status="invalid_date";decisions.push(result);continue};
        let r=&mut records[ri];
        let values=[d.phone.trim(),d.website.trim(),d.address.trim()];
        if values.iter().any(|v|v.len()>4096||v.chars().any(char::is_control))||(!values[1].is_empty()&&!web_ok(values[1])){
            result.status="invalid_detail";decisions.push(result);continue;
        }
        if values.iter().all(|v|v.is_empty()){result.status="empty_detail";decisions.push(result);continue;}
        let old_date=match r.get("Detay Tarihi"){
            None|Some(Value::Null)=>None,
            Some(Value::String(s)) if s.trim().is_empty()=>None,
            Some(Value::String(s))=>match date(s){
                Ok(x)=>Some(x),
                Err(_)=>{result.status="invalid_existing_date";decisions.push(result);continue;}
            },
            _=>{result.status="invalid_existing_date";decisions.push(result);continue;}
        };
        if old_date.is_some_and(|old|old>observed_date){result.status="older_detail";decisions.push(result);continue;}
        if FIELDS.iter().any(|&f|r.get(f).is_some_and(|v|!v.is_null()&&!v.is_string())){
            result.status="invalid_existing_detail";decisions.push(result);continue;
        }
        if old_date==Some(observed_date)&&FIELDS.iter().zip(values).any(|(&f,v)|!v.is_empty()&&r[f].as_str().is_some_and(|old|!old.is_empty()&&old!=v)){
            result.status="same_date_conflict";decisions.push(result);continue;
        }
        for (f,v) in FIELDS.into_iter().zip(values){
            if !v.is_empty()&&r[f].as_str()!=Some(v){r[f]=json!(v);result.changed_fields.push(f);}
        }
        if r["Detay Tarihi"].as_str()!=Some(d.date.as_str()){
            r["Detay Tarihi"]=json!(d.date);result.changed_fields.push("Detay Tarihi");
        }
        result.status=if result.changed_fields.is_empty(){"unchanged"}else{updated+=1;"updated"};
        decisions.push(result);
    }
    Ok(Report{records,decisions,updated})
}

#[derive(Debug,Deserialize)]
pub struct ExportRequest{pub records:PathBuf,pub details:PathBuf,pub output:PathBuf}
#[derive(Debug,Serialize)]
pub struct Summary{pub output:PathBuf,pub records:usize,pub updated:usize,pub decisions:usize,pub counts:BTreeMap<String,usize>}
fn read<T:serde::de::DeserializeOwned>(path:&Path)->Result<T,Error>{
    let data=std::fs::read_to_string(path)?;
    Ok(serde_json::from_str(data.strip_prefix('\u{feff}').unwrap_or(&data))?)
}
/// Export an atomic, non-overwriting report. Original files are only read.
pub fn export(req:ExportRequest)->Result<Summary,Error>{
    if req.output.exists(){return Err("detail report already exists".into());}
    let parent=req.output.parent().filter(|p|!p.as_os_str().is_empty()).unwrap_or_else(||Path::new("."));
    if !parent.is_dir(){return Err("report parent directory missing".into());}
    let report=merge(Request{records:read(&req.records)?,details:read(&req.details)?})?;
    let mut counts=BTreeMap::new();
    for decision in &report.decisions{*counts.entry(decision.status.to_owned()).or_insert(0)+=1;}
    let summary=Summary{output:req.output.clone(),records:report.records.len(),updated:report.updated,decisions:report.decisions.len(),counts};
    let mut temp=tempfile::NamedTempFile::new_in(parent)?;
    serde_json::to_writer_pretty(&mut temp,&report)?;
    temp.write_all(b"\n")?;
    temp.as_file().sync_all()?;
    temp.persist_noclobber(&req.output).map_err(|e|e.error)?;
    Ok(summary)
}
