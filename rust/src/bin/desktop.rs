#![cfg_attr(all(windows,not(debug_assertions)),windows_subsystem="windows")]
#![forbid(unsafe_code)]
#[cfg(windows)]
mod windows_app{
    use eframe::egui;
    use local_radar::{bundle,capture_bridge,district_data,district_compat,detail_import,desktop_preferences,desktop_request::{self,Input,SECTIONS},legacy_import,native_capture,job_queue,queue_schedule,notification};
    use std::{path::{Path,PathBuf},sync::mpsc::{self,Receiver,TryRecvError},time::{SystemTime,UNIX_EPOCH,Duration}};
    type ResultMessage=Result<bundle::Summary,String>;
    type QueueMessage=(Result<job_queue::State,String>,Option<Result<(),&'static str>>);

    fn date()->String{
        local_radar::civil_date::turkey_date(SystemTime::now()).unwrap_or_default()
    }
    fn unique_dir(parent:&Path)->PathBuf{
        let stamp=SystemTime::now().duration_since(UNIX_EPOCH).unwrap_or_default().as_nanos();
        parent.join(format!("local-radar-rust-{stamp}"))
    }
    fn open_local(path:&Path)->Result<(),String>{
        std::process::Command::new("explorer.exe").arg(path).spawn().map(|_|()).map_err(|e|e.to_string())
    }

    struct App{
        raw:Option<PathBuf>,manual:Option<PathBuf>,parent:Option<PathBuf>,
        district:String,lat:String,lon:String,radius:String,min_rating:String,min_reviews:String,
        selected:[bool;8],food_only:bool,status:String,
        pending:Option<Receiver<ResultMessage>>,last:Option<bundle::Summary>,
        live_request:Option<capture_bridge::Request>,live_approved:bool,
        capture_workspace:Option<PathBuf>,capture_log:Option<PathBuf>,
        native_request:Option<native_capture::Request>,native_approved:bool,native_active:bool,native_resume_mode:bool,
        native_endpoint:String,native_browser:String,native_keywords:String,native_width:String,
        driver_check:Option<Receiver<Result<String,String>>>,
        audit_boundaries:Option<PathBuf>,audit_records:Option<PathBuf>,audit_site:Option<PathBuf>,
        audit_pending:Option<Receiver<Result<district_data::ExportSummary,String>>>,audit_last:Option<district_data::ExportSummary>,
        compat_pending:Option<Receiver<Result<district_compat::Summary,String>>>,compat_last:Option<district_compat::Summary>,
        python:Option<PathBuf>,source:Option<PathBuf>,keywords:String,fixed_grid:bool,cell_width:String,
        profile_path:Option<PathBuf>,profile_loaded:Option<desktop_preferences::Preferences>,profile_bytes:Option<Vec<u8>>,profile_close_error:Option<String>,discard_on_close:bool,
        queue_request:Option<job_queue::Request>,queue_pending:Option<Receiver<QueueMessage>>,
        queue_state:Option<PathBuf>,queue_stop:Option<PathBuf>,queue_live:bool,queue_retry:bool,
        queue_schedule:Option<queue_schedule::Schedule>,schedule_time:String,queue_create_kind:job_queue::Kind,queue_draft:Vec<(PathBuf,job_queue::Kind)>,
        queue_keep_awake:bool,schedule_idle:Option<local_radar_windows_idle::IdleGuard>,queue_review:Option<job_queue::FrozenQueue>,queue_schedule_approved:bool,queue_telegram:bool,
        detail_records:Option<PathBuf>,detail_source:Option<PathBuf>,
        detail_pending:Option<Receiver<Result<detail_import::Summary,String>>>,detail_last:Option<detail_import::Summary>,
        detail_links:String,detail_live_approval:Option<(String,String,String)>,
        detail_capture_pending:Option<Receiver<Result<native_capture::DetailCaptureSummary,String>>>,detail_workspace:Option<PathBuf>,
        adaptive_session:Option<PathBuf>,adaptive_report:Option<PathBuf>,adaptive_followups:Vec<PathBuf>,
    }
    impl Default for App{
        fn default()->Self{
            Self{raw:None,manual:None,parent:None,district:"Nizip".into(),lat:"37.0108".into(),lon:"37.7952".into(),radius:"10".into(),min_rating:"0".into(),min_reviews:"0".into(),selected:[true,true,true,true,true,false,true,false],food_only:true,status:"Ham dosya ve çıktı klasörü seçin veya örnek denemeyi çalıştırın.".into(),pending:None,last:None,live_request:None,live_approved:false,capture_workspace:None,capture_log:None,native_request:None,native_approved:false,native_active:false,native_resume_mode:false,native_endpoint:"http://127.0.0.1:9515/".into(),native_browser:"MicrosoftEdge".into(),native_keywords:"restoran".into(),native_width:"2".into(),driver_check:None,audit_boundaries:None,audit_records:None,audit_site:None,audit_pending:None,audit_last:None,compat_pending:None,compat_last:None,python:None,source:None,keywords:"restoran, kafe".into(),fixed_grid:true,cell_width:"1".into(),profile_path:None,profile_loaded:None,profile_bytes:None,profile_close_error:None,discard_on_close:false,queue_request:None,queue_pending:None,queue_state:None,queue_stop:None,queue_live:false,queue_retry:false,queue_schedule:None,schedule_time:String::new(),queue_create_kind:job_queue::Kind::Import,queue_draft:Vec::new(),queue_keep_awake:false,schedule_idle:None,queue_review:None,queue_schedule_approved:false,queue_telegram:false,detail_records:None,detail_source:None,detail_pending:None,detail_last:None,detail_links:String::new(),detail_live_approval:None,detail_capture_pending:None,detail_workspace:None,adaptive_session:None,adaptive_report:None,adaptive_followups:Vec::new()}
        }
    }
    fn number(s:&str)->Result<f64,String>{s.trim().replace(',',".").parse().map_err(|_|"Geçerli sayı girin.".into())}
    impl App{
        fn new()->Self{
            let mut app=Self{profile_path:std::env::var_os("LOCALAPPDATA").map(|p|PathBuf::from(p).join("LocalRadarRust").join("preferences.json")),..Default::default()};
            if let Some(path)=app.profile_path.clone(){
                if path.exists(){
                    match desktop_preferences::load_snapshot(&path){
                        Ok((p,bytes))=>{app.apply_preferences(&p);app.profile_loaded=Some(p);app.profile_bytes=Some(bytes);}
                        Err(e)=>{app.status=format!("Ayarlar okunamadı, mevcut dosya korunuyor: {e}");}
                    }
                }else{app.profile_loaded=Some(app.preferences());}
            }
            app
        }
        fn preferences(&self)->desktop_preferences::Preferences{
            desktop_preferences::Preferences{version:1,raw:self.raw.clone(),manual:self.manual.clone(),parent:self.parent.clone(),district:self.district.clone(),lat:self.lat.clone(),lon:self.lon.clone(),radius:self.radius.clone(),min_rating:self.min_rating.clone(),min_reviews:self.min_reviews.clone(),selected:self.selected,food_only:self.food_only,native_endpoint:self.native_endpoint.clone(),native_browser:self.native_browser.clone(),native_keywords:self.native_keywords.clone(),native_width:self.native_width.clone(),python:self.python.clone(),source:self.source.clone(),keywords:self.keywords.clone(),fixed_grid:self.fixed_grid,cell_width:self.cell_width.clone(),audit_boundaries:self.audit_boundaries.clone(),audit_records:self.audit_records.clone(),audit_site:self.audit_site.clone(),detail_records:self.detail_records.clone(),detail_source:self.detail_source.clone()}
        }
        fn apply_preferences(&mut self,p:&desktop_preferences::Preferences){
            self.raw=p.raw.clone();
            self.manual=p.manual.clone();
            self.parent=p.parent.clone();
            self.district=p.district.clone();
            self.lat=p.lat.clone();
            self.lon=p.lon.clone();
            self.radius=p.radius.clone();
            self.min_rating=p.min_rating.clone();
            self.min_reviews=p.min_reviews.clone();
            self.selected=p.selected;
            self.food_only=p.food_only;
            self.native_endpoint=p.native_endpoint.clone();
            self.native_browser=p.native_browser.clone();
            self.native_keywords=p.native_keywords.clone();
            self.native_width=p.native_width.clone();
            self.python=p.python.clone();
            self.source=p.source.clone();
            self.keywords=p.keywords.clone();
            self.fixed_grid=p.fixed_grid;
            self.cell_width=p.cell_width.clone();
            self.audit_boundaries=p.audit_boundaries.clone();
            self.audit_records=p.audit_records.clone();
            self.audit_site=p.audit_site.clone();
            self.detail_records=p.detail_records.clone();self.detail_source=p.detail_source.clone();self.detail_live_approval=None;
            self.live_request=None;self.native_request=None;self.live_approved=false;self.native_approved=false;self.native_resume_mode=false;self.queue_request=None;self.queue_state=None;self.queue_stop=None;self.queue_live=false;self.queue_retry=false;self.queue_keep_awake=false;self.queue_telegram=false;self.queue_review=None;self.queue_schedule_approved=false;
        }
        fn save_preferences(&mut self)->Result<(),String>{
            let path=self.profile_path.as_ref().ok_or("LOCALAPPDATA bulunamadı.")?;
            if self.profile_loaded.is_none(){return Err("Mevcut ayar dosyası okunamadı; üzerine yazılmayacak. Dosyayı yedekleyip yeniden başlatın.".into());}
            let prefs=self.preferences();
            let bytes=desktop_preferences::save_checked(path,self.profile_bytes.as_deref(),&prefs).map_err(|e|e.to_string())?;
            self.profile_loaded=Some(prefs);self.profile_bytes=Some(bytes);self.profile_close_error=None;
            Ok(())
        }
        fn busy(&self)->bool{self.pending.is_some()||self.audit_pending.is_some()||self.compat_pending.is_some()||self.queue_pending.is_some()||self.detail_pending.is_some()||self.queue_schedule.is_some()||self.detail_capture_pending.is_some()}
        fn input(&self)->Result<Input,String>{
            Ok(Input{raw:self.raw.clone().unwrap_or_default(),manual:self.manual.clone(),
                output:unique_dir(self.parent.as_deref().ok_or("Çıktı klasörü seçin.")?),
                district:self.district.clone(),latitude:number(&self.lat)?,longitude:number(&self.lon)?,radius:number(&self.radius)?,
                min_rating:number(&self.min_rating)?,min_reviews:self.min_reviews.trim().parse().map_err(|_|"Yorum sayısı negatif olmayan tam sayı olmalı.")?,
                food_only:self.food_only,sections:SECTIONS.iter().zip(self.selected).filter(|(_,on)|*on).map(|(s,_)|s.to_string()).collect(),today:date()})
        }
        fn start(&mut self,job:impl FnOnce()->ResultMessage+Send+'static){
            let (tx,rx)=mpsc::channel();self.pending=Some(rx);self.last=None;self.capture_workspace=None;self.capture_log=None;self.native_active=false;self.status="İşleniyor… Lütfen uygulamayı kapatmayın.".into();
            std::thread::spawn(move||{let _=tx.send(job());});
        }
        fn check(&mut self){
            if let Some(rx)=&self.detail_capture_pending{
                match rx.try_recv(){
                    Ok(Ok(summary))=>{
                        self.status=format!("Detay taraması tamamlandı: {}/{} sayfa, {} detaylı kayıt.",summary.completed,summary.total,summary.with_detail);
                        self.detail_capture_pending=None;
                    }
                    Ok(Err(e))=>{self.status=format!("Detay taraması durdu: {e}. Varsa kısmi dosyaları inceleyin.");self.detail_capture_pending=None;}
                    Err(TryRecvError::Disconnected)=>{self.status="Detay taraması beklenmedik şekilde durdu.".into();self.detail_capture_pending=None;}
                    Err(TryRecvError::Empty)=>{}
                }
            }
            if let Some(rx)=&self.detail_pending{
                match rx.try_recv(){
                    Ok(Ok(summary))=>{self.status=format!("Detay raporu hazır: {} / {} kayıt güncellendi.",summary.updated,summary.records);self.detail_last=Some(summary);self.detail_pending=None;}
                    Ok(Err(e))=>{self.status=format!("Detay raporu hatası: {e}");self.detail_pending=None;}
                    Err(TryRecvError::Disconnected)=>{self.status="Detay raporu beklenmedik şekilde durdu.".into();self.detail_pending=None;}
                    Err(TryRecvError::Empty)=>{}
                }
            }
            if let Some(rx)=&self.queue_pending{
                match rx.try_recv(){
                    Ok((result,notice))=>{
                        self.status=match result{
                            Ok(state)=>format!("Kuyruk durdu veya tamamlandı: {} tamamlanan, {} hatalı, {} boş sonuç.",state.entries.iter().filter(|e|e.status=="done").count(),state.entries.iter().filter(|e|e.status=="failed").count(),state.entries.iter().filter(|e|e.status=="completed_empty").count()),
                            Err(e)=>format!("Kuyruk hatası: {e}"),
                        };
                        match notice{Some(Ok(()))=>self.status.push_str(" Telegram bildirimi gönderildi."),Some(Err(e))=>self.status.push_str(&format!(" Telegram bildirimi başarısız: {e}")),None=>{}}
                        self.queue_pending=None;
                    }
                    Err(TryRecvError::Disconnected)=>{self.status="Kuyruk beklenmedik şekilde durdu.".into();self.queue_pending=None;}
                    Err(TryRecvError::Empty)=>{}
                }
            }
            if let Some(rx)=&self.compat_pending{
                match rx.try_recv(){
                    Ok(Ok(report))=>{self.status=format!("Uyumluluk raporu: {} kayıt, {} saf Rust farkı, {} çözümsüz.",report.records,report.strict_mismatches,report.unresolved);self.compat_last=Some(report);self.compat_pending=None;}
                    Ok(Err(e))=>{self.status=format!("Uyumluluk denetimi hatası: {e}");self.compat_pending=None;}
                    Err(TryRecvError::Disconnected)=>{self.status="Uyumluluk denetimi durdu.".into();self.compat_pending=None;}
                    Err(TryRecvError::Empty)=>{}
                }
            }
            if let Some(rx)=&self.audit_pending{
                match rx.try_recv(){
                    Ok(Ok(report))=>{self.status=format!("İlçe denetimi tamamlandı: {} kayıt.",report.records);self.audit_last=Some(report);self.audit_pending=None;}
                    Ok(Err(error))=>{self.status=format!("İlçe denetimi hatası: {error}");self.audit_pending=None;}
                    Err(TryRecvError::Disconnected)=>{self.status="İlçe denetimi beklenmedik şekilde durdu.".into();self.audit_pending=None;}
                    Err(TryRecvError::Empty)=>{}
                }
            }
            if let Some(rx)=&self.driver_check{
                match rx.try_recv(){
                    Ok(Ok(message))=>{self.status=message;self.driver_check=None;}
                    Ok(Err(error))=>{self.status=format!("Sürücü hatası: {error}");self.driver_check=None;}
                    Err(TryRecvError::Disconnected)=>{self.status="Sürücü kontrolü durdu.".into();self.driver_check=None;}
                    Err(TryRecvError::Empty)=>{}
                }
            }
            let Some(rx)=&self.pending else{return};
            match rx.try_recv(){
                Ok(Ok(summary))=>{self.status=format!("Tamamlandı: {} mekân. Okunamayan puan: {}.",summary.records,summary.unrated);self.last=Some(summary);self.pending=None;}
                Ok(Err(error))=>{self.status=format!("Hata: {error}");self.pending=None;}
                Err(TryRecvError::Disconnected)=>{self.status="İşlem beklenmedik şekilde durdu.".into();self.pending=None;}
                Err(TryRecvError::Empty)=>{}
            }
        }
        fn prepare_capture(&mut self){
            let result=(||{
                let input=self.input()?;
                let python=self.python.clone().ok_or("Python.exe seçin.")?;
                let source=self.source.clone().ok_or("Rust geçiş dalının kaynak klasörünü seçin.")?;
                desktop_request::prepare_live(input,python,source,&self.keywords,self.fixed_grid,number(&self.cell_width)?).map_err(|e|e.to_string())
            })();
            match result{
                Ok(path)=>self.load_capture(&path),
                Err(e)=>self.status=e,
            }
        }
        fn load_capture(&mut self,path:&Path){
            self.live_approved=false;
            self.live_request=None;
            match capture_bridge::load_desktop_request(path){
                Ok(req)=>{self.status="Tarama isteği yüklendi. Alanları kontrol edip onaylayın.".into();self.live_request=Some(req);}
                Err(e)=>self.status=format!("Tarama isteği okunamadı: {e}"),
            }
        }
        fn start_capture(&mut self){
            if !self.live_approved{return;}
            let Some(mut req)=self.live_request.take() else{return};
            self.live_approved=false;
            let workspace=req.workspace.clone();
            let log=req.log_path.clone().unwrap_or_else(||workspace.with_extension(format!("{}.capture.log",SystemTime::now().duration_since(UNIX_EPOCH).unwrap_or_default().as_nanos())));
            req.log_path=Some(log.clone());
            self.start(move||capture_bridge::run(req).map_err(|e|e.to_string()));
            self.capture_workspace=Some(workspace);
            self.capture_log=Some(log);
        }
        fn check_driver(&mut self){
            if self.driver_check.is_some(){return;}
            let endpoint=self.native_endpoint.clone();
            let (tx,rx)=mpsc::channel();
            self.driver_check=Some(rx);
            self.status="Yerel sürücü kontrol ediliyor…".into();
            std::thread::spawn(move||{
                let result=native_capture::driver_status(&endpoint).map(|v|{
                    format!("Sürücü: {} · {}",if v["ready"].as_bool()==Some(true){"hazır"}else{"hazır değil"},v["message"].as_str().unwrap_or(""))
                }).map_err(|e|e.to_string());
                let _=tx.send(result);
            });
        }
        fn prepare_adaptive(&mut self){
            let result=(||{
                desktop_request::prepare_adaptive(self.input()?,&self.native_endpoint,&self.native_browser,&self.native_keywords).map_err(|e|e.to_string())
            })();
            match result{
                Ok((request,session))=>{self.adaptive_session=Some(session);self.adaptive_report=None;self.adaptive_followups.clear();self.load_native(&request);}
                Err(e)=>self.status=e,
            }
        }
        fn merge_adaptive(&mut self){
            let (Some(session),Some(parent))=(&self.adaptive_session,&self.parent)else{self.status="Adaptif oturum ve çıktı klasörünü seçin.".into();return;};
            let Some(followup_request)=rfd::FileDialog::new().add_filter("JSON",&["json"]).pick_file()else{return;};
            let req=desktop_request::AdaptiveMergeRequest{session:session.clone(),followup_request,output:unique_dir(parent)};
            self.start(move||desktop_request::merge_adaptive(req).map_err(|e|e.to_string()));
        }
        fn prepare_adaptive_followup(&mut self){
            let (Some(session),Some(parent))=(&self.adaptive_session,&self.parent)else{self.status="Adaptif oturum ve çıktı klasörü seçin.".into();return;};
            self.native_request=None;self.native_approved=false;
            match desktop_request::prepare_adaptive_followup(session,unique_dir(parent)){
                Ok(result)=>{
                    self.adaptive_report=Some(result.report);
                    if let Some(request)=result.request{self.load_native(&request);self.status=format!("{} takip araması hazır. Planı ayrıca onaylayın.",result.candidates);}
                    else{self.status=format!("{} aday; çalıştırılabilir takip planı yok. Raporu inceleyin.",result.candidates);}
                }
                Err(e)=>self.status=format!("Adaptif takip hatası: {e}"),
            }
        }
        fn merge_adaptive_chain(&mut self){
            let (Some(session),Some(parent))=(&self.adaptive_session,&self.parent)else{self.status="Adaptif oturum ve çıktı klasörü seçin.".into();return;};
            let req=desktop_request::AdaptiveChainMergeRequest{session:session.clone(),followups:self.adaptive_followups.clone(),output:unique_dir(parent)};
            self.start(move||desktop_request::merge_adaptive_chain(req).map_err(|e|e.to_string()));
        }
        fn prepare_adaptive_chain(&mut self){
            let (Some(session),Some(parent))=(&self.adaptive_session,&self.parent)else{self.status="Adaptif oturum ve çıktı klasörü seçin.".into();return;};
            self.native_request=None;self.native_approved=false;self.native_resume_mode=false;self.adaptive_report=None;
            match desktop_request::prepare_adaptive_chain_followup(session,self.adaptive_followups.clone(),unique_dir(parent)){
                Ok(result)=>{
                    self.adaptive_report=Some(result.report);
                    if let Some(request)=result.request{self.load_native(&request);self.status=format!("{} yeni arama hazır. Sonraki aşamayı ayrıca onaylayın.",result.candidates);}
                    else{self.status=format!("{} aday; zincir durdu. Karar raporunu inceleyin.",result.candidates);}
                }
                Err(e)=>self.status=format!("Adaptif zincir hatası: {e}"),
            }
        }
        fn prepare_native(&mut self){
            let result=(||{
                desktop_request::prepare_native(self.input()?,&self.native_endpoint,&self.native_browser,&self.native_keywords,number(&self.native_width)?).map_err(|e|e.to_string())
            })();
            match result{
                Ok(path)=>self.load_native(&path),
                Err(e)=>self.status=e,
            }
        }
        fn load_native(&mut self,path:&Path){self.load_native_mode(path,false);}
        fn load_native_mode(&mut self,path:&Path,resume:bool){
            self.native_request=None;
            self.native_approved=false;
            self.native_resume_mode=resume;
            let result=if resume{native_capture::load_desktop_resume(path)}else{native_capture::load_desktop_request(path)};
            match result{
                Ok(req)=>{self.status="Native istek yüklendi. Sürücü ve planı kontrol edin.".into();self.native_request=Some(req);}
                Err(e)=>self.status=format!("Native istek hatası: {e}"),
            }
        }
        fn start_native(&mut self){
            if !self.native_approved{return;}
            let Some(req)=self.native_request.take()else{return};
            self.native_approved=false;
            let workspace=req.workspace.clone();
            let resume=self.native_resume_mode;
            self.native_resume_mode=false;
            self.start(move||if resume{native_capture::resume(req)}else{native_capture::run(req)}.map_err(|e|e.to_string()));
            self.capture_workspace=Some(workspace);
            self.native_active=true;
        }
        fn recover_native(&mut self,path:&Path){
            let Some(parent)=&self.parent else{self.status="Çıktı üst klasörünü seçin.".into();return;};
            let output=unique_dir(parent).with_extension("recovered");
            let request=native_capture::RecoveryRequest{original_request:path.to_path_buf(),output};
            // Small local operation: no browser, no processing of the live job.
            match native_capture::recover(request){
                Ok(r)=>{self.raw=Some(r.output.join("raw.json"));self.status=format!("{} / {} tamamlanan arama, {} kart kurtarıldı. coverage.json dosyasını inceleyin.",r.completed,r.total,r.cards);}
                Err(e)=>self.status=format!("Kurtarma hatası: {e}"),
            }
        }
        fn request_stop(&mut self){
            let Some(workspace)=&self.capture_workspace else{return};
            let result=if self.native_active{native_capture::request_stop(workspace)}else{capture_bridge::request_stop(workspace)};
            match result{
                Ok(())=>self.status="Durdurma istendi. Ara kayıt tamamlanırken pencereyi açık tutun.".into(),
                Err(e)=>self.status=format!("Durdurma işareti henüz yazılamadı: {e}"),
            }
        }
        fn create_queue(&mut self){
            let Some(parent)=&self.parent else{self.status="Önce çıktı üst klasörünü seçin.".into();return;};
            match job_queue::create_mixed_desktop(&unique_dir(parent),&self.queue_draft){
                Ok(path)=>{self.queue_draft.clear();self.load_queue(&path);self.status=format!("Kuyruk oluşturuldu: {}. İş sırasını kontrol edin.",path.display());}
                Err(e)=>self.status=format!("Kuyruk oluşturma hatası: {e}"),
            }
        }
        fn load_queue(&mut self,path:&Path){
            self.queue_request=None;self.queue_state=None;self.queue_stop=None;self.queue_live=false;self.queue_retry=false;self.queue_keep_awake=false;self.queue_telegram=false;self.queue_review=None;self.queue_schedule_approved=false;
            match job_queue::load_desktop(path){
                Ok(req)=>{
                    self.queue_state=Some(req.state_file.clone());self.queue_stop=req.stop_file.clone();
                    self.status="Kuyruk yüklendi. İşleri inceleyin; canlı tarama ve tekrar onayları sıfırlandı.".into();
                    self.queue_request=Some(req);
                }
                Err(e)=>self.status=format!("Kuyruk okunamadı: {e}"),
            }
        }
        fn start_queue(&mut self){
            let Some(mut req)=self.queue_request.clone()else{return};
            if req.stop_file.as_ref().is_some_and(|p|p.exists()){self.status="Kuyruk duraklatılmış. Önce duraklatma işaretini kaldırın.".into();return;}
            if req.jobs.iter().any(|j|j.kind!=job_queue::Kind::Import)&&!self.queue_live{
                self.status="Tarama işleri için ayrı onay gerekir.".into();return;
            }
            req.allow_live=self.queue_live;req.retry_failed=self.queue_retry;
            self.queue_live=false;self.queue_retry=false;self.queue_review=None;self.queue_schedule_approved=false;
            self.launch_queue(req);
        }
        fn launch_queue(&mut self,req:job_queue::Request){
            self.launch_queue_job(&req.clone(),move||job_queue::run(req).map_err(|e|e.to_string()));
        }
        fn launch_frozen_queue(&mut self,frozen:job_queue::FrozenQueue){
            let req=frozen.request().clone();
            self.launch_queue_job(&req,move||frozen.run().map_err(|e|e.to_string()));
        }
        fn launch_queue_job(&mut self,req:&job_queue::Request,job:impl FnOnce()->Result<job_queue::State,String>+Send+'static){
            self.queue_state=Some(req.state_file.clone());self.queue_stop=req.stop_file.clone();
            let(tx,rx)=mpsc::channel();self.queue_pending=Some(rx);self.status="Kuyruk çalışıyor…".into();
            let keep_awake=std::mem::take(&mut self.queue_keep_awake);
            let telegram=if std::mem::take(&mut self.queue_telegram){Some(notification::Telegram::from_env())}else{None};
            let notice_request=req.clone();
            std::thread::spawn(move||{
                // The request belongs to this worker thread; drop before reporting.
                // No display, explicit-sleep override or power-plan changes.
                let result=(||->Result<job_queue::State,String>{
                    let _awake=if keep_awake{
                        Some(local_radar_windows_idle::IdleGuard::acquire()
                            .map_err(|e|format!("Uyku engelleme başlatılamadı; kuyruk çalıştırılmadı: {e}"))?)
                    }else{None};
                    job()
                })();
                let notice=telegram.map(|config|config.and_then(|tg|tg.send_completion(&notice_request,&result)));
                let _=tx.send((result,notice));
            });
        }
        fn review_native_schedule(&mut self){
            self.queue_review=None;self.queue_schedule_approved=false;
            let Some(req)=self.queue_request.clone()else{return;};
            match job_queue::FrozenQueue::review_native(req){
                Ok(review)=>{self.queue_review=Some(review);self.status="Zamanlama önizlemesi hazır. Tüm aramaları ve yerel fixture dosyalarını inceleyin.".into();}
                Err(e)=>self.status=e.to_string(),
            }
        }
        // Hold the optional waiting request on the UI thread. Keep it until
        // the worker finishes so there is no unprotected hand-off interval.
        fn install_schedule(&mut self,schedule:queue_schedule::Schedule,description:&str){
            if self.queue_keep_awake{
                match local_radar_windows_idle::IdleGuard::acquire(){
                    Ok(guard)=>self.schedule_idle=Some(guard),
                    Err(e)=>{self.queue_keep_awake=false;self.queue_telegram=false;self.status=format!("Uyku engelleme başlatılamadı; plan kurulmadı: {e}");return;}
                }
            }
            self.queue_schedule=Some(schedule);self.queue_live=false;self.queue_retry=false;
            self.status=format!("{description}. Uygulama açık kalmalı.");
        }
        fn cancel_schedule(&mut self){
            self.queue_schedule=None;self.schedule_idle=None;self.queue_keep_awake=false;self.queue_telegram=false;
        }
        fn schedule_native_queue(&mut self){
            let Some(review)=self.queue_review.take()else{return;};
            let approved=std::mem::take(&mut self.queue_schedule_approved);
            match queue_schedule::Schedule::new_native(review,approved,self.queue_retry,&self.schedule_time,SystemTime::now()){
                Ok(s)=>self.install_schedule(s,"Onaylı kuyruk planlandı"),
                Err(e)=>self.status=format!("Zamanlama hatası: {e}"),
            }
        }
        fn schedule_queue(&mut self){
            let Some(mut req)=self.queue_request.clone()else{return;};
            req.retry_failed=self.queue_retry;req.allow_live=false;
            match queue_schedule::Schedule::new(req,&self.schedule_time,SystemTime::now()){
                Ok(s)=>self.install_schedule(s,"Çevrimdışı kuyruk planlandı"),
                Err(e)=>self.status=format!("Zamanlama hatası: {e}"),
            }
        }
        fn poll_schedule(&mut self){
            let now=SystemTime::now();
            let Some(s)=&self.queue_schedule else{return;};
            match s.timing(now){
                queue_schedule::Timing::Waiting=>{},
                queue_schedule::Timing::Expired=>{self.cancel_schedule();self.status="Başlama zamanı kaçırıldı. Yeniden planlayın.".into();}
                queue_schedule::Timing::Due=>{
                    let Some(s)=self.queue_schedule.take()else{return;};
                    match s.into_frozen(now){
                        Ok(req)=>self.launch_frozen_queue(req),
                        Err(e)=>{self.cancel_schedule();self.status=format!("Planlanan kuyruk başlatılmadı: {e}");}
                    }
                }
            }
        }
        fn detail_approval_key(&self)->(String,String,String){
            (self.detail_links.clone(),self.native_endpoint.clone(),self.native_browser.clone())
        }
        fn start_detail_capture(&mut self){
            let approved=self.detail_live_approval.take();
            if approved.as_ref()!=Some(&self.detail_approval_key()){
                self.status="Bağlantıları ve sürücüyü inceleyip tekrar onaylayın.".into();return;
            }
            let links:Vec<_>=self.detail_links.lines().map(str::trim).filter(|s|!s.is_empty()).map(str::to_owned).collect();
            if let Err(e)=native_capture::validate_detail_links(&links){self.status=e.to_string();return;}
            let Some(parent)=&self.parent else{self.status="Çıktı üst klasörü seçin.".into();return;};
            let workspace=unique_dir(parent);
            let req=native_capture::DetailCaptureRequest{endpoint:self.native_endpoint.clone(),browser:self.native_browser.clone(),workspace:workspace.clone(),links,allow_live:true};
            self.detail_workspace=Some(workspace);
            let(tx,rx)=mpsc::channel();self.detail_capture_pending=Some(rx);self.status="Deneysel detay taraması çalışıyor…".into();
            std::thread::spawn(move||{let _=tx.send(native_capture::capture_details(req).map_err(|e|e.to_string()));});
        }
        fn run_details(&mut self){
            let (Some(records),Some(details),Some(parent))=(&self.detail_records,&self.detail_source,&self.parent)else{
                self.status="Mekân JSON, detay JSON ve çıktı üst klasörünü seçin.".into();return;
            };
            let req=detail_import::ExportRequest{records:records.clone(),details:details.clone(),output:unique_dir(parent).with_extension("detail-report.json")};
            let(tx,rx)=mpsc::channel();self.detail_pending=Some(rx);self.detail_last=None;
            self.status="Yerel detaylar karşılaştırılıyor…".into();
            std::thread::spawn(move||{let _=tx.send(detail_import::export(req).map_err(|e|e.to_string()));});
        }
        fn run_compat(&mut self){
            let (Some(boundaries),Some(records),Some(parent),Some(python),Some(source))=(&self.audit_boundaries,&self.audit_records,&self.parent,&self.python,&self.source)else{
                self.status="Sınır, mekân, çıktı klasörü ve güvenilir Python/kaynak klasörü seçin.".into();return;
            };
            let binary=match std::env::current_exe(){Ok(path)=>path.with_file_name("local-radar.exe"),Err(e)=>{self.status=e.to_string();return;}};
            let req=district_compat::Request{python:python.clone(),source:source.clone(),binary,boundaries:boundaries.clone(),records:records.clone(),site_names:self.audit_site.clone(),output:unique_dir(parent).with_extension("district-compat.json")};
            let(tx,rx)=mpsc::channel();self.compat_pending=Some(rx);self.compat_last=None;
            self.status="Yerel Rust / GEOS karşılaştırması çalışıyor…".into();
            std::thread::spawn(move||{let _=tx.send(district_compat::run(req).map_err(|e|e.to_string()));});
        }
        fn run_audit(&mut self,html:bool){
            let (Some(boundaries),Some(records),Some(parent))=(&self.audit_boundaries,&self.audit_records,&self.parent)else{
                self.status="Sınır klasörü, mekân JSON ve çıktı üst klasörünü seçin.".into();return;
            };
            let output=unique_dir(parent).with_extension(if html{"district-review.html"}else{"district-report.json"});
            let req=match district_data::desktop_request(boundaries,records,self.audit_site.as_deref(),output){
                Ok(req)=>req,
                Err(e)=>{self.status=e.to_string();return;}
            };
            let (tx,rx)=mpsc::channel();
            self.audit_pending=Some(rx);self.audit_last=None;
            self.status="Yerel ilçe sınırları inceleniyor…".into();
            std::thread::spawn(move||{let result=if html{district_data::export_review(req)}else{district_data::export(req)};let _=tx.send(result.map_err(|e|e.to_string()));});
        }
        fn run_demo(&mut self){
            let Some(parent)=&self.parent else{self.status="Önce çıktı klasörü seçin.".into();return};
            let output=unique_dir(parent);
            self.start(move||{
                let mut req:bundle::Request=serde_json::from_str(include_str!("../../examples/offline_request.json")).map_err(|e|e.to_string())?;
                req.output_dir=output;req.today=date();bundle::run(req).map_err(|e|e.to_string())
            });
        }
    }
    fn file_label(ui:&mut egui::Ui,path:&Option<PathBuf>){
        ui.label(path.as_ref().map(|p|p.display().to_string()).unwrap_or_else(||"Seçilmedi".into()));
    }
    impl eframe::App for App{
        fn ui(&mut self,root:&mut egui::Ui,_frame:&mut eframe::Frame){
            let ctx=root.ctx().clone();
            self.check();
            if self.queue_schedule.is_none()&&self.queue_pending.is_none(){self.schedule_idle=None;}
            if ctx.input(|i|i.viewport().close_requested()){
                if self.queue_schedule.is_some(){self.cancel_schedule();}
                self.queue_review=None;self.queue_schedule_approved=false;self.queue_keep_awake=false;self.queue_telegram=false;
                if self.busy(){
                    ctx.send_viewport_cmd(egui::ViewportCommand::CancelClose);
                }else if !self.discard_on_close&&self.profile_loaded.as_ref().is_none_or(|p|*p!=self.preferences()){
                    if let Err(e)=self.save_preferences(){
                        self.profile_close_error=Some(e.clone());self.status=format!("Ayarlar kaydedilemedi: {e}");
                        ctx.send_viewport_cmd(egui::ViewportCommand::CancelClose);
                    }
                }
            }
            if !ctx.input(|i|i.viewport().close_requested()){self.poll_schedule();}
            if self.busy()||self.driver_check.is_some(){ctx.request_repaint_after(Duration::from_millis(100));}
            egui::CentralPanel::default().show_inside(root,|ui|{
                egui::ScrollArea::vertical().show(ui,|ui|{
                    ui.heading("Local Radar · Rust");
                    ui.label("Deneysel masaüstü · çevrimdışı ve isteğe bağlı hibrit tarama");
                    ui.separator();
                    if let Some(error)=self.profile_close_error.clone(){
                        ui.colored_label(egui::Color32::LIGHT_RED,format!("Kapatma iptal edildi; ayarlar korunamadı: {error}"));
                        if ui.button("Kaydetmeyi tekrar dene").clicked(){self.status=match self.save_preferences(){Ok(())=>"Ayarlar kaydedildi; pencereyi kapatabilirsiniz.".into(),Err(e)=>{self.profile_close_error=Some(e.clone());e}};}
                        if ui.button("Kaydetmeden kapat (değişiklikleri bırak)").clicked(){self.discard_on_close=true;ctx.send_viewport_cmd(egui::ViewportCommand::Close);}
                    }
                    ui.add_enabled_ui(!self.busy(),|ui|{
                        ui.horizontal(|ui|{
                            if ui.button("Ayarları kaydet").clicked(){
                                self.status=match self.save_preferences(){Ok(())=>"Ayarlar kaydedildi.".into(),Err(e)=>e};
                            }
                            if ui.button("Kayıtlı ayarları yükle").clicked(){
                                match self.profile_path.as_ref().ok_or_else(||"Ayar dosyası yolu yok.".into()).and_then(|p|desktop_preferences::load_snapshot(p).map_err(|e|e.to_string())){
                                    Ok((p,bytes))=>{self.apply_preferences(&p);self.profile_loaded=Some(p);self.profile_bytes=Some(bytes);self.profile_close_error=None;self.status="Ayarlar yüklendi. Tarama onayları sıfırlandı.".into();}
                                    Err(e)=>self.status=e,
                                }
                            }
                        });
                        ui.heading("1. Dosyalar");
                        ui.horizontal(|ui|{
                            if ui.button("Ham / yarım kalan tarama seç").clicked(){if let Some(p)=rfd::FileDialog::new().add_filter("JSON",&["json"]).pick_file(){self.raw=Some(p);}}
                            file_label(ui,&self.raw);
                        });
                        ui.horizontal(|ui|{
                            if ui.button("Manuel kayıt seç (isteğe bağlı)").clicked(){if let Some(p)=rfd::FileDialog::new().add_filter("JSON",&["json"]).pick_file(){self.manual=Some(p);}}
                            if ui.button("Temizle").clicked(){self.manual=None;}
                            file_label(ui,&self.manual);
                        });
                        ui.horizontal(|ui|{
                            if ui.button("Çıktı üst klasörü seç").clicked(){if let Some(p)=rfd::FileDialog::new().pick_folder(){self.parent=Some(p);}}
                            file_label(ui,&self.parent);
                        });
                        ui.separator();
                        ui.heading("2. Bölge ve filtreler");
                        egui::Grid::new("filters").num_columns(2).spacing([12.0,8.0]).show(ui,|ui|{
                            for (label,value) in [("İlçe",&mut self.district),("Enlem",&mut self.lat),("Boylam",&mut self.lon),("Yarıçap (km)",&mut self.radius),("En az puan",&mut self.min_rating),("En az yorum",&mut self.min_reviews)]{
                                ui.label(label);ui.text_edit_singleline(value);ui.end_row();
                            }
                        });
                        ui.label("Örnek koordinatlar Nizip içindir; kendi verinize göre değiştirin.");
                        ui.horizontal_wrapped(|ui|{
                            for (i,name) in SECTIONS.iter().enumerate(){ui.checkbox(&mut self.selected[i],*name);}
                        });
                        ui.checkbox(&mut self.food_only,"Rehberde yalnız yemek kategorileri");
                        ui.separator();
                        ui.heading("3. İşlem");
                        ui.horizontal(|ui|{
                            if ui.button("Ham veriyi işle").clicked(){
                                match self.input().and_then(|i|desktop_request::build(i).map_err(|e|e.to_string())){
                                    Ok(req)=>self.start(move||legacy_import::run(req).map_err(|e|e.to_string())),
                                    Err(e)=>self.status=e,
                                }
                            }
                            if ui.button("Örnek verilerle dene").clicked(){self.run_demo();}
                        });
                    });
                    ui.separator();
                    ui.collapsing("4. Hibrit canlı tarama (Python/Playwright gerekli)",|ui|{
                        ui.add_enabled_ui(!self.busy(),|ui|{
                            ui.label("Kaynak Python tarayıcı katmanı kullanılır. Üstteki bölge ve filtre ayarlarından yeni bir istek hazırlayabilirsiniz.");
                            ui.horizontal(|ui|{
                                if ui.button("Python.exe seç").clicked(){if let Some(p)=rfd::FileDialog::new().add_filter("EXE",&["exe"]).pick_file(){self.python=Some(p);}}
                                file_label(ui,&self.python);
                            });
                            ui.horizontal(|ui|{
                                if ui.button("Rust dalı kaynak klasörü seç").clicked(){if let Some(p)=rfd::FileDialog::new().pick_folder(){self.source=Some(p);}}
                                file_label(ui,&self.source);
                            });
                            ui.label("Arama kelimeleri (virgülle ayırın)");
                            ui.text_edit_singleline(&mut self.keywords);
                            ui.checkbox(&mut self.fixed_grid,"Sabit ızgara");
                            if self.fixed_grid{ui.horizontal(|ui|{ui.label("Hücre (km)");ui.text_edit_singleline(&mut self.cell_width);});}
                            if ui.button("Yeni tarama isteği hazırla").clicked(){self.prepare_capture();}
                            ui.label("Ya da daha önce kaydettiğiniz istek dosyasını yükleyin.");
                            if ui.button("Canlı tarama isteği seç").clicked(){
                                if let Some(path)=rfd::FileDialog::new().add_filter("JSON",&["json"]).pick_file(){self.load_capture(&path);}
                            }
                            if let Some(req)=&self.live_request{
                                ui.label(format!("Tarama ayarları: {}",req.capture_config.display()));
                                ui.label(format!("Ara kayıt: {}",req.workspace.display()));
                                ui.label(format!("Çıktı: {}",req.bundle.output_dir.display()));
                                ui.label(format!("İlçe: {} · {} alan",req.bundle.request.district,req.bundle.request.areas.len()));
                                if req.resume{ui.label("Yarım kalan taramaya devam etme isteği.");}
                                ui.checkbox(&mut self.live_approved,"Ayarları kontrol ettim, canlı taramayı başlatmayı onaylıyorum.");
                                if ui.add_enabled(self.live_approved,egui::Button::new("Hibrit taramayı başlat")).clicked(){self.start_capture();}
                            }
                        });
                        if self.pending.is_some()&&self.capture_workspace.is_some()&&ui.button("Taramayı durdur").clicked(){self.request_stop();}
                        if let Some(log)=&self.capture_log{
                            ui.label(log.display().to_string());
                            if log.is_file()&&ui.button("Tarama günlüğünü aç").clicked(){
                                if let Err(e)=open_local(log){self.status=format!("Günlük açılamadı: {e}");}
                            }
                        }
                    });
                    ui.collapsing("5. Native Rust tarama (deneysel)",|ui|{
                        ui.add_enabled_ui(!self.busy(),|ui|{
                            ui.label("Yerel Edge/Chrome WebDriver ayrıca başlatılmalıdır. Python gerekmez.");
                            ui.horizontal(|ui|{
                                ui.label("Tarayıcı");
                                egui::ComboBox::from_id_salt("native_browser").selected_text(&self.native_browser).show_ui(ui,|ui|{
                                    ui.selectable_value(&mut self.native_browser,"MicrosoftEdge".to_owned(),"Edge");
                                    ui.selectable_value(&mut self.native_browser,"chrome".to_owned(),"Chrome");
                                });
                            });
                            ui.label("Yerel sürücü adresi");
                            ui.text_edit_singleline(&mut self.native_endpoint);
                            if ui.add_enabled(self.driver_check.is_none(),egui::Button::new("Sürücü durumunu kontrol et")).clicked(){self.check_driver();}
                            ui.label("Arama kelimeleri (virgülle ayırın)");
                            ui.text_edit_singleline(&mut self.native_keywords);
                            ui.horizontal(|ui|{ui.label("Sabit hücre (km)");ui.text_edit_singleline(&mut self.native_width);});
                            if ui.button("Native arama planı hazırla").clicked(){self.prepare_native();}
                            ui.collapsing("Adaptif tarama (en fazla beş aşama)",|ui|{
                                ui.label("Kök planı çalıştırıp tamamladıktan sonra takip planı oluşturun. Her aşama ayrı onay ve ayrı çıktı gerektirir.");
                                if ui.button("Adaptif kök planı hazırla").clicked(){self.prepare_adaptive();}
                                if ui.button("Kayıtlı adaptif oturum seç").clicked(){
                                    if let Some(path)=rfd::FileDialog::new().add_filter("JSON",&["json"]).pick_file(){
                                        self.adaptive_session=Some(path);self.adaptive_report=None;self.adaptive_followups.clear();
                                        self.native_request=None;self.native_approved=false;
                                    }
                                }
                                file_label(ui,&self.adaptive_session);
                                if ui.add_enabled(self.adaptive_session.is_some(),egui::Button::new("Takip planını hazırla")).clicked(){self.prepare_adaptive_followup();}
                                ui.label("İleri aşamalar: kök dışındaki tamamlanmış ara kayıt klasörlerini sırasıyla ekleyin (en fazla 4).");
                                for (index,path) in self.adaptive_followups.iter().enumerate(){
                                    ui.label(format!("{}. aşama: {}",index+2,path.display()));
                                }
                                ui.horizontal_wrapped(|ui|{
                                    if ui.add_enabled(self.adaptive_session.is_some()&&self.adaptive_followups.len()<4,egui::Button::new("Tamamlanmış aşama ekle")).clicked(){
                                        if let Some(path)=rfd::FileDialog::new().pick_folder(){
                                            self.adaptive_followups.push(path);self.native_request=None;self.native_approved=false;self.adaptive_report=None;
                                        }
                                    }
                                    if ui.add_enabled(!self.adaptive_followups.is_empty(),egui::Button::new("Son aşamayı çıkar")).clicked(){
                                        self.adaptive_followups.pop();self.native_request=None;self.native_approved=false;self.adaptive_report=None;
                                    }
                                });
                                if ui.add_enabled(self.adaptive_session.is_some(),egui::Button::new("Zincirin sonraki planını hazırla")).clicked(){self.prepare_adaptive_chain();}
                                if ui.add_enabled(self.adaptive_session.is_some(),egui::Button::new("Seçilen tamamlanmış aşamaları birleştir")).clicked(){self.merge_adaptive_chain();}
                                if ui.button("İki tamamlanmış adaptif aşamayı birleştir (eski)").clicked(){self.merge_adaptive();}
                                if let Some(path)=&self.adaptive_report{
                                    if ui.button("Yoğunluk karar raporunu aç").clicked(){if let Err(e)=open_local(path){self.status=e;}}
                                }
                            });
                            ui.label("Arama sayısı alan, hücre ve kelimelere göre belirlenir; önce planı inceleyin. Hazırlama tarama başlatmaz.");
                            if ui.button("Native istek seç").clicked(){
                                if let Some(path)=rfd::FileDialog::new().add_filter("JSON",&["json"]).pick_file(){self.load_native(&path);}
                            }
                            if ui.button("Tamamlanan kartları çevrimdışı kurtar").clicked(){
                                if let Some(path)=rfd::FileDialog::new().add_filter("JSON",&["json"]).pick_file(){self.recover_native(&path);}
                            }
                            if ui.button("Yarım kalan native tarama isteği seç").clicked(){
                                if let Some(path)=rfd::FileDialog::new().add_filter("JSON",&["json"]).pick_file(){self.load_native_mode(&path,true);}
                            }
                            if let Some(req)=&self.native_request{
                                if self.native_resume_mode{
                                    ui.label("Devam modu: önceki plan doğrulanır, tamamlanan aramalar atlanır. Onayla başlatırsanız eski STOP işareti kaldırılır.");
                                }
                                ui.label(format!("{} · {} arama · {}",req.browser,req.searches.len(),req.endpoint));
                                ui.label(format!("Ara kayıt: {}",req.workspace.display()));
                                ui.label(format!("Çıktı: {}",req.bundle.output_dir.display()));
                                ui.collapsing("Planlanan aramalar",|ui|{
                                    let height=ui.text_style_height(&egui::TextStyle::Body);
                                    egui::ScrollArea::vertical().max_height(160.0).show_rows(ui,height,req.searches.len(),|ui,range|{
                                        for i in range{
                                            let url=&req.searches[i].url;
                                            ui.add(egui::Label::new(url).truncate()).on_hover_text(url);
                                        }
                                    });
                                });
                                ui.checkbox(&mut self.native_approved,"Arama planını kontrol ettim ve başlatmayı onaylıyorum.");
                                if ui.add_enabled(self.native_approved,egui::Button::new("Native taramayı başlat")).clicked(){self.start_native();}
                            }
                        });
                        if self.native_active{
                            if let Some(workspace)=&self.capture_workspace{
                                if let Ok(p)=native_capture::read_progress(workspace){
                                    ui.add(egui::ProgressBar::new(p.completed as f32/p.total as f32).text(format!("{}/{} arama · {} kart",p.completed,p.total,p.cards)));
                                }
                            }
                            if self.pending.is_some()&&ui.button("Native taramayı durdur").clicked(){self.request_stop();}
                        }
                    });
                    ui.collapsing("6. Yerel ilçe denetimi",|ui|{
                        ui.add_enabled_ui(!self.busy(),|ui|{
                            ui.label("ADM1/ADM2 ve mevcut mekân JSON'unu seçin. Kaynak dosyalar değişmez, internet gerekmez.");
                            ui.horizontal(|ui|{
                                if ui.button("Sınır klasörü seç").clicked(){if let Some(p)=rfd::FileDialog::new().pick_folder(){self.audit_boundaries=Some(p);}}
                                file_label(ui,&self.audit_boundaries);
                            });
                            ui.horizontal(|ui|{
                                if ui.button("Mekân JSON seç").clicked(){if let Some(p)=rfd::FileDialog::new().add_filter("JSON",&["json"]).pick_file(){self.audit_records=Some(p);}}
                                file_label(ui,&self.audit_records);
                            });
                            ui.horizontal(|ui|{
                                if ui.button("İl/ilçe adları JSON (isteğe bağlı)").clicked(){if let Some(p)=rfd::FileDialog::new().add_filter("JSON",&["json"]).pick_file(){self.audit_site=Some(p);}}
                                if ui.button("Temizle").clicked(){self.audit_site=None;}
                                file_label(ui,&self.audit_site);
                            });
                            ui.label("Rapor, seçilen çıktı üst klasörüne yeni dosya olarak yazılır.");
                            ui.horizontal_wrapped(|ui|{
                                if ui.button("İnceleme raporu (HTML)").clicked(){self.run_audit(true);}
                                if ui.button("Ham denetim raporu (JSON)").clicked(){self.run_audit(false);}
                                if ui.button("Rust / Python GEOS uyumluluk raporu").clicked(){self.run_compat();}
                            });
                            ui.label("Uyumluluk: hibrit bölümde seçilen güvenilir Python ve kaynak klasörü, kurulu Shapely ve yanındaki CLI EXE gerekir. Saf Rust farkları korunur; veri değiştirilmez.");
                            ui.horizontal(|ui|{
                                if ui.button("Python seç").clicked(){if let Some(p)=rfd::FileDialog::new().add_filter("EXE",&["exe"]).pick_file(){self.python=Some(p);}}
                                file_label(ui,&self.python);
                            });
                            ui.horizontal(|ui|{
                                if ui.button("Kaynak klasörünü seç").clicked(){if let Some(p)=rfd::FileDialog::new().pick_folder(){self.source=Some(p);}}
                                if ui.button("Paketteki kaynakları seç").clicked(){
                                    match std::env::current_exe().ok().and_then(|p|p.parent().map(|d|d.join("python-source"))){
                                        Some(path) if path.join("rust/bridge/capture.py").is_file()&&path.join("rust/tests/district_compare_local.py").is_file()=>self.source=Some(path),
                                        _=>self.status="Paket kaynakları bulunamadı; kaynak klasörünü elle seçin.".into(),
                                    }
                                }
                                file_label(ui,&self.source);
                            });
                        });
                        if let Some(report)=&self.compat_last{
                            ui.label(format!("{} kayıt · {} doğrudan eşleşme · {} GEOS çözümü · {} çözümsüz",report.records,report.rust_match,report.legacy_boundary_resolution,report.unresolved));
                            ui.label(format!("Saf Rust farkı: {}",report.strict_mismatches));
                            if ui.button("Uyumluluk raporunu aç").clicked(){if let Err(e)=open_local(&report.output){self.status=e;}}
                        }
                        if let Some(report)=&self.audit_last{
                            ui.label(format!("{} il · {} ilçe · {} kayıt",report.provinces,report.districts,report.records));
                            for (key,label) in [("ic","Sınır içinde"),("yakin","250 m içinde"),("orta","250–1000 m"),("uzak","1000 m üzerinde"),("koordinat_yok","Koordinat yok/geçersiz")]{
                                ui.label(format!("{label}: {}",report.counts.get(key).copied().unwrap_or(0)));
                            }
                            ui.separator();
                            ui.label("Kaynak il/ilçe ile karşılaştırma");
                            for (key,label) in [
                                ("match","İl ve ilçe eşleşiyor"),("province_mismatch","İl uyuşmuyor"),
                                ("district_mismatch","İlçe uyuşmuyor"),("outside_boundary_review","Sınır dışında — incele"),
                                ("boundary_uncertain_review","Sınır/eşik belirsiz — incele"),
                                ("district_match_province_unknown","İlçe aynı, kaynak il yok"),
                                ("province_match_district_unknown","İl aynı, kaynak ilçe yok"),
                                ("source_unknown","Kaynak il/ilçe yok"),("missing_coordinates","Koordinat yok/geçersiz")
                            ]{
                                ui.label(format!("{label}: {}",report.comparison_counts.get(key).copied().unwrap_or(0)));
                            }
                            ui.label("Sınır sonucu koordinatın doğru mekâna ait olduğunu kanıtlamaz.");
                            ui.label(report.output.display().to_string());
                            if ui.button("Denetim raporunu aç").clicked(){if let Err(e)=open_local(&report.output){self.status=e;}}
                        }
                    });
                    ui.collapsing("7. Gece / toplu işlem kuyruğu",|ui|{
                        ui.add_enabled_ui(!self.busy(),|ui|{
                            ui.label("Yerel kuyruk JSON dosyası seçin. Otomatik yayın yok; zamanlama çevrimdışı veya ayrıca onaylanan native işler için.");
                            ui.horizontal(|ui|{
                                ui.label("Eklenecek iş türü:");
                                egui::ComboBox::from_id_salt("queue-create-kind").selected_text(format!("{:?}",self.queue_create_kind)).show_ui(ui,|ui|{
                                    ui.selectable_value(&mut self.queue_create_kind,job_queue::Kind::Import,"Çevrimdışı import");
                                    ui.selectable_value(&mut self.queue_create_kind,job_queue::Kind::Native,"Native tarama");
                                    ui.selectable_value(&mut self.queue_create_kind,job_queue::Kind::Capture,"Hibrit tarama");
                                });
                            });
                            if ui.button("Seçili türde istek dosyaları ekle").clicked(){
                                if let Some(paths)=rfd::FileDialog::new().add_filter("JSON",&["json"]).pick_files(){
                                    if self.queue_draft.len()+paths.len()>1000{
                                        self.status="Kuyruk en fazla 1000 iş içerebilir.".into();
                                    }else{
                                        for path in paths{self.queue_draft.push((path,self.queue_create_kind));}
                                    }
                                }
                            }
                            if !self.queue_draft.is_empty(){
                                ui.label(format!("Yeni kuyruk taslağı: {} iş",self.queue_draft.len()));
                                let mut action=None;
                                egui::ScrollArea::vertical().max_height(160.0).show(ui,|ui|{
                                    for (i,(path,kind)) in self.queue_draft.iter().enumerate(){
                                        ui.horizontal(|ui|{
                                            if ui.add_enabled(i>0,egui::Button::new("↑")).clicked(){action=Some((i,0));}
                                            if ui.add_enabled(i+1<self.queue_draft.len(),egui::Button::new("↓")).clicked(){action=Some((i,1));}
                                            if ui.button("Sil").clicked(){action=Some((i,2));}
                                            ui.label(format!("{} · {:?} · {}",i+1,kind,path.display()));
                                        });
                                    }
                                });
                                if let Some((i,operation))=action{
                                    match operation{0=>self.queue_draft.swap(i,i-1),1=>self.queue_draft.swap(i,i+1),_=>{self.queue_draft.remove(i);}}
                                }
                                ui.horizontal(|ui|{
                                    if ui.button("Taslağı yeni kuyruk olarak kaydet").clicked(){self.create_queue();}
                                    if ui.button("Taslağı temizle").clicked(){self.queue_draft.clear();}
                                });
                            }
                            if ui.button("Kuyruk dosyası seç").clicked(){
                                if let Some(path)=rfd::FileDialog::new().add_filter("JSON",&["json"]).pick_file(){self.load_queue(&path);}
                            }
                            if let Some(req)=&self.queue_request{
                                ui.label(format!("{} iş · {}",req.jobs.len(),req.state_file.display()));
                                ui.collapsing("İş listesi",|ui|{
                                    egui::ScrollArea::vertical().max_height(140.0).show(ui,|ui|{
                                        for j in &req.jobs{ui.label(format!("{} · {:?} · {}",j.id,j.kind,j.request.display()));}
                                    });
                                });
                                ui.checkbox(&mut self.queue_live,"Planı inceledim; varsa canlı tarama işlerini onaylıyorum.");
                                ui.checkbox(&mut self.queue_retry,"Hatalı veya yarım işleri kontrol ettim, tekrar dene.");
                                ui.checkbox(&mut self.queue_keep_awake,"Kuyruk beklerken ve çalışırken otomatik uykuyu engelle (tek seferlik).");
                                ui.checkbox(&mut self.queue_telegram,"Kuyruk sonunda Telegram özet bildirimi gönder (tek seferlik).");
                                ui.label("Telegram: LOCAL_RADAR_TELEGRAM_TOKEN ve LOCAL_RADAR_TELEGRAM_CHAT_ID ortam değişkenleri. Yalnız durum/sayılar gönderilir; hata bildirimi kuyruğu değiştirmez.");
                                ui.label("Ekran kapanabilir. Elle uyku, kapak kapatma ve güç kesintisi engellenmez.");
                                if ui.button("Kuyruğu başlat / devam et").clicked(){self.start_queue();}
                                ui.label("Tek seferlik zamanlama (Türkiye saati, gg.aa.yyyy SS:dd)");
                                ui.label("Python: çevrimdışı fixture veya sabit grid canlı plan. Toplam arama sayısını inceleyin. Devam ve manuel kayıt zamanlanamaz.");
                                ui.text_edit_singleline(&mut self.schedule_time);
                                if ui.button("Çevrimdışı kuyruğu planla").clicked(){self.schedule_queue();}
                                if ui.button("Native / Python kuyruk planını incele").clicked(){self.review_native_schedule();}
                                if let Some(review)=&self.queue_review{
                                    let preview=review.preview();
                                    if let Some(total)=preview.first(){ui.label(total);}
                                    let height=ui.text_style_height(&egui::TextStyle::Body);
                                    egui::ScrollArea::vertical().max_height(180.0).show_rows(ui,height,preview.len().saturating_sub(1),|ui,range|{
                                        for i in range{
                                            let line=&preview[i+1];
                                            ui.add(egui::Label::new(line).truncate()).on_hover_text(line);
                                        }
                                    });
                                    ui.checkbox(&mut self.queue_schedule_approved,"Listelenen aramaları (CANLI dahil) ve güvenilir yerel Python kaynaklarını belirtilen saatte çalıştırmayı onaylıyorum.");
                                    if ui.add_enabled(self.queue_schedule_approved,egui::Button::new("Onaylanan kuyruğu planla")).clicked(){self.schedule_native_queue();}
                                }
                            }
                            if let Some(path)=&self.queue_stop{
                                if path.is_file()&&ui.button("Duraklatma işaretini kaldır").clicked(){
                                    if let Some(req)=&self.queue_request{
                                        self.status=match job_queue::clear_pause(req){Ok(())=>"Duraklatma kaldırıldı; kuyruk kendiliğinden başlamaz.".into(),Err(e)=>e.to_string()};
                                    }
                                }
                            }
                        });
                        if self.queue_schedule.is_some(){
                            ui.label(format!("Planlanan başlangıç: {} (Türkiye saati)",self.schedule_time));
                            ui.label("Uygulama açık kalmalı; 5 dakikadan fazla gecikmede plan iptal olur.");
                            if self.schedule_idle.is_some(){ui.label("Otomatik uyku engelleme etkin.");}
                            if ui.button("Zamanlamayı iptal et").clicked(){self.cancel_schedule();self.status="Zamanlama iptal edildi.".into();}
                        }
                        if self.queue_pending.is_some()&&ui.button("Sonraki işe geçmeden duraklat").clicked(){
                            if let Some(path)=&self.queue_stop{
                                self.status=match job_queue::request_pause(path){Ok(())=>"Duraklatma istendi; mevcut iş tamamlanınca duracak.".into(),Err(e)=>e.to_string()};
                            }
                        }
                        if let Some(path)=&self.queue_state{
                            if let Ok(state)=job_queue::read_state(path){
                                ui.label(format!("{} tamamlandı · {} hata · {} boş sonuç · {} çalışıyor",state.entries.iter().filter(|e|e.status=="done").count(),state.entries.iter().filter(|e|e.status=="failed").count(),state.entries.iter().filter(|e|e.status=="completed_empty").count(),state.entries.iter().filter(|e|e.status=="running").count()));
                                ui.collapsing("Son iş durumları",|ui|{
                                    egui::ScrollArea::vertical().max_height(160.0).show(ui,|ui|{
                                        for e in state.entries.iter().rev().take(30){ui.label(format!("{} · {} · {}",e.id,e.status,e.message));}
                                    });
                                });
                                if path.is_file()&&ui.button("Kuyruk durum dosyasını aç").clicked(){if let Err(e)=open_local(path){self.status=e;}}
                            }
                        }
                    });
                    ui.collapsing("8. Yerel mekân detayları",|ui|{
                        ui.add_enabled_ui(!self.busy(),|ui|{
                            ui.label("Mevcut mekân ve detay JSON dosyalarını seçin. İnternet bağlantısı kurulmaz; kaynaklar değiştirilmez.");
                            ui.horizontal(|ui|{
                                if ui.button("Mekân JSON seç").clicked(){if let Some(p)=rfd::FileDialog::new().add_filter("JSON",&["json"]).pick_file(){self.detail_records=Some(p);}}
                                file_label(ui,&self.detail_records);
                            });
                            ui.horizontal(|ui|{
                                if ui.button("Detay JSON seç").clicked(){if let Some(p)=rfd::FileDialog::new().add_filter("JSON",&["json"]).pick_file(){self.detail_source=Some(p);}}
                                file_label(ui,&self.detail_source);
                            });
                            if ui.button("Detay raporu oluştur").clicked(){self.run_details();}
                        });
                        if let Some(r)=&self.detail_last{
                            ui.label(format!("{} kayıt · {} güncellenen · {} detay kararı",r.records,r.updated,r.decisions));
                            for (key,n) in &r.counts{ui.label(format!("{key}: {n}"));}
                            ui.label(r.output.display().to_string());
                            if ui.button("Detay raporunu aç").clicked(){if let Err(e)=open_local(&r.output){self.status=e;}}
                        }
                    });
                    ui.collapsing("9. Native detay taraması (deneysel)",|ui|{
                        ui.add_enabled_ui(!self.busy(),|ui|{
                            ui.label("Yerel WebDriver ayarları native tarama bölümünden alınır. Her satıra inceleyip seçtiğiniz bir mekân bağlantısı yazın (1–20).");
                            ui.label(format!("{} · {}",self.native_browser,self.native_endpoint));
                            if ui.text_edit_multiline(&mut self.detail_links).changed(){self.detail_live_approval=None;}
                            let key=self.detail_approval_key();
                            let mut approved=self.detail_live_approval.as_ref()==Some(&key);
                            if ui.checkbox(&mut approved,"Bu bağlantıları ve sürücüyü inceledim; canlı okumayı onaylıyorum.").changed(){
                                self.detail_live_approval=if approved{Some(key)}else{None};
                            }
                            if ui.add_enabled(approved,egui::Button::new("Detay taramasını başlat")).clicked(){self.start_detail_capture();}
                        });
                        if let Some(path)=self.detail_workspace.clone(){
                            ui.label(path.display().to_string());
                            if self.detail_capture_pending.is_some()&&ui.button("Detay taramasını durdur").clicked(){
                                self.status=match native_capture::request_stop(&path){Ok(())=>"Durdurma istendi.".into(),Err(e)=>e.to_string()};
                            }
                            if path.join("coverage.json").is_file()&&ui.button("Kapsam raporunu aç").clicked(){
                                if let Err(e)=open_local(&path.join("coverage.json")){self.status=e;}
                            }
                            if self.detail_capture_pending.is_none()&&path.join("details.json").is_file(){
                                if ui.button("Toplanan detay dosyasını aç").clicked(){if let Err(e)=open_local(&path.join("details.json")){self.status=e;}}
                                if ui.button("Detay dosyasını yerel rapora seç (kısmi olabilir)").clicked(){
                                    self.detail_source=Some(path.join("details.json"));
                                    self.status="Detay dosyası seçildi. Kapsam raporunu ve kaynak mekânları inceleyin.".into();
                                }
                            }
                        }
                    });
                    ui.separator();
                    if self.busy(){ui.spinner();}
                    ui.label(&self.status);
                    if let Some(summary)=&self.last{
                        let folder=summary.output_dir.clone();
                        let mut error=None;
                        ui.label(folder.display().to_string());
                        ui.horizontal(|ui|{
                            for (label,path) in [("Klasörü aç",folder.clone()),("HTML rehber",folder.join("guide.html")),("Excel",folder.join("places.xlsx")),("Elenenler",folder.join("excluded.csv"))]{
                                if ui.button(label).clicked(){if let Err(e)=open_local(&path){error=Some(e);}}
                            }
                        });
                        let coverage=folder.join("adaptive-coverage.json");
                        if coverage.is_file()&&ui.button("Adaptif kapsam raporu").clicked(){if let Err(e)=open_local(&coverage){error=Some(e);}}
                        let popular=folder.join("popular.html");
                        if popular.is_file()&&ui.button("Neler yenir?").clicked(){
                            if let Err(e)=open_local(&popular){error=Some(e);}
                        }
                        if let Some(e)=error{self.status=format!("Dosya açılamadı: {e}");}
                    }
                    ui.add_space(12.0);
                    ui.label("Canlı tarama native veya hibrit deneysel özelliktir. Kaynak dosyaları değiştirmez ve GitHub'a yayın yapmaz.");
                });
            });
        }
    }
    pub fn run()->eframe::Result{
        let options=eframe::NativeOptions{viewport:egui::ViewportBuilder::default().with_inner_size([760.0,720.0]).with_min_inner_size([480.0,520.0]),..Default::default()};
        eframe::run_native("Local Radar · Rust (deneysel)",options,Box::new(|_cc|Ok(Box::new(App::new()))))
    }
}
#[cfg(windows)]
fn main()->eframe::Result{windows_app::run()}
#[cfg(not(windows))]
fn main(){eprintln!("The native preview is Windows-only.");}
