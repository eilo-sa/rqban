"""RQBAN feed runner: runs the fetch scripts on their own intervals and publishes
the results to the web root. Runs from /srv/rqban/work (JSON state lives there)."""
import os, sys, time, shutil, subprocess, threading, hashlib, glob

SRC = os.environ.get("RQ_SRC", "/opt/rqban")
WORK = os.environ.get("RQ_WORK", "/srv/rqban/work")
WWW = os.environ.get("RQ_WWW", "/srv/rqban/www")
SITE = ["index.html", "manifest.webmanifest", "icon-180.png", "icon-192.png", "icon-512.png"]
PRIVATE = {"usage.json"}

# Each lane runs its scripts one after another, so scripts that share usage.json never overlap.
LANES = {
    "civil":    [("fetch_civil.py", 10, 40)],
    "breaking": [("fetch_breaking.py", 30, 60)],
    "news":     [("fetch_news.py", 120, 90), ("fetch_ticker.py", 120, 60), ("fetch_events.py", 60, 90)],
    "paid":     [("fetch_flights.py", 60, 120), ("fetch_airports.py", 300, 180), ("fetch_mst.py", 300, 120)],
    "misc":     [("fetch_ukmto.py", 300, 60), ("fetch_net.py", 300, 60), ("fetch_fires.py", 900, 120),
                 ("fetch_sats.py", 3600, 120), ("fetch_transits.py", 3600, 120), ("fetch_gibs.py", 3600, 120)],
}
lock = threading.Lock()

def log(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)

def publish(name):
    src = os.path.join(WORK, name)
    if name in PRIVATE or not os.path.isfile(src): return
    tmp = os.path.join(WWW, "." + name + ".tmp")
    with lock:
        shutil.copyfile(src, tmp); os.replace(tmp, os.path.join(WWW, name))

def mtimes():
    return {f: os.path.getmtime(f) for f in glob.glob(os.path.join(WORK, "*.json"))}

def run(script, timeout):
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

def updater():
    me = digest([os.path.abspath(__file__)])
    while True:
        time.sleep(300)
        r = subprocess.run(["git", "-C", SRC, "pull", "-q", "--ff-only"], capture_output=True, text=True, timeout=120)
        if r.returncode: log("git pull failed:", r.stderr.strip()[:200]); continue
        sync_site()
        if digest([os.path.abspath(__file__)]) != me:
            log("runner updated, restarting"); os._exit(0)

if __name__ == "__main__":
    os.makedirs(WWW, exist_ok=True); os.chdir(WORK)
    sync_site()
    for f in mtimes(): publish(os.path.basename(f))
    log("runner started")
    for n, items in LANES.items():
        threading.Thread(target=lane, args=(n, items), daemon=True, name=n).start()
    updater()
