//! Existing Local Radar guide data and HTML template, without network or publishing.
use crate::{places::{balik_mi,tekrarsiz,yemek_alt,yemek_disi_mi},storage::escape};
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
    Date::parse(date).is_ok_and(|d|today.days_since(d)<=30)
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
/// Clean non-food types, private-use glyphs and duplicate place identities.
pub fn clean(mut guide:Guide)->Result<Guide,&'static str>{
    let update=guide.order.get("Yemek").and_then(Value::as_array).is_some_and(|a|a.iter().any(|s|s=="Türk & Aile Restoranı"));
    guide.items.retain(|r|!yemek_disi_mi(text(r,"t")));
    for r in &mut guide.items{
        for k in ["n","t"]{
            let s=text(r,k);
            if s.chars().any(|c|('\u{e000}'..='\u{f8ff}').contains(&c)){r[k]=json!(strip_pua(s));}
        }
        if update&&r["A"]=="Yemek"&&r["S"]!=FISH&&balik_mi(text(r,"n"),text(r,"t")){r["S"]=json!(FISH);}
    }
    guide.items=tekrarsiz(guide.items,"y","l")?;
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
    for r in tekrarsiz(req.records,"Yorum Sayısı","Harita Linki")?{
        let safe=crate::storage::safe_record(&r);let r=safe.as_ref();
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
}
