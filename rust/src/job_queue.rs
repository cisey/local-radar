//! Restartable local batch processing; capture is explicit, no publishing.
use crate::{capture_bridge,legacy_import,native_capture,storage};
use serde::{Deserialize,Serialize};
use serde_json::Value;
use std::{collections::{HashMap,HashSet},path::{Path,PathBuf},sync::Arc};

#[derive(Debug,Default,Clone,Copy,PartialEq,Eq,Serialize,Deserialize)]
#[serde(rename_all="snake_case")]
pub enum Kind{#[default] Import,Capture,Native}
#[derive(Debug,Clone,Serialize,Deserialize)]
pub struct Job{pub id:String,pub request:PathBuf,#[serde(default)] pub kind:Kind}
#[derive(Debug,Clone,Serialize,Deserialize)]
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
/// Read a queue state without mutating it.
pub fn read_state(path:&Path)->Result<State,Box<dyn std::error::Error>>{
    if !path.exists(){return Ok(State{version:1,entries:Vec::new()});}
    let state:State=serde_json::from_str(&read(path)?)?;
    if state.version!=1{return Err("unsupported queue state version".into());}
    Ok(state)
}
fn sidecar(path:&Path,suffix:&str)->PathBuf{
    let mut name=path.as_os_str().to_os_string();name.push(suffix);PathBuf::from(name)
}
/// Create a new queue in its own directory. Never start work or authorize live capture.
pub fn create_desktop(folder:&Path,paths:&[PathBuf],kind:Kind)->Result<PathBuf,Box<dyn std::error::Error>>{
    let jobs:Vec<_>=paths.iter().cloned().map(|p|(p,kind)).collect();
    create_mixed_desktop(folder,&jobs)
}
/// Build an ordered mixed queue from explicit user-selected request kinds.
/// Creates only the queue definition; never launches a browser or approves work.
pub fn create_mixed_desktop(folder:&Path,paths:&[(PathBuf,Kind)])->Result<PathBuf,Box<dyn std::error::Error>>{
    use std::io::Write;
    if paths.is_empty()||paths.len()>1000{return Err("queue must have 1–1000 jobs".into());}
    let parent=folder.parent().ok_or("queue parent missing")?.canonicalize()?;
    let folder=parent.join(folder.file_name().ok_or("queue folder name missing")?);
    let mut seen=HashSet::new();
    let mut jobs=Vec::new();
    for (path,kind) in paths{
        let request=path.canonicalize()?;
        if !request.is_file()||!seen.insert(request.clone()){return Err("duplicate or missing request file".into());}
        let value:Value=serde_json::from_str(&read(&request)?)?;
        // Parse real request schemas, without invoking their execution.
        match kind{
            Kind::Import=>{let _:legacy_import::Request=serde_json::from_value(value)?;}
            Kind::Capture=>{let _:capture_bridge::Request=serde_json::from_value(value)?;}
            Kind::Native=>{let _:native_capture::Request=serde_json::from_value(value)?;}
        }
        jobs.push(Job{id:format!("job-{:04}",jobs.len()+1),request,kind:*kind});
    }
    let state_file=folder.join("state.json");
    let req=Request{jobs,state_file:state_file.clone(),retry_failed:false,allow_live:false,stop_file:Some(sidecar(&state_file,".stop"))};
    let bytes=serde_json::to_vec_pretty(&req)?;
    std::fs::create_dir(&folder)?;
    let path=folder.join("queue.json");
    let mut temp=tempfile::NamedTempFile::new_in(&folder)?;
    temp.write_all(&bytes)?;temp.as_file().sync_all()?;
    temp.persist_noclobber(&path).map_err(|e|e.error)?;
    Ok(path)
}
/// Load a local queue for review. Do not carry live authorization or retry
/// authorization from disk into the interactive UI.
pub fn load_desktop(path:&Path)->Result<Request,Box<dyn std::error::Error>>{
    let mut req:Request=serde_json::from_str(&read(path)?)?;
    if req.jobs.is_empty()||req.jobs.len()>1000{return Err("queue must have 1–1000 jobs".into());}
    if !req.state_file.is_absolute()||req.jobs.iter().any(|j|!j.request.is_absolute()||!j.request.is_file()){
        return Err("absolute state and existing request paths required".into());
    }
    if req.state_file==path||req.jobs.iter().any(|j|j.request==req.state_file){return Err("queue state cannot replace an input".into());}
    if req.state_file.exists(){
        let canonical=req.state_file.canonicalize()?;
        if path.canonicalize()?==canonical||req.jobs.iter().any(|j|j.request.canonicalize().is_ok_and(|p|p==canonical)){return Err("queue state aliases input".into());}
    }
    read_state(&req.state_file)?;
    let mut ids=HashSet::new();
    if req.jobs.iter().any(|j|j.id.trim().is_empty()||!ids.insert(j.id.clone())){return Err("invalid job IDs".into());}
    // Protect input paths from state sidecars as well as the state itself.
    let stop=sidecar(&req.state_file,".stop");
    let lock=sidecar(&req.state_file,".lock");
    for side in [&stop,&lock]{
        if side==path||req.jobs.iter().any(|j|&j.request==side){return Err("queue sidecar conflicts with an input".into());}
        if side.exists(){
            let canonical=side.canonicalize()?;
            if path.canonicalize()?==canonical||req.jobs.iter().any(|j|j.request.canonicalize().is_ok_and(|p|p==canonical)){return Err("queue sidecar aliases input".into());}
        }
    }
    req.stop_file=Some(stop);
    req.allow_live=false;req.retry_failed=false;
    Ok(req)
}
/// Clear only an empty queue pause marker, while holding the worker lock.
pub fn clear_pause(req:&Request)->Result<(),Box<dyn std::error::Error>>{
    let marker=sidecar(&req.state_file,".stop");
    if req.stop_file.as_ref()!=Some(&marker){return Err("unexpected pause marker".into());}
    protect_queue_paths(req)?;
    let _lock=Lock::acquire(sidecar(&req.state_file,".lock"))?;
    protect_queue_paths(req)?;
    let meta=std::fs::symlink_metadata(&marker)?;
    if !meta.file_type().is_file()||meta.len()!=0{return Err("pause marker is not an empty regular file".into());}
    if req.jobs.iter().any(|j|j.request.canonicalize().is_ok_and(|p|marker.canonicalize().is_ok_and(|m|p==m))){
        return Err("pause marker aliases job input".into());
    }
    std::fs::remove_file(marker)?;
    Ok(())
}
/// Stop between jobs only. Never remove a pre-existing marker automatically.
pub fn request_pause(path:&Path)->Result<(),Box<dyn std::error::Error>>{
    match std::fs::OpenOptions::new().write(true).create_new(true).open(path){
        Ok(_)=>Ok(()),
        Err(e) if e.kind()==std::io::ErrorKind::AlreadyExists=>Ok(()),
        Err(e)=>Err(e.into()),
    }
}
/// Check state/marker/lock destinations again immediately before execution.
/// Canonicalize the existing parent even when the destination does not exist.
fn path_identity(path:&Path)->Result<PathBuf,Box<dyn std::error::Error>>{
    if path.exists(){return Ok(path.canonicalize()?);}
    let parent=path.parent().filter(|p|!p.as_os_str().is_empty()).unwrap_or_else(||Path::new("."));
    Ok(parent.canonicalize()?.join(path.file_name().ok_or("missing file name")?))
}
fn protect_queue_paths(req:&Request)->Result<(),Box<dyn std::error::Error>>{
    let state=path_identity(&req.state_file)?;
    let lock=path_identity(&sidecar(&req.state_file,".lock"))?;
    let stop=req.stop_file.as_ref().map(|p|path_identity(p)).transpose()?;
    if state==lock||stop.as_ref().is_some_and(|p|*p==state||*p==lock){return Err("queue state/lock/stop path collision".into());}
    for job in &req.jobs{
        let input=match path_identity(&job.request){
            Ok(path)=>path,
            Err(e) if !job.request.exists()&&e.downcast_ref::<std::io::Error>().is_some_and(|e|e.kind()==std::io::ErrorKind::NotFound)=>continue,
            Err(e)=>return Err(e),
        };
        if input==state||input==lock||stop.as_ref()==Some(&input){return Err("queue state or sidecar aliases job request".into());}
    }
    // Refuse symlink or directory destinations; no arbitrary sidecar deletion.
    for path in std::iter::once(req.state_file.clone()).chain(std::iter::once(sidecar(&req.state_file,".lock"))).chain(req.stop_file.clone()){
        match std::fs::symlink_metadata(path){
            Ok(meta) if !meta.file_type().is_file()=>return Err("queue state or marker is not a regular file".into()),
            Ok(_)=>{},
            Err(e) if e.kind()==std::io::ErrorKind::NotFound=>{},
            Err(e)=>return Err(e.into()),
        }
    }
    Ok(())
}
fn execute(input:&str,kind:Kind,allow_live:bool)->Result<PathBuf,Box<dyn std::error::Error>>{
    let value:Value=serde_json::from_str(input.trim_start_matches('\u{feff}'))?;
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
pub fn run(req:Request)->Result<State,Box<dyn std::error::Error>>{run_inner(req,None)}
fn run_inner(req:Request,frozen:Option<Vec<FrozenJob>>)->Result<State,Box<dyn std::error::Error>>{
    let mut ids=HashSet::new();
    if req.jobs.iter().any(|j|j.id.trim().is_empty()||!ids.insert(j.id.clone())){return Err("job IDs must be nonempty and unique".into());}
    let parent=req.state_file.parent().filter(|p|!p.as_os_str().is_empty()).unwrap_or_else(||Path::new("."));
    std::fs::create_dir_all(parent)?;
    protect_queue_paths(&req)?;
    let mut lock_name=req.state_file.as_os_str().to_os_string();lock_name.push(".lock");
    let lock_path=PathBuf::from(lock_name);
    let _lock=Lock::acquire(lock_path)?;
    protect_queue_paths(&req)?;
    let mut state=read_state(&req.state_file)?;
    let mut seen=HashSet::new();
    if state.entries.iter().any(|e|!seen.insert(e.id.clone())){return Err("duplicate IDs in saved state".into());}
    // Validate existing job identity before any work; never repurpose a completed ID.
    for job in &req.jobs{
        if let Some(e)=state.entries.iter().find(|e|e.id==job.id){
            if e.request!=job.request||e.kind!=job.kind{return Err("request path or kind changed for existing job ID".into());}
        }
    }
    for (index,job) in req.jobs.into_iter().enumerate(){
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
        // Check just before each job and execute only the reviewed bytes, never a reread.
        let input=if let Some(snapshots)=&frozen{
            let snapshot=&snapshots[index];
            snapshot.verify(&job.request)?;
            Ok(std::str::from_utf8(&snapshot.bytes)?.to_owned())
        }else{read(&job.request).map_err(|e|->Box<dyn std::error::Error>{e.into()})};
        let i=pos.unwrap_or(state.entries.len());
        let entry=Entry{id:job.id,request:job.request,kind:job.kind,status:"running".into(),message:String::new(),output:None};
        if i==state.entries.len(){state.entries.push(entry);}else{state.entries[i]=entry;}
        save(&req.state_file,&state)?;
        match input.and_then(|input|{
            if job.kind==Kind::Import{
                if let Some(snapshots)=&frozen{
                    return snapshots[index].import(&input);
                }
            }
            if job.kind==Kind::Capture{
                if let Some(snapshot)=frozen.as_ref().map(|jobs|&jobs[index]){
                    if snapshot.hybrid_limit.is_some(){return snapshot.hybrid(&input,req.allow_live);}
                }
            }
            execute(&input,job.kind,req.allow_live)
        }){
            Ok(path)=>{state.entries[i].status="done".into();state.entries[i].output=Some(path);}
            Err(error)=>{state.entries[i].status=if error.is::<capture_bridge::CompletedEmpty>(){"completed_empty"}else{"failed"}.into();state.entries[i].message=error.to_string();}
        }
        save(&req.state_file,&state)?;
        // Stop on any capture failure, including a browser access challenge.
        // Imports retain legacy continue-on-error behavior.
        if job.kind!=Kind::Import&&matches!(state.entries[i].status.as_str(),"failed"|"completed_empty"){break;}
    }
    Ok(state)
}
/// In-memory frozen request files. No persistent authorization.
pub struct FrozenQueue{
    request:Request,
    jobs:Vec<FrozenJob>,
    preview:Vec<String>,
}
type SnapshotCache=HashMap<PathBuf,Arc<[u8]>>;
struct FrozenInput{path:PathBuf,canonical:PathBuf,bytes:Arc<[u8]>}
impl FrozenInput{
    fn new(path:&Path,remaining:&mut usize,cache:&mut SnapshotCache)->Result<Self,Box<dyn std::error::Error>>{
        if !path.is_absolute()||!path.is_file(){return Err("scheduled input must be an existing absolute file".into());}
        let canonical=path.canonicalize()?;
        let bytes=if let Some(existing)=cache.get(&canonical){
            if bounded_read(path,existing.len())?.as_slice()!=existing.as_ref(){return Err("shared scheduled dependency changed during review".into());}
            Arc::clone(existing)
        }else{
            let data:Arc<[u8]>=bounded_read(path,*remaining)?.into();
            *remaining-=data.len();
            cache.insert(canonical.clone(),Arc::clone(&data));
            data
        };
        Ok(Self{path:path.to_owned(),canonical,bytes})
    }
    fn json(&self)->Result<Value,Box<dyn std::error::Error>>{
        Ok(serde_json::from_str(std::str::from_utf8(&self.bytes)?.trim_start_matches('\u{feff}'))?)
    }
    fn verify(&self)->Result<(),Box<dyn std::error::Error>>{
        if self.path.canonicalize()?!=self.canonical||bounded_read(&self.path,self.bytes.len())?.as_slice()!=self.bytes.as_ref(){
            return Err("reviewed input dependency changed; review again".into());
        }
        Ok(())
    }
}
fn require_unused(path:&Path)->Result<(),Box<dyn std::error::Error>>{
    match std::fs::symlink_metadata(path){
        Ok(_)=>Err("scheduled destination already exists".into()),
        Err(e) if e.kind()==std::io::ErrorKind::NotFound=>Ok(()),
        Err(e)=>Err(e.into()),
    }
}
struct FrozenDestination{path:PathBuf,canonical:PathBuf}
impl FrozenDestination{
    fn new(path:&Path)->Result<Self,Box<dyn std::error::Error>>{
        if !path.is_absolute(){return Err("scheduled destination must be absolute".into());}
        require_unused(path)?;
        Ok(Self{path:path.to_owned(),canonical:path_identity(path)?})
    }
    fn verify(&self)->Result<(),Box<dyn std::error::Error>>{
        require_unused(&self.path)?;
        if path_identity(&self.path)?!=self.canonical{
            return Err("scheduled destination changed; review again".into());
        }
        Ok(())
    }
}
struct FrozenJob{canonical:PathBuf,bytes:Vec<u8>,inputs:Vec<FrozenInput>,destinations:Vec<FrozenDestination>,hybrid_limit:Option<usize>,hybrid_urls:Vec<String>}
impl FrozenJob{
    fn verify(&self,path:&Path)->Result<(),Box<dyn std::error::Error>>{
        if path.canonicalize()?!=self.canonical||bounded_read(path,self.bytes.len())?!=self.bytes{return Err("scheduled request file changed; review again".into());}
        for input in &self.inputs{input.verify()?;}
        for destination in &self.destinations{destination.verify()?;}
        Ok(())
    }
    fn hybrid(&self,input:&str,allow_live:bool)->Result<PathBuf,Box<dyn std::error::Error>>{
        if !allow_live{return Err("scheduled hybrid requires explicit live approval".into());}
        let mut req:capture_bridge::Request=serde_json::from_str(input.trim_start_matches('\u{feff}'))?;
        let limit=self.hybrid_limit.ok_or("missing hybrid budget")?;
        // Run reviewed source and configuration bytes from a fresh private
        // directory. The interpreter and installed packages remain trusted local software.
        let stage=tempfile::tempdir()?;
        let root=stage.path();
        for (index,relative) in HYBRID_FILES.iter().enumerate(){
            let path=root.join(relative);
            std::fs::create_dir_all(path.parent().ok_or("missing snapshot parent")?)?;
            std::fs::write(path,&self.inputs.get(index+1).ok_or("missing reviewed source")?.bytes)?;
        }
        req.bridge_script=root.join(HYBRID_FILES[0]);
        req.capture_config=root.join("capture-config.json");
        std::fs::write(&req.capture_config,&self.inputs.get(HYBRID_FILES.len()+1).ok_or("missing reviewed config")?.bytes)?;
        let plan=root.join("approved-searches.json");
        std::fs::write(&plan,serde_json::to_vec(&self.hybrid_urls)?)?;
        Ok(capture_bridge::run_scheduled(req,limit,&plan)?.output_dir)
    }
    fn import(&self,input:&str)->Result<PathBuf,Box<dyn std::error::Error>>{
        let req:legacy_import::Request=serde_json::from_str(input.trim_start_matches('\u{feff}'))?;
        let raw=self.inputs.first().ok_or("scheduled raw snapshot missing")?.json()?;
        let manual=self.inputs.get(1).map(FrozenInput::json).transpose()?;
        Ok(legacy_import::run_values(req,raw,manual)?.output_dir)
    }
}
fn bounded_read(path:&Path,remaining:usize)->Result<Vec<u8>,Box<dyn std::error::Error>>{
    use std::io::Read;
    let mut bytes=Vec::new();
    if !path.is_file(){return Err("scheduled input must be a regular file".into());}
    let file=std::fs::File::open(path)?;
    if !file.metadata()?.is_file(){return Err("scheduled input must be a regular file".into());}
    file.take(remaining as u64+1).read_to_end(&mut bytes)?;
    if bytes.len()>remaining{return Err("queue request snapshot limit exceeded".into());}
    Ok(bytes)
}
const HYBRID_FILES:&[&str]=&["rust/bridge/capture.py","local_radar/__init__.py","local_radar/classify.py","local_radar/config.py","local_radar/geo.py","local_radar/pipeline.py","local_radar/render.py","local_radar/scraper.py","local_radar/storage.py","local_radar/text.py"];
fn hybrid_plan(config:&Value)->Result<Vec<native_capture::Search>,Box<dyn std::error::Error>>{
    if config["fixed_grid"]!=true||config["split"]!=false{return Err("scheduled live Python requires fixed grid and no splitting".into());}
    let areas=serde_json::from_value(config["areas"].clone())?;
    let keywords:Vec<String>=serde_json::from_value(config["categories"].clone())?;
    let unique:HashSet<_>=keywords.iter().collect();
    if unique.len()!=keywords.len()||keywords.iter().any(|k|k.trim()!=k){return Err("scheduled keywords must be distinct and trimmed".into());}
    native_capture::plan(native_capture::PlanRequest{areas,keywords,cell_km:config["cell_km"].as_f64().ok_or("missing cell width")?})
}
impl FrozenQueue{
    pub(crate) fn offline(mut request:Request)->Result<Self,Box<dyn std::error::Error>>{
        if request.jobs.is_empty()||request.jobs.iter().any(|j|j.kind!=Kind::Import){return Err("only offline import jobs can be scheduled".into());}
        request.allow_live=false;
        Self::freeze(request,false)
    }
    /// Review native plans, offline fixtures and bounded fixed-grid hybrid plans.
    /// Installed Python/browser dependencies are trusted local software, not a sandbox.
    pub fn review_native(mut request:Request)->Result<Self,Box<dyn std::error::Error>>{
        if !request.jobs.iter().any(|j|matches!(j.kind,Kind::Native|Kind::Capture)){return Err("review requires a native or fixture capture job".into());}
        request.allow_live=false;
        Self::freeze(request,true)
    }
    fn freeze(request:Request,native:bool)->Result<Self,Box<dyn std::error::Error>>{
        if request.jobs.is_empty()||request.jobs.len()>1000{return Err("invalid queue size".into());}
        let mut remaining=16*1024*1024;
        let mut import_remaining=64*1024*1024;
        let mut shared=SnapshotCache::new();
        let mut shared_import=SnapshotCache::new();
        let mut jobs=Vec::new();
        let mut preview=Vec::new();
        let mut searches=0usize;
        let mut ids=HashSet::new();
        if !request.state_file.is_absolute()||request.jobs.iter().any(|j|j.id.trim().is_empty()||!ids.insert(j.id.clone())||!j.request.is_absolute()){
            return Err("scheduled queue requires unique IDs and absolute paths".into());
        }
        protect_queue_paths(&request)?;
        for job in &request.jobs{
            let canonical=job.request.canonicalize()?;
            let data=bounded_read(&job.request,remaining)?;
            remaining-=data.len();
            let mut inputs=Vec::new();
            let mut destinations=Vec::new();
            let mut hybrid_limit=None;
            let mut hybrid_urls=Vec::new();
            if native&&job.kind==Kind::Native{
                let req:native_capture::Request=serde_json::from_str(std::str::from_utf8(&data)?.trim_start_matches('\u{feff}'))?;
                let req=native_capture::validate_desktop_request(req)?;
                // Native resume and external manual overrides require immediate review.
                if req.resume||req.manual_path.is_some(){return Err("scheduled native jobs must be fresh and have no external manual file".into());}
                destinations.push(FrozenDestination::new(&req.workspace)?);
                destinations.push(FrozenDestination::new(&req.bundle.output_dir)?);
                searches=searches.checked_add(req.searches.len()).ok_or("queue search count overflow")?;
                preview.push(format!("{} · {} arama · {} · {} · {}",job.id,req.searches.len(),req.browser,req.endpoint,req.workspace.display()));
                preview.extend(req.searches.iter().map(|s|s.url.clone()));
            }else if native&&job.kind==Kind::Capture{
                let req:capture_bridge::Request=serde_json::from_str(std::str::from_utf8(&data)?.trim_start_matches('\u{feff}'))?;
                if req.resume||req.manual_path.is_some()||req.allow_live==req.fixture.is_some(){return Err("scheduled Python capture requires fresh exclusive live/fixture mode without external manual file".into());}
                if !req.workspace.is_absolute()||req.workspace.exists()||!req.bundle.output_dir.is_absolute()||req.bundle.output_dir.exists()||
                    req.log_path.as_ref().is_some_and(|p|!p.is_absolute()||p.exists()){
                    return Err("scheduled fixture requires new absolute workspace, output and optional log paths".into());
                }
                destinations.push(FrozenDestination::new(&req.workspace)?);
                destinations.push(FrozenDestination::new(&req.bundle.output_dir)?);
                if let Some(path)=&req.log_path{destinations.push(FrozenDestination::new(path)?);}
                if let Some(fixture)=&req.fixture{
                    for path in [&req.python,&req.bridge_script,&req.capture_config,fixture]{
                        inputs.push(FrozenInput::new(path,&mut remaining,&mut shared)?);
                    }
                    preview.push(format!("{} · çevrimdışı Python fixture · {}",job.id,fixture.display()));
                }else{
                    let root=req.bridge_script.parent().and_then(Path::parent).and_then(Path::parent).ok_or("missing hybrid source root")?;
                    if root.join(HYBRID_FILES[0]).canonicalize()?!=req.bridge_script.canonicalize()?{return Err("select the Local Radar bridge source".into());}
                    inputs.push(FrozenInput::new(&req.python,&mut remaining,&mut shared)?);
                    for relative in HYBRID_FILES{inputs.push(FrozenInput::new(&root.join(relative),&mut remaining,&mut shared)?);}
                    let config=FrozenInput::new(&req.capture_config,&mut remaining,&mut shared)?;
                    let plan=hybrid_plan(&config.json()?)?;
                    if plan.is_empty(){return Err("empty hybrid plan".into());}
                    searches=searches.checked_add(plan.len()).ok_or("queue search count overflow")?;
                    hybrid_limit=Some(plan.len());
                    inputs.push(config);
                    preview.push(format!("{} · CANLI Python · sabit grid · {} arama · kaynak snapshot",job.id,plan.len()));
                    hybrid_urls=plan.into_iter().map(|s|s.url).collect();
                    preview.extend(hybrid_urls.iter().cloned());
                }
                preview.push(format!("Python: {}",req.python.display()));
                preview.push(format!("Betik: {}",req.bridge_script.display()));
                preview.push(format!("Ayar: {}",req.capture_config.display()));
                preview.push(format!("Çalışma: {} · Çıktı: {}",req.workspace.display(),req.bundle.output_dir.display()));
            }else if job.kind==Kind::Import{
                let req:legacy_import::Request=serde_json::from_str(std::str::from_utf8(&data)?.trim_start_matches('\u{feff}'))?;
                if !req.bundle.output_dir.is_absolute()||req.bundle.output_dir.exists(){
                    return Err("scheduled import requires new absolute output path".into());
                }
                destinations.push(FrozenDestination::new(&req.bundle.output_dir)?);
                crate::civil_date::Date::parse(&req.bundle.today)?;
                let raw=FrozenInput::new(&req.raw_path,&mut import_remaining,&mut shared_import)?;
                let count=legacy_import::raw_cards(raw.json()?)?.len();
                inputs.push(raw);
                preview.push(format!("{} · offline · {} · {} tekil ham bağlantı",job.id,req.raw_path.display(),count));
                if let Some(manual)=&req.manual_path{
                    let snapshot=FrozenInput::new(manual,&mut import_remaining,&mut shared_import)?;
                    if !snapshot.json()?.is_array(){return Err("scheduled manual input must be an array".into());}
                    inputs.push(snapshot);
                    preview.push(format!("Manuel: {}",manual.display()));
                }
                preview.push(format!("Çıktı: {}",req.bundle.output_dir.display()));
            }else{return Err("unsupported scheduled job".into());}
            jobs.push(FrozenJob{canonical,bytes:data,inputs,destinations,hybrid_limit,hybrid_urls});
        }
        preview.insert(0,format!("Toplam planlanan canlı arama: {searches}"));
        let queue=Self{request,jobs,preview};
        queue.protect_destinations()?;
        Ok(queue)
    }
    fn protect_destinations(&self)->Result<(),Box<dyn std::error::Error>>{
        protect_queue_paths(&self.request)?;
        let mut protected=Vec::new();
        for job in &self.jobs{protected.push(job.canonical.clone());}
        for job in &self.jobs{protected.extend(job.inputs.iter().map(|input|input.canonical.clone()));}
        let mut queue_paths=vec![path_identity(&self.request.state_file)?,path_identity(&sidecar(&self.request.state_file,".lock"))?];
        if let Some(stop)=&self.request.stop_file{queue_paths.push(path_identity(stop)?);}
        let overlaps=|a:&Path,b:&Path|a.starts_with(b)||b.starts_with(a);
        if queue_paths.iter().any(|p|protected.iter().any(|i|overlaps(p,i))){
            return Err("scheduled queue state or marker overlaps reviewed input".into());
        }
        let mut outputs:Vec<&Path>=Vec::new();
        for job in &self.jobs{
            for output in &job.destinations{
                let path=output.canonical.as_path();
                if protected.iter().chain(&queue_paths).any(|p|overlaps(p,path))||outputs.iter().any(|p|overlaps(p,path)){
                    return Err("scheduled output/workspace/log overlaps input, queue state or another destination".into());
                }
                outputs.push(path);
            }
        }
        Ok(())
    }
    pub fn preview(&self)->&[String]{&self.preview}
    pub fn request(&self)->&Request{&self.request}
    pub(crate) fn authorize_native(&mut self,retry:bool){
        self.request.allow_live=true;
        self.request.retry_failed=retry;
    }
    pub(crate) fn verify(&self)->Result<(),Box<dyn std::error::Error>>{
        if self.request.stop_file.as_ref().is_some_and(|p|p.exists()){return Err("queue paused".into());}
        self.protect_destinations()?;
        for (job,snapshot) in self.request.jobs.iter().zip(&self.jobs){
            snapshot.verify(&job.request)?;
        }
        Ok(())
    }
    pub fn run(self)->Result<State,Box<dyn std::error::Error>>{
        self.verify()?;
        run_inner(self.request,Some(self.jobs))
    }
}
struct Lock{path:PathBuf}
impl Lock{
    fn acquire(path:PathBuf)->Result<Self,std::io::Error>{
        std::fs::OpenOptions::new().write(true).create_new(true).open(&path)?;
        Ok(Self{path})
    }
}
impl Drop for Lock{fn drop(&mut self){let _=std::fs::remove_file(&self.path);}}

#[cfg(test)]
mod tests{
    use super::*;
    use serde_json::json;
    #[test]
    fn create_queue_is_read_only_until_explicit_run(){
        let dir=tempfile::tempdir().unwrap();
        let raw=dir.path().join("raw.json");
        std::fs::write(&raw,b"[]").unwrap();
        let mut bundle:Value=serde_json::from_str(include_str!("../examples/offline_request.json")).unwrap();
        bundle["output_dir"]=json!(dir.path().join("bundle-out"));
        let a=dir.path().join("a.json");let b=dir.path().join("b.json");
        let bytes=serde_json::to_vec(&json!({"raw_path":raw,"bundle":bundle})).unwrap();
        std::fs::write(&a,&bytes).unwrap();std::fs::write(&b,&bytes).unwrap();
        let folder=dir.path().join("new");
        let path=create_desktop(&folder,&[b.clone(),a.clone()],Kind::Import).unwrap();
        let req=load_desktop(&path).unwrap();
        assert_eq!(req.jobs.len(),2);
        assert_eq!(req.jobs[0].request,b.canonicalize().unwrap());
        assert_eq!(req.jobs[1].request,a.canonicalize().unwrap());
        assert_eq!(req.jobs[0].id,"job-0001");
        assert!(!req.allow_live&&!req.retry_failed);
        assert!(!req.state_file.exists());assert!(!dir.path().join("bundle-out").exists());
        assert!(create_desktop(&folder,std::slice::from_ref(&a),Kind::Import).is_err());
        assert!(create_desktop(&dir.path().join("duplicate"),&[a.clone(),a.clone()],Kind::Import).is_err());
        assert_eq!(std::fs::read(a).unwrap(),bytes);
        assert_eq!(std::fs::read(b).unwrap(),bytes);
    }
    #[test]
    fn create_rejects_invalid_request_without_creating_folder(){
        let dir=tempfile::tempdir().unwrap();
        let bad=dir.path().join("bad.json");std::fs::write(&bad,b"{}").unwrap();
        let folder=dir.path().join("new");
        assert!(create_desktop(&folder,&[bad],Kind::Import).is_err());
        assert!(!folder.exists());
    }
    #[test]
    fn desktop_never_restores_authorization(){
        let dir=tempfile::tempdir().unwrap();
        let path=dir.path().join("queue.json");
        let job=dir.path().join("request.json");std::fs::write(&job,b"{}").unwrap();
        let state=dir.path().join("state.json");
        std::fs::write(&path,serde_json::to_vec(&json!({"jobs":[{"id":"a","request":job,"kind":"native"}],"state_file":state,"allow_live":true,"retry_failed":true})).unwrap()).unwrap();
        let req=load_desktop(&path).unwrap();
        assert!(!req.allow_live&&!req.retry_failed);
        let marker=req.stop_file.clone().unwrap();
        request_pause(&marker).unwrap();request_pause(&marker).unwrap();
        assert!(marker.is_file());
        assert!(!state.exists());
        assert_eq!(read_state(&state).unwrap().entries.len(),0);
        let lock=sidecar(&state,".lock");std::fs::write(&lock,b"").unwrap();
        assert!(clear_pause(&req).is_err());assert!(marker.exists());
        std::fs::remove_file(lock).unwrap();
        std::fs::write(&marker,b"not a marker").unwrap();assert!(clear_pause(&req).is_err());
        std::fs::write(&marker,b"").unwrap();clear_pause(&req).unwrap();assert!(!marker.exists());
    }
    #[test]
    fn mixed_queue_preserves_explicit_order_and_resets_approval(){
        let dir=tempfile::tempdir().unwrap();
        let p=dir.path();
        let mut bundle:Value=serde_json::from_str(include_str!("../examples/offline_request.json")).unwrap();
        bundle["output_dir"]=json!(p.join("out"));
        let import=p.join("import.json");
        let native=p.join("native.json");
        let capture=p.join("capture.json");
        let import_bytes=serde_json::to_vec(&json!({"raw_path":p.join("raw.json"),"bundle":bundle})).unwrap();
        std::fs::write(&import,&import_bytes).unwrap();
        std::fs::write(&native,serde_json::to_vec(&json!({"workspace":p.join("native-work"),"endpoint":"http://127.0.0.1:9515/","browser":"chrome","searches":[{"id":"one","url":"https://www.google.com/maps/search/cafe"}],"allow_live":true,"bundle":bundle})).unwrap()).unwrap();
        std::fs::write(&capture,serde_json::to_vec(&json!({"python":p.join("python.exe"),"bridge_script":p.join("capture.py"),"capture_config":p.join("config.json"),"workspace":p.join("fixture-work"),"fixture":p.join("raw.json"),"bundle":bundle})).unwrap()).unwrap();
        let choices=[(native.clone(),Kind::Native),(import.clone(),Kind::Import),(capture.clone(),Kind::Capture)];
        let path=create_mixed_desktop(&p.join("mixed"),&choices).unwrap();
        let req=load_desktop(&path).unwrap();
        assert_eq!(req.jobs.iter().map(|j|j.kind).collect::<Vec<_>>(),[Kind::Native,Kind::Import,Kind::Capture]);
        for (job,(source,_)) in req.jobs.iter().zip(&choices){assert_eq!(job.request,source.canonicalize().unwrap());}
        assert!(!req.allow_live&&!req.retry_failed);
        assert!(!req.state_file.exists()&&!p.join("out").exists());
        assert!(create_mixed_desktop(&p.join("wrong"),&[(import.clone(),Kind::Native)]).is_err());
        assert!(create_mixed_desktop(&p.join("duplicate"),&[(import.clone(),Kind::Import),(import.clone(),Kind::Import)]).is_err());
        assert!(!p.join("wrong").exists()&&!p.join("duplicate").exists());
        assert_eq!(std::fs::read(import).unwrap(),import_bytes);
    }

    #[test]
    fn hybrid_review_binds_sources_and_budget_without_browser(){
        let dir=tempfile::tempdir().unwrap();
        let p=dir.path();
        let source=p.join("source");
        let actual=Path::new(env!("CARGO_MANIFEST_DIR")).parent().unwrap();
        for relative in HYBRID_FILES{
            let path=source.join(relative);
            std::fs::create_dir_all(path.parent().unwrap()).unwrap();
            std::fs::copy(actual.join(relative),path).unwrap();
        }
        let python=p.join("python.exe");
        std::fs::write(&python,b"not executed").unwrap();
        let config=p.join("config.json");
        let valid=json!({"areas":[[37.01,37.79,4.0,null]],"categories":["kafe","restoran","pastane"],"fixed_grid":true,"split":false,"cell_km":0.5});
        let config_bytes=serde_json::to_vec(&valid).unwrap();
        std::fs::write(&config,&config_bytes).unwrap();
        let mut bundle:Value=serde_json::from_str(include_str!("../examples/offline_request.json")).unwrap();
        bundle["output_dir"]=json!(p.join("out"));
        let job=p.join("job.json");
        std::fs::write(&job,serde_json::to_vec(&json!({"python":python,"bridge_script":source.join(HYBRID_FILES[0]),"capture_config":config,"workspace":p.join("capture"),"allow_live":true,"bundle":bundle})).unwrap()).unwrap();
        let req=Request{jobs:vec![Job{id:"hybrid".into(),request:job,kind:Kind::Capture}],state_file:p.join("state.json"),retry_failed:false,allow_live:true,stop_file:None};
        let review=FrozenQueue::review_native(req.clone()).unwrap();
        assert!(!review.request().allow_live);
        assert!(review.preview().iter().any(|line|line.contains("CANLI Python")));
        let expected=hybrid_plan(&valid).unwrap().len();
        assert!(expected>100);
        assert_eq!(review.jobs[0].hybrid_limit,Some(expected));
        assert_eq!(review.preview()[0],format!("Toplam planlanan canlı arama: {expected}"));
        assert!(review.jobs[0].hybrid(std::str::from_utf8(&review.jobs[0].bytes).unwrap(),false).is_err());
        let changed=source.join("local_radar/scraper.py");
        let original=std::fs::read(&changed).unwrap();
        std::fs::write(&changed,b"changed").unwrap();
        assert!(review.verify().is_err());
        std::fs::write(&changed,original).unwrap();
        for (key,value) in [("split",json!(true)),("fixed_grid",json!(false)),("categories",json!(["kafe","kafe"])),("cell_km",json!(0.01)),("areas",json!([[37.01,37.79,500,null]]))]{
            let mut invalid=valid.clone();
            invalid[key]=value;
            std::fs::write(&config,serde_json::to_vec(&invalid).unwrap()).unwrap();
            assert!(FrozenQueue::review_native(req.clone()).is_err(),"{key}");
        }
        std::fs::write(&config,&config_bytes).unwrap();
        assert!(review.verify().is_ok());
        assert!(!p.join("capture").exists()&&!p.join("state.json").exists()&&!p.join("out").exists());
    }

    #[test]
    fn shared_dependencies_use_one_snapshot_without_weakening_mutation_checks(){
        let dir=tempfile::tempdir().unwrap();
        let path=dir.path().join("dependency.json");
        std::fs::write(&path,b"12345678").unwrap();
        let mut remaining=8;
        let mut cache=SnapshotCache::new();
        let first=FrozenInput::new(&path,&mut remaining,&mut cache).unwrap();
        assert_eq!(remaining,0);
        let second=FrozenInput::new(&path,&mut remaining,&mut cache).unwrap();
        assert!(Arc::ptr_eq(&first.bytes,&second.bytes));
        assert_eq!(remaining,0);
        std::fs::write(&path,b"87654321").unwrap();
        assert!(FrozenInput::new(&path,&mut remaining,&mut cache).is_err());
        assert!(first.verify().is_err()&&second.verify().is_err());
        let other=dir.path().join("other.json");
        std::fs::write(other.clone(),b"1").unwrap();
        assert!(FrozenInput::new(&other,&mut remaining,&mut cache).is_err());
        std::fs::write(&path,b"12345678").unwrap();
        assert!(first.verify().is_ok()&&second.verify().is_ok());
    }

    #[test]
    fn scheduled_hybrid_staged_subprocess_exports_and_stops_on_partial_local_double(){
        // Actual Rust queue -> isolated Python subprocess -> actual bridge ->
        // scanner double -> Rust exports. No browser and no network requests.
        let dir=tempfile::tempdir().unwrap();
        let p=dir.path();
        let source=p.join("source");
        let actual=Path::new(env!("CARGO_MANIFEST_DIR")).parent().unwrap();
        for relative in HYBRID_FILES{
            let dest=source.join(relative);
            std::fs::create_dir_all(dest.parent().unwrap()).unwrap();
            std::fs::copy(actual.join(relative),dest).unwrap();
        }
        let info=std::process::Command::new("python").args(["-c","import sys; print(sys.executable)"]).output().expect("Python is required");
        assert!(info.status.success());
        let python=PathBuf::from(String::from_utf8(info.stdout).unwrap().trim());
        let mut bundle:Value=serde_json::from_str(include_str!("../examples/offline_request.json")).unwrap();
        let cards=bundle["request"]["cards"].take();
        bundle["request"].as_object_mut().unwrap().remove("cards");
        let scanner=source.join("local_radar/scraper.py");
        let mut code=std::fs::read_to_string(&scanner).unwrap();
        code.push_str("\n\n# Local test double only; this temporary copy never launches a browser.\n");
        code.push_str(&format!("_test_cards = json.loads({})\n",serde_json::to_string(&cards.to_string()).unwrap()));
        code.push_str(r#"
def engel_var_mi(page):
    return False
def arama_yap(page, url, cell, stop):
    from pathlib import Path
    return [] if Path.cwd().name == "empty-work" else _test_cards
def tara(ayar, ilerleme, durdur, **kwargs):
    from pathlib import Path
    assert ayar["sabit_izgara"] and not ayar["bolme"]
    tasks = [(k, c) for c in sabit_izgara_hucreleri(ayar["alanlar"], ayar["hucre_km"]) for k in ayar["kategoriler"]]
    if Path.cwd().name == "partial-work":
        tasks = tasks[:-1]
    result = {}
    for k, c in tasks:
        from urllib.parse import quote_plus
        url = "https://www.google.com/maps/search/" + quote_plus(k) + f"/@{c[0]},{c[1]},{c[3]}z?hl=tr"
        for card in arama_yap(None, url, c, durdur):
            result[card["link"]] = card
    return result
"#);
        std::fs::write(&scanner,&code).unwrap();
        let config=p.join("capture-config.json");
        let config_value=json!({"areas":[[37.01,37.79,4.0,null]],"categories":["kafe","aile restoranı","çay + kahve"],"fixed_grid":true,"split":false,"cell_km":0.5});
        std::fs::write(&config,serde_json::to_vec(&config_value).unwrap()).unwrap();
        let count=hybrid_plan(&config_value).unwrap().len();
        assert!(count>100);
        let mut jobs=Vec::new();
        for name in ["complete","partial","must-not-run"]{
            let file=p.join(format!("{name}.json"));
            bundle["output_dir"]=json!(p.join(format!("{name}-out")));
            let req=json!({"python":python,"bridge_script":source.join(HYBRID_FILES[0]),"capture_config":config,
                "workspace":p.join(format!("{name}-work")),"log_path":p.join(format!("{name}.log")),"allow_live":true,"bundle":bundle});
            std::fs::write(&file,serde_json::to_vec(&req).unwrap()).unwrap();
            jobs.push(Job{id:name.into(),request:file,kind:Kind::Capture});
        }
        let request=Request{jobs,state_file:p.join("state.json"),retry_failed:false,allow_live:false,stop_file:None};
        let mut review=FrozenQueue::review_native(request).unwrap();
        assert_eq!(review.preview()[0],format!("Toplam planlanan canlı arama: {}",3*count));
        assert!(Arc::ptr_eq(&review.jobs[0].inputs[1].bytes,&review.jobs[1].inputs[1].bytes));
        review.authorize_native(false);
        let state=review.run().unwrap();
        assert_eq!(state.entries.len(),2);
        assert_eq!(state.entries[0].status,"done","{}",state.entries[0].message);
        assert_eq!(state.entries[1].status,"failed");
        let summary:Value=serde_json::from_slice(&std::fs::read(p.join("complete-out/summary.json")).unwrap()).unwrap();
        assert_eq!(summary["records"],2);
        assert!(p.join("complete-work/capture.json").is_file());
        assert!(p.join("partial-work/partial.json").is_file());
        assert!(!p.join("partial-work/capture.json").exists());
        assert!(!p.join("partial-out").exists());
        assert!(!p.join("must-not-run-work").exists());
        // Separate approved empty plan: the actual staged subprocess exits
        // with completed_empty, the queue stops, and no export is produced.
        let mut jobs=Vec::new();
        for name in ["empty","after-empty"]{
            let file=p.join(format!("{name}.json"));
            bundle["output_dir"]=json!(p.join(format!("{name}-out")));
            let req=json!({"python":python,"bridge_script":source.join(HYBRID_FILES[0]),"capture_config":config,
                "workspace":p.join(format!("{name}-work")),"log_path":p.join(format!("{name}.log")),"allow_live":true,"bundle":bundle});
            std::fs::write(&file,serde_json::to_vec(&req).unwrap()).unwrap();
            jobs.push(Job{id:name.into(),request:file,kind:Kind::Capture});
        }
        let mut review=FrozenQueue::review_native(Request{jobs,state_file:p.join("empty-state.json"),retry_failed:false,allow_live:false,stop_file:None}).unwrap();
        review.authorize_native(false);
        let state=review.run().unwrap();
        assert_eq!(state.entries.len(),1);
        assert_eq!(state.entries[0].status,"completed_empty","{}",state.entries[0].message);
        assert!(state.entries[0].output.is_none());
        assert!(!p.join("empty-out").exists()&&!p.join("empty-work/capture.json").exists());
        assert!(!p.join("after-empty-work").exists());
        let marker:Value=serde_json::from_slice(&std::fs::read(p.join("empty-work/capture-status.json")).unwrap()).unwrap();
        assert_eq!(marker,json!({"status":"completed_empty","planned":count,"completed":count}));
        assert_eq!(std::fs::read_to_string(scanner).unwrap(),code);
    }

}
