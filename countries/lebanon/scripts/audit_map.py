"""Continuous accuracy audit of the Lebanon map (free, no AI, no network). Writes audit.json (private) and feeds the findings ledger.
Checks every event of the last 24 h: inside Lebanon, place really named in the text, position equals what the current geocoder
gives for that text, icon type equals what the current rules give, honest uncertainty ring, duplicates, stale feeds."""
import json, os, sys, time
from datetime import datetime, timezone, timedelta
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from dedupe import same_story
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

try:
    import fetch_events as fe
except Exception as e:
    fe = None; bad("high", "audit", "could not load the geocoder: %s" % str(e)[:80])

HAVE_INDEX = os.path.isfile("geo_lb.tsv")
if not HAVE_INDEX: bad("low", "audit", "place index geo_lb.tsv missing: location checks skipped")
items = []
for e in load("events.json").get("items", []):
    try: t = datetime.strptime(e["t"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    except Exception: bad("high", "events", "bad timestamp", e.get("id", "?")); continue
    if t > now + timedelta(minutes=5): bad("high", "events", "future timestamp", e.get("id", "?")); continue
    if now - t <= timedelta(hours=24): items.append(e)

for e in items:
    ref = e.get("id", "?"); la, lo = e.get("lat"), e.get("lon")
    if e.get("ic"): bad("med" if e["ic"] == "gen" else "low", "icons", "الأيقونة لا يثبتها نص الخبر (%s): %s. %s" % (e.get("type"), e.get("ic_why"), "عُرض بعلامة محايدة" if e["ic"] == "gen" else "صُحّحت تلقائياً إلى " + e["ic"]), ref)
    if la is None or lo is None or not (33.0 <= la <= 34.7 and 35.05 <= lo <= 36.7):
        bad("high", "events", "coordinates outside Lebanon", ref); continue
    if not fe: continue
    t = e.get("title", "")
    try:
        why = fe.sanity(e)
        if why: bad("high", "events", "fails the live sanity rule: " + why, ref)
        k = fe.kind(t)
        if k and k != e.get("type") and e.get("type") not in ("road", "doc"): bad("med", "icons", "icon type %s differs from the current rules (%s)" % (e.get("type"), k), ref)
        if k is None and e.get("type") not in ("road",): bad("med", "icons", "the current rules no longer treat this text as an incident", ref)
        loc = fe.locate(t) if HAVE_INDEX else None    # without the full place index the comparison would only produce false alarms
        if loc and e.get("prec", 2) >= 1:
            d = km((la, lo), (loc["lat"], loc["lon"]))
            if d > 3: bad("med", "location", "pin is %.0f km from where the current geocoder puts «%s»" % (d, loc["place"]), ref)
            if loc.get("gov") and e.get("gov") and loc["gov"] != e["gov"] and d > 3: bad("med", "location", "governorate differs from the text's place", ref)
        elif HAVE_INDEX and not loc and e.get("prec", 2) >= 2: bad("low", "location", "the place can no longer be resolved from the text", ref)
        if e.get("prec", 2) <= 1 and not e.get("approx"): bad("med", "location", "area-level position shown as a precise pin (no uncertainty ring)", ref)
        if e.get("gv") != fe.GV: bad("low", "events", "geocoder version outdated, awaiting re-verification", ref)
    except Exception as ex:
        bad("med", "audit", "audit error: %s" % str(ex)[:60], ref)
# text vs pin, independent of the geocoder: a hand-verified landmark named in the text must be near the pin
try: LMK = [(n, la, lo) for n, la, lo, kd in json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "landmarks.json"), encoding="utf-8"))]
except Exception: LMK = []
for e in items:
    t = fe.norm(e.get("title", "")) if fe else e.get("title", "")
    for n, la, lo in sorted(LMK, key=lambda x: -len(x[0])):
        if (fe.norm(n) if fe else n) in t:
            d = km((e["lat"], e["lon"]), (la, lo))
            lim = ((e.get("approx") or 0) if e.get("place") == n else 0) + 3   # pinned on another place: its ring does not excuse the distance
            if d > lim and e.get("type") != "road": bad("high", "location", "text names «%s» but the pin is %.0f km from it" % (n, d), e.get("id", "?"))
            break
for i, a in enumerate(items):
    for b in items[i + 1:]:
        try: dup = (fe.same_incident(a, b) if fe else False) or (a.get("type") == b.get("type") and same_story(a.get("title", ""), b.get("title", ""), set()))
        except Exception: dup = False
        if dup: bad("med", "dupes", "two icons look like the same incident", "%s / %s" % (a.get("id"), b.get("id")))
fresh = {}
for f in ("breaking", "events", "net", "fires"):
    p = f + ".json"; fresh[f] = int((time.time() - os.path.getmtime(p)) / 60) if os.path.isfile(p) else None
if fresh.get("breaking") is not None and fresh["breaking"] > 180: bad("med", "feeds", "breaking.json has not changed for %d min" % fresh["breaking"])
sev = {"high": 0, "med": 0, "low": 0}
for i in issues: sev[i["sev"]] += 1
try: led = findings.update("lebanon", issues, checked=len(items), meta={e.get("id"): {"place": e.get("place"), "src": e.get("src")} for e in items})
except Exception as ex: led = {"error": str(ex)[:60]}
json.dump({"location_check": "full" if HAVE_INDEX else "partial: place index missing (landmark checks still run)", "updated": now.strftime("%Y-%m-%dT%H:%M:%SZ"), "checked": len(items), "ok": sev["high"] == 0, "counts": sev, "issues": issues[:200], "ledger": led, "feed_age_min": fresh},
          open("audit.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("audit", len(items), sev)
