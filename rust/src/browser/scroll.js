return (() => {
  const FEED = ['div[role="feed"]', 'div[aria-label*="Sonuçlar"]',
                'div[aria-label*="Results"]', 'div[jsaction*="scroll"]'];
  for (const s of FEED) {
    const f = document.querySelector(s);
    if (f && f.scrollHeight > f.clientHeight) { f.scrollBy(0, f.scrollHeight); return; }
  }
  const enBuyuk = [...document.querySelectorAll('div')]
    .filter(d => d.scrollHeight > d.clientHeight + 200)
    .sort((a, b) => b.scrollHeight - a.scrollHeight)[0];
  if (enBuyuk) enBuyuk.scrollBy(0, enBuyuk.scrollHeight);
})();
