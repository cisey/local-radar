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
        "staggered-grid" => {
            let (a,b,r,active): (f64,f64,f64,bool)=serde_json::from_str(value)?;
            serde_json::to_string(&local_radar::grid::izgara_noktalari(a,b,r,active))?
        }
        "expand-grid" => {
            let (areas,active): (Vec<local_radar::grid::Area>,bool)=serde_json::from_str(value)?;
            serde_json::to_string(&local_radar::grid::izgara_genislet(&areas,active))?
        }
        "root-zoom" => {
            let areas: Vec<local_radar::grid::Area>=serde_json::from_str(value)?;
            serde_json::to_string(&local_radar::grid::kok_seviye(&areas))?
        }
        "root-tiles" => {
            let (areas,t): (Vec<local_radar::grid::Area>,i32)=serde_json::from_str(value)?;
            serde_json::to_string(&local_radar::grid::kok_kareleri(&areas,t)?)?
        }
        "split-tile" => {
            let tile: local_radar::grid::Tile=serde_json::from_str(value)?;
            serde_json::to_string(&local_radar::grid::kare_bol(tile))?
        }
        "fixed-grid" => {
            let (areas,width): (Vec<local_radar::grid::Area>,f64)=serde_json::from_str(value)?;
            serde_json::to_string(&local_radar::grid::sabit_izgara_hucreleri(&areas,width)?)?
        }
        "estimate-searches" => {
            let (areas,keywords,width): (Vec<local_radar::grid::Area>,i64,f64)=serde_json::from_str(value)?;
            serde_json::to_string(&local_radar::grid::arama_sayisi_tahmini(&areas,keywords,width)?)?
        }
        "boundaries" => {
            let data: local_radar::boundaries::Overpass=serde_json::from_str(value)?;
            serde_json::to_string(&local_radar::boundaries::sinirlari_isle(data))?
        }
        "neighborhood" => {
            let (lat,lon,boundaries): (f64,f64,Vec<local_radar::boundaries::Boundary>)=serde_json::from_str(value)?;
            serde_json::to_string(&local_radar::boundaries::sinirdan_mahalle(lat,lon,&boundaries))?
        }
        _ => return local_radar::offline_cli::run(operation,value),
    })
}

fn main() -> ExitCode {
    let args: Vec<String> = std::env::args().collect();
    let input;
    let (operation,value) = match args.as_slice() {
        [_,op,flag,path] if flag == "--file" => {
            match std::fs::read_to_string(path) {
                Ok(data) => { input = data.strip_prefix('\u{feff}').unwrap_or(&data).to_owned(); (op,&input) }
                Err(error) => { eprintln!("{error}"); return ExitCode::from(2); }
            }
        }
        [_,op,value] => (op,value),
        [_,op] => {
            use std::io::Read;
            let mut data=String::new();
            if let Err(error)=std::io::stdin().read_to_string(&mut data){eprintln!("{error}");return ExitCode::from(2);}
            input=data;
            (op,&input)
        }
        _ => {
        eprintln!("Usage: local-radar <fold|title|closed|popular-key|classify|score|filter|food-alt|non-food|place-id|dedup|coords|distance|zoom|staggered-grid|expand-grid|root-zoom|root-tiles|split-tile|fixed-grid|estimate-searches|boundaries|neighborhood|rating-parse|card-info|prepare|export-json|export-csv|export-kml|district-key|district-assign|pool-merge|guide-data|guide-html|bundle|bundle-check|import-bundle|queue-run|capture-bundle|popular-html|guide-extract|benchmark-classify|native-plan|native-capture|driver-status|district-audit|benchmark-prepare|prepare-audit|atlas-preview|atlas-index-preview|district-report|district-review|district-compat|native-resume|native-recover|adaptive-review|detail-merge|detail-report|native-details|adaptive-seed|adaptive-next|adaptive-chain|adaptive-merge|adaptive-chain-merge> [text or stdin or --file PATH]");
        return ExitCode::from(2);
        }
    };
    let result = match operation.as_str() {
        "fold" => fold(value),
        "title" => tr_title(value),
        "closed" => kapali_mi(value).to_string(),
        "popular-key" => populer_anahtar(value),
        "classify" | "score" | "filter" | "food-alt" | "non-food" | "place-id" | "dedup" | "coords" | "distance" | "zoom" | "staggered-grid" | "expand-grid" | "root-zoom" | "root-tiles" | "split-tile" | "fixed-grid" | "estimate-searches" | "boundaries" | "neighborhood" | "rating-parse" | "card-info" | "prepare" | "export-json" | "export-csv" | "export-kml" | "district-key" | "district-assign" | "pool-merge" | "guide-data" | "guide-html" | "bundle" | "bundle-check" | "import-bundle" | "queue-run" | "capture-bundle" | "popular-html" | "guide-extract" | "benchmark-classify" | "native-plan" | "native-capture" | "driver-status" | "district-audit" | "benchmark-prepare" | "prepare-audit" | "atlas-preview" | "atlas-index-preview" | "district-report" | "district-review" | "district-compat" | "native-resume" | "native-recover" | "adaptive-review" | "detail-merge" | "detail-report" | "native-details" | "adaptive-seed" | "adaptive-next" | "adaptive-chain" | "adaptive-merge" | "adaptive-chain-merge" => match json_operation(operation, value) {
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
