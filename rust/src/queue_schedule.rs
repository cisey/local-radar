//! One-shot, in-process scheduling of offline import jobs only.
use crate::job_queue::{Kind,Request};
use chrono::{DateTime,Duration,FixedOffset,NaiveDateTime,Utc};
use std::{io::Read,path::PathBuf};
type Error=Box<dyn std::error::Error>;
const MAX_BYTES:usize=16*1024*1024;

#[derive(Debug,PartialEq,Eq)]
pub enum Timing{Waiting,Due,Expired}
pub struct Schedule{
    pub target:DateTime<Utc>,
    request:Request,
    snapshots:Vec<(PathBuf,Vec<u8>)>,
}
fn snapshot(path:&PathBuf,remaining:usize)->Result<Vec<u8>,Error>{
    let mut bytes=Vec::new();
    std::fs::File::open(path)?.take(remaining as u64+1).read_to_end(&mut bytes)?;
    if bytes.len()>remaining{return Err("queue request snapshot limit exceeded".into());}
    Ok(bytes)
}
impl Schedule{
    pub fn new(mut request:Request,text:&str,now:DateTime<Utc>)->Result<Self,Error>{
        let local=NaiveDateTime::parse_from_str(text.trim(),"%d.%m.%Y %H:%M")?;
        let target=local.and_local_timezone(FixedOffset::east_opt(3*3600).ok_or("invalid offset")?).single().ok_or("invalid time")?.with_timezone(&Utc);
        if target<=now||target-now>Duration::days(7){return Err("schedule must be in the next seven days".into());}
        if request.jobs.is_empty()||request.jobs.iter().any(|j|j.kind!=Kind::Import){return Err("only offline import jobs can be scheduled".into());}
        if request.stop_file.as_ref().is_some_and(|p|p.exists()){return Err("queue paused".into());}
        request.allow_live=false;
        let mut remaining=MAX_BYTES;
        let mut snapshots=Vec::new();
        for job in &request.jobs{
            let bytes=snapshot(&job.request,remaining)?;
            remaining-=bytes.len();
            snapshots.push((job.request.clone(),bytes));
        }
        Ok(Self{target,request,snapshots})
    }
    pub fn timing(&self,now:DateTime<Utc>)->Timing{
        if now<self.target{Timing::Waiting}
        else if now-self.target>Duration::minutes(5){Timing::Expired}
        else{Timing::Due}
    }
    /// Consumes the schedule; no repeat, no automatic retry, no stored approval.
    pub fn into_request(self,now:DateTime<Utc>)->Result<Request,Error>{
        if self.timing(now)!=Timing::Due{return Err("schedule not due or expired".into());}
        if self.request.stop_file.as_ref().is_some_and(|p|p.exists()){return Err("queue paused".into());}
        for (path,old) in &self.snapshots{
            if snapshot(path,old.len())?!=*old{return Err("scheduled request file changed; review again".into());}
        }
        Ok(self.request)
    }
}
#[cfg(test)]
mod tests{
    use super::*;
    use crate::job_queue::Job;
    fn now()->DateTime<Utc>{
        DateTime::parse_from_rfc3339("2026-12-16T20:00:00Z").unwrap().with_timezone(&Utc)
    }
    #[test]
    fn one_shot_window_and_offline_only(){
        let dir=tempfile::tempdir().unwrap();
        let file=dir.path().join("job.json");
        std::fs::write(&file,b"{}").unwrap();
        let mut request=Request{jobs:vec![Job{id:"a".into(),request:file.clone(),kind:Kind::Import}],state_file:dir.path().join("state.json"),retry_failed:false,allow_live:true,stop_file:Some(dir.path().join("stop"))};
        let target="17.12.2026 00:00";
        let scheduled=Schedule::new(request.clone(),target,now()).unwrap();
        assert_eq!(scheduled.timing(now()),Timing::Waiting);
        assert_eq!(scheduled.timing(now()+Duration::hours(1)),Timing::Due);
        assert_eq!(scheduled.timing(now()+Duration::hours(1)+Duration::minutes(6)),Timing::Expired);
        let approved=scheduled.into_request(now()+Duration::hours(1)).unwrap();
        assert!(!approved.allow_live);
        assert!(!approved.state_file.exists());
        let changed=Schedule::new(request.clone(),target,now()).unwrap();
        std::fs::write(&file,b"[]").unwrap();
        assert!(changed.into_request(now()+Duration::hours(1)).is_err());
        let paused=Schedule::new(request.clone(),target,now()).unwrap();
        std::fs::write(request.stop_file.as_ref().unwrap(),b"").unwrap();
        assert!(paused.into_request(now()+Duration::hours(1)).is_err());
        std::fs::remove_file(request.stop_file.as_ref().unwrap()).unwrap();
        assert!(Schedule::new(request.clone(),"16.12.2026 22:59",now()).is_err());
        assert!(Schedule::new(request.clone(),"25.12.2026 00:00",now()).is_err());
        request.jobs[0].kind=Kind::Native;
        assert!(Schedule::new(request,target,now()).is_err());
    }
}
