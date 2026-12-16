return (() => {
  const SECICILER = [
    'a.hfpxzc',
    'a[href*="/maps/place/"]',
    'div[role="feed"] a[aria-label]',
    'div[role="article"] a[href]',
  ];
  let linkler = [];
  let kullanilan = '';
  for (const s of SECICILER) {
    const n = document.querySelectorAll(s);
    if (n.length > 0) { linkler = n; kullanilan = s; break; }
  }
  if (!linkler.length) return [];
  if (!window.__gezi_log) {
    console.log('[gezi] Çalışan kart seçici:', kullanilan, '(', linkler.length, 'kart)');
    window.__gezi_log = true;
  }
  return Array.from(linkler).map(a => {
    const kart = a.closest('div[role="article"]')
              || a.closest('div[jsaction]')
              || a.parentElement;
    const y = kart ? (kart.querySelector('span[role="img"]')
                   || kart.querySelector('[aria-label*="yıldız"]')
                   || kart.querySelector('[aria-label*="stars"]')) : null;
    return {
      link: a.href,
      ad: a.getAttribute('aria-label') || a.textContent?.trim() || '',
      metin: kart ? kart.innerText : '',
      yildiz: y ? (y.getAttribute('aria-label') || '') : ''
    };
  }).filter(x => x.link && x.link.includes('/maps/place/'));
})();
