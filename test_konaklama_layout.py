"""Actual Tk geometry regression, no scans, private settings or network."""
import tkinter as tk
import unittest
from unittest.mock import patch

import local_radar_gui as app


class AccommodationLayoutTest(unittest.TestCase):
    def test_both_buttons_fit_and_log_remains_visible(self):
        with patch("socket.create_connection", side_effect=AssertionError("network forbidden")), \
             patch("webbrowser.open", side_effect=AssertionError("browser forbidden")), \
             patch.object(app.Pencere, "ayarlari_yukle"), \
             patch.object(app.Pencere, "_openpyxl_acilis_uyarisi"):
            for language in ("tr", "en"):
                app.dil_ayarla(language)
                try:
                    root = tk.Tk()
                except tk.TclError as exc:
                    self.skipTest(f"Tk display unavailable: {exc}")
                try:
                    main = app.Pencere(root)
                    for geometry in ("880x820", "780x740"):
                        with self.subTest(language=language, geometry=geometry):
                            root.geometry(geometry)
                            root.update()
                            for widget in (main.konaklama_btn, main.konaklama_plan_btn, main.konaklama_match_btn):
                                x = widget.winfo_rootx() - root.winfo_rootx()
                                y = widget.winfo_rooty() - root.winfo_rooty()
                                self.assertTrue(widget.winfo_ismapped())
                                self.assertGreaterEqual(widget.winfo_width(), widget.winfo_reqwidth())
                                self.assertGreaterEqual(widget.winfo_height(), widget.winfo_reqheight())
                                self.assertGreaterEqual(x, 0)
                                self.assertGreaterEqual(y, 0)
                                self.assertLessEqual(x + widget.winfo_width(), root.winfo_width())
                                self.assertLessEqual(y + widget.winfo_height(), root.winfo_height())
                            self.assertTrue(main.gunluk.winfo_ismapped())
                            self.assertGreaterEqual(main.gunluk.winfo_height(), 45)
                finally:
                    for aid in root.tk.call("after", "info"):
                        root.after_cancel(aid)
                    root.destroy()


if __name__ == "__main__":
    unittest.main()
