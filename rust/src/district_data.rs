//! Local geoBoundaries ADM1/ADM2 GeoJSON loader and read-only assignment audit.
//! Valid Polygon/MultiPolygon input only; no GEOS topology repair or downloads.
use crate::{boundaries::{Point,Ring,icinde_mi},district::{self,Polygon,District,Assignment}};
use serde::{Deserialize,Serialize};
use serde_json::Value;
use std::{collections::{BTreeMap,HashMap},path::{Path,PathBuf}};
type Error=Box<dyn std::error::Error>;

fn read(path:&Path)->Result<Value,Error>{
    let data=std::fs::read_to_string(path)?;
    Ok(serde_json::from_str(data.strip_prefix('\u{feff}').unwrap_or(&data))?)
}
fn array(v:&Value)->Result<&Vec<Value>,Error>{v.as_array().ok_or_else(||"expected GeoJSON array".into())}
fn ring(v:&Value)->Result<Ring,Error>{
    let r=array(v)?.iter().map(|c|{
        let lon=c[0].as_f64().ok_or("longitude missing")?;
        let lat=c[1].as_f64().ok_or("latitude missing")?;
        Ok::<Point,Error>((lat,lon))
    }).collect::<Result<Ring,_>>()?;
    if !district::ring_valid(&r){return Err("invalid or unclosed GeoJSON ring".into());}
    Ok(r)
}
fn polygon(v:&Value)->Result<Polygon,Error>{
    let rings=array(v)?;
    let outer=ring(rings.first().ok_or("empty polygon")?)?;
    let holes=rings.iter().skip(1).map(ring).collect::<Result<Vec<_>,_>>()?;
    Ok(Polygon{outer,holes})
}
fn features(value:&Value)->Result<Vec<District>,Error>{
    if value["type"]!="FeatureCollection"{return Err("expected GeoJSON FeatureCollection".into());}
    let mut out=Vec::new();
    for f in array(&value["features"])?{
        let name=f["properties"]["shapeName"].as_str().filter(|s|!s.trim().is_empty()).ok_or("missing shapeName")?;
        let g=&f["geometry"];
        let polygons=match g["type"].as_str(){
            Some("Polygon")=>vec![polygon(&g["coordinates"])?],
            Some("MultiPolygon")=>array(&g["coordinates"])?.iter().map(polygon).collect::<Result<_,_>>()?,
            _=>return Err(format!("unsupported geometry for {name}").into()),
        };
        if polygons.is_empty(){return Err("empty multipolygon".into());}
        out.push(District{province:String::new(),district:name.to_owned(),polygons});
    }
    if out.is_empty(){return Err("empty boundary collection".into());}
    Ok(out)
}
#[derive(Clone,Copy)]
struct Bounds{south:f64,west:f64,north:f64,east:f64}
impl Bounds{
    fn of(d:&District)->Self{
        let mut b=Self{south:f64::INFINITY,west:f64::INFINITY,north:f64::NEG_INFINITY,east:f64::NEG_INFINITY};
        for &(lat,lon) in d.polygons.iter().flat_map(|p|&p.outer){
            b.south=b.south.min(lat);b.north=b.north.max(lat);b.west=b.west.min(lon);b.east=b.east.max(lon);
        }
        b
    }
    fn lower(self,p:Point)->f64{
        let near=(p.0.clamp(self.south,self.north),p.1.clamp(self.west,self.east));
        let(a,b)=(district::project(p),district::project(near));
        (a.0-b.0).hypot(a.1-b.1)
    }
}
struct Index{districts:Vec<District>,bounds:Vec<Bounds>}
impl Index{
    fn new(districts:Vec<District>)->Self{
        let bounds=districts.iter().map(Bounds::of).collect();
        Self{districts,bounds}
    }
    /// Bounding-box lower bound prunes expensive segment comparisons.
    /// Strict interior precedes boundary contact; remaining ties use source order.
    fn nearest(&self,p:Point)->Option<(&District,f64)>{
        if !district::valid(p){return None;}
        let mut candidates:Vec<_>=self.bounds.iter().enumerate().map(|(i,b)|(i,b.lower(p))).collect();
        candidates.sort_by(|a,b|a.1.total_cmp(&b.1).then(a.0.cmp(&b.0)));
        let mut best:Option<(usize,f64,bool)>=None;
        for (i,lower) in candidates{
            if best.is_some_and(|(_,d,_)|lower>d+1e-7){break;}
            let distance=self.districts[i].polygons.iter().map(|poly|district::polygon_distance(p,poly)).fold(f64::INFINITY,f64::min);
            let interior=distance==0.0&&self.districts[i].polygons.iter().any(|poly|district::strictly_contains(p,poly));
            if best.is_none_or(|(old,d,old_inside)|distance<d||(distance==d&&(interior&&!old_inside||(interior==old_inside&&i<old)))){best=Some((i,distance,interior));}
        }
        best.map(|(i,d,_)|(&self.districts[i],d))
    }
    /// Report all candidates within the numerical tolerance of the selected
    /// distance. This is diagnostic only; it does not change the assignment.
    fn near_ties(&self,p:Point,selected:f64)->Vec<(&District,f64)>{
        let limit=selected+0.01;
        let mut result=Vec::new();
        for (index,bounds) in self.bounds.iter().enumerate(){
            if bounds.lower(p)>limit+1e-7{continue;}
            let d=&self.districts[index];
            let distance=d.polygons.iter().map(|poly|district::polygon_distance(p,poly)).fold(f64::INFINITY,f64::min);
            if distance<=limit{result.push((d,distance));}
        }
        result
    }
}
fn crosses(r:&[Point],lat:f64,out:&mut Vec<f64>){
    for w in r.windows(2){
        let ((a,x),(b,y))=(w[0],w[1]);
        if (a>lat)!=(b>lat){out.push(x+(y-x)*(lat-a)/(b-a));}
    }
}
/// Find a strict interior point on a horizontal scanline, respecting holes.
/// Not identical to GEOS representative_point; invalid topology is not repaired.
fn representative(d:&District)->Result<Point,Error>{
    let mut best:Option<(Point,f64)>=None;
    for p in &d.polygons{
        let mut ys:Vec<_>=p.outer.iter().chain(p.holes.iter().flatten()).map(|x|x.0).collect();
        ys.sort_by(f64::total_cmp);ys.dedup();
        if ys.len()<2{continue;}
        let mid=(ys[0]+ys[ys.len()-1])/2.0;
        let mut levels:Vec<_>=ys.windows(2).map(|w|(w[0]+w[1])/2.0).collect();
        levels.sort_by(|a,b|(a-mid).abs().total_cmp(&(b-mid).abs()));
        for lat in levels.into_iter().take(32){
            let mut xs=Vec::new();
            crosses(&p.outer,lat,&mut xs);
            for h in &p.holes{crosses(h,lat,&mut xs);}
            xs.sort_by(f64::total_cmp);
            for pair in xs.windows(2){
                let width=pair[1]-pair[0];
                if width<=0.0||best.is_some_and(|(_,w)|width<=w){continue;}
                let lon=(pair[0]+pair[1])/2.0;
                if icinde_mi(lat,lon,&p.outer)&&!p.holes.iter().any(|h|icinde_mi(lat,lon,h)){
                    best=Some(((lat,lon),width));
                }
            }
            if best.is_some(){break;}
        }
    }
    best.map(|(p,_)|p).ok_or_else(||format!("no interior point for {}",d.district).into())
}
#[derive(Debug,Deserialize)]
pub struct Request{
    pub adm1:PathBuf,pub adm2:PathBuf,pub records:PathBuf,
    #[serde(default)] pub site_names:BTreeMap<String,Vec<String>>,
}
#[derive(Debug,Serialize)]
pub struct BoundaryCandidate{
    pub province:String,pub district:String,pub distance_m:f64,
}
#[derive(Debug,Serialize)]
pub struct Row{
    pub index:usize,pub name:String,pub assignment:Option<Assignment>,
    pub latitude:Option<f64>,pub longitude:Option<f64>,
    pub source_province:Option<String>,pub source_district:Option<String>,
    pub comparison:&'static str,
    pub boundary_distance_m:Option<f64>,
    pub review_reason:Option<&'static str>,
    pub boundary_candidates:Vec<BoundaryCandidate>,
}
#[derive(Debug,Serialize)]
pub struct Report{pub provinces:usize,pub districts:usize,pub counts:BTreeMap<String,usize>,pub comparison_counts:BTreeMap<String,usize>,pub rows:Vec<Row>}
fn number(v:&Value)->Option<f64>{v.as_f64().or_else(||v.as_str()?.trim().parse().ok()).filter(|x|x.is_finite())}
fn label(v:&Value)->Option<String>{
    v.as_str().map(str::trim).filter(|s|!s.is_empty()&&!matches!(district::fold(s).as_str(),"bilinmiyor"|"unknown")).map(str::to_owned)
}
fn compare_source(province:Option<&str>,name:Option<&str>,assignment:Option<&Assignment>,review_reason:Option<&str>)->&'static str{
    let Some(a)=assignment else{return "missing_coordinates"};
    if review_reason.is_some(){return "boundary_uncertain_review";}
    // Proximity is not containment. Do not infer a wrong district from a nearest polygon.
    if a.category!="ic"{return "outside_boundary_review";}
    if let Some(p)=province{
        if district::fold(p)!=district::fold(&a.province){return "province_mismatch";}
    }
    if let Some(d)=name{
        if district::ilce_anahtar(&a.province,d)!=district::ilce_anahtar(&a.province,&a.district){
            return "district_mismatch";
        }
        return if province.is_some(){"match"}else{"district_match_province_unknown"};
    }
    if province.is_some(){"province_match_district_unknown"}else{"source_unknown"}
}
/// Audit normalized records or guide O/I data, without changing either file.
pub fn audit(req:Request)->Result<Report,Error>{
    let provinces=Index::new(features(&read(&req.adm1)?)?);
    let mut districts=features(&read(&req.adm2)?)?;
    for d in &mut districts{
        let point=representative(d)?;
        let (province,_)=provinces.nearest(point).ok_or("no province for district")?;
        d.province=province.district.clone();
    }
    let index=Index::new(districts);
    let mut site=HashMap::new();
    let mut province_names=HashMap::new();
    for (p,ds) in req.site_names{
        province_names.insert(district::fold(&p),p.clone());
        for d in ds{site.insert(district::ilce_anahtar(&p,&d),(p.clone(),d));}
    }
    let data=read(&req.records)?;
    let input=if let Some(rows)=data.as_array(){rows}else{array(&data["I"])?};
    let mut counts=BTreeMap::from([("ic".into(),0),("yakin".into(),0),("orta".into(),0),("uzak".into(),0),("koordinat_yok".into(),0)]);
    let mut rows=Vec::with_capacity(input.len());
    let mut comparison_counts=BTreeMap::new();
    let file_province=label(&data["il"]).or_else(||label(&data["İl"]));
    for (i,r) in input.iter().enumerate(){
        let point=number(r.get("Enlem").unwrap_or(&r["e"])).zip(number(r.get("Boylam").unwrap_or(&r["b"])));
        let nearest=point.and_then(|p|index.nearest(p));
        let boundary_distance_m=nearest.zip(point).map(|((d,_),p)|d.polygons.iter().map(|poly|district::boundary_distance(p,poly)).fold(f64::INFINITY,f64::min));
        // Keep the legacy assignment and category intact for strict differential
        // testing. Separate review status flags numerical sensitivity, not GPS accuracy.
        let review_reason=nearest.and_then(|(_,m)|{
            if boundary_distance_m.is_some_and(|distance|distance<=0.01){Some("within_1cm_of_boundary")}
            else if (m-250.0).abs()<=0.01||(m-1000.0).abs()<=0.01{Some("within_1cm_of_distance_threshold")}
            else{None}
        });
        let display_names=|d:&District|{
            site.get(&district::ilce_anahtar(&d.province,&d.district)).cloned().unwrap_or_else(||(province_names.get(&district::fold(&d.province)).cloned().unwrap_or_else(||d.province.clone()),d.district.clone()))
        };
        let boundary_candidates=if let (Some(_),Some((_,m)),Some(p))=(review_reason,nearest,point){
            index.near_ties(p,m).into_iter().map(|(d,distance_m)|{
                let (province,district)=display_names(d);
                BoundaryCandidate{province,district,distance_m}
            }).collect()
        }else{Vec::new()};
        let assignment=nearest.map(|(d,m)|{
            let (province,district)=display_names(d);
            Assignment{province,district,distance_m:m,category:if m==0.0{"ic"}else if m<=250.0{"yakin"}else if m<=1000.0{"orta"}else{"uzak"}}
        });
        *counts.entry(assignment.as_ref().map_or("koordinat_yok",|a|a.category).to_owned()).or_default()+=1;
        let source_province=label(&r["İl"]).or_else(||label(&r["il"])).or_else(||file_province.clone());
        let source_district=label(&r["İlçe"]).or_else(||label(&r["c"]));
        let comparison=compare_source(source_province.as_deref(),source_district.as_deref(),assignment.as_ref(),review_reason);
        *comparison_counts.entry(comparison.to_owned()).or_default()+=1;
        rows.push(Row{index:i,name:r.get("Yer").unwrap_or(&r["n"]).as_str().unwrap_or("").to_owned(),assignment,latitude:point.filter(|p|district::valid(*p)).map(|p|p.0),longitude:point.filter(|p|district::valid(*p)).map(|p|p.1),source_province,source_district,comparison,boundary_distance_m,review_reason,boundary_candidates});
    }
    Ok(Report{provinces:provinces.districts.len(),districts:index.districts.len(),counts,comparison_counts,rows})
}

#[derive(Debug,Deserialize)]
pub struct ExportRequest{
    pub request:Request,
    pub output:PathBuf,
}
#[derive(Debug,Serialize)]
pub struct ExportSummary{
    pub output:PathBuf,
    pub provinces:usize,
    pub districts:usize,
    pub records:usize,
    pub counts:BTreeMap<String,usize>,
    pub comparison_counts:BTreeMap<String,usize>,
}
/// Save a new report only; never overwrite an existing file, including sources.
pub fn export(req:ExportRequest)->Result<ExportSummary,Error>{
    use std::io::Write;
    if req.output.exists(){return Err("report already exists; choose a new file".into());}
    let parent=req.output.parent().filter(|p|!p.as_os_str().is_empty()).unwrap_or_else(||Path::new("."));
    if !parent.is_dir(){return Err("report parent directory not found".into());}
    let report=audit(req.request)?;
    let mut temp=tempfile::NamedTempFile::new_in(parent)?;
    serde_json::to_writer_pretty(&mut temp,&report)?;
    temp.write_all(b"\n")?;
    temp.as_file().sync_all()?;
    temp.persist_noclobber(&req.output).map_err(|e|e.error)?;
    Ok(ExportSummary{output:req.output,provinces:report.provinces,districts:report.districts,records:report.rows.len(),counts:report.counts,comparison_counts:report.comparison_counts})
}
/// Prepare a local request from the GUI's boundary directory and file picker.
pub fn desktop_request(boundaries:&Path,records:&Path,site_names:Option<&Path>,output:PathBuf)->Result<ExportRequest,Error>{
    let adm1=boundaries.join("ADM1.geojson");
    let adm2=boundaries.join("ADM2.geojson");
    if !adm1.is_file()||!adm2.is_file(){return Err("ADM1.geojson ve ADM2.geojson bulunamadı.".into());}
    if !records.is_file(){return Err("Mekân JSON dosyası bulunamadı.".into());}
    let site_names=if let Some(path)=site_names{serde_json::from_value(read(path)?)?}else{BTreeMap::new()};
    Ok(ExportRequest{request:Request{adm1,adm2,records:records.to_path_buf(),site_names},output})
}

/// Read-only review output, kept separate from the strict assignment algorithm.
/// One self-contained HTML file, no scripts, network requests or source changes.
pub fn export_review(req:ExportRequest)->Result<ExportSummary,Error>{
    use std::io::Write;
    let report=audit(req.request)?;
    let parent=req.output.parent().filter(|p|!p.as_os_str().is_empty()).unwrap_or_else(||Path::new("."));
    if !parent.is_dir(){return Err("review parent directory not found".into());}
    if req.output.exists(){return Err("review already exists; choose a new file".into());}
    let html=review_html(&report);
    let mut temp=tempfile::NamedTempFile::new_in(parent)?;
    temp.write_all(html.as_bytes())?;
    temp.as_file().sync_all()?;
    temp.persist_noclobber(&req.output).map_err(|e|e.error)?;
    Ok(ExportSummary{output:req.output,provinces:report.provinces,districts:report.districts,records:report.rows.len(),counts:report.counts,comparison_counts:report.comparison_counts})
}
fn review_html(report:&Report)->String{
    use std::fmt::Write;
    use crate::storage::escape;
    let mut html=String::from(r#"<!doctype html><html lang="tr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'"><title>Local Radar · İlçe inceleme</title><style>body{font:16px system-ui,sans-serif;margin:24px;color:#20252b;background:#f8f8f5}main{max-width:1200px;margin:auto}table{border-collapse:collapse;width:100%;background:white}th,td{padding:9px;border-bottom:1px solid #ddd;text-align:left;vertical-align:top}th{background:#e8ebe8}td{overflow-wrap:anywhere}summary{cursor:pointer}small{color:#50565c}.scroll{overflow:auto}h1{font-size:25px}h2{font-size:19px}li{margin:4px 0}</style></head><body><main><h1>İlçe sınırı inceleme raporu</h1><p>Salt okunur denetim. Sınır yakınlığı doğru işletme konumunu kanıtlamaz; aday ilçeler otomatik düzeltme değildir. Kaynak dosyalar değiştirilmez.</p>"#);
    let _=write!(html,"<p>{} il · {} ilçe · {} kayıt</p><ul>",report.provinces,report.districts,report.rows.len());
    let groups=[
        ("boundary_uncertain_review","Sınır / mesafe eşiği belirsiz"),
        ("province_mismatch","İl uyuşmazlığı"),
        ("district_mismatch","İlçe uyuşmazlığı"),
        ("outside_boundary_review","Sınır dışında"),
        ("missing_coordinates","Koordinat yok / geçersiz"),
        ("district_match_province_unknown","İlçe aynı, kaynak il yok"),
        ("province_match_district_unknown","İl aynı, kaynak ilçe yok"),
        ("source_unknown","Kaynak il / ilçe yok"),
        ("match","İl ve ilçe eşleşiyor"),
    ];
    for (key,title) in groups{
        let _=write!(html,"<li>{}: {}</li>",title,report.comparison_counts.get(key).copied().unwrap_or(0));
    }
    html.push_str("</ul>");
    for (key,title) in groups{
        if key=="match"{continue;}
        let rows:Vec<_>=report.rows.iter().filter(|r|r.comparison==key).collect();
        if rows.is_empty(){continue;}
        let _=write!(html,"<details {}><summary>{} ({})</summary><div class=\"scroll\"><table><thead><tr><th>Kayıt / sıra (0 tabanlı)</th><th>Koordinat</th><th>Kaynak</th><th>Rust ataması</th><th>Adaylar ve gerekçe</th></tr></thead><tbody>",if key=="boundary_uncertain_review"{"open"}else{""},title,rows.len());
        for row in rows{
            let coords=row.latitude.zip(row.longitude).map(|(lat,lon)|format!("{lat:.7}, {lon:.7}")).unwrap_or_else(||"—".into());
            let source=format!("{} / {}",row.source_province.as_deref().unwrap_or("—"),row.source_district.as_deref().unwrap_or("—"));
            let assigned=row.assignment.as_ref().map(|a|format!("{} / {} · {:.3} m · {}",a.province,a.district,a.distance_m,a.category)).unwrap_or_else(||"—".into());
            let reason=match row.review_reason{Some("within_1cm_of_boundary")=>"Sınıra 1 cm veya daha yakın",Some("within_1cm_of_distance_threshold")=>"250/1000 m eşiğine 1 cm veya daha yakın",_=>"—"};
            let _=write!(html,"<tr><td>{}<br><small>{}</small></td><td>{}</td><td>{}</td><td>{}</td><td>{}",escape(&row.name),row.index,coords,escape(&source),escape(&assigned),reason);
            for c in &row.boundary_candidates{
                let _=write!(html,"<br>{} / {} · {:.3} m",escape(&c.province),escape(&c.district),c.distance_m);
            }
            html.push_str("</td></tr>");
        }
        html.push_str("</tbody></table></div></details>");
    }
    html.push_str("</main></body></html>");
    html
}
