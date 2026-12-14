"""Saudi territory guard: no point inside the Kingdom on any layer, no military aircraft or warships."""
import os, sys, json, tempfile, subprocess
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
os.environ["RQ_OFFLINE"] = "1"
tmp = tempfile.mkdtemp(); os.chdir(tmp)
from ksa import in_ksa, COALITION_AF
ok = 0; bad = 0
def check(c, msg):
    global ok, bad
    if c: ok += 1
    else: bad += 1; print("FAIL", msg)

# 1 zone: Saudi land, islands and waters are inside; Yemen (also right at the border), the open sea, Eritrea and Oman are not
for n, la, lo in [("Jazan", 16.89, 42.57), ("Najran", 17.49, 44.13), ("Dhahran al-Janub", 17.66, 43.5), ("Farasan", 16.7, 42.0),
                  ("Jazan waters", 16.6, 42.4), ("Abha", 18.2, 42.5), ("Sharurah", 17.47, 47.12), ("Riyadh", 24.7, 46.7), ("Jeddah", 21.5, 39.2)]:
    check(in_ksa(la, lo), "inside KSA: " + n)
for n, la, lo in [("Saada", 16.94, 43.76), ("Baqim", 17.18, 43.6), ("Kitaf", 17.05, 44.15), ("Haradh", 16.42, 43.06), ("Midi", 16.32, 42.8),
                  ("Hodeidah", 14.8, 42.95), ("Sanaa", 15.35, 44.2), ("Marib", 15.46, 45.32), ("Red Sea", 16.0, 41.0), ("Bab al-Mandab", 12.6, 43.4),
                  ("Eritrea", 16.5, 39.3), ("Ghaydah", 16.2, 52.18), ("Salalah", 17.0, 54.1), ("Socotra", 12.5, 53.9)]:
    check(not in_ksa(la, lo), "not KSA: " + n)
check(not in_ksa(None, 44) and not in_ksa("x", 1), "bad input -> False")

# 2 events: no Saudi place in the gazetteer, and a stored event inside the Kingdom leaves the map
import fetch_events as fe
check(all(in_ksa(la, lo) for _, n, la, lo, _ in fe.G if n in ("جازان", "نجران", "ظهران الجنوب", "خميس مشيط", "أبها", "الرياض")), "Saudi blockers sit inside the zone")
check(not any(in_ksa(la, lo) for _, n, la, lo, _ in fe.G if n not in ("جازان", "نجران", "ظهران الجنوب", "خميس مشيط", "أبها", "صامطة", "الخوبة", "شرورة", "الطوال", "جدة", "الرياض")), "every Yemeni G entry is outside the zone")
# a homonym village in Yemen must not catch a report about the Kingdom
fe._GI = {"نجران": [("نجران", 15.0, 44.0, "صنعاء", "", "geo", None)]}
for t in ["اعتراض مسيرة حوثية أطلقت باتجاه جازان", "سقوط مقذوف عسكري في نجران", "هجوم حوثي على ظهران الجنوب"]:
    p = fe.resolve(t, "air")[0]
    check(p is None or in_ksa(p[1], p[2]), "a report about the Kingdom is never moved to a Yemeni homonym: " + t)
fsrc = open(os.path.join(HERE, "fetch_events.py"), encoding="utf-8").read()
check(fsrc.count('in_ksa(e["lat"], e["lon"])') == 2, "both new and stored events pass the KSA guard before saving")

# 3 flights: military / coalition air forces / anything over the Kingdom are dropped
src = open(os.path.join(HERE, "fetch_flights.py"), encoding="utf-8").read()
ns = {"__file__": os.path.join(HERE, "fetch_flights.py")}; exec(src.split("def get(")[0].replace('OUT = "flights.json"', 'OUT = "/dev/null"'), ns)
shown = ns["shown"]
base = {"id": "IYE600", "cs": "IYE600", "op": "IYE", "k": "civ", "lat": 13.0, "lon": 45.0}
check(shown(base), "civil flight over Yemen shown")
check(not shown(dict(base, k="mil")), "military hidden")
check(not shown(dict(base, cs="RSF123", id="RSF123")), "Saudi air force callsign hidden")
check(not shown(dict(base, op="UAF")), "UAE air force operator hidden")
check(not shown(dict(base, lat=16.9, lon=42.6)), "aircraft over Jazan hidden")
check(all(c.isalpha() and c.isupper() for c in COALITION_AF), "callsign prefixes well-formed")

# 4 the page never draws military aircraft or warships, even from an old data file
page = open(os.path.join(HERE, "..", "countries", "yemen", "index.html"), encoding="utf-8").read()
check("a.k!=='mil'" in page and "s.k!=='war'" in page, "page filters mil / war")
check("['mil','عسكري / دورية'" not in page and 'k:"mil"' not in page, "no military legend item or demo military aircraft")

print("ksa ok", ok, "bad", bad)
sys.exit(1 if bad else 0)
