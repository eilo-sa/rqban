#!/usr/bin/env python3
"""Real aircraft over Yemen / Red Sea / Gulf of Aden. Writes flights.json.
With secret FR24_API_KEY: Flightradar24 API (paid, covers the region), within a monthly credit
budget (FR24_MONTHLY_CREDITS, default 30000 = Explorer; FR24_MIN_EVERY minutes, default 10).
Without it: adsb.lol (free community ADS-B, but no receivers in this region)."""
import json, os, sys, time, urllib.request, urllib.parse, urllib.error
from datetime import datetime, timezone
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ksa import in_ksa, COALITION_AF
OUT = "flights.json"
def shown(a):
    """Military aircraft are never shown (coalition operations must not be exposed), nor any aircraft inside Saudi territory."""
    cs = (a.get("cs") or a.get("id") or "").upper(); op = (a.get("op") or "").upper()
    return a["k"] != "mil" and not cs.startswith(COALITION_AF) and not op.startswith(COALITION_AF) and not in_ksa(a["lat"], a["lon"])
# Yemen's own airspace only: land + territorial waters (~12 nm = 0.2 deg margin around the governorate outlines).
# A tight box keeps each paid call tiny (credits are charged per aircraft returned), so it can run far more often.
_G = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "gov.json")))
def _ring(x, y, r):
    ins = False; j = len(r) - 1
    for i in range(len(r)):
        xi, yi = r[i]; xj, yj = r[j]
        if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi + 1e-12) + xi: ins = not ins
        j = i
    return ins
def _in(lon, lat):
    for mp in _G.values():
        for poly in mp:
            if _ring(lon, lat, poly[0]) and not any(_ring(lon, lat, h) for h in poly[1:]): return True
    return False
_xs = [pt[0] for mp in _G.values() for poly in mp for pt in poly[0]]; _ys = [pt[1] for mp in _G.values() for poly in mp for pt in poly[0]]
MARGIN = 0.2
BOX = (round(min(_ys) - MARGIN, 2), round(max(_ys) + MARGIN, 2), round(min(_xs) - MARGIN, 2), round(max(_xs) + MARGIN, 2))  # lat min/max, lon min/max
def near(lat, lon):
    return any(_in(lon + dx, lat + dy) for dy in (-MARGIN, 0, MARGIN) for dx in (-MARGIN, 0, MARGIN))
PTS = [(15.5, 45.5), (13.0, 44.0), (18.5, 41.0), (15.5, 50.0), (16.5, 53.5), (19.5, 44.5)]
CARGO = ("FDX", "UPS", "GTI", "CLX", "BOX", "ABW", "CKS", "SQC", "QTR9", "ETH8", "SVA9", "MPH", "ICV", "CAO", "DHK", "DHX", "MSX")
def _ts(a):
    """epoch seconds of the aircraft's own last position report (so the map can extrapolate from the real time, not from our fetch time)"""
    v = a.get("timestamp") or a.get("ts")
    try:
        if isinstance(v, (int, float)): return int(v)
        return int(datetime.fromisoformat(str(v).replace("Z", "+00:00")).timestamp())
    except Exception: return 0
def get(u):
    r = urllib.request.Request(u, headers={"User-Agent": "rqban-feed/1.0"})
    return json.load(urllib.request.urlopen(r, timeout=25))
def fr24():
    from budget import allow, spend
    key = os.environ["FR24_API_KEY"].strip()
    share = float(os.environ.get("FR24_AIRPORTS_SHARE") or 0.2)
    ok, info = allow("fr24", int(int(os.environ.get("FR24_MONTHLY_CREDITS") or 30000) * (1 - share)), float(os.environ.get("FR24_MIN_EVERY") or 2), 60)
    print("fr24:", info)
    if not ok and os.environ.get("FEEDS_FORCE") != "1": sys.exit(0)
    H = {"Accept": "application/json", "Accept-Version": "v1", "Authorization": "Bearer " + key, "User-Agent": "rqban-feed/1.0"}
    bounds = f"{BOX[1]},{BOX[0]},{BOX[2]},{BOX[3]}"  # north,south,west,east
    used = [0]; lim_rej = [False]
    def call(path, **q):
        base = "https://fr24api.flightradar24.com/api/live/flight-positions/" + path + "?"
        try:  # ask for every aircraft in the area (the API default returns only the first 20)
            r = urllib.request.urlopen(urllib.request.Request(base + urllib.parse.urlencode({"bounds": bounds, "limit": 400, **q}), headers=H), timeout=30)
        except urllib.error.HTTPError as e:
            if e.code != 400: raise
            print("limit param rejected, retrying without"); lim_rej[0] = True; r = urllib.request.urlopen(urllib.request.Request(base + urllib.parse.urlencode({"bounds": bounds, **q}), headers=H), timeout=30)
        used[0] += int(r.headers.get("x-fr24-credits-consumed") or 0)
        return json.load(r).get("data") or []
    try:
        full = call("full")
    except urllib.error.HTTPError as e:
        print("fr24 error", e.code, e.read()[:300]); sys.exit(0)
    time.sleep(7)
    try: mil = {a["fr24_id"] for a in call("light", categories="M")}
    except Exception as e: mil = set(); print("mil query failed", e)
    inb = lambda a: BOX[0] <= (a.get("lat") or 0) <= BOX[1] and BOX[2] <= (a.get("lon") or 0) <= BOX[3] and near(a.get("lat") or 0, a.get("lon") or 0)
    raw = len(full); sample = [[round(a.get("lat") or 0, 1), round(a.get("lon") or 0, 1)] for a in full[:5]]
    full = [a for a in full if inb(a)]
    lt = []
    if not full:  # 'full' gave nothing usable for the box: fall back to the cheaper 'light' positions
        time.sleep(7)
        try: lt = [a for a in call("light") if inb(a)]
        except Exception as e: print("light query failed", e)
    spend("fr24", used[0] or (len(full) * 8 + len(lt) * 2 + 1)); print("fr24 credits", used[0])
    ac = []
    for a in full:
        cs = (a.get("callsign") or "").strip(); fl = (a.get("flight") or "").strip(); op = a.get("operating_as") or a.get("painted_as") or ""
        alt = int(a.get("alt") or 0)
        k = "mil" if a["fr24_id"] in mil else "cargo" if cs.startswith(CARGO) or op.startswith(CARGO) or (a.get("type") or "").endswith("F") else "civ"
        o, d = a.get("orig_iata") or a.get("orig_icao") or "", a.get("dest_iata") or a.get("dest_icao") or ""
        ac.append({"id": fl or cs or a.get("reg") or a["fr24_id"], "cs": cs, "hex": (a.get("hex") or a["fr24_id"]).lower(), "r": a.get("reg") or "",
                   "t": a.get("type") or "", "k": k, "op": op, "from": o, "to": d, "lat": round(a["lat"], 4), "lon": round(a["lon"], 4),
                   "alt": alt, "kt": int(a.get("gspeed") or 0), "trk": int(a.get("track") or 0), "gnd": alt <= 0, "sq": a.get("squawk") or "", "ts": _ts(a)})
    for a in lt:
        cs = (a.get("callsign") or "").strip(); alt = int(a.get("alt") or 0)
        k = "mil" if a["fr24_id"] in mil else "cargo" if cs.startswith(CARGO) else "civ"
        ac.append({"id": cs or (a.get("hex") or a["fr24_id"]).lower(), "cs": cs, "hex": (a.get("hex") or a["fr24_id"]).lower(), "r": "", "t": "", "k": k, "op": "",
                   "from": "", "to": "", "lat": round(a["lat"], 4), "lon": round(a["lon"], 4), "alt": alt, "kt": int(a.get("gspeed") or 0),
                   "trk": int(a.get("track") or 0), "gnd": alt <= 0, "sq": a.get("squawk") or "", "ts": _ts(a)})
    dbg = {"bounds": bounds, "full_raw": raw, "full_in_box": len(full), "light_in_box": len(lt), "mil_q": len(mil), "credits": used[0], "sample": sample, "maybe_default_limit": raw == 20, "limit_rejected": lim_rej[0], "truncated": lim_rej[0] and raw >= 20, "with_ts": sum(1 for x in ac if x.get("ts")), "max_pos_age_s": max([int(time.time()) - x["ts"] for x in ac if x.get("ts")] or [0])}
    return ac, dbg
if os.environ.get("FR24_API_KEY", "").strip():
    ac, dbg = fr24(); n0 = len(ac); ac = [a for a in ac if shown(a)]; dbg["hidden"] = n0 - len(ac); ac.sort(key=lambda x: (x["k"] != "mil", x["id"]))
    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    json.dump({"updated": now, "source": "Flightradar24", "n": len(ac), "dbg": dbg, "ac": ac}, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("saved", len(ac), "mil", sum(x["k"] == "mil" for x in ac)); sys.exit(0)
def inside(a):
    return a.get("lat") is not None and BOX[0] <= a["lat"] <= BOX[1] and BOX[2] <= a["lon"] <= BOX[3]
seen, ok = {}, 0
for u in [f"https://api.adsb.lol/v2/point/{la}/{lo}/250" for la, lo in PTS]:
    try:
        for a in get(u).get("ac", []):
            if inside(a) and a.get("seen_pos", a.get("seen", 0)) < 120: seen[a["hex"]] = a
        ok += 1
    except Exception as e:
        print("fail", u, e)
    time.sleep(1.2)
if not ok:
    print("all requests failed; keep old"); sys.exit(0)
ac = []
for a in seen.values():
    cs = (a.get("flight") or "").strip()
    alt = a.get("alt_baro"); alt = 0 if alt == "ground" or alt is None else int(alt)
    mil = bool((a.get("dbFlags") or 0) & 1)
    k = "mil" if mil else "cargo" if cs.startswith(CARGO) or (a.get("t") or "").endswith("F") else "civ"
    ac.append({"id": cs or a.get("r") or a["hex"].upper(), "hex": a["hex"], "r": a.get("r") or "", "t": a.get("t") or "", "k": k,
               "lat": round(a["lat"], 4), "lon": round(a["lon"], 4), "alt": alt, "kt": round(a.get("gs") or 0),
               "trk": round(a.get("track") or a.get("true_heading") or 0), "gnd": alt == 0})
ac = [a for a in ac if shown(a)]
ac.sort(key=lambda x: (x["k"] != "mil", x["id"]))
now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
json.dump({"updated": now, "source": "adsb.lol", "n": len(ac), "ac": ac}, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("saved", len(ac), "mil", sum(x["k"] == "mil" for x in ac))
