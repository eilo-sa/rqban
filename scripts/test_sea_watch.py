#!/usr/bin/env python3
"""sea_watch: the room's box keeps only its incidents, flags (mine / seizure / jamming) are read, and the latest weekly report is picked."""
import os, sys, json, tempfile
from datetime import datetime, timezone, timedelta
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sea_watch as W
bad = []
def chk(n, ok):
    if not ok: bad.append(n)
now = datetime.now(timezone.utc); T = lambda h: (now - timedelta(hours=h)).strftime("%Y-%m-%dT%H:%M:%SZ")
D = [{"sitecoreId": "a", "locationLatitude": 26.1, "locationLongitude": 56.6, "utcDateOfIncident": T(2), "otherDetails": "Tanker reported an explosion; suspected mine."},
     {"sitecoreId": "b", "locationLatitude": 25.3, "locationLongitude": 56.7, "utcDateOfIncident": T(30), "otherDetails": "Vessel boarded and diverted to Iranian waters."},
     {"sitecoreId": "c", "locationLatitude": 26.4, "locationLongitude": 56.2, "utcDateOfIncident": T(60), "otherDetails": "GNSS interference reported."},
     {"sitecoreId": "d", "locationLatitude": 13.0, "locationLongitude": 43.2, "utcDateOfIncident": T(3), "otherDetails": "Red Sea incident."},
     {"sitecoreId": "e", "locationLatitude": 26.0, "locationLongitude": 56.5, "utcDateOfIncident": T(24 * 60), "otherDetails": "old"}]
os.chdir(tempfile.mkdtemp())
it = W.ukmto((22.0, 30.6, 47.8, 61.5), data=D)
chk("box keeps the gulf only, 45 days", [x["id"] for x in it] == ["a", "b", "c"])
f = {x["id"]: x for x in it}
chk("mine flag", f["a"]["mine"] and not f["a"]["seized"])
chk("seizure flag", f["b"]["seized"])
chk("jamming flag", f["c"]["gnss"])
chk("file written", json.load(open("ukmto.json"))["items"][0]["id"] == "a")
m = os.path.getmtime("ukmto.json"); W.ukmto((22.0, 30.6, 47.8, 61.5), data=D)
chk("unchanged content is not rewritten", os.path.getmtime("ukmto.json") == m)
wk = W.weekly(data=[{"issueDate": "2026-12-18T10:00:00", "name": "A", "pdfUrl": "https://x/a.pdf", "productType": "Weekly Reports"},
                    {"issueDate": "2026-12-25T10:47:00", "name": "B", "pdfUrl": "https://x/b.pdf", "productType": "Weekly Reports"}, {"issueDate": "2026-12-26", "name": "no pdf"}])
wl = W.weekly(data={"productName": "20261225-UKMTO_VRA_OVERVIEW_U", "pdfUrl": "https://x/c.pdf"})
chk("latest form: date from the name", wl["date"] == "2026-12-25" and wl["url"] == "https://x/c.pdf")
wk = W.weekly(data=[{"issueDate": "2026-12-18T10:00:00", "name": "A", "pdfUrl": "https://x/a.pdf", "productType": "Weekly Reports"},
                    {"issueDate": "2026-12-25T10:47:00", "name": "B", "pdfUrl": "https://x/b.pdf", "productType": "Weekly Reports"}, {"issueDate": "2026-12-26", "name": "no pdf"}])
chk("latest weekly report", wk["name"] == "B" and wk["date"] == "2026-12-25" and json.load(open("weekly.json"))["url"] == "https://x/b.pdf")
rows = [{"date": (datetime(2025, 1, 1) + timedelta(days=i)).strftime("%Y-%m-%d"), "n_total": 100 if i < 400 else 40, "n_tanker": 40, "n_container": 20, "n_dry_bulk": 20, "n_general_cargo": 10, "n_roro": 2} for i in range(600)]
b = W.transits("مضيق هرمز", "x", "2025-01-01", "2026-02-04", "2025", rows=rows)
chk("transits vs baseline", b["base"] == 100 and b["avg7"] == 40 and b["pct"] == 40 and len(b["ser"]) == 120)
if bad: print("FAIL", bad); sys.exit(1)
print("ok")
