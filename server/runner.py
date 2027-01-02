"""RQBAN feed runner: runs the fetch scripts on their own intervals and publishes
the results to the web root. Runs from /srv/rqban/work (JSON state lives there).

Control is GitOps: server/control.json and server/ops.json live in the repo and are
pulled every POLL seconds, so feeds can be toggled, data cleared and the service
restarted by committing to the repo — no shell access to the box needed."""
import os, sys, time, json, shutil, subprocess, threading, hashlib, glob, collections
try:
    import admin  # dashboard API (server/admin.py); a failure here must never stop the feeds
except Exception as _e:
    admin = None; print("admin module unavailable:", _e, flush=True)

try:
    import takedown  # «احذف من الموقع» (server/takedown.py); a failure here must never stop the feeds: plain copies then
except Exception as _e:
    print("takedown module unavailable:", _e, flush=True)
    class takedown:   # noqa: N801 — same interface, no filtering
        @staticmethod
        def copy_filtered(src, dst, work): shutil.copyfile(src, dst); return 0
        @staticmethod
        def start(*a): pass
SRC = os.environ.get("RQ_SRC", "/opt/rqban")
WORK = os.environ.get("RQ_WORK", "/srv/rqban/work")
WWW = os.environ.get("RQ_WWW", "/srv/rqban/www")
try:   # pipeline tracer (server/pipeline.py): stage timings of every post, source -> screen. Optional: without it the feeds run exactly the same
    import pipeline as _pl
    TRACER = _pl.Tracer(WORK) if os.path.isdir(WORK) else None
except Exception as _e:
    TRACER = None; print("pipeline tracer unavailable:", _e, flush=True)
try:   # deploy gate: a freshly deployed commit that keeps crashing the runner is switched back to the last good one, before anything else runs
    import gate
    if os.path.isdir(WORK) and gate.boot_guard(SRC, WORK, log=lambda *a: print(*a, flush=True)):
        print("gate: rolled back after repeated crashes, restarting on the good version", flush=True); os._exit(1)
except Exception as _e:
    gate = None; print("gate unavailable:", _e, flush=True)
SITE = ["index.html", "panel.html", "admin.html", "admin2.html", "sw.js", "manifest.webmanifest", "icon-180-v2.png", "icon-192-v2.png", "icon-512-v2.png", "favicon-16-v2.png", "favicon-32-v2.png",
        "icon-maskable-512-v2.png", "icon-192-v3.png", "icon-512-v3.png", "icon-maskable-512-v3.png", "app/index.html", "legal/index.html"]   # app/ = install page (rqban.app/app)
PRIVATE = {"reviews.json", "usage.json", "audit.json", "show_audit.json", "findings.json", "autofix.json",
           "places_queue.json", "gazetteer_status.json", "ocha_status.json", "geo_ye.partial.json", "pipeline.json", "unmapped_last.json"}   # places unit: research queue + build state stay private
# Countries: each one is a fully separate page + data folder (WWW/<slug>/index.html, WWW/<slug>/data/*.json,
# WWW/<slug>/show/). The root index.html is only the world landing page and holds no country data.
# Feeds of a country are written to WWW/<slug>/data/; the legacy root copies are still written during the transition.
COUNTRIES = {"yemen": {"page": "countries/yemen/index.html"}}
LEGACY_ROOT = True
# Other countries live fully in their own folder (countries/<slug>/: country.json registry, page, scripts), run in their own
# work dir (WORK/<slug>), publish only to WWW/<slug>/data, and stay OFF until control feeds["country.<slug>"] is true.
# They never touch Yemen's work dir, lanes, usage.json or root files.
def load_countries():
    out = {}
    for f in glob.glob(os.path.join(SRC, "countries", "*", "country.json")):
        try: c = json.load(open(f, encoding="utf-8"))
        except Exception as e: print("bad country registry", f, e, flush=True); continue
        if isinstance(c, dict) and c.get("slug") and c["slug"] != "yemen" and isinstance(c.get("lanes"), dict): out[c["slug"]] = c
    return out
NEW_COUNTRIES = load_countries()
NOT_DATA = {"status.json", "site.json"}
POLL = 120  # seconds between git pulls / control refreshes

# Each lane runs its scripts one after another, so scripts that share usage.json never overlap.
LANES = {
    "civil":    [("fetch_civil.py", 1, 40)],
    "breaking": [("fetch_breaking.py", 1, 60)],
    "news":     [("fetch_news.py", 1, 90), ("fetch_ticker.py", 1, 60), ("fetch_events.py", 1, 90)],
    "geo":      [("build_geo_index.py", 300, 900), ("fetch_gazetteer.py", 900, 900), ("fetch_overture.py", 21600, 1800), ("fetch_ocha.py", 21600, 900)],   # the place index is (re)built here, never inside the minute-by-minute runs   # gazetteer builds in resumable chunks every 15 min until done  # one-time frozen place-name gazetteer: re-checks until it is built, then does nothing
    "roads":    [("fetch_roads.py", 1800, 1500)],  # own lane so a slow gazetteer/overture never blocks it; retries every 30 min until built
    "ais":      [("fetch_ais.py", 1200, 150)],  # listens ~75s per run, so it gets its own lane
    "paid":     [("fetch_flights.py", 60, 120), ("fetch_airports.py", 300, 180), ("fetch_mst.py", 300, 120)],
    "audit":    [("audit_map.py", 60, 120)],   # continuous accuracy audit of everything on the map (free, no AI)
    "review":   [("review_events.py", 30, 120)],   # second reader: Claude Haiku re-reads each new event within a minute (needs ANTHROPIC_API_KEY)
    "misc":     [("fetch_ukmto.py", 300, 60), ("fetch_net.py", 300, 60), ("fetch_fires.py", 900, 120),
                 ("fetch_sats.py", 3600, 120), ("fetch_transits.py", 3600, 120), ("fetch_gibs.py", 3600, 120)],
}
# script -> control feed key
SCRIPT_FEED = {
    "fetch_civil.py": "civil", "fetch_breaking.py": "breaking", "fetch_news.py": "coalition",
    "fetch_ticker.py": "news", "fetch_events.py": "events", "fetch_flights.py": "flights",
    "fetch_airports.py": "airports", "fetch_mst.py": "ships", "fetch_ais.py": "ships", "fetch_ukmto.py": "ukmto",
    "fetch_net.py": "net", "fetch_fires.py": "fires", "fetch_sats.py": "sats",
    "fetch_transits.py": "transits", "fetch_gibs.py": "gibs", "review_events.py": "review",
    "fetch_gazetteer.py": "events", "fetch_overture.py": "events", "fetch_ocha.py": "events", "build_geo_index.py": "events", "fetch_roads.py": "events",
}
# feeds whose output must be emptied while the feed is OFF, so nothing stale/unvetted is served
BLANK_WHEN_OFF = {"breaking": "breaking.json", "news": "news.json", "events": "events.json"}

lock = threading.Lock()
STARTED = time.time()
LOGS = collections.deque(maxlen=400)
CONTROL = {"paused": False, "feeds": {}, "poll": POLL, "intervals": {}}
LANE_EV = {}      # lane name -> Event, set to wake the lane (run-now / interval change)
RUNNOW = set()    # scripts to run immediately
GIT_SHA = ""
FEEDS = sorted(set(SCRIPT_FEED.values()))  # every feed key, for the status panel

def log(*a):
    LOGS.append(time.strftime("%H:%M:%S") + " " + " ".join(str(x) for x in a))
    print(time.strftime("%H:%M:%S"), *a, flush=True)

def git_sha():
    try:
        r = subprocess.run(["git", "-C", SRC, "rev-parse", "--short", "HEAD"],
                           capture_output=True, text=True, timeout=20)
        return r.stdout.strip()
    except Exception:
        return ""

def publish(name):
    src = os.path.join(WORK, name)
    if name in PRIVATE or not os.path.isfile(src): return
    tmp = os.path.join(WWW, "." + name + ".tmp")
    with lock:
        takedown.copy_filtered(src, tmp, WORK)   # «احذف من الموقع»: a taken-down item never comes back with the next fetch
        if name not in NOT_DATA:
            for slug in COUNTRIES:   # yemen's feeds live in WORK; copy to its own data folder
                dd = os.path.join(WWW, slug, "data"); os.makedirs(dd, exist_ok=True)
                t2 = os.path.join(dd, "." + name + ".tmp"); shutil.copyfile(tmp, t2); os.replace(t2, os.path.join(dd, name))
        if LEGACY_ROOT or name in NOT_DATA: os.replace(tmp, os.path.join(WWW, name))
        else: os.remove(tmp)
    if TRACER and name not in NOT_DATA: TRACER.published("yemen", name)

def read_json(path, default=None):
    try: return json.load(open(path, encoding="utf-8"))
    except Exception: return default

def enabled(feed):
    if CONTROL.get("paused"): return False
    return CONTROL.get("feeds", {}).get(feed, True)

def blank(fname):
    """Write an empty items file to WORK and WWW if it is not already empty."""
    p = os.path.join(WORK, fname); cur = read_json(p, {})
    if cur.get("items") in (None, []) and os.path.isfile(os.path.join(WWW, fname)): return
    json.dump({"items": [], "cleared": True}, open(p, "w", encoding="utf-8"), ensure_ascii=False)
    publish(fname); log("blanked", fname)

def mtimes():
    return {f: os.path.getmtime(f) for f in glob.glob(os.path.join(WORK, "*.json"))}

LAST_OK = {}   # feed -> time of the last run that finished without error (separate from 'file last changed')

LAST_ERR = {}   # script / feed -> (time, reason): the CAUSE the watchdog quotes when a fetcher or lane is late (owner, 17 Dec: every notice says why)
def _note_err(script, feed, rc, out, timeout=None):
    """remember why the last run of a script failed (or clear it on success); keyed by the script and by its feed"""
    if rc == 0:
        LAST_ERR.pop(script, None)
        if feed: LAST_ERR.pop(feed, None)
        return
    why = ("انتهت مهلة التشغيل (%d ثانية) قبل أن ينجح" % timeout) if rc is None else ("فشل التشغيل (رمز %d)%s" % (rc, (": " + out[-1][:140]) if out else ""))
    LAST_ERR[script] = (time.time(), why)
    if feed: LAST_ERR[feed] = (time.time(), why)

# Self-healing timeouts (owner, 19 Dec: «a fault must never wait for someone to read Telegram»). A script killed by its timeout
# again and again is not fixed by a restart: it just needs more time today (a busier server, a slow source). Each timeout raises
# that script's own limit by half (at most TO_MAX times its base); every success brings it back down slowly. Nothing else changes.
TO_MAX = 3.0
_TOF = os.path.join(WORK, ".timeouts.json")   # kept across restarts: a watchdog restart must not undo what was learnt
try: TO_BOOST = {k: float(v) for k, v in json.load(open(_TOF, encoding="utf-8")).items()}
except Exception: TO_BOOST = {}
def _to_save():
    try:
        tmp = _TOF + ".tmp"; json.dump({k: round(v, 3) for k, v in TO_BOOST.items()}, open(tmp, "w", encoding="utf-8")); os.replace(tmp, _TOF)
    except Exception: pass
LOW_PRIO = {"audit_map.py"}   # the auditors yield the CPU to the news / events path (they are not time-critical)
def _to(key, base): return int(base * TO_BOOST.get(key, 1.0))
def _to_done(key, timed_out):
    b = TO_BOOST.get(key, 1.0)
    if timed_out:
        nb = min(b * 1.5, TO_MAX); TO_BOOST[key] = nb
        if nb != b: log(key, "timed out: its limit is raised to %.1fx" % nb); _to_save()
    elif b > 1.0:
        nb = b * 0.99   # back to the base over ~2 hours of minute runs
        if nb <= 1.0: TO_BOOST.pop(key, None)
        else: TO_BOOST[key] = nb
        _to_save()
_NICE = shutil.which("nice")
def _prio(script):   # a command prefix, not a pre-exec hook (those are unsafe in a threaded program)
    return [_NICE, "-n", "10"] if script in LOW_PRIO and _NICE else []

# ---- warm runner (server/zygote.py): one warm process per room keeps the shared modules and the place index loaded; each run
# is a fresh fork of it, the same script / folder / environment as before. Off: control.json "warm_runner": false (all rooms)
# or "warm_off": ["yemen", ...]. Long / rare jobs always run the old way.
import ast, zygote
WARM_SKIP = {"build_geo_index.py", "fetch_gazetteer.py", "fetch_overture.py", "fetch_ocha.py", "fetch_roads.py", "fetch_ais.py"}
WARM = {}; WARM_LOCK = threading.Lock()
def _warm_mods(dirs, scripts):
    """the modules the room's scripts import at their top (static), in order: they are imported on every run anyway"""
    out = []
    def guarded(n):   # a lane script is preloaded only if importing it runs nothing (it has a main guard)
        for d in dirs:
            p = os.path.join(d, n + ".py")
            if os.path.isfile(p):
                try: return '__name__ == "__main__"' in open(p, encoding="utf-8").read()
                except OSError: return False
        return False
    def add(n):
        if n and n not in out and (n + ".py" not in scripts or guarded(n)): out.append(n)
    for sc in scripts:
        for d in dirs:
            p = os.path.join(d, sc)
            if not os.path.isfile(p): continue
            try: tree = ast.parse(open(p, encoding="utf-8").read())
            except Exception: break
            body = []
            for n in tree.body: body += [n] + (n.body if isinstance(n, ast.Try) else [])
            for n in body:
                if isinstance(n, ast.Import):
                    for a in n.names: add(a.name)
                elif isinstance(n, ast.ImportFrom) and n.module and not n.level: add(n.module)
            break
    return out
def _exec(slug, script, cwd, env, timeout, nice, dirs, scripts):
    """-> (rc, output lines); raises subprocess.TimeoutExpired"""
    name = os.path.basename(script)
    if CONTROL.get("warm_runner", True) is not False and slug not in (CONTROL.get("warm_off") or []) and name not in WARM_SKIP and timeout <= 900:
        with WARM_LOCK:
            w = WARM.get(slug)
            if w is not None and w.env != env: w.stop(); w = None   # the room's environment changed: a new warm process
            if w is None:
                warm = "fetch_events.geo_index" if slug == "yemen" and os.path.isfile(os.path.join(cwd, "geo_index.cache")) else ""
                w = WARM[slug] = zygote.Warm(slug, WORK, env, cwd, _warm_mods(dirs, scripts), warm, log=log)
        r = w.run(script, cwd, timeout, nice)
        if r is not None: return r
    r = subprocess.run(_prio(name) + [sys.executable, script], cwd=cwd, capture_output=True, text=True, timeout=timeout, env=env)
    return r.returncode, (r.stdout + r.stderr).strip().splitlines()

def run(script, timeout):
    feed = SCRIPT_FEED.get(script)
    if feed and not enabled(feed):
        if feed in BLANK_WHEN_OFF: blank(BLANK_WHEN_OFF[feed])
        return 0
    before = mtimes(); t = time.time(); tok = TRACER.begin("yemen", script) if TRACER else None; rc_ = 1
    try:
        timeout = _to(script, timeout)
        rc, out = _exec("yemen", os.path.join(SRC, "scripts", script), WORK, dict(os.environ, PYTHONPATH=os.path.join(SRC, "scripts"), PYTHONDONTWRITEBYTECODE="1"),
                        timeout, 10 if script in LOW_PRIO else 0, [os.path.join(SRC, "scripts")], [s for its in LANES.values() for s, _, _ in its])
        if rc or out: log(script, "rc=%d" % rc, (out[-1] if out else "")[:200])
        rc_ = rc
        if not rc and feed: LAST_OK[feed] = time.time()
        _note_err(script, feed, rc, out); _to_done(script, False)
    except subprocess.TimeoutExpired:
        log(script, "timeout"); _note_err(script, feed, None, [], timeout); _to_done(script, True)
    if TRACER: TRACER.end(tok, t, time.time(), rc_, script=script, country="yemen")   # stamps the new items BEFORE they are published
    for f, m in mtimes().items():
        if before.get(f) != m: publish(os.path.basename(f))
    return time.time() - t

def country_on(slug):
    return (not CONTROL.get("paused")) and bool(CONTROL.get("feeds", {}).get("country." + slug, False))

def country_feed_on(slug, feed):
    return CONTROL.get("feeds", {}).get(slug + "." + feed, True)

def cmtimes(wd):
    return {f: os.path.getmtime(f) for f in glob.glob(os.path.join(wd, "*.json"))}

def _cenv(slug):
    """each country's scripts read their own effective control (sources + filters) and event kinds, never Yemen's"""
    d = os.path.join(WORK, "admin"); e = {}
    c = os.path.join(d, "control_eff_%s.json" % slug); k = os.path.join(d, "kinds_%s.json" % slug)
    if os.path.isfile(c): e["RQ_CONTROL"] = c
    if os.path.isfile(k): e["RQ_KINDS"] = k
    return e

def run_country(slug, script, timeout):
    c = NEW_COUNTRIES[slug]; feed = (c.get("feeds") or {}).get(script)
    if not country_on(slug) or (feed and not country_feed_on(slug, feed)): return 0
    wd = os.path.join(WORK, slug); os.makedirs(wd, exist_ok=True)
    sd = os.path.join(SRC, "countries", slug, "scripts"); before = cmtimes(wd); t = time.time(); tok = TRACER.begin(slug, script) if TRACER else None; rc_ = 1
    try:
        timeout = _to(slug + "/" + script, timeout)
        rc, out = _exec(slug, os.path.join(sd, script), wd, dict(os.environ, PYTHONPATH=sd + os.pathsep + os.path.join(SRC, "scripts"), PYTHONDONTWRITEBYTECODE="1", RQ_COUNTRY=slug, **_cenv(slug)),
                        timeout, 10 if script in LOW_PRIO else 0, [sd, os.path.join(SRC, "scripts")], [a for its in (c.get("lanes") or {}).values() for a, _, _ in its])
        if rc or out: log(slug + "/" + script, "rc=%d" % rc, (out[-1] if out else "")[:200])
        rc_ = rc
        if not rc and feed: LAST_OK[slug + "/" + feed] = time.time()
        _note_err(slug + "/" + script, slug + "/" + feed if feed else None, rc, out); _to_done(slug + "/" + script, False)
    except subprocess.TimeoutExpired:
        log(slug + "/" + script, "timeout"); _note_err(slug + "/" + script, slug + "/" + feed if feed else None, None, [], timeout); _to_done(slug + "/" + script, True)
    if TRACER: TRACER.end(tok, t, time.time(), rc_, script=script, country=slug)
    for f, m in cmtimes(wd).items():
        name = os.path.basename(f)
        if before.get(f) != m and name not in PRIVATE and name not in NOT_DATA:
            dd = os.path.join(WWW, slug, "data"); os.makedirs(dd, exist_ok=True)
            tmp = os.path.join(dd, "." + name + ".tmp"); takedown.copy_filtered(f, tmp, WORK); os.replace(tmp, os.path.join(dd, name))
            if TRACER: TRACER.published(slug, name)
    return time.time() - t

def country_lane(slug, name, items):
    nxt = {s: 0 for s, _, _ in items}; ev = LANE_EV.setdefault(slug + "/" + name, threading.Event())
    while True:
        now = time.time()
        for s, every, to in items:
            k = slug + "/" + s
            if k in RUNNOW: RUNNOW.discard(k); nxt[s] = 0
            if now >= nxt[s]:
                try: run_country(slug, s, to)
                except Exception as e: log(k, "lane error (kept running):", type(e).__name__, str(e)[:160])   # one bad run must never kill the lane
                nxt[s] = time.time() + max(1, int(CONTROL.get("intervals", {}).get(k, every)))
        ev.clear(); ev.wait(max(1, min(min(nxt.values()) - time.time(), 60)))

def lane(name, items):
    nxt = {s: 0 for s, _, _ in items}; ev = LANE_EV.setdefault(name, threading.Event())
    while True:
        now = time.time()
        for s, every, to in items:
            if s in RUNNOW: RUNNOW.discard(s); nxt[s] = 0
            if now >= nxt[s]:
                try: run(s, to)
                except Exception as e: log(s, "lane error (kept running):", type(e).__name__, str(e)[:160])
                nxt[s] = time.time() + max(1, int(CONTROL.get("intervals", {}).get(s, every)))
        ev.clear(); ev.wait(max(1, min(min(nxt.values()) - time.time(), 60)))

def start_lane(name):
    """start (or restart, if its thread died) one fetch lane by its thread name: «breaking», «lebanon-events»… -> True if started"""
    if any(th.name == name and th.is_alive() for th in threading.enumerate()): return False
    if name in LANES: tgt, args = lane, (name, LANES[name])
    else:
        slug, _, n = name.partition("-"); its = ((NEW_COUNTRIES.get(slug) or {}).get("lanes") or {}).get(n)
        if its is None: return False
        tgt, args = country_lane, (slug, n, [(a, int(b), int(d)) for a, b, d in its])
    threading.Thread(target=tgt, args=args, daemon=True, name=name).start(); log("lane started:", name)
    return True

def digest(paths):
    h = hashlib.sha1()
    for p in paths:
        try: h.update(open(p, "rb").read())
        except OSError: pass
    return h.hexdigest()

def put_file(dst, data):
    """Write dst only if the bytes differ, so an unchanged file keeps its mtime/Last-Modified
    (otherwise browsers see a 'new version' every poll and the update prompt never goes away)."""
    try:
        if os.path.isfile(dst) and open(dst, "rb").read() == data: return
    except OSError: pass
    tmp = os.path.join(os.path.dirname(dst), "." + os.path.basename(dst) + ".tmp")
    open(tmp, "wb").write(data); os.replace(tmp, dst)

def sync_site():
    maint = None
    if admin:
        try:
            site = admin.site_public()
            if site["maint"]["on"]: maint = site["maint"]
            put_file(os.path.join(WWW, "site.json"), json.dumps(site, ensure_ascii=False).encode("utf-8"))
        except Exception as e: log("site.json failed:", e)
    for f in SITE:
        p = os.path.join(SRC, f)
        if os.path.isfile(p):
            if f == "index.html" and maint is not None: data = admin.maint_html(maint).encode("utf-8")
            else: data = open(p, "rb").read()
            os.makedirs(os.path.dirname(os.path.join(WWW, f)), exist_ok=True); put_file(os.path.join(WWW, f), data)
    os.makedirs(os.path.join(WWW, "vendor"), exist_ok=True)  # self-hosted libraries (no third-party CDN)
    for f in ("d3.min.js", "satellite.min.js", "maplibre-gl.js"):
        p = os.path.join(SRC, "vendor", f)
        if os.path.isfile(p): put_file(os.path.join(WWW, "vendor", f), open(p, "rb").read())
    try:   # the front screen's ground (elevation tiles + lines), our own files: copied only when new or changed
        fd = os.path.join(SRC, "front")
        for dp, _, fs in os.walk(fd):
            out = os.path.join(WWW, "front", os.path.relpath(dp, fd)); os.makedirs(out, exist_ok=True)
            for f in fs:
                if f.startswith(".") or not f.endswith((".webp", ".json", ".mp3")): continue
                p2, d2 = os.path.join(dp, f), os.path.join(out, f)
                if f.endswith(".webp") and os.path.isfile(d2) and os.path.getsize(d2) == os.path.getsize(p2): continue
                put_file(d2, open(p2, "rb").read())
    except Exception as e: log("front assets failed:", e)
    for slug, cfg in COUNTRIES.items():  # each country page is published into its own folder
        p = os.path.join(SRC, cfg["page"])
        if os.path.isfile(p):
            os.makedirs(os.path.join(WWW, slug), exist_ok=True); put_file(os.path.join(WWW, slug, "index.html"), open(p, "rb").read())
    try:   # «شو 2» assets (voice clip): served next to the Yemen page; the show itself stays off until the owner approves it in the page code
        sd2 = os.path.join(SRC, os.path.dirname(COUNTRIES["yemen"]["page"]), "show2")
        if os.path.isdir(sd2):
            os.makedirs(os.path.join(WWW, "yemen", "show2"), exist_ok=True)
            for f in os.listdir(sd2):
                p2, d2 = os.path.join(sd2, f), os.path.join(WWW, "yemen", "show2", f)
                if os.path.isfile(p2) and not f.startswith(".") and not (os.path.isfile(d2) and os.path.getsize(d2) == os.path.getsize(p2)): put_file(d2, open(p2, "rb").read())
    except Exception as e: log("show2 assets failed:", e)
    for slug, c in NEW_COUNTRIES.items():  # other countries: page is published only while the country is switched on
        p = os.path.join(SRC, c.get("page", ""))
        if country_on(slug) and os.path.isfile(p):
            os.makedirs(os.path.join(WWW, slug), exist_ok=True); put_file(os.path.join(WWW, slug, "index.html"), open(p, "rb").read())
        if slug == "lebanon" and country_on(slug) and admin:  # occupation positions: dashboard-entered, each with a named source
            dd = os.path.join(WWW, slug, "data"); os.makedirs(dd, exist_ok=True)
            put_file(os.path.join(dd, "occupation.json"), json.dumps(admin.occ_public(), ensure_ascii=False).encode("utf-8"))
            put_file(os.path.join(dd, "roadstatus.json"), json.dumps(admin.roads_public(), ensure_ascii=False).encode("utf-8"))
    for slug in COUNTRIES:  # backfill: any feed already published at the root but missing in the country's own data folder
        dd = os.path.join(WWW, slug, "data"); os.makedirs(dd, exist_ok=True)
        for f in os.listdir(WWW):
            if f.endswith(".json") and not f.startswith(".") and f not in NOT_DATA and f not in PRIVATE and not os.path.isfile(os.path.join(dd, f)):
                try: put_file(os.path.join(dd, f), open(os.path.join(WWW, f), "rb").read())
                except OSError: pass
    if admin:   # the dashboard owns the show (videos, order, schedule); the repo folder is only the first seed
        try: admin.show_publish(WWW, ["show"] + [slug + "/show" for slug in COUNTRIES]); return
        except Exception as e: log("show publish failed:", e)
    sd = os.path.join(SRC, "show")  # show assets (music, clips, show.json): copied only when changed
    for dest in ["show"] + [slug + "/show" for slug in COUNTRIES]:
      if os.path.isdir(sd):
        os.makedirs(os.path.join(WWW, dest), exist_ok=True)
        for f in os.listdir(sd):
            p = os.path.join(sd, f); d = os.path.join(WWW, dest, f)
            if not os.path.isfile(p) or not f.lower().endswith((".mp3", ".m4a", ".mp4", ".webm", ".webp", ".jpg", ".json")) or f.startswith("."): continue
            try:
                if os.path.isfile(d) and os.path.getsize(d) == os.path.getsize(p) and os.path.getmtime(d) >= os.path.getmtime(p): continue
                tmp = os.path.join(WWW, dest, "." + f + ".tmp"); shutil.copyfile(p, tmp); os.replace(tmp, d)
            except OSError: pass

def base_control():
    return read_json(os.path.join(SRC, "server", "control.json"), {}) or {}

def apply_control():
    c = base_control()
    if admin:
        try:
            c = admin.effective_control(c)
            d = os.path.join(WORK, "admin"); os.makedirs(d, exist_ok=True)
            tmp = os.path.join(d, "control_eff.json.tmp"); json.dump(c, open(tmp, "w", encoding="utf-8"), ensure_ascii=False); os.replace(tmp, os.path.join(d, "control_eff.json"))
            os.environ["RQ_CONTROL"] = os.path.join(d, "control_eff.json")
            admin.write_country_controls(base_control())
            if os.path.isfile(os.path.join(d, "kinds.json")): os.environ["RQ_KINDS"] = os.path.join(d, "kinds.json")  # the fetch scripts read this
            n = (c.get("budget") or {}).get("fr24_monthly_credits")
            if n: os.environ["FR24_MONTHLY_CREDITS"] = str(int(n))
        except Exception as e: log("admin overlay failed:", e)
    if isinstance(c, dict):
        feeds = {k: v for k, v in dict(c.get("feeds", {})).items() if isinstance(v, bool)}
        try: poll = max(30, min(600, int(c.get("poll_seconds", POLL))))
        except Exception: poll = POLL
        global CONTROL; CONTROL = {"paused": bool(c.get("paused")), "feeds": feeds, "poll": poll, "intervals": c.get("_intervals") or {}}
        for ev in LANE_EV.values(): ev.set()
    # enforce blanking for any news-family feed that is currently off
    for feed, fname in BLANK_WHEN_OFF.items():
        if not enabled(feed): blank(fname)

def write_status():
    """Publish status.json: a live, at-a-glance view of every feed and the budget."""
    feeds = {}
    for feed in FEEDS:
        fn = feed + ".json"; p = os.path.join(WORK, fn)
        d = read_json(p, {}) or {}
        items = d.get("items")
        feeds[feed] = {
            "on": enabled(feed),
            "items": len(items) if isinstance(items, list) else None,
            "cleared": bool(d.get("cleared")),
            "updated": d.get("updated"),
            "age_min": int((time.time() - os.path.getmtime(p)) / 60) if os.path.isfile(p) else None,
            "last_ok_min": int((time.time() - LAST_OK[feed]) / 60) if feed in LAST_OK else None,   # fetcher ran fine this long ago (quiet source vs broken fetcher)
        }
    usage = read_json(os.path.join(WORK, "usage.json"), {}) or {}
    paid = {k: {"used": v.get("used"), "calls": v.get("calls"), "month": v.get("month")}
            for k, v in usage.items() if isinstance(v, dict)}
    c = read_json(os.environ.get("RQ_CONTROL") or os.path.join(SRC, "server", "control.json"), {}) or {}
    tc = ((c.get("news_policy") or {}).get("telegram_channels")) or []
    seen_src, news_sources = set(), []
    for e in tc:
        nm = isinstance(e, dict) and e.get("name")
        if nm and nm not in seen_src:
            seen_src.add(nm); news_sources.append({"name": nm, "tier": e.get("tier", 2)})
    st = {
        "updated": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "paused": CONTROL.get("paused", False),
        "poll": CONTROL.get("poll", POLL),
        "version": GIT_SHA,
        "feeds": feeds,
        "paid": paid,
        "news_sources": news_sources,
    }
    au = read_json(os.path.join(WORK, "audit.json"), None)
    pick = lambda a: {"updated": a.get("updated"), "ok": a.get("ok"), "counts": a.get("counts"), "checked": a.get("checked"), "ledger": a.get("ledger"), "location_check": a.get("location_check"), "secs": a.get("secs")}
    if au: st["audit"] = pick(au)
    st["audits"] = {"yemen": pick(au)} if au else {}
    for slug in NEW_COUNTRIES:   # every room's map audit (numbers only, never the texts)
        a2 = read_json(os.path.join(WORK, slug, "audit.json"), None)
        if a2: st["audits"][slug] = pick(a2)
    try:   # places unit: build state of the place lists + research-queue counts (numbers only, never names)
        sys.path.insert(0, os.path.join(SRC, "scripts")) if os.path.join(SRC, "scripts") not in sys.path else None
        import placeq
        gz = read_json(os.path.join(WORK, "gazetteer_status.json"), None) or {}
        oc = read_json(os.path.join(WORK, "ocha_status.json"), None) or {}
        st["places"] = {"yemen": {"osm": {k: gz.get(k) for k in ("state", "chunks_done", "chunks", "names", "at", "last_error")},
                                  "ocha": {k: oc.get(k) for k in ("state", "names", "at", "tried")},
                                  "queue": placeq.summary(os.path.join(WORK, "places_queue.json"))}}
        for slug in NEW_COUNTRIES:
            st["places"][slug] = {"queue": placeq.summary(os.path.join(WORK, slug, "places_queue.json"))}
    except Exception as ex: st["places"] = {"error": str(ex)[:80]}
    try:   # the watchdog's alerts of the last 48 h (the same texts it sends to Telegram, no token / chat id): the hourly checker reads them
        wl = read_json(os.path.join(WORK, "watchdog_log.json"), None) or []
        st["alerts"] = [{"at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(x["at"])), "text": x.get("text", "")} for x in wl if time.time() - x.get("at", 0) < 48 * 3600][-40:]
    except Exception: st["alerts"] = []
    try:   # the deploy gate: what is being checked, how long the last check took, the last rejection (commit ids and reasons only)
        if gate:
            gs = gate.load_state(WORK); ck = gs.get("checking") or {}; lr = gs.get("last_reject") or {}
            st["gate"] = {"checking": {"sha": ck.get("sha", "")[:7], "for_s": int(time.time() - ck.get("at", time.time()))} if ck else None,
                          "last_check": gs.get("last_check"), "last_reject": {"sha": lr.get("sha", "")[:7], "problems": (lr.get("problems") or [])[:2]} if lr else None}
    except Exception: pass
    p = os.path.join(WORK, "status.json")
    json.dump(st, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    publish("status.json")

def apply_ops():
    """One-shot operations from server/ops.json, run once per new seq."""
    o = read_json(os.path.join(SRC, "server", "ops.json"))
    if not isinstance(o, dict): return
    seq = o.get("seq", 0); seen = read_json(os.path.join(WORK, ".ops_seq"), {"seq": -1})
    if seq == seen.get("seq"): return
    log("ops seq", seq, o)
    for name in o.get("clear", []):
        fname = name if name.endswith(".json") else name + ".json"
        if os.path.isfile(os.path.join(WORK, fname)): blank(fname)
    json.dump({"seq": seq}, open(os.path.join(WORK, ".ops_seq"), "w"))
    if o.get("push_test"):
        try:
            import admin as _ad
            if o.get("push_room"):
                _ad._push_alert(o["push_room"], o.get("push_body") or "اختبار الإشعارات ✓", "optest" + str(seq))
                log("ops push_room ->", _ad.push_deliver(), "devices")
            else: log("ops push_test ->", _ad.push_test("ops"), "devices")
        except Exception as e: log("ops push_test failed:", repr(e)[:160])
    if o.get("restart"):
        log("ops restart"); os._exit(0)

WD = None
def _tg(text):
    try:
        import watchdog as _w
        if os.environ.get("TG_BOT_TOKEN") and os.environ.get("TG_CHAT_ID"): return _w.tg_send(text)
    except Exception: pass
    print("gate alert:", text.replace("\n", " | "), flush=True)

def _tg_btn(text, buttons):
    if not (os.environ.get("TG_BOT_TOKEN") and os.environ.get("TG_CHAT_ID")): raise RuntimeError("no telegram")
    if not takedown.send_buttons(text, buttons): raise RuntimeError("send failed")

_PULL_LK = threading.Lock()
def do_pull():
    with _PULL_LK:
        try: return _do_pull()
        except Exception as e: log("pull failed:", type(e).__name__, str(e)[:160]); return "فشل السحب: " + type(e).__name__

def _do_pull():
    """every update of main goes through the deploy gate (server/gate.py): checked in a clean copy first, deployed only if good"""
    global GIT_SHA
    if gate:
        msg = gate.pull(SRC, WORK, log=log, send=_tg, send_btn=_tg_btn, healthy=(lambda: not WD.problems()) if WD else None)
        if msg.startswith("فشل"): return msg
    else:
        r = subprocess.run(["git", "-C", SRC, "pull", "-q", "--ff-only"], capture_output=True, text=True, timeout=120)
        if r.returncode: log("git pull failed:", r.stderr.strip()[:200]); return "فشل السحب: " + r.stderr.strip()[:120]
        msg = "deployed"
    GIT_SHA = git_sha()
    sync_site(); apply_control(); apply_ops(); write_status()
    return ("تم السحب · الإصدار " + GIT_SHA) if msg in ("deployed", "لا جديد") else msg

def do_force(ref):
    with _PULL_LK: return _do_force(ref)

def _do_force(ref):
    """«انشر» from the owner's Telegram: deploy a commit the gate rejected for failing tests (never code that does not run)"""
    global GIT_SHA
    if not gate: return "بوابة النشر غير مفعّلة"
    ok, msg = gate.force(SRC, WORK, ref, log=log, healthy=(lambda: not WD.problems()) if WD else None)
    if not ok: return "⛔ " + msg
    GIT_SHA = git_sha(); sync_site(); apply_control(); apply_ops(); write_status()
    try: gate.announce(SRC, WORK, _tg)
    except Exception as e: log("force announce failed:", type(e).__name__)
    return "تم: الإصدار %s يعمل الآن على الموقع (وتراجع تلقائي إن سبّب عطلاً)" % GIT_SHA[:7]

def admin_apply():
    apply_control(); sync_site(); write_status()

def admin_clear(feed):
    if "." in feed and feed.split(".")[0] in NEW_COUNTRIES:   # <slug>.<feed>: blank that country's own file
        slug, f = feed.split(".", 1); fn = ((NEW_COUNTRIES[slug].get("files") or {}).get(f)) or (f + ".json")
        if f in ("breaking", "events") and os.path.isfile(os.path.join(WORK, slug, fn)):
            json.dump({"items": [], "cleared": True}, open(os.path.join(WORK, slug, fn), "w", encoding="utf-8"), ensure_ascii=False)
            dd = os.path.join(WWW, slug, "data"); os.makedirs(dd, exist_ok=True)
            shutil.copyfile(os.path.join(WORK, slug, fn), os.path.join(dd, fn)); log("blanked", slug + "/" + fn)
        return
    fn = {"news": "news.json", "breaking": "breaking.json", "events": "events.json"}.get(feed, feed + ".json")
    if os.path.isfile(os.path.join(WORK, fn)): blank(fn)

def admin_runnow(script):
    RUNNOW.add(script)  # "slug/script" for a country lane
    for ev in LANE_EV.values(): ev.set()

def updater():
    global GIT_SHA
    watch = lambda: [os.path.abspath(__file__)] + [os.path.join(os.path.dirname(os.path.abspath(__file__)), n) for n in ("admin.py", "webpush.py", "watchdog.py", "daily_report.py", "gate.py", "unmapped_report.py", "takedown.py", "pipeline.py")] + sorted(glob.glob(os.path.join(SRC, "countries", "*", "country.json")))   # a country's lanes are read at start: a change there needs a restart too
    me = digest(watch())
    while True:
        time.sleep(max(30, min(600, CONTROL.get("poll", POLL))))
        if do_pull().startswith("فشل"): write_status(); continue
        if digest(watch()) != me:
            log("runner or country registry updated, restarting"); os._exit(0)

if __name__ == "__main__":
    os.makedirs(WWW, exist_ok=True); os.chdir(WORK)
    GIT_SHA = git_sha()
    if admin:
        try:
            admin.start({"work": WORK, "www": WWW, "slugs": lambda: list(COUNTRIES) + [s for s in NEW_COUNTRIES if country_on(s)], "started": STARTED, "feeds": lambda: FEEDS,
                         "countries": lambda: NEW_COUNTRIES,
                         "scripts": lambda: {s: {"lane": n, "every": e, "feed": SCRIPT_FEED.get(s)} for n, its in LANES.items() for s, e, _ in its},
                         "base_control": base_control, "apply": admin_apply, "write_status": write_status,
                         "version": lambda: GIT_SHA, "logs": lambda: LOGS, "restart": lambda: os._exit(0), "revive": start_lane, "last_err": lambda: LAST_ERR,
                         "pull": do_pull, "runnow": admin_runnow, "clear": admin_clear,
                         "pipeline": lambda c, h=6: TRACER.summary(c, h) if TRACER else None,
                         "lanes": lambda: {"yemen": {n: [[s, e, to] for s, e, to in its] for n, its in LANES.items()}, **{sl: {n: [[a, int(b), int(d)] for a, b, d in its] for n, its in (c.get("lanes") or {}).items()} for sl, c in NEW_COUNTRIES.items()}},
                         "intervals": lambda: dict(CONTROL.get("intervals") or {}), "poll": lambda: CONTROL.get("poll", POLL)})
            log("admin API on 127.0.0.1:%s" % admin.PORT)
        except Exception as e: log("admin API failed to start:", e)
    apply_control(); apply_ops(); sync_site()
    for f in mtimes(): publish(os.path.basename(f))
    write_status()
    log("runner started; paused=%s poll=%s feeds=%s" % (CONTROL.get("paused"), CONTROL.get("poll"), CONTROL.get("feeds")))
    for n in LANES: start_lane(n)
    for slug, c in NEW_COUNTRIES.items():
        for n in c["lanes"]: start_lane(slug + "-" + n)
        log("country registered:", slug, "(on)" if country_on(slug) else "(off)")
    try:
        import watchdog as _wd
        WD = _wd.start({"lanes": lambda: list(LANES) + [slug + "-" + n for slug, c in NEW_COUNTRIES.items() for n in c["lanes"]],
                   "last_ok": lambda: LAST_OK, "started": time.time(), "feed_on": enabled, "countries": lambda: list(NEW_COUNTRIES),
                   "audit_every": lambda sl: next((iv for sc, iv, _ in ((NEW_COUNTRIES.get(sl) or {}).get("lanes") or {}).get("audit") or [] if sc == "audit_map.py"), 0),
                   "country_on": country_on, "country_feed_on": country_feed_on, "www": WWW, "work": WORK, "restart": lambda: os._exit(0), "revive": start_lane, "last_err": lambda: LAST_ERR,
                   "pages": lambda: ["index.html"] + [slug + "/index.html" for slug in list(COUNTRIES) + [s for s in NEW_COUNTRIES if country_on(s)]],
                   "data": lambda: [slug + "/data/breaking.json" for slug in list(COUNTRIES) + [s for s in NEW_COUNTRIES if country_on(s)]]})
        log("watchdog started (every 60 s)")
        if gate:
            threading.Thread(target=gate.probation, args=(SRC, WORK, WD.problems, lambda: os._exit(0)), kwargs={"log": log, "send": _tg}, daemon=True, name="gate").start()
            log("deploy gate on (probation %d min)" % gate.PROBATION_MIN)
            try: gate.announce(SRC, WORK, _tg)   # the deploy that restarted this runner: «✅ نزل تحديث جديد» to Telegram
            except Exception as _e: log("deploy announce failed:", type(_e).__name__)
        import daily_report as _dr
        _dr.start(WORK, lambda: list(NEW_COUNTRIES), _wd.tg_send if os.environ.get("TG_BOT_TOKEN") and os.environ.get("TG_CHAT_ID") else (lambda t: print("daily report:", t.replace("\n", " | "), flush=True)))
        log("daily quality report scheduled (06:05 Riyadh)")
        import unmapped_report as _um   # «أخبار لم تُضف على الخريطة»: every incident from an approved source that is not shown, to Telegram
        _um.start(SRC, WWW, WORK, lambda: list(COUNTRIES) + [s for s in NEW_COUNTRIES if country_on(s)], _wd.tg_send if os.environ.get("TG_BOT_TOKEN") and os.environ.get("TG_CHAT_ID") else (lambda t: print("unmapped report:", t.replace("\n", " | ")[:600], flush=True) or True), getattr(takedown, "send_buttons", None))
        log("unmapped-news report on (every %d min)" % (_um.EVERY // 60))
        takedown.DEPLOY_HOOK = do_force
        takedown.start(WORK, WWW, lambda: list(COUNTRIES) + [s for s in NEW_COUNTRIES if country_on(s)])   # /del <link> from the owner's Telegram chat
        log("instant takedown on (Telegram /del, dashboard)")
    except Exception as e: log("watchdog failed to start:", e)
    updater()
