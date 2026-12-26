"""Separate offline planning window. No network functions are called."""
import csv
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from . import konaklama_queue as q

class Planner:
    def __init__(self, parent, path=q.DEFAULT_PATH):
        self.path = path
        self.rows = []
        self.window = tk.Toplevel(parent)
        self.window.title("Konaklama planı (çevrimdışı)")
        self.window.geometry("760x520")
        self.window.minsize(560, 400)
        body = ttk.Frame(self.window, padding=10)
        body.pack(fill="both", expand=True)
        ttk.Label(body, text="Yerel ilçe / tür planı — tarama veya yayın yapılmaz.").pack(anchor="w")
        ttk.Button(body, text="Yerel CSV seç", command=self.import_csv).pack(anchor="w", pady=5)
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
        ttk.Label(body, textvariable=self.info).pack(anchor="w", pady=5)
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
            self.rows = q.load(path)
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
        self.info.set(f"{len(rows)} grup · {sum(r['adet'] for r in rows)} aday / toplam {sum(r['adet'] for r in self.rows)}")

    def import_csv(self):
        path = filedialog.askopenfilename(parent=self.window, filetypes=[("CSV", "*.csv")])
        if not path:
            return
        try:
            rows, excluded = q.read_csv(path)
            if self.rows and not messagebox.askyesno("Yeni plan", "Mevcut kuyruk değişecek. Aday sayısı değişmeyen grupların durumu korunacak. Devam edilsin mi?", parent=self.window):
                return
            rows = q.preserve_status(self.rows, rows)
            q.save(rows, self.path)
        except (OSError, ValueError, csv.Error) as exc:
            messagebox.showerror("CSV", "CSV içe alınamadı; mevcut kuyruk korunuyor.", parent=self.window)
            return
        self.rows = rows
        self.refresh()
        if excluded:
            messagebox.showinfo("Kapsam", f"{excluded} kapsam dışı aday plana alınmadı.", parent=self.window)

    def selected(self):
        ids = self.tree.selection()
        return self.displayed[int(ids[0])] if ids else None

    def update_status(self):
        current = self.selected()
        if current is None:
            return
        rows = [dict(r, durum=self.new_status.get()) if q.key(r) == q.key(current) else r for r in self.rows]
        try:
            q.save(rows, self.path)
        except (OSError, ValueError):
            messagebox.showerror("Yerel kuyruk", "Durum kaydedilemedi.", parent=self.window)
            return
        self.rows = rows
        self.refresh()

    def copy_term(self):
        row = self.selected()
        term = q.manual_term(row) if row else ""
        if not term:
            messagebox.showinfo("Manuel inceleme", "Bu grup için arama önerisi yok.", parent=self.window)
            return
        self.window.clipboard_clear()
        self.window.clipboard_append(term)
