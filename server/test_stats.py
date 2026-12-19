#!/usr/bin/env python3
"""Visitor counting at scale: the kept totals of finished days give exactly the numbers a full recount gives, a new visit
still counts at once (also on a day already counted), finished days leave memory; the push signature is reused per service."""
import os, sys, json, tempfile, time, copy
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import admin as A, webpush as W
bad = ok = 0
def chk(m, c):
    global ok, bad
    if c: ok += 1
    else: bad += 1; print("FAIL", m)
D = tempfile.mkdtemp(); A._ctx["work"] = D; A._ctx["src"] = D; A._ctx["countries"] = lambda: {"lebanon": {}, "iraq": {}}
A.adir = lambda: D
class Hd:
    def __init__(s, ip): s.headers = {"User-Agent": "Mozilla/5.0 Mobile", "CF-IPCountry": "SA"}; s.ip = ip
    def _ip(s): return s.ip
def hit(vid, pg, e="pv", ip="1.1.1.1"): A.record_hit(Hd(ip), {"v": vid, "s": "s" + vid[:4], "p": pg, "e": e, "w": 400})
# 13 finished days on disk + today
sd = os.path.join(D, "stats"); os.makedirs(sd, exist_ok=True)
now = time.time()
for i in range(13, 0, -1):
    day = time.strftime("%Y-%m-%d", time.gmtime(now + 3 * 3600 - i * 86400)); dd = {"v": {}, "ev": {"x": i}, "hr": [i] * 24, "ref": {}}
    for j in range(i * 3):
        dd["v"]["vv%03d%03d" % (i, j)] = {"f": 1, "l": 2, "pv": j % 4, "s": j * 7, "cc": "SA", "dev": "mobile", "ss": ["a"], "new": j % 2, "first": "yemen",
                                          "pg": {"yemen": {"pv": 1, "s": j, "ss": ["a"]}}}
    json.dump(dd, open(os.path.join(sd, day + ".json"), "w"))
for i in range(40): hit("visitor%04d" % i, ("home", "yemen", "lebanon", "iraq")[i % 4], ip="9.9.9.%d" % (i % 7))
def full():
    """the old way: everything recounted from the raw records"""
    s = dict(A._SUM); A._AGG.clear(); A._DAYS.clear(); A.stats_refresh(); r = copy.deepcopy(dict(A._SUM)); return r
A.stats_refresh(); a = copy.deepcopy(dict(A._SUM))
A.stats_refresh(); b = copy.deepcopy(dict(A._SUM))
chk("same numbers on the next count", a == b)
chk("same numbers as a full recount", b == full())
chk("finished days left memory", set(A._DAYS) == {A._day()})
chk("14 days counted", len(a["series"]) == 14 and a["series"][0]["visitors"] == 39)
v0 = a["today"]["visitors"]; hit("newvisitor01", "yemen"); A.stats_refresh()
chk("a new visit counts at once", A._SUM["today"]["visitors"] == v0 + 1 and A._SUM["pages"]["yemen"]["today"]["visitors"] == a["pages"]["yemen"]["today"]["visitors"] + 1)
# a visit landing on an already counted day (the day it was dropped from memory): counted, nothing lost
old = a["series"][-2]["day"]; real = A._day; A._day = lambda: old
hit("latevisitor1", "home"); A._day = real; A.stats_refresh()
chk("late visit on a counted day is counted", [x for x in A._SUM["series"] if x["day"] == old][0]["visitors"] == a["series"][-2]["visitors"] + 1)
chk("its record was saved", "latevisitor1" in json.load(open(os.path.join(sd, old + ".json")))["v"])
chk("and still a full recount agrees", copy.deepcopy(dict(A._SUM)) == full())
chk("rate table pruned", all(now - r[-1] <= 60 for r in A._rate.values()))
# push: one signature per service, reused; another service gets its own
d = W.new_private(); W._AUTH.clear()
x1 = W._auth(d, "https://fcm.googleapis.com"); x2 = W._auth(d, "https://fcm.googleapis.com"); y = W._auth(d, "https://web.push.apple.com")
chk("signature reused", x1 == x2 and x1 != y and x1.startswith("vapid t=") and ", k=" in x1)
jwt = x1.split("t=")[1].split(",")[0]; c = json.loads(W.unb64u(jwt.split(".")[1]))
chk("still valid 11 h ahead", c["aud"] == "https://fcm.googleapis.com" and c["exp"] - time.time() > 11 * 3600)
W._AUTH[(d, "https://fcm.googleapis.com")] = (time.time() - 3700, x1)
chk("renewed after an hour", W._auth(d, "https://fcm.googleapis.com") != x1)
t = time.time()
for i in range(300): W._auth(d, "https://fcm.googleapis.com")
chk("300 devices cost no signing time", time.time() - t < 0.5)
print("ok", ok, "bad", bad); sys.exit(1 if bad else 0)
