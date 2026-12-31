// Keeps the page and its map library on the phone so it opens without a connection.
const CACHE='heatmap-app-v1';
const LIB='https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.9.4/';
self.addEventListener('install',e=>{
  self.skipWaiting();
  e.waitUntil(caches.open(CACHE).then(c=>c.addAll(['./',LIB+'leaflet.min.css',LIB+'leaflet.min.js'])));
});
self.addEventListener('activate',e=>e.waitUntil(self.clients.claim()));
self.addEventListener('fetch',e=>{
  const url=e.request.url;
  if(url.startsWith(LIB)){
    e.respondWith(caches.match(url).then(hit=>hit||fetch(e.request)));
  }else if(e.request.mode==='navigate'){
    // newest page when online (4 s limit), saved copy otherwise
    e.respondWith(fetch(url,{cache:'no-cache',signal:AbortSignal.timeout(4000)}).then(async r=>{
      if(!r.ok)throw 0;
      (await caches.open(CACHE)).put('./',r.clone());return r;
    }).catch(()=>caches.match('./')));
  }
});
