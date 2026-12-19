#!/usr/bin/env python3
"""Build occupied Palestine's map data (offline). Room of occupied Palestine (owner, 19 Dec 2026).
Inputs (argv[1], Natural Earth public-domain data): admin-1, populated places, airports.
Output: build/geo_ps.json (regions, outline, frame, cities) and scripts/places_ps.json (gazetteer of the event rules).
Regions: Gaza Strip, West Bank and the occupied 1948 lands (Natural Earth's six districts, given Arabic regional names)."""
import json, os, sys
from shapely.geometry import shape, mapping, Point
from shapely.ops import unary_union
WORK = sys.argv[1]
HERE = os.path.dirname(os.path.abspath(__file__)); SCR = os.path.join(os.path.dirname(HERE), "scripts")
X0, X1, Y1, YB = 33.9, 36.1, 33.5, 29.3
def load(n): return json.load(open(os.path.join(WORK, n), encoding="utf-8"))
def rnd(g, nd=4):
    m = mapping(g)
    def r(c): return [round(c[0], nd), round(c[1], nd)] if isinstance(c[0], (int, float)) else [r(x) for x in c]
    return m["type"], r(m["coordinates"])
AR = {"Gaza Strip": "قطاع غزة", "West Bank": "الضفة الغربية", "HaZafon": "الجليل والشمال", "Haifa": "حيفا", "HaMerkaz": "الوسط",
      "Tel Aviv": "يافا وتل أبيب", "Jerusalem": "القدس الغربية ومحيطها", "HaDarom": "النقب والجنوب"}
EN = {"Gaza Strip": "Gaza Strip", "West Bank": "West Bank", "HaZafon": "Galilee", "Haifa": "Haifa", "HaMerkaz": "Center", "Tel Aviv": "Jaffa-Tel Aviv",
      "Jerusalem": "West Jerusalem", "HaDarom": "Naqab"}
adm = load("ne_10m_admin_1_states_provinces.geojson")
st = [f for f in adm["features"] if f["properties"].get("adm0_a3") in ("PSX", "ISR") and f["properties"]["name"] in AR]
shapes = [shape(f["geometry"]).buffer(0) for f in st]
country = unary_union(shapes)
PR = []
for f, s in zip(st, shapes):
    n = f["properties"]["name"]; t, c = rnd(s.simplify(.003))
    pt = s.representative_point()
    PR.append({"n": n, "en": EN[n], "ar": AR[n], "t": t, "c": c, "lat": round(pt.y, 3), "lon": round(pt.x, 3)})
t, c = rnd(country.simplify(.004))
GEO = {"src": "Natural Earth 10m admin-1 (public domain)", "frame": {"X0": X0, "X1": X1, "Y1": Y1, "YB": YB, "LAT0d": 31.5}, "outline": {"t": t, "c": c}, "provinces": PR}
P = load("ne_10m_populated_places.geojson"); cities = []
for x in P["features"]:
    pt = Point(x["geometry"]["coordinates"])
    if not country.buffer(.02).contains(pt): continue
    q = x["properties"]; ar = (q.get("NAME_AR") or "").strip()
    if ar: cities.append({"ar": ar, "en": q["NAME"], "lat": round(pt.y, 4), "lon": round(pt.x, 4), "pop": q.get("POP_MAX") or 0, "k": "city"})
fac = json.load(open(os.path.join(HERE, "facilities_ps.json"), encoding="utf-8"))["items"]
cities.sort(key=lambda c: -c["pop"])
show = cities + [f for f in fac if f["k"] == "city" and f["ar"] not in {c["ar"] for c in cities} and f["ar"] != "أم الرشراش"]
GEO["cities"] = [[c["ar"], c["lon"], c["lat"], 1 if c.get("pop", 0) > 700_000 else 2] for c in show[:28]]
have = {c["ar"] for c in cities}
places = {"_": "Gazetteer of occupied Palestine for the event rules. acc: 1 exact site, 2 within a few km, 3 town / area level, regions: 4 (centre, wide ring).",
          "provinces": [{"ar": p["ar"], "en": p["en"], "lat": p["lat"], "lon": p["lon"]} for p in PR],
          "places": [dict(c, acc=2) for c in cities] + [f for f in fac if f["ar"] not in have]}
json.dump(GEO, open(os.path.join(HERE, "geo_ps.json"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
json.dump(places, open(os.path.join(SCR, "places_ps.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("regions", len(PR), "cities", len(cities), "curated", len(fac))
