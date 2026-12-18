#!/usr/bin/env python3
"""Build Sudan's map data (run offline, not on the server). Sudan room (owner, 18 Dec 2026).

Inputs (a work folder passed as argv[1], Natural Earth public-domain data):
  ne_10m_admin_1_states_provinces.geojson, ne_10m_populated_places.geojson, ne_10m_airports.geojson
Output: countries/sudan/build/geo_sd.json (states, outline, frame, cities) and countries/sudan/scripts/places_sd.json
(the gazetteer of the event rules: cities, airports, states, plus the curated places in facilities_sd.json).
Natural Earth still has 17 states (West Kordofan, re-created 2013, sits inside North / South Kordofan)."""
import json, math, os, sys
from shapely.geometry import shape, mapping, Point
from shapely.ops import unary_union
WORK = sys.argv[1]
HERE = os.path.dirname(os.path.abspath(__file__)); SCR = os.path.join(os.path.dirname(HERE), "scripts")
X0, X1, Y1, YB = 21.5, 39.0, 22.4, 8.4
def load(n): return json.load(open(os.path.join(WORK, n), encoding="utf-8"))
def rnd(g, nd=3):
    m = mapping(g)
    def r(c): return [round(c[0], nd), round(c[1], nd)] if isinstance(c[0], (int, float)) else [r(x) for x in c]
    return m["type"], r(m["coordinates"])
adm = load("ne_10m_admin_1_states_provinces.geojson")
st = [f for f in adm["features"] if f["properties"].get("iso_a2") == "SD"]
shapes = [shape(f["geometry"]).buffer(0) for f in st]
country = unary_union(shapes)
AR_FIX = {"Western Darfur": "غرب دارفور", "Northern": "الشمالية"}
EN_FIX = {"West Soudan": "West Darfur"}
PR = []
for f, s in zip(st, shapes):
    p = f["properties"]
    ar = AR_FIX.get(p["name"]) or (p.get("name_ar") or "").replace("ولاية ", "").split("،")[0].strip()
    t, c = rnd(s.simplify(.015))
    PR.append({"n": p["name"], "en": EN_FIX.get(p.get("name_en"), p.get("name_en")), "ar": ar, "t": t, "c": c})
t, c = rnd(country.simplify(.02))
GEO = {"src": "Natural Earth 10m admin-1 (public domain)", "frame": {"X0": X0, "X1": X1, "Y1": Y1, "YB": YB, "LAT0d": 15.5}, "outline": {"t": t, "c": c}, "provinces": PR}
P = load("ne_10m_populated_places.geojson")
FIX = {"Dongola": "دنقلا", "Haiya": "هيا"}
cities = []
for x in P["features"]:
    pt = Point(x["geometry"]["coordinates"])
    if not country.contains(pt): continue
    q = x["properties"]; ar = FIX.get(q["NAME"], (q.get("NAME_AR") or "").strip())
    if not ar: continue
    cities.append({"ar": ar, "en": q["NAME"], "lat": round(pt.y, 4), "lon": round(pt.x, 4), "pop": q.get("POP_MAX") or 0, "k": "city"})
cities.sort(key=lambda c: -c["pop"])
GEO["cities"] = [[c["ar"], c["lon"], c["lat"], 1 if c["pop"] > 900_000 else 2] for c in cities[:30]]
A = load("ne_10m_airports.geojson"); air = []
for x in A["features"]:
    pt = Point(x["geometry"]["coordinates"])
    if not country.buffer(.05).contains(pt): continue
    q = x["properties"]; ar = (q.get("name_ar") or "").strip()
    if ar: air.append({"ar": ar, "en": q.get("name_en") or q["name"], "lat": round(pt.y, 4), "lon": round(pt.x, 4), "k": "airport"})
fac = json.load(open(os.path.join(HERE, "facilities_sd.json"), encoding="utf-8"))["items"]
have = {c["ar"] for c in cities}
places = {"_": "Gazetteer of Sudan for the event rules. k: city / town / airport / camp / facility / area. acc: 1 exact site, 2 within a few km, 3 town / area level.",
          "provinces": [{"ar": p["ar"], "en": p["en"], "lat": round(g.representative_point().y, 3), "lon": round(g.representative_point().x, 3)} for p, g in zip(PR, shapes)],
          "places": [dict(c, acc=2) for c in cities] + [dict(a, acc=2) for a in air] + [f for f in fac if f["ar"] not in have]}
json.dump(GEO, open(os.path.join(HERE, "geo_sd.json"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
json.dump(places, open(os.path.join(SCR, "places_sd.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("states", len(PR), "cities", len(cities), "airports", len(air), "facilities", len(fac))
