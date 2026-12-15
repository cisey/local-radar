//! Minimal CLI for deterministic Python/Rust parity tests.
#![forbid(unsafe_code)]

use local_radar::text::{fold, kapali_mi, populer_anahtar, tr_title};
use std::process::ExitCode;
use local_radar::{classify::siniflandir, scoring::{esik_uygula, guvenilir_skor, Record, Threshold}};
use serde::Deserialize;
use std::collections::HashMap;

#[derive(Deserialize)]
struct FilterRequest {
    records: Vec<Record>,
    fallback: Threshold,
    thresholds: HashMap<String, Threshold>,
}

fn json_operation(operation: &str, value: &str) -> Result<String, Box<dyn std::error::Error>> {
    Ok(match operation {
        "classify" => {
            let (ad, tur, fiyat): (String, String, String) = serde_json::from_str(value)?;
            serde_json::to_string(&siniflandir(&ad, &tur, &fiyat))?
        }
        "score" => {
            let (puan, oy, min_oy, puansiz): (f64, u64, u64, bool) = serde_json::from_str(value)?;
            serde_json::to_string(&guvenilir_skor(puan, oy, min_oy, puansiz))?
        }
        "filter" => {
            let request: FilterRequest = serde_json::from_str(value)?;
            serde_json::to_string(&esik_uygula(request.records, request.fallback, &request.thresholds))?
        }
        "food-alt" => {
            let (ad, tur, bolum): (String, String, String) = serde_json::from_str(value)?;
            serde_json::to_string(&local_radar::places::yemek_alt(&ad, &tur, &bolum))?
        }
        "non-food" => {
            let tur: String = serde_json::from_str(value)?;
            serde_json::to_string(&local_radar::places::yemek_disi_mi(&tur))?
        }
        "place-id" => {
            let link: String = serde_json::from_str(value)?;
            serde_json::to_string(&local_radar::places::yer_kimligi(&link))?
        }
        "dedup" => {
            let (records, reviews, link): (Vec<serde_json::Value>, String, String) = serde_json::from_str(value)?;
            serde_json::to_string(&local_radar::places::tekrarsiz(records, &reviews, &link)?)?
        }
        "coords" => {
            let link: String = serde_json::from_str(value)?;
            serde_json::to_string(&local_radar::geo::koordinat(&link))?
        }
        "distance" => {
            let (a, b): ((f64, f64), (f64, f64)) = serde_json::from_str(value)?;
            serde_json::to_string(&local_radar::geo::mesafe_km(a, b))?
        }
        "zoom" => {
            let (radius, lat): (f64, f64) = serde_json::from_str(value)?;
            serde_json::to_string(&local_radar::geo::zoom_sec(radius, lat))?
        }
        _ => return Err("unknown JSON operation".into()),
    })
}

fn main() -> ExitCode {
    let args: Vec<String> = std::env::args().collect();
    let [_, operation, value] = args.as_slice() else {
        eprintln!("Usage: local-radar <fold|title|closed|popular-key|classify|score|filter|food-alt|non-food|place-id|dedup|coords|distance|zoom> <text>");
        return ExitCode::from(2);
    };
    let result = match operation.as_str() {
        "fold" => fold(value),
        "title" => tr_title(value),
        "closed" => kapali_mi(value).to_string(),
        "popular-key" => populer_anahtar(value),
        "classify" | "score" | "filter" | "food-alt" | "non-food" | "place-id" | "dedup" | "coords" | "distance" | "zoom" => match json_operation(operation, value) {
            Ok(result) => result,
            Err(error) => {
                eprintln!("{error}");
                return ExitCode::from(2);
            }
        },
        _ => {
            eprintln!("Unknown operation: {operation}");
            return ExitCode::from(2);
        }
    };
    println!("{result}");
    ExitCode::SUCCESS
}
