"""Separate offline planning window. No network functions are called."""
import csv
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from . import konaklama_queue as q

class Planner:
    def __init__(self, parent, path=q.DEFAULT_PATH):
        self.path = path
        self.rows = []
        self.revision = None
        self.window = tk.Toplevel(parent)
        self.window.title("Konaklama planı (çevrimdışı)")
        self.window.geometry("760x520")
        self.window.minsize(560, 400)
        body = ttk.Frame(self.window, padding=10)
        body.pack(fill="both", expand=True)
        ttk.Label(body, text="Yerel ilçe / tür planı — tarama veya yayın yapılmaz.").pack(anchor="w")
        actions = ttk.Frame(body)
        actions.pack(fill="x", pady=5)
        ttk.Button(actions, text="İlçe-tür öncelik CSV seç", command=self.import_csv).pack(side="left")
        ttk.Button(actions, text="Yenile", command=self.reload).pack(side="left", padx=6)
        filters = ttk.Frame(body)
        filters.pack(fill="x")
        self.vars, self.boxes = {}, {}
        for i, (name, label) in enumerate((("il", "İl"), ("ilce", "İlçe"),
                                            ("tur", "Tür"), ("durum", "Durum"))):
            filters.columnconfigure(i, weight=1)
            ttk.Label(filters, text=label).grid(row=0, column=i, sticky="w")
            var = self.vars[name] = tk.StringVar()
            box = self.boxes[name] = ttk.Combobox(filters, textvariable=var, state="readonly", width=10)
            box.grid(row=1, column=i, sticky="ew", padx=2)
            box.bind("<<ComboboxSelected>>", self.refresh)
        self.info = tk.StringVar()
        ttk.Label(body, textvariable=self.info).pack(anchor="w", pady=(5, 0))
        self.progress_text = tk.StringVar()
        ttk.Label(body, textvariable=self.progress_text, justify="left").pack(anchor="w", pady=(1, 5))
        table = ttk.Frame(body)
        table.pack(fill="both", expand=True)
        self.tree = ttk.Treeview(table, columns=("il", "ilce", "tur", "adet", "durum"), show="headings", selectmode="browse")
        for col, label, width in (("il", "İl", 100), ("ilce", "İlçe", 110), ("tur", "Tür", 125),
                                  ("adet", "Aday", 65), ("durum", "Durum", 105)):
            self.tree.heading(col, text=label)
            self.tree.column(col, width=width, minwidth=48)
        scroll = ttk.Scrollbar(table, command=self.tree.yview)
        self.tree.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y")
        self.tree.pack(side="left", fill="both", expand=True)
        bar = ttk.Frame(body)
        bar.pack(fill="x", pady=(8, 0))
        self.new_status = tk.StringVar(value=q.STATUSES[0])
        ttk.Combobox(bar, textvariable=self.new_status, values=q.STATUSES, state="readonly", width=12).pack(side="left")
        ttk.Button(bar, text="Durumu kaydet", command=self.update_status).pack(side="left", padx=4)
        ttk.Button(bar, text="Arama metnini kopyala", command=self.copy_term).pack(side="left", padx=4)
        ttk.Label(body, text="Arama metni yalnız il/ilçe/tür içerir. İsterseniz tarayıcıya kendiniz yapıştırın.").pack(anchor="w")
        try:
            self.rows, self.revision = q.load_snapshot(path)
        except (OSError, ValueError, TypeError, AttributeError) as exc:
            messagebox.showerror("Yerel kuyruk", "Kuyruk okunamadı; dosya değiştirilmedi.", parent=self.window)
            self.window.destroy()
            return
        self.refresh()

    def refresh(self, event=None):
        il = self.vars["il"].get()
        for name in ("il", "ilce", "tur", "durum"):
            pool = self.rows
            if name == "ilce" and il:
                pool = [r for r in pool if r["il"] == il]
            values = [""] + sorted({r[name] for r in pool})
            self.boxes[name]["values"] = values
            if self.vars[name].get() not in values:
                self.vars[name].set("")
        rows = q.filtered(self.rows, **{name: var.get() for name, var in self.vars.items()})
        self.tree.delete(*self.tree.get_children())
        self.displayed = rows
        for i, r in enumerate(rows):
            self.tree.insert("", "end", iid=str(i), values=[r[k] for k in ("il", "ilce", "tur", "adet", "durum")])
        self.info.set(f"Görünen: {len(rows)}/{len(self.rows)} grup · {sum(r['adet'] for r in rows)}/{sum(r['adet'] for r in self.rows)} aday")
        counts = q.progress(self.rows)
        def label(status):
            p = counts[status]
            return f"{status}: {p['groups']} grup / {p['candidates']} aday"
        self.progress_text.set(" · ".join(label(s) for s in q.STATUSES[:2]) + "\n" +
                               " · ".join(label(s) for s in q.STATUSES[2:]))

    def reload(self):
        try:
            self.rows, self.revision = q.load_snapshot(self.path)
        except (OSError, ValueError, TypeError, AttributeError):
            messagebox.showerror("Yerel kuyruk", "Kuyruk okunamadı; dosya değiştirilmedi.", parent=self.window)
            return
        self.refresh()

    def conflict(self):
        if messagebox.askyesno("Yerel kuyruk değişti",
                               "Kayıt yapılmadı. Başka bir pencere kuyruğu değiştirmiş veya kaydediyor olabilir. "
                               "Güncel kuyruğu yeniden yüklemek ister misiniz?", parent=self.window):
            self.reload()

    def import_csv(self):
        path = filedialog.askopenfilename(parent=self.window, filetypes=[("CSV", "*.csv")])
        if not path:
            return
        try:
            rows, excluded = q.read_csv(path)
            candidates = sum(r["adet"] for r in rows)
            unknown = sum(r["adet"] for r in rows if r["tur"] == "Diğer / inceleme")
            preview = (f"Yeni plan: {len(rows)} grup, {candidates} eşleşmeyen aday.\n"
                       f"Kapsam dışı: {excluded}. Belirsiz türde aday: {unknown}.\n"
                       "Aday sayıları doğrulanmış tesis sayıları değildir.\n")
            if self.rows:
                preview += ("Mevcut kuyruk değişecek; tüm grup durumları sıfırlanacak.\n")
            if not messagebox.askyesno("İçe aktarma önizlemesi", preview + "\nYerel plan kaydedilsin mi?",
                                       parent=self.window):
                return
            revision = q.save(rows, self.path, expected_revision=self.revision)
        except q.QueueConflict:
            self.conflict()
            return
        except (OSError, ValueError, csv.Error):
            messagebox.showerror("CSV", "CSV içe alınamadı. İlçe-tür öncelik CSV dosyasını seçin; mevcut kuyruk korunuyor.", parent=self.window)
            return
        self.rows, self.revision = rows, revision
        self.refresh()

    def selected(self):
        ids = self.tree.selection()
        return self.displayed[int(ids[0])] if ids else None

    def update_status(self):
        current = self.selected()
        if current is None:
            return
        rows = [dict(r, durum=self.new_status.get()) if q.key(r) == q.key(current) else r for r in self.rows]
        try:
            revision = q.save(rows, self.path, expected_revision=self.revision)
        except q.QueueConflict:
            self.conflict()
            return
        except (OSError, ValueError):
            messagebox.showerror("Yerel kuyruk", "Durum kaydedilemedi.", parent=self.window)
            return
        self.rows, self.revision = rows, revision
        self.refresh()

    def copy_term(self):
        row = self.selected()
        term = q.manual_term(row) if row else ""
        if not term:
            messagebox.showinfo("Manuel inceleme", "Bu grup için arama önerisi yok.", parent=self.window)
            return
        self.window.clipboard_clear()
        self.window.clipboard_append(term)
