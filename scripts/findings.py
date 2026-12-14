"""Findings ledger: one place that remembers every problem the audits ever found (private, never published).
Each audit calls update(country, issues) after every run. A problem keeps one record while it exists
(first_seen, last_seen, times seen); when it stops appearing for MISS audits in a row it is closed (resolved_at).
The ledger also keeps per-day counters so the quality trend can be measured."""
import json, os, re, time
FILE = "findings.json"
MISS = 3          # consecutive clean audits before a finding is closed
KEEP_CLOSED = 400 # closed records kept for the history

def _key(country, i):
    msg = re.sub(r"[-+]?\d+(\.\d+)?", "#", str(i.get("msg", "")))          # numbers vary between runs: same problem
    return "%s|%s|%s|%s" % (country, i.get("area", ""), msg[:90], i.get("ref", ""))

ACC_AREAS = ("location", "icons", "dupes", "events", "safety", "unresolved")   # problems that mean a wrong thing is on the map

def update(country, issues, path=FILE, now=None, checked=0, meta=None):
    now = int(now or time.time()); day = time.strftime("%Y-%m-%d", time.gmtime(now))
    try: led = json.load(open(path, encoding="utf-8"))
    except Exception: led = {}
    items = led.get("items") or {}
    days = led.get("days") or {}
    seen = set()
    for i in issues:
        k = _key(country, i); seen.add(k)
        r = items.get(k)
        if r is None or r.get("resolved_at"):
            r = items[k] = {"country": country, "area": i.get("area"), "sev": i.get("sev"), "msg": i.get("msg"), "ref": i.get("ref", ""),
                            "first_seen": now, "reopened": bool(r), "times": 0, "miss": 0, "resolved_at": None}
        r.update(last_seen=now, miss=0, sev=i.get("sev"), msg=i.get("msg")); r["times"] += 1
        m = (meta or {}).get(str(i.get("ref", "")).split(" / ")[0])
        if m: r["place"], r["src"] = m.get("place"), m.get("src")
    for k, r in items.items():
        if r["country"] != country or k in seen or r.get("resolved_at"): continue
        r["miss"] += 1
        if r["miss"] >= MISS:
            r["resolved_at"] = now
            cc = days.setdefault(day, {}).setdefault(country, {"runs": 0, "high": 0, "med": 0, "low": 0, "max_open": 0})
            cc["closed"] = cc.get("closed", 0) + 1
            cc["fix_min"] = cc.get("fix_min", 0) + (now - r["first_seen"]) // 60
    closed = sorted([k for k, r in items.items() if r.get("resolved_at")], key=lambda k: items[k]["resolved_at"])
    for k in closed[:-KEEP_CLOSED]: del items[k]
    d = days.setdefault(day, {})
    c = d.setdefault(country, {"runs": 0, "high": 0, "med": 0, "low": 0, "max_open": 0})
    c["runs"] += 1
    # accuracy sample: events checked vs events with a med/high map problem in this run
    flagged = set()
    for i in issues:
        if i.get("sev") in ("high", "med") and i.get("area") in ACC_AREAS:
            for r in str(i.get("ref", "")).split(" / "):
                if r: flagged.add(r)
    c["checked"] = c.get("checked", 0) + int(checked or 0)
    c["flagged"] = c.get("flagged", 0) + min(len(flagged), int(checked or 0))
    c["opened"] = c.get("opened", 0) + sum(1 for i in issues if items[_key(country, i)]["first_seen"] == now)
    for sv in ("high", "med", "low"): c[sv] += sum(1 for i in issues if i.get("sev") == sv)
    c["max_open"] = max(c["max_open"], len(issues))
    for old in sorted(days)[:-30]: del days[old]
    led = {"updated": now, "items": items, "days": days}
    tmp = path + ".tmp"
    json.dump(led, open(tmp, "w", encoding="utf-8"), ensure_ascii=False)
    os.replace(tmp, path)
    return summary(led)

def summary(led):
    items = led.get("items") or {}
    op = [r for r in items.values() if not r.get("resolved_at")]
    by = {}
    for r in op: by[r["area"]] = by.get(r["area"], 0) + 1
    rec = [r for r in items.values() if r.get("reopened")]
    return {"open": len(op), "open_high": sum(1 for r in op if r.get("sev") == "high"), "closed": len(items) - len(op),
            "recurring": len(rec), "by_area": by}

FIX_FILE = "autofix.json"
def log_fix(entries, path=FIX_FILE, now=None, keep=500):
    """append what the pipeline corrected by itself (id, what, before, after); read by the daily and weekly reports"""
    if not entries: return
    now = int(now or time.time())
    try: d = json.load(open(path, encoding="utf-8"))
    except Exception: d = {"items": []}
    for e in entries: d["items"].append(dict(e, at=now))
    d["items"] = d["items"][-keep:]
    tmp = path + ".tmp"; json.dump(d, open(tmp, "w", encoding="utf-8"), ensure_ascii=False); os.replace(tmp, path)
