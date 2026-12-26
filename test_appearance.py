"""Native presentation regression checks, all inputs fictional and offline."""
import tkinter as tk
from tkinter import ttk
import unittest
from unittest.mock import patch

import local_radar_gui as app
from local_radar import appearance


class AppearanceTest(unittest.TestCase):
    def root(self):
        try:
            root = tk.Tk()
        except tk.TclError as exc:
            self.skipTest(f"Tk display unavailable: {exc}")
        self.addCleanup(self.destroy, root)
        return root

    @staticmethod
    def destroy(root):
        for aid in root.tk.call("after", "info"):
            root.after_cancel(aid)
        root.destroy()

    def test_matching_roundness_and_native_theme_fallback(self):
        spans = appearance.rounded_rows()
        self.assertEqual(len(spans), 24)
        self.assertEqual(spans, spans[::-1])
        self.assertEqual(spans[12], (0, 24))
        self.assertGreater(spans[0][0], 0)
        root = self.root()
        appearance.apply_palette(root)
        style = ttk.Style(root)
        if "clam" in style.theme_names():
            self.assertEqual(style.theme_use(), "LocalRadarLight")
            for name in ("TButton", "Start.TButton", "Stop.TButton", "Offline.TButton",
                         "Primary.TButton", "TEntry", "TCombobox", "TLabelframe"):
                self.assertTrue(style.layout(name)[0][0].startswith("LR."))
            self.assertIn("Combobox.downarrow", str(style.layout("TCombobox")))
            self.assertIn("Combobox.textarea", str(style.layout("TCombobox")))
            keep = root._local_radar_theme_images
            appearance.apply_palette(root)
            self.assertIs(keep, root._local_radar_theme_images)
            with patch.object(appearance, "_modern_theme", side_effect=tk.TclError("synthetic fallback")):
                appearance.apply_palette(root)
            self.assertEqual(style.theme_use(), "clam")
            calls = []
            button = ttk.Button(root, command=lambda: calls.append(True), style="Start.TButton")
            button.invoke()
            self.assertEqual(calls, [True])

    def test_visible_controls_compact_and_large_tr_en(self):
        self.addCleanup(app.dil_ayarla, app.dil_al())
        for language in ("tr", "en"):
            with self.subTest(language=language), \
                 patch("socket.create_connection", side_effect=AssertionError("network forbidden")), \
                 patch("webbrowser.open", side_effect=AssertionError("browser forbidden")), \
                 patch.object(app.Pencere, "ayarlari_yukle"), \
                 patch.object(app.Pencere, "_openpyxl_acilis_uyarisi"):
                app.dil_ayarla(language)
                root = tk.Tk()
                try:
                    main = app.Pencere(root)
                    for geo in ("780x740", "1000x850", "1366x860"):
                        root.geometry(geo)
                        root.update()
                        def check(parent):
                            for child in parent.winfo_children():
                                if not child.winfo_ismapped():
                                    continue
                                if isinstance(child, (ttk.Button, ttk.Checkbutton, ttk.Entry, ttk.Label, ttk.Spinbox)):
                                    x = child.winfo_rootx() - root.winfo_rootx()
                                    y = child.winfo_rooty() - root.winfo_rooty()
                                    self.assertGreaterEqual(x, 0, (geo, child))
                                    self.assertGreaterEqual(y, 0, (geo, child))
                                    self.assertLessEqual(x + child.winfo_width(), root.winfo_width(), (geo, child))
                                    self.assertLessEqual(y + child.winfo_height(), root.winfo_height(), (geo, child))
                                    if isinstance(child, (ttk.Button, ttk.Checkbutton, ttk.Label)):
                                        self.assertGreaterEqual(child.winfo_width(), child.winfo_reqwidth(), (geo, child))
                                    self.assertGreaterEqual(child.winfo_height(), child.winfo_reqheight(), (geo, child))
                                check(child)
                        check(root)
                        self.assertGreaterEqual(main.gunluk.winfo_height(), 45)
                    # Native editable box, district trace and selection callbacks.
                    main.il_kutu.delete(0, "end")
                    main.il_kutu.insert(0, "Sakarya")
                    self.assertIn("Sapanca", main.ilce_kutu["values"])
                    main.ilce_kutu.set("Sapanca")
                    self.assertEqual(main.ilce.get(), "Sapanca")
                    self.assertIn("downarrow", main.il_kutu.identify(main.il_kutu.winfo_width()-7, main.il_kutu.winfo_height()//2))
                    main.mod_kutu.current(5)
                    main.mod_kutu.event_generate("<<ComboboxSelected>>")
                    root.update()
                    self.assertTrue(main.sabit_izgara.get())
                    self.assertFalse(main.hucre_km_entry.instate(["disabled"]))
                    main.mod_kutu.current(2)
                    main.mod_kutu.event_generate("<<ComboboxSelected>>")
                    root.update()
                    self.assertTrue(main.hucre_km_entry.instate(["disabled"]))
                    self.assertTrue(main.yemek.get() and main.gezi.get())
                    # Native buttons still invoke actions and disabled buttons do not.
                    calls = []
                    for widget in (main.baslat, main.esik_btn, main.manuel_btn, main.havuz_sifirla,
                                   main.konaklama_btn, main.konaklama_plan_btn, main.konaklama_match_btn):
                        widget.configure(command=lambda w=widget: calls.append(str(w)))
                        widget.invoke()
                    self.assertEqual(len(calls), 7)
                    main.dur.configure(command=lambda: calls.append("stop"))
                    main.dur.invoke()
                    self.assertEqual(len(calls), 7)
                    main.dur.state(["!disabled"])
                    main.dur.invoke()
                    self.assertEqual(calls[-1], "stop")
                    # ttk continues to advertise focus traversal; keyboard Space invokes it.
                    main.baslat.focus_force()
                    root.update()
                    self.assertEqual(root.focus_get(), main.baslat)
                    self.assertIsNotNone(main.baslat.tk_focusNext())
                    main.baslat.event_generate("<KeyPress-space>")
                    root.update()
                    main.baslat.event_generate("<KeyRelease-space>")
                    root.update()
                    self.assertEqual(calls[-1], str(main.baslat))
                finally:
                    self.destroy(root)


if __name__ == "__main__":
    unittest.main()
