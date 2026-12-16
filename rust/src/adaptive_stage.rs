//! Explicit, offline adaptive seed and verified follow-up stages.
//! Plans never start a browser; follow-up requires complete per-search evidence.
use crate::{adaptive_review,grid,native_capture::{self,Search}};
use serde::{Deserialize,Serialize};
use std::{collections::{HashSet,BTreeMap},path::PathBuf};
type Error=Box<dyn std::error::Error>;
const CAP:usize=100;
#[derive(Debug,Clone,Serialize,Deserialize)]
pub struct SeedRequest{
    pub areas:Vec<grid::Area>,
    pub keywords:Vec<String>,
}
#[derive(Debug,Clone,Serialize)]
pub struct Task{
    pub tile:grid::Tile,pub keyword_index:usize,pub search:Search,
}
#[derive(Debug,Serialize)]
pub struct Plan{
    pub tasks:Vec<Task>,pub searches:Vec<Search>,
}
fn validate(req:&SeedRequest)->Result<(),Error>{
    if req.areas.is_empty()||req.areas.len()>20||req.areas.iter().any(|a|!a.0.is_finite()||a.0.abs()>85.0||!a.1.is_finite()||a.1.abs()>180.0||!a.2.is_finite()||a.2<=0.0||a.2>50.0){return Err("invalid adaptive areas".into());}
    let mut seen=HashSet::new();
    if req.keywords.is_empty()||req.keywords.len()>20||req.keywords.iter().any(|k|k.trim().is_empty()||k.len()>200||!seen.insert(k.trim().to_lowercase())){return Err("invalid or duplicate keywords".into());}
    Ok(())
}
fn task(tile:grid::Tile,i:usize,keyword:&str)->Result<Task,Error>{
    let cell=grid::tile_hucre(tile);
    let mut url=reqwest::Url::parse("https://www.google.com/maps/search/")?;
    {let mut segments=url.path_segments_mut().map_err(|_|"invalid URL")?;segments.pop_if_empty();segments.push(keyword.trim());segments.push(&format!("@{},{},{}z",cell.0,cell.1,cell.3));}
    url.query_pairs_mut().append_pair("hl","tr");
    Ok(Task{tile,keyword_index:i,search:Search{id:format!("{}:{}:{}:{}",tile.0,tile.1,tile.2,i),url:url.into()}})
}
pub fn seed(req:&SeedRequest)->Result<Plan,Error>{
    validate(req)?;
    let tiles=grid::kok_kareleri(&req.areas,grid::kok_seviye(&req.areas).ok_or("no root zoom")?)?;
    if tiles.is_empty()||tiles.len().saturating_mul(req.keywords.len())>CAP{return Err("adaptive seed must contain 1–100 explicit searches".into());}
    let mut tasks=Vec::new();
    for tile in tiles{for(i,k) in req.keywords.iter().enumerate(){tasks.push(task(tile,i,k)?);}}
    let searches=tasks.iter().map(|t|t.search.clone()).collect();
    Ok(Plan{tasks,searches})
}
#[derive(Debug,Deserialize)]
pub struct NextRequest{pub seed:SeedRequest,pub workspace:PathBuf}
#[derive(Debug,Serialize)]
pub struct Decision{
    pub search_id:String,pub review:adaptive_review::Review,
}
#[derive(Debug,Serialize)]
pub struct NextPlan{
    pub decisions:Vec<Decision>,pub candidate_count:usize,pub over_stage_limit:bool,
    pub searches:Vec<Search>,pub tasks:Vec<Task>,
}
/// Reconstruct the seed exactly and reject missing or mismatched observations.
/// No aggregate-card fallback, no execution, and no silent truncation.
pub fn next(req:NextRequest)->Result<NextPlan,Error>{
    let root=seed(&req.seed)?;
    let observed=native_capture::completed_observations(&req.workspace,&root.searches)?;
    next_from_observed(&req.seed,&root,observed)
}
pub(crate) fn next_from_observed(seed:&SeedRequest,root:&Plan,observed:std::collections::BTreeMap<String,Vec<String>>)->Result<NextPlan,Error>{
    let mut existing:HashSet<_>=root.tasks.iter().map(|t|(t.keyword_index,t.tile)).collect();
    next_from_seen(seed,root,observed,&mut existing)
}
fn next_from_seen(seed:&SeedRequest,root:&Plan,observed:BTreeMap<String,Vec<String>>,existing:&mut HashSet<(usize,grid::Tile)>)->Result<NextPlan,Error>{
    let mut decisions=Vec::new();
    let mut tasks=Vec::new();
    for t in &root.tasks{
        let links=observed.get(&t.search.id).ok_or("missing observation")?.clone();
        // The legacy report still counts raw URLs. Reject duplicate coordinates
        // only by exact link in the checkpoint, not by name or coordinates.
        let review=adaptive_review::review(adaptive_review::Request{
            areas:seed.areas.clone(),tile:t.tile,links,
            existing:existing.iter().filter(|(k,_)|*k==t.keyword_index).map(|(_,tile)|*tile).collect(),
            task_count:existing.len(),subdivision_enabled:true,fixed_grid:false,
        })?;
        for child in &review.recommended_children{
            if existing.insert((t.keyword_index,*child)){
                tasks.push(task(*child,t.keyword_index,&seed.keywords[t.keyword_index])?);
            }
        }
        decisions.push(Decision{search_id:t.search.id.clone(),review});
    }
    let candidate_count=tasks.len();
    let over_stage_limit=candidate_count>CAP;
    if over_stage_limit{tasks.clear();}
    let searches=tasks.iter().map(|t|t.search.clone()).collect();
    Ok(NextPlan{decisions,candidate_count,over_stage_limit,searches,tasks})
}

/// Verify the entire history in order, then offer exactly one next plan.
/// No network, automatic scan, caller-supplied tile/URL, or aggregate fallback.
const MAX_STAGES:usize=5;
#[derive(Debug,Deserialize)]
pub struct ChainRequest{
    pub seed:SeedRequest,
    pub workspaces:Vec<PathBuf>,
}
#[derive(Debug,Serialize)]
pub struct StageEvidence{
    pub stage:usize,pub searches:usize,pub cards:usize,
}
#[derive(Debug,Serialize)]
pub struct ChainPlan{
    pub stages:Vec<StageEvidence>,pub completed_searches:usize,
    pub unique_raw_links:usize,pub next:NextPlan,pub stop_reason:Option<&'static str>,
    pub exhaustive_inventory:bool,
}
pub fn chain(req:ChainRequest)->Result<ChainPlan,Error>{
    verify_chain(req,|_,_|Ok(()))
}
/// Consumers may inspect each exact validated snapshot before its observations
/// are consumed by the next-plan calculation. Never re-read a validated stage.
pub(crate) fn verify_chain<F>(req:ChainRequest,mut visit:F)->Result<ChainPlan,Error>
where F:FnMut(usize,&native_capture::Checkpoint)->Result<(),Error>{

    if req.workspaces.is_empty()||req.workspaces.len()>MAX_STAGES{return Err("adaptive chain requires 1–5 completed workspaces".into());}
    let mut plan=seed(&req.seed)?;
    let mut existing:HashSet<_>=plan.tasks.iter().map(|t|(t.keyword_index,t.tile)).collect();
    let mut workspaces=HashSet::new();
    let mut all_links=HashSet::new();
    let mut stages=Vec::new();
    let mut completed_searches=0;
    let mut last=None;
    for (index,workspace) in req.workspaces.iter().enumerate(){
        if !workspace.is_absolute()||!workspaces.insert(workspace.canonicalize()?){return Err("workspaces must be absolute and distinct".into());}
        if plan.searches.is_empty(){return Err("additional workspace has no authorized predecessor plan".into());}
        let state=native_capture::completed_snapshot(workspace,&plan.searches)?;
        completed_searches+=plan.searches.len();
        if completed_searches>MAX_STAGES*CAP{return Err("chain budget exceeded".into());}
        stages.push(StageEvidence{stage:index+1,searches:plan.searches.len(),cards:state.cards.len()});
        all_links.extend(state.cards.keys().cloned());
        visit(index+1,&state)?;
        let mut next=next_from_seen(&req.seed,&plan,state.observations,&mut existing)?;
        if index+1<req.workspaces.len(){
            if next.searches.is_empty(){return Err("next workspace cannot follow stopped or over-budget plan".into());}
            plan=Plan{tasks:std::mem::take(&mut next.tasks),searches:std::mem::take(&mut next.searches)};
        }else{last=Some(next);}
    }
    let mut next=last.ok_or("no completed stage")?;
    let stop_reason=if next.over_stage_limit{Some("stage_search_limit")}
        else if next.searches.is_empty(){Some("no_recommended_children")}
        else if stages.len()>=MAX_STAGES{
            next.searches.clear();next.tasks.clear();Some("stage_count_limit")
        }else{None};
    Ok(ChainPlan{stages,completed_searches,unique_raw_links:all_links.len(),next,stop_reason,exhaustive_inventory:false})
}
