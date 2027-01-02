"""Vector lines of the front screen's terrain map -> front/geo.json: Iran's provinces and outline and the occupation / Palestine shapes exactly as
their rooms draw them (finer than the FRG copy inside index.html), and the other countries' borders (Natural Earth 10m through the world-atlas
package: python3 scripts/build_front_lines.py <countries-10m.json>)."""
import json, os, sys
from shapely.geometry import shape, mapping, LineString, MultiPolygon, Polygon, Point, box
from shapely.ops import unary_union, linemerge
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
J = lambda p: json.load(open(os.path.join(ROOT, p), encoding="utf-8"))
ir, ps = J("countries/iran/build/geo_ir_page.json"), J("countries/palestine/build/geo_ps_page.json")
def rnd(g, n):
    f = lambda c: [round(c[0], n), round(c[1], n)] if isinstance(c[0], (int, float)) else [f(x) for x in c]
    return {"type": g["type"], "coordinates": f(g["coordinates"])}
sh = lambda t, c: shape({"type": t, "coordinates": c}).buffer(0)
F = []
def add(k, g, n=3, **p): F.append({"type": "Feature", "properties": {"k": k, **p}, "geometry": rnd(mapping(g), n)})
P = [sh(f["t"], f["c"]) for f in ir["GEO"]["ye"]]
I = unary_union([p.buffer(.004) for p in P]).buffer(-.004); I = MultiPolygon([Polygon(g.exterior) for g in getattr(I, "geoms", [I])])   # the hair-thin gaps between provinces are not lakes
UAE = [Point(55.03, 25.87), Point(55.30, 26.26), Point(55.15, 26.24)]   # Abu Musa and the Tunbs: Emirati islands occupied by Iran, never drawn as Iran
I = MultiPolygon([g for g in I.geoms if g.area > 1 or min(g.distance(q) for q in UAE) > .06])
add("ir", I.simplify(.003)); add("irm", max(I.geoms, key=lambda g: g.area).simplify(.003)); inner = []
for p in P: inner.append(p.boundary.difference(I.boundary.buffer(.02)))
add("prov", unary_union(inner).simplify(.004))
C = {k: sh(ps["CTRL"][k]["t"], ps["CTRL"][k]["c"]) for k in ("hou", "gov")}
for k in C: add(k, C[k].simplify(.0008), 4)
Z = unary_union([C["hou"].buffer(.003), C["gov"].buffer(.003)]).buffer(-.003)
add("dim", box(-60, -60, 150, 80).difference(I.buffer(.002)).difference(Z).simplify(.003))
t = json.load(open(sys.argv[1])); sc, tr = t["transform"]["scale"], t["transform"]["translate"]
def arc(i):
    x = y = 0; o = []
    for a, b in t["arcs"][i]: x += a; y += b; o.append((x * sc[0] + tr[0], y * sc[1] + tr[1]))
    return o
use = {}
def walk(a, n):
    for q in a:
        if isinstance(q, list): walk(q, n)
        else: use.setdefault(q if q >= 0 else ~q, set()).add(n)
for g in t["objects"]["countries"]["geometries"]:
    if g.get("arcs"): walk(g["arcs"], g["properties"]["name"])
skip = {"Iran", "Israel", "Palestine"}; W = box(20, 8, 76, 48)
L = [LineString(arc(i)) for i, s in use.items() if len(s) > 1 and not s & skip]
add("bord", linemerge(unary_union(L).intersection(W)).simplify(.008), 3)
json.dump({"type": "FeatureCollection", "features": F}, open(os.path.join(ROOT, "front", "geo.json"), "w"), separators=(",", ":"))
