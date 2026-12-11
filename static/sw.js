// Service worker: app shell cached for instant start; API network-first with cached fallback (read-only offline).
const V = 'sl-v42';
const SHELL = ['/', '/static/icon-192.png', '/static/icon-512.png'];
// Only these read-only endpoints are kept for offline use in the shop. Everything else (auth, devices, backups, manifest …) is network-only.
const OFFLINE_OK = ['/api/boot', '/api/items', '/api/meta', '/api/history', '/api/recipes', '/api/shops', '/api/settings', '/api/catalog', '/api/results', '/api/profiles'];
// Cache namespace = the server-issued session id (the part of the token before the dot; the signature is never stored).
// Requests without a session header (cookie-only fallback page) are not cached at all.
const ident = r => ((r.headers.get('X-Session') || '').split('.')[0] || '');
self.addEventListener('install', e => { e.waitUntil(caches.open(V).then(c => c.addAll(SHELL)).then(() => self.skipWaiting())); });
self.addEventListener('activate', e => { e.waitUntil(caches.keys().then(ks => Promise.all(ks.filter(k => k !== V).map(k => caches.delete(k)))).then(() => self.clients.claim())); });
self.addEventListener('fetch', e => {
  const u = new URL(e.request.url);
  if (e.request.method !== 'GET' || u.origin !== location.origin) return;
  const isApi = u.pathname.startsWith('/api/');
  const isMutation = isApi && u.searchParams.has('data');
  if (u.pathname.endsWith('.webmanifest')) return;   // may carry a per-device start_url – never cache
  if (isApi && (isMutation || !OFFLINE_OK.includes(u.pathname))) return;   // allowlist: writes, auth, devices, backups … are never cached
  if (isApi && !ident(e.request)) return;   // no session identity -> never cache
  if (isApi) {   // network first, fall back to last good copy – keyed by endpoint + query + profile + session identity
    u.searchParams.delete('_'); const key = u.pathname + u.search + (u.search ? '&' : '?') + 'p=' + (e.request.headers.get('X-Profile') || '') + '&i=' + ident(e.request);
    e.respondWith(fetch(e.request).then(r => { if (r.ok && u.pathname !== '/api/barcode') { const cp = r.clone(); caches.open(V).then(c => c.put(key, cp)); } return r; })
      .catch(() => caches.match(key).then(r => r || new Response('{"error":"offline"}', {status: 503, headers: {'Content-Type': 'application/json'}}))));
    return;
  }
  if (u.pathname.startsWith('/static/') && u.searchParams.has('v')) {   // hashed assets: cache first, forever
    e.respondWith(caches.match(e.request).then(r => r || fetch(e.request).then(res => { if (res.ok) { const cp = res.clone(); caches.open(V).then(c => c.put(e.request, cp)); } return res; })));
    return;
  }
  // app shell: ONLY the allowlisted shell URLs are cached (never /invite, /login, /join, /setup or anything personalised)
  if (!SHELL.includes(u.pathname)) return;
  e.respondWith(fetch(e.request).then(r => { if (r.ok) { const cp = r.clone(); caches.open(V).then(c => c.put(u.pathname, cp)); } return r; })
    .catch(() => caches.match(u.pathname)));
});
