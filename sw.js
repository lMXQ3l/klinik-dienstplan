// Demo copy of the service worker (only touches its own bpd- caches)
// Offline cache: app shell cache-first, data network-first (fallback to last copy)
const V="bpd-v7",SHELL=["./","index.html","menu.json","manifest.webmanifest","icons/icon-192.png","icons/apple-touch-icon.png","fonts/archivo-latin-400-normal.woff2","fonts/archivo-latin-600-normal.woff2","fonts/archivo-latin-800-normal.woff2"];
self.addEventListener("install",e=>{e.waitUntil(caches.open(V).then(c=>c.addAll(SHELL)).then(()=>self.skipWaiting()))});
self.addEventListener("activate",e=>{e.waitUntil(caches.keys().then(ks=>Promise.all(ks.filter(k=>k.startsWith("bpd-")&&k!==V).map(k=>caches.delete(k)))).then(()=>self.clients.claim()))});
self.addEventListener("fetch",e=>{const u=new URL(e.request.url);if(e.request.method!=="GET"||u.origin!==location.origin)return;
  const data=/\.json$/.test(u.pathname)||u.pathname.endsWith("/")||u.pathname.endsWith("index.html");
  if(data){e.respondWith(fetch(e.request,{cache:"no-cache"}).then(r=>{if(r.ok){const c=r.clone();caches.open(V).then(x=>x.put(e.request,c))}return r}).catch(()=>caches.match(e.request,{ignoreSearch:true})));return}
  e.respondWith(caches.match(e.request).then(r=>r||fetch(e.request)))});
