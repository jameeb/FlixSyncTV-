// Creator One Cinema Studios — Service Worker (KILL SWITCH)
//
// Older builds of FlixSyncTV registered a caching service worker that
// aggressively cached '/', '/static/js/bundle.js' and '/static/css/main.css'.
// That cache is now serving stale UI to returning visitors even after new
// deploys of the Creator One Cinema Studios rebuild.
//
// This file replaces that worker with a self-destructing shim: it deletes
// every cached entry, unregisters itself, and force-reloads all controlled
// clients. Once it's done, the browser goes back to plain network fetches
// and picks up the latest build on every load.

self.addEventListener('install', (event) => {
  self.skipWaiting();
});

self.addEventListener('activate', (event) => {
  event.waitUntil((async () => {
    try {
      const names = await caches.keys();
      await Promise.all(names.map((n) => caches.delete(n)));
    } catch (_) { /* ignore */ }
    try {
      await self.registration.unregister();
    } catch (_) { /* ignore */ }
    try {
      const clients = await self.clients.matchAll({ type: 'window' });
      clients.forEach((client) => {
        if ('navigate' in client) client.navigate(client.url);
      });
    } catch (_) { /* ignore */ }
  })());
});

// Pass-through — no caching, ever.
self.addEventListener('fetch', (event) => {
  event.respondWith(fetch(event.request));
});
