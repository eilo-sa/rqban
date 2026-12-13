#!/usr/bin/env python3
"""Find the latest day NASA GIBS has imagery over Lebanon for the night-lights and true-colour layers.
The page loads the images straight from GIBS; this only records which date is complete. Writes gibs.json."""
import json, sys, urllib.request
from datetime import datetime, timezone, timedelta
W = "https://gibs.earthdata.nasa.gov/wms/epsg4326/best/wms.cgi"
L = {"night": ("VIIRS_NOAA20_DayNightBand_At_Sensor_Radiance", "png"), "true": ("VIIRS_NOAA20_CorrectedReflectance_TrueColor", "jpeg")}
out = {}
today = datetime.now(timezone.utc).date()
for k, (layer, fmt) in L.items():
    for d in range(0, 5):
        day = (today - timedelta(days=d)).isoformat()
        u = f"{W}?SERVICE=WMS&REQUEST=GetMap&VERSION=1.3.0&LAYERS={layer}&CRS=EPSG:4326&BBOX=32.6,34.4,35.2,37.4&WIDTH=300&HEIGHT=180&FORMAT=image/{fmt}&TIME={day}"
        try:
            r = urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "rqban-feed/1.0"}), timeout=40)
            b = r.read()
        except Exception as e:
            print("fail", k, day, e); continue
        if r.headers.get("Content-Type", "").startswith("image/") and len(b) > (8000 if fmt == "jpeg" else 6000):
            out[k] = {"layer": layer, "date": day, "fmt": fmt}; break
if not out: print("nothing found; keep old"); sys.exit(0)
try: old = json.load(open("gibs.json")); old.pop("updated", None)
except Exception: old = None
if old == out: print("no change"); sys.exit(0)
json.dump({"updated": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), **out}, open("gibs.json", "w"), indent=1)
print("saved", out)
