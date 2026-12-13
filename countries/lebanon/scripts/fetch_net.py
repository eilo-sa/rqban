#!/usr/bin/env python3
"""Lebanon internet connectivity from IODA (Georgia Tech, free, no key).
Each signal is compared with its own median over the previous 7 days -> % of normal.
Writes net.json."""
import json, sys, time, statistics, urllib.request
from datetime import datetime, timezone
B = "https://api.ioda.inetintel.cc.gatech.edu/v2"
OUT = "net.json"
SIG = ["ping-slash24", "bgp", "merit-nt"]
ASN = []  # per-ISP rows are left out until the Lebanese ISP AS numbers are verified
def get(path):
    for i in range(3):
        try:
            r = urllib.request.Request(B + path, headers={"User-Agent": "rqban-feed/1.0"})
            return json.load(urllib.request.urlopen(r, timeout=40))
        except Exception as e:
            err = e; time.sleep(3)
    raise err
def series(kind, code, frm, until):
    out = {}
    for g in get(f"/signals/raw/{kind}/{code}?from={frm}&until={until}").get("data", []):
        for s in g:
            if s.get("datasource") in SIG:
                v = s.get("values") or []
                out[s["datasource"]] = (s["from"], s["step"], [x if isinstance(x, (int, float)) else None for x in v])
    return out
def pct(fr, step, v, until):
    pts = [(fr + i * step, x) for i, x in enumerate(v) if x is not None]
    if len(pts) < 20: return None, None
    pts = pts[:-1]  # newest bucket is often still being filled
    recent = [x for t, x in pts if t >= until - 3 * 3600][-max(3, round(3600 / step)):]  # ~last hour
    hist = [x for t, x in pts if t < until - 7200]
    if not recent or not hist: return None, None
    base = statistics.median(hist)
    if not base: return None, None
    p = round(100 * statistics.mean(recent) / base)
    return (min(100, p) if p > 0 else None), base
now = int(time.time()); frm = now - 7 * 86400
try:
    C = series("country", "LB", frm, now)
except Exception as e:
    print("country fetch failed", e); sys.exit(0)
sig = {}
for k, (fr, st, v) in C.items():
    p, base = pct(fr, st, v, now)
    if p is not None: sig[k] = p
if not sig:
    print("no usable signals; keep old"); sys.exit(0)
main = min(v for k, v in sig.items() if k in ("ping-slash24", "bgp")) if any(k in sig for k in ("ping-slash24", "bgp")) else list(sig.values())[0]
# 24 hourly points (% of normal) from the most sensitive signal available
ser = []
k = "ping-slash24" if "ping-slash24" in C else next(iter(C))
fr, st, v = C[k]; _, base = pct(fr, st, v, now)
if base:
    for h in range(25, 1, -1):
        a, b = now - h * 3600, now - (h - 1) * 3600
        xs = [x for i, x in enumerate(v) if x is not None and a <= fr + i * st < b]
        ser.append(min(110, round(100 * statistics.mean(xs) / base)) if xs else None)
isp = []
for code, name in ASN:
    try:
        A = series("asn", code, frm, now); vals = {}
        for kk, (fr2, st2, v2) in A.items():
            p, _ = pct(fr2, st2, v2, now)
            if p is not None: vals[kk] = p
        p = vals.get("ping-slash24", vals.get("bgp"))
        if p is not None: isp.append({"asn": code, "n": name, "p": p})
    except Exception as e:
        print("asn fail", code, e)
    time.sleep(1)
ev = []
try:
    for e in get(f"/outages/events?entityType=country&entityCode=LB&from={frm}&until={now}&format=codf").get("data", [])[:10]:
        ev.append({"start": e.get("start"), "dur": e.get("duration"), "src": e.get("datasource"), "score": e.get("score")})
except Exception as e:
    print("events fail", e)
body = {"source": "IODA", "now": main, "sig": sig, "ser": ser, "isp": isp, "events": ev}
try: old = json.load(open(OUT, encoding="utf-8")); old.pop("updated", None)
except Exception: old = None
if old == body: print("no change"); sys.exit(0)
body = {"updated": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), **body}
json.dump(body, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("saved now", main, sig, "isp", isp, "events", len(ev))
