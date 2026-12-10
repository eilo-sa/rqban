#!/usr/bin/env python3
"""Thermal hotspots over Yemen from NASA FIRMS (VIIRS + MODIS, last 24h). Needs a free MAP_KEY
in the FIRMS_KEY secret (https://firms.modaps.eosdis.nasa.gov/api/map_key/). Writes fires.json."""
import csv, io, json, os, sys, urllib.request
from datetime import datetime, timezone, timedelta
KEY = os.environ.get("FIRMS_KEY", "").strip()
OUT = "fires.json"
BOX = "41.5,11.8,54.8,19.2"  # west,south,east,north (Yemen incl. Socotra, Bab al-Mandab)
SRC = ["VIIRS_NOAA20_NRT", "VIIRS_NOAA21_NRT", "VIIRS_SNPP_NRT", "MODIS_NRT"]
if not KEY:
    print("FIRMS_KEY not set; skipping."); sys.exit(0)
pts, seen, ok = [], set(), 0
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
        la, lo = round(float(r["latitude"]), 3), round(float(r["longitude"]), 3)
        k = (round(la, 2), round(lo, 2))
        if k in seen: continue
        seen.add(k)
        conf = r.get("confidence", "")
        if conf in ("l", "low") or (conf.isdigit() and int(conf) < 30): continue
        t = r["acq_date"] + "T" + r["acq_time"].zfill(4)[:2] + ":" + r["acq_time"].zfill(4)[2:] + ":00Z"
        if datetime.now(timezone.utc) - datetime.fromisoformat(t.replace("Z", "+00:00")) > timedelta(hours=24): continue
        pts.append({"lat": la, "lon": lo, "frp": round(float(r.get("frp") or 0), 1), "t": t, "sat": s.split("_")[0] + ("" if s.startswith("MODIS") else "-" + s.split("_")[1]), "dn": r.get("daynight", "")})
if not ok:
    print("all sources failed; keep old"); sys.exit(0)
pts.sort(key=lambda p: p["t"], reverse=True)
body = {"source": "NASA FIRMS", "n": len(pts), "pts": pts}
try: old = json.load(open(OUT)); old.pop("updated", None)
except Exception: old = None
if old == body: print("no change"); sys.exit(0)
json.dump({"updated": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), **body}, open(OUT, "w"), ensure_ascii=False, indent=1)
print("saved", len(pts))
