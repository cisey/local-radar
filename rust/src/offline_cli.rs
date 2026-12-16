//! JSON operations for the offline pipeline and exports.
use crate::{parsing,pipeline,storage};
use serde_json::Value;

pub fn run(op:&str,input:&str)->Result<String,Box<dyn std::error::Error>>{
    Ok(match op{
        "rating-parse"=>{
            let (stars,text):(String,String)=serde_json::from_str(input)?;
            serde_json::to_string(&parsing::puan_oy(&stars,&text))?
        }
        "card-info"=>{
            let text:String=serde_json::from_str(input)?;
            serde_json::to_string(&parsing::bilgi_ayikla(&text))?
        }
        "prepare"=>serde_json::to_string(&pipeline::prepare(serde_json::from_str(input)?))?,
        "export-json"|"export-csv"|"export-kml"=>{
            let records:Vec<Value>=serde_json::from_str(input)?;
            match op{
                "export-json"=>serde_json::to_string(&storage::json_rows(&records,storage::POOL_FIELDS))?,
                "export-csv"=>serde_json::to_string(&storage::csv_text(&records,storage::FIELDS))?,
                _=>serde_json::to_string(&storage::kml_text(&records))?,
            }
        }
        "district-key"=>{
            let (p,d):(String,String)=serde_json::from_str(input)?;
            serde_json::to_string(&crate::district::ilce_anahtar(&p,&d))?
        }
        "district-assign"=>{
            let (point,districts):(crate::boundaries::Point,Vec<crate::district::District>)=serde_json::from_str(input)?;
            serde_json::to_string(&crate::district::assign(point,&districts)?)?
        }
        "pool-merge"=>serde_json::to_string(&crate::pool::merge(serde_json::from_str(input)?)?)?,
        "guide-data"=>serde_json::to_string(&crate::guide::prepare(serde_json::from_str(input)?)?)?,
        "guide-html"=>serde_json::to_string(&crate::guide::render(serde_json::from_str(input)?)?)?,
        "bundle"=>serde_json::to_string(&crate::bundle::run(serde_json::from_str(input)?)?)?,
        "bundle-check"=>serde_json::to_string(&crate::bundle::check(&serde_json::from_str::<std::path::PathBuf>(input)?)?)?,
        "import-bundle"=>serde_json::to_string(&crate::legacy_import::run(serde_json::from_str(input)?)?)?,
        "queue-run"=>serde_json::to_string(&crate::job_queue::run(serde_json::from_str(input)?)?)?,
        "capture-bundle"=>serde_json::to_string(&crate::capture_bridge::run(serde_json::from_str(input)?)?)?,
        "popular-html"=>serde_json::to_string(&crate::popular::render(serde_json::from_str(input)?))?,
        "guide-extract"=>serde_json::to_string(&crate::guide::extract(input)?)?,
        "benchmark-classify"=>serde_json::to_string(&crate::benchmark::classify(serde_json::from_str(input)?)?)?,
        "native-plan"=>serde_json::to_string(&crate::native_capture::plan(serde_json::from_str(input)?)?)?,
        "native-capture"=>serde_json::to_string(&crate::native_capture::run(serde_json::from_str(input)?)?)?,
        "driver-status"=>serde_json::to_string(&crate::native_capture::driver_status(&serde_json::from_str::<String>(input)?)?)?,
        "district-audit"=>serde_json::to_string(&crate::district_data::audit(serde_json::from_str(input)?)?)?,
        "benchmark-prepare"=>serde_json::to_string(&crate::benchmark::prepare(serde_json::from_str(input)?)?)?,
        "prepare-audit"=>serde_json::to_string(&crate::pipeline::prepare_audit(serde_json::from_str(input)?))?,
        "atlas-preview"=>serde_json::to_string(&crate::atlas_preview::merge(serde_json::from_str(input)?)?)?,
        "atlas-index-preview"=>serde_json::to_string(&crate::atlas_preview::index_preview(serde_json::from_str(input)?)?)?,
        "district-report"=>serde_json::to_string(&crate::district_data::export(serde_json::from_str(input)?)?)?,
        "district-review"=>serde_json::to_string(&crate::district_data::export_review(serde_json::from_str(input)?)?)?,
        "district-compat"=>serde_json::to_string(&crate::district_compat::run(serde_json::from_str(input)?)?)?,
        "native-resume"=>serde_json::to_string(&crate::native_capture::resume(serde_json::from_str(input)?)?)?,
        "native-recover"=>serde_json::to_string(&crate::native_capture::recover(serde_json::from_str(input)?)?)?,
        "adaptive-review"=>serde_json::to_string(&crate::adaptive_review::review(serde_json::from_str(input)?)?)?,
        "detail-merge"=>serde_json::to_string(&crate::detail_import::merge(serde_json::from_str(input)?)?)?,
        "detail-report"=>serde_json::to_string(&crate::detail_import::export(serde_json::from_str(input)?)?)?,
        "native-details"=>serde_json::to_string(&crate::native_capture::capture_details(serde_json::from_str(input)?)?)?,
        "adaptive-seed"=>serde_json::to_string(&crate::adaptive_stage::seed(&serde_json::from_str(input)?)?)?,
        "adaptive-next"=>serde_json::to_string(&crate::adaptive_stage::next(serde_json::from_str(input)?)?)?,
        "adaptive-chain"=>serde_json::to_string(&crate::adaptive_stage::chain(serde_json::from_str(input)?)?)?,
        "adaptive-merge"=>serde_json::to_string(&crate::desktop_request::merge_adaptive(serde_json::from_str(input)?)?)?,
        "adaptive-chain-merge"=>serde_json::to_string(&crate::desktop_request::merge_adaptive_chain(serde_json::from_str(input)?)?)?,
        _=>return Err("unknown JSON operation".into()),
    })
}
