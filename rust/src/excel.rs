//! Excel export for normalized records, matching legacy columns and styling.
use rust_xlsxwriter::{Color,Format,FormatAlign,Url,Workbook,XlsxError};
use serde_json::Value;
use crate::storage::POOL_FIELDS;

fn color(rgb:u32)->Color{Color::RGB(rgb)}
/// Create a workbook in memory; never treat a place name as an Excel formula.
pub fn xlsx_bytes(records:&[Value])->Result<Vec<u8>,XlsxError>{
    let mut workbook=Workbook::new();
    let sheet=workbook.add_worksheet();
    sheet.set_name("Places")?;
    let header=Format::new().set_bold().set_font_color(color(0xFFFFFF)).set_background_color(color(0x1A73E8)).set_align(FormatAlign::VerticalCenter);
    let good=Format::new().set_bold().set_font_color(color(0x006100)).set_background_color(color(0xC6EFCE));
    let fair=Format::new().set_bold().set_font_color(color(0x9C0006)).set_background_color(color(0xFFEB9C));
    let low=Format::new().set_bold().set_font_color(color(0x9C0006)).set_background_color(color(0xFFC7CE));
    let widths=[34.0,12.0,20.0,16.0,18.0,8.0,12.0,13.0,18.0,10.0,42.0,11.0,11.0,40.0,12.0,12.0,14.0,14.0,14.0,14.0];
    for (i,&field) in POOL_FIELDS.iter().enumerate(){
        sheet.write_string_with_format(0,i as u16,field,&header)?;
        sheet.set_column_width(i as u16,widths[i])?;
    }
    for (i,r) in records.iter().enumerate(){
        let safe=crate::storage::safe_record(r);let r=safe.as_ref();
        let row=(i+1) as u32;
        let unrated=r["_puansiz"].as_bool().unwrap_or(false);
        for (col,&key) in POOL_FIELDS.iter().enumerate(){
            let col=col as u16;
            if unrated&&["Puan","Yorum Sayısı"].contains(&key){sheet.write_string(row,col,"puansız")?;continue;}
            if unrated&&key=="Güvenilir Skor"{continue;}
            let value=&r[key];
            if let Some(n)=value.as_f64(){
                if key=="Puan"{
                    let fmt=if n>=4.5{&good}else if n>=4.0{&fair}else{&low};
                    sheet.write_number_with_format(row,col,n,fmt)?;
                }else{sheet.write_number(row,col,n)?;}
            }else if let Some(s)=value.as_str(){
                if s.is_empty(){continue;}
                if key=="Harita Linki"&&(s.starts_with("https://")||s.starts_with("http://"))&&s.len()<=2079{
                    sheet.write_url(row,col,Url::new(s))?;
                }else{sheet.write_string(row,col,s)?;}
            }else if let Some(b)=value.as_bool(){sheet.write_boolean(row,col,b)?;}
        }
    }
    sheet.set_freeze_panes(1,0)?;
    sheet.autofilter(0,0,records.len() as u32,(POOL_FIELDS.len()-1) as u16)?;
    workbook.save_to_buffer()
}
