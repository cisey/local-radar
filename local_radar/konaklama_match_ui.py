"""Offline matching window; no network, no auto-save."""
import csv
import threading
import queue
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from . import konaklama_match as m

class MatchWindow:
    def __init__(self, parent, language="tr"):
        self.tr = language == "tr"
        self.report = None
        self.window = tk.Toplevel(parent)
        self.window.title(self.t("Konaklama / Yerel eşleştirme", "Accommodation / Local matching"))
        self.window.geometry("820x580")
        self.window.minsize(660, 460)
        body = ttk.Frame(self.window, padding=10)
        body.pack(fill="both", expand=True)
        ttk.Label(body, text=self.t("İki izinli yerel CSV/JSON dosyasını karşılaştır. Sonuçlar yalnız adaydır.",
                                    "Compare two authorized local CSV/JSON files. Results are proposals only.")).pack(anchor="w")
        self.paths, self.labels = [], []
        inputs = ttk.Frame(body)
        inputs.pack(fill="x")
        inputs.columnconfigure(1, weight=1)
        inputs.columnconfigure(2, weight=1)
        for i, label in enumerate((self.t("Aday listesi", "Candidate list"), self.t("Referans veri", "Reference data"))):
            path, source = tk.StringVar(), tk.StringVar()
            self.paths.append(path)
            self.labels.append(source)
            ttk.Button(inputs, text=label, command=lambda v=path: self.choose(v)).grid(row=i, column=0, sticky="ew", pady=3)
            ttk.Entry(inputs, textvariable=path, state="readonly").grid(row=i, column=1, sticky="ew", padx=4)
            ttk.Entry(inputs, textvariable=source).grid(row=i, column=2, sticky="ew")
        ttk.Label(body, text=self.t("Sağdaki alanlara kaynak ve kullanım izni açıklamasını yazın.",
                                    "Enter source and permission descriptions in the fields on the right.")).pack(anchor="w")
        scopebar = ttk.Frame(body)
        scopebar.pack(fill="x", pady=2)
        ttk.Label(scopebar, text=self.t("İlçesiz referans kapsamı (isteğe bağlı):", "Reference scope if district absent (optional):")).pack(side="left")
        self.scope_province, self.scope_district = tk.StringVar(), tk.StringVar()
        self.scope_confirmed = tk.BooleanVar()
        province = ttk.Combobox(scopebar, textvariable=self.scope_province, values=[""] + sorted(m.IL_ILCE), state="readonly", width=12)
        province.pack(side="left", padx=3)
        district = ttk.Combobox(scopebar, textvariable=self.scope_district, values=[""], state="readonly", width=12)
        district.pack(side="left")
        def update_district(event=None):
            district["values"] = [""] + m.IL_ILCE.get(self.scope_province.get(), "").split(",")
            self.scope_district.set("")
            self.scope_confirmed.set(False)
        province.bind("<<ComboboxSelected>>", update_district)
        district.bind("<<ComboboxSelected>>", lambda event: self.scope_confirmed.set(False))
        ttk.Checkbutton(body, variable=self.scope_confirmed, text=self.t(
            "Referans dosyası önceden bu tek ilçe için filtrelendi (beyan; doğrulanmadı).",
            "Reference file was prefiltered to this single district (declared, unverified).")).pack(anchor="w")
        self.authorized = tk.BooleanVar()
        ttk.Checkbutton(body, variable=self.authorized, text=self.t("Her iki kaynağı bu özel yerel işlemde kullanma iznim var.",
                                                                      "I am authorized to use both sources for this private local operation.")).pack(anchor="w")
        actions = ttk.Frame(body)
        actions.pack(fill="x", pady=5)
        self.run_btn = ttk.Button(actions, text=self.t("Eşleştir", "Compare"), command=self.start)
        self.run_btn.pack(side="left")
        self.export_btn = ttk.Button(actions, text=self.t("Özel raporu kaydet", "Save private report"), command=self.save, state="disabled")
        self.export_btn.pack(side="left", padx=4)
        self.info = tk.StringVar(value=self.t("Henüz çalıştırılmadı.", "Not run yet."))
        ttk.Label(body, textvariable=self.info, wraplength=640).pack(anchor="w")
        self.filters = {}
        filterbar = ttk.Frame(body)
        filterbar.pack(fill="x", pady=3)
        for i, (field, label) in enumerate((("province", self.t("İl", "Province")), ("district", self.t("İlçe", "District")),
                                            ("category", self.t("Tür", "Type")), ("state", self.t("Durum", "State")))):
            filterbar.columnconfigure(i, weight=1)
            var = tk.StringVar()
            ttk.Label(filterbar, text=label).grid(row=0, column=i, sticky="w")
            box = ttk.Combobox(filterbar, textvariable=var, width=12, state="readonly")
            box.grid(row=1, column=i, sticky="ew", padx=2)
            box.bind("<<ComboboxSelected>>", self.refresh)
            self.filters[field] = (var, box)
        columns = ("province", "district", "category", "name", "state", "suggestion_count")
        table = ttk.Frame(body)
        table.pack(fill="both", expand=True)
        self.tree = ttk.Treeview(table, columns=columns, show="headings")
        for field, label, width in zip(columns,
                (self.t("İl", "Province"), self.t("İlçe", "District"), self.t("Tür", "Type"), self.t("Aday", "Candidate"),
                 self.t("Durum", "State"), self.t("Öneri", "Suggestions")), (85, 85, 105, 190, 115, 65)):
            self.tree.heading(field, text=label)
            self.tree.column(field, width=width, minwidth=40)
        scroll = ttk.Scrollbar(table, command=self.tree.yview)
        self.tree.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y")
        self.tree.pack(side="left", fill="both", expand=True)
        self.tree.bind("<<TreeviewSelect>>", self.detail)
        self.details = tk.StringVar(value="")
        ttk.Label(body, textvariable=self.details, wraplength=640, justify="left").pack(fill="x")
        self.busy = False

    def t(self, tr, en):
        return tr if self.tr else en

    def status_label(self, state):
        return dict(zip(m.STATES, (self.t("Tek ad adayı", "Unique name"),
            self.t("Takma ad adayı", "Alias proposal"), self.t("Benzer ad adayı", "Fuzzy proposal"),
            self.t("Elle incele", "Manual review"), self.t("Bulunamadı", "No match"),
            self.t("Kapsam dışı", "Excluded"))))[state]

    def choose(self, variable):
        value = filedialog.askopenfilename(parent=self.window, filetypes=[("CSV / JSON / GeoJSON", "*.csv *.json *.geojson")])
        if value:
            variable.set(value)
            if variable is self.paths[1]:
                self.scope_confirmed.set(False)

    def start(self):
        if self.busy:
            return
        if not self.authorized.get() or not all(v.get().strip() for v in self.paths + self.labels):
            messagebox.showwarning(self.window.title(), self.t("İki dosya, iki kaynak ve izin onayı gerekli.",
                                                             "Two files, source descriptions and permission confirmation are required."), parent=self.window)
            return
        args = [v.get() for v in self.paths + self.labels]
        if bool(self.scope_province.get()) != bool(self.scope_district.get()):
            messagebox.showwarning(self.window.title(), self.t("İl ve ilçe birlikte seçilmeli.", "Select both province and district."), parent=self.window)
            return
        scope = (self.scope_province.get(), self.scope_district.get()) if self.scope_province.get() else None
        confirmed = self.scope_confirmed.get()
        if bool(scope) != confirmed:
            messagebox.showwarning(self.window.title(), self.t("Tek ilçe kapsamı ve önceden filtreleme beyanı birlikte gerekli.",
                         "Single district scope and prefilter confirmation must be provided together."), parent=self.window)
            return
        self.busy = True
        self.report = None
        self.refresh()
        self.run_btn.configure(state="disabled")
        self.export_btn.configure(state="disabled")
        self.info.set(self.t("Yerelde karşılaştırılıyor…", "Comparing locally…"))
        result = queue.Queue()
        def work():
            try:
                result.put((m.run(*args, authorized=True, reference_scope=scope, reference_scope_confirmed=confirmed), None))
            except Exception as exc:
                # Ensure worker completion on malformed or unexpected input; no private traceback.
                result.put((None, str(exc) if isinstance(exc, (OSError, ValueError, csv.Error)) else
                            self.t("Girdi işlenemedi.", "Input processing failed.")))
        threading.Thread(target=work, daemon=True).start()
        def poll():
            try:
                self.report, error = result.get_nowait()
            except queue.Empty:
                self.window.after(75, poll)
                return
            self.busy = False
            self.run_btn.configure(state="normal")
            if error:
                self.info.set(self.t("Dosyalar okunamadı.", "Could not read inputs."))
                messagebox.showerror(self.window.title(), error, parent=self.window)
            else:
                self.export_btn.configure(state="normal")
                summary = " · ".join(f"{self.status_label(k)}: {v}" for k, v in self.report["counts"].items())
                scope_meta = self.report["reference_source"].get("declared_scope")
                if scope_meta:
                    summary += "\n" + self.t("Beyanlı referans kapsamı (doğrulanmadı): ", "Declared reference scope (unverified): ") + " / ".join(scope_meta)
                self.info.set(summary)
            self.refresh()
        poll()

    def refresh(self, event=None):
        rows = self.report["results"] if self.report else []
        for field, (var, box) in self.filters.items():
            pool = rows
            if field == "district" and self.filters["province"][0].get():
                pool = [r for r in rows if r["province"] == self.filters["province"][0].get()]
            values = [""] + sorted({self.status_label(r[field]) if field == "state" else r[field] for r in pool})
            box["values"] = values
            if var.get() not in values:
                var.set("")
        self.tree.delete(*self.tree.get_children())
        self.details.set("")
        self.displayed = {}
        for row in rows:
            if any(var.get() and var.get() != (self.status_label(row[field]) if field == "state" else row[field])
                   for field, (var, _) in self.filters.items()):
                continue
            iid = str(row["candidate_row"])
            self.displayed[iid] = row
            self.tree.insert("", "end", iid=iid, values=(row["province"], row["district"], row["category"], row["name"],
                                                              self.status_label(row["state"]), row["suggestion_count"] if row["suggestion_count"] is not None else self.t("Eksik", "Incomplete")))

    def detail(self, event=None):
        selection = self.tree.selection()
        if not selection:
            return
        row = self.displayed[selection[0]]
        reason = row["reason"]
        if reason.startswith("declared_scope_"):
            reason = self.t("Beyanlı ilçede ad önerisi; kapsam doğrulanmadı.", "Name proposal in declared district; scope unverified.")
        elif reason == "fuzzy_budget_exhausted_incomplete":
            reason = self.t("Benzerlik işlem sınırı doldu; inceleme eksik.", "Similarity work limit reached; incomplete review.")
        elif reason == "too_many_possible_rows":
            reason = self.t("Çok geniş aday grubu; elle incele.", "Too broad a candidate block; manual review.")
        elif reason.startswith("coordinates_"):
            reason = {"coordinates_far": self.t("Konumlar uzak", "Points far apart"),
                      "coordinates_invalid": self.t("Geçersiz konum", "Invalid coordinates"),
                      "coordinates_incomplete": self.t("Eksik konum", "Incomplete coordinates")}[reason]
        elif reason in ("different_reported_ids", "reported_id_points_elsewhere"):
            reason = self.t("Kaynak kimlikleri çelişiyor", "Conflicting source IDs")
        elif reason == "ambiguous_reference_alias":
            reason = self.t("Benzer adlı başka tesis var", "Ambiguous reference name")
        self.details.set(self.t("Kimlik, konum ve bağlantı doğrulanmadı. ", "ID, location and link unverified. ") +
                         f"{reason} · {len(row['suggestions'])}/{row['suggestion_count'] if row['suggestion_count'] is not None else self.t('eksik', 'incomplete')} · " +
                         " · ".join(f"#{r['reference_row']} {r['name']} ({r['province']}/{r['district']}, {r['category']})" +
                                  (f" [GERS: {r['source_details']['reported_gers_id']}; confidence: {r['source_details']['source_confidence']}]" if r.get("source_details") else "") for r in row["suggestions"]))

    def save(self):
        if self.report and messagebox.askyesno(self.window.title(), self.t("Tüm adaylar, adlar dahil, yerel output klasörüne kaydedilecek. Yayınlanmayacak. Devam?",
                        "Save all candidate names to the private local output folder? Nothing will be published."), parent=self.window):
            try:
                folder = m.export(self.report)
            except OSError as exc:
                messagebox.showerror(self.window.title(), str(exc), parent=self.window)
            else:
                messagebox.showinfo(self.window.title(), str(folder), parent=self.window)
