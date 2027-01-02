#!/usr/bin/env python3
"""Data test for Iran's gazetteer: every point lies inside Iran (or its seas), names are Arabic, no duplicates."""
import json, os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__))
D = json.load(open(os.path.join(HERE, "places_ir.json"), encoding="utf-8"))
G = json.load(open(os.path.join(os.path.dirname(HERE), "build", "geo_ir.json"), encoding="utf-8"))
bad = []
def rings(t, c):
    return [c] if t == "Polygon" else c
def inside(x, y):
    for poly in rings(G["outline"]["t"], G["outline"]["c"]):
        for k, r in enumerate(poly):
            n = len(r); ins = False; j = n - 1
            for i in range(n):
                if (r[i][1] > y) != (r[j][1] > y) and x < (r[j][0]-r[i][0])*(y-r[i][1])/(r[j][1]-r[i][1])+r[i][0]: ins = not ins
                j = i
            if ins and k == 0: return True
    return False
SEA = (47.0, 24.0, 63.5, 40.0)
seen = set()
for p in D["places"]:
    ar = p["ar"]
    if not re.search(r"[؀-ۿ]", ar): bad.append("no arabic: %r" % p)
    if (ar, p["k"]) in seen: bad.append("dup " + ar)
    seen.add((ar, p["k"]))
    x, y = p["lon"], p["lat"]
    if p["k"] == "water":
        if not (SEA[0] <= x <= SEA[2] and SEA[1] <= y <= SEA[3]): bad.append("water out of box " + ar)
    elif p.get("foreign"):   # a sea-side place of a neighbour (shipping incidents): it must say whose it is, never pass as Iranian
        if not re.search(r"\((?:الإمارات|عُمان)\)|الإماراتية", ar): bad.append("foreign place without its country: " + ar)
    elif not any(inside(x+dx, y+dy) for dx in (0, .08, -.08) for dy in (0, .08, -.08)) and not (p["k"] == "facility" and p.get("type") in ("port", "island")): bad.append("outside Iran: %s %s,%s" % (ar, y, x))
    if p.get("acc") not in (1, 2, 3): bad.append("acc " + ar)
if len(D["provinces"]) != 31: bad.append("provinces != 31")
if len(D["places"]) < 80: bad.append("too few places")
if bad: print("\n".join(bad)); sys.exit(1)
print("ok", len(D["places"]), "places")
