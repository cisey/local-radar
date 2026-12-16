//! Popular-food page ranking and rendering from normalized local guide data.
use crate::{storage::escape,text::{fold,populer_anahtar}};
use serde::Deserialize;
use serde_json::Value;
use std::{collections::HashMap,sync::OnceLock};
use regex::Regex;

const CATEGORIES:&[(&str,&str)]=&[
    ("Döner & Kebap","🥙 Kebap"),
    ("Çiğ Köfte","🌯 Çiğ köfte"),
    ("Pide & Lahmacun","🍕 Pide"),
    ("Türk & Aile Restoranı","🍲 Restoran"),
    ("Balık & Deniz Ürünleri","🐟 Balık"),
    ("Kahvaltı","🍳 Kahvaltı"),
    ("Fırın & Tatlı","🍯 Tatlı"),
    ("Kafe & Kahve","☕ Kafe"),
    ("Fast food & Burger & Pizza","🍔 Fast food"),
];
const TAGS:&[(&str,&str)]=&[
    ("beyran","Beyran"),
    ("paca","Paça"),
    ("katmer","Katmer"),
    ("kusleme","Küşleme"),
    ("ciger","Ciğer"),
    ("kunefe","Künefe"),
    ("baklava","Baklava"),
    ("lahmacun","Lahmacun"),
    ("kelle","Kelle"),
    ("iskembe","İşkembe"),
    ("corba","Çorba"),
    ("durum","Dürüm"),
    ("simit","Simit"),
    ("borek","Börek"),
    ("yuvalama","Yuvalama"),
    ("ali nazik","Ali Nazik"),
    ("kaburga","Kaburga"),
    ("tantuni","Tantuni"),
    ("ic kofte","İçli köfte"),
    ("sikma","Sıkma"),
    ("manti","Mantı"),
    ("pide","Pide"),
    ("kahvalti","Kahvaltı"),
    ("kokorec","Kokoreç"),
];
const CHAINS:&[&str]=&["komagene","mado","burger king","mcdonald","starbucks","kahve dunyasi","tavuk dunyasi","domino","pizza hut","popeyes","little caesars","kfc","subway","dunkin","simit sarayi","baydoner","arbys","carls jr","sbarro","gloria jeans","caffe nero","espresso lab","usta donerci","kofteci yusuf","pizza pizza","burger lab"];
const TEMPLATE:&str=include_str!("../../templates/populer.html");
static CHAIN:OnceLock<Regex>=OnceLock::new();
fn chain(name:&str)->bool{
    CHAIN.get_or_init(||Regex::new(&format!("(?:^|[^a-z0-9])(?:{})(?:$|[^a-z0-9])",CHAINS.iter().map(|s|regex::escape(s)).collect::<Vec<_>>().join("|"))).unwrap()).is_match(&fold(name))
}
fn clean(s:&str)->String{s.chars().filter(|c|!('\u{e000}'..='\u{f8ff}').contains(c)).collect::<String>().trim().to_owned()}
fn text<'a>(v:&'a Value,key:&str)->&'a str{v[key].as_str().unwrap_or("")}
fn comma_count(n:u64)->String{
    let digits=n.to_string();let mut out=String::new();
    for (i,c) in digits.chars().enumerate(){
        if i>0&&(digits.len()-i).is_multiple_of(3){out.push('.');}
        out.push(c);
    }
    out
}
fn suffix(name:&str,dative:bool)->String{
    let lower:String=name.chars().flat_map(|c|match c{'İ'=>'i'.to_lowercase(),'I'=>'ı'.to_lowercase(),_=>c.to_lowercase()}).collect();
    let vowels="aıoueiöüâîû";
    let vowel=lower.chars().rev().find(|c|vowels.contains(*c)).unwrap_or('e');
    let back="aıouâû".contains(vowel);
    let last=lower.chars().last().unwrap_or('e');
    let consonant=if dative{if !lower.is_empty()&&vowels.contains(last){"y"}else{""}}
        else if "fstkçşhp".contains(last){"t"}else{"d"};
    format!("{name}'{consonant}{}",if back{"a"}else{"e"})
}
#[derive(Debug,Deserialize)]
pub struct Request{
    pub guide:Value,pub filename:String,pub date:String,
    #[serde(default)] pub city:String,
    #[serde(default)] pub parent:String,
    #[serde(default)] pub seo:String,
}
struct Place{
    name:String,kind:String,category:String,link:String,rating:f64,rating_text:String,reviews:u64,chain:bool,
}
fn parse(v:&Value)->Option<Place>{
    let category=text(v,"S");
    if !CATEGORIES.iter().any(|(c,_)|*c==category)||v["u"].as_bool()==Some(true)||v["u"].as_u64().unwrap_or(0)>0||text(v,"l").is_empty(){return None;}
    let rating_text=match &v["p"]{Value::String(s)=>s.clone(),Value::Number(n)=>n.to_string(),_=>return None};
    let rating=rating_text.replace(',',".").parse::<f64>().ok()?;
    if !(0.0..=5.0).contains(&rating)||!crate::guide::safe_link(text(v,"l"))||v["y"].as_u64().is_none(){return None;}
    let name=clean(text(v,"n"));
    Some(Place{chain:chain(&name),name,kind:clean(text(v,"t")),category:category.to_owned(),link:text(v,"l").to_owned(),rating,rating_text,reviews:v["y"].as_u64().unwrap_or(0)})
}
fn card(p:&Place,rank:usize,max:u64)->String{
    let width=if max<=100{100}else{(100.0*((p.reviews.max(100) as f64)/100.0).ln()/((max as f64)/100.0).ln()).round_ties_even().clamp(8.0,100.0) as u32};
    let normalized=fold(&format!("{} {}",p.name,p.kind));
    let tags=TAGS.iter().filter(|(k,_)|normalized.contains(*k)).take(3).map(|(_,v)|format!("<s>{}</s>",escape(v))).collect::<String>();
    let chain=if p.chain{"<s class=\"z\">Ulusal zincir</s>"}else{""};
    let badge=if p.rating>=4.7{" 💎"}else{""};
    format!("<a class=\"k\" href=\"{}\" target=\"_blank\" rel=\"noopener\"><span class=\"no\">{rank}</span><span class=\"g\"><b>{}</b><small>{}</small><span class=\"et\">{chain}{tags}</span><i style=\"width:{width}%\"></i></span><span class=\"r\"><em>⭐ {}{badge}</em><u>{} yorum</u></span></a>",escape(&p.link),escape(&p.name),escape(&p.kind),escape(&p.rating_text),comma_count(p.reviews)).replace(',',".")
}
fn cards(indices:&[usize],places:&[Place],offset:usize,max:u64)->String{
    indices.iter().enumerate().map(|(i,&k)|card(&places[k],i+offset+1,max)).collect()
}
fn select(indices:&[usize],places:&[Place],category_cap:usize,limit:usize,already:&[usize])->Vec<usize>{
    let mut counts=HashMap::new();let mut brands=HashMap::new();
    for &i in already{
        *counts.entry(places[i].category.as_str()).or_insert(0usize)+=1;
        *brands.entry(populer_anahtar(&places[i].name)).or_insert(0usize)+=1;
    }
    let mut out=Vec::new();
    for &i in indices{
        let p=&places[i];
        if out.len()>=limit{break;}
        if p.chain||already.contains(&i){continue;}
        let c=counts.entry(p.category.as_str()).or_insert(0);
        let b=brands.entry(populer_anahtar(&p.name)).or_insert(0);
        if *c>=category_cap||*b>=2{continue;}
        *c+=1;*b+=1;out.push(i);
    }
    out
}
/// Render the existing popular template; fewer than five qualified entries returns None.
pub fn render(req:Request)->Option<String>{
    let places:Vec<_>=req.guide["I"].as_array()?.iter().filter_map(parse).collect();
    let floor=if places.iter().filter(|p|p.rating>=4.0).count()>=12{4.0}else{3.8};
    let mut good:Vec<_>=(0..places.len()).filter(|&i|places[i].rating>=floor).collect();
    if good.len()<5{return None;}
    let mut low:Vec<_>=(0..places.len()).filter(|&i|places[i].rating<floor).collect();
    low.sort_by_key(|&i|std::cmp::Reverse(places[i].reviews));
    low.truncate(8);
    let max=good.iter().map(|&i|places[i].reviews.max(1)).max()?;
    let threshold=((max as f64*0.08).round_ties_even() as u64).max(30);
    let mean=good.iter().map(|&i|places[i].rating).sum::<f64>()/good.len() as f64;
    let weight=(max as f64*0.05).round_ties_even().clamp(20.0,250.0);
    let score=|i:usize|{let p=&places[i];let n=p.reviews as f64;(n*p.rating+weight*mean)/(n+weight)*(n+10.0).ln()};
    good.sort_by(|&a,&b|places[a].chain.cmp(&places[b].chain).then_with(||score(b).total_cmp(&score(a))));
    let qualified=good.iter().filter(|&&i|!places[i].chain&&places[i].reviews>=threshold).count();
    let size=if qualified>=40{12}else if qualified>=20{8}else{6};
    let best=select(&good,&places,4,size,&[]);
    let more=if size==12{select(&good,&places,8,18,&best)}else{Vec::new()};
    let more_html=if more.len()>=3{format!("<details class=\"dev\"><summary>▼ Devamını göster ({}–{})</summary>{}</details>",best.len()+1,best.len()+more.len(),cards(&more,&places,best.len(),max))}else{String::new()};
    let mut sections=vec![("kacirma".to_owned(),"🔥 Kaçırma".to_owned(),format!("<section id=\"kacirma\"><h2>🔥 Şehrin klasikleri: en çok konuşulan {} mekan</h2>{}{more_html}</section>",best.len(),cards(&best,&places,0,max)))];
    for (i,(category,label)) in CATEGORIES.iter().enumerate(){
        let all:Vec<_>=good.iter().copied().filter(|&j|places[j].category==*category).collect();
        let Some(kmax)=all.iter().map(|&j|places[j].reviews).max()else{continue};
        let cutoff=threshold.min((kmax as f64*0.30).round_ties_even() as u64).max(100.min(threshold));
        let selected:Vec<_>=all.into_iter().filter(|&j|places[j].reviews>=cutoff).take(20).collect();
        if selected.len()>=2{
            let id=format!("k{i}");
            let html=format!("<section id=\"{id}\"><h2>{}</h2>{}</section>",escape(category),cards(&selected,&places,0,max));
            sections.push((id,(*label).to_owned(),html));
        }
    }
    let (tb,below)=if floor==4.0{("4,0","4,0'ın")}else{("3,8","3,8'in")};
    if low.len()>=2{
        sections.push(("dusuk".into(),"⚠️ Puanı düşük".into(),format!("<section id=\"dusuk\"><h2>⚠️ Çok popüler ama puanı {below} altında</h2><p class=\"not\">Yorum sayısı yüksek, fakat memnuniyet puanı düşük kalan meşhur duraklar. Gitmeden önce güncel yorumlara göz atmanda fayda var.</p>{}</section>",cards(&low,&places,0,max))));
    }
    let city=if !req.city.is_empty(){req.city}else if let Some(s)=req.guide["il"].as_str().filter(|s|!s.is_empty()){s.to_owned()}else{req.filename.replace("-Tum-Ilceler","").replace(".html","").replace('-', " ")};
    let chips=sections.iter().map(|(id,label,_)|format!("<a href=\"#{id}\">{}</a>",escape(label))).collect::<String>();
    let body=sections.iter().map(|(_,_,s)|s.as_str()).collect::<String>();
    let parent=if req.parent.is_empty(){String::new()}else{format!("{} · ",req.parent)};
    Some(TEMPLATE.replace("\r\n","\n").replace('\r',"\n").replace("__ILDE__",&escape(&suffix(&city,false))).replace("__ILE__",&escape(&suffix(&city,true)))
        .replace("__IL__",&escape(&city)).replace("__IL_LINK__","").replace("__UST_ON__",&escape(&parent))
        .replace("__REHBER__",&escape(&req.filename)).replace("__TB__",tb).replace("__TARIH__",&escape(&req.date))
        .replace("__CIPLER__",&chips).replace("__GOVDE__",&body).replace("__SEO__",&req.seo))
}
#[cfg(test)]
mod tests{
    use super::*;
    #[test]
    fn chain_and_suffix(){
        assert!(chain("Köfteci Yusuf - Nizip"));
        assert!(!chain("Madoğlu"));
        assert_eq!(suffix("Gaziantep",false),"Gaziantep'te");
        assert_eq!(suffix("Antalya",true),"Antalya'ya");
    }
}
