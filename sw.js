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
async function show() {
  const last = await lastSeq(); let items = [];
  for (let i = 0; i < 3 && !items.length; i++) {
    try { const r = await fetch('/api/admin/push/feed', { cache: 'no-store' }); items = (await r.json()).items || [] } catch (_) { await new Promise(r => setTimeout(r, 700)) }
  }
  let fresh = items.filter(x => x.seq > last).slice(-5);
  if (!fresh.length && items.length) fresh = [items[items.length - 1]];          // a push must always show something
  if (!fresh.length) fresh = [{ seq: last, title: '\u{1F1FE}\u{1F1EA} غرفة عمليات اليمن', body: 'تحديث جديد في غرفة العمليات\n— ادخل المنصة لمعرفة المزيد', tag: 'rq', url: '/yemen/' }];
  for (const x of fresh) {
    await self.registration.showNotification(x.title || '\u{1F1FE}\u{1F1EA} غرفة عمليات اليمن', {
      body: (x.body || '') + (/welcome|test|optest/.test(x.tag || '') ? '' : '\n— ادخل المنصة لمعرفة المزيد'), tag: x.tag || ('rq' + x.seq), lang: 'ar', dir: 'rtl',
      icon: '/icon-192-v2.png', badge: '/icon-192-v2.png', data: { url: x.url || '/yemen/' }
    });
  }
  await saveSeq(Math.max(last, ...fresh.map(x => x.seq || 0)));
}
self.addEventListener('push', e => e.waitUntil(show()));
self.addEventListener('notificationclick', e => {
  e.notification.close();
  const url = (e.notification.data && e.notification.data.url) || '/yemen/';
  e.waitUntil((async () => {
    const all = await self.clients.matchAll({ type: 'window', includeUncontrolled: true });
    for (const c of all) { if (c.url.includes(url) && 'focus' in c) return c.focus() }
    if (all.length && 'navigate' in all[0]) { try { await all[0].focus(); return await all[0].navigate(url) } catch (_) {} }
    return self.clients.openWindow(url);
  })());
});
