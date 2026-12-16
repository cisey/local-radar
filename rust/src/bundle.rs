//! A runnable offline command: raw cards to JSON, CSV, XLSX, KML and HTML.
//! Explicit output directory only; existing directories are never overwritten.
use crate::{excel,guide,pipeline,storage};
use serde::{Deserialize,Serialize};
use serde_json::{json,Value};
use std::{path::PathBuf,io::Write};

#[derive(Debug,Deserialize)]
pub struct Request{
    pub output_dir:PathBuf,
    pub title:String,
    pub today:String,
    #[serde(default)] pub food_only:bool,
    #[serde(default="yes")] pub shopping:bool,
    pub request:pipeline::Request,
}
fn yes()->bool{true}

#[derive(Debug,Serialize)]
pub struct Summary{
    pub output_dir:PathBuf,
    pub records:usize,
    pub unrated:usize,
    pub files:Vec<String>,
}

/// Build all contents before reserving a new output directory.
/// No browser launch, network, Git push, pool overwrite, or external service.
pub fn run(req:Request)->Result<Summary,Box<dyn std::error::Error>>{
    run_with_coverage(req,None)
}
/// Add coverage evidence to the same staged bundle before reserving its directory.
pub(crate) fn run_with_coverage(req:Request,coverage:Option<Value>)->Result<Summary,Box<dyn std::error::Error>>{
    if req.output_dir.exists(){return Err("output directory already exists; choose a new directory".into());}
    let parent=req.output_dir.parent().filter(|p|!p.as_os_str().is_empty()).unwrap_or_else(||std::path::Path::new("."));
    let audit=pipeline::prepare_audit(req.request);
    let prepared=audit.prepared;
    let exclusions:Vec<Value>=audit.excluded.iter().map(serde_json::to_value).collect::<Result<_,_>>()?;
    let records:Vec<Value>=prepared.records.iter().map(serde_json::to_value).collect::<Result<_,_>>()?;
    let guide=guide::prepare(guide::Request{records:records.clone(),today:req.today.clone(),food_only:req.food_only,shopping:req.shopping})?;
    let guide_json=serde_json::to_vec_pretty(&guide)?;
    let popular=crate::popular::render(crate::popular::Request{guide:serde_json::to_value(&guide)?,filename:"guide.html".into(),city:records.first().and_then(|r|r["İlçe"].as_str()).unwrap_or("").to_owned(),date:req.today.clone(),parent:String::new(),seo:String::new()});
    let html=guide::render(guide::RenderRequest{guide,title:req.title,date:req.today,seo:String::new(),province_link:String::new(),popular_banner:String::new()})?;
    let mut payloads=vec![
        ("excluded.csv",storage::csv_text(&exclusions,&["Yer","Puan","Yorum","Neden elendi"]).into_bytes()),
        ("places.json",serde_json::to_vec_pretty(&storage::json_rows(&records,storage::POOL_FIELDS))?),
        ("places.csv",storage::csv_text(&records,storage::POOL_FIELDS).into_bytes()),
        ("places.xlsx",excel::xlsx_bytes(&records)?),
        ("places.kml",storage::kml_text(&records).into_bytes()),
        ("guide.json",guide_json),
        ("guide.html",html.into_bytes()),
    ];
    if let Some(html)=popular{payloads.push(("popular.html",html.into_bytes()));}
    if let Some(coverage)=coverage{payloads.push(("adaptive-coverage.json",serde_json::to_vec_pretty(&coverage)?));}
    let summary=Summary{output_dir:req.output_dir.clone(),records:records.len(),unrated:prepared.unrated,
        files:payloads.iter().map(|(name,_)|(*name).to_owned()).chain(std::iter::once("summary.json".into())).collect()};
    std::fs::create_dir_all(parent)?;
    // Stage all files in the same parent; reserve final directory exclusively.
    let stage=tempfile::tempdir_in(parent)?;
    for (name,data) in payloads{storage::atomic_write(&stage.path().join(name),&data)?;}
    storage::atomic_write(&stage.path().join("summary.json"),&serde_json::to_vec_pretty(&json!(&summary))?)?;
    std::fs::create_dir(&req.output_dir)?;
    // summary.json is last and installed atomically: a partial write cannot
    // masquerade as a completion marker. Existing destinations are never replaced.
    for name in &summary.files{
        let mut output=tempfile::NamedTempFile::new_in(&req.output_dir)?;
        output.write_all(&std::fs::read(stage.path().join(name))?)?;
        output.as_file().sync_all()?;
        output.persist_noclobber(req.output_dir.join(name)).map_err(|e|e.error)?;
    }
    Ok(summary)
}
