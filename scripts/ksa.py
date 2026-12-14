"""Saudi territory guard: no map point may fall inside the Kingdom (land, islands or territorial waters).
Saudi Ministry of Interior: publishing locations of interceptions / impact sites inside the Kingdom is prohibited,
so every feed drops such points before saving. Zone = a box over southern Saudi land and its Red Sea waters
(median line with Eritrea/Sudan, Oman border in the east) minus Yemen's own governorate outlines (gov.json)."""
import json, os

_G = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "gov.json")))
# lon, lat; south edge cuts through Yemen on purpose (Yemen is subtracted below)
ZONE = [(41.0, 16.35), (52.0, 16.35), (52.0, 19.0), (55.7, 22.7), (56.5, 32.5), (34.4, 32.5), (34.4, 28.0),
        (38.4, 22.0), (39.6, 20.0), (40.6, 17.5), (41.0, 16.35)]

def _ring(x, y, r):
    ins = False; j = len(r) - 1
    for i in range(len(r)):
        xi, yi = r[i]; xj, yj = r[j]
        if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi + 1e-12) + xi: ins = not ins
        j = i
    return ins

def in_yemen(lat, lon):
    for mp in _G.values():
        for poly in mp:
            if _ring(lon, lat, poly[0]) and not any(_ring(lon, lat, h) for h in poly[1:]): return True
    return False

def in_ksa(lat, lon):
    try: lat, lon = float(lat), float(lon)
    except (TypeError, ValueError): return False
    return _ring(lon, lat, ZONE) and not in_yemen(lat, lon)

# air forces of the Kingdom and coalition partners (ICAO callsign prefixes) - never shown even if not flagged military
COALITION_AF = ("RSF", "RSAF", "UAF", "KAF", "QAF", "BAH", "RJZ", "ASY", "RFR", "SHF")
