#!/usr/bin/env python3
"""Lebanon flights feed: Israeli military shown; other military, coalition callsigns and points inside the Kingdom never."""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [HERE, os.path.join(HERE, "..", "..", "..", "scripts")]
import fetch_flights as F
bad = 0
def ok(c, m):
    global bad
    if not c: bad += 1; print("FAIL", m)
raw = [
    {"hex": "738a01", "flight": "IAF123 ", "dbFlags": 1, "lat": 33.2, "lon": 35.5, "alt_baro": 15000, "gs": 300, "track": 10, "t": "C130"},
    {"hex": "ae1234", "flight": "RCH55", "dbFlags": 1, "lat": 33.5, "lon": 35.2, "alt_baro": 30000, "gs": 420, "track": 90},
    {"hex": "43c111", "flight": "RRR99", "dbFlags": 1, "lat": 33.6, "lon": 35.1, "alt_baro": 30000, "gs": 420, "track": 90},
    {"hex": "750001", "flight": "MEA301", "lat": 33.8, "lon": 35.49, "alt_baro": "ground", "gs": 0, "t": "A320"},
    {"hex": "710001", "flight": "RSF77", "lat": 34.0, "lon": 35.0, "alt_baro": 20000, "gs": 300},
    {"hex": "738b02", "flight": "ELY001", "lat": 33.0, "lon": 35.0, "alt_baro": 9000, "gs": 250, "t": "B738"},
    {"hex": "4b1abc", "flight": "FDX5", "lat": 34.2, "lon": 35.6, "alt_baro": 35000, "gs": 470, "t": "B77F"},
]
ac = F.convert(raw); ids = {a["id"]: a for a in ac}
ok("IAF123" in ids and ids["IAF123"]["k"] == "mil", "Israeli military aircraft is shown as mil")
ok("RCH55" not in ids and "RRR99" not in ids, "non-Israeli military aircraft are hidden")
ok("RSF77" not in ids, "coalition air-force callsign hidden")
ok("MEA301" in ids and ids["MEA301"]["gnd"], "civil aircraft on the ground kept")
ok("ELY001" in ids and ids["ELY001"]["k"] == "civ", "Israeli civil aircraft is civ, not mil")
ok(ids.get("FDX5", {}).get("k") == "cargo", "cargo")
ok(ac[0]["id"] == "IAF123", "military listed first")
ok(not F.shown({"k": "civ", "id": "SVA1", "hex": "710002", "lat": 24.7, "lon": 46.7}), "point inside the Kingdom hidden")
ok(F.inside({"lat": 33.9, "lon": 35.5}) and not F.inside({"lat": 31.5, "lon": 34.8}) and not F.inside({"lat": None}), "box")
ok(F.israeli("738000") and F.israeli("73ffff") and not F.israeli("740000") and not F.israeli("zz"), "ICAO block")
# Beirut airport log: a climb near the airport is a departure, a descent / touchdown an arrival; each counted once; route filled in
import tempfile, json as _j
from datetime import datetime as _dt, timezone as _tz, timedelta as _td
pth = os.path.join(tempfile.mkdtemp(), "airports.json"); t0 = _dt(2026, 12, 15, 10, 0, tzinfo=_tz.utc)
look = lambda L: {"MEA301": (["OLBA", "OMDB"], ["BEY", "DXB"]), "MEA222": (["LFPG", "OLBA"], ["CDG", "BEY"])}
P = lambda cs, h, la, lo, alt, gnd=False: {"id": cs, "hex": h, "k": "civ", "lat": la, "lon": lo, "alt": alt, "gnd": gnd, "t": "A320", "r": ""}
F.airports([P("MEA301", "750001", 33.821, 35.489, 0, True), P("MEA222", "750002", 33.90, 35.40, 3500)], t0, pth, look)
n = F.airports([P("MEA301", "750001", 33.85, 35.47, 1800), P("MEA222", "750002", 33.86, 35.45, 2200)], t0 + _td(minutes=1), pth, look)
d = {f["cs"]: f for f in n}
ok("MEA301" in d and d["MEA301"]["dir"] == "d" and d["MEA301"]["o"] == "OLBA" and d["MEA301"]["d"] == "OMDB", "climb out of Beirut = departure to Dubai")
ok("MEA222" in d and d["MEA222"]["dir"] == "a" and d["MEA222"]["d"] == "OLBA" and d["MEA222"]["o"] == "LFPG", "descent into Beirut = arrival from Paris")
n2 = F.airports([P("MEA301", "750001", 33.88, 35.45, 3500)], t0 + _td(minutes=2), pth, look)
ok(not n2, "the same departure is counted once")
n3 = F.airports([P("XYZ1", "4b0001", 34.6, 36.0, 3000)], t0 + _td(minutes=3), pth, look)
n3 = F.airports([P("XYZ1", "4b0001", 34.6, 36.0, 2000)], t0 + _td(minutes=4), pth, look)
ok(not n3, "a descent far from Beirut is not an arrival")
doc = _j.load(open(pth)); ok(len(doc["fl"]) == 2 and "OLBA" in doc["ap"] and doc["db"]["BEY"][2] == "بيروت", "airports.json shape")
print("flights checks:", "FAIL %d" % bad if bad else "all pass"); sys.exit(1 if bad else 0)
