//! Transitional local process boundary: existing Python capture -> Rust export.
//! The caller explicitly selects either a local fixture or live capture.
use crate::{bundle,legacy_import};
use serde::Deserialize;
use std::{path::PathBuf,process::{Command,Stdio}};

#[derive(Debug,Deserialize)]
pub struct Request{
    pub python:PathBuf,
    pub bridge_script:PathBuf,
    pub capture_config:PathBuf,
    pub workspace:PathBuf,
    pub fixture:Option<PathBuf>,
    #[serde(default)] pub allow_live:bool,
    #[serde(default)] pub resume:bool,
    pub manual_path:Option<PathBuf>,
    pub bundle:bundle::Request,
}

/// Run the isolated capture helper without a shell. A successful capture is
/// the only input to the Rust export. Failed/stopped capture is not published.
pub fn run(req:Request)->Result<bundle::Summary,Box<dyn std::error::Error>>{
    if req.fixture.is_some()==req.allow_live{
        return Err("select exactly one mode: fixture or explicitly authorized live capture".into());
    }
    if req.bundle.output_dir.exists(){return Err("output directory already exists".into());}
    let mut child=Command::new(&req.python);
    child.arg(&req.bridge_script).arg("--config").arg(&req.capture_config).arg("--workspace").arg(&req.workspace);
    if let Some(fixture)=&req.fixture{child.arg("--fixture").arg(fixture);}
    else{child.arg("--live");}
    if req.resume{child.arg("--resume");}
    let status=child.env("PYTHONUTF8","1").env("PYTHONIOENCODING","utf-8")
        .stdin(Stdio::null()).stdout(Stdio::null()).stderr(Stdio::inherit()).status()?;
    if !status.success(){return Err(format!("capture failed ({status}); inspect the workspace; no bundle was generated").into());}
    legacy_import::run(legacy_import::Request{
        raw_path:req.workspace.join("capture.json"),manual_path:req.manual_path,bundle:req.bundle
    })
}
