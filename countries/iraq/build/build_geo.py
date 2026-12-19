#!/usr/bin/env python3
"""Build Iraq's map data (run offline, not on the server). Iraq room, neutral monitoring like Iraq (owner, 19 Dec 2026).

Inputs (a work folder passed as argv[1], from Natural Earth public-domain data):
  ne_10m_admin_1_states_provinces.geojson   18 governorates (Arabic names from Natural Earth)
  ne_10m_populated_places.geojson           cities (Arabic names)
  ne_10m_airports.geojson                   airports (Arabic names)
Output: countries/iraq/build/geo_iq.json — provinces (simplified), country outline, the map frame; and
        countries/iraq/scripts/places_iq.json — the gazetteer the event rules will use (cities, airports, provinces,
        plus the curated facilities / waters in facilities_iq.json, which carry an accuracy flag).

Iraq is a neutral room (no two-sided front line): the map shows events and layers only, never «zones of control».
"""
import json, math, os, sys
from shapely.geometry import shape, mapping, Point
from shapely.ops import unary_union

WORK = sys.argv[1]
HERE = os.path.dirname(os.path.abspath(__file__))
SCR = os.path.join(os.path.dirname(HERE), "scripts")
X0, X1, Y1, YB = 38.6, 48.9, 37.5, 29.0          # map frame (lon/lat), equirectangular
LAT0 = math.cos(math.radians(33.2))

def load(n): return json.load(open(os.path.join(WORK, n), encoding="utf-8"))
def rnd(g, nd=3):
    m = mapping(g)
    def r(c): return [round(c[0], nd), round(c[1], nd)] if isinstance(c[0], (int, float)) else [r(x) for x in c]
    return m["type"], r(m["coordinates"])

adm = load("ne_10m_admin_1_states_provinces.geojson")
prov = [f for f in adm["features"] if f["properties"].get("iso_a2") == "IQ"]
shapes = [shape(f["geometry"]) for f in prov]
country = unary_union(shapes)

# provinces, simplified (~1.5 km) so the page stays small
PR = []
for f, s in zip(prov, shapes):
    p = f["properties"]
    t, c = rnd(s.simplify(.015))
    nm_ar = (p.get("name_ar") or "").replace("محافظة ", "").strip()
    nm_ar = {"At-Ta'mim": "كركوك"}.get(p["name"], nm_ar)
    PR.append({"n": p["name"], "en": p.get("name_en"), "ar": nm_ar, "t": t, "c": c})
t, c = rnd(country.simplify(.02))
GEO = {"src": "Natural Earth 10m admin-1 (public domain)", "frame": {"X0": X0, "X1": X1, "Y1": Y1, "YB": YB, "LAT0d": 33.2}, "outline": {"t": t, "c": c}, "provinces": PR}

# cities: all Natural Earth places inside the country, Arabic name from the same data
P = load("ne_10m_populated_places.geojson")
FIX = {}
cities = []
for x in P["features"]:
    pt = Point(x["geometry"]["coordinates"])
    if not country.contains(pt): continue
    q = x["properties"]; ar = (q.get("NAME_AR") or "").strip()
    if not ar: continue
    ar = FIX.get(q["NAME"], ar)
    cities.append({"ar": ar, "en": q["NAME"], "lat": round(pt.y, 4), "lon": round(pt.x, 4), "pop": q.get("POP_MAX") or 0, "k": "city"})
cities.sort(key=lambda c: -c["pop"])
GEO["cities"] = [[c["ar"], c["lon"], c["lat"], 1 if c["pop"] > 1_000_000 else 2] for c in cities[:30]]

A = load("ne_10m_airports.geojson"); air = []
for x in A["features"]:
    pt = Point(x["geometry"]["coordinates"])
    if not country.buffer(.05).contains(pt): continue
    q = x["properties"]; ar = (q.get("name_ar") or "").strip()
    if not ar: continue
    air.append({"ar": ar, "en": q.get("name_en") or q["name"], "lat": round(pt.y, 4), "lon": round(pt.x, 4), "k": "airport"})

fac = json.load(open(os.path.join(HERE, "facilities_iq.json"), encoding="utf-8"))["items"]
places = {"_": "Gazetteer of Iraq for the event rules. k: city / airport / province / facility / water. acc: 1 = exact site, 2 = within a few km, 3 = city / area level only.",
          "provinces": [{"ar": p["ar"], "en": p["en"]} for p in PR],
          "places": [dict(c, acc=2) for c in cities] + [dict(a, acc=2) for a in air] + fac}
json.dump(GEO, open(os.path.join(HERE, "geo_iq.json"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
json.dump(places, open(os.path.join(SCR, "places_iq.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("provinces", len(PR), "cities", len(cities), "airports", len(air), "facilities", len(fac))
