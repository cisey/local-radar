//! Existing Local Radar guide data and HTML template, without network or publishing.
use crate::{places::{balik_mi,yemek_alt,yemek_disi_mi},storage::escape};
use crate::civil_date::Date;
use serde::{Deserialize,Serialize};
use serde_json::{json,Map,Value};

const FOOD:&[&str]=&["Kebap & Et","Restoran","Hızlı Atıştırmalık","Tatlı & Pastane","Kafe & Kahvaltı"];
const FOOD_ALT:&[&str]=&["Döner & Kebap","Çiğ Köfte","Pide & Lahmacun","Fast food & Burger & Pizza","Türk & Aile Restoranı","Balık & Deniz Ürünleri","Kafe & Kahve","Kahvaltı","Fırın & Tatlı","Kasap"];
const FISH:&str="Balık & Deniz Ürünleri";
const TEMPLATE:&str=include_str!("../../templates/rehber.html");
fn text<'a>(r:&'a Value,k:&str)->&'a str{r[k].as_str().unwrap_or("")}
fn get(r:&Value,k:&str,default:Value)->Value{r.get(k).cloned().unwrap_or(default)}
fn recent(date:&str,today:Date)->bool{
    Date::parse(date).is_ok_and(|d|(0..=30).contains(&today.days_since(d)))
}
#[derive(Debug,Deserialize)]
pub struct Request{
    pub records:Vec<Value>,
    pub today:String,
    #[serde(default)] pub food_only:bool,
    #[serde(default="yes")] pub shopping:bool,
}
fn yes()->bool{true}
#[derive(Debug,Serialize,Deserialize)]
pub struct Guide {
    #[serde(rename="O")] pub order:Map<String,Value>,
    #[serde(rename="I")] pub items:Vec<Value>,
}
fn strip_pua(s:&str)->String{s.chars().filter(|&c|!('\u{e000}'..='\u{f8ff}').contains(&c)).collect::<String>().trim().to_owned()}
/// Legacy relative identifiers remain inert; explicitly supplied URLs may
/// only use HTTP(S), with no credentials or control characters.
pub(crate) fn safe_link(link:&str)->bool{
    if link.chars().any(char::is_control)||link.trim()!=link||(link.starts_with("//")||link.starts_with("\\")){return false;}
    match reqwest::Url::parse(link){
        Ok(u)=>matches!(u.scheme(),"http"|"https")&&u.host_str().is_some()&&u.username().is_empty()&&u.password().is_none(),
        Err(_)=>!link.split(['/', '?', '#']).next().unwrap_or("").split_once(':').is_some_and(|(prefix,_)|prefix.chars().next().is_some_and(|c|c.is_ascii_alphabetic())&&prefix.chars().all(|c|c.is_ascii_alphanumeric()||"+-.".contains(c))),
    }
}
pub(crate) fn compact_rating(v:&Value)->Option<f64>{
    v.as_f64().or_else(||v.as_str()?.trim().replace(',',".").parse().ok()).filter(|n|(0.0..=5.0).contains(n))
}
/// Validate compact legacy records before HTML interpolation or review-based
/// deduplication. Do not let invalid high counts displace a valid observation.
pub(crate) fn normalize_compact(r:&mut Value){
    if !r.is_object(){return;}
    let bad_rating=compact_rating(&r["p"]).is_none();
    let bad_reviews=r.get("y").is_some_and(|v|!v.is_null()&&v.as_u64().is_none());
    let flagged=r["u"].as_bool()==Some(true)||r["u"].as_u64().unwrap_or(0)>0;
    if bad_rating||bad_reviews||(flagged&&r["y"].as_u64().unwrap_or(0)>0){
        r["p"]=json!("0,0");r["y"]=json!(0);r["u"]=json!(1);r["s"]=Value::Null;
    }else if let Some(n)=r["p"].as_f64(){r["p"]=json!(n.to_string().replace('.',","));}
    if (r.get("e").is_some()||r.get("b").is_some())&&crate::storage::coordinate_pair(&r["e"],&r["b"]).is_none(){
        r["e"]=Value::Null;r["b"]=Value::Null;
    }
    if r.get("l").is_some_and(|v|v.as_str().is_none_or(|s|!safe_link(s))){r["l"]=json!("");}
}
/// Clean non-food types, private-use glyphs and duplicate place identities.
pub fn clean(mut guide:Guide)->Result<Guide,&'static str>{
    let update=guide.order.get("Yemek").and_then(Value::as_array).is_some_and(|a|a.iter().any(|s|s=="Türk & Aile Restoranı"));
    guide.items.retain(|r|!yemek_disi_mi(text(r,"t")));
    for r in &mut guide.items{
        if !r.is_object(){return Err("guide items must be objects");}
        normalize_compact(r);
        for k in ["n","t"]{
            let s=text(r,k);
            if s.chars().any(|c|('\u{e000}'..='\u{f8ff}').contains(&c)){r[k]=json!(strip_pua(s));}
        }
        if update&&r["A"]=="Yemek"&&r["S"]!=FISH&&balik_mi(text(r,"n"),text(r,"t")){r["S"]=json!(FISH);}
    }
    guide.items=crate::places::dedup_rated(guide.items,"y","l","p","u")?;
    if update&&guide.items.iter().any(|r|r["S"]==FISH){
        if let Some(a)=guide.order.get_mut("Yemek").and_then(Value::as_array_mut){
            if !a.iter().any(|v|v==FISH){
                if let Some(i)=a.iter().position(|v|v=="Türk & Aile Restoranı"){a.insert(i+1,json!(FISH));}
            }
        }
    }
    Ok(guide)
}

/// Convert normalized records into the exact O/I structure used by the HTML guide.
pub fn prepare(req:Request)->Result<Guide,&'static str>{
    let today=Date::parse(&req.today).map_err(|_|"invalid today")?;
    let mut items=Vec::new();
    let(mut butcher,mut fish)=(false,false);
    let records=req.records.into_iter().map(|r|{
        let mut r=crate::storage::safe_record(&r).into_owned();
        if r.is_object()&&(compact_rating(&r["Puan"]).is_none()||r["_puansiz"].as_bool()==Some(true))&&r["Yorum Sayısı"].as_u64().is_some_and(|n|n>0){
            r["_puansiz"]=json!(true);r["Yorum Sayısı"]=json!(0);r["Puan"]=json!(0.0);r["Güvenilir Skor"]=json!(0.0);
        }
        r
    }).collect();
    for r in crate::places::dedup_rated(records,"Yorum Sayısı","Harita Linki","Puan","_puansiz")?{
        let r=&r;
        let section=text(r,"Bölüm");
        let food=FOOD.contains(&section);
        let kind=text(r,"Tür");
        if food&&yemek_disi_mi(kind){continue;}
        let alt=yemek_alt(text(r,"Yer"),kind,section);
        let (mut main,mut sub)=if req.food_only{
            let Some(alt)=alt else{continue};
            ("Yemek",alt)
        }else{
            if section=="Alışveriş"&&alt.is_none()&&!req.shopping{continue;}
            (if food{"Yemek"}else if ["Gezilecek yerler","Alışveriş"].contains(&section){section}else{"Diğer"},
             if food{section}else{text(r,"Grup")})
        };
        if !req.food_only { if let Some(alt @ ("Kasap"|"Balık & Deniz Ürünleri"))=alt { main="Yemek";sub=alt; } }
        butcher |= sub=="Kasap";fish |= sub==FISH;
        let rating=if r["Puan"].is_null()&&r["_puansiz"].as_bool()==Some(true){"0,0".into()}else{match &r["Puan"]{Value::String(s)=>s.clone(),v=>v.to_string()}.replace('.',",")};
        items.push(json!({"n":r["Yer"],"p":rating,"y":r["Yorum Sayısı"],"u":u8::from(r["_puansiz"].as_bool().unwrap_or(false)),
          "s":r["Güvenilir Skor"],"t":get(r,"Tür",json!("")),"a":get(r,"Adres",json!("")),"f":get(r,"Fiyat",json!("")),
          "m":get(r,"Mahalle",json!("Bilinmiyor")),"c":get(r,"İlçe",json!("")),"l":r["Harita Linki"],"e":r["Enlem"],"b":r["Boylam"],
          "w":u8::from(recent(text(r,"İlk Görülme"),today)),"A":main,"S":sub}));
    }
    let mut order=Map::new();
    if req.food_only{order.insert("Yemek".into(),json!(FOOD_ALT));}
    else{
        let mut food=FOOD.to_vec();
        if butcher { food.push("Kasap"); }
        if fish { food.push(FISH); }
        order.insert("Yemek".into(),json!(food));
        order.insert("Gezilecek yerler".into(),json!(["Gezi ve doğa","Camiler","Eğlence ve Sanat"]));
        order.insert("Alışveriş".into(),json!(["Market, Fırın, Kasap","Giyim, Teknoloji, Mağaza"]));
        order.insert("Diğer".into(),json!(["Sağlık ve Bakım","Ulaşım ve Araç","Konaklama","Banka ve ATM","Kargo ve Posta","Düğün ve Organizasyon","Çiçekçi","Evcil Hayvan","Diğer hizmetler"]));
    }
    clean(Guide{order,items})
}

#[derive(Debug,Deserialize)]
pub struct RenderRequest{
    pub guide:Guide,pub title:String,pub date:String,
    #[serde(default)] pub seo:String,
    #[serde(default)] pub province_link:String,
    #[serde(default)] pub popular_banner:String,
}
/// Render the unchanged template; only trusted caller HTML may be passed as SEO/banner.
pub fn render(req:RenderRequest)->Result<String,Box<dyn std::error::Error>>{
    let data=serde_json::to_string(&clean(req.guide)?)?.replace("</","<\\/");
    Ok(TEMPLATE.replace("\r\n","\n").replace('\r',"\n").replace("__BASLIK__",&escape(&req.title)).replace("__SEO__",&req.seo)
        .replace("__IL_LINK__",&req.province_link).replace("__POPULER_BANNER__",&req.popular_banner)
        .replace("__TARIH__",&escape(&req.date)).replace("__DATA__",&data))
}

/// Read the JSON embedded in legacy HTML without executing JavaScript.
/// Reject missing/malformed data; do not modify the source file.
pub fn extract(html:&str)->Result<Guide,Box<dyn std::error::Error>>{
    let (_,tail)=html.split_once("const V=").ok_or("guide data marker not found")?;
    let mut stream=serde_json::Deserializer::from_str(tail.trim_start()).into_iter::<Guide>();
    let guide=stream.next().ok_or("missing guide JSON")??;
    if guide.items.iter().any(|v|!v.is_object()){return Err("guide items must be objects".into());}
    Ok(guide)
}

#[cfg(test)]
mod tests{
    use super::*;
    #[test]
    fn escape_script(){
        let g=Guide{order:Map::new(),items:vec![json!({"n":"</script>","l":"","y":0})]};
        let html=render(RenderRequest{guide:g,title:"<script>".into(),date:"16.12.2026".into(),seo:String::new(),province_link:String::new(),popular_banner:String::new()}).unwrap();
        assert!(html.contains("&lt;script&gt;"));
        assert!(html.contains("<\\/script>"));
    }
    #[test]
    fn compact_values_cannot_inject_markup_or_unsafe_links(){
        let mut r=json!({"p":"<img src=x onerror=alert(1)>","y":"<svg>","l":"javascript:alert(1)","e":91.0,"b":37.0});
        normalize_compact(&mut r);
        assert_eq!(r["p"],"0,0");assert_eq!(r["y"],0);assert_eq!(r["u"],1);
        assert_eq!(r["l"],"");assert!(r["e"].is_null()&&r["b"].is_null());
        for link in ["javascript:alert(1)","JaVaScRiPt:alert(1)","java\tscript:alert(1)","data:text/html,x","//evil.example","https://user@example.org"]{assert!(!safe_link(link),"{link}");}
        assert!(safe_link("https://www.google.com/maps/place/A"));
        assert!(safe_link("!1s0x1:0x2"));
    }

}
