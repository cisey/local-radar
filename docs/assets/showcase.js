(() => {
  "use strict";
  const root = document.documentElement;
  const langButton = document.getElementById("language");
  const themeButton = document.getElementById("theme");
  const read = key => { try { return localStorage.getItem(key); } catch (_) { return null; } };
  const write = (key, value) => { try { localStorage.setItem(key, value); } catch (_) {} };
  let lang = read("lr-showcase-language") === "tr" ? "tr" : "en";
  let theme = read("lr-showcase-theme") === "dark" ? "dark" : "light";
  function apply() {
    root.lang = lang;
    root.dataset.theme = theme;
    document.querySelectorAll("[data-en][data-tr]").forEach(el => { el.textContent = el.dataset[lang]; });
    document.querySelectorAll("[data-alt-en][data-alt-tr]").forEach(el => { el.alt = el.dataset[lang === "tr" ? "altTr" : "altEn"]; });
    // Match the real desktop screenshot and its full-size link to the site language.
    for (const attr of ["src", "href"]) {
      document.querySelectorAll(`[data-${attr}-en][data-${attr}-tr]`).forEach(el => {
        const target = el.getAttribute(`data-${attr}-${lang}`);
        if (el.getAttribute(attr) !== target) el.setAttribute(attr, target);
      });
    }
    document.querySelectorAll("[data-label-en][data-label-tr]").forEach(el => { el.setAttribute("aria-label", el.dataset[lang === "tr" ? "labelTr" : "labelEn"]); });
    langButton.textContent = lang === "tr" ? "EN" : "TR";
    langButton.setAttribute("aria-label", lang === "tr" ? "Switch to English" : "Türkçe diline geç");
    langButton.title = langButton.getAttribute("aria-label");
    const themeLabel = lang === "tr" ? (theme === "dark" ? "Açık temaya geç" : "Koyu temaya geç") : (theme === "dark" ? "Switch to light theme" : "Switch to dark theme");
    themeButton.querySelector("span").textContent = theme === "dark" ? "☀" : "☾";
    themeButton.setAttribute("aria-label", themeLabel);
    themeButton.title = themeLabel;
    document.querySelector('meta[name="theme-color"]').content = theme === "dark" ? "#101820" : "#f3f5f4";
    const meta = document.querySelector('meta[name="description"]');
    meta.content = lang === "tr" ? "Local Radar, konum verilerini düzenlemek, yerel inceleme yapmak ve etkileşimli rehber çıktıları hazırlamak için açık kaynak Python masaüstü aracıdır." : "Local Radar is an open-source Python desktop toolkit for organizing location datasets, local review, and interactive guide exports.";
  }
  langButton.addEventListener("click", () => { lang = lang === "tr" ? "en" : "tr"; write("lr-showcase-language", lang); apply(); });
  themeButton.addEventListener("click", () => { theme = theme === "dark" ? "light" : "dark"; write("lr-showcase-theme", theme); apply(); });
  apply();
})();
