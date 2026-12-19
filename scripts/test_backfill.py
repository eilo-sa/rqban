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
st = {"v": 2, "ch": now.timestamp() - 60, "max:ch": 995}; d = [0]
m = walk_back("ch", first, page, st, d, now, iso)
chk("no gap, no walk", calls == [] and len(m) == 20 and st["max:ch"] == 1000)
# gap: last read 940 (the newest page starts at 981) -> walks back until 940 is covered, not to 24 h
st = {"v": 2, "ch": now.timestamp() - 60, "max:ch": 940}; d = [0]; calls.clear()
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
st = {"v": 2, "max:ch": 100}; calls.clear()
m = walk_back("ch", first, lambda ch, b=None: [], st, [0], now, iso)
chk("empty older page keeps the newest", len(m) == 20)
# out of time: a full walk is cut, remembers the oldest post reached, and the next run carries on from there
import backfill, time as _t
st = {"v": 2}; d = [0]; calls.clear(); backfill.T0 = _t.time() - 1000
m = walk_back("ch", first, page, st, d, now, iso)
chk("cut walk: no paging, newest page kept", calls == [] and len(m) == 20 and st.get("low:ch") == 981 and "ch" not in st)
backfill.T0 = _t.time(); calls.clear()
m = walk_back("ch", first, page, st, d, now, iso)
chk("resumed walk starts below the cut", calls[0] == 981 and "low:ch" not in st and abs(st["ch"] - now.timestamp()) < 1)
# a quiet channel: the cut was exactly at the start of the newest page -> the next run still moves on (it was stuck there)
st = {"v": 2, "low:ch": 981, "max:ch": 1000}; calls.clear(); backfill.T0 = _t.time() - 1000
m = walk_back("ch", first, page, st, [0], now, iso)
chk("quiet channel moves past the cut", calls == [981] and st["low:ch"] == 961)
# a gap walk cut by the budget remembers its gap and the next run finishes it (it used to forget it: posts skipped)
st = {"v": 2, "ch": now.timestamp() - 60, "max:ch": 900}; calls.clear(); backfill.T0 = _t.time() - 1000
m = walk_back("ch", first, page, st, [0], now, iso)
chk("cut gap walk remembered", st.get("goal:ch") == 900 and st.get("low:ch") == 981 and st["max:ch"] == 1000)
backfill.T0 = _t.time(); calls.clear()
m = walk_back("ch", first, page, st, [0], now, iso)
ids = {int(x["post"].split("/")[1]) for x in m}
chk("cut gap finished next run", 901 in ids and "goal:ch" not in st and "low:ch" not in st)
# a state from before v2: one full 24 h walk so whatever an old cut walk skipped is read now
st = {"ch": now.timestamp() - 60, "max:ch": 1000}; calls.clear()
m = walk_back("ch", first, page, st, [0], now, iso)
chk("old state -> one full walk", len(calls) >= 7 and st.get("v") == 2 and abs(st["ch"] - now.timestamp()) < 1)
print("backfill checks: ok", ok, "fail", bad); sys.exit(1 if bad else 0)
