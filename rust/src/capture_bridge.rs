//! Transitional local process boundary: existing Python capture -> Rust export.
//! The caller explicitly selects either a local fixture or live capture.
use crate::{bundle,legacy_import};
use serde::Deserialize;
use std::{path::{Path,PathBuf},process::{Command,Stdio}};

#[derive(Debug,Deserialize)]
pub struct Request{
    pub python:PathBuf,
    pub bridge_script:PathBuf,
    pub capture_config:PathBuf,
    pub workspace:PathBuf,
    pub fixture:Option<PathBuf>,
    #[serde(default)] pub allow_live:bool,
    #[serde(default)] pub resume:bool,
    pub manual_path:Option<PathBuf>,
    #[serde(default)] pub log_path:Option<PathBuf>,
    pub bundle:bundle::Request,
}

/// Desktop accepts explicit local request files only.
pub fn load_desktop_request(path:&Path)->Result<Request,Box<dyn std::error::Error>>{
    let input=std::fs::read_to_string(path)?;
    let req:Request=serde_json::from_str(input.strip_prefix('\u{feff}').unwrap_or(&input))?;
    if !req.allow_live||req.fixture.is_some(){return Err("masaüstü canlı tarama isteği allow_live=true içermelidir; fixture olmamalıdır".into());}
    if [&req.python,&req.bridge_script,&req.capture_config,&req.workspace,&req.bundle.output_dir].iter().any(|p|!p.is_absolute()){
        return Err("Python, betik, ayar, çalışma ve çıktı yolları tam yol olmalıdır".into());
    }
    if !req.python.is_file()||!req.bridge_script.is_file()||!req.capture_config.is_file(){return Err("Python, betik veya ayar dosyası bulunamadı".into());}
    if req.manual_path.as_ref().is_some_and(|p|!p.is_absolute()||!p.is_file()){return Err("manuel dosya bulunamadı veya tam yol değil".into());}
    if req.log_path.as_ref().is_some_and(|p|!p.is_absolute()||p.exists()){return Err("günlük yolu yeni ve tam yol olmalıdır".into());}
    if req.bundle.output_dir.exists(){return Err("çıktı klasörü zaten var".into());}
    if req.resume!=req.workspace.is_dir(){return Err("yeni taramada çalışma klasörü bulunmamalı, devamda bulunmalıdır".into());}
    Ok(req)
}

/// Ask the isolated helper to save partial data and stop.
pub fn request_stop(workspace:&Path)->Result<(),Box<dyn std::error::Error>>{
    if !workspace.join(".capture.lock").is_file(){return Err("tarama çalışma klasörü henüz hazır değil veya tarama bitti".into());}
    if workspace.join("capture.json").exists(){return Err("tarama tamamlandı".into());}
    let marker=workspace.join("STOP");
    match std::fs::OpenOptions::new().write(true).create_new(true).open(marker){
        Ok(_)=>Ok(()),
        Err(e) if e.kind()==std::io::ErrorKind::AlreadyExists=>Ok(()),
        Err(e)=>Err(e.into()),
    }
}

#[derive(Debug)]
pub(crate) struct CompletedEmpty;
impl std::fmt::Display for CompletedEmpty{
    fn fmt(&self,f:&mut std::fmt::Formatter<'_>)->std::fmt::Result{write!(f,"completed_empty: approved searches completed; no cards; no bundle generated")}
}
impl std::error::Error for CompletedEmpty{}

/// Run the isolated capture helper without a shell. A successful capture is
/// the only input to the Rust export. Failed/stopped capture is not published.
pub fn run(req:Request)->Result<bundle::Summary,Box<dyn std::error::Error>>{
    run_inner(req,None)
}
/// Only the reviewed queue can supply this bound. The Python helper checks it
/// independently before opening a browser and at every search.
pub(crate) fn run_scheduled(req:Request,limit:usize,plan:&Path)->Result<bundle::Summary,Box<dyn std::error::Error>>{
    if !req.allow_live||req.fixture.is_some()||req.resume||limit==0{return Err("invalid scheduled hybrid request".into());}
    run_inner(req,Some((limit,plan)))
}
fn run_inner(req:Request,limit:Option<(usize,&Path)>)->Result<bundle::Summary,Box<dyn std::error::Error>>{
    if req.fixture.is_some()==req.allow_live{
        return Err("select exactly one mode: fixture or explicitly authorized live capture".into());
    }
    if req.bundle.output_dir.exists(){return Err("output directory already exists".into());}
    let mut child=Command::new(&req.python);
    if limit.is_some(){child.args(["-I","-B","-X","utf8"]);}
    child.arg(&req.bridge_script).arg("--config").arg(&req.capture_config).arg("--workspace").arg(&req.workspace);
    if let Some(fixture)=&req.fixture{child.arg("--fixture").arg(fixture);}
    else{child.arg("--live");}
    if req.resume{child.arg("--resume");}
    if let Some((n,plan))=limit{child.arg("--scheduled-max-searches").arg(n.to_string()).arg("--approved-searches").arg(plan);}
    let stderr=if let Some(path)=&req.log_path{
        Stdio::from(std::fs::OpenOptions::new().write(true).create_new(true).open(path)?)
    }else{Stdio::inherit()};
    let status=child.env("PYTHONUTF8","1").env("PYTHONIOENCODING","utf-8")
        .stdin(Stdio::null()).stdout(Stdio::null()).stderr(stderr).status()?;
    if status.code()==Some(3){
        if let Some((n,_))=limit{
            let marker:serde_json::Value=serde_json::from_reader(std::fs::File::open(req.workspace.join("capture-status.json"))?)?;
            if marker["status"]=="completed_empty"&&marker["planned"].as_u64()==Some(n as u64)&&marker["completed"].as_u64()==Some(n as u64)&&!req.workspace.join("capture.json").exists()&&!req.workspace.join("partial.json").exists(){
                return Err(CompletedEmpty.into());
            }
        }
        return Err("unverified empty capture status; no bundle generated".into());
    }
    if !status.success(){return Err(format!("capture failed ({status}); inspect the workspace; no bundle was generated").into());}
    legacy_import::run(legacy_import::Request{
        raw_path:req.workspace.join("capture.json"),manual_path:req.manual_path,bundle:req.bundle
    })
}

#[cfg(test)]
mod tests{
    use super::*;
    #[test]
    fn stop_requires_active_workspace(){
        let dir=tempfile::tempdir().unwrap();
        let workspace=dir.path().join("capture");
        assert!(request_stop(&workspace).is_err());
        assert!(!workspace.exists());
        std::fs::create_dir(&workspace).unwrap();
        std::fs::write(workspace.join(".capture.lock"),b"").unwrap();
        request_stop(&workspace).unwrap();
        request_stop(&workspace).unwrap();
        assert!(workspace.join("STOP").is_file());
        std::fs::write(workspace.join("capture.json"),b"[]").unwrap();
        assert!(request_stop(&workspace).is_err());
    }
}
