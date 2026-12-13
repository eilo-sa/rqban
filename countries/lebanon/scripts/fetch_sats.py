#!/usr/bin/env python3
"""Fetch real orbital elements (global list; the page computes passes over Lebanon) (TLE) from CelesTrak (free, no key) for a curated set of
Earth-observation, radar and military satellites. Writes sats.json; refreshes every 6h."""
import json, os, sys, time, urllib.request, urllib.parse, urllib.error
OUT = "sats.json"
try:
    old = json.load(open(OUT, encoding="utf-8"))
    if time.time() - old.get("ts", 0) < 6 * 3600 and old.get("sats") and old.get("v") == 3:
        print("sats fresh; skip"); sys.exit(0)
except Exception:
    old = {}
# (query, type, max)  type: opt optical · sar radar · sig military/other
Q = [("NAME", "WORLDVIEW", "opt", 3), ("NAME", "PLEIADES", "opt", 2), ("NAME", "SENTINEL-2", "opt", 2),
     ("NAME", "LANDSAT 9", "opt", 1), ("NAME", "LANDSAT 8", "opt", 1), ("NAME", "SENTINEL-1", "sar", 2),
     ("NAME", "TERRASAR", "sar", 1), ("NAME", "ICEYE", "sar", 3), ("NAME", "CAPELLA", "sar", 2),
     ("NAME", "SAR-LUPE", "sig", 2),
     ("NAME", "YAOGAN", "sig", 3), ("NAME", "KONDOR", "sig", 1)]
def get(kind, val):
    for k in range(3):
        try:
            return get1(kind, val)
        except urllib.error.HTTPError as e:
            if e.code == 404 or k == 2: raise
            time.sleep(6 * (k + 1))
def get1(kind, val):
    u = "https://celestrak.org/NORAD/elements/gp.php?" + urllib.parse.urlencode({kind: val, "FORMAT": "tle"})
    req = urllib.request.Request(u, headers={"User-Agent": "rqban-feed"})
    return urllib.request.urlopen(req, timeout=30).read().decode("utf-8", "replace")
def parse(txt):
    L = [l.rstrip() for l in txt.splitlines() if l.strip()]
    out = []
    for i in range(len(L) - 2):
        if L[i + 1].startswith("1 ") and L[i + 2].startswith("2 ") and not L[i].startswith(("1 ", "2 ")):
            out.append((L[i].strip(), L[i + 1], L[i + 2]))
    return out
def epoch_age_days(l1):
    yy, doy = int(l1[18:20]), float(l1[20:32])
    y = 2000 + yy if yy < 57 else 1900 + yy
    t = time.mktime(time.strptime(f"{y}", "%Y")) - time.timezone + (doy - 1) * 86400
    return (time.time() - t) / 86400
sats, seen = [], set()
for kind, val, typ, mx in Q:
    try:
        rows = sorted(parse(get(kind, val)), key=lambda r: int(r[1][2:7]), reverse=True)  # newest first
    except Exception as e:
        prev = [s for s in old.get("sats", []) if s.get("q") == val]
        sats += prev; seen.update(s["name"] for s in prev)
        print("skip", val, type(e).__name__, e, "- kept", len(prev), "from last run"); continue
    n = 0
    for name, l1, l2 in rows:
        if "DEB" in name or "R/B" in name or name in seen: continue
        if epoch_age_days(l1) > 10: continue
        mm = float(l2[52:63])
        if mm < 11: continue            # keep low-earth orbit (passes are meaningful)
        sats.append({"name": name[:24], "type": typ, "q": val, "l1": l1, "l2": l2}); seen.add(name); n += 1
        if n >= mx: break
    print(val, "->", n)
    time.sleep(3)
if len(sats) < 5:
    print("too few sats, keep old"); sys.exit(0)
json.dump({"v": 3, "ts": int(time.time()), "updated": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "source": "CelesTrak", "sats": sats},
          open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("saved", len(sats))
