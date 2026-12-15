//! Deterministic rating, threshold and legacy sort semantics.
use crate::text::fold;
use serde::{Deserialize, Serialize};
use std::collections::HashMap;

const FOOD: &[&str] = &["Kebap & Et", "Restoran", "Hızlı Atıştırmalık", "Tatlı & Pastane", "Kafe & Kahvaltı"];
const TRAVEL: &[&str] = &["Gezi ve doğa", "Camiler", "Eğlence ve Sanat"];
const SHOP: &[&str] = &["Market, Fırın, Kasap", "Giyim, Teknoloji, Mağaza"];
const OTHER: &[&str] = &["Sağlık ve Bakım", "Ulaşım ve Araç", "Konaklama", "Banka ve ATM", "Kargo ve Posta", "Düğün ve Organizasyon", "Çiçekçi", "Evcil Hayvan", "Diğer hizmetler"];

/// Score for valid finite ratings and nonnegative review counts.
pub fn guvenilir_skor(puan: f64, oy: u64, min_oy: u64, puansiz: bool) -> f64 {
    if puansiz { return 0.0; }
    let w = min_oy.max(10) as f64;
    let n = oy as f64;
    let value = (n / (n + w)) * puan + (w / (n + w)) * 4.0;
    format!("{value:.3}").parse().expect("finite score")
}

/// Normalized category threshold.
#[derive(Clone, Copy, Debug, Serialize, Deserialize)]
pub struct Threshold {
    pub puan: f64,
    pub oy: u64,
    pub puansiz: bool,
}

/// Typed record for normalized Python pipeline output.
#[derive(Clone, Debug, Serialize, Deserialize)]
pub struct Record {
    #[serde(rename = "Yer")]
    pub name: String,
    #[serde(rename = "Bölüm")]
    pub section: String,
    #[serde(rename = "Grup")]
    pub group: String,
    #[serde(rename = "Puan")]
    pub rating: f64,
    #[serde(rename = "Yorum Sayısı")]
    pub reviews: u64,
    #[serde(rename = "Güvenilir Skor")]
    pub score: f64,
    #[serde(rename = "_puansiz")]
    pub unrated: bool,
    #[serde(flatten)]
    pub extra: serde_json::Map<String, serde_json::Value>,
}

fn section_group(record: &Record) -> (usize, &'static [&'static str], &str) {
    let group = if record.group.is_empty() { record.section.as_str() } else { record.group.as_str() };
    match record.section.as_str() {
        s if FOOD.contains(&s) => (0, FOOD, s),
        "Gezilecek yerler" => (1, TRAVEL, group),
        "Alışveriş" => (2, SHOP, group),
        _ => (3, OTHER, group),
    }
}

fn sort_key(record: &Record) -> (usize, usize, String) {
    let (index, groups, group) = section_group(record);
    (index, groups.iter().position(|g| *g == group).unwrap_or(groups.len()), fold(&record.name))
}

/// Filter and stably sort normalized records. The Python implementation sorts
/// by folded name before rating within each category; preserve that behavior.
pub fn esik_uygula(records: Vec<Record>, fallback: Threshold, thresholds: &HashMap<String, Threshold>) -> Vec<Record> {
    let mut result: Vec<_> = records.into_iter().filter(|record| {
        let (_, _, group) = section_group(record);
        let threshold = thresholds.get(group).copied().unwrap_or(fallback);
        if record.unrated { threshold.puansiz }
        else { record.rating >= threshold.puan && record.reviews >= threshold.oy }
    }).collect();
    result.sort_by(|a, b| sort_key(a).cmp(&sort_key(b))
        .then_with(|| a.unrated.cmp(&b.unrated))
        .then_with(|| b.rating.total_cmp(&a.rating))
        .then_with(|| b.reviews.cmp(&a.reviews))
        .then_with(|| b.score.total_cmp(&a.score)));
    result
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn score() {
        assert_eq!(guvenilir_skor(5.0, 90, 10, false), 4.9);
        assert_eq!(guvenilir_skor(5.0, 0, 0, false), 4.0);
        assert_eq!(guvenilir_skor(5.0, 90, 10, true), 0.0);
    }
}
