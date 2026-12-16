// Same legacy selectors; require a visible place heading and recognized panel.
const heading = document.querySelector('h1');
const phone = document.querySelector('button[data-item-id^="phone"]');
const web = document.querySelector('a[data-item-id="authority"]');
const address = document.querySelector('button[data-item-id="address"]');
const label = (node, attr) => (node?.getAttribute(attr) || '').trim();
return {recognized: !!heading && !!heading.textContent.trim() && !!(phone || web || address),
  Telefon: label(phone, 'aria-label'), Web: label(web, 'href'), Adres2: label(address, 'aria-label')};
