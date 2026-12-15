#!/usr/bin/env python3
"""Real aircraft over Lebanon and the eastern Mediterranean from adsb.lol (free community ADS-B). Writes flights.json.
Only aircraft that broadcast their position appear: most Israeli combat jets and drones switch it off.
Military: only Israeli military aircraft are kept (ICAO block 738000-73FFFF); other military aircraft, coalition
air-force callsigns and anything inside Saudi territory are never written."""
import json, os, sys, time, urllib.request
from datetime import datetime, timezone
from ksa import in_ksa, COALITION_AF
OUT = "flights.json"
BOX = (32.9, 34.9, 34.6, 36.9)   # lat min/max, lon min/max: Lebanon, its waters and a thin margin around it
PTS = [(33.9, 35.8)]             # one 150 nm query covers the box
CARGO = ("FDX", "UPS", "GTI", "CLX", "BOX", "ABW", "CKS", "SQC", "QTR9", "ETH8", "SVA9", "MPH", "ICV", "CAO", "DHK", "DHX", "MSX")
def israeli(hexid):
    try: return 0x738000 <= int(hexid, 16) <= 0x73FFFF
    except Exception: return False
def shown(a):
    cs = (a.get("id") or "").upper()
    if a["k"] == "mil" and not israeli(a["hex"]): return False
    return not cs.startswith(COALITION_AF) and not in_ksa(a["lat"], a["lon"])
def inside(a):
    return a.get("lat") is not None and BOX[0] <= a["lat"] <= BOX[1] and BOX[2] <= a["lon"] <= BOX[3]
def get(u):
    r = urllib.request.Request(u, headers={"User-Agent": "rqban-feed/1.0"})
    return json.load(urllib.request.urlopen(r, timeout=25))
def convert(raw):
    ac = []
    for a in raw:
        cs = (a.get("flight") or "").strip()
        alt = a.get("alt_baro"); alt = 0 if alt == "ground" or alt is None else int(alt)
        mil = bool((a.get("dbFlags") or 0) & 1)
        k = "mil" if mil else "cargo" if cs.startswith(CARGO) or (a.get("t") or "").endswith("F") else "civ"
        ac.append({"id": cs or a.get("r") or a["hex"].upper(), "hex": a["hex"], "r": a.get("r") or "", "t": a.get("t") or "", "k": k,
                   "lat": round(a["lat"], 4), "lon": round(a["lon"], 4), "alt": alt, "kt": round(a.get("gs") or 0),
                   "trk": round(a.get("track") or a.get("true_heading") or 0), "gnd": alt == 0})
    ac = [a for a in ac if shown(a)]
    ac.sort(key=lambda x: (x["k"] != "mil", x["id"]))
    return ac
if __name__ == "__main__":
    seen, ok = {}, 0
    for la, lo in PTS:
        u = f"https://api.adsb.lol/v2/point/{la}/{lo}/150"
        try:
            for a in get(u).get("ac", []):
                if inside(a) and a.get("seen_pos", a.get("seen", 0)) < 120: seen[a["hex"]] = a
            ok += 1
        except Exception as e:
            print("fail", u, e)
    if not ok:
        print("all requests failed; keep old"); sys.exit(0)
    ac = convert(seen.values())
    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    tmp = OUT + ".tmp"
    json.dump({"updated": now, "source": "adsb.lol", "n": len(ac), "ac": ac}, open(tmp, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    os.replace(tmp, OUT)
    print("saved", len(ac), "mil", sum(x["k"] == "mil" for x in ac))
