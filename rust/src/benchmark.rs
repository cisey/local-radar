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
