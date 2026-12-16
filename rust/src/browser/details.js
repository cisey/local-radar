// Legacy field selectors, restricted to visible elements in an identified page.
const visible = node => !!node && node.getClientRects().length > 0 &&
  getComputedStyle(node).visibility === 'visible' && getComputedStyle(node).display !== 'none';
const pick = selector => Array.from(document.querySelectorAll(selector)).find(visible);
const heading = pick('h1');
const phone = pick('button[data-item-id^="phone"]');
const web = pick('a[data-item-id="authority"]');
const address = pick('button[data-item-id="address"]');
const label = (node, attr) => (node?.getAttribute(attr) || '').trim();
return {recognized: !!heading && !!heading.textContent.trim() && !!(phone || web || address),
  Telefon: label(phone, 'aria-label'), Web: label(web, 'href'), Adres2: label(address, 'aria-label')};
