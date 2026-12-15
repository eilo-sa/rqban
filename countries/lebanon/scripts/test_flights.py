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
print("flights checks:", "FAIL %d" % bad if bad else "all pass"); sys.exit(1 if bad else 0)
