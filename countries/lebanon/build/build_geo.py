#!/usr/bin/env python3
"""Build Lebanon's embedded map data (run offline, not on the server).

Inputs (a work folder passed as argv[1]):
  dem/11_<x>_<y>.png            Terrarium elevation tiles, zoom 11 (AWS open data)
  geo/gb_LBN1.geojson           geoBoundaries ADM1 (8 governorates) - preferred
  geo/ne_10m_admin_1_states_provinces.geojson  fallback (old 6 governorates)
  geo/ne_10m_admin_0_countries.geojson         neighbours
Output: countries/lebanon/build/geo_lb.json (inlined into the page by inject.py)
"""
import base64, glob, heapq, io, json, math, os, re, sys
import numpy as np
from PIL import Image
from scipy import ndimage
from shapely.geometry import shape, mapping, LineString, Polygon, Point, MultiPolygon
from shapely.ops import unary_union, split
import contourpy

WORK = sys.argv[1]
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "geo_lb.json")

# Map frame (must match the page): equirectangular, x scaled by S, y by S/LAT0
X0, X1, Y1, YB = 34.4, 37.4, 35.2, 32.6
LAT0 = math.cos(math.radians(34))
S = 1000 / (X1 - X0)
P = lambda lon, lat: ((lon - X0) * S, (Y1 - lat) * S / LAT0)
H0 = (Y1 - YB) * S / LAT0

# ---------------------------------------------------------------- boundaries
AR = {"Beirut": "بيروت", "Mount Lebanon": "جبل لبنان", "North Lebanon": "الشمال", "North": "الشمال",
      "Akkar": "عكار", "Beqaa": "البقاع", "Bekaa": "البقاع", "Baalbek-Hermel": "بعلبك الهرمل",
      "Baalbek-El Hermel": "بعلبك الهرمل", "South Lebanon": "الجنوب", "South": "الجنوب",
      "An Nabatiyah": "النبطية", "Nabatieh": "النبطية", "El Nabatieh": "النبطية",
      "Keserwan-Jbeil": "كسروان جبيل"}

def rnd(geom, nd=4):
    g = mapping(geom)
    def r(c):
        return [round(c[0], nd), round(c[1], nd)] if isinstance(c[0], (int, float)) else [r(x) for x in c]
    return g["type"], r(g["coordinates"])

def feats():
    gb = os.path.join(WORK, "geo/gb_LBN1.geojson")
    if os.path.exists(gb) and os.path.getsize(gb) > 1000:
        src = "geoBoundaries ADM1"
        fs = [(f["properties"]["shapeName"], shape(f["geometry"])) for f in json.load(open(gb))["features"]]
    else:
        src = "Natural Earth 10m admin-1 (pre-2014: 6 governorates)"
        a = json.load(open(os.path.join(WORK, "geo/ne_10m_admin_1_states_provinces.geojson")))
        fs = [(f["properties"]["name"], shape(f["geometry"])) for f in a["features"] if f["properties"]["adm0_a3"] == "LBN"]
    return src, fs

SRC, GOV = feats()
for n, _ in GOV:
    if n not in AR: print("WARNING: no Arabic name for", n)
LB = unary_union([g for _, g in GOV]).buffer(0)
geo_lb = []
for n, g in GOV:
    g = g.simplify(0.0006, preserve_topology=True)
    t, c = rnd(g)
    geo_lb.append({"n": n, "t": t, "c": c})

a0 = json.load(open(os.path.join(WORK, "geo/ne_10m_admin_0_countries.geojson")))
NBA = {"SYR": "سوريا", "ISR": "إسرائيل", "PSX": "فلسطين", "CYP": "قبرص", "JOR": "الأردن", "TUR": "تركيا"}
frame = Polygon([(X0 - .3, YB - .3), (X1 + .3, YB - .3), (X1 + .3, Y1 + .3), (X0 - .3, Y1 + .3)])
geo_nb = []
for f in a0["features"]:
    k = f["properties"]["ADM0_A3"]
    if k in NBA:
        g = shape(f["geometry"]).intersection(frame).difference(LB.buffer(0.0005))
        if g.is_empty: continue
        g = g.simplify(0.001, preserve_topology=True)
        t, c = rnd(g, 3)
        geo_nb.append({"n": k, "ar": NBA[k], "t": t, "c": c})

# ---------------------------------------------------------------- DEM mosaic
Z = 11
tiles = {}
for f in glob.glob(os.path.join(WORK, "dem/11_*_*.png")):
    _, x, y = os.path.basename(f)[:-4].split("_"); tiles[(int(x), int(y))] = f
xs = sorted({k[0] for k in tiles}); ys = sorted({k[1] for k in tiles})
mos = np.zeros(((ys[-1] - ys[0] + 1) * 256, (xs[-1] - xs[0] + 1) * 256), np.float32)
for (x, y), f in tiles.items():
    a = np.asarray(Image.open(f).convert("RGB"), np.float32)
    mos[(y - ys[0]) * 256:(y - ys[0] + 1) * 256, (x - xs[0]) * 256:(x - xs[0] + 1) * 256] = a[..., 0] * 256 + a[..., 1] + a[..., 2] / 256 - 32768

def merc_px(lon, lat):
    n = 2 ** Z * 256
    px = (lon + 180) / 360 * n
    r = np.radians(lat)
    py = (1 - np.log(np.tan(r) + 1 / np.cos(r)) / math.pi) / 2 * n
    return px - xs[0] * 256, py - ys[0] * 256

def dem_grid(lon0, lon1, lat1, lat0, R):
    """Elevation on a lon/lat grid, R px per degree, rows from north (lat1) to south."""
    w, h = int(round((lon1 - lon0) * R)), int(round((lat1 - lat0) * R))
    lon = lon0 + (np.arange(w) + .5) / R; lat = lat1 - (np.arange(h) + .5) / R
    LO, LA = np.meshgrid(lon, lat)
    px, py = merc_px(LO, LA)
    return ndimage.map_coordinates(mos, [py, px], order=1, mode="nearest"), LO, LA

def mask_of(geom, LO, LA):
    from shapely import contains_xy
    return contains_xy(geom, LO, LA)

# ---------------------------------------------------------------- elevation grid (altAt)
EGR = 200
eg, LO, LA = dem_grid(X0, X1, Y1, YB, EGR)
egv = np.clip(np.round(np.maximum(eg, 0) / 15), 0, 255).astype(np.uint8)
b = io.BytesIO(); Image.fromarray(egv, "L").save(b, "PNG", optimize=True)
eg_uri = "data:image/png;base64," + base64.b64encode(b.getvalue()).decode()

# ---------------------------------------------------------------- per-governorate stats + peaks
gst = {}
for n, g in GOV:
    m = mask_of(g, LO, LA)
    if not m.any(): continue
    v = np.where(m, eg, np.nan); i = np.nanargmax(v)
    gst[n] = {"mx": int(np.nanmax(v)), "mn": int(max(0, np.nanmin(v))), "pk": [round(float(LO.flat[i]), 3), round(float(LA.flat[i]), 3)]}

NAMED = [("القرنة السوداء", 36.12, 34.30), ("جبل صنين", 35.87, 33.94), ("جبل الشيخ", 35.86, 33.42),
         ("جبل الكنيسة", 35.78, 33.85), ("جبل الباروك", 35.69, 33.71), ("جبل نيحا", 35.66, 33.60),
         ("جبل المكمل", 36.05, 34.25), ("جبل الريحان", 35.55, 33.47)]
peaks = []
for nm, lo, la in NAMED:  # snap each named summit to the DEM maximum within ~3 km
    sel = (np.abs(LO - lo) < .035) & (np.abs(LA - la) < .03) & mask_of(LB.buffer(0.01), LO, LA)
    if not sel.any(): print("peak outside:", nm); continue
    v = np.where(sel, eg, -1); i = np.argmax(v)
    peaks.append({"n": nm, "e": int(v.flat[i]), "p": [round(float(LO.flat[i]), 3), round(float(LA.flat[i]), 3)]})
peaks.sort(key=lambda q: -q["e"])

# ---------------------------------------------------------------- hillshade image (Lebanon only)
R = 720
bx0, by0, bx1, by1 = LB.bounds
bx0, by0, bx1, by1 = bx0 - .02, by0 - .02, bx1 + .02, by1 + .02
dem, LO2, LA2 = dem_grid(bx0, bx1, by1, by0, R)
dem = ndimage.gaussian_filter(np.maximum(dem, -5), .7)
dx = 111320 * math.cos(math.radians(33.9)) / R; dy = 110574 / R
gy, gx = np.gradient(dem * 1.4, dy, dx)
slope = np.arctan(np.hypot(gx, gy)); aspect = np.arctan2(-gx, gy)
az, alt = math.radians(315), math.radians(45)
sh = np.sin(alt) * np.cos(slope) + np.cos(alt) * np.sin(slope) * np.cos(az - aspect - math.pi / 2)
flat = math.sin(alt)
d = sh - flat
m = mask_of(LB, LO2, LA2)
img = np.zeros(dem.shape + (4,), np.uint8)
lit = d > 0
a = np.clip(np.where(lit, d * 520, -d * 330), 0, 200)
a = np.where(m, a, 0)
img[lit] = (227, 255, 238, 0); img[~lit] = (0, 12, 3, 0)
img[..., 3] = a.astype(np.uint8)
b = io.BytesIO(); Image.fromarray(img, "RGBA").save(b, "WEBP", quality=62, method=6)
terr_uri = "data:image/webp;base64," + base64.b64encode(b.getvalue()).decode()
tx0, ty0 = P(bx0, by1); tx1, ty1 = P(bx1, by0)
terr_box = [round(tx0, 2), round(ty0, 2), round(tx1 - tx0, 2), round(ty1 - ty0, 2)]
print("hillshade", img.shape, len(b.getvalue()) // 1024, "KB")

# ---------------------------------------------------------------- contours (every 250 m, Lebanon only)
RC = 400
dc, LO3, LA3 = dem_grid(bx0, bx1, by1, by0, RC)
dc = ndimage.gaussian_filter(dc, 1.2)
mc = mask_of(LB.buffer(-0.002), LO3, LA3)
gen = contourpy.contour_generator(z=np.ma.masked_array(dc, ~mc), name="serial")
tcn = []
for lev in range(250, 3001, 250):
    parts = []
    for ln in gen.lines(lev):
        if len(ln) < 6: continue
        pts = [P(bx0 + (c + .5) / RC, by1 - (r + .5) / RC) for c, r in ln]
        s = LineString(pts).simplify(.25)
        cs = list(s.coords)
        if len(cs) < 3: continue
        parts.append("M" + "L".join(f"{x:.1f},{y:.1f}" for x, y in cs))
    if parts: tcn.append(f'<path class="c{lev}" d="{"".join(parts)}"/>')
tcn_svg = "".join(tcn)
print("contours", len(tcn_svg) // 1024, "KB")

# ---------------------------------------------------------------- Litani river traced on the DEM
# priority-flood fill then D8 descent from below the Qaraoun dam to the sea
RL = 1200
lx0, lx1, ly0, ly1 = 35.15, 35.95, 33.22, 33.62
dl, LO4, LA4 = dem_grid(lx0, lx1, ly1, ly0, RL)
h, w = dl.shape
filled = np.full_like(dl, np.inf); done = np.zeros(dl.shape, bool); pq = []
sea = dl <= 0.5
for r in range(h):
    for c in range(w):
        if sea[r, c] or c == 0:
            if not done[r, c]:
                filled[r, c] = dl[r, c]; done[r, c] = True; heapq.heappush(pq, (dl[r, c], r, c))
N8 = [(-1, -1), (-1, 0), (-1, 1), (0, -1), (0, 1), (1, -1), (1, 0), (1, 1)]
while pq:
    z, r, c = heapq.heappop(pq)
    for a_, b_ in N8:
        rr, cc = r + a_, c + b_
        if 0 <= rr < h and 0 <= cc < w and not done[rr, cc]:
            done[rr, cc] = True; filled[rr, cc] = max(dl[rr, cc], z + 1e-3); heapq.heappush(pq, (filled[rr, cc], rr, cc))
r, c = int((ly1 - 33.545) * RL), int((35.685 - lx0) * RL)  # just below the Qaraoun dam
path_ = []
for _ in range(20000):
    path_.append((lx0 + (c + .5) / RL, ly1 - (r + .5) / RL))
    if sea[r, c]: break
    best = None
    for a_, b_ in N8:
        rr, cc = r + a_, c + b_
        if 0 <= rr < h and 0 <= cc < w:
            drop = (filled[r, c] - filled[rr, cc]) / math.hypot(a_, b_)
            if best is None or drop > best[0]: best = (drop, rr, cc)
    r, c = best[1], best[2]
litani = LineString(path_).simplify(0.0008)
lit_c = [[round(x, 4), round(y, 4)] for x, y in litani.coords]
print("litani", len(path_), "steps, mouth", lit_c[-1])

# South-of-the-Litani zone (UNSCR 1701 area, approximate): Lebanon south of the river; upstream of
# going upstream from the mouth, the line follows the river up to latitude ZN (north of Hasbaya),
# then runs due east to the Syrian border.
ZN = 33.45
up = []
for x, y in lit_c[::-1]:
    up.append((x, y))
    if y >= ZN: break
cut = LineString([(35.0, lit_c[-1][1])] + up + [(36.2, up[-1][1])])
south = None
for piece in split(LB, cut).geoms:
    if piece.representative_point().y < 33.3: south = piece if south is None else south.union(piece)
t, c = rnd(south.simplify(0.0006), 4)
zone = {"t": t, "c": c}

# ---- three control categories (all approximate; edit the inputs below, not the output)
#   gov = Lebanese government (the legitimate state), hou = Hezbollah influence areas, idf = Israeli army positions
from shapely.geometry import box
from shapely.ops import polylabel
def km2(g):
    if g.is_empty: return 0.0
    t = 0.0
    for q in getattr(g, "geoms", [g]):
        t += q.area * 111.32 * math.cos(math.radians(q.centroid.y)) * 110.574
    return t
# Israeli army positions: NOT drawn from memory. Sources disagree (2025 five-hill lists differ; 2026 reports describe a
# wider "buffer zone"). Entries must come from the admin panel with a date and a source, so the list starts empty.
idf = []
idf_z = Polygon()
bek = unary_union([g for n, g in GOV if n in ("Beqaa", "Bekaa", "Baalbek-Hermel", "Baalbek-El Hermel")])
baalbek_hermel = bek.intersection(box(35.8, 33.97, 37.0, 34.8)) if not bek.is_empty else Polygon()
dahiyeh = box(35.47, 33.82, 35.55, 33.875).intersection(LB)
hzb_z = unary_union([south, baalbek_hermel, dahiyeh]).difference(idf_z).buffer(0)
gov_z = LB.difference(hzb_z).difference(idf_z).buffer(0)
gstat, share = {}, {}
for n, g in GOV:
    a = km2(g); big = max(getattr(g, "geoms", [g]), key=lambda q: q.area)
    lp = polylabel(big, 0.002)
    gstat[n] = {"a": int(round(a)), "p": [round(lp.x, 3), round(lp.y, 3)]}
    ph = round(km2(g.intersection(hzb_z)) / a * 100, 1) if a else 0
    pi = round(km2(g.intersection(idf_z)) / a * 100, 1) if a else 0
    share[n] = [ph, round(100 - ph - pi, 1), pi]          # [Hezbollah, government, Israeli army]
def zj(g):
    if g.is_empty: return {"t": "Polygon", "c": []}
    t, c = rnd(g.simplify(0.0004), 4); return {"t": t, "c": c}
CTRL = {"hou": zj(hzb_z), "gov": zj(gov_z), "idf": zj(idf_z), "gstat": gstat, "share": share,
        "total": {"hou": int(round(km2(hzb_z))), "gov": int(round(km2(gov_z))), "idf": int(round(km2(idf_z)))}}
print("areas", CTRL["total"], {k: v["a"] for k, v in gstat.items()})

CITIES = [["بيروت", 35.495, 33.888, 1], ["طرابلس", 35.835, 34.437, 1], ["صيدا", 35.371, 33.561, 1],
          ["صور", 35.196, 33.271, 1], ["النبطية", 35.484, 33.378, 1], ["زحلة", 35.902, 33.846, 1],
          ["بعلبك", 36.205, 34.006, 1], ["حلبا", 36.080, 34.543, 1], ["جونية", 35.617, 33.981, 2],
          ["جبيل", 35.648, 34.123, 2], ["البترون", 35.659, 34.255, 2], ["زغرتا", 35.889, 34.398, 2],
          ["الهرمل", 36.385, 34.394, 2], ["عرسال", 36.420, 34.180, 2], ["بعبدا", 35.544, 33.834, 2],
          ["عاليه", 35.608, 33.807, 2], ["بيت الدين", 35.580, 33.695, 2], ["جزين", 35.584, 33.543, 2],
          ["مرجعيون", 35.592, 33.360, 2], ["الخيام", 35.611, 33.329, 2], ["بنت جبيل", 35.433, 33.120, 2],
          ["حاصبيا", 35.687, 33.398, 2], ["راشيا", 35.843, 33.501, 2], ["شتورة", 35.856, 33.826, 2],
          ["الناقورة", 35.135, 33.118, 2], ["القبيات", 36.280, 34.570, 2]]
for nm, lo, la, _ in CITIES:
    if not LB.buffer(0.01).contains(Point(lo, la)): print("CITY OUTSIDE LEBANON:", nm)

json.dump({"src": SRC, "frame": {"X0": X0, "X1": X1, "Y1": Y1, "YB": YB, "LAT0d": 34},
           "GEO": {"lb": geo_lb, "nb": geo_nb}, "AR": {n: AR.get(n, n) for n, _ in GOV},
           "TERR": {"eg": eg_uri, "egr": EGR, "ex0": X0, "ey1": Y1, "gst": gst, "peaks": peaks},
           "terr": {"uri": terr_uri, "box": terr_box}, "tcn": tcn_svg,
           "CTRL": CTRL, "ZONE": { "litani": lit_c, "idf": idf}, "CITIES": CITIES},
          open(OUT, "w"), ensure_ascii=False, separators=(",", ":"))
print("wrote", OUT, os.path.getsize(OUT) // 1024, "KB; boundaries:", SRC)

# ---- files for the server-side geocoder (countries/lebanon/scripts): governorate polygons + seed places
SCR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts")
gj = {}
for n, g in GOV:
    t, c = rnd(g.simplify(0.002), 3); gj[AR.get(n, n)] = {"t": t, "c": c}
json.dump(gj, open(os.path.join(SCR, "gov.json"), "w"), ensure_ascii=False, separators=(",", ":"))
json.dump([[c[0], c[2], c[1], "seed"] for c in CITIES], open(os.path.join(SCR, "seed_places.json"), "w"), ensure_ascii=False)
print("wrote gov.json / seed_places.json")
