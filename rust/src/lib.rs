//! Safe Rust port of Local Radar's deterministic core.
#![forbid(unsafe_code)]

pub mod text;

pub mod classify;
pub mod scoring;

pub mod places;
pub mod geo;

pub mod grid;
pub mod boundaries;

pub mod parsing;
pub mod pipeline;
pub mod storage;
pub mod offline_cli;

pub mod district;
pub mod pool;
pub mod guide;

pub mod bundle;
pub mod excel;

pub mod manual;
pub mod legacy_import;

pub mod desktop_request;
pub mod job_queue;

pub mod capture_bridge;

pub mod popular;

pub mod benchmark;

pub mod native_capture;

pub mod district_data;

pub mod atlas_preview;

pub mod desktop_preferences;

pub mod adaptive_review;

pub mod detail_import;

pub mod queue_schedule;

pub mod adaptive_stage;

pub mod notification;

pub mod civil_date;

pub mod district_compat;
