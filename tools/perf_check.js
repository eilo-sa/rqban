#!/usr/bin/env node
/* Smoothness check for the two maps (run from anywhere with playwright installed):
     node tools/perf_check.js [baseUrl=https://rqban.app] [throttle=4]
   Emulates a weak phone (CPU throttled, touch), pans the map and measures frame times, DOM size, load time and page weight,
   for both countries in full and lite mode. Prints one JSON report; exit code 1 when a budget is broken. */
const { chromium } = require('playwright');
const BASE = (process.argv[2] || 'https://rqban.app').replace(/\/$/, ''), RATE = +(process.argv[3] || 4);
const BUDGET = { p50: 20, p90: 40, long: 6, nodes: 3500, htmlKB: 2200, loadMs: 9000 };   // p50/p90 = frame ms during a pan at the given CPU throttle
const PAGES = [['yemen', '/yemen/'], ['lebanon', '/lebanon/']], MODES = ['full', 'lite'];
(async () => {
  const b = await chromium.launch(), out = [], bad = [];
  for (const [slug, path] of PAGES) for (const mode of MODES) {
    const ctx = await b.newContext({ viewport: { width: 390, height: 844 }, deviceScaleFactor: 2, hasTouch: true, isMobile: true });
    const pg = await ctx.newPage(), errs = []; let htmlKB = 0;
    pg.on('pageerror', e => errs.push(e.message.slice(0, 120)));
    pg.on('response', async r => { if (r.url().split('?')[0].endsWith(path) || r.url().split('?')[0].endsWith(path + 'index.html')) { try { htmlKB = Math.round((await r.body()).length / 1024) } catch (_) {} } });
    await pg.addInitScript(() => sessionStorage.setItem('rq_in', '1'));
    await pg.route('**/site.json*', r => r.fulfill({ json: { pin_on: false } }));
    const cdp = await ctx.newCDPSession(pg); await cdp.send('Emulation.setCPUThrottlingRate', { rate: RATE });
    const t0 = Date.now(); await pg.goto(BASE + path + '?perf=' + mode, { waitUntil: 'load', timeout: 60000 }); const loadMs = Date.now() - t0;
    await pg.waitForTimeout(4000);
    await pg.evaluate(() => { window.__f = []; let l = performance.now(); const t = n => { window.__f.push(n - l); l = n; requestAnimationFrame(t) }; requestAnimationFrame(t) });
    const bx = await pg.evaluate(() => { const r = document.getElementById('mapw').getBoundingClientRect(); return [r.x + r.width / 2, r.y + r.height / 2] });
    await pg.evaluate(() => { window.__f.length = 0 });
    await cdp.send('Input.dispatchTouchEvent', { type: 'touchStart', touchPoints: [{ x: bx[0], y: bx[1] }] });
    for (let i = 0; i < 60; i++) { await cdp.send('Input.dispatchTouchEvent', { type: 'touchMove', touchPoints: [{ x: bx[0] - i * 3, y: bx[1] + i * 2 }] }); await pg.waitForTimeout(16) }
    await cdp.send('Input.dispatchTouchEvent', { type: 'touchEnd', touchPoints: [] }); await pg.waitForTimeout(1200);
    const f = (await pg.evaluate(() => window.__f)).sort((a, c) => a - c), pc = p => +(f[Math.floor(f.length * p)] || 0).toFixed(1);
    const nodes = await pg.evaluate(() => document.getElementsByTagName('*').length);
    const r = { page: slug, mode, p50: pc(.5), p90: pc(.9), long: f.filter(x => x > 100).length, nodes, htmlKB, loadMs, errors: errs.length };
    for (const [k, v] of Object.entries(BUDGET)) if (r[k] > v) bad.push(`${slug}/${mode}: ${k}=${r[k]} > ${v}`);
    if (errs.length) bad.push(`${slug}/${mode}: ${errs.length} page errors (${errs[0]})`);
    out.push(r); await ctx.close();
  }
  await b.close();
  console.log(JSON.stringify({ at: new Date().toISOString(), base: BASE, throttle: RATE, budget: BUDGET, results: out, breaches: bad }, null, 1));
  process.exit(bad.length ? 1 : 0);
})();
