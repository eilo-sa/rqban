#!/usr/bin/env python3
"""Continuous accuracy audit of everything the map shows. Runs on the server every few minutes (no AI, no cost),
re-verifies the published data against the current rules and writes audit.json (private) + a one-line verdict
that status.json carries. Checks:
  events  - position inside the governorate the text names, right side of the front line, honest 'approx' flag,
            not drifted from what the current geocoder would give, inside Yemen's region, not stale, no duplicate pins
  civil   - delivery delay of early warnings (seen_at - created_at), future timestamps, ordering
  feeds   - freshness of each live feed against its expected interval
  points  - ships / flights / fires / satellites / UKMTO coordinates inside valid ranges
  safety  - no hostile-framed text in anything shown
Exit code is always 0 (an audit must never break the runner); problems are reported, not hidden."""
import json, os, sys, re, time
from datetime import datetime, timezone
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
OUT = "audit.json"
import findings
now = time.time()
SECS = {}   # how long each part took (status.json shows it: a slow audit is visible before it times out)
issues = []
def bad(sev, area, msg, ref=""):
    issues.append({"sev": sev, "area": area, "msg": msg, "ref": ref})
def load(f):
    try: return json.load(open(f, encoding="utf-8"))
    except Exception: return None
def ts(s):
    try: return datetime.fromisoformat(str(s).replace("Z", "+00:00")).timestamp()
    except Exception: return None
IN_REGION = lambda la, lo: 8 <= la <= 20 and 38 <= lo <= 57

try:
    import fetch_events as fe
    from fetch_ticker import BAN
    fe.nominatim_refine = fe.google_refine = fe.feature_refine = lambda *a, **k: None   # the audit never spends quota or touches the network
except Exception as e:
    fe = None; BAN = None; bad("high", "audit", "could not load the geocoder: %s" % str(e)[:80])

SECS["load"] = round(time.time() - now, 1)
# ---- events
HAVE_INDEX = os.path.isfile("geo_ye.tsv") and os.path.isfile("geo_index.cache")   # without the OSM index the geocoder re-check would only raise false alarms
if not HAVE_INDEX: bad("low", "audit", "place index geo_ye.tsv missing: position re-checks skipped")
ev = (load("events.json") or {}).get("items", [])
seen_pos = {}
GEO_TODO = []
for e in ev:
    ref = e.get("id", "?")
    if e.get("ic"): bad("med" if e["ic"] == "gen" else "low", "icons", "الأيقونة لا يثبتها نص الخبر (%s): %s. %s" % (e.get("type"), e.get("ic_why"), "عُرض بعلامة محايدة" if e["ic"] == "gen" else "صُحّحت تلقائياً إلى " + e["ic"]), ref)
    la, lo = e.get("lat"), e.get("lon")
    if not isinstance(la, (int, float)) or not isinstance(lo, (int, float)) or not IN_REGION(la, lo):
        bad("high", "events", "coordinates outside Yemen's region", ref); continue
    t = ts(e.get("t"))
    if t is None or t > now + 300: bad("high", "events", "bad or future timestamp", ref)
    elif now - t > 80 * 3600: bad("low", "events", "older than the 72h retention", ref)
    if BAN and BAN.search(e.get("title", "")): bad("high", "safety", "hostile-framed text is shown", ref)
    k = (round(la, 3), round(lo, 3))
    if k in seen_pos and seen_pos[k] != e.get("place"): bad("low", "events", "two different places pinned at the same spot", ref)
    seen_pos[k] = e.get("place")
    if fe and HAVE_INDEX: GEO_TODO.append(e)

def _geo_issues(e):
    """the geocoder re-check of one event (the costly part of the audit: the full place index). -> [(sev, area, msg)]"""
    _o = []; la, lo = e["lat"], e["lon"]; lv = 9
    try:
        kind = fe.kind(e["title"]); p = fe.resolve(re.sub(r"\s+", " ", e["title"]), kind)[0] if kind else None
    except Exception as ex:
        p = None; _o.append(("med", "events", "geocoder error: %s" % str(ex)[:60]))
    if p:
        n, pla, plo, lv, role, side, govs = p
        gv = [g for g in govs if g in fe._GOV]
        if gv and not fe.near_govs(la, lo, gv): _o.append(("high", "events", "pin is outside the governorate the text names (%s)" % "/".join(gv)))
        if side and fe.side_at(lo, la) != side: _o.append(("med", "events", "pin is on the wrong side of the front line (%s)" % side))
        nl, ng = fe.finalize(e["id"], p)
        if abs(nl - la) > .06 or abs(ng - lo) > .06: _o.append(("med", "events", "stored position differs from what the current geocoder gives (%.2f, %.2f)" % (nl, ng)))
        if lv <= 1 and e.get("type") != "sea" and not e.get("approx") and fe.uncertainty(e["title"], p): _o.append(("med", "events", "area-level position shown as a precise pin (missing approx ring)"))
    if fe.MOUNT.search(e["title"]) and e.get("type") in ("air", "clash", "drone"):
        h = fe.alt_at(la, lo)
        if h is not None and h < 600 and lv <= 1: _o.append(("med", "events", "text names a mountain but the pin is on low ground (%d m)" % h))

    if e.get("approx") and fe.FEAT.search(e["title"]): _o.append(("low", "unresolved", "named place not found on any map: " + fe.FEAT.search(e["title"]).group()))
    if e.get("gv") != fe.GV: _o.append(("low", "events", "geocoder version outdated, awaiting re-verification"))
    return _o

# 19 Dec: on the server the full re-check of every event every minute grew past the lane's 120 s once more rooms shared the CPU,
# and the audit stopped for hours. The result of an event's re-check only changes when the event, the geocoder version or the place
# index changes, so it is cached (audit_geo.cache, private) and only new / changed events are re-checked, within a time budget;
# what does not fit is checked on the next run.
import hashlib
# Root fix (owner, 24 Dec: «العلاج التلقائي متعطل»): the audit must ALWAYS finish inside its time limit (base 120 s), however busy the
# server is. Each costly part has its own share of RUN_BUDGET; what is left over is resumable (its cache keeps what is done, the next
# run - one minute later - continues). A run that cannot finish is never killed half-way, so the watchdog never sees a stalled audit.
_T0 = now; RUN_BUDGET = float(os.environ.get("RQ_AUDIT_RUN", "60"))   # + the 30-min video check (~25 s) stays well under the base 120 s
GEO_BUDGET = min(float(os.environ.get("RQ_AUDIT_BUDGET", "35")), RUN_BUDGET * .45)
DUP_DEADLINE = _T0 + RUN_BUDGET * .85
os.environ["RQ_OFFLINE"] = "1"   # the audit never waits on the network inside the geocoder
# A hard clock inside the script: whatever is slow (one event, a busy CPU), the costly parts are interrupted at HARD_STOP and the
# report is still written. The runner's own kill (120-360 s) is never reached, so the audit can never stall the watchdog again.
import signal
class _OutOfTime(Exception): pass
OUT_OF_TIME = [False]; ZONE = [False]   # the interrupt is raised only inside the costly loops (ZONE); elsewhere it just sets the flag
def _alarm(*_):
    OUT_OF_TIME[0] = True
    if ZONE[0]: ZONE[0] = False; raise _OutOfTime()
HARD_STOP = RUN_BUDGET + 15
try: signal.signal(signal.SIGALRM, _alarm); signal.setitimer(signal.ITIMER_REAL, max(1.0, HARD_STOP - (time.time() - _T0)))
except Exception: pass   # not in the main thread: the per-part budgets still apply
def _disarm():
    try: signal.setitimer(signal.ITIMER_REAL, 0)
    except Exception: pass
try: _GC = json.load(open("audit_geo.cache", encoding="utf-8"))
except Exception: _GC = {}
def _stamp():
    try: return str(int(os.path.getmtime("geo_index.cache")))
    except OSError: return "-"
def _gkey(e): return hashlib.sha1(("%s|%s|%s|%s|%s|%s|%s" % (e.get("id"), e.get("title"), e.get("lat"), e.get("lon"), e.get("approx"), getattr(fe, "GV", ""), _stamp())).encode()).hexdigest()[:16]
GEO_LEFT = 0; _NGC = {}
def _geo_save():
    try: json.dump({**_GC, **_NGC} if len(_GC) < 400 else _NGC, open("audit_geo.cache.tmp", "w", encoding="utf-8"), ensure_ascii=False); os.replace("audit_geo.cache.tmp", "audit_geo.cache")
    except Exception: pass
# an event whose re-check was still running when the previous run was killed is a poison pill: it would be retried forever and
# stop every run. It is recorded once (a finding to look at) and never retried until the event or the geocoder changes.
_INF = "audit_geo.inflight"
try: _POISON = open(_INF).read().strip()
except OSError: _POISON = ""
try:
    ZONE[0] = True
    for e in GEO_TODO:
        k = _gkey(e)
        if k in _GC: res = _GC[k]
        elif k == _POISON: res = [["med", "audit", "location re-check of this event could not finish in time (skipped until it changes)"]]; _geo_save()
        elif time.time() - _T0 > GEO_BUDGET or OUT_OF_TIME[0]: GEO_LEFT += 1; continue   # left for the next run (resumable)
        else:
            try: open(_INF, "w").write(k)
            except OSError: pass
            try: res = [list(x) for x in _geo_issues(e)]
            except _OutOfTime: raise
            except Exception as ex: res = [["med", "events", "geocoder error: %s" % str(ex)[:60]]]
        _NGC[k] = res; _GC[k] = res
        try: os.remove(_INF)
        except OSError: pass
        for sv, area, msg in res: bad(sv, area, msg, e.get("id", "?"))
except _OutOfTime:
    GEO_LEFT = max(GEO_LEFT, 1)   # the marker stays: an event starts before GEO_BUDGET, so it had over a minute alone -> skipped next run
ZONE[0] = False
_live = {_gkey(e) for e in GEO_TODO}
_NGC = {k: v for k, v in _GC.items() if k in _live}
try: json.dump(_NGC, open("audit_geo.cache.tmp", "w", encoding="utf-8"), ensure_ascii=False); os.replace("audit_geo.cache.tmp", "audit_geo.cache")
except Exception: pass
SECS["geo"] = round(time.time() - now, 1)

# ---- text vs pin, INDEPENDENT of the geocoder (it must not just agree with its own mistakes):
#  (1) the bearing the text gives ('شرق مدينة تعز', 'غربي مأرب') must match the pin's bearing from that city/governorate
#  (2) a pin labelled with a named gazetteer place must sit near that place (within its uncertainty ring + 3 km)
def _ind_checks(e):
    out = []
    if not fe: return out
    import math
    t = e.get("title", ""); la, lo = e["lat"], e["lon"]; ring = e.get("approx") or 0
    refs = {}
    for rx, n, gla, glo, lv in fe.G:
        if lv == 1: refs[n] = (gla, glo)
    for m in re.finditer(r"((?:(?:و)?(?:شمال|جنوب|شرق|غرب)\w*\s*){1,3})(?:ال)?(مدينة\s+)?(?:ال)?(?:محافظة\s+)?([\u0621-\u064A]+)", t):
        name = m.group(3); city = bool(m.group(2))
        if name == "تعز" and city: ref = fe.TAIZ_CITY
        elif name in refs and not city: ref = refs[name]
        else: continue
        dy = dx = 0
        for nm, rx in fe.DIRS:
            if rx.search(m.group(1)): dy += fe.DIRV[nm][0]; dx += fe.DIRV[nm][1]
        if not (dy or dx): continue
        py, px = (la - ref[0]) * 111, (lo - ref[1]) * 111 * math.cos(math.radians(la))
        dist = (py * py + px * px) ** .5
        if dist < 1.5: out.append(("med", "location", "text says %s of %s%s but the pin is on its centre" % (m.group(1).strip(), "the city of " if city else "", name)))
        elif (py * dy + px * dx) / (dist * (dy * dy + dx * dx) ** .5) < 0.2: out.append(("high", "location", "text says %s of %s%s but the pin is on the other side (%.0f km)" % (m.group(1).strip(), "the city of " if city else "", name, dist)))
    for rx, n, gla, glo, lv in fe.G:
        if lv == 2 and n == e.get("place"):
            d = fe.km_between(la, lo, gla, glo)
            moved = fe.hou_struck(t, e.get("type")) and fe.side_at(lo, la) == "hou"   # pushed onto Houthi ground by the basic rule: up to ~8 km is expected
            if d > ring + (8 if moved else 3) and not fe.CITY_DIR.search(t): out.append(("high", "location", "pin is %.0f km from the named place «%s»" % (d, n)))
            break
    # (4) homonym: the pinned name also exists far away and the text names no governorate that tells them apart
    if " · " in (e.get("place") or "") and HAVE_INDEX:
        base = re.sub(r"^ال", "", fe.norm(e["place"].split(" · ")[0]).strip())
        rows = fe.geo_index().get(base, [])
        far = [r for r in rows if fe.km_between(la, lo, r[1], r[2]) > 15]
        if far and not any(g in t for g in fe.GOVN) and not any(r[5] == "curated" for r in rows):
            out.append(("low", "location", "«%s» also exists in %s and the text names no governorate" % (e["place"].split(" · ")[0], "، ".join(sorted({r[3] for r in far})[:3]))))
    # (3) the basic rule: strikes ON Houthi positions are never drawn on government-held ground
    if fe.hou_struck(t, e.get("type")) and fe.side_at(lo, la) != "hou": out.append(("high", "location", "strike on Houthi positions is pinned on government-held ground"))
    return out
try:
    ZONE[0] = True
    for e in ev:
        if OUT_OF_TIME[0]: break
        if not isinstance(e.get("lat"), (int, float)) or (ts(e.get("t")) or 0) < now - 24 * 3600: continue
        try:
            for sv, area, msg in _ind_checks(e): bad(sv, area, msg, e.get("id", "?"))
        except _OutOfTime: raise
        except Exception as ex: bad("low", "audit", "independent check error: %s" % str(ex)[:60], e.get("id", "?"))
except _OutOfTime: pass
ZONE[0] = False

SECS["text_vs_pin"] = round(time.time() - now, 1)
# ---- the same incident must not appear twice
# (every pair of events, ~1,100 comparisons a run: the answer for a pair only changes with the two events or the rules, so it is
#  cached like the geocoder re-check; only pairs with a new or changed event are compared)
def _ver():
    """the dupes answers only change with the comparison code itself: hash its source (a file's mtime changed on every git pull,
    which threw away the whole cache and cost ~100 s a run)"""
    try:
        import inspect
        src = [inspect.getsource(getattr(fe, n)) for n in ("same_incident", "similarity", "_story", "_same_facility", "landmark_phrase", "_nums", "km_between") if hasattr(fe, n)]
        d = sys.modules.get("dedupe")
        if d is not None and getattr(d, "__file__", None): src.append(open(d.__file__, encoding="utf-8").read())
        return "%s|%s" % (getattr(fe, "GV", ""), hashlib.sha1("\n".join(src).encode()).hexdigest()[:12])
    except Exception: return "-"
try: _DC = json.load(open("audit_dupes.cache", encoding="utf-8"))
except Exception: _DC = {}
if _DC.get("v") != _ver(): _DC = {"v": _ver()}
_NDC = {"v": _DC["v"]}
def _ek(e): return hashlib.sha1(("%s|%s|%s|%s|%s|%s|%s|%s" % (e.get("id"), e.get("t"), e.get("type"), e.get("place"), e.get("lat"), e.get("lon"), e.get("approx"), e.get("title"))).encode()).hexdigest()[:10]
DUP_LEFT = 0
if fe and OUT_OF_TIME[0]: DUP_LEFT = 1; fe_dup = False
else: fe_dup = bool(fe)
if fe_dup:
    _EK = [_ek(e) for e in ev]; _ET = [ts(e.get("t")) for e in ev]
    for i, x in enumerate(ev):
        for j in range(i + 1, len(ev)):
            y = ev[j]
            if x.get("lat") is None or y.get("lat") is None: continue
            # same_incident never matches two reports more than 24 h apart (its widest rule is 24 h): no need to ask it
            if _ET[i] is not None and _ET[j] is not None and abs(_ET[i] - _ET[j]) > 24 * 3600 + 60: continue
            k = _EK[i] + _EK[j]
            if k in _DC: r = _DC[k]
            elif time.time() > DUP_DEADLINE or OUT_OF_TIME[0]: DUP_LEFT += 1; continue   # compared in the next run (not cached = not forgotten)
            else:
                try: ZONE[0] = True; r = bool(fe.same_incident(x, y)); ZONE[0] = False
                except _OutOfTime: DUP_LEFT += 1; continue
                except Exception: ZONE[0] = False; r = False
            _NDC[k] = r
            if r: bad("med", "dupes", "two icons look like the same incident", "%s / %s" % (x.get("id"), y.get("id")))
    try: json.dump(_NDC, open("audit_dupes.cache", "w", encoding="utf-8"))
    except Exception: pass

ZONE[0] = False; _disarm()
SECS["dupes"] = round(time.time() - now, 1)
# ---- hostile framing in every text feed, not only the map
if BAN:
    for f in ("news", "breaking", "ticker"):
        d = load(f + ".json")
        its = d.get("items", []) if isinstance(d, dict) else (d if isinstance(d, list) else [])
        for x in its:
            t = (x.get("title") or x.get("text") or "") if isinstance(x, dict) else str(x)
            if BAN.search(t): bad("high", "safety", "hostile-framed text in %s.json" % f, str(x.get("id", ""))[:40] if isinstance(x, dict) else "")

SECS["text_feeds"] = round(time.time() - now, 1)
# ---- civil defence
civ = (load("civil.json") or {}).get("items", [])
delays = []
for x in civ:
    c, s = ts(x.get("created_at")), ts(x.get("seen_at"))
    if c and c > now + 120: bad("high", "civil", "message time is in the future", x.get("id"))
    if c and s and c <= s <= c + 6 * 3600: delays.append(s - c)   # older backfilled records have no real arrival time
if delays and max(delays[:10]) > 180: bad("med", "civil", "an early-warning message reached the server %d s after it was posted" % max(delays[:10]))
ids = [int(x["id"]) for x in civ if str(x.get("id", "")).isdigit()]
if ids != sorted(ids, reverse=True): bad("low", "civil", "messages are not newest-first")

SECS["civil"] = round(time.time() - now, 1)
# ---- feed freshness (age of file vs how often it should change). Only flagged when the feed is on.
EXPECT = {"civil": 600, "events": 1800, "news": 3600, "breaking": 1800, "flights": 900, "net": 1800, "ukmto": 1800}
ctl = load("../server/control.json") or {}
for f, mx in EXPECT.items():
    if not os.path.isfile(f + ".json"): continue
    age = now - os.path.getmtime(f + ".json")
    d = load(f + ".json") or {}
    up = ts(d.get("updated")) if isinstance(d, dict) else None
    age = min(age, now - up) if up else age
    if age > mx * 4 and age > 1800: bad("low", "feeds", "%s.json has not changed for %d min (an unchanged feed is normal if nothing new happened)" % (f, age // 60))

SECS["freshness"] = round(time.time() - now, 1)
# ---- flights: complete list and fresh positions (a truncated list makes aircraft appear / vanish between refreshes)
_fl = load("flights.json") or {}
_db = _fl.get("dbg") or {}
if _db.get("truncated"): bad("med", "flights", "the provider returned only its default 20 aircraft (limit rejected): the list is incomplete, aircraft will flicker")
if _db.get("max_pos_age_s", 0) > 600: bad("low", "flights", "oldest aircraft position is %d min old" % (_db["max_pos_age_s"] // 60))
if _fl.get("ac") and _db and _db.get("with_ts", 1) == 0: bad("low", "flights", "aircraft positions carry no timestamp, so movement cannot be synchronised")

# ---- point feeds
def pts(f, keys):
    d = load(f + ".json") or {}
    for k in keys:
        if isinstance(d.get(k), list): return d[k]
    return []
for f, keys in (("flights", ("ac",)), ("fires", ("pts",)), ("ukmto", ("items",)), ("ships", ("items", "ships"))):
    for i, p in enumerate(pts(f, keys)):
        la = p.get("lat", p.get("la")) if isinstance(p, dict) else (p[0] if isinstance(p, (list, tuple)) and len(p) > 1 else None)
        lo = p.get("lon", p.get("lo", p.get("lng"))) if isinstance(p, dict) else (p[1] if isinstance(p, (list, tuple)) and len(p) > 1 else None)
        if la is None or lo is None: continue
        if not isinstance(la, (int, float)) or not isinstance(lo, (int, float)) or not (-90 <= la <= 90 and -180 <= lo <= 180): bad("high", f, "invalid coordinates", str(i))

# ---- coalition show: every video must be served, complete and phone-friendly (checked every 30 min, over the public URL like a visitor)
def _show_audit():
    import urllib.request
    stamp = ".show_audit_t"
    try:
        if now - float(open(stamp).read()) < 1800: return (load("show_audit.json") or {}).get("issues") or []
    except Exception: pass
    out = []
    def get(u, rng=None, head=False):
        rq = urllib.request.Request(u, method="HEAD" if head else "GET", headers={"User-Agent": "rqban-audit", **({"Range": rng} if rng else {})})
        return urllib.request.urlopen(rq, timeout=10)
    def one(slug, it):   # one video, all its checks (run in parallel: on the server the sequential walk took ~100 s every 30 min)
        res = []
        u = "https://rqban.app/%s/%s" % (slug, it["video"]); ref = "%s/%s" % (slug, it.get("id", "?"))
        try:
            h = get(u, head=True); size = int(h.headers.get("Content-Length") or 0)
            if "video" not in (h.headers.get("Content-Type") or ""): res.append(("high", "الفيديو لا يُخدَّم كنوع فيديو", ref))
            if h.headers.get("Accept-Ranges") != "bytes": res.append(("med", "الخادم لا يدعم التقديم الجزئي (يتعثر آيفون)", ref))
            if size < 20000: res.append(("high", "ملف الفيديو صغير جدًا أو ناقص", ref))
            head = get(u, rng="bytes=0-262143").read()
            if b"ftyp" not in head[:64]: res.append(("high", "الملف ليس MP4 صالحًا", ref))
            elif b"moov" not in head: res.append(("med", "بيانات الفيديو في آخر الملف (بطء البدء على الجوال)", ref))
            if b"hvc1" in head or b"hev1" in head: res.append(("med", "ترميز HEVC قد لا يعمل على كل الأجهزة", ref))
        except Exception as e: res.append(("high", "الفيديو غير متاح: " + type(e).__name__, ref))
        return res
    jobs = []
    for slug in ("yemen", "lebanon"):
        base = "https://rqban.app/%s/show/" % slug
        try: d = json.load(get(base + "show.json"))
        except Exception: continue            # a country without a show is fine
        jobs += [(slug, it) for it in d.get("items") or [] if it.get("enabled", True) and it.get("video")]
    if jobs:
        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(max_workers=min(8, len(jobs))) as ex:
            for res in ex.map(lambda j: one(*j), jobs): out += res
    json.dump({"updated": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "issues": out}, open("show_audit.json", "w", encoding="utf-8"), ensure_ascii=False)
    try: open(stamp, "w").write(str(now))
    except Exception: pass
    return out
SECS["before_show"] = round(time.time() - now, 1)
try:
    for sv, msg, ref in _show_audit(): bad(sv, "show", msg, ref)
except Exception as e: bad("low", "show", "تعذر تدقيق العرض: " + type(e).__name__)

sev = {"high": 0, "med": 0, "low": 0}
for i in issues: sev[i["sev"]] += 1
SECS["total"] = round(time.time() - now, 1)
rep = {"secs": SECS, "out_of_time": OUT_OF_TIME[0], "dupes_check": "full" if not DUP_LEFT else "partial: %d pairs left for the next run (time budget)" % DUP_LEFT, "location_check": ("full" if not GEO_LEFT else "partial: %d events left for the next run (time budget)" % GEO_LEFT) if HAVE_INDEX else "partial: place index missing (text-vs-pin and side checks still run)", "updated": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "ok": sev["high"] == 0, "counts": sev, "checked": {"events": len(ev), "civil": len(civ)}, "history": (load(OUT) or {}).get("history", [])[-287:] + [[int(now), sev["high"], sev["med"], sev["low"]]], "issues": issues[:200]}
_recent = {e.get("id") for e in ev if (ts(e.get("t")) or 0) > now - 24 * 3600}   # the map shows 24 h: older events are not the ledger's business
try: rep["ledger"] = findings.update("yemen", [i for i in issues if not (i["area"] in ("events", "unresolved", "safety", "dupes") and i["ref"] and not any(r in _recent for r in str(i["ref"]).split(" / ")))], checked=len(_recent), meta={e.get("id"): {"place": e.get("place"), "src": e.get("src")} for e in ev})
except Exception as _e: rep["ledger"] = {"error": str(_e)[:60]}
json.dump(rep, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("audit:", "OK" if rep["ok"] else "PROBLEMS", sev, "events=%d" % len(ev))
