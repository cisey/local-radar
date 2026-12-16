//! Explicit offline comparison with the trusted local legacy Python source.
//! This is not a pure Rust parity result or an automatic data correction.
use serde::{Deserialize,Serialize};
use serde_json::Value;
use std::{path::PathBuf,process::{Command,Stdio},io::Write};
type Error=Box<dyn std::error::Error>;
#[derive(Debug,Deserialize)]
pub struct Request{
    pub python:PathBuf,pub source:PathBuf,pub binary:PathBuf,
    pub boundaries:PathBuf,pub records:PathBuf,pub site_names:Option<PathBuf>,pub output:PathBuf,
}
#[derive(Debug,Serialize)]
pub struct Summary{
    pub output:PathBuf,pub records:u64,pub strict_mismatches:u64,
    pub rust_match:u64,pub legacy_boundary_resolution:u64,pub unresolved:u64,
}
fn number(v:&Value)->Result<u64,Error>{v.as_u64().ok_or_else(||"invalid compatibility report count".into())}
fn assignment(v:&Value)->Result<Option<(&str,&str,&str,f64)>,Error>{
    if v.is_null(){return Ok(None);}
    let province=v["province"].as_str().filter(|s|!s.is_empty()).ok_or("missing province")?;
    let district=v["district"].as_str().filter(|s|!s.is_empty()).ok_or("missing district")?;
    let distance=v["distance_m"].as_f64().filter(|m|m.is_finite()&&*m>=0.0).ok_or("invalid distance")?;
    let category=v["category"].as_str().ok_or("missing category")?;
    let expected=if distance==0.0{"ic"}else if distance<=250.0{"yakin"}else if distance<=1000.0{"orta"}else{"uzak"};
    if category!=expected{return Err("assignment category disagrees with distance".into());}
    Ok(Some((province,district,category,distance)))
}
fn equal(a:Option<(&str,&str,&str,f64)>,b:Option<(&str,&str,&str,f64)>)->bool{
    match (a,b){
        (None,None)=>true,
        (Some((ap,ad,ac,am)),Some((bp,bd,bc,bm)))=>ap==bp&&ad==bd&&ac==bc&&(am-bm).abs()<=0.01,
        _=>false,
    }
}
fn validate(report:&Value,exit:i32,output:PathBuf)->Result<Summary,Error>{
    let records=number(&report["rows"])?;
    let mismatches=number(&report["mismatch_count"])?;
    let matched=number(&report["matched"])?;
    if matched.checked_add(mismatches)!=Some(records)||exit!=i32::from(mismatches!=0){return Err("strict comparison status mismatch".into());}
    let rows=report["compatibility"]["rows"].as_array().ok_or("missing compatibility rows")?;
    let differences=report["mismatches"].as_array().ok_or("missing strict differences")?;
    if rows.len() as u64!=records||differences.len() as u64!=mismatches{return Err("compatibility row count mismatch".into());}
    let mut diff=std::collections::HashMap::new();
    for item in differences{
        let index=number(&item["index"])?;
        if index>=records||diff.insert(index,item).is_some(){return Err("duplicate or invalid strict mismatch index".into());}
    }
    let (mut rust_match,mut legacy_boundary_resolution,mut unresolved)=(0,0,0);
    for (index,row) in rows.iter().enumerate(){
        if row["index"].as_u64()!=Some(index as u64)||["rust","python","selected","review_reason","boundary_candidates"].iter().any(|k|row.get(k).is_none()){return Err("incomplete or reordered compatibility row".into());}
        let (rust,python)=(assignment(&row["rust"])?,assignment(&row["python"])?);
        let same=equal(rust,python);
        let listed=diff.get(&(index as u64));
        if same==listed.is_some()||listed.is_some_and(|d|d["rust"]!=row["rust"]||d["python"]!=row["python"]){
            return Err("strict mismatch evidence disagrees with row".into());
        }
        let candidates=row["boundary_candidates"].as_array().ok_or("invalid boundary candidates")?;
        let confirmed=matches!(row["review_reason"].as_str(),Some("within_1cm_of_boundary"|"within_1cm_of_distance_threshold"))&&python.is_some_and(|(p,d,_,m)|candidates.iter().any(|c|{
            c["province"].as_str()==Some(p)&&c["district"].as_str()==Some(d)&&c["distance_m"].as_f64().is_some_and(|cm|cm.is_finite()&&cm>=0.0&&(cm-m).abs()<=0.01)
        }));
        match row["decision"].as_str(){
            Some("rust_match") if same&&row["selected"]==row["rust"]=>rust_match+=1,
            Some("legacy_boundary_resolution") if !same&&confirmed&&row["selected"]==row["python"]=>legacy_boundary_resolution+=1,
            Some("unresolved") if !same&&!confirmed&&row["selected"].is_null()=>unresolved+=1,
            _=>return Err("invalid compatibility decision".into()),
        }
    }
    if rust_match!=matched||legacy_boundary_resolution+unresolved!=mismatches{return Err("compatibility decision totals mismatch".into());}
    let decisions=report["compatibility"]["decisions"].as_object().ok_or("missing compatibility totals")?;
    if decisions.keys().any(|k|!matches!(k.as_str(),"rust_match"|"legacy_boundary_resolution"|"unresolved")){return Err("unknown compatibility summary key".into());}
    for (key,count) in [("rust_match",rust_match),("legacy_boundary_resolution",legacy_boundary_resolution),("unresolved",unresolved)]{
        if decisions.get(key).map(number).transpose()?.unwrap_or(0)!=count{return Err("compatibility summary mismatch".into());}
    }
    Ok(Summary{output,records,strict_mismatches:mismatches,rust_match,legacy_boundary_resolution,unresolved})
}
pub fn run(req:Request)->Result<Summary,Error>{
    let python=std::path::absolute(&req.python)?;
    // Preserve the selected venv launcher path; resolving its symlink loses pyvenv.cfg.
    python.canonicalize()?;
    let source=req.source.canonicalize()?;
    let binary=req.binary.canonicalize()?;
    let boundaries=req.boundaries.canonicalize()?;
    let records=req.records.canonicalize()?;
    let site=req.site_names.map(|p|p.canonicalize()).transpose()?;
    let script=source.join("rust/tests/district_compare_local.py");
    if ![&python,&binary,&records,&script,&source.join("ilce_ata.py"),&boundaries.join("ADM1.geojson"),&boundaries.join("ADM2.geojson")].iter().all(|p|p.is_file())||site.as_ref().is_some_and(|p|!p.is_file()){
        return Err("Python, CLI, source or local boundary files missing".into());
    }
    if !req.output.is_absolute(){return Err("compatibility output must be absolute".into());}
    match std::fs::symlink_metadata(&req.output){
        Ok(_)=>return Err("compatibility output already exists".into()),
        Err(e) if e.kind()==std::io::ErrorKind::NotFound=>{},
        Err(e)=>return Err(e.into()),
    }
    let parent=req.output.parent().ok_or("missing output parent")?;
    if !parent.is_dir(){return Err("output parent missing".into());}
    let stage=tempfile::tempdir()?;
    let report=stage.path().join("comparison.json");
    let mut command=Command::new(python);
    command.args(["-I","-B","-X","utf8"]).arg(script).arg(binary)
        .arg("--boundaries").arg(boundaries).arg("--records").arg(records)
        .arg("--report").arg(&report).arg("--compatibility").current_dir(stage.path()).stdin(Stdio::null());
    if let Some(site)=site{command.arg("--site-names").arg(site);}
    let result=command.output()?;
    // The Python strict audit deliberately exits 1 for a completed mismatch report.
    let exit=result.status.code().ok_or("comparison process terminated")?;
    if !matches!(exit,0|1)||!report.is_file(){
        let detail=String::from_utf8_lossy(&result.stderr);
        return Err(format!("local GEOS comparison failed ({exit}): {}",detail.chars().take(2000).collect::<String>()).into());
    }
    let bytes=std::fs::read(report)?;
    let summary=validate(&serde_json::from_slice(&bytes)?,exit,req.output.clone())?;
    let mut temp=tempfile::NamedTempFile::new_in(parent)?;
    temp.write_all(&bytes)?;
    temp.as_file().sync_all()?;
    temp.persist_noclobber(&req.output).map_err(|e|e.error)?;
    Ok(summary)
}

#[cfg(test)]
mod tests{
    use super::*;
    use serde_json::json;
    fn example()->Value{
        let rust=json!({"province":"P","district":"A","category":"ic","distance_m":0.0});
        let python=json!({"province":"P","district":"B","category":"ic","distance_m":0.0});
        json!({"rows":1,"matched":0,"mismatch_count":1,"mismatches":[{"index":0,"rust":rust,"python":python}],
            "compatibility":{"decisions":{"legacy_boundary_resolution":1},"rows":[{"index":0,"decision":"legacy_boundary_resolution",
                "selected":python,"python":python,"rust":rust,"review_reason":"within_1cm_of_boundary","boundary_candidates":[{"province":"P","district":"B","distance_m":0.0}]}]}})
    }
    #[test]
    fn strict_mismatch_is_not_reported_as_pure_rust_success(){
        let report=example();
        let s=validate(&report,1,"report.json".into()).unwrap();
        assert_eq!(s.strict_mismatches,1);
        assert_eq!(s.legacy_boundary_resolution,1);
        assert!(validate(&report,0,"report.json".into()).is_err());
        let mut unresolved=report.clone();
        let row=&mut unresolved["compatibility"]["rows"][0];
        row["review_reason"]=Value::Null;
        row["decision"]=json!("unresolved");
        row["selected"]=Value::Null;
        unresolved["compatibility"]["decisions"]=json!({"unresolved":1});
        assert_eq!(validate(&unresolved,1,"report.json".into()).unwrap().unresolved,1);
    }
    #[test]
    fn rejects_inconsistent_or_unsupported_resolution(){
        for (key,value) in [("selected",json!({"district":"C"})),("review_reason",Value::Null),("boundary_candidates",json!([])),("decision",json!("rust_match"))]{
            let mut report=example();
            report["compatibility"]["rows"][0][key]=value;
            assert!(validate(&report,1,"report.json".into()).is_err(),"{key}");
        }
        let mut report=example();
        report["mismatches"][0]["index"]=json!(1);
        assert!(validate(&report,1,"report.json".into()).is_err());
        let mut report=example();
        report["compatibility"]["rows"][0]["python"]["category"]=json!("uzak");
        assert!(validate(&report,1,"report.json".into()).is_err());
        let mut report=example();
        report["compatibility"]["decisions"]["unexpected"]=json!(1);
        assert!(validate(&report,1,"report.json".into()).is_err());
    }
}
