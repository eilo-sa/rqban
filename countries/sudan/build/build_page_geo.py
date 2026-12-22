#!/usr/bin/env python3
"""Geography blocks for the Sudan page (run offline after build_geo.py): countries/sudan/build/geo_sd_page.json.
Same shapes the Yemen template reads (GEO / AR / CITIES / CTRL / TERR). CTRL keeps the template's two keys:
  hou = areas held by the Rapid Support militia, gov = areas held by the Sudanese army (legitimate government).
The zones come from zones_sd.json (a reference map the owner approves); until then a first approximation at state level
(Darfur's five states + the west of Kordofan = RSF), marked as such on the page."""
import json, math, os, sys
from shapely.geometry import shape, mapping, box, Polygon, MultiPolygon
from shapely.ops import unary_union
WORK = sys.argv[1]; HERE = os.path.dirname(os.path.abspath(__file__))
base = json.load(open(os.path.join(HERE, "geo_sd.json"), encoding="utf-8"))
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
zf = os.path.join(HERE, "zones_sd.json")
if os.path.isfile(zf):
    z = json.load(open(zf, encoding="utf-8")); rsf = shape(z["rsf"]).buffer(0).intersection(country); ZSRC = z.get("src", "")
    OTHER = shape(z["other"]).buffer(0) if z.get("other") else None   # neutral / disputed: neither side
else:
    darfur = unary_union([ST[n] for n in ("North Darfur", "Western Darfur", "Central Darfur", "Southern Darfur", "Eastern Darfur")])
    westk = unary_union([ST["South Kordufan"], ST["North Kordufan"]]).intersection(box(20, 8, 29.2, 16.5))   # West Kordofan (2013 borders, approx.)
    rsf = unary_union([darfur, westk]); ZSRC = "تقريب أولي على مستوى الولايات (دارفور الخمس وغرب كردفان) — بانتظار خريطة مرجعية"
saf = country.difference(rsf.buffer(.001))
if zf and os.path.isfile(zf) and OTHER is not None: saf = saf.difference(OTHER)
rsf, saf = mp(rsf.simplify(.01)), mp(saf.simplify(.01))
front = rsf.boundary.intersection(saf.buffer(.02))
lines = [front] if front.geom_type == "LineString" else [l for l in getattr(front, "geoms", []) if l.geom_type == "LineString"]
from shapely.ops import linemerge
if len(lines) > 1:
    m = linemerge(lines); lines = [m] if m.geom_type == "LineString" else list(m.geoms)
FRONT = [[[round(x, 3), round(y, 3)] for x, y in l.simplify(.01).coords] for l in lines if l.length > .05]
ye, AR, gstat, share = [], {}, {}, {}
for p in base["provinces"]:
    g = ST[p["n"]]; n = p["en"] or p["n"]
    ye.append({"n": n, "t": p["t"], "c": p["c"]}); AR[n] = p["ar"] or n
    a = km2(g); h = km2(g.intersection(rsf)); gv = max(0, a - h); pt = g.representative_point()
    ph = round(h / a * 100) if a else 0
    gstat[n] = {"a": a, "h": h, "g": gv, "p": [round(pt.x, 3), round(pt.y, 3)]}; share[n] = [ph, 100 - ph]
NB = {"EGY": "مصر", "LBY": "ليبيا", "TCD": "تشاد", "CAF": "أفريقيا الوسطى", "SSD": "جنوب السودان", "ETH": "إثيوبيا", "ERI": "إريتريا", "SAU": "السعودية"}
byc = {}
for f in adm["features"]:
    a = f["properties"].get("adm0_a3")
    if a in NB and f["geometry"]: byc.setdefault(a, []).append(shape(f["geometry"]))
sa = []
for a, gs in byc.items():
    u = unary_union([g.buffer(0) for g in gs]).intersection(box(14, 2, 46, 30)).simplify(.03)
    if u.is_empty: continue
    t, c = rnd(u); sa.append({"n": a, "ar": NB[a], "t": t, "c": c})
X0, X1, Y1, YB = 21.3, 39.2, 22.6, 8.2
PNG = "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNkYAAAAAYAAjCB0C8AAAAASUVORK5CYII="
th, tc = rnd(rsf); gh, gc = rnd(saf)
out = {"src": base["src"], "zsrc": ZSRC, "frame": {"X0": X0, "X1": X1, "Y1": Y1, "YB": YB, "LAT0d": 15.5},
       "GEO": {"ye": ye, "sa": sa, "om": []}, "AR": AR,
       "TERR": {"eg": PNG, "egr": 1, "ex0": X0, "ey1": Y1, "gst": {}, "peaks": []},
       "terr": {"uri": PNG, "box": [0, 0, 1, 1]}, "tcn": "",
       "CTRL": {"hou": {"t": th, "c": tc}, "gov": {"t": gh, "c": gc}, "front": FRONT, "share": share,
                "total": {"hou": sum(v["h"] for v in gstat.values()), "gov": sum(v["g"] for v in gstat.values())}, "gstat": gstat},
       "CITIES": [[c[0], c[1], c[2], c[3]] for c in base["cities"]]}
json.dump(out, open(os.path.join(HERE, "geo_sd_page.json"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
json.dump({"hou": tc, "gov": gc}, open(os.path.join(HERE, "..", "scripts", "ctrl_sd.json"), "w"), separators=(",", ":"))
T = out["CTRL"]["total"]; print("states", len(ye), "neighbours", len(sa), "RSF %", round(T["hou"] / (T["hou"] + T["gov"]) * 100, 1), "front", len(FRONT), "KB", os.path.getsize(os.path.join(HERE, "geo_sd_page.json")) // 1024)
