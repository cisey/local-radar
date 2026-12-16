//! Experimental native WebDriver transport and fixed-grid capture.
//! Explicit local driver, single visible browser, no bypass or automatic retries.
use crate::{bundle,grid,legacy_import,storage};
use reqwest::{blocking::Client,Method,Url};
use serde::{Deserialize,Serialize};
use serde_json::{json,Map,Value};
use std::{path::{Path,PathBuf},time::Duration};

const CARDS:&str=include_str!("browser/cards.js");
const SCROLL:&str=include_str!("browser/scroll.js");
const CHECK:&str=include_str!("browser/check.js");
type Error=Box<dyn std::error::Error>;

#[derive(Debug,Deserialize)]
pub struct PlanRequest {
    pub areas:Vec<grid::Area>,
    pub keywords:Vec<String>,
    pub cell_km:f64,
}
#[derive(Debug,Clone,PartialEq,Serialize,Deserialize)]
pub struct Search { pub id:String,pub url:String }
pub fn plan(req:PlanRequest)->Result<Vec<Search>,Error>{
    if req.areas.is_empty()||req.areas.len()>20||req.areas.iter().any(|a|!a.0.is_finite()||a.0.abs()>85.0||!a.1.is_finite()||a.1.abs()>180.0||!a.2.is_finite()||a.2<=0.0||a.2>50.0){return Err("invalid native scan areas".into());}
    if req.keywords.is_empty()||req.keywords.len()>20||req.keywords.iter().any(|s|s.trim().is_empty()||s.len()>200){return Err("invalid keywords".into());}
    if !req.cell_km.is_finite()||!(0.2..=20.0).contains(&req.cell_km){return Err("invalid cell width".into());}
    let cells=grid::sabit_izgara_hucreleri(&req.areas,req.cell_km)?;
    let count=cells.len().checked_mul(req.keywords.len()).ok_or("search count overflow")?;
    let mut out=Vec::new();
    out.try_reserve_exact(count)?;
    for (i,c) in cells.iter().enumerate(){
        for (j,k) in req.keywords.iter().enumerate(){
            let mut url=Url::parse("https://www.google.com/maps/search/")?;
            { let mut parts=url.path_segments_mut().map_err(|_|"invalid search URL")?;parts.pop_if_empty();parts.push(k.trim());parts.push(&format!("@{},{},{}z",c.0,c.1,c.3)); }
            url.query_pairs_mut().append_pair("hl","tr");
            out.push(Search{id:format!("{i}:{j}"),url:url.into()});
        }
    }
    Ok(out)
}
#[derive(Debug,Deserialize)]
pub struct Request {
    pub endpoint:String,
    pub browser:String,
    pub workspace:PathBuf,
    pub searches:Vec<Search>,
    #[serde(default)] pub allow_live:bool,
    #[serde(default)] pub resume:bool,
    pub manual_path:Option<PathBuf>,
    pub bundle:bundle::Request,
}
#[derive(Debug,Serialize,Deserialize)]
pub(crate) struct Checkpoint {
    version:u32, searches:Vec<Search>, completed:Vec<String>, pub(crate) cards:Map<String,Value>,
    #[serde(default)] pub(crate) observations:std::collections::BTreeMap<String,Vec<String>>,
}
/// Validate endpoint syntax without making a connection.
pub fn validate_endpoint(endpoint:&str)->Result<(),Error>{
    let base=Url::parse(endpoint)?;
    if base.scheme()!="http"||!matches!(base.host_str(),Some("127.0.0.1"|"[::1]"|"localhost"))||base.port().is_none()
        ||!base.username().is_empty()||base.password().is_some()||base.query().is_some()||base.fragment().is_some()||base.path()!="/"{return Err("use an explicit local WebDriver HTTP port".into());}
    Ok(())
}
/// Read the local driver's readiness; does not create a browser session.
pub fn driver_status(endpoint:&str)->Result<Value,Error>{
    validate_endpoint(endpoint)?;
    let client=Client::builder().no_proxy().redirect(reqwest::redirect::Policy::none()).timeout(Duration::from_secs(3)).build()?;
    let response=client.get(Url::parse(endpoint)?.join("status")?).send()?.error_for_status()?;
    let body:Value=response.json()?;
    let value=body.get("value").ok_or("missing driver status")?;
    let ready=value["ready"].as_bool().ok_or("invalid driver readiness")?;
    Ok(json!({"ready":ready,"message":value["message"].as_str().unwrap_or("")}))
}
#[derive(Debug,Serialize,Deserialize)]
pub struct Progress{pub completed:usize,pub total:usize,pub cards:usize}
/// A small display-only snapshot. The full checkpoint is authoritative.
pub fn read_progress(workspace:&Path)->Result<Progress,Error>{
    let p:Progress=serde_json::from_str(&std::fs::read_to_string(workspace.join("progress.json"))?)?;
    if p.total==0||p.completed>p.total{return Err("invalid progress".into());}
    Ok(p)
}
fn update_progress(workspace:&Path,state:&Checkpoint){
    let progress=Progress{completed:state.completed.len(),total:state.searches.len(),cards:state.cards.len()};
    if let Ok(bytes)=serde_json::to_vec(&progress){
        if let Err(e)=storage::atomic_write(&workspace.join("progress.json"),&bytes){
            eprintln!("progress snapshot: {e}");
        }
    }
}
struct Driver {client:Client,base:Url,session:Option<String>}
impl Driver {
    fn new(endpoint:&str)->Result<Self,Error>{
        validate_endpoint(endpoint)?;
        let base=Url::parse(endpoint)?;
        let client=Client::builder().no_proxy().redirect(reqwest::redirect::Policy::none()).timeout(Duration::from_secs(45)).build()?;
        Ok(Self{client,base,session:None})
    }
    fn call(&self,method:Method,path:&str,body:Option<Value>)->Result<Value,Error>{
        let mut request=self.client.request(method,self.base.join(path)?);
        if let Some(body)=body{request=request.json(&body);}
        let response=request.send()?;
        let status=response.status();
        let body:Value=response.json()?;
        let value=body.get("value").ok_or("missing WebDriver response value")?;
        if !status.is_success()||value.get("error").is_some(){return Err(format!("WebDriver {status}: {}",value["error"].as_str().unwrap_or("request failed")).into());}
        Ok(value.clone())
    }
    fn start(&mut self,browser:&str)->Result<(),Error>{
        if !matches!(browser,"MicrosoftEdge"|"chrome"){return Err("browser must be MicrosoftEdge or chrome".into());}
        let value=self.call(Method::POST,"session",Some(json!({"capabilities":{"alwaysMatch":{"browserName":browser,"pageLoadStrategy":"eager","timeouts":{"pageLoad":30000,"script":10000,"implicit":0}}}})))?;
        let id=value["sessionId"].as_str().ok_or("missing session ID")?;
        if id.is_empty()||!id.bytes().all(|b|b.is_ascii_alphanumeric()||b==b'-'||b==b'_'){return Err("invalid session ID".into());}
        self.session=Some(id.to_owned());Ok(())
    }
    fn command(&self,method:Method,action:&str,body:Option<Value>)->Result<Value,Error>{
        self.call(method,&format!("session/{}/{}",self.session.as_deref().ok_or("no session")?,action),body)
    }
    fn script(&self,code:&str)->Result<Value,Error>{
        self.command(Method::POST,"execute/sync",Some(json!({"script":code,"args":[]})))
    }
    fn check(&self)->Result<(),Error>{
        let v=self.script(CHECK)?;
        if v["blocked"].as_bool()!=Some(false){return Err("access challenge, consent page, or unrecognized browser state; stop and review".into());}
        Ok(())
    }
    fn close(&mut self){
        if let Some(id)=self.session.take(){let _=self.call(Method::DELETE,&format!("session/{id}"),None);}
    }
}
impl Drop for Driver{fn drop(&mut self){self.close();}}

fn stop(workspace:&Path)->Result<(),Error>{
    if workspace.join("STOP").exists(){Err("stop requested; completed searches preserved".into())}else{Ok(())}
}
fn save(path:&Path,state:&Checkpoint)->Result<(),Error>{
    storage::atomic_write(path,&serde_json::to_vec_pretty(state)?)?;Ok(())
}
struct Lock(PathBuf);
impl Drop for Lock{fn drop(&mut self){let _=std::fs::remove_file(&self.0);}}
fn valid_card_link(s:&str)->bool{
    Url::parse(s).is_ok_and(|u|u.scheme()=="https"&&u.host_str()==Some("www.google.com")&&u.port().is_none()&&u.username().is_empty()&&u.password().is_none()&&u.path().starts_with("/maps/place/"))
}
fn valid_url(s:&str)->bool{
    Url::parse(s).is_ok_and(|u|u.scheme()=="https"&&u.host_str()==Some("www.google.com")&&u.port().is_none()&&u.username().is_empty()&&u.password().is_none()&&u.path().starts_with("/maps/search/"))
}
fn collect(driver:&Driver,workspace:&Path,url:&str)->Result<Map<String,Value>,Error>{
    stop(workspace)?;
    driver.command(Method::POST,"url",Some(json!({"url":url})))?;
    // Same slow-path cadence as the previous scanner. No parallelism or retry.
    std::thread::sleep(Duration::from_secs(2));
    let mut found=Map::new();
    let mut still=0;
    let mut settled=false;
    for _ in 0..40{
        stop(workspace)?;
        driver.check()?;
        let data=driver.script(CARDS)?;
        let rows=data.as_array().ok_or("invalid card selector response")?;
        let before=found.len();
        for v in rows{
            let link=v["link"].as_str().ok_or("missing card link")?;
            if !valid_card_link(link)||!v["ad"].is_string()||!v["metin"].is_string()||!v["yildiz"].is_string(){return Err("unexpected card shape".into());}
            found.insert(link.to_owned(),v.clone());
        }
        if found.is_empty(){return Err("no recognizable cards; stop and inspect page".into());}
        still=if before==found.len(){still+1}else{0};
        if still>=3{settled=true;break;}
        driver.script(SCROLL)?;
        std::thread::sleep(Duration::from_millis(1500));
    }
    stop(workspace)?;
    driver.check()?;
    if !settled{return Err("search reached collection limit before settling; not marked complete".into());}
    Ok(found)
}
/// Load a native desktop request with absolute local paths.
pub fn load_desktop_request(path:&Path)->Result<Request,Error>{
    load_desktop_mode(path,false)
}
/// Read the original plan for explicit resume; never edit the saved request.
pub fn load_desktop_resume(path:&Path)->Result<Request,Error>{
    load_desktop_mode(path,true)
}
fn load_desktop_mode(path:&Path,resume:bool)->Result<Request,Error>{
    let input=std::fs::read_to_string(path)?;
    let mut req:Request=serde_json::from_str(input.strip_prefix('\u{feff}').unwrap_or(&input))?;
    if resume{req.resume=true;}
    validate_desktop_request(req)
}
pub(crate) fn validate_desktop_request(req:Request)->Result<Request,Error>{
    if !req.allow_live{return Err("native scan requires allow_live=true".into());}
    Driver::new(&req.endpoint)?;
    if !matches!(req.browser.as_str(),"MicrosoftEdge"|"chrome"){return Err("unsupported browser".into());}
    if !req.workspace.is_absolute()||!req.bundle.output_dir.is_absolute()||req.bundle.output_dir.exists(){return Err("new absolute output path and absolute workspace required".into());}
    if req.resume!=req.workspace.is_dir(){return Err("workspace must be new, or exist in resume mode".into());}
    if req.manual_path.as_ref().is_some_and(|p|!p.is_absolute()||!p.is_file()){return Err("invalid manual file".into());}
    if req.searches.is_empty()||req.searches.iter().any(|s|s.id.is_empty()||!valid_url(&s.url)){return Err("invalid native search list".into());}
    let mut ids=std::collections::HashSet::new();
    if req.searches.iter().any(|s|!ids.insert(&s.id)){return Err("duplicate search IDs".into());}
    if req.resume{
        if req.workspace.join(".native.lock").exists(){return Err("workspace is locked; inspect the active process first".into());}
        if req.workspace.join("capture.json").exists(){return Err("completed capture exists; use import-bundle".into());}
        load_checkpoint(&req.workspace.join("native-resume.json"),&req.searches)?;
    }
    Ok(req)
}
/// Cooperative stop, only in an active native workspace.
pub fn request_stop(workspace:&Path)->Result<(),Error>{
    if !workspace.join(".native.lock").is_file()||workspace.join("capture.json").exists(){return Err("native scan is not active".into());}
    match std::fs::OpenOptions::new().write(true).create_new(true).open(workspace.join("STOP")){
        Ok(_)=>Ok(()),
        Err(e) if e.kind()==std::io::ErrorKind::AlreadyExists=>Ok(()),
        Err(e)=>Err(e.into()),
    }
}

/// Process an explicit search list. The checkpoint is committed only after a
/// successful search. Completed jobs are skipped on resume with the same plan.
pub fn run(req:Request)->Result<bundle::Summary,Error>{run_inner(req,false)}
/// Explicit resume command: validate the original plan under the exclusive
/// workspace lock before removing a cooperative STOP marker.
pub fn resume(mut req:Request)->Result<bundle::Summary,Error>{
    req.resume=true;
    run_inner(req,true)
}
fn load_checkpoint(path:&Path,searches:&[Search])->Result<Checkpoint,Error>{
    let state:Checkpoint=serde_json::from_str(&std::fs::read_to_string(path)?)?;
    let ids:std::collections::HashSet<_>=searches.iter().map(|s|&s.id).collect();
    let completed:std::collections::HashSet<_>=state.completed.iter().collect();
    if state.version!=1||state.searches!=searches||ids.len()!=searches.len()||completed.iter().any(|s|!ids.contains(*s))||completed.len()!=state.completed.len(){return Err("resume plan mismatch".into());}
    validate_saved_cards(&state)?;
    for (id,links) in &state.observations{
        if !completed.contains(id)||links.is_empty()||links.iter().collect::<std::collections::HashSet<_>>().len()!=links.len()||links.iter().any(|link|!state.cards.contains_key(link)){return Err("invalid search observations".into());}
    }
    Ok(state)
}
fn validate_saved_cards(state:&Checkpoint)->Result<(),Error>{
    if state.completed.is_empty()&&!state.cards.is_empty(){return Err("checkpoint contains cards but no completed searches".into());}
    if state.cards.iter().any(|(key,v)|!valid_card_link(key)||v["link"].as_str()!=Some(key.as_str())||!v["ad"].is_string()||!v["metin"].is_string()||!v["yildiz"].is_string()){
        return Err("invalid card in checkpoint".into());
    }
    Ok(())
}
/// Read the completed search-specific evidence, under the existing workspace lock.
pub(crate) fn completed_observations(workspace:&Path,searches:&[Search])->Result<std::collections::BTreeMap<String,Vec<String>>,Error>{
    Ok(completed_snapshot(workspace,searches)?.observations)
}
pub(crate) fn completed_snapshot(workspace:&Path,searches:&[Search])->Result<Checkpoint,Error>{
    if !workspace.is_dir(){return Err("workspace missing".into());}
    let lock=workspace.join(".native.lock");
    std::fs::OpenOptions::new().write(true).create_new(true).open(&lock)?;
    let _lock=Lock(lock);
    let state=load_checkpoint(&workspace.join("native-resume.json"),searches)?;
    if state.completed.len()!=searches.len()||state.observations.len()!=searches.len(){
        return Err("complete search-specific evidence required; old or partial checkpoint cannot generate follow-up plan".into());
    }
    let linked:std::collections::HashSet<_>=state.observations.values().flatten().collect();
    if linked.len()!=state.cards.len(){return Err("unattributed cards in completed checkpoint".into());}
    Ok(state)
}
#[derive(Debug,Deserialize)]
pub struct RecoveryRequest{
    pub original_request:PathBuf,
    pub output:PathBuf,
}
#[derive(Debug,Serialize)]
pub struct RecoverySummary{
    pub output:PathBuf,pub completed:usize,pub total:usize,pub cards:usize,
    pub coverage_complete:bool,
}
/// Export ONLY committed cards to a new folder, offline, without touching
/// the original capture, its checkpoint, or its output. Never resume here.
pub fn recover(req:RecoveryRequest)->Result<RecoverySummary,Error>{
    use std::io::Write;
    let input=std::fs::read_to_string(&req.original_request)?;
    let original:Request=serde_json::from_str(input.strip_prefix('\u{feff}').unwrap_or(&input))?;
    if !original.workspace.is_dir(){return Err("capture workspace missing".into());}
    if req.output.exists(){return Err("recovery directory already exists".into());}
    if req.output.starts_with(&original.workspace){return Err("recovery output must be outside capture workspace".into());}
    let parent=req.output.parent().filter(|p|!p.as_os_str().is_empty()).unwrap_or_else(||Path::new("."));
    if !parent.is_dir(){return Err("recovery parent must exist".into());}
    if parent.canonicalize()?.starts_with(original.workspace.canonicalize()?){return Err("recovery output must be outside capture workspace".into());}
    let lock=original.workspace.join(".native.lock");
    std::fs::OpenOptions::new().write(true).create_new(true).open(&lock)?;
    let _lock=Lock(lock);
    let state=load_checkpoint(&original.workspace.join("native-resume.json"),&original.searches)?;
    if state.cards.is_empty(){return Err("no completed cards to recover".into());}
    let summary=RecoverySummary{output:req.output.clone(),completed:state.completed.len(),total:state.searches.len(),cards:state.cards.len(),coverage_complete:state.completed.len()==state.searches.len()};
    let completed:std::collections::HashSet<_>=state.completed.iter().collect();
    let missing:Vec<_>=state.searches.iter().filter(|s|!completed.contains(&s.id)).map(|s|s.id.as_str()).collect();
    let manifest=json!({"scope":"committed searches only; not a verified complete inventory","completed":summary.completed,"total":summary.total,"cards":summary.cards,"coverage_complete":summary.coverage_complete,"missing_search_ids":missing});
    let rows=state.cards.into_iter().map(|(_,v)|v).collect::<Vec<_>>();
    let raw=serde_json::to_vec_pretty(&rows)?;
    let meta=serde_json::to_vec_pretty(&manifest)?;
    std::fs::create_dir(&req.output)?;
    for (name,bytes) in [("raw.json",raw),("coverage.json",meta)]{
        let mut file=std::fs::OpenOptions::new().write(true).create_new(true).open(req.output.join(name))?;
        file.write_all(&bytes)?;file.sync_all()?;
    }
    Ok(summary)
}
fn run_inner(req:Request,clear_stop:bool)->Result<bundle::Summary,Error>{
    if !req.allow_live{return Err("native scan requires explicit allow_live=true".into());}
    if req.searches.is_empty()||req.searches.iter().any(|s|s.id.is_empty()||!valid_url(&s.url)){return Err("invalid native search list".into());}
    let mut ids=std::collections::HashSet::new();
    if req.searches.iter().any(|s|!ids.insert(&s.id)){return Err("duplicate search IDs".into());}
    if req.bundle.output_dir.exists(){return Err("output directory already exists".into());}
    let mut driver=Driver::new(&req.endpoint)?;
    if req.resume{if !req.workspace.is_dir(){return Err("resume workspace missing".into());}}
    else{std::fs::create_dir_all(req.workspace.parent().filter(|p|!p.as_os_str().is_empty()).unwrap_or_else(||Path::new(".")))?;std::fs::create_dir(&req.workspace)?;}
    let lock=req.workspace.join(".native.lock");
    std::fs::OpenOptions::new().write(true).create_new(true).open(&lock)?;
    let _lock=Lock(lock);
    let checkpoint=req.workspace.join("native-resume.json");
    let raw=req.workspace.join("capture.json");
    if raw.exists(){return Err("completed capture exists; use import-bundle".into());}
    let mut state=if req.resume{
        load_checkpoint(&checkpoint,&req.searches)?
    }else{
        let state=Checkpoint{version:1,searches:req.searches.clone(),completed:Vec::new(),cards:Map::new(),observations:std::collections::BTreeMap::new()};
        save(&checkpoint,&state)?;state
    };
    if clear_stop&&req.resume{
        match std::fs::remove_file(req.workspace.join("STOP")){
            Ok(())=>{},
            Err(e) if e.kind()==std::io::ErrorKind::NotFound=>{},
            Err(e)=>return Err(e.into()),
        }
    }
    stop(&req.workspace)?;
    update_progress(&req.workspace,&state);
    if state.completed.len()!=req.searches.len(){
        if driver_status(&req.endpoint)?["ready"].as_bool()!=Some(true){return Err("local WebDriver is not ready".into());}
        driver.start(&req.browser)?;
        let completed:std::collections::HashSet<_>=state.completed.iter().cloned().collect();
        for search in &req.searches{
            if completed.contains(&search.id){continue;}
            let cards=collect(&driver,&req.workspace,&search.url)?;
            state.observations.insert(search.id.clone(),cards.keys().cloned().collect());
            state.cards.extend(cards);
            state.completed.push(search.id.clone());
            save(&checkpoint,&state)?;
            update_progress(&req.workspace,&state);
            eprintln!("native capture: {}/{} searches; {} cards",state.completed.len(),req.searches.len(),state.cards.len());
        }
        driver.close();
    }
    if state.cards.is_empty(){return Err("no captured records".into());}
    storage::atomic_write(&raw,&serde_json::to_vec_pretty(&state.cards.into_iter().map(|(_,v)|v).collect::<Vec<_>>())?)?;
    legacy_import::run(legacy_import::Request{raw_path:raw,manual_path:req.manual_path,bundle:req.bundle})
}


const DETAILS:&str=include_str!("browser/details.js");
#[derive(Debug,Deserialize)]
pub struct DetailCaptureRequest{
    pub endpoint:String,pub browser:String,pub workspace:PathBuf,pub links:Vec<String>,
    #[serde(default)] pub allow_live:bool,
}
#[derive(Debug,Serialize)]
pub struct DetailCaptureSummary{pub workspace:PathBuf,pub completed:usize,pub total:usize,pub with_detail:usize}
fn detail_key(link:&str)->&str{link.split('?').next().unwrap_or("")}
/// Validate the exact list without contacting a browser.
pub fn validate_detail_links(links:&[String])->Result<(),Error>{
    let mut unique=std::collections::HashSet::new();
    if links.is_empty()||links.len()>20||links.iter().any(|s|s.len()>8192||!valid_card_link(s)||!unique.insert(detail_key(s))){
        return Err("select 1–20 unique explicit place links".into());
    }
    Ok(())
}
/// Explicit bounded detail capture. No search, automatic retries, or access bypass.
/// A separate workspace preserves completed observations even if a later page fails.
pub fn capture_details(req:DetailCaptureRequest)->Result<DetailCaptureSummary,Error>{
    if !req.allow_live{return Err("detail capture requires explicit allow_live=true".into());}
    if !matches!(req.browser.as_str(),"MicrosoftEdge"|"chrome"){return Err("unsupported browser".into());}
    validate_detail_links(&req.links)?;
    let mut driver=Driver::new(&req.endpoint)?;
    if !req.workspace.is_absolute()||req.workspace.exists(){return Err("new absolute detail workspace required".into());}
    let parent=req.workspace.parent().ok_or("workspace parent missing")?;
    if !parent.is_dir(){return Err("workspace parent missing".into());}
    if driver_status(&req.endpoint)?["ready"].as_bool()!=Some(true){return Err("local WebDriver is not ready".into());}
    std::fs::create_dir(&req.workspace)?;
    let lock=req.workspace.join(".native.lock");
    std::fs::OpenOptions::new().write(true).create_new(true).open(&lock)?;
    let _lock=Lock(lock);
    let result_path=req.workspace.join("details.json");
    let mut rows=Vec::new();
    let total=req.links.len();
    let mut with_detail=0;
    storage::atomic_write(&result_path,b"[]")?;
    storage::atomic_write(&req.workspace.join("coverage.json"),&serde_json::to_vec_pretty(&json!({"total":total,"completed":0,"coverage_complete":false}))?)?;
    stop(&req.workspace)?;
    driver.start(&req.browser)?;
    for link in req.links{
        stop(&req.workspace)?;
        driver.command(Method::POST,"url",Some(json!({"url":link})))?;
        std::thread::sleep(Duration::from_millis(1500));
        stop(&req.workspace)?;
        driver.check()?;
        let current=driver.command(Method::GET,"url",None)?;
        let current=current.as_str().ok_or("missing current page URL")?;
        if !valid_card_link(current)||detail_key(current)!=detail_key(&link){return Err("place page identity changed; stop and review".into());}
        let v=driver.script(DETAILS)?;
        if v["recognized"].as_bool()!=Some(true){return Err("unrecognized detail page; stop and review".into());}
        let mut row=Map::new();
        for field in ["Telefon","Web","Adres2"]{
            let value=v[field].as_str().ok_or("invalid detail response")?.trim();
            if value.len()>4096||value.chars().any(char::is_control){return Err("invalid detail field".into());}
            if field=="Web"&&!value.is_empty()&&!Url::parse(value).is_ok_and(|u|matches!(u.scheme(),"http"|"https")&&u.host_str().is_some()&&u.username().is_empty()&&u.password().is_none()){
                return Err("invalid website URL".into());
            }
            row.insert(field.into(),json!(value));
        }
        driver.check()?;
        let after=driver.command(Method::GET,"url",None)?;
        if after.as_str().is_none_or(|u|!valid_card_link(u)||detail_key(u)!=detail_key(&link)){return Err("place changed during collection".into());}
        stop(&req.workspace)?;
        if row.values().any(|v|v.as_str().is_some_and(|s|!s.is_empty())){with_detail+=1;}
        row.insert("link".into(),json!(link));
        row.insert("Detay Tarihi".into(),json!(crate::civil_date::turkey_date(std::time::SystemTime::now())?));
        rows.push(Value::Object(row));
        storage::atomic_write(&result_path,&serde_json::to_vec_pretty(&rows)?)?;
        storage::atomic_write(&req.workspace.join("coverage.json"),&serde_json::to_vec_pretty(&json!({"total":total,"completed":rows.len(),"with_detail":with_detail,"coverage_complete":rows.len()==total}))?)?;
    }
    driver.close();
    Ok(DetailCaptureSummary{workspace:req.workspace,completed:rows.len(),total,with_detail})
}

#[cfg(test)]
mod tests{
    use super::*;
    #[test]
    fn local_only(){
        assert!(Driver::new("http://127.0.0.1:9515/").is_ok());
        assert!(Driver::new("https://example.invalid:9515/").is_err());
        assert!(Driver::new("http://127.0.0.1:9515/other").is_err());
    }
    #[test]
    fn fixed_plan(){
        let searches=plan(PlanRequest{areas:vec![(37.01,37.79,0.3,None)],keywords:vec!["çiğ köfte".into()],cell_km:1.0}).unwrap();
        assert!(!searches.is_empty());assert!(searches.iter().all(|s|valid_url(&s.url)&&s.url.contains("%C3%A7i%C4%9F")));
    }
    #[test]
    fn fixed_plan_accepts_more_than_one_hundred_searches(){
        let areas=vec![(37.01,37.79,4.0,None)];
        let keywords=vec!["kafe".into(),"restoran".into(),"pastane".into()];
        let expected=grid::sabit_izgara_hucreleri(&areas,0.5).unwrap().len()*keywords.len();
        assert!(expected>100);
        let searches=plan(PlanRequest{areas,keywords,cell_km:0.5}).unwrap();
        assert_eq!(searches.len(),expected);
        assert_eq!(searches.iter().map(|s|&s.id).collect::<std::collections::HashSet<_>>().len(),expected);
        assert!(searches.iter().all(|s|valid_url(&s.url)));
    }

}
