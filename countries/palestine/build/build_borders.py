#!/usr/bin/env python3
"""Exact borders of the room (2 Jan 2027). Input (argv[1]): geoBoundaries gbOpen GeoJSON files PSE-ADM1, ISR-ADM0, ISR-ADM1, SYR-ADM1.
Before this the regions were Natural Earth's 1:10m shapes: gaps between districts, a jagged Jordan valley, East Jerusalem cut out by hand, and the occupied
Syrian Golan hidden inside «الجليل والشمال». Now: the West Bank with East Jerusalem and the Gaza Strip as the Palestinian source draws them, the Golan a region
of its own («الجولان السوري المحتل»), the 1948 lands by district, every shared border one line (coverage simplify: no gap, no overlap).
Writes geo_ps.json (regions, outline, cities) and scripts/places_ps.json; then run build_page_geo.py and make_page.py."""
import json, os, sys
import shapely
from shapely.geometry import shape, mapping, box, Polygon
from shapely.ops import unary_union
W = sys.argv[1]; HERE = os.path.dirname(os.path.abspath(__file__)); SCR = os.path.join(os.path.dirname(HERE), "scripts")
L = lambda n: {f["properties"]["shapeName"]: shape(f["geometry"]).buffer(0) for f in json.load(open(os.path.join(W, n + ".json"), encoding="utf-8"))["features"]}
pse, isr0, isr1, syr = L("PSE-ADM1"), unary_union(list(L("ISR-ADM0").values())), L("ISR-ADM1"), L("SYR-ADM1")
def polys(g): return [q for q in getattr(g, "geoms", [g]) if q.geom_type == "Polygon"]
def clean(g, a=2e-5): return unary_union([q for q in polys(g.buffer(0)) if q.area > a])
WB, GZ = pse["West Bank"], pse["Gaza"]
land = isr0.difference(unary_union([WB, GZ]))
GOL = clean(land.intersection(unary_union([syr["Quneitra"], syr["Dar'a"], syr["Rural Damascus"]])).intersection(box(35.55, 32.6, 36, 33.4)), 1e-3)
rest = land.difference(GOL)
NM = {"Northern District": ("HaZafon", "Galilee", "الجليل والشمال"), "Haifa": ("Haifa", "Haifa", "حيفا"), "Central District": ("HaMerkaz", "Center", "الوسط"),
      "Tel Aviv": ("Tel Aviv", "Jaffa-Tel Aviv", "يافا وتل أبيب"), "Jerusalem District": ("Jerusalem", "West Jerusalem", "القدس الغربية ومحيطها"), "Southern District": ("HaDarom", "Naqab", "النقب والجنوب")}
D, left = {}, rest
for k in NM: D[k] = left.intersection(isr1[k]); left = left.difference(isr1[k])
PU = lambda g: unary_union(polys(g))
B = {k: D[k].buffer(.02) for k in D}
for k in NM: part = left.intersection(B[k]); D[k] = PU(D[k].union(part)); left = left.difference(B[k])   # slivers between the two sources: to the district they lie along
for q in polys(left): k = min(D, key=lambda k: D[k].distance(q)); D[k] = D[k].union(q)
REG = [("HaDarom", "Naqab", "النقب والجنوب", D["Southern District"], 90), ("Gaza Strip", "Gaza Strip", "قطاع غزة", GZ, 21), ("HaZafon", "Galilee", "الجليل والشمال", D["Northern District"], 40),
       ("West Bank", "West Bank", "الضفة الغربية", WB, 60), ("Haifa", "Haifa", "حيفا", D["Haifa"], 28), ("HaMerkaz", "Center", "الوسط", D["Central District"], 35),
       ("Jerusalem", "West Jerusalem", "القدس الغربية ومحيطها", D["Jerusalem District"], 22), ("Tel Aviv", "Jaffa-Tel Aviv", "يافا وتل أبيب", D["Tel Aviv"], 12), ("Golan", "Golan", "الجولان السوري المحتل", GOL, 30)]
G = 1e-4; S = [shapely.set_precision(r[3].buffer(0), G) for r in REG]; done = None; out = []
for g in S:   # one grid, no overlap
    g = PU(g) if done is None else PU(shapely.difference(PU(g), done, grid_size=G)); out.append(g); done = g if done is None else PU(shapely.union(done, g, grid_size=G))
for _ in range(3):   # holes left between them go to the longest neighbour
    u = shapely.union_all(out, grid_size=G)
    for h in [Polygon(r) for q in polys(u) for r in q.interiors]:
        k = max(range(len(out)), key=lambda k: shapely.intersection(out[k], h, grid_size=G).length); out[k] = unary_union(polys(shapely.union(out[k], h, grid_size=G)))
main = max(polys(shapely.union_all(out, grid_size=G)), key=lambda q: q.area)
out = [unary_union([q for q in polys(g) if q.area > 2e-5 or g.area < 2e-5]) for g in out]
if hasattr(shapely, "coverage_clean"): out = [PU(g) for g in shapely.coverage_clean(out)]
print("coverage valid", shapely.coverage_is_valid(out))
S = list(shapely.coverage_simplify(out, .0045))
def rnd(g, nd=4):
    m = mapping(g); r = lambda c: [round(c[0], nd), round(c[1], nd)] if isinstance(c[0], (int, float)) else [r(x) for x in c]
    return m["type"], r(m["coordinates"])
PR = []
for (n, en, ar, _, r), g in zip(REG, S):
    t, c = rnd(g); pt = max(polys(g), key=lambda q: q.area).representative_point()
    PR.append({"n": n, "en": en, "ar": ar, "t": t, "c": c, "lat": round(pt.y, 3), "lon": round(pt.x, 3), "r": r})
p = os.path.join(HERE, "geo_ps.json"); GEO = json.load(open(p, encoding="utf-8")); t, c = rnd(unary_union([g.buffer(1e-4) for g in S]).buffer(-1e-4).simplify(.002))
GEO.update(src="geoBoundaries gbOpen (PSE, ISR, SYR), CC BY 4.0", outline={"t": t, "c": c}, provinces=PR)
OLD = json.load(open(os.path.join(SCR, "places_ps.json"), encoding="utf-8")); fac = json.load(open(os.path.join(HERE, "facilities_ps.json"), encoding="utf-8"))["items"]
DROP = {"القنيطرة"}   # a Syrian city outside this room
fx = {"القدس": (31.778, 35.228)}   # the city's middle; the old point stood in the west only
base = [x for x in OLD["places"] if x.get("pop") is not None and x["ar"] not in DROP]
for x in base:
    if x["ar"] in fx: x["lat"], x["lon"] = fx[x["ar"]]
GEO["cities"] = [[n, fx[n][1], fx[n][0], i] if n in fx else [n, lo, la, i] for n, lo, la, i in GEO["cities"] if n not in DROP]
have = {x["ar"] for x in base}
json.dump(GEO, open(p, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
json.dump({"_": OLD["_"], "provinces": [{k: q[k] for k in ("ar", "en", "lat", "lon", "r")} for q in PR], "places": base + [f for f in fac if f["ar"] not in have]},
          open(os.path.join(SCR, "places_ps.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("points", sum(len(q.exterior.coords) for g in S for q in polys(g)), "base", len(base), "cities", [c[0] for c in GEO["cities"]])
for a, g in zip(REG, S): print(a[2], round(g.area * 111.32 * .852 * 110.9), "km2", round(g.bounds[0], 2), round(g.bounds[1], 2), round(g.bounds[2], 2), round(g.bounds[3], 2))
gap = unary_union(S); print("holes", sum(len(q.interiors) for q in polys(gap)), "parts", len(polys(gap)))
