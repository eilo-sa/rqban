#!/usr/bin/env python3
"""Geography blocks for the Iran page (run offline after build_geo.py): countries/iran/build/geo_ir_page.json.
Same shapes the Yemen template reads (GEO / AR / CITIES / CTRL / TERR), with no control zones (neutral room) and no terrain model yet."""
import json, math, os, sys
from shapely.geometry import shape, mapping
from shapely.ops import unary_union
WORK = sys.argv[1]; HERE = os.path.dirname(os.path.abspath(__file__))
base = json.load(open(os.path.join(HERE, "geo_ir.json"), encoding="utf-8"))
adm = json.load(open(os.path.join(WORK, "ne_10m_admin_1_states_provinces.geojson"), encoding="utf-8"))
def rnd(g, nd=3):
    m = mapping(g)
    def r(c): return [round(c[0], nd), round(c[1], nd)] if isinstance(c[0], (int, float)) else [r(x) for x in c]
    return m["type"], r(m["coordinates"])
def km2(g): return int(sum(q.area * 111.32 * math.cos(math.radians(q.centroid.y)) * 110.574 for q in getattr(g, "geoms", [g])))
ye, AR, gstat, share = [], {}, {}, {}
for p in base["provinces"]:
    g = shape({"type": p["t"], "coordinates": p["c"]}).buffer(0)
    n = p["en"] or p["n"]
    ye.append({"n": n, "t": p["t"], "c": p["c"]}); AR[n] = p["ar"] or n
    pt = g.representative_point()
    gstat[n] = {"a": km2(g), "p": [round(pt.x, 3), round(pt.y, 3)]}; share[n] = [0, 0]
NB = {"IRQ": "العراق", "TUR": "تركيا", "ARM": "أرمينيا", "AZE": "أذربيجان", "TKM": "تركمانستان", "AFG": "أفغانستان", "PAK": "باكستان", "ARE": "الإمارات", "OMN": "عُمان", "SAU": "السعودية", "KWT": "الكويت", "QAT": "قطر", "BHR": "البحرين", "UZB": "أوزبكستان", "RUS": "روسيا", "KAZ": "كازاخستان", "GEO": "جورجيا", "SYR": "سوريا"}
byc = {}
for f in adm["features"]:
    a = f["properties"].get("adm0_a3")
    if a in NB and f["geometry"]: byc.setdefault(a, []).append(shape(f["geometry"]))
sa = []
for a, gs in byc.items():
    u = unary_union([g.buffer(0) for g in gs]).simplify(.03)
    if u.is_empty: continue
    t, c = rnd(u); sa.append({"n": a, "ar": NB[a], "t": t, "c": c})
total = sum(v["a"] for v in gstat.values())
# a 1x1-degree-per-egr black elevation grid (no terrain model yet): altitude reads 0 everywhere, the terrain layer is off
X0, X1, Y1, YB = 43.2, 64.2, 40.3, 24.3
PNG = "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNkYAAAAAYAAjCB0C8AAAAASUVORK5CYII="
out = {"src": base["src"], "frame": {"X0": X0, "X1": X1, "Y1": Y1, "YB": YB, "LAT0d": 32.5},
       "GEO": {"ye": ye, "sa": sa, "om": []}, "AR": AR,
       "TERR": {"eg": PNG, "egr": 1, "ex0": X0, "ey1": Y1, "gst": {}, "peaks": []},
       "terr": {"uri": PNG, "box": [0, 0, 1, 1]}, "tcn": "",
       "CTRL": {"hou": {"t": "Polygon", "c": []}, "gov": {"t": "Polygon", "c": []}, "front": [], "share": share, "total": {"hou": 0, "gov": total}, "gstat": gstat},
       "CITIES": [[c[0], c[1], c[2], c[3]] for c in base["cities"]]}
json.dump(out, open(os.path.join(HERE, "geo_ir_page.json"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
print("provinces", len(ye), "neighbours", len(sa), "KB", os.path.getsize(os.path.join(HERE, "geo_ir_page.json")) // 1024)
