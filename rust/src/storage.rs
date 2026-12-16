//! Offline normalized record exports and atomic file persistence.
use serde_json::{Map,Value};
use std::borrow::Cow;
use std::{io::{self,Write},path::Path};

pub const FIELDS:&[&str]=&["Yer","İlçe","Mahalle","Bölüm","Grup","Puan","Yorum Sayısı","Güvenilir Skor","Tür","Fiyat","Adres","Enlem","Boylam","Harita Linki"];
pub const POOL_FIELDS:&[&str]=&["Yer","İlçe","Mahalle","Bölüm","Grup","Puan","Yorum Sayısı","Güvenilir Skor","Tür","Fiyat","Adres","Enlem","Boylam","Harita Linki","İlk Görülme","Son Görülme","Telefon","Web","Adres2","Detay Tarihi"];

fn unrated(r:&Value)->bool{r["_puansiz"].as_bool().unwrap_or(false)}
fn text(v:&Value)->String{
    match v{Value::Null=>String::new(),Value::String(s)=>s.clone(),_=>v.to_string()}
}
/// Preserve null scores and the unrated flag in JSON exports.
pub fn json_rows(records:&[Value],fields:&[&str])->Vec<Value>{
    records.iter().map(|r|{
        let safe=safe_record(r);let r=safe.as_ref();
        let mut out:Map<String,Value>=fields.iter().map(|&k|(k.to_owned(),r.get(k).cloned().unwrap_or(Value::String(String::new())))).collect();
        if fields.contains(&"Detay Tarihi"){
            if let Some(dates)=r.get("Detay Alan Tarihleri").filter(|v|v.is_object()){out.insert("Detay Alan Tarihleri".into(),dates.clone());}
        }
        if unrated(r){
            for key in ["Puan","Yorum Sayısı","Güvenilir Skor"]{out.insert(key.into(),Value::Null);}
            out.insert("_puansiz".into(),Value::Bool(true));
        }
        Value::Object(out)
    }).collect()
}

fn csv_field(s:&str)->String{
    if s.contains([',','"','\r','\n']){format!("\"{}\"",s.replace('"',"\"\""))}else{s.to_owned()}
}

/// CSV output with UTF-8 BOM and CRLF, compatible with Windows Excel.
pub fn csv_text(records:&[Value],fields:&[&str])->String{
    let mut result=String::from("\u{feff}");
    result.push_str(&fields.iter().map(|s|csv_field(s)).collect::<Vec<_>>().join(","));
    result.push_str("\r\n");
    for r in records{
        let safe=safe_record(r);let r=safe.as_ref();
        let cells=fields.iter().map(|&k|{
            let v=if unrated(r)&&["Puan","Yorum Sayısı"].contains(&k){"puansız".into()}
            else if unrated(r)&&k=="Güvenilir Skor"{String::new()}else{text(&r[k])};
            let v=if r[k].is_string()&&(!["Puan","Yorum Sayısı","Güvenilir Skor","Enlem","Boylam"].contains(&k)||number(&r[k]).is_none()){spreadsheet_text(&v)}else{v};
            csv_field(&v)
        }).collect::<Vec<_>>();
        result.push_str(&cells.join(","));result.push_str("\r\n");
    }
    result
}

/// HTML/XML escaping with Python html.escape's quote encoding.
pub fn escape(s:&str)->String{
    s.replace('&',"&amp;").replace('<',"&lt;").replace('>',"&gt;").replace('"',"&quot;").replace('\'',"&#x27;")
}

fn number(v:&Value)->Option<f64>{v.as_f64().or_else(||v.as_str()?.trim().parse().ok()).filter(|x|x.is_finite())}
pub(crate) fn coordinate_pair(lat:&Value,lon:&Value)->Option<(f64,f64)>{
    let point=(number(lat)?,number(lon)?);
    crate::geo::valid_coordinates(point).then_some(point)
}
/// Reject invalid present rating/coordinate values at the normalized export boundary.
/// Do not invent a location or a replacement rating.
pub(crate) fn safe_record(r:&Value)->Cow<'_,Value>{
    if !r.is_object(){return Cow::Borrowed(r);}
    let bad_rating=r.get("Puan").is_some_and(|v|!v.is_null()&&v.as_str()!=Some("")&&number(v).is_none_or(|n|!(0.0..=5.0).contains(&n)));
    let bad_reviews=r.get("Yorum Sayısı").is_some_and(|v|!v.is_null()&&v.as_str()!=Some("")&&v.as_u64().is_none());
    let bad_coords=["Enlem","Boylam"].iter().any(|k|r.get(k).is_some_and(|v|!v.is_null()&&v.as_str()!=Some("")))&&coordinate_pair(&r["Enlem"],&r["Boylam"]).is_none();
    if !bad_rating&&!bad_reviews&&!bad_coords{return Cow::Borrowed(r);}
    let mut out=r.clone();
    if bad_rating||bad_reviews{
        out["_puansiz"]=Value::Bool(true);
        for k in ["Puan","Yorum Sayısı","Güvenilir Skor"]{out[k]=Value::Null;}
    }
    if bad_coords{out["Enlem"]=Value::Null;out["Boylam"]=Value::Null;}
    Cow::Owned(out)
}
fn spreadsheet_text(s:&str)->String{
    let trimmed=s.trim_start();
    if s.starts_with(['\t','\r','\n'])||trimmed.starts_with(['=','+','-','@']){format!("'{s}")}else{s.to_owned()}
}
/// Produce KML with escaped titles/descriptions and longitude-first coordinates.
pub fn kml_text(records:&[Value])->String{
    let mut marks=Vec::new();
    for r in records{
        let safe=safe_record(r);let r=safe.as_ref();
        let Some((lat,lon))=coordinate_pair(&r["Enlem"],&r["Boylam"])else{continue};
        let items=[text(&r["Bölüm"]),if unrated(r){"puansız".into()}else{format!("Puan: {}",text(&r["Puan"]))},
            if unrated(r){String::new()}else{format!("Yorum: {}",text(&r["Yorum Sayısı"]))},text(&r["Grup"])];
        let mut description=items.join(" · ").trim_matches([' ','·']).to_owned();
        let address=text(&r["Adres"]);
        if !address.is_empty(){description.push_str("\nAdres: ");description.push_str(&address);}
        marks.push(format!("<Placemark><name>{}</name><description>{}</description><Point><coordinates>{lon:.7},{lat:.7},0</coordinates></Point></Placemark>",
            escape(&text(&r["Yer"])),escape(&description)));
    }
    format!("<?xml version=\"1.0\" encoding=\"UTF-8\"?>\n<kml xmlns=\"http://www.opengis.net/kml/2.2\">\n<Document>\n<name>Local Radar</name>\n{}\n</Document>\n</kml>\n",marks.join("\n"))
}

/// Write to a unique temp file in the destination directory, then replace.
pub fn atomic_write(path:&Path,data:&[u8])->io::Result<()>{
    let parent=path.parent().filter(|p|!p.as_os_str().is_empty()).unwrap_or_else(||Path::new("."));
    std::fs::create_dir_all(parent)?;
    let mut temp=tempfile::NamedTempFile::new_in(parent)?;
    temp.write_all(data)?;
    temp.as_file().sync_all()?;
    temp.persist(path).map_err(|e|e.error)?;
    Ok(())
}

#[cfg(test)]
mod tests{
    use super::*;
    use serde_json::json;
    #[test]
    fn atomic_replace(){
        let dir=tempfile::tempdir().unwrap();let p=dir.path().join("out.json");
        atomic_write(&p,b"old").unwrap();atomic_write(&p,b"new").unwrap();
        assert_eq!(std::fs::read(p).unwrap(),b"new");
    }
    #[test]
    fn unrated_export(){
        let rows=[json!({"Yer":"A, B","_puansiz":true,"Puan":0})];
        assert!(csv_text(&rows,FIELDS).contains("\"A, B\""));
        assert_eq!(json_rows(&rows,POOL_FIELDS)[0]["Puan"],Value::Null);
    }
    #[test]
    fn invalid_export_values_and_csv_formulas_are_not_written_as_valid(){
        let rows=[json!({"Yer":"=1+1","Puan":9.8,"Yorum Sayısı":123,"Enlem":91.0,"Boylam":181.0})];
        let normalized=json_rows(&rows,POOL_FIELDS);
        assert!(normalized[0]["Puan"].is_null()&&normalized[0]["Enlem"].is_null());
        assert_eq!(normalized[0]["_puansiz"],true);
        assert!(!kml_text(&rows).contains("<Placemark>"));
        let csv=csv_text(&rows,FIELDS);
        assert!(csv.contains("'=1+1")&&!csv.contains("9.8")&&!csv.contains("181"));
    }

}
