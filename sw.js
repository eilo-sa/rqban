/* RQBAN service worker — web-app notifications only (no offline caching, so the live site is never served stale).
   The server sends a payload-less push; here we fetch the latest alerts and show them as «غرفة عمليات …» notifications. */
self.addEventListener('install', e => self.skipWaiting());
self.addEventListener('activate', e => e.waitUntil(self.clients.claim()));

async function lastSeq() {
  try { const c = await caches.open('rq-push'); const r = await c.match('/__last'); return r ? (+(await r.text()) || 0) : 0 } catch (_) { return 0 }
}
async function saveSeq(n) {
  try { const c = await caches.open('rq-push'); await c.put('/__last', new Response(String(n))) } catch (_) {}
}
// this device's id on the server (first 10 hex of sha1(endpoint)): the feed then holds only the countries it follows
async function devId() {
  try {
    const s = await self.registration.pushManager.getSubscription(); if (!s) return '';
    const h = await crypto.subtle.digest('SHA-1', new TextEncoder().encode(s.endpoint));
    return [...new Uint8Array(h)].map(b => b.toString(16).padStart(2, '0')).join('').slice(0, 10)
  } catch (_) { return '' }
}
async function show() {
  const last = await lastSeq(); let items = []; const d = await devId();
  for (let i = 0; i < 3 && !items.length; i++) {
    try { const r = await fetch('/api/admin/push/feed' + (d ? '?d=' + d : ''), { cache: 'no-store' }); items = (await r.json()).items || [] } catch (_) { await new Promise(r => setTimeout(r, 700)) }
  }
  let fresh = items.filter(x => x.seq > last); const tg = new Set(); fresh = fresh.filter(x => { const k = x.tag || ('rq' + x.seq); if (tg.has(k)) return false; tg.add(k); return true }).slice(-5);   // one notification per item
  if (!fresh.length && items.length) fresh = [items[items.length - 1]];          // a push must always show something
  if (!fresh.length) fresh = [{ seq: last, title: 'خرائط رقبان', body: 'تحديث جديد في غرف العمليات', tag: 'rq', url: '/' }];
  for (const x of fresh) {
    await self.registration.showNotification(x.title || 'خرائط رقبان', {
      body: (x.body || '') + (/welcome|test|optest/.test(x.tag || '') ? '' : '\n— ادخل المنصة لمعرفة المزيد'), tag: x.tag || ('rq' + x.seq), lang: 'ar', dir: 'rtl',
      icon: '/icon-192-v2.png', badge: '/icon-192-v2.png', data: { url: x.url || '/' }
    });
  }
  await saveSeq(Math.max(last, ...fresh.map(x => x.seq || 0)));
}
self.addEventListener('push', e => e.waitUntil(show()));
self.addEventListener('notificationclick', e => {
  e.notification.close();
  const url = (e.notification.data && e.notification.data.url) || '/';
  e.waitUntil((async () => {
    const all = await self.clients.matchAll({ type: 'window', includeUncontrolled: true });
    for (const c of all) { if (c.url.includes(url) && 'focus' in c) return c.focus() }
    if (all.length && 'navigate' in all[0]) { try { await all[0].focus(); return await all[0].navigate(url) } catch (_) {} }
    return self.clients.openWindow(url);
  })());
});
