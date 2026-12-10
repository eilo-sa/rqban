#!/usr/bin/env python3
"""Daily vessel transits through Bab el-Mandeb from IMF PortWatch (free; satellite-AIS based, ~4 day lag).
Compares the last 7 days with the pre-crisis average (Jan-Oct 2023). Writes transits.json."""
import json, sys, time, urllib.request, urllib.parse, statistics
from datetime import datetime, timezone
B = "https://services9.arcgis.com/weJ1QsnbMYJlCHdG/arcgis/rest/services/Daily_Chokepoints_Data/FeatureServer/0/query"
OUT = "transits.json"
F = ["date", "n_total", "n_tanker", "n_container", "n_dry_bulk", "n_general_cargo", "n_roro", "capacity"]
rows, off = [], 0
while True:
    q = urllib.parse.urlencode({"where": "portid='chokepoint4' AND date>='2023-01-01'", "outFields": ",".join(F),
                                "orderByFields": "date ASC", "resultOffset": off, "resultRecordCount": 1000, "f": "json"})
    try:
        d = json.load(urllib.request.urlopen(urllib.request.Request(B + "?" + q, headers={"User-Agent": "rqban-feed/1.0"}), timeout=60))
    except Exception as e:
        print("fetch failed", e); sys.exit(0)
    if d.get("error"): print("api error", d["error"]); sys.exit(0)
    fs = [f["attributes"] for f in d.get("features", [])]
    rows += fs
    if len(fs) < 1000 and not d.get("exceededTransferLimit"): break
    off += len(fs); time.sleep(1)
rows = [r for r in rows if r.get("date") and r.get("n_total") is not None]
if len(rows) < 30: print("too few rows", len(rows)); sys.exit(0)
pre = [r["n_total"] for r in rows if "2023-01-01" <= r["date"] <= "2023-10-31"]
base = statistics.mean(pre) if pre else None
last7 = rows[-7:]
avg7 = statistics.mean(r["n_total"] for r in last7)
typ = {k: round(statistics.mean(r[k] or 0 for r in last7), 1) for k in ["n_tanker", "n_container", "n_dry_bulk", "n_general_cargo", "n_roro"]}
pre_typ = {k: round(statistics.mean(r[k] or 0 for r in rows if "2023-01-01" <= r["date"] <= "2023-10-31"), 1) for k in typ} if pre else {}
ser = []
for i in range(max(0, len(rows) - 120), len(rows)):
    w = rows[max(0, i - 6): i + 1]
    ser.append([rows[i]["date"], round(statistics.mean(x["n_total"] for x in w), 1)])
body = {"source": "IMF PortWatch", "point": "Bab el-Mandeb", "last_date": rows[-1]["date"], "last_day": rows[-1]["n_total"],
        "avg7": round(avg7, 1), "base": round(base, 1) if base else None, "pct": round(100 * avg7 / base) if base else None,
        "types": typ, "base_types": pre_typ, "ser": ser}
try: old = json.load(open(OUT)); old.pop("updated", None)
except Exception: old = None
if old == body: print("no change"); sys.exit(0)
json.dump({"updated": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), **body}, open(OUT, "w"), ensure_ascii=False, indent=1)
print("saved", body["last_date"], "avg7", body["avg7"], "base", body["base"], "pct", body["pct"])
