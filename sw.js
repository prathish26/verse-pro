// Keeps the program and the Bible texts, so the page opens fast and verse search works without internet.
const C='versepro-da48f47653';self.addEventListener('install',e=>{skipWaiting()});
self.addEventListener('activate',e=>e.waitUntil(caches.keys().then(k=>Promise.all(k.filter(x=>x.startsWith('versepro-')&&x!==C&&x!=='versepro-keep').map(x=>caches.delete(x)))).then(()=>clients.claim())));
self.addEventListener('fetch',e=>{const u=new URL(e.request.url),own=u.origin===location.origin&&u.href.startsWith(registration.scope),py=u.host==='cdn.jsdelivr.net';if(e.request.method!=='GET'||!own&&!py)return;
  const keep=py||/\.gz$|\/bg\/|\/looks\//.test(u.pathname),name=keep?'versepro-keep':C;
  e.respondWith(caches.open(name).then(async c=>{const key=own?u.origin+u.pathname:e.request;if(keep){const h=await c.match(key);if(h)return h}
    try{const r=await fetch(e.request,own&&!keep?{cache:'no-cache'}:{});if(r.ok)c.put(key,r.clone());return r}catch(x){const h=await c.match(key);if(h)return h;throw x}}))});
