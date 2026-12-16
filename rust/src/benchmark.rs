//! Repeatable in-process classification benchmark; synthetic data only.
use serde::{Deserialize,Serialize};
use std::time::Instant;
#[derive(Debug,Deserialize)]
pub struct Request {
    pub samples:Vec<[String;3]>,
    pub repeats:usize,
}
#[derive(Debug,Serialize)]
pub struct ResultData{
    pub samples:usize,
    pub elapsed_ms:Vec<f64>,
    pub outputs:Vec<(&'static str,&'static str)>,
}
pub fn classify(req:Request)->Result<ResultData,&'static str>{
    if req.samples.is_empty()||req.samples.len()>100_000||!(1..=20).contains(&req.repeats){
        return Err("benchmark requires 1–100000 samples and 1–20 repeats");
    }
    let run=||req.samples.iter().map(|a|crate::classify::siniflandir(&a[0],&a[1],&a[2])).collect::<Vec<_>>();
    std::hint::black_box(run());
    let mut elapsed_ms=Vec::with_capacity(req.repeats);
    let mut outputs=Vec::new();
    for _ in 0..req.repeats{
        let start=Instant::now();
        outputs=std::hint::black_box(run());
        elapsed_ms.push(start.elapsed().as_secs_f64()*1000.0);
    }
    Ok(ResultData{samples:req.samples.len(),elapsed_ms,outputs})
}

#[derive(Debug,Deserialize)]
pub struct PipelineRequest{
    pub request:serde_json::Value,
    pub repeats:usize,
}
#[derive(Debug,Serialize)]
pub struct PipelineResult{
    pub samples:usize,pub elapsed_ms:Vec<f64>,pub output:crate::pipeline::Prepared,
}
/// Measure only the preparation call; deserialize outside each timed interval.
pub fn prepare(req:PipelineRequest)->Result<PipelineResult,Box<dyn std::error::Error>>{
    let samples=req.request["cards"].as_array().ok_or("cards required")?.len();
    if !(1..=100_000).contains(&samples)||!(1..=20).contains(&req.repeats){return Err("invalid benchmark sample or repeat count".into());}
    let build=||serde_json::from_value::<crate::pipeline::Request>(req.request.clone());
    std::hint::black_box(crate::pipeline::prepare(build()?));
    let mut elapsed_ms=Vec::new();
    let mut output=None;
    for _ in 0..req.repeats{
        let input=build()?;
        let start=Instant::now();
        let value=std::hint::black_box(crate::pipeline::prepare(input));
        elapsed_ms.push(start.elapsed().as_secs_f64()*1000.0);
        output=Some(value);
    }
    Ok(PipelineResult{samples,elapsed_ms,output:output.ok_or("no runs")?})
}
