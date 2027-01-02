"""Private demo UI for Local Radar station matching; no publish or billing switch."""
import os
import queue
import threading
import tkinter as tk
from pathlib import Path
from tkinter import ttk, filedialog, messagebox
import webbrowser
from urllib.parse import urlencode

from . import station_match as m


class StationMatchWindow:
    def __init__(self, parent, language="tr"):
        self.tr = language == "tr"
        self.window = tk.Toplevel(parent)
        self.window.title(self.t("İstasyon eşleştirme · Demo", "Station matching · Demo"))
        self.window.geometry("780x560")
        self.window.minsize(660, 460)
        self.window.protocol("WM_DELETE_WINDOW", self.close)
        self.output = Path.cwd() / "output" / "station-match-demo-v1"
        self.source = None
        self.events = queue.Queue()
        self.stop = threading.Event()
        self.busy = False
        self.plan = self.state = None
        body = ttk.Frame(self.window, padding=10)
        body.pack(fill="both", expand=True)
        ttk.Label(body, text=self.t(
            "50 istasyon · Gaziantep/Kocaeli · en çok 100 ücretsiz Place ID isteği.\nYalnız demo ve adaylar: komut hiçbir Atlas verisini güncellemez.",
            "50 stations · Gaziantep/Kocaeli · at most 100 no-cost Place ID requests.\nPrototype only: no Atlas data is changed."),
            justify="left", wraplength=640).pack(anchor="w")
        files = ttk.Frame(body)
        files.pack(fill="x", pady=5)
        ttk.Button(files, text=self.t("Kaynak klasörü (isteğe bağlı)", "Source folder (optional)"),
                   command=self.choose_source).pack(side="left")
        self.source_label = tk.StringVar(value=self.t("Sabit GitHub kaynak sürümü", "Pinned GitHub source"))
        ttk.Label(files, textvariable=self.source_label).pack(side="left", padx=6, fill="x", expand=True)
        self.prepare_button = ttk.Button(body, text=self.t("50 istasyonu hazırla", "Prepare 50 stations"),
                                         command=self.prepare)
        self.prepare_button.pack(anchor="w")
        keybar = ttk.Frame(body)
        keybar.pack(fill="x", pady=8)
        ttk.Label(keybar, text="Maps Demo Key").pack(side="left")
        self.key = tk.StringVar(value="")
        self.key_entry = ttk.Entry(keybar, textvariable=self.key, show="*")
        self.key_entry.pack(side="left", fill="x", expand=True, padx=6)
        ttk.Button(keybar, text=self.t("Ücretsiz anahtar al", "Get free key"),
                   command=lambda:webbrowser.open("https://developers.google.com/maps/demo-key")).pack(side="right")
        ttk.Label(body, text=self.t("Anahtarı yalnız burada gir; kaydedilmez. Kart/ücretli alan yok. Günlük kota dolduğunda durur.",
                                   "Enter key only here; not stored. No card/paid fields. Stops at quota."),
                  wraplength=640).pack(anchor="w")
        actions = ttk.Frame(body)
        actions.pack(fill="x", pady=5)
        self.run_button = ttk.Button(actions, text=self.t("Demo eşleştirmeyi başlat", "Run demo"),
                                      command=self.run, state="disabled")
        self.run_button.pack(side="left")
        self.stop_button = ttk.Button(actions, text=self.t("Durdur", "Stop"), command=self.stop.set, state="disabled")
        self.stop_button.pack(side="left", padx=6)
        ttk.Button(actions, text=self.t("Seçili adayı haritada incele", "Inspect selected candidate"),
                   command=self.open_candidate).pack(side="right")
        self.info = tk.StringVar(value=self.t("Henüz çalıştırılmadı.", "Not run."))
        ttk.Label(body, textvariable=self.info, wraplength=640, justify="left").pack(fill="x", pady=3)
        table = ttk.Frame(body)
        table.pack(fill="both", expand=True)
        columns=("province","kind","station","status","candidates")
        self.tree=ttk.Treeview(table,columns=columns,show="headings",selectmode="browse")
        for col,label,width in zip(columns,(self.t("İl","Province"),self.t("Tür","Type"),
            self.t("İstasyon","Station"),self.t("Durum","Status"),self.t("Aday","Candidates")),(95,65,260,165,65)):
            self.tree.heading(col,text=label);self.tree.column(col,width=width,minwidth=45)
        scroll=ttk.Scrollbar(table,command=self.tree.yview)
        self.tree.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right",fill="y");self.tree.pack(side="left",fill="both",expand=True)
        self.load_saved()
        self.window.after(80,self.poll)

    def t(self,tr,en):
        return tr if self.tr else en

    def close(self):
        self.stop.set()
        self.key.set("")
        self.window.destroy()

    def choose_source(self):
        if self.busy:return
        path=filedialog.askdirectory(parent=self.window)
        if path:
            self.source=Path(path)
            self.source_label.set(str(self.source))

    def load_saved(self):
        try:
            if not (self.output/"plan.json").exists():return
            self.plan=m.read_plan(self.output)
            state_path=self.output/"state.json"
            if state_path.exists():
                import json
                self.state=json.loads(m.read_bounded(state_path))
                m.validate_state(self.state,self.plan)
            self.refresh()
            self.run_button.configure(state="disabled" if self.state and self.state["attempts"]>=m.REQUEST_LIMIT else "normal")
        except (OSError,RuntimeError,ValueError):
            self.info.set(self.t("Önceki pilot okunamadı; dosyalar korunuyor.","Existing pilot unreadable; files preserved."))

    def launch(self,fn):
        if self.busy:return
        self.busy=True
        self.stop.clear()
        self.prepare_button.configure(state="disabled");self.run_button.configure(state="disabled")
        self.stop_button.configure(state="normal")
        def worker():
            try:self.events.put(("done",fn()))
            except Exception:
                # Never expose a raw network exception or secret.
                self.events.put(("error",None))
        threading.Thread(target=worker,daemon=True).start()

    def prepare(self):
        if self.busy:return
        folder=self.source
        def action():
            plan=m.prepare(m.source_data(folder),self.output)
            return plan,None
        self.info.set(self.t("Sabit mevcut istasyon dosyaları kontrol ediliyor…","Checking pinned station files…"))
        self.launch(action)

    def run(self):
        if self.busy or not self.plan:return
        if self.state and self.state["attempts"]>=m.REQUEST_LIMIT:return
        key=self.key.get().strip() or os.environ.get(m.KEY_ENV,"")
        if not key:
            messagebox.showwarning(self.window.title(),self.t("Ücretsiz Demo Key gerekli.","A free Demo Key is required."),parent=self.window)
            return
        if not messagebox.askyesno(self.window.title(),self.t(
                "Mevcut 50 istasyon için yalnız places.id istekleri gönderilsin mi? En çok 100; veri yayınlanmaz.",
                "Send only places.id requests for the existing 50 stations? At most 100; nothing is published."),
                parent=self.window): return
        self.key.set("")
        def action():
            return m.run_pilot(self.output,key,stopped=self.stop.is_set,
                               progress=lambda row,n:self.events.put(("progress",(row,n))))
        self.launch(action)

    def poll(self):
        if not self.window.winfo_exists():return
        while True:
            try:event,value=self.events.get_nowait()
            except queue.Empty:break
            if event=="progress":
                row,n=value;self.info.set(f"Pilot: {row}/50 · {self.t('istek','requests')} {n}/100")
            else:
                self.busy=False
                self.prepare_button.configure(state="normal")
                self.stop_button.configure(state="disabled")
                if event=="done":
                    self.plan,self.state=value
                    # Re-open saved state when preparing the same pilot again.
                    self.load_saved()
                else:
                    self.load_saved()
                    self.info.set(self.t("İşlem durdu; anahtar, kota, bağlantı veya kaynak kontrolü gerekli. Sonuçlar korunuyor.",
                                         "Stopped; check the key, quota, network or source. Results preserved."))
                self.run_button.configure(state="normal" if self.plan and not (self.state and self.state["attempts"]>=m.REQUEST_LIMIT) else "disabled")
        self.window.after(80,self.poll)

    def refresh(self):
        self.tree.delete(*self.tree.get_children())
        labels={"pending":("Bekliyor","Pending"),"interrupted":("Durdu","Interrupted"),
                "coordinate_review":("Konum inceleme","Coordinate review"),"anchor_match":("Kontrol kimliği uydu","Anchor matched"),
                "anchor_mismatch":("Kontrol kimliği uymadı","Anchor mismatch"),
                "single_candidate_review":("Tek aday/incele","Single proposal/review"),
                "ambiguous":("Belirsiz","Ambiguous"),"not_found":("Bulunamadı","Not found")}
        collisions=m.candidate_collisions(self.state)
        affected={i for rows in collisions.values() for i in rows}
        for i,row in enumerate(self.plan["stations"]):
            item=self.state["rows"][i] if self.state else {"status":"pending","candidate_ids":[]}
            status=self.t(*labels[item["status"]])
            if i in affected:
                status=self.t("Çakışma · incele", "Collision · review")
            self.tree.insert("", "end",iid=str(i),values=(row["province"],row["kind"],row["brand"]+" "+row["name"],status,len(item["candidate_ids"])))
        summary=m.summarize(self.plan,self.state)
        self.info.set(f"{summary['inventory']:,} {self.t('kayıt','records')} · 50 {self.t('pilot','pilot')} · {summary.get('attempts',0)}/100 {self.t('istek','requests')} · {summary['coordinate_review']} {self.t('inceleme','review')}. "
                      + (f"{summary.get('candidate_collision_rows',0)} " + self.t("çakışan kayıt. Ortak kimlik işletme doğrulaması değildir. ","colliding records. Shared ID is not identity proof. ") if self.state else "")
                      + self.t("Üretime aktarım yok.","No production publication."))

    def open_candidate(self):
        picked=self.tree.selection()
        if not picked or not self.state:return
        i=int(picked[0]);row=self.plan["stations"][i];ids=self.state["rows"][i]["candidate_ids"]
        if len(ids)!=1:
            messagebox.showinfo(self.window.title(),self.t("Tek bir ortak aday yok; otomatik seçim yapılmadı.",
                                                           "No single shared candidate; no automatic choice."),parent=self.window)
            return
        query=" ".join(row[k] for k in ("brand","name","district","province"))
        webbrowser.open("https://www.google.com/maps/search/?"+urlencode({"api":1,"query":query,"query_place_id":ids[0]}))
