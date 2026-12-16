//! One-shot, in-process scheduling of reviewed queues.
use crate::job_queue::{FrozenQueue,Request};
use std::time::{Duration,SystemTime};
type Error=Box<dyn std::error::Error>;

#[derive(Debug,PartialEq,Eq)]
pub enum Timing{Waiting,Due,Expired}
pub struct Schedule{
    pub target:SystemTime,
    queue:FrozenQueue,
}
impl Schedule{
    pub fn new(request:Request,text:&str,now:SystemTime)->Result<Self,Error>{
        Self::from_frozen(FrozenQueue::offline(request)?,text,now)
    }
    /// A separate explicit authorization is required after inspecting the preview.
    pub fn new_native(mut queue:FrozenQueue,approved:bool,retry:bool,text:&str,now:SystemTime)->Result<Self,Error>{
        if !approved||queue.preview().is_empty(){return Err("capture schedule requires explicit review approval".into());}
        queue.authorize_native(retry);
        Self::from_frozen(queue,text,now)
    }
    fn from_frozen(queue:FrozenQueue,text:&str,now:SystemTime)->Result<Self,Error>{
        let target=crate::civil_date::turkey_schedule(text)?;
        if target<=now||target.duration_since(now)?>Duration::from_secs(7*86400){return Err("schedule must be in the next seven days".into());}
        queue.verify()?;
        Ok(Self{target,queue})
    }
    pub fn timing(&self,now:SystemTime)->Timing{
        if now<self.target{Timing::Waiting}
        else if now.duration_since(self.target).is_ok_and(|elapsed|elapsed>Duration::from_secs(300)){Timing::Expired}
        else{Timing::Due}
    }
    /// Consumes the schedule; no repeat, no automatic retry, no stored approval.
    pub fn into_frozen(self,now:SystemTime)->Result<FrozenQueue,Error>{
        if self.timing(now)!=Timing::Due{return Err("schedule not due or expired".into());}
        self.queue.verify()?;
        Ok(self.queue)
    }
}
#[cfg(test)]
mod tests{
    use super::*;
    use crate::job_queue::{Job,Kind};
    fn now()->SystemTime{
        std::time::UNIX_EPOCH+Duration::from_secs(1_797_451_200)
    }
    #[test]
    fn one_shot_window_and_offline_only(){
        let dir=tempfile::tempdir().unwrap();
        let file=dir.path().join("job.json");
        let mut bundle:serde_json::Value=serde_json::from_str(include_str!("../examples/offline_request.json")).unwrap();
        let raw=dir.path().join("raw.json");
        let cards=bundle["request"]["cards"].take();
        std::fs::write(&raw,serde_json::to_vec(&cards).unwrap()).unwrap();
        bundle["output_dir"]=serde_json::json!(dir.path().join("out"));
        bundle["request"].as_object_mut().unwrap().remove("cards");
        let bytes=serde_json::to_vec(&serde_json::json!({"raw_path":raw,"bundle":bundle})).unwrap();
        std::fs::write(&file,&bytes).unwrap();
        let mut request=Request{jobs:vec![Job{id:"a".into(),request:file.clone(),kind:Kind::Import}],state_file:dir.path().join("state.json"),retry_failed:false,allow_live:true,stop_file:Some(dir.path().join("stop"))};
        let target="17.12.2026 00:00";
        let scheduled=Schedule::new(request.clone(),target,now()).unwrap();
        assert_eq!(scheduled.timing(now()),Timing::Waiting);
        assert_eq!(scheduled.timing(now()+Duration::from_secs(3600)),Timing::Due);
        assert_eq!(scheduled.target,std::time::UNIX_EPOCH+Duration::from_secs(1_797_454_800));
        assert_eq!(scheduled.timing(scheduled.target+Duration::from_secs(300)),Timing::Due);
        // Windows SystemTime stores 100 ns ticks. One nanosecond is not
        // representable there; assert the first representable later instant.
        let cutoff=scheduled.target+Duration::from_secs(300);
        let later=cutoff+Duration::from_nanos(100);
        assert!(later>cutoff);
        assert_eq!(scheduled.timing(later),Timing::Expired);
        assert!(Schedule::new(request.clone(),"23.12.2026 23:00",now()).is_ok());
        assert!(Schedule::new(request.clone(),"23.12.2026 23:01",now()).is_err());

        assert_eq!(scheduled.timing(now()+Duration::from_secs(3600)+Duration::from_secs(360)),Timing::Expired);
        let approved=scheduled.into_frozen(now()+Duration::from_secs(3600)).unwrap();
        assert!(!approved.request().allow_live);
        assert!(!approved.request().state_file.exists());
        let changed=Schedule::new(request.clone(),target,now()).unwrap();
        std::fs::write(&file,b"[]").unwrap();
        assert!(changed.into_frozen(now()+Duration::from_secs(3600)).is_err());
        std::fs::write(&file,&bytes).unwrap();
        let paused=Schedule::new(request.clone(),target,now()).unwrap();
        std::fs::write(request.stop_file.as_ref().unwrap(),b"").unwrap();
        assert!(paused.into_frozen(now()+Duration::from_secs(3600)).is_err());
        std::fs::remove_file(request.stop_file.as_ref().unwrap()).unwrap();
        assert!(Schedule::new(request.clone(),"16.12.2026 22:59",now()).is_err());
        assert!(Schedule::new(request.clone(),"25.12.2026 00:00",now()).is_err());
        request.jobs[0].kind=Kind::Native;
        assert!(Schedule::new(request,target,now()).is_err());
    }
    #[test]
    fn native_review_is_bound_to_bytes_and_never_auto_approved(){
        let dir=tempfile::tempdir().unwrap();
        let file=dir.path().join("native.json");
        let mut bundle:serde_json::Value=serde_json::from_str(include_str!("../examples/offline_request.json")).unwrap();
        bundle["output_dir"]=serde_json::json!(dir.path().join("out"));
        let payload=serde_json::json!({"endpoint":"http://127.0.0.1:1/","browser":"chrome","workspace":dir.path().join("capture"),"searches":[{"id":"one","url":"https://www.google.com/maps/search/cafe"}],"allow_live":true,"bundle":bundle});
        let bytes=serde_json::to_vec(&payload).unwrap();std::fs::write(&file,&bytes).unwrap();
        let request=Request{jobs:vec![Job{id:"a".into(),request:file.clone(),kind:Kind::Native}],state_file:dir.path().join("state.json"),retry_failed:false,allow_live:false,stop_file:None};
        let target="17.12.2026 00:00";
        let review=FrozenQueue::review_native(request.clone()).unwrap();
        assert!(review.preview().iter().any(|s|s=="https://www.google.com/maps/search/cafe"));
        assert!(!review.request().allow_live);
        assert!(Schedule::new_native(review,false,false,target,now()).is_err());
        let review=FrozenQueue::review_native(request.clone()).unwrap();
        let approved=Schedule::new_native(review,true,false,target,now()).unwrap();
        let frozen=approved.into_frozen(now()+Duration::from_secs(3600)).unwrap();
        assert!(frozen.request().allow_live);
        std::fs::write(&file,b"{}").unwrap();
        assert!(frozen.run().is_err());
        assert!(!request.state_file.exists());assert!(!dir.path().join("capture").exists());
    }
    #[test]
    fn reviewed_fixture_dependencies_are_checked_at_due_time_and_before_run(){
        let dir=tempfile::tempdir().unwrap();
        let python=dir.path().join("python.exe");
        let bridge=dir.path().join("capture.py");
        let config=dir.path().join("config.json");
        let fixture=dir.path().join("fixture.json");
        for path in [&python,&bridge,&config,&fixture]{std::fs::write(path,b"local test bytes").unwrap();}
        let file=dir.path().join("capture-request.json");
        let mut bundle:serde_json::Value=serde_json::from_str(include_str!("../examples/offline_request.json")).unwrap();
        bundle["output_dir"]=serde_json::json!(dir.path().join("out"));
        let payload=serde_json::json!({"python":python,"bridge_script":bridge,"capture_config":config,"fixture":fixture,
            "workspace":dir.path().join("capture"),"allow_live":false,"bundle":bundle});
        let bytes=serde_json::to_vec(&payload).unwrap();
        std::fs::write(&file,&bytes).unwrap();
        let request=Request{jobs:vec![Job{id:"fixture".into(),request:file.clone(),kind:Kind::Capture}],state_file:dir.path().join("state.json"),retry_failed:false,allow_live:true,stop_file:None};
        let target="17.12.2026 00:00";
        let due=now()+Duration::from_secs(3600);
        assert!(Schedule::new(request.clone(),target,now()).is_err());
        let review=FrozenQueue::review_native(request.clone()).unwrap();
        assert!(!review.request().allow_live);
        assert!(review.preview().iter().any(|s|s.contains("fixture.json")));
        assert!(Schedule::new_native(review,false,false,target,now()).is_err());
        for path in [&python,&bridge,&config,&fixture]{
            let review=FrozenQueue::review_native(request.clone()).unwrap();
            let scheduled=Schedule::new_native(review,true,false,target,now()).unwrap();
            std::fs::write(path,b"changed bytes").unwrap();
            assert!(scheduled.into_frozen(due).is_err());
            std::fs::write(path,b"local test bytes").unwrap();
        }
        let review=FrozenQueue::review_native(request.clone()).unwrap();
        let frozen=Schedule::new_native(review,true,false,target,now()).unwrap().into_frozen(due).unwrap();
        std::fs::write(&config,b"changed after due").unwrap();
        assert!(frozen.run().is_err());
        assert!(!request.state_file.exists());
        assert!(!dir.path().join("capture").exists());
        std::fs::write(&config,b"local test bytes").unwrap();
        let mut live=payload.clone();
        live["allow_live"]=serde_json::json!(true);
        live["fixture"]=serde_json::Value::Null;
        std::fs::write(&file,serde_json::to_vec(&live).unwrap()).unwrap();
        assert!(FrozenQueue::review_native(request.clone()).is_err());
        let mut resume=payload;
        resume["resume"]=serde_json::json!(true);
        std::fs::write(&file,serde_json::to_vec(&resume).unwrap()).unwrap();
        assert!(FrozenQueue::review_native(request).is_err());
    }

    #[test]
    fn scheduled_fixture_executes_real_bridge_and_exports(){
        let dir=tempfile::tempdir().unwrap();
        // CI installs Python before cargo test. This test must fail, not skip,
        // if the interpreter or the actual bridge cannot be executed.
        let info=std::process::Command::new("python").args(["-c","import sys; print(sys.executable)"]).output().expect("Python is required for bridge integration");
        assert!(info.status.success());
        let python=std::path::PathBuf::from(String::from_utf8(info.stdout).unwrap().trim());
        let bridge=std::path::Path::new(env!("CARGO_MANIFEST_DIR")).join("bridge/capture.py");
        let settings=dir.path().join("settings.json");
        let fixture=dir.path().join("fixture.json");
        let mut bundle:serde_json::Value=serde_json::from_str(include_str!("../examples/offline_request.json")).unwrap();
        let cards=bundle["request"]["cards"].take();
        let fixture_bytes=serde_json::to_vec(&cards).unwrap();
        std::fs::write(&fixture,&fixture_bytes).unwrap();
        std::fs::write(&settings,b"{}").unwrap();
        bundle["output_dir"]=serde_json::json!(dir.path().join("out"));
        bundle["request"].as_object_mut().unwrap().remove("cards");
        let file=dir.path().join("job.json");
        let payload=serde_json::json!({"python":python,"bridge_script":bridge,"capture_config":settings,"fixture":fixture,"workspace":dir.path().join("capture"),"bundle":bundle});
        std::fs::write(&file,serde_json::to_vec(&payload).unwrap()).unwrap();
        let mut jobs=Vec::new();
        for name in ["before","after"]{
            let mut import_bundle=payload["bundle"].clone();
            import_bundle["output_dir"]=serde_json::json!(dir.path().join(name));
            let path=dir.path().join(format!("{name}.json"));
            std::fs::write(&path,serde_json::to_vec(&serde_json::json!({"raw_path":fixture,"bundle":import_bundle})).unwrap()).unwrap();
            jobs.push(Job{id:name.into(),request:path,kind:Kind::Import});
        }
        jobs.insert(1,Job{id:"fixture".into(),request:file,kind:Kind::Capture});
        let request=Request{jobs,state_file:dir.path().join("state.json"),retry_failed:false,allow_live:false,stop_file:None};
        let review=FrozenQueue::review_native(request.clone()).unwrap();
        let scheduled=Schedule::new_native(review,true,false,"17.12.2026 00:00",now()).unwrap();
        let state=scheduled.into_frozen(now()+Duration::from_secs(3600)).unwrap().run().unwrap();
        assert_eq!(state.entries.iter().map(|e|e.id.as_str()).collect::<Vec<_>>(),["before","fixture","after"]);
        for entry in &state.entries{assert_eq!(entry.status,"done","{}",entry.message);}
        for name in ["before","out","after"]{
            let summary:serde_json::Value=serde_json::from_slice(&std::fs::read(dir.path().join(name).join("summary.json")).unwrap()).unwrap();
            assert_eq!(summary["records"],2);
        }
        assert!(dir.path().join("capture/capture.json").is_file());
        assert_eq!(std::fs::read(fixture).unwrap(),fixture_bytes);
    }

    #[test]
    fn scheduled_import_rejects_changed_raw_and_manual_and_runs_unchanged(){
        let dir=tempfile::tempdir().unwrap();
        let raw=dir.path().join("raw.json");
        let manual=dir.path().join("manual.json");
        let file=dir.path().join("job.json");
        let mut bundle:serde_json::Value=serde_json::from_str(include_str!("../examples/offline_request.json")).unwrap();
        let cards=bundle["request"]["cards"].take();
        let raw_bytes=serde_json::to_vec(&cards).unwrap();
        std::fs::write(&raw,&raw_bytes).unwrap();
        std::fs::write(&manual,b"[]").unwrap();
        bundle["output_dir"]=serde_json::json!(dir.path().join("out"));
        bundle["request"].as_object_mut().unwrap().remove("cards");
        let bytes=serde_json::to_vec(&serde_json::json!({"raw_path":raw,"manual_path":manual,"bundle":bundle})).unwrap();
        std::fs::write(&file,&bytes).unwrap();
        let request=Request{jobs:vec![Job{id:"import".into(),request:file.clone(),kind:Kind::Import}],state_file:dir.path().join("state.json"),retry_failed:false,allow_live:false,stop_file:None};
        let due=now()+Duration::from_secs(3600);
        let target="17.12.2026 00:00";
        for invalid in [b"{}".as_slice(),b"[]".as_slice(),b"invalid".as_slice()]{
            std::fs::write(&raw,invalid).unwrap();
            assert!(Schedule::new(request.clone(),target,now()).is_err());
        }
        std::fs::write(&raw,&raw_bytes).unwrap();
        std::fs::write(&manual,b"{}").unwrap();
        assert!(Schedule::new(request.clone(),target,now()).is_err());
        std::fs::write(&manual,b"[]").unwrap();
        for (path,original) in [(&raw,raw_bytes.as_slice()),(&manual,b"[]".as_slice())]{
            let s=Schedule::new(request.clone(),target,now()).unwrap();
            std::fs::write(path,b"changed").unwrap();
            assert!(s.into_frozen(due).is_err());
            assert!(!request.state_file.exists());
            std::fs::write(path,original).unwrap();
        }
        let s=Schedule::new(request.clone(),target,now()).unwrap();
        let frozen=s.into_frozen(due).unwrap();
        std::fs::write(&manual,b"changed after due").unwrap();
        assert!(frozen.run().is_err());
        assert!(!request.state_file.exists());
        std::fs::write(&manual,b"[]").unwrap();
        let state=Schedule::new(request.clone(),target,now()).unwrap().into_frozen(due).unwrap().run().unwrap();
        assert_eq!(state.entries[0].status,"done","{}",state.entries[0].message);
        let summary:serde_json::Value=serde_json::from_slice(&std::fs::read(dir.path().join("out/summary.json")).unwrap()).unwrap();
        assert_eq!(summary["records"],2);
        assert_eq!(std::fs::read(raw).unwrap(),raw_bytes);
        assert_eq!(std::fs::read(manual).unwrap(),b"[]");
    }

    #[test]
    fn scheduled_destinations_are_preflighted_without_touching_inputs(){
        let dir=tempfile::tempdir().unwrap();
        let raw=dir.path().join("raw.json");
        let mut bundle:serde_json::Value=serde_json::from_str(include_str!("../examples/offline_request.json")).unwrap();
        let cards=bundle["request"]["cards"].take();
        let original=serde_json::to_vec(&cards).unwrap();
        std::fs::write(&raw,&original).unwrap();
        bundle["request"].as_object_mut().unwrap().remove("cards");
        let output=dir.path().join("out");
        bundle["output_dir"]=serde_json::json!(output);
        let payload=serde_json::json!({"raw_path":raw,"bundle":bundle});
        let file=dir.path().join("job.json");
        let second=dir.path().join("second.json");
        let bytes=serde_json::to_vec(&payload).unwrap();
        std::fs::write(&file,&bytes).unwrap();
        std::fs::write(&second,&bytes).unwrap();
        let mut req=Request{jobs:vec![Job{id:"first".into(),request:file.clone(),kind:Kind::Import}],state_file:dir.path().join("state.json"),retry_failed:false,allow_live:false,stop_file:None};
        let target="17.12.2026 00:00";
        let mut alias=req.clone();
        alias.state_file=raw.clone();
        assert!(Schedule::new(alias,target,now()).is_err());
        let mut marker=req.clone();
        marker.stop_file=Some(raw.clone());
        assert!(Schedule::new(marker,target,now()).is_err());
        req.jobs.push(Job{id:"second".into(),request:second,kind:Kind::Import});
        assert!(Schedule::new(req.clone(),target,now()).is_err());
        req.jobs.pop();
        let mut conflict=payload.clone();
        conflict["bundle"]["output_dir"]=serde_json::json!(req.state_file);
        std::fs::write(&file,serde_json::to_vec(&conflict).unwrap()).unwrap();
        assert!(Schedule::new(req.clone(),target,now()).is_err());
        std::fs::write(&file,&bytes).unwrap();
        let scheduled=Schedule::new(req.clone(),target,now()).unwrap();
        std::fs::create_dir(&output).unwrap();
        std::fs::write(output.join("preserve.txt"),b"keep").unwrap();
        assert!(scheduled.into_frozen(now()+Duration::from_secs(3600)).is_err());
        assert_eq!(std::fs::read(output.join("preserve.txt")).unwrap(),b"keep");
        assert_eq!(std::fs::read(raw).unwrap(),original);
        assert_eq!(std::fs::read(file).unwrap(),bytes);
        assert!(!req.state_file.exists());
    }

    #[test]
    fn scheduled_native_queue_accepts_large_explicit_plan_without_launching(){
        let dir=tempfile::tempdir().unwrap();
        let searches:Vec<_>=(0..250).map(|i|serde_json::json!({"id":format!("search-{i}"),"url":format!("https://www.google.com/maps/search/cafe-{i}")})).collect();
        let mut jobs=Vec::new();
        for name in ["first","second"]{
            let mut bundle:serde_json::Value=serde_json::from_str(include_str!("../examples/offline_request.json")).unwrap();
            bundle["output_dir"]=serde_json::json!(dir.path().join(format!("{name}-out")));
            let file=dir.path().join(format!("{name}.json"));
            let value=serde_json::json!({"endpoint":"http://127.0.0.1:1/","browser":"chrome","workspace":dir.path().join(format!("{name}-work")),"searches":searches,"allow_live":true,"bundle":bundle});
            std::fs::write(&file,serde_json::to_vec(&value).unwrap()).unwrap();
            jobs.push(Job{id:name.into(),request:file,kind:Kind::Native});
        }
        let req=Request{jobs,state_file:dir.path().join("state.json"),retry_failed:false,allow_live:false,stop_file:None};
        let review=FrozenQueue::review_native(req.clone()).unwrap();
        assert_eq!(review.preview()[0],"Toplam planlanan canlı arama: 500");
        assert_eq!(review.preview().iter().filter(|s|s.starts_with("https://")).count(),500);
        assert!(!review.request().allow_live);
        let scheduled=Schedule::new_native(review,true,false,"17.12.2026 00:00",now()).unwrap();
        let frozen=scheduled.into_frozen(now()+Duration::from_secs(3600)).unwrap();
        assert!(frozen.request().allow_live);
        assert!(!req.state_file.exists());
        assert!(!dir.path().join("first-work").exists());
    }

}
