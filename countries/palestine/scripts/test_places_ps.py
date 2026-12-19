#!/usr/bin/env python3
"""Data test for Palestine's gazetteer: every point lies inside occupied Palestine, names are Arabic, no duplicates."""
import json, os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__))
D = json.load(open(os.path.join(HERE, "places_ps.json"), encoding="utf-8"))
G = json.load(open(os.path.join(os.path.dirname(HERE), "build", "geo_ps.json"), encoding="utf-8"))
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
SEA = (33.9, 29.3, 36.1, 33.5)
seen = set()
for p in D["places"]:
    ar = p["ar"]
    if not re.search(r"[؀-ۿ]", ar): bad.append("no arabic: %r" % p)
    if (ar, p["k"]) in seen: bad.append("dup " + ar)
    seen.add((ar, p["k"]))
    x, y = p["lon"], p["lat"]
    if p["k"] == "water":
        if not (SEA[0] <= x <= SEA[2] and SEA[1] <= y <= SEA[3]): bad.append("water out of box " + ar)
    elif not any(inside(x+dx, y+dy) for dx in (0, .08, -.08) for dy in (0, .08, -.08)) and not (p["k"] == "facility" and p.get("type") == "port"): bad.append("outside: %s %s,%s" % (ar, y, x))
    if p.get("acc") not in (1, 2, 3): bad.append("acc " + ar)
if len(D["provinces"]) != 8: bad.append("regions != 8")
if len(D["places"]) < 60: bad.append("too few places")
if bad: print("\n".join(bad)); sys.exit(1)
print("ok", len(D["places"]), "places")
