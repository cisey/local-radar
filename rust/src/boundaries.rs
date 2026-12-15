//! Offline Overpass neighborhood geometry; preserves legacy outer-ring behavior.
use crate::{geo::mesafe_km,text::fold};
use serde::{Deserialize,Serialize};
use std::collections::HashMap;

pub type Point=(f64,f64);
pub type Ring=Vec<Point>;

#[derive(Debug,Deserialize)]
pub struct Coordinate { pub lat:f64,pub lon:f64 }
#[derive(Debug,Deserialize)]
pub struct Member {
    #[serde(rename="type")] pub kind:String,
    #[serde(default="outer")] pub role:String,
    #[serde(default)] pub geometry:Vec<Coordinate>,
}
fn outer()->String { "outer".into() }

#[derive(Debug,Deserialize)]
pub struct Element {
    #[serde(rename="type")] pub kind:String,
    #[serde(default)] pub tags:HashMap<String,String>,
    #[serde(default)] pub members:Vec<Member>,
    pub lat:Option<f64>,
    pub lon:Option<f64>,
}
#[derive(Debug,Deserialize)]
pub struct Overpass { #[serde(default)] pub elements:Vec<Element> }

#[derive(Debug,Serialize,Deserialize)]
#[serde(tag="tip")]
pub enum Boundary {
    #[serde(rename="poligon")]
    Polygon { ad:String,halkalar:Vec<Ring>,kutu:[f64;4],alan:f64 },
    #[serde(rename="nokta")]
    Node { ad:String,lat:f64,lon:f64 },
}

/// Join matching endpoints in original input order; discard unclosed fragments.
pub fn halkalar_olustur(members:&[Member])->Vec<Ring> {
    let mut parts:Vec<Ring>=members.iter().filter(|m| m.kind=="way"&&(m.role=="outer"||m.role.is_empty())&&!m.geometry.is_empty())
        .map(|m|m.geometry.iter().map(|p|(p.lat,p.lon)).collect()).collect();
    let mut result=Vec::new();
    while !parts.is_empty() {
        let mut ring=parts.remove(0);
        while ring.first()!=ring.last() {
            let first=ring[0];
            let last=ring[ring.len()-1];
            let found=parts.iter().enumerate().find_map(|(i,p)|{
                let a=p[0]; let b=p[p.len()-1];
                let mode=if a==last {0} else if b==last {1} else if b==first {2} else if a==first {3} else {return None};
                Some((i,mode))
            });
            let Some((index,mode))=found else {break};
            let mut p=parts.remove(index);
            if mode==1||mode==3 {p.reverse();}
            if mode<2 {ring.extend(p.into_iter().skip(1));}
            else {p.pop();p.extend(ring);ring=p;}
        }
        if ring.len()>=4&&ring.first()==ring.last(){result.push(ring);}
    }
    result
}

/// Shoelace area in square degrees, as used by Python.
pub fn halka_alani(ring:&[Point])->f64 {
    ring.windows(2).map(|p|p[0].1*p[1].0-p[1].1*p[0].0).sum::<f64>().abs()/2.0
}

/// Original ray-casting rule, including its asymmetric boundary treatment.
pub fn icinde_mi(lat:f64,lon:f64,ring:&[Point])->bool {
    let mut inside=false;
    for p in ring.windows(2) {
        let ((y1,x1),(y2,x2))=(p[0],p[1]);
        if (y1>lat)!=(y2>lat)&&lon<(x2-x1)*(lat-y1)/(y2-y1)+x1 {inside = !inside;}
    }
    inside
}

/// Convert valid Overpass relations and nodes into legacy boundary records.
pub fn sinirlari_isle(data:Overpass)->Vec<Boundary> {
    let mut output=Vec::new();
    for element in data.elements {
        let Some(name)=element.tags.get("name").filter(|s|!s.is_empty()) else {continue};
        let is_neighborhood=element.tags.get("admin_level").is_some_and(|v|v=="9"||v=="10")
            ||fold(name).contains("mahalle")
            ||element.tags.get("place").is_some_and(|v|["suburb","neighbourhood","quarter","village","hamlet"].contains(&v.as_str()));
        if !is_neighborhood {continue;}
        if element.kind=="relation" {
            let rings=halkalar_olustur(&element.members);
            if rings.is_empty(){continue;}
            let mut bounds=[f64::INFINITY,f64::INFINITY,f64::NEG_INFINITY,f64::NEG_INFINITY];
            for &(a,b) in rings.iter().flatten(){
                bounds[0]=bounds[0].min(a);bounds[1]=bounds[1].min(b);
                bounds[2]=bounds[2].max(a);bounds[3]=bounds[3].max(b);
            }
            let area=rings.iter().map(|r|halka_alani(r)).sum();
            output.push(Boundary::Polygon{ad:name.clone(),halkalar:rings,kutu:bounds,alan:area});
        } else if element.kind=="node" {
            if let (Some(lat),Some(lon))=(element.lat,element.lon){
                output.push(Boundary::Node{ad:name.clone(),lat,lon});
            }
        }
    }
    output
}

/// Choose the smallest containing polygon, or the closest node under 1.8 km.
pub fn sinirdan_mahalle(lat:f64,lon:f64,boundaries:&[Boundary])->Option<&str>{
    let mut best:Option<(&str,f64)>=None;
    for boundary in boundaries{
        if let Boundary::Polygon{ad,halkalar,kutu,alan}=boundary {
            if kutu[0]<=lat&&lat<=kutu[2]&&kutu[1]<=lon&&lon<=kutu[3]
                &&halkalar.iter().any(|h|icinde_mi(lat,lon,h))
                &&best.is_none_or(|(_,area)|*alan<area){best=Some((ad,*alan));}
        }
    }
    if let Some((name,_))=best{return Some(name);}
    let mut distance=1.8;
    let mut name=None;
    for boundary in boundaries {
        if let Boundary::Node{ad,lat:a,lon:b}=boundary {
            let d=mesafe_km((lat,lon),(*a,*b));
            if d<distance {distance=d;name=Some(ad.as_str());}
        }
    }
    name
}

#[cfg(test)]
mod tests{
    use super::*;
    #[test]
    fn polygon(){
        let r=[(0.0,0.0),(0.0,2.0),(2.0,2.0),(2.0,0.0),(0.0,0.0)];
        assert_eq!(halka_alani(&r),4.0);
        assert!(icinde_mi(1.0,1.0,&r));
        assert!(!icinde_mi(3.0,1.0,&r));
    }
}
