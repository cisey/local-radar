//! Offline district assignment against pre-associated, valid ADM2 polygons.
//! Input is (latitude, longitude), with outer and inner rings preserved.
//! No boundary download, GEOS buffer repair, or ADM1 association is performed here.
use serde::{Deserialize,Serialize};
use crate::boundaries::{Point,Ring,icinde_mi};

#[derive(Debug,Deserialize)]
pub struct Polygon { pub outer:Ring, #[serde(default)] pub holes:Vec<Ring> }
#[derive(Debug,Deserialize)]
pub struct District { pub province:String, pub district:String, pub polygons:Vec<Polygon> }
#[derive(Debug,Serialize)]
pub struct Assignment { pub province:String,pub district:String,pub distance_m:f64,pub category:&'static str }

/// Original Turkish district key, distinct from general text fold.
pub fn fold(s:&str)->String{
    s.chars().flat_map(|c|match c{
        'İ'|'I'|'ı'=>'i'.to_lowercase(),
        'Ğ'|'ğ'=>'g'.to_lowercase(),'Ü'|'ü'=>'u'.to_lowercase(),
        'Ş'|'ş'=>'s'.to_lowercase(),'Ö'|'ö'=>'o'.to_lowercase(),
        'Ç'|'ç'=>'c'.to_lowercase(),'â'|'Â'=>'a'.to_lowercase(),
        'î'=>'i'.to_lowercase(),'û'=>'u'.to_lowercase(),
        _=>c.to_lowercase()
    }).filter(char::is_ascii_alphanumeric).collect()
}
pub fn ilce_anahtar(province:&str,district:&str)->String{
    let p=fold(province);
    let d=fold(district);
    let d=match d.as_str(){"princeislands"=>"adalar","imbros"=>"gokceada","karakeceli"=>"karakecili","gedizmerkez"=>"gediz",_=>&d};
    let d=d.strip_suffix("district").unwrap_or(d);
    let d=if d==p||d.contains("merkez"){"merkez"}else{d};
    format!("{p}|{d}")
}
pub(crate) fn valid(p:Point)->bool{p.0.is_finite()&&p.1.is_finite()&&p.0.abs()<=90.0&&p.1.abs()<=180.0}
pub(crate) fn project((lat,lon):Point)->Point{(lon*111320.0*39.0_f64.to_radians().cos(),lat*110574.0)}
fn segment_distance(p:Point,a:Point,b:Point)->f64{
    let (p,a,b)=(project(p),project(a),project(b));
    let dx=b.0-a.0;let dy=b.1-a.1;
    let denom=dx*dx+dy*dy;
    let t=if denom==0.0{0.0}else{((p.0-a.0)*dx+(p.1-a.1)*dy)/denom}.clamp(0.0,1.0);
    (p.0-a.0-t*dx).hypot(p.1-a.1-t*dy)
}
fn distance(p:Point,ring:&[Point])->f64{
    ring.windows(2).map(|w|segment_distance(p,w[0],w[1])).fold(f64::INFINITY,f64::min)
}
pub(crate) fn ring_valid(r:&[Point])->bool{r.len()>=4&&r.first()==r.last()&&r.iter().copied().all(valid)}
/// Distance to the actual ring, even when inside the polygon.
pub(crate) fn boundary_distance(p:Point,poly:&Polygon)->f64{
    poly.holes.iter().map(|h|distance(p,h)).fold(distance(p,&poly.outer),f64::min)
}
pub(crate) fn polygon_distance(p:Point,poly:&Polygon)->f64{
    let outer=distance(p,&poly.outer);
    if outer<=1e-7{return 0.0;}
    let inside=icinde_mi(p.0,p.1,&poly.outer);
    if !inside{return outer;}
    for hole in &poly.holes{
        let d=distance(p,hole);
        if d<=1e-7{return 0.0;}
        if icinde_mi(p.0,p.1,hole){return d;}
    }
    0.0
}
/// A strict interior point differs from a zero-distance boundary point.
pub(crate) fn strictly_contains(p:Point,poly:&Polygon)->bool{
    icinde_mi(p.0,p.1,&poly.outer)&&!poly.holes.iter().any(|h|icinde_mi(p.0,p.1,h))
        &&boundary_distance(p,poly)>1e-7
}
/// Return nearest valid pre-associated district. Strict interior takes priority
/// over boundary contact; remaining ties use input order.
/// Geometry distance uses the same fixed projection and 250/1000 m thresholds.
pub fn assign(point:Point,districts:&[District])->Result<Option<Assignment>,&'static str>{
    if !valid(point){return Err("invalid location");}
    let mut best:Option<(&District,f64,bool)>=None;
    for d in districts{
        if d.polygons.is_empty(){continue;}
        let mut min=f64::INFINITY;
        let mut interior=false;
        for p in &d.polygons{
            if !ring_valid(&p.outer)||p.holes.iter().any(|r|!ring_valid(r)){return Err("invalid or unclosed polygon");}
            let distance=polygon_distance(point,p);
            if distance==0.0&&strictly_contains(point,p){interior=true;}
            min=min.min(distance);
        }
        if best.is_none_or(|(_,old,old_inside)|min<old||(min==old&&interior&&!old_inside)){best=Some((d,min,interior));}
    }
    Ok(best.map(|(d,m,_)|Assignment{province:d.province.clone(),district:d.district.clone(),distance_m:m,
        category:if m==0.0{"ic"}else if m<=250.0{"yakin"}else if m<=1000.0{"orta"}else{"uzak"}}))
}

#[cfg(test)]
mod tests{
    use super::*;
    #[test]
    fn district_key(){
        assert_eq!(ilce_anahtar("İstanbul","Prince Islands"),"istanbul|adalar");
        assert_eq!(ilce_anahtar("Kilis","Kilis (Merkez)"),"kilis|merkez");
    }
    #[test]
    fn polygon_hole(){
        let outer=vec![(37.0,37.0),(37.0,37.1),(37.1,37.1),(37.1,37.0),(37.0,37.0)];
        let hole=vec![(37.04,37.04),(37.04,37.06),(37.06,37.06),(37.06,37.04),(37.04,37.04)];
        let p=Polygon{outer,holes:vec![hole]};
        assert_eq!(polygon_distance((37.01,37.01),&p),0.0);
        assert!(polygon_distance((37.05,37.05),&p)>800.0);
    }
    #[test]
    fn strict_interior_precedes_boundary_contact(){
        let rectangle=|w:f64,e:f64|Polygon{outer:vec![(37.0,w),(37.0,e),(37.1,e),(37.1,w),(37.0,w)],holes:vec![]};
        let districts=vec![
            District{province:"A".into(),district:"Boundary".into(),polygons:vec![rectangle(37.0,37.05)]},
            District{province:"A".into(),district:"Interior".into(),polygons:vec![rectangle(37.04,37.08)]}
        ];
        let point=(37.02,37.05);
        assert!(!strictly_contains(point,&districts[0].polygons[0]));
        assert!(strictly_contains(point,&districts[1].polygons[0]));
        assert_eq!(assign(point,&districts).unwrap().unwrap().district,"Interior");
    }

}
