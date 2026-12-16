//! Shared validated input builder for the native desktop preview.
use crate::{bundle,legacy_import,capture_bridge,native_capture,storage,adaptive_stage};
use serde_json::json;
use std::path::PathBuf;

pub const SECTIONS:&[&str]=&["Kebap & Et","Restoran","Hızlı Atıştırmalık","Tatlı & Pastane","Kafe & Kahvaltı","Gezilecek yerler","Alışveriş","Diğer"];

#[derive(Clone,Debug)]
pub struct Input{
    pub raw:PathBuf,
    pub manual:Option<PathBuf>,
    pub output:PathBuf,
    pub district:String,
    pub latitude:f64,
    pub longitude:f64,
    pub radius:f64,
    pub min_rating:f64,
    pub min_reviews:u64,
    pub food_only:bool,
    pub sections:Vec<String>,
    pub today:String,
}
/// Explicit category thresholds are needed: legacy category defaults override the global floor.
pub fn build(input:Input)->Result<legacy_import::Request,Box<dyn std::error::Error>>{
    if !input.raw.is_file(){return Err("Ham JSON dosyası bulunamadı.".into());}
    let request:bundle::Request=serde_json::from_value(bundle_value(&input)?)?;
    Ok(legacy_import::Request{raw_path:input.raw,manual_path:input.manual,bundle:request})
}
fn bundle_value(input:&Input)->Result<serde_json::Value,Box<dyn std::error::Error>>{
    if input.manual.as_ref().is_some_and(|p|!p.is_file()){return Err("Manuel kayıt dosyası bulunamadı.".into());}
    if input.output.exists(){return Err("Çıktı klasörü zaten var. Yeni bir klasör seçin.".into());}
    if input.district.trim().is_empty(){return Err("İlçe adı gerekli.".into());}
    if !input.latitude.is_finite()||input.latitude.abs()>85.0||!input.longitude.is_finite()||input.longitude.abs()>180.0
       ||!input.radius.is_finite()||input.radius<=0.0||input.radius>500.0{return Err("Geçerli koordinat ve 0–500 km yarıçap girin.".into());}
    if !(0.0..=5.0).contains(&input.min_rating){return Err("Puan 0–5 arasında olmalı.".into());}
    if input.sections.is_empty()||input.sections.iter().any(|s|!SECTIONS.contains(&s.as_str())){return Err("En az bir geçerli kategori seçin.".into());}
    crate::civil_date::Date::parse(&input.today)?;
    let groups=["Kebap & Et","Restoran","Hızlı Atıştırmalık","Tatlı & Pastane","Kafe & Kahvaltı","Gezilecek yerler","Gezi ve doğa","Eğlence ve Sanat","Camiler","Konaklama","Market, Fırın, Kasap","Giyim, Teknoloji, Mağaza","Sağlık ve Bakım","Düğün ve Organizasyon","Çiçekçi","Ulaşım ve Araç","Banka ve ATM","Kargo ve Posta","Evcil Hayvan","Diğer hizmetler"];
    let thresholds:serde_json::Map<String,serde_json::Value>=groups.iter().map(|g|((*g).to_owned(),json!({"puan":input.min_rating,"oy":input.min_reviews,"puansiz":input.min_rating==0.0&&input.min_reviews==0}))).collect();
    Ok(json!({
       "output_dir":input.output,"title":format!("{} · Local Radar",input.district.trim()),"today":input.today,
       "food_only":input.food_only,"shopping":input.sections.iter().any(|s|s=="Alışveriş"),
       "request":{"district":input.district.trim(),"areas":[[input.latitude,input.longitude,input.radius,null]],
       "sections":input.sections,"min_rating":input.min_rating,"min_reviews":input.min_reviews,"thresholds":thresholds}
    }))
}

/// Create a new local request directory and JSON files from validated UI input.
/// This only prepares files; it never starts a browser or child process.
pub fn prepare_live(input:Input,python:PathBuf,source:PathBuf,keywords:&str,fixed:bool,width:f64)->Result<PathBuf,Box<dyn std::error::Error>>{
    let bundle=bundle_value(&input)?;
    let python=std::path::absolute(python)?;
    python.canonicalize()?;
    let source=source.canonicalize()?;
    let script=source.join("rust").join("bridge").join("capture.py");
    if !python.is_file()||!script.is_file()||!source.join("local_radar").join("scraper.py").is_file(){
        return Err("Python veya Rust geçiş dalının kaynak klasörü bulunamadı.".into());
    }
    if !input.output.is_absolute(){return Err("Çıktı için tam yol gerekli.".into());}
    let categories:Vec<_>=keywords.split(',').map(str::trim).filter(|s|!s.is_empty()).collect();
    if categories.is_empty()||categories.len()>100{return Err("1–100 arama kelimesi gerekli.".into());}
    if !width.is_finite()||!(0.2..=20.0).contains(&width){return Err("Hücre boyutu 0,2–20 km arasında olmalı.".into());}
    let folder=input.output.with_extension("request");
    let workspace=input.output.with_extension("capture");
    if workspace.exists(){return Err("Tarama çalışma klasörü zaten var.".into());}
    let config=folder.join("capture-config.json");
    let request=folder.join("live-request.json");
    let log=folder.join("capture.log");
    let area=(input.latitude,input.longitude,input.radius,Some(crate::geo::zoom_sec(input.radius,input.latitude)));
    let capture_config=json!({"areas":[area],"categories":categories,"split":!fixed,"fixed_grid":fixed,"cell_km":width});
    let payload=json!({"python":python,"bridge_script":script,"capture_config":config,"workspace":workspace,
        "allow_live":true,"resume":false,"manual_path":input.manual,"log_path":log,"bundle":bundle});
    std::fs::create_dir(&folder)?;
    storage::atomic_write(&config,&serde_json::to_vec_pretty(&capture_config)?)?;
    storage::atomic_write(&request,&serde_json::to_vec_pretty(&payload)?)?;
    capture_bridge::load_desktop_request(&request)?;
    Ok(request)
}

/// Prepare a bounded native fixed-grid plan without contacting the driver.
pub fn prepare_native(input:Input,endpoint:&str,browser:&str,keywords:&str,width:f64)->Result<PathBuf,Box<dyn std::error::Error>>{
    let bundle=bundle_value(&input)?;
    if !input.output.is_absolute(){return Err("Çıktı için tam yol gerekli.".into());}
    native_capture::validate_endpoint(endpoint)?;
    if !matches!(browser,"MicrosoftEdge"|"chrome"){return Err("Geçersiz tarayıcı.".into());}
    let searches=native_capture::plan(native_capture::PlanRequest{
        areas:vec![(input.latitude,input.longitude,input.radius,None)],
        keywords:keywords.split(',').map(str::trim).filter(|s|!s.is_empty()).map(str::to_owned).collect(),
        cell_km:width,
    })?;
    let folder=input.output.with_extension("native-request");
    let workspace=input.output.with_extension("native-capture");
    if workspace.exists(){return Err("Tarama çalışma klasörü zaten var.".into());}
    let payload=json!({"endpoint":endpoint,"browser":browser,"workspace":workspace,
        "searches":searches,"allow_live":true,"resume":false,"manual_path":input.manual,"bundle":bundle});
    std::fs::create_dir(&folder)?;
    let path=folder.join("native-request.json");
    storage::atomic_write(&path,&serde_json::to_vec_pretty(&payload)?)?;
    native_capture::load_desktop_request(&path)?;
    Ok(path)
}

/// Persist the immutable seed context alongside a normal native request.
#[derive(serde::Serialize,serde::Deserialize)]
pub struct AdaptiveSession{
    pub seed:adaptive_stage::SeedRequest,
    pub workspace:PathBuf,
}
pub fn prepare_adaptive(input:Input,endpoint:&str,browser:&str,keywords:&str)->Result<(PathBuf,PathBuf),Box<dyn std::error::Error>>{
    let bundle=bundle_value(&input)?;
    native_capture::validate_endpoint(endpoint)?;
    if !matches!(browser,"MicrosoftEdge"|"chrome")||!input.output.is_absolute(){return Err("invalid browser or output path".into());}
    let seed=adaptive_stage::SeedRequest{
        areas:vec![(input.latitude,input.longitude,input.radius,None)],
        keywords:keywords.split(',').map(str::trim).filter(|s|!s.is_empty()).map(str::to_owned).collect(),
    };
    let plan=adaptive_stage::seed(&seed)?;
    let folder=input.output.with_extension("adaptive-seed");
    let workspace=input.output.with_extension("adaptive-capture");
    if workspace.exists(){return Err("adaptive workspace already exists".into());}
    let payload=json!({"endpoint":endpoint,"browser":browser,"workspace":workspace,
        "searches":plan.searches,"allow_live":true,"resume":false,"manual_path":input.manual,"bundle":bundle});
    std::fs::create_dir(&folder)?;
    let request=folder.join("native-request.json");
    let session=folder.join("adaptive-session.json");
    storage::atomic_write(&request,&serde_json::to_vec_pretty(&payload)?)?;
    storage::atomic_write(&session,&serde_json::to_vec_pretty(&AdaptiveSession{seed,workspace})?)?;
    native_capture::load_desktop_request(&request)?;
    Ok((request,session))
}
pub struct Followup{
    pub report:PathBuf,pub request:Option<PathBuf>,pub candidates:usize,
}
/// Rebuild only from the original session and its completed checkpoint.
/// Retain original native bundle filters; follow-up gets a separate output directory.
pub fn prepare_adaptive_followup(session:&std::path::Path,output:PathBuf)->Result<Followup,Box<dyn std::error::Error>>{
    if !output.is_absolute()||output.exists(){return Err("new absolute output required".into());}
    let source=std::fs::read_to_string(session)?;
    let saved:AdaptiveSession=serde_json::from_str(source.strip_prefix('\u{feff}').unwrap_or(&source))?;
    let request_file=session.parent().ok_or("session parent missing")?.join("native-request.json");
    let raw=std::fs::read_to_string(request_file)?;
    let mut request:serde_json::Value=serde_json::from_str(raw.strip_prefix('\u{feff}').unwrap_or(&raw))?;
    let original:native_capture::Request=serde_json::from_value(request.clone())?;
    if original.workspace!=saved.workspace||original.searches!=adaptive_stage::seed(&saved.seed)?.searches{
        return Err("original request does not match adaptive session".into());
    }
    let plan=adaptive_stage::next(adaptive_stage::NextRequest{seed:saved.seed,workspace:saved.workspace.clone()})?;
    let folder=output.with_extension("adaptive-followup");
    let workspace=output.with_extension("adaptive-capture");
    if workspace.exists(){return Err("follow-up workspace already exists".into());}
    // Ensure the output is not inside the original workspace.
    let parent=output.parent().ok_or("output parent missing")?.canonicalize()?;
    if parent.starts_with(saved.workspace.canonicalize()?){return Err("output inside original workspace".into());}
    std::fs::create_dir(&folder)?;
    let report=folder.join("adaptive-review.json");
    storage::atomic_write(&report,&serde_json::to_vec_pretty(&plan)?)?;
    let path=if plan.searches.is_empty(){None}else{
        request["workspace"]=json!(workspace);
        request["bundle"]["output_dir"]=json!(output);
        request["searches"]=json!(plan.searches);
        request["resume"]=json!(false);
        request["allow_live"]=json!(true);
        let path=folder.join("native-request.json");
        storage::atomic_write(&path,&serde_json::to_vec_pretty(&request)?)?;
        native_capture::load_desktop_request(&path)?;
        Some(path)
    };
    Ok(Followup{report,request:path,candidates:plan.candidate_count})
}


/// Reconstruct the original root and each completed follow-up in the chosen
/// order. This only prepares the next plan; authorization is never restored.
pub fn prepare_adaptive_chain_followup(session:&std::path::Path,followups:Vec<PathBuf>,output:PathBuf)->Result<Followup,Box<dyn std::error::Error>>{
    if !output.is_absolute()||output.exists()||followups.len()>4{return Err("new absolute output and at most four follow-ups required".into());}
    let source=std::fs::read_to_string(session)?;
    let saved:AdaptiveSession=serde_json::from_str(source.strip_prefix('\u{feff}').unwrap_or(&source))?;
    let raw=std::fs::read_to_string(session.parent().ok_or("session parent missing")?.join("native-request.json"))?;
    let mut request:serde_json::Value=serde_json::from_str(raw.strip_prefix('\u{feff}').unwrap_or(&raw))?;
    let original:native_capture::Request=serde_json::from_value(request.clone())?;
    if original.workspace!=saved.workspace||original.searches!=adaptive_stage::seed(&saved.seed)?.searches{return Err("original request does not match adaptive session".into());}
    let mut workspaces=vec![saved.workspace];
    workspaces.extend(followups);
    let parent=output.parent().ok_or("output parent missing")?.canonicalize()?;
    for source in &workspaces{
        if parent.starts_with(source.canonicalize()?){return Err("output inside a completed workspace".into());}
    }
    let chain=adaptive_stage::chain(adaptive_stage::ChainRequest{seed:saved.seed,workspaces})?;
    let folder=output.with_extension("adaptive-chain");
    let workspace=output.with_extension("adaptive-capture");
    if workspace.exists(){return Err("follow-up workspace already exists".into());}
    let next=if chain.next.searches.is_empty(){None}else{
        request["workspace"]=json!(workspace);
        request["bundle"]["output_dir"]=json!(output);
        request["searches"]=json!(chain.next.searches);
        request["resume"]=json!(false);
        request["allow_live"]=json!(true);
        let candidate:native_capture::Request=serde_json::from_value(request.clone())?;
        native_capture::validate_desktop_request(candidate)?;
        Some(serde_json::to_vec_pretty(&request)?)
    };
    std::fs::create_dir(&folder)?;
    let report=folder.join("adaptive-chain.json");
    storage::atomic_write(&report,&serde_json::to_vec_pretty(&chain)?)?;
    let path=if let Some(bytes)=next{
        let path=folder.join("native-request.json");
        storage::atomic_write(&path,&bytes)?;
        Some(path)
    }else{None};
    Ok(Followup{report,request:path,candidates:chain.next.candidate_count})
}


/// Combine two fully committed stages offline. A completed plan is not proof
/// of exhaustive venue coverage; preserve this distinction in the output.
#[derive(Debug,serde::Deserialize)]
pub struct AdaptiveMergeRequest{
    pub session:PathBuf,pub followup_request:PathBuf,pub output:PathBuf,
}
pub fn merge_adaptive(req:AdaptiveMergeRequest)->Result<bundle::Summary,Box<dyn std::error::Error>>{
    fn read<T:serde::de::DeserializeOwned>(path:&std::path::Path)->Result<T,Box<dyn std::error::Error>>{
        let s=std::fs::read_to_string(path)?;
        Ok(serde_json::from_str(s.strip_prefix('\u{feff}').unwrap_or(&s))?)
    }
    if !req.output.is_absolute()||req.output.exists(){return Err("new absolute output required".into());}
    let saved:AdaptiveSession=read(&req.session)?;
    let original:native_capture::Request=read(&req.session.parent().ok_or("session parent missing")?.join("native-request.json"))?;
    let follow:native_capture::Request=read(&req.followup_request)?;
    let plan=adaptive_stage::seed(&saved.seed)?;
    if original.workspace!=saved.workspace||original.searches!=plan.searches{return Err("original request does not match session".into());}
    let root=native_capture::completed_snapshot(&saved.workspace,&plan.searches)?;
    let next=adaptive_stage::next_from_observed(&saved.seed,&plan,root.observations)?;
    if next.searches.is_empty()||next.searches!=follow.searches{return Err("follow-up plan does not match completed seed evidence".into());}
    let root_path=saved.workspace.canonicalize()?;
    let follow_path=follow.workspace.canonicalize()?;
    let parent=req.output.parent().ok_or("output parent missing")?.canonicalize()?;
    if root_path==follow_path||parent.starts_with(&root_path)||parent.starts_with(&follow_path){
        return Err("separate source workspaces and output required".into());
    }
    let child=native_capture::completed_snapshot(&follow.workspace,&next.searches)?;
    let root_count=root.cards.len();
    let child_count=child.cards.len();
    let mut cards=root.cards;
    let mut conflicts=Vec::new();
    let mut duplicate_count=0;
    // Legacy collection keeps the first observation of an exact link.
    // Record every changed duplicate instead of silently replacing it.
    for (link,value) in child.cards{
        if let Some(old)=cards.get(&link){
            duplicate_count+=1;
            if old!=&value{conflicts.push(link);}
        }else{cards.insert(link,value);}
    }
    let unique=cards.len();
    let mut output=original.bundle;
    output.output_dir=req.output;
    output.request.cards=legacy_import::raw_cards(serde_json::Value::Array(cards.into_values().collect()))?;
    if let Some(path)=original.manual_path{
        output.request.manual_places=read(&path)?;
    }
    let coverage=json!({"scope":"two committed plans only; not exhaustive venue coverage",
        "seed_searches":plan.searches.len(),"followup_searches":next.searches.len(),
        "seed_cards":root_count,"followup_cards":child_count,"exact_link_duplicates":duplicate_count,
        "unique_raw_cards":unique,"conflicting_duplicate_links":conflicts,
        "duplicate_policy":"keep seed observation; normal pipeline applies further place deduplication",
        "both_plans_completed":true,"exhaustive_inventory":false});
    bundle::run_with_coverage(output,Some(coverage))
}


/// Merge one root and up to four completed follow-ups, in verified plan order.
/// The same immutable snapshot is used for both validation and data extraction.
#[derive(Debug,serde::Deserialize)]
pub struct AdaptiveChainMergeRequest{
    pub session:PathBuf,pub followups:Vec<PathBuf>,pub output:PathBuf,
}
pub fn merge_adaptive_chain(req:AdaptiveChainMergeRequest)->Result<bundle::Summary,Box<dyn std::error::Error>>{
    fn read<T:serde::de::DeserializeOwned>(path:&std::path::Path)->Result<T,Box<dyn std::error::Error>>{
        let s=std::fs::read_to_string(path)?;
        Ok(serde_json::from_str(s.strip_prefix('\u{feff}').unwrap_or(&s))?)
    }
    if !req.output.is_absolute()||req.output.exists()||req.followups.len()>4{
        return Err("new absolute output and at most four follow-ups required".into());
    }
    let saved:AdaptiveSession=read(&req.session)?;
    let original:native_capture::Request=read(&req.session.parent().ok_or("session parent missing")?.join("native-request.json"))?;
    if original.workspace!=saved.workspace||original.searches!=adaptive_stage::seed(&saved.seed)?.searches{
        return Err("original request does not match adaptive session".into());
    }
    let mut workspaces=vec![saved.workspace];
    workspaces.extend(req.followups);
    let parent=req.output.parent().ok_or("output parent missing")?.canonicalize()?;
    for workspace in &workspaces{
        if parent.starts_with(workspace.canonicalize()?){return Err("output inside source workspace".into());}
    }
    let mut cards=serde_json::Map::new();
    let mut conflicts=std::collections::BTreeSet::new();
    let mut duplicate_count=0_usize;
    let mut conflict_count=0_usize;
    let chain=adaptive_stage::verify_chain(adaptive_stage::ChainRequest{seed:saved.seed,workspaces},|_,snapshot|{
        for (link,value) in &snapshot.cards{
            if let Some(old)=cards.get(link){
                duplicate_count+=1;
                if old!=value{conflict_count+=1;conflicts.insert(link.clone());}
            }else{cards.insert(link.clone(),value.clone());}
        }
        Ok(())
    })?;
    let unique=cards.len();
    if unique!=chain.unique_raw_links{return Err("inconsistent merged link count".into());}
    let mut output=original.bundle;
    output.output_dir=req.output;
    output.request.cards=legacy_import::raw_cards(serde_json::Value::Array(cards.into_values().collect()))?;
    if let Some(path)=original.manual_path{
        output.request.manual_places=read(&path)?;
    }
    let coverage=json!({
        "scope":"verified completed plans only; not exhaustive venue coverage",
        "stages":chain.stages,
        "completed_searches":chain.completed_searches,
        "unique_raw_cards":unique,
        "exact_link_duplicates":duplicate_count,
        "conflicting_duplicate_links":conflicts,
        "conflicting_duplicate_occurrences":conflict_count,
        "duplicate_policy":"keep first observation in stage order; normal pipeline applies further place deduplication",
        "stop_reason":chain.stop_reason,
        "next_candidate_count":chain.next.candidate_count,
        "next_plan_available":!chain.next.searches.is_empty(),
        "exhaustive_inventory":false
    });
    bundle::run_with_coverage(output,Some(coverage))
}

#[cfg(test)]
mod tests{
    use super::*;
    #[test]
    fn validates_and_sets_thresholds(){
        let dir=tempfile::tempdir().unwrap();
        let raw=dir.path().join("raw.json");std::fs::write(&raw,"[]").unwrap();
        let mut i=Input{raw,manual:None,output:dir.path().join("new"),district:"Nizip".into(),latitude:37.01,longitude:37.79,radius:5.0,min_rating:4.0,min_reviews:10,food_only:true,sections:vec!["Restoran".into()],today:"16.12.2026".into()};
        let req=build(i.clone()).unwrap();
        assert_eq!(req.bundle.request.thresholds["Restoran"].puan,4.0);
        i.radius=0.0;assert!(build(i).is_err());
    }
    #[test]
    fn native_plan_without_connection(){
        let dir=tempfile::tempdir().unwrap();
        let input=Input{raw:PathBuf::new(),manual:None,output:dir.path().join("new"),district:"Nizip".into(),latitude:37.01,longitude:37.79,radius:0.3,min_rating:4.0,min_reviews:10,food_only:true,sections:vec!["Restoran".into()],today:"16.12.2026".into()};
        let path=prepare_native(input.clone(),"http://127.0.0.1:1/","MicrosoftEdge","restoran, kafe",2.0).unwrap();
        let request=native_capture::load_desktop_request(&path).unwrap();
        assert!(!request.searches.is_empty());
        assert!(!request.workspace.exists());
        assert!(!request.bundle.output_dir.exists());
        assert!(prepare_native(input,"http://example.invalid:9515/","chrome","restoran",2.0).is_err());
    }
    #[test]
    fn adaptive_session_and_followup_without_driver(){
        let dir=tempfile::tempdir().unwrap();
        let input=Input{raw:PathBuf::new(),manual:None,output:dir.path().join("seed"),district:"Nizip".into(),latitude:37.01,longitude:37.79,radius:0.3,min_rating:4.0,min_reviews:10,food_only:true,sections:vec!["Restoran".into()],today:"16.12.2026".into()};
        let (request,session)=prepare_adaptive(input,"http://127.0.0.1:1/","chrome","restoran").unwrap();
        let original=native_capture::load_desktop_request(&request).unwrap();
        assert!(!original.workspace.exists());
        let next=dir.path().join("next");
        assert!(prepare_adaptive_followup(&session,next.clone()).is_err());
        assert!(!next.with_extension("adaptive-followup").exists());
        let saved:AdaptiveSession=serde_json::from_str(&std::fs::read_to_string(&session).unwrap()).unwrap();
        let plan=adaptive_stage::seed(&saved.seed).unwrap();
        let mut observations=serde_json::Map::new();
        let mut cards=serde_json::Map::new();
        for t in &plan.tasks{
            let cell=crate::grid::tile_hucre(t.tile);
            let link=format!("https://www.google.com/maps/place/test-{}/data=!3d{:.8}!4d{:.8}",t.search.id,cell.0,cell.1);
            cards.insert(link.clone(),json!({"link":link,"ad":"test","metin":"","yildiz":""}));
            observations.insert(t.search.id.clone(),json!([link]));
        }
        std::fs::create_dir(&saved.workspace).unwrap();
        let checkpoint=saved.workspace.join("native-resume.json");
        let state=json!({"version":1,"searches":plan.searches,"completed":plan.tasks.iter().map(|t|&t.search.id).collect::<Vec<_>>(),"cards":cards,"observations":observations});
        let bytes=serde_json::to_vec(&state).unwrap();
        std::fs::write(&checkpoint,&bytes).unwrap();
        let report=prepare_adaptive_followup(&session,next).unwrap();
        assert_eq!(report.candidates,0);assert!(report.request.is_none());assert!(report.report.is_file());
        assert_eq!(std::fs::read(&checkpoint).unwrap(),bytes);
        let chain_output=dir.path().join("chain");
        let chain=prepare_adaptive_chain_followup(&session,vec![],chain_output.clone()).unwrap();
        assert!(chain.request.is_none());
        let report:serde_json::Value=serde_json::from_str(&std::fs::read_to_string(chain.report).unwrap()).unwrap();
        assert_eq!(report["stop_reason"],"no_recommended_children");
        assert_eq!(report["stages"].as_array().unwrap().len(),1);
        assert!(!chain_output.exists());
        let invalid=dir.path().join("duplicate");
        assert!(prepare_adaptive_chain_followup(&session,vec![saved.workspace.clone()],invalid.clone()).is_err());
        assert!(!invalid.with_extension("adaptive-chain").exists());
        assert_eq!(std::fs::read(&checkpoint).unwrap(),bytes);
    }
    #[test]
    fn prepares_without_launching(){
        let dir=tempfile::tempdir().unwrap();
        let root=dir.path();
        let python=root.join("fake-python.exe");std::fs::write(&python,b"not executable").unwrap();
        std::fs::create_dir_all(root.join("rust/bridge")).unwrap();
        std::fs::create_dir_all(root.join("local_radar")).unwrap();
        std::fs::write(root.join("rust/bridge/capture.py"),b"not executed").unwrap();
        std::fs::write(root.join("local_radar/scraper.py"),b"").unwrap();
        let input=Input{raw:PathBuf::new(),manual:None,output:root.join("new"),district:"Nizip".into(),latitude:37.01,longitude:37.79,radius:2.0,min_rating:4.0,min_reviews:10,food_only:true,sections:vec!["Restoran".into()],today:"16.12.2026".into()};
        let path=prepare_live(input.clone(),python.clone(),root.to_path_buf(),"restoran, kafe",true,1.0).unwrap();
        let req=capture_bridge::load_desktop_request(&path).unwrap();
        assert!(req.allow_live);assert!(!req.workspace.exists());assert!(!req.bundle.output_dir.exists());
        let cfg:serde_json::Value=serde_json::from_str(&std::fs::read_to_string(req.capture_config).unwrap()).unwrap();
        assert_eq!(cfg["categories"],json!(["restoran","kafe"]));
        assert!(prepare_live(input,python,root.to_path_buf(),"restoran",true,1.0).is_err());
    }
}
