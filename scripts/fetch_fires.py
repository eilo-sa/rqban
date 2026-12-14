#!/usr/bin/env python3
"""Thermal hotspots over Yemen from NASA FIRMS (VIIRS + MODIS, last 24h). Needs a free MAP_KEY
in the FIRMS_KEY secret (https://firms.modaps.eosdis.nasa.gov/api/map_key/). Writes fires.json."""
import csv, io, json, os, sys, urllib.request
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ksa import in_ksa
from datetime import datetime, timezone, timedelta
KEY = os.environ.get("FIRMS_KEY", "").strip()
OUT = "fires.json"
BOX = "41.5,11.8,54.8,19.2"  # west,south,east,north (Yemen incl. Socotra, Bab al-Mandab)
SRC = ["VIIRS_NOAA20_NRT", "VIIRS_NOAA21_NRT", "VIIRS_SNPP_NRT", "MODIS_NRT"]
if not KEY:
    print("FIRMS_KEY not set; skipping."); sys.exit(0)
pts, ok = [], 0
CONF = {"l": "low", "n": "nominal", "h": "high"}
def km(la1, lo1, la2, lo2):
    import math
    return math.hypot((la1 - la2) * 111.32, (lo1 - lo2) * 111.32 * math.cos(math.radians(la1)))
for s in SRC:
    u = f"https://firms.modaps.eosdis.nasa.gov/api/area/csv/{KEY}/{s}/{BOX}/2"
    try:
        txt = urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "rqban-feed/1.0"}), timeout=40).read().decode()
    except Exception as e:
        print("fail", s, e); continue
    if not txt.startswith("latitude"):
        print("bad response", s, txt[:120]); continue
    ok += 1
    rows = list(csv.DictReader(io.StringIO(txt)))
    print(s, "rows", len(rows), "conf", sorted({r.get("confidence", "") for r in rows})[:8])
    for r in rows:
        la, lo = round(float(r["latitude"]), 5), round(float(r["longitude"]), 5)   # keep FIRMS' full precision (about 1 m)
        if in_ksa(la, lo): continue   # never a point inside Saudi territory (ksa.py)
        conf = (r.get("confidence", "") or "").strip().lower()
        if conf in ("l", "low") or (conf.isdigit() and int(conf) < 30): continue
        a = r["acq_time"].zfill(4)
        t = r["acq_date"] + "T" + a[:2] + ":" + a[2:] + ":00Z"
        if datetime.now(timezone.utc) - datetime.fromisoformat(t.replace("Z", "+00:00")) > timedelta(hours=24): continue
        try: sc, tk = round(float(r.get("scan") or 0), 2), round(float(r.get("track") or 0), 2)   # real pixel size (km) at this position
        except ValueError: sc = tk = 0
        sat = s.split("_")[0] + ("" if s.startswith("MODIS") else "-" + s.split("_")[1])
        pts.append({"lat": la, "lon": lo, "frp": round(float(r.get("frp") or 0), 1), "t": t, "sat": sat, "dn": r.get("daynight", ""),
                    "sc": sc, "tk": tk, "cf": CONF.get(conf, conf), "ob": 1})
# one physical hotspot is often seen by several passes/sensors: merge observations that fall inside the same pixel
# (VIIRS 375 m beats MODIS 1 km; the latest, most precise observation represents the hotspot)
pts.sort(key=lambda p: p["t"], reverse=True); pts.sort(key=lambda p: p["sat"].startswith("MODIS"))   # VIIRS first, newest first
out = []
for p in pts:
    rad = max(.25, (p["sc"] or .4) * .6)
    hit = next((q for q in out if km(p["lat"], p["lon"], q["lat"], q["lon"]) < max(rad, (q["sc"] or .4) * .6)), None)
    if hit:
        hit["ob"] += 1
        if p["sat"].startswith("MODIS") == hit["sat"].startswith("MODIS"): hit["frp"] = max(hit["frp"], p["frp"])   # FRP is only comparable within one sensor family
        continue
    out.append(p)
pts = out
if not ok:
    print("all sources failed; keep old"); sys.exit(0)
pts.sort(key=lambda p: p["t"], reverse=True)
body = {"source": "NASA FIRMS", "n": len(pts), "pts": pts}
try: old = json.load(open(OUT)); old.pop("updated", None)
except Exception: old = None
if old == body: print("no change"); sys.exit(0)
json.dump({"updated": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), **body}, open(OUT, "w"), ensure_ascii=False, indent=1)
print("saved", len(pts))
