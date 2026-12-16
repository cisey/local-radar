const text = ((document.title || '') + ' ' + (document.body?.innerText || '').slice(0,3000)).toLowerCase();
const markers = ['unusual traffic','olağan dışı trafik','robot olmadığınız','not a robot','before you continue','recaptcha','captcha'];
return {blocked: location.hostname !== 'www.google.com' || !location.pathname.startsWith('/maps') || !document.body || markers.some(x => text.includes(x)) || !!document.querySelector('iframe[src*="recaptcha"], form[action*="/sorry/"]')};
