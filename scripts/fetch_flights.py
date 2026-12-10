#!/usr/bin/env python3
"""Real aircraft over Yemen / Red Sea / Gulf of Aden from adsb.lol (free community ADS-B, no key).
Coverage over Yemen is thin, so this keeps only what is really received; zero is a valid answer.
Writes flights.json."""
import json, sys, time, urllib.request
from datetime import datetime, timezone
OUT = "flights.json"
BOX = (10.0, 20.5, 38.0, 56.0)  # lat min/max, lon min/max (map area)
PTS = [(15.5, 45.5), (13.0, 44.0), (18.5, 41.0), (15.5, 50.0), (16.5, 53.5), (19.5, 44.5)]
CARGO = ("FDX", "UPS", "GTI", "CLX", "BOX", "ABW", "CKS", "SQC", "QTR9", "ETH8", "SVA9", "MPH", "ICV", "CAO", "DHK", "DHX", "MSX")
def get(u):
    r = urllib.request.Request(u, headers={"User-Agent": "rqban-feed/1.0"})
    return json.load(urllib.request.urlopen(r, timeout=25))
def inside(a):
    return a.get("lat") is not None and BOX[0] <= a["lat"] <= BOX[1] and BOX[2] <= a["lon"] <= BOX[3]
seen, ok = {}, 0
for u in ["https://api.adsb.lol/v2/mil"] + [f"https://api.adsb.lol/v2/point/{la}/{lo}/250" for la, lo in PTS]:
    try:
        for a in get(u).get("ac", []):
            if inside(a) and a.get("seen_pos", a.get("seen", 0)) < 120: seen[a["hex"]] = a
        ok += 1
    except Exception as e:
        print("fail", u, e)
    time.sleep(1.2)
if not ok:
    print("all requests failed; keep old"); sys.exit(0)
ac = []
for a in seen.values():
    cs = (a.get("flight") or "").strip()
    alt = a.get("alt_baro"); alt = 0 if alt == "ground" or alt is None else int(alt)
    mil = bool((a.get("dbFlags") or 0) & 1)
    k = "mil" if mil else "cargo" if cs.startswith(CARGO) or (a.get("t") or "").endswith("F") else "civ"
    ac.append({"id": cs or a.get("r") or a["hex"].upper(), "hex": a["hex"], "r": a.get("r") or "", "t": a.get("t") or "", "k": k,
               "lat": round(a["lat"], 4), "lon": round(a["lon"], 4), "alt": alt, "kt": round(a.get("gs") or 0),
               "trk": round(a.get("track") or a.get("true_heading") or 0), "gnd": alt == 0})
ac.sort(key=lambda x: (x["k"] != "mil", x["id"]))
now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
json.dump({"updated": now, "source": "adsb.lol", "n": len(ac), "ac": ac}, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("saved", len(ac), "mil", sum(x["k"] == "mil" for x in ac))
