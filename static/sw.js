// Service worker: app shell cached for instant start; API network-first with cached fallback (read-only offline).
const V = 'sl-v40b';
const SHELL = ['/', '/static/manifest.webmanifest', '/static/icon-192.png', '/static/icon-512.png'];
self.addEventListener('install', e => { e.waitUntil(caches.open(V).then(c => c.addAll(SHELL)).then(() => self.skipWaiting())); });
self.addEventListener('activate', e => { e.waitUntil(caches.keys().then(ks => Promise.all(ks.filter(k => k !== V).map(k => caches.delete(k)))).then(() => self.clients.claim())); });
self.addEventListener('fetch', e => {
  const u = new URL(e.request.url);
  if (e.request.method !== 'GET' || u.origin !== location.origin) return;
  const isApi = u.pathname.startsWith('/api/');
  const isMutation = isApi && u.searchParams.has('data');
  if (isMutation || u.pathname === '/api/login' || u.pathname === '/api/auth') return;   // never cache writes / auth
  if (isApi) {   // network first, fall back to last good copy (per profile) so the list still opens in the shop with no signal
    const key = u.pathname + '?p=' + (e.request.headers.get('X-Profile') || '');
    e.respondWith(fetch(e.request).then(r => { if (r.ok && u.pathname !== '/api/barcode') { const cp = r.clone(); caches.open(V).then(c => c.put(key, cp)); } return r; })
      .catch(() => caches.match(key).then(r => r || new Response('{"error":"offline"}', {status: 503, headers: {'Content-Type': 'application/json'}}))));
    return;
  }
  if (u.pathname.startsWith('/static/') && u.searchParams.has('v')) {   // hashed assets: cache first, forever
    e.respondWith(caches.match(e.request).then(r => r || fetch(e.request).then(res => { if (res.ok) { const cp = res.clone(); caches.open(V).then(c => c.put(e.request, cp)); } return res; })));
    return;
  }
  // shell: network first (so UI updates land immediately), cache fallback
  e.respondWith(fetch(e.request).then(r => { if (r.ok) { const cp = r.clone(); caches.open(V).then(c => c.put(e.request, cp)); } return r; })
    .catch(() => caches.match(e.request, {ignoreSearch: true})));
});
