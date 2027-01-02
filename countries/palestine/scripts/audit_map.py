"""Continuous accuracy audit of the occupied-Palestine map (free, no AI, no network). Writes audit.json (private) and feeds the findings ledger.
Checks every event of the last 24 h against the room's own rules: inside occupied Palestine's area, the place really named in the text and
equal to what sd_events.place gives for that text, the icon type equal to what the current rules give, the uncertainty ring
present, duplicates, stale feeds. Mirrors the Lebanon audit; nothing here touches another room."""
import json, os, re, sys, time
def _dup_h():
    try:
        m = re.search(r"^DUP_H = ([0-9.]+)", open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "fetch_events.py"), encoding="utf-8").read(), re.M)
        return float(m.group(1)) if m else 6
    except Exception: return 6
_DUP_H = _dup_h()
from datetime import datetime, timezone, timedelta
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [HERE, os.path.join(HERE, "..", "..", "..", "scripts")]
import findings

now = datetime.now(timezone.utc); issues = []
def bad(sev, area, msg, ref=""): issues.append({"sev": sev, "area": area, "msg": msg, "ref": ref})
def load(f):
    try: return json.load(open(f, encoding="utf-8"))
    except Exception: return {}
def km(a, b):
    from math import radians, sin, cos, asin, sqrt
    la1, lo1, la2, lo2 = map(radians, (a[0], a[1], b[0], b[1]))
    return 12742 * asin(sqrt(sin((la2 - la1) / 2) ** 2 + cos(la1) * cos(la2) * sin((lo2 - lo1) / 2) ** 2))

try: import ps_events as E
except Exception as e:
    E = None; bad("high", "audit", "could not load the Palestine rules: %s" % str(e)[:80])

items = []
for e in load("events.json").get("items", []):
    try: t = datetime.strptime(e["t"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    except Exception: bad("high", "events", "bad timestamp", e.get("id", "?")); continue
    if t > now + timedelta(minutes=5): bad("high", "events", "future timestamp", e.get("id", "?")); continue
    if now - t <= timedelta(hours=24): items.append(e)

for e in items:
    ref = e.get("id", "?"); la, lo = e.get("lat"), e.get("lon")
    if e.get("ic"): bad("med" if e["ic"] == "gen" else "low", "icons", "الأيقونة لا يثبتها نص الخبر (%s): %s. %s" % (e.get("type"), e.get("ic_why"), "عُرض بعلامة محايدة" if e["ic"] == "gen" else "صُحّحت تلقائياً إلى " + e["ic"]), ref)
    if la is None or lo is None or not (29.3 <= la <= 33.5 and 34.0 <= lo <= 36.0):
        bad("high", "events", "coordinates outside occupied Palestine's area", ref); continue
    if not E: continue
    t = e.get("title", "")
    try:
        k = E.kind(t)
        if k is None: bad("med", "icons", "the current rules no longer treat this text as an incident", ref)
        elif k != e.get("type"): bad("med", "icons", "icon type %s differs from the current rules (%s)" % (e.get("type"), k), ref)
        L = E.places(t, k); p = min(L, key=lambda q: km((la, lo), (q["lat"], q["lon"]))) if L else None   # a report listing several towns has a pin in each
        if not p: bad("med", "location", "the place can no longer be resolved from the text", ref)
        else:
            d = km((la, lo), (p["lat"], p["lon"]))
            if d > 3: bad("med", "location", "pin is %.0f km from where the current rules put «%s»" % (d, p["ar"]), ref)
        if not e.get("approx"): bad("med", "location", "position shown as a precise pin without an uncertainty ring", ref)
        if (E.OTHER.search(E.norm(t)) and not E.place(t) and not ((E.event(t) or {}).get("places"))): bad("high", "events", "text belongs to another room's arena", ref)   # 2 Jan 2027: a text listing several towns («صفارات في تل أبيب ونتانيا وهرتسليا… صواريخ من إيران») has no single place but is placed per town
    except Exception as ex:
        bad("med", "audit", "audit error: %s" % str(ex)[:60], ref)
for i, a in enumerate(items):
    for b in items[i + 1:]:
        try:
            dt = abs((datetime.strptime(a["t"], "%Y-%m-%dT%H:%M:%SZ") - datetime.strptime(b["t"], "%Y-%m-%dT%H:%M:%SZ")).total_seconds()) / 3600
            if a.get("type") == b.get("type") and a.get("place") == b.get("place") and dt < _DUP_H: bad("med", "dupes", "two icons look like the same incident", "%s / %s" % (a.get("id"), b.get("id")))
        except Exception: pass
fresh = {}
for f in ("breaking", "events"):
    p = f + ".json"; fresh[f] = int((time.time() - os.path.getmtime(p)) / 60) if os.path.isfile(p) else None
if fresh.get("breaking") is not None and fresh["breaking"] > 180: bad("med", "feeds", "breaking.json has not changed for %d min" % fresh["breaking"])
sev = {"high": 0, "med": 0, "low": 0}
for i in issues: sev[i["sev"]] += 1
try: led = findings.update("palestine", issues, checked=len(items), meta={e.get("id"): {"place": e.get("place"), "src": e.get("src")} for e in items})
except Exception as ex: led = {"error": str(ex)[:60]}
json.dump({"location_check": "full", "updated": now.strftime("%Y-%m-%dT%H:%M:%SZ"), "checked": len(items), "ok": sev["high"] == 0, "counts": sev, "issues": issues[:200], "ledger": led, "feed_age_min": fresh},
          open("audit.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("audit", len(items), sev)
