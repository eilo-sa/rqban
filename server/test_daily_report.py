import os, sys, json, tempfile
from datetime import datetime, timezone
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import daily_report as D, findings as F
ok = bad = 0
def chk(n, c):
    global ok, bad
    print("ok  " if c else "FAIL", n); ok += c; bad += (not c)
w = tempfile.mkdtemp(); os.makedirs(os.path.join(w, "lebanon"))
t0 = datetime(2026, 12, 13, 10, tzinfo=timezone.utc).timestamp()
iss = [{"sev": "med", "area": "location", "msg": "pin is 8 km off", "ref": "a1"}]
F.update("yemen", iss, os.path.join(w, "findings.json"), t0, checked=10)
for k in range(1, 4): F.update("yemen", [], os.path.join(w, "findings.json"), t0 + 600 * k, checked=10)
F.update("lebanon", [{"sev": "high", "area": "icons", "msg": "icon wrong", "ref": "b"}], os.path.join(w, "lebanon", "findings.json"), t0, checked=5)
txt = D.build(D.ledgers(w, ["lebanon"]), "2026-12-13", "2026-12-12")
print(txt)
chk("both rooms in the summary", "اليمن" in txt and "لبنان" in txt)
chk("accuracy computed (39 of 40 events clean)", "97.5%" in txt)
chk("closed and fix time reported", "أُغلقت: 1" in txt and "متوسط زمن الإصلاح: 30 دقيقة" in txt)
chk("open high finding listed", "icon wrong" in txt and "جسيم 1" in txt)
chk("not due before 03:05Z", D.due(datetime(2026, 12, 14, 3, 0, tzinfo=timezone.utc), "") is None)
chk("due after, for yesterday", D.due(datetime(2026, 12, 14, 3, 6, tzinfo=timezone.utc), "") == "2026-12-13")
chk("never twice", D.due(datetime(2026, 12, 14, 9, 0, tzinfo=timezone.utc), "2026-12-13") is None)
print("ok", ok, "fail", bad); sys.exit(1 if bad else 0)
