//! Local raw JSON import adapter for the existing Python scan and resume formats.
use crate::{bundle,pipeline::RawCard};
use serde::Deserialize;
use serde_json::{Map,Value};
use std::path::{Path,PathBuf};

#[derive(Debug,Deserialize)]
pub struct Request{
    pub raw_path:PathBuf,
    pub manual_path:Option<PathBuf>,
    pub bundle:bundle::Request,
}
fn read_json(path:&Path)->Result<Value,Box<dyn std::error::Error>>{
    let input=std::fs::read_to_string(path)?;
    Ok(serde_json::from_str(input.strip_prefix('\u{feff}').unwrap_or(&input))?)
}
/// Accept raw card lists or a resume object with a tum mapping.
/// Match the Python raw import's exact-link deduplication and order.
/// Reject malformed files rather than accidentally treating them as empty scans.
pub fn raw_cards(data:Value)->Result<Vec<RawCard>,Box<dyn std::error::Error>>{
    let list=match data{
        Value::Array(a)=>a,
        Value::Object(mut o)=>match o.remove("tum"){
            Some(Value::Object(m))=>m.into_iter().map(|(_,v)|v).collect(),
            _=>return Err("expected raw card array or resume object with tum mapping".into())
        },
        _=>return Err("expected raw card array or resume object".into())
    };
    let mut links=Map::new();
    for v in list{
        let link=v["link"].as_str().ok_or("raw card missing string link")?.to_owned();
        if link.trim().is_empty(){return Err("raw card has empty link".into());}
        links.insert(link,v);
    }
    if links.is_empty(){return Err("raw file has no cards".into());}
    Ok(links.into_iter().map(|(_,v)|serde_json::from_value(v)).collect::<Result<_,_>>()?)
}
/// Load only explicit local input files and produce a new offline output bundle.
pub fn run(request:Request)->Result<bundle::Summary,Box<dyn std::error::Error>>{
    let raw=read_json(&request.raw_path)?;
    let manual=request.manual_path.as_deref().map(read_json).transpose()?;
    run_values(request,raw,manual)
}
/// Scheduled imports consume the reviewed data, not a second read of mutable paths.
pub(crate) fn run_values(mut request:Request,raw:Value,manual:Option<Value>)->Result<bundle::Summary,Box<dyn std::error::Error>>{
    request.bundle.request.cards=raw_cards(raw)?;
    if let Some(manual)=manual{
        request.bundle.request.manual_places=manual.as_array().ok_or("manual file must be an array")?.clone();
    }
    bundle::run(request.bundle)
}
