//! Optional single completion message; no venue data, paths, error strings or credentials in message text.
use crate::job_queue::{Request,State};
use serde_json::{json,Value};
use std::{io::Read,time::Duration};
pub struct Telegram{token:String,chat_id:i64}
impl Telegram{
    pub fn from_env()->Result<Self,&'static str>{
        let token=std::env::var("LOCAL_RADAR_TELEGRAM_TOKEN").map_err(|_|"Telegram token missing")?;
        let chat=std::env::var("LOCAL_RADAR_TELEGRAM_CHAT_ID").map_err(|_|"Telegram chat ID missing")?;
        Self::new(token,&chat)
    }
    fn new(token:String,chat:&str)->Result<Self,&'static str>{
        let (id,key)=token.split_once(':').ok_or("invalid Telegram token")?;
        if id.is_empty()||id.len()>20||!id.bytes().all(|b|b.is_ascii_digit())||key.len()<20||key.len()>128||!key.bytes().all(|b|b.is_ascii_alphanumeric()||b==b'_'||b==b'-'){
            return Err("invalid Telegram token");
        }
        let chat_id=chat.parse::<i64>().map_err(|_|"invalid Telegram chat ID")?;
        if chat_id==0{return Err("invalid Telegram chat ID");}
        Ok(Self{token,chat_id})
    }
    fn payload(&self,text:&str)->Value{
        json!({"chat_id":self.chat_id,"text":text,"allow_paid_broadcast":false})
    }
    pub fn send_completion(&self,req:&Request,result:&Result<State,String>)->Result<(),&'static str>{
        let url=format!("https://api.telegram.org/bot{}/sendMessage",self.token);
        self.send(&url,&message(req,result))
    }
    fn send(&self,url:&str,text:&str)->Result<(),&'static str>{
        // All errors are fixed strings; never format reqwest errors or response bodies.
        let client=reqwest::blocking::Client::builder().no_proxy()
            .redirect(reqwest::redirect::Policy::none()).timeout(Duration::from_secs(10))
            .build().map_err(|_|"Telegram client initialization failed")?;
        let response=client.post(url).json(&self.payload(text)).send().map_err(|_|"Telegram request failed")?;
        if !response.status().is_success(){return Err("Telegram rejected notification");}
        let mut bytes=Vec::new();
        response.take(65537).read_to_end(&mut bytes).map_err(|_|"Telegram response unreadable")?;
        if bytes.len()>65536{return Err("Telegram response too large");}
        let value:Value=serde_json::from_slice(&bytes).map_err(|_|"Telegram response invalid")?;
        if value["ok"].as_bool()!=Some(true){return Err("Telegram notification not confirmed");}
        Ok(())
    }
}
fn message(req:&Request,result:&Result<State,String>)->String{
    let Ok(state)=result else{return "Local Radar: kuyruk hata ile durdu. Ayrıntıları yerel uygulamada inceleyin.".into();};
    let mut done=0;let mut failed=0;
    for job in &req.jobs{
        if let Some(entry)=state.entries.iter().find(|e|e.id==job.id&&e.request==job.request&&e.kind==job.kind){
            match entry.status.as_str(){"done"=>done+=1,"failed"=>failed+=1,_=>{}}
        }
    }
    format!("Local Radar: kuyruk durdu veya tamamlandı. Toplam: {} · tamamlanan: {} · hatalı: {} · diğer: {}.",req.jobs.len(),done,failed,req.jobs.len()-done-failed)
}
#[cfg(test)]
mod tests{
    use super::*;
    use std::{io::{BufRead,BufReader,Write},net::TcpListener,path::PathBuf};
    #[test]
    fn sanitized_completion(){
        let req=Request{jobs:vec![],state_file:PathBuf::from("private-path"),retry_failed:false,allow_live:false,stop_file:None};
        assert!(!message(&req,&Err("secret URL token".into())).contains("secret"));
        let tg=Telegram::new("123:abcdefghijklmnopqrst".into(),"-123").unwrap();
        assert_eq!(tg.payload("test"),json!({"chat_id":-123,"text":"test","allow_paid_broadcast":false}));
        assert!(Telegram::new("123:abc/secret".into(),"123").is_err());
        assert!(Telegram::new("123:abcdefghijklmnopqrst".into(),"0").is_err());
    }
    #[test]
    fn local_http_response_and_no_redirect(){
        for (status,body,expected) in [("200 OK",r#"{"ok":true}"#,true),("200 OK",r#"{"ok":false}"#,false),("429 Too Many Requests",r#"{"ok":false}"#,false),("302 Found","",false)]{
            let listener=TcpListener::bind("127.0.0.1:0").unwrap();
            let url=format!("http://{}/sendMessage",listener.local_addr().unwrap());
            let handle=std::thread::spawn(move||{
                let (mut stream,_)=listener.accept().unwrap();
                stream.set_read_timeout(Some(Duration::from_secs(5))).unwrap();
                let mut reader=BufReader::new(&mut stream);
                let mut first=String::new();reader.read_line(&mut first).unwrap();
                assert!(first.starts_with("POST /sendMessage "));
                let mut len=0;
                loop{
                    let mut line=String::new();reader.read_line(&mut line).unwrap();
                    if line=="\r\n"{break;}
                    if let Some((key,value))=line.split_once(':'){if key.eq_ignore_ascii_case("content-length"){len=value.trim().parse().unwrap();}}
                }
                let mut data=vec![0;len];reader.read_exact(&mut data).unwrap();
                assert_eq!(serde_json::from_slice::<Value>(&data).unwrap(),json!({"chat_id":123,"text":"test","allow_paid_broadcast":false}));
                write!(stream,"HTTP/1.1 {status}\r\nContent-Type: application/json\r\nContent-Length: {}\r\nLocation: http://127.0.0.1:1/\r\nConnection: close\r\n\r\n{body}",body.len()).unwrap();
            });
            let tg=Telegram::new("123:abcdefghijklmnopqrst".into(),"123").unwrap();
            assert_eq!(tg.send(&url,"test").is_ok(),expected);
            handle.join().unwrap();
        }
    }
}
