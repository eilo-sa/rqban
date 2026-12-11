#!/usr/bin/env python3
"""Daily arrivals/departures at Yemen's airports from the Flightradar24 API (flight-summary).
Writes airports.json: flights touching Yemeni airports over the last 8 days, with origin and
destination, takeoff/landing times; real flown tracks for Sanaa flights (40 credits each).
Budget: share FR24_AIRPORTS_SHARE (default 0.2) of FR24_MONTHLY_CREDITS, spread over the month."""
import json, os, sys, time, urllib.request, urllib.parse, urllib.error
from datetime import datetime, timedelta, timezone
OUT = "airports.json"
YE = {  # ICAO: IATA, Arabic name, lat, lon
    "OYSN": ("SAH", "مطار صنعاء", 15.4763, 44.2197), "OYAA": ("ADE", "مطار عدن", 12.8295, 45.0288),
    "OYSY": ("GXF", "مطار سيئون", 15.9661, 48.7883), "OYRN": ("RIY", "مطار الريان · المكلا", 14.6626, 49.3750),
    "OYSQ": ("SCT", "مطار سقطرى", 12.6307, 53.9058), "OYGD": ("AAY", "مطار الغيضة", 16.1917, 52.1750),
    "OYTZ": ("TAI", "مطار تعز", 13.6859, 44.1391), "OYHD": ("HOD", "مطار الحديدة", 14.7530, 42.9763)}
TRACK_AP = set((os.environ.get("FR24_TRACK_AIRPORTS") or "OYSN").split(","))
KEEP_DAYS = 8
DB0 = {  # common foreign airports: IATA -> lat, lon, Arabic name
    "JED": (21.6796, 39.1565, "جدة"), "RUH": (24.9576, 46.6988, "الرياض"), "DMM": (26.4712, 49.7979, "الدمام"),
    "MED": (24.5534, 39.7051, "المدينة المنورة"), "AHB": (18.2404, 42.6566, "أبها"), "GIZ": (16.9011, 42.5858, "جازان"),
    "EAM": (17.6114, 44.4192, "نجران"), "SHW": (17.4669, 47.1214, "شرورة"), "TIF": (21.4834, 40.5443, "الطائف"),
    "CAI": (30.1219, 31.4056, "القاهرة"), "AMM": (31.7226, 35.9932, "عمّان"), "JIB": (11.5473, 43.1595, "جيبوتي"),
    "ADD": (8.9779, 38.7993, "أديس أبابا"), "DXB": (25.2532, 55.3657, "دبي"), "AUH": (24.4330, 54.6511, "أبوظبي"),
    "SHJ": (25.3286, 55.5172, "الشارقة"), "MCT": (23.5933, 58.2844, "مسقط"), "SLL": (17.0387, 54.0913, "صلالة"),
    "DOH": (25.2731, 51.6081, "الدوحة"), "KWI": (29.2266, 47.9689, "الكويت"), "BAH": (26.2708, 50.6336, "البحرين"),
    "BEY": (33.8209, 35.4884, "بيروت"), "IST": (41.2753, 28.7519, "إسطنبول"), "KRT": (15.5895, 32.5532, "الخرطوم"),
    "PZU": (19.4336, 37.2341, "بورتسودان"), "BOM": (19.0896, 72.8656, "مومباي"), "DEL": (28.5562, 77.1000, "دلهي"),
    "KUL": (2.7456, 101.7099, "كوالالمبور"), "NBO": (-1.3192, 36.9278, "نيروبي"), "MGQ": (2.0144, 45.3047, "مقديشو"),
    "HGA": (9.5182, 44.0888, "هرجيسا"), "BBO": (10.3892, 44.9411, "بربرة"), "ASM": (15.2919, 38.9107, "أسمرة"),
    "SAH": (15.4763, 44.2197, "صنعاء"), "ADE": (12.8295, 45.0288, "عدن"), "GXF": (15.9661, 48.7883, "سيئون"),
    "RIY": (14.6626, 49.3750, "المكلا"), "SCT": (12.6307, 53.9058, "سقطرى"), "AAY": (16.1917, 52.1750, "الغيضة"),
    "TAI": (13.6859, 44.1391, "تعز"), "HOD": (14.7530, 42.9763, "الحديدة")}

def iso(d): return d.strftime("%Y-%m-%dT%H:%M:%S")

def main():
    key = os.environ.get("FR24_API_KEY", "").strip()
    if not key: print("airports: no FR24_API_KEY"); return
    from budget import allow, spend
    monthly = int(int(os.environ.get("FR24_MONTHLY_CREDITS") or 30000) * float(os.environ.get("FR24_AIRPORTS_SHARE") or 0.2))
    ok, info = allow("fr24ap", monthly, float(os.environ.get("FR24_AP_MIN_EVERY") or 60), 30)
    print("airports:", info)
    if not ok and os.environ.get("GITHUB_EVENT_NAME") != "workflow_dispatch": return
    H = {"Accept": "application/json", "Accept-Version": "v1", "Authorization": "Bearer " + key, "User-Agent": "rqban-feed/1.0"}
    used = [0]
    def call(path, **q):
        u = "https://fr24api.flightradar24.com/api/" + path + ("?" + urllib.parse.urlencode(q) if q else "")
        for i in range(3):
            try:
                r = urllib.request.urlopen(urllib.request.Request(u, headers=H), timeout=40)
                used[0] += int(r.headers.get("x-fr24-credits-consumed") or 0)
                return json.load(r)
            except urllib.error.HTTPError as e:
                if e.code == 429 and i < 2: time.sleep(12); continue
                print("fr24", path, e.code, e.read()[:200]); return None
        return None
    try: st = json.load(open(OUT, encoding="utf-8"))
    except Exception: st = {}
    db = st.get("db_extra") or {}
    fl = {f["fid"]: f for f in st.get("fl", [])}
    now = datetime.now(timezone.utc)
    last = st.get("last")
    frm = now - timedelta(hours=30) if not last else min(datetime.fromisoformat(last.replace("Z", "+00:00")) - timedelta(hours=3), now - timedelta(hours=3))
    frm = max(frm, now - timedelta(days=KEEP_DAYS))
    d = call("flight-summary/full", flight_datetime_from=iso(frm), flight_datetime_to=iso(now),
             airports="both:" + ",".join(YE), limit=1000)
    if d is None: spend("fr24ap", used[0]); return
    L = d.get("data") or []
    for x in L:
        f = fl.get(x["fr24_id"], {})
        f.update({"fid": x["fr24_id"], "fl": x.get("flight") or "", "cs": (x.get("callsign") or "").strip(),
                  "op": x.get("operating_as") or x.get("painted_as") or "", "t": x.get("type") or "", "r": x.get("reg") or "",
                  "cat": x.get("category") or "", "o": x.get("orig_icao") or "", "oi": x.get("orig_iata") or "",
                  "d": x.get("dest_icao_actual") or x.get("dest_icao") or "", "di": x.get("dest_iata_actual") or x.get("dest_iata") or "",
                  "dp": x.get("dest_icao") or "", "tko": x.get("datetime_takeoff"), "lnd": x.get("datetime_landed"),
                  "fs": x.get("first_seen"), "ls": x.get("last_seen"), "end": bool(x.get("flight_ended")),
                  "km": round(x.get("actual_distance") or 0), "sec": x.get("flight_time") or 0})
        fl[x["fr24_id"]] = f
    # real flown tracks (expensive): only flights touching TRACK_AP, once each, after they ended
    n = 0
    for f in sorted(fl.values(), key=lambda f: f.get("fs") or "", reverse=True):
        if n >= 4: break
        if f.get("trk") or not f.get("end") or not ({f.get("o"), f.get("d")} & TRACK_AP): continue
        time.sleep(7)
        tr = call("flight-tracks", flight_id=f["fid"]); n += 1
        pts = (tr[0].get("tracks") if isinstance(tr, list) and tr else None) or []
        if pts:
            step = max(1, len(pts) // 110)
            keep = pts[::step] + ([pts[-1]] if (len(pts) - 1) % step else [])
            f["trk"] = [[round(p["lon"], 3), round(p["lat"], 3)] for p in keep]
        else: f["trk"] = []
    # coordinates for airports not in the built-in table (cached)
    codes = {c for f in fl.values() for c in (f.get("oi"), f.get("di")) if c} - set(DB0) - set(db)
    for c in list(codes)[:4]:
        icao = next((f["o"] if f.get("oi") == c else f["d"] for f in fl.values() if c in (f.get("oi"), f.get("di"))), "")
        if not icao: continue
        time.sleep(7)
        a = call(f"static/airports/{icao}/full")
        if a and a.get("lat") is not None:
            db[c] = [round(a["lat"], 4), round(a["lon"], 4), a.get("city") or a.get("name") or c]
        else: db[c] = None
    cut = iso(now - timedelta(days=KEEP_DAYS))
    keep = [f for f in fl.values() if (f.get("fs") or f.get("tko") or "") >= cut]
    keep.sort(key=lambda f: f.get("tko") or f.get("fs") or "", reverse=True)
    spend("fr24ap", used[0])
    out = {"updated": now.strftime("%Y-%m-%dT%H:%M:%SZ"), "last": iso(now) + "Z", "source": "Flightradar24",
           "ap": {k: {"iata": v[0], "n": v[1], "lat": v[2], "lon": v[3]} for k, v in YE.items()},
           "db": {**{k: list(v) for k, v in DB0.items()}, **{k: v for k, v in db.items() if v}}, "fl": keep}
    out["db_extra"] = db
    json.dump(out, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    by = {}
    for f in keep: by[f.get("o")] = by.get(f.get("o"), 0) + 1; by[f.get("d")] = by.get(f.get("d"), 0) + 1
    print(f"airports: window {iso(frm)}..{iso(now)} got {len(L)} · kept {len(keep)} · tracks +{n} · credits {used[0]} ·",
          {k: by.get(k, 0) for k in YE})

if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    main()
