//! Local desktop preferences. No job requests, checkpoints, tokens or approvals.
use serde::{Deserialize,Serialize};
use std::path::{Path,PathBuf};
type Error=Box<dyn std::error::Error>;
#[derive(Debug,Clone,PartialEq,Serialize,Deserialize)]
#[serde(default)]
pub struct Preferences{
    pub version:u32,
    pub raw:Option<PathBuf>,
    pub manual:Option<PathBuf>,
    pub parent:Option<PathBuf>,
    pub district:String,
    pub lat:String,
    pub lon:String,
    pub radius:String,
    pub min_rating:String,
    pub min_reviews:String,
    pub selected:[bool;8],
    pub food_only:bool,
    pub native_endpoint:String,
    pub native_browser:String,
    pub native_keywords:String,
    pub native_width:String,
    pub python:Option<PathBuf>,
    pub source:Option<PathBuf>,
    pub keywords:String,
    pub fixed_grid:bool,
    pub cell_width:String,
    pub audit_boundaries:Option<PathBuf>,
    pub audit_records:Option<PathBuf>,
    pub audit_site:Option<PathBuf>,
    pub detail_records:Option<PathBuf>,pub detail_source:Option<PathBuf>,
}
impl Default for Preferences{
    fn default()->Self{
        Self{version:1,raw:None,manual:None,parent:None,district:"Nizip".into(),lat:"37.0108".into(),lon:"37.7952".into(),radius:"10".into(),min_rating:"0".into(),min_reviews:"0".into(),selected:[true,true,true,true,true,false,true,false],food_only:true,native_endpoint:"http://127.0.0.1:9515/".into(),native_browser:"MicrosoftEdge".into(),native_keywords:"restoran".into(),native_width:"2".into(),python:None,source:None,keywords:"restoran, kafe".into(),fixed_grid:true,cell_width:"1".into(),audit_boundaries:None,audit_records:None,audit_site:None,detail_records:None,detail_source:None}
    }
}
pub fn load(path:&Path)->Result<Preferences,Error>{
    let data=std::fs::read_to_string(path)?;
    let prefs:Preferences=serde_json::from_str(data.strip_prefix('\u{feff}').unwrap_or(&data))?;
    if prefs.version!=1{return Err("unsupported preferences version".into());}
    Ok(prefs)
}
pub fn save(path:&Path,prefs:&Preferences)->Result<(),Error>{
    if prefs.version!=1{return Err("unsupported preferences version".into());}
    crate::storage::atomic_write(path,&serde_json::to_vec_pretty(prefs)?)?;
    Ok(())
}
#[cfg(test)]
mod tests{
    use super::*;
    #[test]
    fn round_trip(){
        let dir=tempfile::tempdir().unwrap();
        let path=dir.path().join("profile.json");
        let prefs=Preferences{district:"Geyve".into(),min_rating:"4,2".into(),..Default::default()};
        save(&path,&prefs).unwrap();
        assert_eq!(load(&path).unwrap(),prefs);
        let data=std::fs::read_to_string(&path).unwrap();
        for forbidden in ["allow_live","live_approved","native_approved","resume","token","password"]{
            assert!(!data.contains(forbidden));
        }
        std::fs::write(&path,b"{\"version\":2}").unwrap();
        assert!(load(&path).is_err());
        assert_eq!(std::fs::read(&path).unwrap(),b"{\"version\":2}");
    }
}
