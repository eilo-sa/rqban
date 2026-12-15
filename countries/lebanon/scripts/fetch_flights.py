#!/usr/bin/env python3
"""Real aircraft over Lebanon and the eastern Mediterranean from adsb.lol (free community ADS-B). Writes flights.json.
Only aircraft that broadcast their position appear: most Israeli combat jets and drones switch it off.
Military: only Israeli military aircraft are kept (ICAO block 738000-73FFFF); other military aircraft, coalition
air-force callsigns and anything inside Saudi territory are never written."""
import json, os, re, sys, time, urllib.request
from datetime import datetime, timezone
from ksa import in_ksa, COALITION_AF
OUT = "flights.json"
BOX = (32.9, 34.9, 34.6, 36.9)   # lat min/max, lon min/max: Lebanon, its waters and a thin margin around it
PTS = [(33.9, 35.8)]             # one 150 nm query covers the box
CARGO = ("FDX", "UPS", "GTI", "CLX", "BOX", "ABW", "CKS", "SQC", "QTR9", "ETH8", "SVA9", "MPH", "ICV", "CAO", "DHK", "DHX", "MSX")
def israeli(hexid):
    try: return 0x738000 <= int(hexid, 16) <= 0x73FFFF
    except Exception: return False
def shown(a):
    cs = (a.get("id") or "").upper()
    if a["k"] == "mil" and not israeli(a["hex"]): return False
    return not cs.startswith(COALITION_AF) and not in_ksa(a["lat"], a["lon"])
def inside(a):
    return a.get("lat") is not None and BOX[0] <= a["lat"] <= BOX[1] and BOX[2] <= a["lon"] <= BOX[3]
def get(u):
    r = urllib.request.Request(u, headers={"User-Agent": "rqban-feed/1.0"})
    return json.load(urllib.request.urlopen(r, timeout=25))
def convert(raw):
    ac = []
    for a in raw:
        cs = (a.get("flight") or "").strip()
        alt = a.get("alt_baro"); alt = 0 if alt == "ground" or alt is None else int(alt)
        mil = bool((a.get("dbFlags") or 0) & 1)
        k = "mil" if mil else "cargo" if cs.startswith(CARGO) or (a.get("t") or "").endswith("F") else "civ"
        ac.append({"id": cs or a.get("r") or a["hex"].upper(), "hex": a["hex"], "r": a.get("r") or "", "t": a.get("t") or "", "k": k,
                   "lat": round(a["lat"], 4), "lon": round(a["lon"], 4), "alt": alt, "kt": round(a.get("gs") or 0),
                   "trk": round(a.get("track") or a.get("true_heading") or 0), "gnd": alt == 0})
    ac = [a for a in ac if shown(a)]
    ac.sort(key=lambda x: (x["k"] != "mil", x["id"]))
    return ac
# ---------------------------------------------------------------- Beirut airport: arrivals / departures seen from the same free feed
AP_OUT = "airports.json"
AP = {"OLBA": {"iata": "BEY", "n": "مطار رفيق الحريري الدولي · بيروت", "lat": 33.8209, "lon": 35.4884}}
DB = {  # IATA -> lat, lon, Arabic name (route lines and names; an unknown code is shown as its code, with no line)
    "BEY": (33.8209, 35.4884, "بيروت"), "IST": (41.2753, 28.7519, "إسطنبول"), "SAW": (40.8986, 29.3092, "إسطنبول صبيحة"),
    "CDG": (49.0097, 2.5479, "باريس"), "ORY": (48.7262, 2.3652, "باريس أورلي"), "LHR": (51.4700, -0.4543, "لندن"),
    "FRA": (50.0379, 8.5622, "فرانكفورت"), "ATH": (37.9364, 23.9445, "أثينا"), "LCA": (34.8751, 33.6249, "لارنكا"),
    "AMM": (31.7226, 35.9932, "عمّان"), "CAI": (30.1219, 31.4056, "القاهرة"), "DXB": (25.2532, 55.3657, "دبي"),
    "AUH": (24.4330, 54.6511, "أبوظبي"), "SHJ": (25.3286, 55.5172, "الشارقة"), "DOH": (25.2731, 51.6081, "الدوحة"),
    "KWI": (29.2266, 47.9689, "الكويت"), "BAH": (26.2708, 50.6336, "البحرين"), "MCT": (23.5933, 58.2844, "مسقط"),
    "JED": (21.6796, 39.1565, "جدة"), "RUH": (24.9576, 46.6988, "الرياض"), "DMM": (26.4712, 49.7979, "الدمام"),
    "MED": (24.5534, 39.7051, "المدينة المنورة"), "BGW": (33.2625, 44.2346, "بغداد"), "NJF": (31.9897, 44.4043, "النجف"),
    "EBL": (36.2376, 43.9632, "أربيل"), "FCO": (41.8003, 12.2389, "روما"), "MXP": (45.6306, 8.7281, "ميلانو"),
    "BRU": (50.9014, 4.4844, "بروكسل"), "GVA": (46.2381, 6.1089, "جنيف"), "ADD": (8.9779, 38.7993, "أديس أبابا")}
BEY = (33.8209, 35.4884)
KEEP_DAYS = 8
def _km(la, lo, lb, lob):
    import math
    return math.hypot((la - lb) * 111.32, (lo - lob) * 111.32 * math.cos(math.radians(la)))
def routes(cs_list):
    """adsb.lol's free route lookup (callsign -> scheduled airports); unknown stays unknown"""
    out = {}
    if not cs_list: return out
    try:
        body = json.dumps({"planes": [{"callsign": c, "lat": BEY[0], "lng": BEY[1]} for c in cs_list]}).encode()
        r = urllib.request.Request("https://api.adsb.lol/api/0/routeset", data=body, headers={"Content-Type": "application/json", "User-Agent": "rqban-feed/1.0"})
        for x in json.load(urllib.request.urlopen(r, timeout=20)) or []:
            ic = (x.get("airport_codes") or "").split("-"); ia = (x.get("_airport_codes_iata") or "").split("-")
            if len(ic) >= 2 and "unknown" not in (x.get("airport_codes") or "").lower(): out[(x.get("callsign") or "").strip()] = (ic, ia if len(ia) == len(ic) else [""] * len(ic))
    except Exception as e: print("routes fail", str(e)[:80])
    return out
def airports(ac, now_dt, path=AP_OUT, lookup=routes):
    """an aircraft seen twice within 12 km of Beirut airport below 6000 ft: climbing = departure, descending / landing = arrival"""
    try: st = json.load(open(path, encoding="utf-8"))
    except Exception: st = {}
    trk = st.get("trk") or {}; fl = st.get("fl") or []; nowts = int(now_dt.timestamp()); iso = now_dt.strftime("%Y-%m-%dT%H:%M:%SZ")
    new = []
    for a in ac:
        if a["k"] == "mil": continue
        d = _km(a["lat"], a["lon"], *BEY); p = trk.get(a["hex"])
        cur = {"cs": a["id"], "alt": a["alt"], "gnd": a["gnd"], "d": round(d, 1), "ts": nowts}
        if d <= 30: trk[a["hex"]] = cur
        if not p or nowts - p["ts"] > 360 or d > 12 or a["alt"] > 6000: continue
        diff = a["alt"] - p["alt"]
        dirn = "d" if (p["gnd"] or diff > 200) and not a["gnd"] and diff > 0 else "a" if (a["gnd"] and not p["gnd"]) or diff < -200 else None
        if not dirn: continue
        if any(f.get("hex") == a["hex"] and f.get("dir") == dirn and nowts - f.get("_ts", 0) < 3 * 3600 for f in fl): continue
        f = {"fid": "%s-%s-%d" % (a["hex"], dirn, nowts), "hex": a["hex"], "dir": dirn, "_ts": nowts, "fl": a["id"], "cs": a["id"], "op": re.sub(r"\d.*$", "", a["id"])[:3] if re.match(r"^[A-Z]{3}\d", a["id"]) else "",
             "t": a.get("t", ""), "r": a.get("r", ""), "o": "OLBA" if dirn == "d" else "", "oi": "BEY" if dirn == "d" else "", "d": "OLBA" if dirn == "a" else "", "di": "BEY" if dirn == "a" else "",
             "dp": "", "tko": iso if dirn == "d" else None, "lnd": iso if dirn == "a" else None, "fs": iso, "ls": iso, "end": dirn == "a"}
        fl.append(f); new.append(f)
    rt = lookup(sorted({f["cs"] for f in new if re.match(r"^[A-Z]{3}\d", f["cs"] or "")}))
    for f in new:
        r = rt.get(f["cs"])
        if not r: continue
        ic, ia = r
        if f["dir"] == "d" and "OLBA" in ic[:-1]: i = ic.index("OLBA"); f["d"], f["di"] = ic[i + 1], ia[i + 1]
        if f["dir"] == "a" and "OLBA" in ic[1:]: i = len(ic) - 1 - ic[::-1].index("OLBA"); f["o"], f["oi"] = ic[i - 1], ia[i - 1]
    cut = nowts - KEEP_DAYS * 86400
    fl = [f for f in fl if f.get("_ts", 0) > cut]
    trk = {h: v for h, v in trk.items() if nowts - v["ts"] < 1800}
    db = {k: list(v) for k, v in DB.items()}
    doc = {"updated": iso, "last": iso, "source": "adsb.lol", "ap": AP, "db": db, "fl": fl, "trk": trk}
    tmp = path + ".tmp"; json.dump(doc, open(tmp, "w", encoding="utf-8"), ensure_ascii=False); os.replace(tmp, path)
    return new

if __name__ == "__main__":
    seen, ok = {}, 0
    for la, lo in PTS:
        u = f"https://api.adsb.lol/v2/point/{la}/{lo}/150"
        try:
            for a in get(u).get("ac", []):
                if inside(a) and a.get("seen_pos", a.get("seen", 0)) < 120: seen[a["hex"]] = a
            ok += 1
        except Exception as e:
            print("fail", u, e)
    if not ok:
        print("all requests failed; keep old"); sys.exit(0)
    ac = convert(seen.values())
    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    tmp = OUT + ".tmp"
    json.dump({"updated": now, "source": "adsb.lol", "n": len(ac), "ac": ac}, open(tmp, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    os.replace(tmp, OUT)
    try: nap = airports(ac, datetime.now(timezone.utc))
    except Exception as e: nap = []; print("airports fail", str(e)[:80])
    print("saved", len(ac), "mil", sum(x["k"] == "mil" for x in ac), "airport moves", len(nap))
