//! Restartable local batch processing; capture is explicit, no publishing.
use crate::{capture_bridge,legacy_import,native_capture,storage};
use serde::{Deserialize,Serialize};
use serde_json::Value;
use std::{collections::HashSet,path::{Path,PathBuf}};

#[derive(Debug,Default,Clone,Copy,PartialEq,Eq,Serialize,Deserialize)]
#[serde(rename_all="snake_case")]
pub enum Kind{#[default] Import,Capture,Native}
#[derive(Debug,Deserialize)]
pub struct Job{pub id:String,pub request:PathBuf,#[serde(default)] pub kind:Kind}
#[derive(Debug,Deserialize)]
pub struct Request{
    pub jobs:Vec<Job>,pub state_file:PathBuf,
    #[serde(default)] pub retry_failed:bool,
    #[serde(default)] pub allow_live:bool,
    #[serde(default)] pub stop_file:Option<PathBuf>,
}
#[derive(Debug,Serialize,Deserialize,Clone)]
pub struct Entry{
    pub id:String,pub request:PathBuf,pub status:String,pub message:String,
    #[serde(default,skip_serializing_if="is_import")] pub kind:Kind,
    #[serde(default)] pub output:Option<PathBuf>,
}
#[derive(Debug,Default,Serialize,Deserialize)]
pub struct State{pub version:u32,pub entries:Vec<Entry>}
fn is_import(kind:&Kind)->bool{*kind==Kind::Import}
fn read(path:&Path)->Result<String,std::io::Error>{std::fs::read_to_string(path).map(|s|s.trim_start_matches('\u{feff}').to_owned())}
fn save(path:&Path,state:&State)->Result<(),Box<dyn std::error::Error>>{
    storage::atomic_write(path,&serde_json::to_vec_pretty(state)?)?;Ok(())
}
fn execute(path:&Path,kind:Kind,allow_live:bool)->Result<PathBuf,Box<dyn std::error::Error>>{
    let input=read(path)?;
    let value:Value=serde_json::from_str(&input)?;
    match kind{
        Kind::Import=>Ok(legacy_import::run(serde_json::from_value(value)?)?.output_dir),
        Kind::Native=>{
            let req:native_capture::Request=serde_json::from_value(value)?;
            if !allow_live{return Err("native capture requires queue allow_live=true".into());}
            Ok(native_capture::run(req)?.output_dir)
        }
        Kind::Capture=>{
            let req:capture_bridge::Request=serde_json::from_value(value)?;
            if req.allow_live&&!allow_live{return Err("live capture requires queue allow_live=true".into());}
            Ok(capture_bridge::run(req)?.output_dir)
        }
    }
}
/// Sequentially execute explicit import requests; persist before and after each job.
/// A create-new lock rejects simultaneous workers. Interrupted jobs require manual
/// inspection and explicit retry with a fresh output directory.
pub fn run(req:Request)->Result<State,Box<dyn std::error::Error>>{
    let mut ids=HashSet::new();
    if req.jobs.iter().any(|j|j.id.trim().is_empty()||!ids.insert(j.id.clone())){return Err("job IDs must be nonempty and unique".into());}
    let parent=req.state_file.parent().filter(|p|!p.as_os_str().is_empty()).unwrap_or_else(||Path::new("."));
    std::fs::create_dir_all(parent)?;
    let mut lock_name=req.state_file.as_os_str().to_os_string();lock_name.push(".lock");
    let lock_path=PathBuf::from(lock_name);
    let _lock=Lock::acquire(lock_path)?;
    let mut state=if req.state_file.exists(){serde_json::from_str::<State>(&read(&req.state_file)?)?}else{State{version:1,entries:Vec::new()}};
    if state.version!=1{return Err("unsupported queue state version".into());}
    let mut seen=HashSet::new();
    if state.entries.iter().any(|e|!seen.insert(e.id.clone())){return Err("duplicate IDs in saved state".into());}
    // Validate existing job identity before any work; never repurpose a completed ID.
    for job in &req.jobs{
        if let Some(e)=state.entries.iter().find(|e|e.id==job.id){
            if e.request!=job.request||e.kind!=job.kind{return Err("request path or kind changed for existing job ID".into());}
        }
    }
    for job in req.jobs{
        if req.stop_file.as_ref().is_some_and(|p|p.exists()){break;}
        let pos=state.entries.iter().position(|e|e.id==job.id);
        if let Some(i)=pos{
            let e=&state.entries[i];
            if e.status=="done"{continue;}
            if !req.retry_failed{
                if job.kind!=Kind::Import{break;}
                continue;
            }
        }
        let i=pos.unwrap_or(state.entries.len());
        let entry=Entry{id:job.id,request:job.request,kind:job.kind,status:"running".into(),message:String::new(),output:None};
        if i==state.entries.len(){state.entries.push(entry);}else{state.entries[i]=entry;}
        save(&req.state_file,&state)?;
        match execute(&state.entries[i].request,job.kind,req.allow_live){
            Ok(path)=>{state.entries[i].status="done".into();state.entries[i].output=Some(path);}
            Err(error)=>{state.entries[i].status="failed".into();state.entries[i].message=error.to_string();}
        }
        save(&req.state_file,&state)?;
        // Stop on any capture failure, including a browser access challenge.
        // Imports retain legacy continue-on-error behavior.
        if job.kind!=Kind::Import&&state.entries[i].status=="failed"{break;}
    }
    Ok(state)
}
struct Lock{path:PathBuf}
impl Lock{
    fn acquire(path:PathBuf)->Result<Self,std::io::Error>{
        std::fs::OpenOptions::new().write(true).create_new(true).open(&path)?;
        Ok(Self{path})
    }
}
impl Drop for Lock{fn drop(&mut self){let _=std::fs::remove_file(&self.path);}}
