//! Safe Rust port of Local Radar's deterministic core.
#![forbid(unsafe_code)]

pub mod text;

pub mod classify;
pub mod scoring;

pub mod places;
pub mod geo;

pub mod grid;
pub mod boundaries;
