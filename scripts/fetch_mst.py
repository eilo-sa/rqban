#!/usr/bin/env python3
"""Real ships near Yemen from MyShipTracking (terrestrial AIS, secret MST_API_KEY).
Zone call billed per vessel returned (X-Credit-Charged header); calls are spread over the month by
budget.py (MST_MONTHLY_CREDITS, default 2000 = trial key; MST_MIN_EVERY minutes, default 30).
Writes ships.json in the same format the page already reads."""
import json, os, sys, time, urllib.request, urllib.parse, urllib.error
from datetime import datetime, timezone
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from budget import allow, spend
OUT, KEEP = "ships.json", 3 * 3600
KEY = os.environ.get("MST_API_KEY", "").strip()
if not KEY: sys.exit(0)
ok, info = allow("mst", int(os.environ.get("MST_MONTHLY_CREDITS") or 2000), float(os.environ.get("MST_MIN_EVERY") or 30), 150)
print("mst:", info)
if not ok and os.environ.get("GITHUB_EVENT_NAME") != "workflow_dispatch": sys.exit(0)
ZONE = {"minlat": 11.0, "maxlat": 20.0, "minlon": 41.0, "maxlon": 54.5}
RESP = os.environ.get("MST_RESPONSE") or "simple"
u = "https://api.myshiptracking.com/api/v2/vessel/zone?" + urllib.parse.urlencode({**ZONE, "response": RESP, "minutesBack": 120})
try:
    r = urllib.request.urlopen(urllib.request.Request(u, headers={"x-api-key": KEY, "Accept": "application/json", "User-Agent": "rqban-feed/1.0"}), timeout=40)
    body = json.load(r); charged = int(r.headers.get("X-Credit-Charged") or 0)
except urllib.error.HTTPError as e:
    print("mst error", e.code, e.read()[:300]); sys.exit(0)
if body.get("status") != "success":
    print("mst error", body.get("code"), body.get("message")); sys.exit(0)
data = body.get("data") or []
spend("mst", charged or len(data) * (3 if RESP == "extended" else 1))
from collections import Counter
print("vessels", len(data), "credits", charged, "vtype", Counter(d.get("vtype") for d in data).most_common(12))
def kind(d):
    at, txt = d.get("ais_type") or 0, (d.get("vessel_type") or "").lower()
    if at:
        return "tanker" if 80 <= at <= 89 else "cargo" if 70 <= at <= 79 else "war" if at in (35, 55) else "pax" if 60 <= at <= 69 else "fish" if at == 30 else "other"
    for k, w in (("tanker", "tanker"), ("container", "container"), ("cargo", "cargo"), ("war", "military"), ("pax", "passenger"), ("fish", "fishing")):
        if w in txt: return k
    return {4: "pax", 6: "pax", 7: "cargo", 8: "tanker", 2: "fish", 3: "other"}.get(d.get("vtype"), "other")
def ts(s):
    try: return int(datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp())
    except Exception: return int(time.time())
try: old = {s["mmsi"]: s for s in json.load(open(OUT)).get("ships", [])}
except Exception: old = {}
now = time.time()
S = {k: v for k, v in old.items() if now - v.get("ts", 0) < KEEP}
for d in data:
    if d.get("lat") is None or not d.get("mmsi"): continue
    cog = d.get("course"); cog = 0 if cog is None or cog >= 360 else cog
    S[d["mmsi"]] = {"mmsi": d["mmsi"], "name": (d.get("vessel_name") or "").strip(), "imo": d.get("imo"), "k": kind(d),
                    "lat": round(d["lat"], 4), "lon": round(d["lng"], 4), "kt": round(d.get("speed") or 0, 1), "cog": round(cog),
                    "nav": d.get("nav_status"), "ts": ts(d.get("received") or ""), "to": (d.get("destination") or "").strip(),
                    "flag": d.get("flag") or "", "vt": d.get("vtype")}
ships = sorted(S.values(), key=lambda s: -s["ts"])
json.dump({"updated": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "source": "MyShipTracking", "n": len(ships), "ships": ships},
          open(OUT, "w"), ensure_ascii=False, indent=1)
print("saved", len(ships))
