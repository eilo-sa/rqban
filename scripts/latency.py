"""Delay from a post's own time at the source to the moment our server first saw it (private latency.json, never published).
The breaking-news fetchers call record() with the delays of the posts that are new in this cycle; the daily report reads stats()."""
import json, os, time
FILE = "latency.json"

def record(delays, path=FILE, now=None, keep_days=14):
    delays = [int(d) for d in delays if 0 <= d <= 1800]   # older posts are backfill (first run, a channel's history), not live arrivals
    if not delays: return
    now = now or time.time(); day = time.strftime("%Y-%m-%d", time.gmtime(now))
    try: d = json.load(open(path, encoding="utf-8"))
    except Exception: d = {}
    d.setdefault(day, []).extend(delays); d[day] = d[day][-3000:]
    for k in sorted(d)[:-keep_days]: del d[k]
    tmp = path + ".tmp"; json.dump(d, open(tmp, "w", encoding="utf-8")); os.replace(tmp, path)

def stats(values):
    v = sorted(values)
    if not v: return None
    q = lambda p: v[min(len(v) - 1, int(p * (len(v) - 1) + .5))]
    return {"n": len(v), "median": q(.5), "p90": q(.9), "max": v[-1]}
