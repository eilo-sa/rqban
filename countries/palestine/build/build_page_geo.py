#!/usr/bin/env python3
"""Geography blocks for the Sudan page (run offline after build_geo.py): countries/sudan/build/geo_ps_page.json.
Same shapes the Yemen template reads (GEO / AR / CITIES / CTRL / TERR). CTRL keeps the template's two keys:
  hou = areas held by the Rapid Support militia, gov = areas held by the Sudanese army (legitimate government).
The zones come from zones_ps.json (a reference map the owner approves); until then a first approximation at state level
(Darfur's five states + the west of Kordofan = RSF), marked as such on the page."""
import json, math, os, sys
from shapely.geometry import shape, mapping, box, Polygon, MultiPolygon, Point
from shapely.ops import unary_union
WORK = sys.argv[1]; HERE = os.path.dirname(os.path.abspath(__file__))
base = json.load(open(os.path.join(HERE, "geo_ps.json"), encoding="utf-8"))
adm = json.load(open(os.path.join(WORK, "ne_10m_admin_1_states_provinces.geojson"), encoding="utf-8"))
def rnd(g, nd=3):
    m = mapping(g)
    def r(c): return [round(c[0], nd), round(c[1], nd)] if isinstance(c[0], (int, float)) else [r(x) for x in c]
    return m["type"], r(m["coordinates"])
def km2(g): return 0 if g.is_empty else int(sum(q.area * 111.32 * math.cos(math.radians(q.centroid.y)) * 110.574 for q in getattr(g, "geoms", [g]) if not q.is_empty and q.area > 0))
def mp(g):
    ps = [g] if g.geom_type == "Polygon" else [x for x in getattr(g, "geoms", []) if x.geom_type == "Polygon"]
    return MultiPolygon([p for p in ps if p.area > 1e-4])
ST = {p["n"]: shape({"type": p["t"], "coordinates": p["c"]}).buffer(0) for p in base["provinces"]}
country = unary_union(list(ST.values()))
zf = os.path.join(HERE, "zones_ps.json")
GAZA = ST["Gaza Strip"]
if os.path.isfile(zf):
    z = json.load(open(zf, encoding="utf-8")); rsf = shape(z["occ"]).buffer(0).intersection(GAZA); ZSRC = z.get("src", "")
else:
    from shapely.geometry import LineString
    coast = LineString([(34.21, 31.31), (34.49, 31.60)])
    edge = [p for p in GAZA.exterior.coords if coast.distance(Point(p)) > .012]
    belt = LineString(edge).buffer(.022)
    rsf = unary_union([belt, box(34.2, 31.2, 34.4, 31.325)]).intersection(GAZA)
    ZSRC = "تقريب أولي لخط الانسحاب (الخط الأصفر) — بانتظار خريطة مرجعية"
saf = GAZA.difference(rsf.buffer(.0005))
rsf, saf = mp(rsf.simplify(.001)), mp(saf.simplify(.001))
front = rsf.boundary.intersection(saf.buffer(.02))
lines = [front] if front.geom_type == "LineString" else [l for l in getattr(front, "geoms", []) if l.geom_type == "LineString"]
from shapely.ops import linemerge
if len(lines) > 1:
    m = linemerge(lines); lines = [m] if m.geom_type == "LineString" else list(m.geoms)
FRONT = [[[round(x, 3), round(y, 3)] for x, y in l.simplify(.001).coords] for l in lines if l.length > .005]
ye, AR, gstat, share = [], {}, {}, {}
for p in base["provinces"]:
    g = ST[p["n"]]; n = p["en"] or p["n"]
    ye.append({"n": n, "t": p["t"], "c": p["c"]}); AR[n] = p["ar"] or n
    a = km2(g); pt = g.representative_point()
    # owner, 22 Dec: Palestine in its internationally recognised borders (the West Bank and the Gaza Strip) is green,
    # the occupier (the 1948 lands) light blue; inside Gaza the occupation army's deployment keeps the reference map
    if n == "Gaza Strip": h = km2(g.intersection(rsf)); gv = max(0, a - h)
    elif n == "West Bank": h, gv = 0, a
    else: h, gv = a, 0
    ph = round(h / a * 100) if a else 0
    gstat[n] = {"a": a, "h": h, "g": gv, "p": [round(pt.x, 3), round(pt.y, 3)]}; share[n] = [ph, 100 - ph]
NB = {"EGY": "مصر", "JOR": "الأردن", "LBN": "لبنان", "SYR": "سوريا", "SAU": "السعودية"}
byc = {}
for f in adm["features"]:
    a = f["properties"].get("adm0_a3")
    if a in NB and f["geometry"]: byc.setdefault(a, []).append(shape(f["geometry"]))
sa = []
for a, gs in byc.items():
    u = unary_union([g.buffer(0) for g in gs]).intersection(box(31, 27, 39, 35.5)).simplify(.03)
    if u.is_empty: continue
    t, c = rnd(u); sa.append({"n": a, "ar": NB[a], "t": t, "c": c})
X0, X1, Y1, YB = 33.9, 36.1, 33.5, 29.3
PNG = "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNkYAAAAAYAAjCB0C8AAAAASUVORK5CYII="
th, tc = rnd(rsf); gh, gc = rnd(saf)   # Gaza only: the event rules' sides (scripts/ctrl_ps.json)
# East Jerusalem lies inside the 1967 lines (international law): green, though Natural Earth puts it in the Jerusalem district.
# The Green Line through the city is approximated by the meridian 35.218°E between 31.73° and 31.87°N.
EJ = ST["Jerusalem"].intersection(box(35.218, 31.73, 35.30, 31.87)) if "Jerusalem" in ST else Polygon()
OCC48 = unary_union([g for n, g in ST.items() if n not in ("Gaza Strip", "West Bank")]).difference(EJ)
PAGE_H = mp(unary_union([rsf, OCC48.difference(ST["West Bank"].buffer(.0005)).difference(GAZA.buffer(.0005))]).simplify(.001))
PAGE_G = mp(unary_union([saf, ST["West Bank"], EJ]).simplify(.001))
ph_t, ph_c = rnd(PAGE_H); pg_t, pg_c = rnd(PAGE_G)
out = {"src": base["src"], "zsrc": ZSRC, "frame": {"X0": X0, "X1": X1, "Y1": Y1, "YB": YB, "LAT0d": 31.5},
       "GEO": {"ye": ye, "sa": sa, "om": []}, "AR": AR,
       "TERR": {"eg": PNG, "egr": 1, "ex0": X0, "ey1": Y1, "gst": {}, "peaks": []},
       "terr": {"uri": PNG, "box": [0, 0, 1, 1]}, "tcn": "",
       "CTRL": {"hou": {"t": ph_t, "c": ph_c}, "gov": {"t": pg_t, "c": pg_c}, "front": FRONT, "share": share,
                "total": {"hou": sum(v["h"] for v in gstat.values()), "gov": sum(v["g"] for v in gstat.values())}, "gstat": gstat},
       "CITIES": [[c[0], c[1], c[2], c[3]] for c in base["cities"]]}
json.dump(out, open(os.path.join(HERE, "geo_ps_page.json"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
json.dump({"hou": tc, "gov": gc}, open(os.path.join(HERE, "..", "scripts", "ctrl_ps.json"), "w"), separators=(",", ":"))
T = out["CTRL"]["total"]; print("regions", len(ye), "neighbours", len(sa), "occupation % of Gaza", round(T["hou"] / (T["hou"] + T["gov"]) * 100, 1), "front", len(FRONT), "KB", os.path.getsize(os.path.join(HERE, "geo_ps_page.json")) // 1024)
