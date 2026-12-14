import os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import findings as F
p = os.path.join(tempfile.mkdtemp(), "f.json"); ok = 0; bad = 0
def chk(n, c):
    global ok, bad
    print(("ok  " if c else "FAIL"), n); ok += c; bad += (not c)
a = {"sev": "high", "area": "events", "msg": "pin is 55 km off", "ref": "x1"}
s = F.update("yemen", [a], p, 1000); chk("new finding opens", s["open"] == 1 and s["open_high"] == 1)
s = F.update("yemen", [dict(a, msg="pin is 12 km off")], p, 1100); chk("numbers do not create a second record", s["open"] == 1)
for t in (1200, 1300): s = F.update("yemen", [], p, t)
chk("still open after 2 clean runs", s["open"] == 1)
s = F.update("yemen", [], p, 1400); chk("closed after 3 clean runs", s["open"] == 0 and s["closed"] == 1)
s = F.update("yemen", [a], p, 1500); chk("same problem returning is flagged recurring", s["open"] == 1 and s["recurring"] == 1)
s = F.update("lebanon", [], p, 1600); chk("another country's audit does not touch yemen records", s["open"] == 1)
import json; d = json.load(open(p)); chk("daily counters kept", d["days"] and d["days"][next(iter(d["days"]))]["yemen"]["runs"] >= 6)
print("ok", ok, "fail", bad); sys.exit(1 if bad else 0)
