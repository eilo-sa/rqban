"""RQBAN feed runner: runs the fetch scripts on their own intervals and publishes
the results to the web root. Runs from /srv/rqban/work (JSON state lives there).

Control is GitOps: server/control.json and server/ops.json live in the repo and are
pulled every POLL seconds, so feeds can be toggled, data cleared and the service
restarted by committing to the repo — no shell access to the box needed."""
import os, sys, time, json, shutil, subprocess, threading, hashlib, glob

SRC = os.environ.get("RQ_SRC", "/opt/rqban")
WORK = os.environ.get("RQ_WORK", "/srv/rqban/work")
WWW = os.environ.get("RQ_WWW", "/srv/rqban/www")
SITE = ["index.html", "manifest.webmanifest", "icon-180.png", "icon-192.png", "icon-512.png"]
PRIVATE = {"usage.json"}
POLL = 120  # seconds between git pulls / control refreshes

# Each lane runs its scripts one after another, so scripts that share usage.json never overlap.
LANES = {
    "civil":    [("fetch_civil.py", 10, 40)],
    "breaking": [("fetch_breaking.py", 30, 60)],
    "news":     [("fetch_news.py", 120, 90), ("fetch_ticker.py", 120, 60), ("fetch_events.py", 60, 90)],
    "paid":     [("fetch_flights.py", 60, 120), ("fetch_airports.py", 300, 180), ("fetch_mst.py", 300, 120)],
    "misc":     [("fetch_ukmto.py", 300, 60), ("fetch_net.py", 300, 60), ("fetch_fires.py", 900, 120),
                 ("fetch_sats.py", 3600, 120), ("fetch_transits.py", 3600, 120), ("fetch_gibs.py", 3600, 120)],
}
# script -> control feed key
SCRIPT_FEED = {
    "fetch_civil.py": "civil", "fetch_breaking.py": "breaking", "fetch_news.py": "coalition",
    "fetch_ticker.py": "news", "fetch_events.py": "events", "fetch_flights.py": "flights",
    "fetch_airports.py": "airports", "fetch_mst.py": "ships", "fetch_ukmto.py": "ukmto",
    "fetch_net.py": "net", "fetch_fires.py": "fires", "fetch_sats.py": "sats",
    "fetch_transits.py": "transits", "fetch_gibs.py": "gibs",
}
# feeds whose output must be emptied while the feed is OFF, so nothing stale/unvetted is served
BLANK_WHEN_OFF = {"breaking": "breaking.json", "news": "news.json", "events": "events.json"}

lock = threading.Lock()
CONTROL = {"paused": False, "feeds": {}}

def log(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)

def publish(name):
    src = os.path.join(WORK, name)
    if name in PRIVATE or not os.path.isfile(src): return
    tmp = os.path.join(WWW, "." + name + ".tmp")
    with lock:
        shutil.copyfile(src, tmp); os.replace(tmp, os.path.join(WWW, name))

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

def run(script, timeout):
    feed = SCRIPT_FEED.get(script)
    if feed and not enabled(feed):
        if feed in BLANK_WHEN_OFF: blank(BLANK_WHEN_OFF[feed])
        return 0
    before = mtimes(); t = time.time()
    try:
        r = subprocess.run([sys.executable, os.path.join(SRC, "scripts", script)], cwd=WORK,
                           capture_output=True, text=True, timeout=timeout,
                           env=dict(os.environ, PYTHONPATH=os.path.join(SRC, "scripts"), PYTHONDONTWRITEBYTECODE="1"))
        out = (r.stdout + r.stderr).strip().splitlines()
        if r.returncode or out: log(script, "rc=%d" % r.returncode, (out[-1] if out else "")[:200])
    except subprocess.TimeoutExpired:
        log(script, "timeout")
    for f, m in mtimes().items():
        if before.get(f) != m: publish(os.path.basename(f))
    return time.time() - t

def lane(name, items):
    nxt = {s: 0 for s, _, _ in items}
    while True:
        now = time.time()
        for s, every, to in items:
            if now >= nxt[s]:
                run(s, to); nxt[s] = time.time() + every
        time.sleep(max(1, min(nxt.values()) - time.time()))

def digest(paths):
    h = hashlib.sha1()
    for p in paths:
        try: h.update(open(p, "rb").read())
        except OSError: pass
    return h.hexdigest()

def sync_site():
    for f in SITE:
        p = os.path.join(SRC, f)
        if os.path.isfile(p):
            tmp = os.path.join(WWW, "." + f + ".tmp"); shutil.copyfile(p, tmp); os.replace(tmp, os.path.join(WWW, f))

def apply_control():
    c = read_json(os.path.join(SRC, "server", "control.json"))
    if isinstance(c, dict):
        global CONTROL; CONTROL = {"paused": bool(c.get("paused")), "feeds": dict(c.get("feeds", {}))}
    # enforce blanking for any news-family feed that is currently off
    for feed, fname in BLANK_WHEN_OFF.items():
        if not enabled(feed): blank(fname)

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
    if o.get("restart"):
        log("ops restart"); os._exit(0)

def updater():
    me = digest([os.path.abspath(__file__)])
    while True:
        time.sleep(POLL)
        r = subprocess.run(["git", "-C", SRC, "pull", "-q", "--ff-only"], capture_output=True, text=True, timeout=120)
        if r.returncode: log("git pull failed:", r.stderr.strip()[:200]); continue
        sync_site(); apply_control(); apply_ops()
        if digest([os.path.abspath(__file__)]) != me:
            log("runner updated, restarting"); os._exit(0)

if __name__ == "__main__":
    os.makedirs(WWW, exist_ok=True); os.chdir(WORK)
    apply_control(); apply_ops(); sync_site()
    for f in mtimes(): publish(os.path.basename(f))
    log("runner started; paused=%s feeds=%s" % (CONTROL.get("paused"), CONTROL.get("feeds")))
    for n, items in LANES.items():
        threading.Thread(target=lane, args=(n, items), daemon=True, name=n).start()
    updater()
