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
/// Compare exact original bytes while holding a cooperative, exclusive writer lock.
/// None means the file did not exist at load time, not that it failed to parse.
pub fn save_checked(path:&Path,expected:Option<&[u8]>,prefs:&Preferences)->Result<Vec<u8>,Error>{
    let parent=path.parent().filter(|p|!p.as_os_str().is_empty()).unwrap_or_else(||Path::new("."));
    std::fs::create_dir_all(parent)?;
    let mut name=path.as_os_str().to_os_string();name.push(".lock");
    let lock=PathBuf::from(name);
    let file=std::fs::OpenOptions::new().write(true).create_new(true).open(&lock)?;
    struct Guard(PathBuf);
    impl Drop for Guard{fn drop(&mut self){let _=std::fs::remove_file(&self.0);}}
    let _guard=Guard(lock);
    drop(file);
    let current=match std::fs::symlink_metadata(path){
        Ok(meta) if meta.file_type().is_file()=>Some(std::fs::read(path)?),
        Ok(_)=>return Err("preferences path is not a regular file".into()),
        Err(e) if e.kind()==std::io::ErrorKind::NotFound=>None,
        Err(e)=>return Err(e.into()),
    };
    if current.as_deref()!=expected{return Err("preferences changed since load; reload before saving".into());}
    if prefs.version!=1{return Err("unsupported preferences version".into());}
    let data=serde_json::to_vec_pretty(prefs)?;
    if current.is_some(){crate::storage::atomic_write(path,&data)?;}
    else{
        use std::io::Write;
        let mut temp=tempfile::NamedTempFile::new_in(parent)?;
        temp.write_all(&data)?;temp.as_file().sync_all()?;
        temp.persist_noclobber(path).map_err(|e|e.error)?;
    }
    Ok(data)
}
pub fn load_snapshot(path:&Path)->Result<(Preferences,Vec<u8>),Error>{
    let meta=std::fs::symlink_metadata(path)?;
    if !meta.file_type().is_file(){return Err("preferences path is not a regular file".into());}
    let bytes=std::fs::read(path)?;
    let data=std::str::from_utf8(&bytes)?;
    let prefs:Preferences=serde_json::from_str(data.strip_prefix('\u{feff}').unwrap_or(data))?;
    if prefs.version!=1{return Err("unsupported preferences version".into());}
    Ok((prefs,bytes))
}
#[cfg(test)]
mod tests{
    use super::*;
    #[test]
    fn checked_save_rejects_external_changes_and_lock(){
        let dir=tempfile::tempdir().unwrap();
        let path=dir.path().join("profile.json");
        let original=Preferences::default();
        let first=save_checked(&path,None,&original).unwrap();
        let changed=Preferences{district:"Geyve".into(),..original.clone()};
        assert!(save_checked(&path,None,&changed).is_err());
        let lock=dir.path().join("profile.json.lock");std::fs::write(&lock,b"").unwrap();
        assert!(save_checked(&path,Some(&first),&changed).is_err());assert!(lock.exists());
        std::fs::remove_file(&lock).unwrap();
        let second=save_checked(&path,Some(&first),&changed).unwrap();
        assert_ne!(first,second);
        assert!(save_checked(&path,Some(&first),&original).is_err());
        assert_eq!(load_snapshot(&path).unwrap(),(changed,second.clone()));
        std::fs::remove_file(&path).unwrap();
        assert!(save_checked(&path,Some(&second),&original).is_err());
        assert!(!path.exists());assert!(!lock.exists());
    }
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
