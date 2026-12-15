//! Minimal CLI for deterministic Python/Rust parity tests.
#![forbid(unsafe_code)]

use local_radar::text::{fold, kapali_mi, populer_anahtar, tr_title};
use std::process::ExitCode;

fn main() -> ExitCode {
    let args: Vec<String> = std::env::args().collect();
    let [_, operation, value] = args.as_slice() else {
        eprintln!("Usage: local-radar <fold|title|closed|popular-key> <text>");
        return ExitCode::from(2);
    };
    let result = match operation.as_str() {
        "fold" => fold(value),
        "title" => tr_title(value),
        "closed" => kapali_mi(value).to_string(),
        "popular-key" => populer_anahtar(value),
        _ => {
            eprintln!("Unknown operation: {operation}");
            return ExitCode::from(2);
        }
    };
    println!("{result}");
    ExitCode::SUCCESS
}
