#!/usr/bin/env python3
"""Telegram backfill (no network): the newest page is walked back when a gap appears or every 6 h, and stops at the last post
already read, at 24 h, or at the page limit."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from datetime import datetime, timezone, timedelta
from backfill import walk_back
ok = bad = 0
def chk(m, c):
    global ok, bad
    if c: ok += 1
    else: bad += 1; print("FAIL", m)
now = datetime(2026, 12, 15, 6, 0, tzinfo=timezone.utc)
iso = lambda s: s
# a channel with one post every 10 minutes, newest = 1000
def post(n): return {"post": "ch/%d" % n, "time": (now - timedelta(minutes=10 * (1000 - n))).strftime("%Y-%m-%dT%H:%M:%SZ"), "text": "x"}
calls = []
def page(ch, before=None):
    calls.append(before); top = (before - 1) if before else 1000
    return [post(n) for n in range(max(1, top - 19), top + 1)]
first = page("ch"); calls.clear()
# steady state: last read 995, newest page reaches it -> no walk
st = {"ch": now.timestamp() - 60, "max:ch": 995}; d = [0]
m = walk_back("ch", first, page, st, d, now, iso)
chk("no gap, no walk", calls == [] and len(m) == 20 and st["max:ch"] == 1000)
# gap: last read 940 (the newest page starts at 981) -> walks back until 940 is covered, not to 24 h
st = {"ch": now.timestamp() - 60, "max:ch": 940}; d = [0]; calls.clear()
m = walk_back("ch", first, page, st, d, now, iso)
ids = {int(x["post"].split("/")[1]) for x in m}
chk("gap covered", 941 in ids and calls == [981, 961])
chk("gap walk stops at the last post read", min(ids) <= 941 and min(ids) > 900)
# every 6 h (or first run): back to 24 h (144 posts at one per 10 min), capped by the page limit
st = {}; d = [0]; calls.clear()
m = walk_back("ch", first, page, st, d, now, iso)
ts = min(datetime.fromisoformat(x["time"].replace("Z", "+00:00")) for x in m)
chk("full walk reaches 24 h", ts <= now - timedelta(hours=24) and len(calls) <= 12)
chk("full walk remembered", abs(st["ch"] - now.timestamp()) < 1 and d[0] == 1)
# a channel page that fails to load more: no crash, newest page kept
st = {"max:ch": 100}; calls.clear()
m = walk_back("ch", first, lambda ch, b=None: [], st, [0], now, iso)
chk("empty older page keeps the newest", len(m) == 20)
print("backfill checks: ok", ok, "fail", bad); sys.exit(1 if bad else 0)
