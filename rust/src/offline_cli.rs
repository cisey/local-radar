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
        _=>return Err("unknown JSON operation".into()),
    })
}
