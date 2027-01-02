"""Real generated HTML browser checks. All input is synthetic and network is blocked."""
import os
import tempfile
import unittest
from pathlib import Path

from playwright.sync_api import sync_playwright
from local_radar import render


def sample():
    return {"O": {"Yemek": ["Döner & Kebap"]}, "I": [
        {"n": f"Örnek, Yer {i}" + (" ÇokUzunMekanAdi" * 8 if i == 1 else ""),
         "p": "4,7", "y": 1200 + i, "u": 0, "s": 4.5,
         "t": "Örnek, kebapçı ve aile restoranı" * (2 if i == 1 else 1),
         "a": "Sentetik adres", "m": "Merkez", "c": f"İlçe {i % 2}",
         "l": f"https://www.google.com/maps/place/Test,{i}/data=!1s0x1:0x{i:x}",
         "e": 40.5, "b": 30.0, "A": "Yemek", "S": "Döner & Kebap"}
        for i in range(1, 8)
    ]}


@unittest.skipUnless(os.environ.get("LR_HTML_BROWSER") == "1", "Set LR_HTML_BROWSER=1 to run Chromium output checks")
class HtmlOutputBrowserTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.p = sync_playwright().start()
        executable = os.environ.get("LR_CHROMIUM")
        cls.browser = cls.p.chromium.launch(headless=True, **({"executable_path": executable} if executable else {}))
        cls.guide = Path(cls.tmp.name, "Test-Tum-Ilceler.html")
        cls.guide.write_text(render.render_rehber(sample(), "Sentetik uzun il adı", tarih="02.01.2027"), encoding="utf-8")
        cls.popular = Path(cls.tmp.name, "populer.html")
        cls.popular.write_text(render.populer_sayfa(sample(), cls.guide.name, ad="Sentetik"), encoding="utf-8")

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.p.stop()
        cls.tmp.cleanup()

    def page(self, path, width):
        page = self.browser.new_page(viewport={"width": width, "height": 900}, color_scheme="dark")
        self.addCleanup(page.close)
        page.route("**/*", lambda route: route.continue_() if route.request.url.startswith("file:") else route.abort())
        page.goto(path.as_uri(), wait_until="domcontentloaded")
        return page

    def check_geometry(self, page, width):
        self.assertLessEqual(page.evaluate("document.documentElement.scrollWidth"), width)
        self.assertGreaterEqual(page.locator(".tema-btn").bounding_box()["height"], 44)
        self.assertFalse(page.locator("link[href*='fonts.googleapis.com']").count())

    def test_guide_real_output_both_themes_and_sizes(self):
        for width in (320, 390, 1366):
            page = self.page(self.guide, width)
            self.assertGreater(page.locator(".row").count(), 1)
            page.locator("#fdr").evaluate("(d) => d.open=true")
            for theme in ("dark", "light"):
                with self.subTest(width=width, theme=theme):
                    if page.locator("html").get_attribute("data-tema") != theme:
                        page.locator(".tema-btn").click()
                    self.check_geometry(page, width)
                    select = page.locator("#ic")
                    palette = select.evaluate("(e) => [getComputedStyle(e).backgroundColor,getComputedStyle(e).color,getComputedStyle(e).borderTopColor]")
                    expected = ["rgb(35, 46, 62)", "rgb(241, 245, 249)", "rgb(57, 69, 87)"] if theme == "dark" else ["rgb(238, 242, 247)", "rgb(17, 24, 39)", "rgb(203, 213, 225)"]
                    self.assertEqual(palette, expected)
                    self.assertGreaterEqual(select.bounding_box()["height"], 44)
                    self.assertGreaterEqual(page.locator(".map-btn").first.bounding_box()["height"], 44)
                    self.assertEqual(page.locator(".map-btn").first.inner_text(), "Konum ↗")
                    self.assertTrue(set(page.locator(".map-btn").evaluate_all("(nodes)=>nodes.map(n=>n.href)")).issubset({x["l"] for x in sample()["I"]}))
                    self.assertTrue(page.locator(".map-btn").first.get_attribute("aria-label").endswith("konumu aç"))
                    page.locator("#q").focus()
                    self.assertEqual(page.locator("#q").evaluate("(e)=>getComputedStyle(e).outlineWidth"), "3px")
            select.select_option("İlçe 1")
            self.assertEqual(page.locator("#yerSayisi").inner_text().strip(), "4")
            page.locator("#q").fill("yoksaçma")
            page.wait_for_timeout(300)
            self.assertEqual(page.locator("#yerSayisi").inner_text().strip(), "0")
            # Generated embedded data, including link and names, remains intact.
            self.assertEqual({x["l"] for x in page.evaluate("V.I")}, {x["l"] for x in sample()["I"]})

    def test_popular_real_output_both_themes_and_sizes(self):
        for width in (320, 390, 1366):
            page = self.page(self.popular, width)
            self.assertGreater(page.locator(".k").count(), 1)
            for theme in ("dark", "light"):
                with self.subTest(width=width, theme=theme):
                    if page.locator("html").get_attribute("data-tema") != theme:
                        page.locator(".tema-btn").click()
                    self.check_geometry(page, width)
                    hrefs = page.locator(".k").evaluate_all("(nodes)=>nodes.map(n=>n.href)")
                    self.assertTrue(set(hrefs).issubset({x["l"] for x in sample()["I"]}))
                    self.assertIn("Örnek, Yer", page.locator(".k").first.inner_text())
                    self.assertIn("4,7", page.locator(".k").first.inner_text())
                    self.assertIn("1.20", page.locator(".k").first.inner_text())
                    self.assertFalse(page.locator(".method").evaluate("(e)=>e.open"))
                    page.locator(".method summary").click()
                    self.assertTrue(page.locator(".method").evaluate("(e)=>e.open"))
                    page.locator(".method summary").click()
                    if width >= 860:
                        self.assertEqual(len(page.locator("section").first.evaluate("(e)=>getComputedStyle(e).gridTemplateColumns").split()), 2)


if __name__ == "__main__":
    unittest.main()
