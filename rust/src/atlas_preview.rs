//! Read-only Lezzet Atlası schema-v2 preview for normalized guide data.
//! Reference: cisey/lezzet-atlasi@a629c9246a48df354c86900022d386e0ae09292c.
//! No file writes, Git commands, network, or publication.
use serde::Deserialize;
use serde_json::{json,Map,Value};
use std::collections::{HashMap,HashSet};
type Error=Box<dyn std::error::Error>;

#[derive(Debug,Deserialize)]
pub struct Request{
    pub province:String,
    pub slug:String,
    pub today:String,
    #[serde(default)] pub existing:Option<Value>,
    #[serde(default)] pub whole:Option<Update>,
    #[serde(default)] pub districts:Vec<Update>,
}
#[derive(Debug,Deserialize)]
pub struct Update{
    pub dosya:String,
    #[serde(default)] pub ilce:Option<String>,
    #[serde(default)] pub ad:Option<String>,
    #[serde(default)] pub baslik:Option<String>,
    #[serde(default)] pub tarih:Option<String>,
    #[serde(default)] pub boyut_kb:Option<u64>,
    #[serde(rename="V")] pub guide:crate::guide::Guide,
}
fn text<'a>(v:&'a Value,k:&str)->&'a str{v[k].as_str().unwrap_or("")}
fn truth(v:&Value)->bool{
    match v{Value::Null=>false,Value::Bool(b)=>*b,Value::Number(n)=>n.as_f64()!=Some(0.0),Value::String(s)=>!s.is_empty(),Value::Array(a)=>!a.is_empty(),Value::Object(o)=>!o.is_empty()}
}
fn py_text(v:Option<&Value>)->String{
    match v{None=>String::new(),Some(Value::Null)=>"None".into(),Some(Value::String(s))=>s.clone(),Some(v)=>v.to_string()}
}
fn id(v:&Value)->String{
    if truth(&v["id"]){return py_text(v.get("id"));}
    let link=text(v,"l");
    if let Some((_,tail))=link.split_once("!1s"){
        let pid=tail.split('!').next().unwrap_or("");
        if !pid.is_empty(){return pid.to_owned();}
    }
    if !link.is_empty(){return link.to_owned();}
    format!("{}|{}|{}",py_text(v.get("n")),py_text(v.get("e")),py_text(v.get("b")))
}
fn record(v:Value)->Result<Value,Error>{
    if !v.is_object(){return Err("place must be an object".into());}
    let pid=id(&v);
    let mut v=v;v["id"]=json!(pid);crate::guide::normalize_compact(&mut v);normalize_coordinates(&mut v);Ok(v)
}
/// Refuse ambiguous repeated Atlas identities before building an index.
/// Cross-guide observations are merged separately; within one source a
/// duplicate is an input error rather than an order-dependent choice.
fn unique_records(items:Vec<Value>,context:&str)->Result<Vec<Value>,Error>{
    let mut seen=HashSet::new();
    let mut records=Vec::with_capacity(items.len());
    for item in items{
        let r=record(item)?;
        let key=id(&r);
        if !seen.insert(key.clone()){return Err(format!("duplicate Atlas ID in {context}: {key}").into());}
        records.push(r);
    }
    Ok(records)
}
fn merge_record(target:&mut Value,source:&Value,default_district:Option<&str>){
    if !truth(&target["c"]){
        if truth(&source["c"]){target["c"]=source["c"].clone();}
        else if let Some(d)=default_district{target["c"]=json!(d);}
    }
    if [Value::Null,json!(""),json!("Bilinmiyor")].contains(&target["m"])&&![Value::Null,json!(""),json!("Bilinmiyor")].contains(&source["m"]){target["m"]=source["m"].clone();}
    // Coordinates are one observation, never combine one axis from each source.
    if pair(target).is_none(){
        if let Some((lat,lon))=pair(source){target["e"]=json!(lat);target["b"]=json!(lon);}
        else{normalize_coordinates(target);}
    }
    if !truth(&source["u"])&&crate::guide::compact_rating(&source["p"]).is_some()&&(truth(&target["u"])||crate::guide::compact_rating(&target["p"]).is_none()||source["y"].as_u64().unwrap_or(0)>target["y"].as_u64().unwrap_or(0)){
        for k in ["p","y","s","u","t","f","a","w","A","S"]{
            if let Some(v)=source.get(k){
                if (!v.is_null()&&v!="")||["y","u","w","s"].contains(&k){target[k]=v.clone();}
            }
        }
    }
}
fn rows(v:&Value,k:&str)->Result<Vec<Value>,Error>{
    match v.get(k){None=>Ok(Vec::new()),Some(a)=>Ok(a.as_array().ok_or("invalid place array")?.clone())}
}
fn order(v:&Value)->Map<String,Value>{
    v.as_object().filter(|m|!m.is_empty()).cloned().unwrap_or_else(||Map::from_iter([("Yemek".to_owned(),json!([]))]))
}
fn cover(mut o:Map<String,Value>,items:&[Value])->Result<Map<String,Value>,Error>{
    for r in items{
        let a=if text(r,"A").is_empty(){"Yemek"}else{text(r,"A")};
        let s=text(r,"S");
        if s.is_empty(){continue;}
        let list=o.entry(a.to_owned()).or_insert_with(||json!([])).as_array_mut().ok_or("invalid category list")?;
        if !list.iter().any(|v|v==s){list.push(json!(s));}
    }
    Ok(o)
}
fn pair(v:&Value)->Option<(f64,f64)>{
    let point=(v["e"].as_f64()?,v["b"].as_f64()?);
    crate::geo::valid_coordinates(point).then_some(point)
}
fn normalize_coordinates(v:&mut Value){
    if (v.get("e").is_some()||v.get("b").is_some())&&pair(v).is_none(){v["e"]=Value::Null;v["b"]=Value::Null;}
}
fn coords(v:&Value)->Option<(f64,f64)>{
    if truth(&v["u"]){return None;}
    pair(v)
}
fn round(v:f64,n:usize)->f64{format!("{v:.n$}").parse().unwrap_or(v)}
fn location(items:&[Value])->(usize,Value,Value){
    let points:Vec<_>=items.iter().filter_map(coords).collect();
    if points.is_empty(){return (0,Value::Null,Value::Null);}
    let n=points.len();
    let (mut s,mut w,mut north,mut e)=(f64::INFINITY,f64::INFINITY,f64::NEG_INFINITY,f64::NEG_INFINITY);
    let (mut lat,mut lon)=(0.0,0.0);
    for (a,b) in points{lat+=a;lon+=b;s=s.min(a);w=w.min(b);north=north.max(a);e=e.max(b);}
    (n,json!([round(lat/n as f64,5),round(lon/n as f64,5)]),json!([round(s,4),round(w,4),round(north,4),round(e,4)]))
}
fn linked(items:&[Value])->usize{items.iter().filter(|r|text(r,"l").starts_with("http")).count()}
fn kb(n:usize)->u64{(42.0+n as f64*0.35).round_ties_even() as u64}
fn fallback(v:Option<&str>,default:&str)->String{v.filter(|s|!s.is_empty()).unwrap_or(default).to_owned()}
fn filename(s:&str)->bool{!s.is_empty()&&s.ends_with(".html")&&!s.contains(['/', '\\',':'])}
fn stem(s:&str)->&str{s.strip_suffix(".html").unwrap_or(s)}
fn map_indices(items:&[Value])->HashMap<String,usize>{items.iter().enumerate().map(|(i,v)|(id(v),i)).collect()}
fn resolve(meta:&Value,whole:&[Value],extra:&[Value],wi:&HashMap<String,usize>,ei:&HashMap<String,usize>)->Result<Vec<Value>,Error>{
    let ids=meta["ids"].as_array().ok_or("district guide missing ids")?;
    let mut seen=HashSet::new();
    ids.iter().map(|v|{
        let s=v.as_str().ok_or("invalid district id")?;
        if !seen.insert(s){return Err(format!("duplicate Atlas ID in district metadata: {s}").into());}
        wi.get(s).map(|&i|whole[i].clone()).or_else(||ei.get(s).map(|&i|extra[i].clone())).ok_or_else(||format!("unresolved district ID: {s}").into())
    }).collect()
}
/// Produce one candidate province JSON; caller must review it separately.
pub fn merge(req:Request)->Result<Value,Error>{
    crate::civil_date::Date::parse(&req.today)?;
    if req.province.trim().is_empty()||req.slug.is_empty()||!req.slug.bytes().all(|b|b.is_ascii_alphanumeric()||b==b'-'||b==b'_'){return Err("invalid province or slug".into());}
    if req.whole.iter().chain(&req.districts).any(|u|!filename(&u.dosya)){return Err("invalid guide filename".into());}
    if req.districts.iter().any(|u|u.ilce.as_deref().is_none_or(str::is_empty)){return Err("district name required".into());}
    let old=req.existing.unwrap_or_else(||json!({"schema_version":2,"il":req.province,"slug":req.slug,"I":[],"ek":[],"rehberler":{},"O":{"Yemek":[]}}));
    if old["schema_version"]!=2||old["slug"]!=req.slug||old["il"]!=req.province{return Err("existing province/schema mismatch".into());}
    let old_whole=unique_records(rows(&old,"I")?,"existing I")?;
    let old_extra=unique_records(rows(&old,"ek")?,"existing ek")?;
    let old_pool:HashMap<_,_>=old_extra.iter().chain(&old_whole).map(|v|(id(v),v)).collect();
    let mut guides=old["rehberler"].as_object().ok_or("missing guide metadata")?.clone();
    let canonical=format!("{}-Tum-Ilceler.html",req.slug);
    let old_meta=guides.get(&canonical).cloned().unwrap_or(Value::Null);
    let (mut whole,base_order,date,whole_file,name,title,has_update)=if let Some(u)=req.whole{
        if u.dosya!=canonical{return Err("whole guide filename must match province slug".into());}
        let mut list=Vec::new();
        for mut r in unique_records(u.guide.items,&u.dosya)?{
            if let Some(old)=old_pool.get(&id(&r)){merge_record(&mut r,old,None);}
            list.push(r);
        }
        (list,if u.guide.order.is_empty(){order(&old["O"])}else{u.guide.order},
        fallback(u.tarih.as_deref(),&req.today),u.dosya,fallback(u.ad.as_deref(),&req.province),
        fallback(u.baslik.as_deref(),&format!("{} · Tüm İlçeler",req.province)),true)
    }else{
        (old_whole.into_iter().map(record).collect::<Result<Vec<_>,_>>()?,
        if truth(&old_meta["O"]){order(&old_meta["O"])}else{order(&old["O"])},
        fallback(old_meta["guncelleme"].as_str(),&fallback(old["guncelleme"].as_str(),&req.today)),
        canonical,fallback(old_meta["ad"].as_str(),&req.province),
        fallback(old_meta["baslik"].as_str(),&format!("{} · Tüm İlçeler",req.province)),false)
    };
    let wi=map_indices(&whole);
    let mut extra=old_extra.into_iter().map(record).collect::<Result<Vec<_>,_>>()?;
    extra.retain(|v|!wi.contains_key(&id(v)));
    let mut ei=map_indices(&extra);
    for u in req.districts{
        let district=u.ilce.as_deref();
        let mut ids=Vec::new();
        for mut r in unique_records(u.guide.items,&u.dosya)?{
            let pid=id(&r);
            ids.push(pid.clone());
            if let Some(&i)=wi.get(&pid){merge_record(&mut whole[i],&r,district);}
            else if let Some(&i)=ei.get(&pid){merge_record(&mut extra[i],&r,district);}
            else{
                if !truth(&r["c"]){r["c"]=json!(district);}
                ei.insert(pid,extra.len());extra.push(r);
            }
        }
        let mut meta=json!({"dosya":u.dosya,"slug":stem(&u.dosya),"tur":"ilce","il":req.province,"ilce":district,
            "ad":fallback(u.ad.as_deref(),district.unwrap_or(stem(&u.dosya))),
            "baslik":fallback(u.baslik.as_deref(),&format!("{} · Local Radar",district.unwrap_or(stem(&u.dosya)))),
            "guncelleme":fallback(u.tarih.as_deref(),&req.today),"kap":1.0,"ids":ids,"O":u.guide.order});
        let resolved=resolve(&meta,&whole,&extra,&wi,&ei)?;
        meta["boyut_kb"]=json!(u.boyut_kb.filter(|&n|n>0).unwrap_or_else(||kb(resolved.len())));
        guides.insert(u.dosya,meta);
    }
    let mut used=HashSet::new();
    for r in guides.values().filter(|v|v["tur"]=="ilce"){
        for item in r["ids"].as_array().ok_or("district ids missing")?{
            used.insert(item.as_str().ok_or("invalid id")?.to_owned());
        }
    }
    extra.retain(|v|!wi.contains_key(&id(v))&&used.contains(&id(v)));
    let ei=map_indices(&extra);
    let mut covered=HashSet::new();
    for r in guides.values_mut().filter(|v|v["tur"]=="ilce"){
        let items=resolve(r,&whole,&extra,&wi,&ei)?;
        for v in &items{if coords(v).is_some(){covered.insert(id(v));}}
        let (n,center,bbox)=location(&items);
        r["mekan_sayisi"]=json!(items.len());r["linkli_sayisi"]=json!(linked(&items));
        r["koord_sayisi"]=json!(n);r["merkez"]=center;r["bbox"]=bbox;r["O"]=json!(cover(order(&r["O"]),&items)?);
    }
    let whole_o=cover(base_order,&whole)?;
    let (n,center,bbox)=location(if whole.is_empty(){&extra}else{&whole});
    if !whole.is_empty()||guides.contains_key(&whole_file)||has_update{
        let points:Vec<_>=whole.iter().filter(|v|coords(v).is_some()).collect();
        let coverage=if points.is_empty(){1.0}else{round(points.iter().filter(|v|covered.contains(&id(v))).count() as f64/points.len() as f64,3)};
        guides.insert(whole_file.clone(),json!({"dosya":whole_file,"slug":stem(&whole_file),"tur":"tum","il":req.province,"ilce":null,"ad":name,"baslik":title,
            "guncelleme":date,"merkez":center,"bbox":bbox,"mekan_sayisi":whole.len(),"linkli_sayisi":linked(&whole),"koord_sayisi":n,
            "boyut_kb":old_meta["boyut_kb"].as_u64().filter(|&x|x>0).unwrap_or_else(||kb(whole.len())),"kap":coverage,"O":whole_o}));
    }
    guides.sort_keys();
    Ok(json!({"schema_version":2,"il":req.province,"slug":req.slug,"guncelleme":date,"merkez":center,"bbox":bbox,
        "O":whole_o,"I":whole,"ek":extra,"rehberler":guides}))
}

#[derive(Debug,Deserialize)]
pub struct IndexRequest{
    pub provinces:Vec<Value>,
}
/// Rebuild the three Atlas index views from already supplied province JSON.
/// Does not read production folders, write files, or publish.
pub fn index_preview(req:IndexRequest)->Result<Value,Error>{
    let mut provinces=req.provinces;
    let mut slugs=HashSet::new();
    for p in &provinces{
        let slug=text(p,"slug");
        if p["schema_version"]!=2||slug.is_empty()||!slugs.insert(slug.to_owned()){
            return Err("invalid schema version or duplicate province slug".into());
        }
    }
    provinces.sort_by(|a,b|text(a,"slug").cmp(text(b,"slug")));
    let mut entries=Vec::new();
    let mut files=HashSet::new();
    for p in &provinces{
        let guides=p["rehberler"].as_object().ok_or("missing guide metadata")?;
        for (file,r) in guides{
            if !filename(file)||!files.insert(file.clone()){return Err("invalid or duplicate guide filename".into());}
            let n=r.get("linkli_sayisi").or_else(||r.get("mekan_sayisi")).cloned().unwrap_or(json!(0));
            let total=r.get("mekan_sayisi").cloned().unwrap_or_else(||n.clone());
            let name=fallback(r["ad"].as_str(),stem(file));
            let title=fallback(r["baslik"].as_str(),&name);
            entries.push(json!({"f":file,"slug":fallback(r["slug"].as_str(),stem(file)),
                "il":fallback(r["il"].as_str(),text(p,"il")),"ilce":r["ilce"],"ad":name,"baslik":title,
                "guncelleme":fallback(r["guncelleme"].as_str(),text(p,"guncelleme")),"merkez":r["merkez"],
                "n":n,"n_toplam":total,"n_koord":r.get("koord_sayisi").cloned().unwrap_or(json!(0)),
                "b":r["bbox"],"k":r.get("boyut_kb").cloned().unwrap_or_else(||json!(kb(r["mekan_sayisi"].as_u64().unwrap_or(0) as usize))),
                "t":u8::from(r["tur"]=="tum"),"kap":r.get("kap").cloned().unwrap_or(json!(1.0))}));
        }
    }
    entries.sort_by_key(|r|text(r,"f").to_lowercase());
    let names:Vec<_>=entries.iter().map(|r|text(r,"f").to_owned()).collect();
    let summary:Map<String,Value>=entries.iter().map(|r|(text(r,"f").to_owned(),r["n"].clone())).collect();
    Ok(json!({"ilce_listesi":{"schema_version":2,"rehberler":entries},"rehberler":names,"ozet":summary}))
}

#[cfg(test)]
mod coordinate_tests{
    use super::*;
    #[test]
    fn invalid_and_partial_coordinate_pairs_are_not_published_or_combined(){
        let invalid=record(json!({"n":"A","l":"A","e":91.0,"b":181.0})).unwrap();
        assert!(invalid["e"].is_null()&&invalid["b"].is_null());
        assert_eq!(location(&[invalid]).0,0);
        let mut partial=record(json!({"n":"A","l":"A","e":37.0,"b":null})).unwrap();
        merge_record(&mut partial,&json!({"b":38.0}),None);
        assert!(partial["e"].is_null()&&partial["b"].is_null());
        merge_record(&mut partial,&json!({"e":37.2,"b":38.4}),None);
        assert_eq!(pair(&partial),Some((37.2,38.4)));
        merge_record(&mut partial,&json!({"e":37.9,"b":null}),None);
        assert_eq!(pair(&partial),Some((37.2,38.4)));
    }
    #[test]
    fn invalid_compact_rating_cannot_displace_valid_atlas_record(){
        let mut good=record(json!({"n":"A","l":"A","p":"4,7","y":20,"u":0})).unwrap();
        let bad=record(json!({"n":"A","l":"A","p":"9,8","y":9000,"u":0})).unwrap();
        merge_record(&mut good,&bad,None);
        assert_eq!(good["p"],"4,7");assert_eq!(good["y"],20);
        let mut bad=bad;
        merge_record(&mut bad,&good,None);
        assert_eq!(bad["p"],"4,7");assert_eq!(bad["y"],20);
    }

}
