//! Offline review of legacy adaptive-grid decisions on supplied observations.
//! No browser, URLs to execute, automatic retries or network calls.
use crate::{geo,grid::{self,Area,Tile,Cell}};
use serde::{Deserialize,Serialize};
use std::collections::HashSet;
type Error=Box<dyn std::error::Error>;
const SATURATION:usize=100;
const MAX_ZOOM:i32=17;
const MAX_TASKS:usize=1500;
#[derive(Debug,Deserialize)]
pub struct Request{
    pub areas:Vec<Area>,
    pub tile:Tile,
    pub links:Vec<String>,
    #[serde(default)] pub existing:Vec<Tile>,
    pub task_count:usize,
    #[serde(default)] pub subdivision_enabled:bool,
    #[serde(default)] pub fixed_grid:bool,
}
#[derive(Debug,Serialize)]
pub struct Review{
    pub cell:Cell,pub observed:usize,pub with_coordinates:usize,pub outside:usize,
    pub outside_ratio:f64,pub legacy_saturated:bool,pub legacy_children:Vec<Tile>,
    pub recommended_children:Vec<Tile>,pub reason:&'static str,
}
fn valid_tile((t,x,y):Tile)->bool{
    (0..=MAX_ZOOM).contains(&t)&&x<(1_u32<<t)&&y<(1_u32<<t)
}
/// Exact legacy density calculation (including its no-coordinates assumption).
/// Safer review is separate: no coordinates means unknown, and total budget
/// cannot be exceeded by the final split.
pub fn review(req:Request)->Result<Review,Error>{
    if req.areas.is_empty()||req.areas.len()>20||req.areas.iter().any(|a|!a.0.is_finite()||a.0.abs()>85.0||!a.1.is_finite()||a.1.abs()>180.0||!a.2.is_finite()||a.2<=0.0||a.2>500.0){
        return Err("invalid review areas".into());
    }
    if !valid_tile(req.tile)||req.existing.iter().any(|t|!valid_tile(*t))||req.links.len()>100_000||req.existing.len()>MAX_TASKS{
        return Err("invalid review tiles or input size".into());
    }
    if !grid::intersects(req.tile,&req.areas){return Err("review tile outside requested areas".into());}
    let cell=grid::tile_hucre(req.tile);
    let mut known=0;
    let mut outside=0;
    for link in &req.links{
        if let Some((lat,lon))=geo::koordinat(link){
            known+=1;
            let dy=(lat-cell.0).abs()*111.0;
            let dx=(lon-cell.1).abs()*111.0*cell.0.to_radians().cos().max(0.2);
            if dy>cell.2*1.1||dx>cell.2*1.1{outside+=1;}
        }
    }
    let ratio=if known==0{0.0}else{outside as f64/known as f64};
    let saturated=req.links.len()>=SATURATION&&ratio<=0.3;
    let existing:HashSet<_>=req.existing.into_iter().collect();
    let children=if saturated&&req.subdivision_enabled&&!req.fixed_grid&&req.tile.0+2<=MAX_ZOOM&&req.task_count<MAX_TASKS{
        grid::kare_bol(req.tile).into_iter().filter(|t|!existing.contains(t)&&grid::intersects(*t,&req.areas)).collect::<Vec<_>>()
    }else{Vec::new()};
    let reason=if !req.subdivision_enabled||req.fixed_grid{"subdivision_disabled"}
        else if req.links.len()<SATURATION{"below_density_threshold"}
        else if known==0{"unknown_coordinate_coverage"}
        else if !saturated{"outside_ratio_too_high"}
        else if req.tile.0+2>MAX_ZOOM{"zoom_limit"}
        else if req.task_count>=MAX_TASKS||children.len()>MAX_TASKS-req.task_count{"task_budget"}
        else if children.is_empty(){"no_new_intersecting_children"}
        else{"review_candidates"};
    let recommended=if reason=="review_candidates"{children.clone()}else{Vec::new()};
    Ok(Review{cell,observed:req.links.len(),with_coordinates:known,outside,outside_ratio:ratio,legacy_saturated:saturated,legacy_children:children,recommended_children:recommended,reason})
}
#[cfg(test)]
mod tests{
    use super::*;
    #[test]
    fn unknown_is_not_verified_density(){
        let areas=vec![(37.01,37.79,2.0,None)];
        let tile=grid::kok_kareleri(&areas,grid::kok_seviye(&areas).unwrap()).unwrap()[0];
        let r=review(Request{areas,tile,links:vec!["no coords".into();100],existing:Vec::new(),task_count:1,subdivision_enabled:true,fixed_grid:false}).unwrap();
        assert!(r.legacy_saturated);
        assert!(r.recommended_children.is_empty());
        assert_eq!(r.reason,"unknown_coordinate_coverage");
    }
}
