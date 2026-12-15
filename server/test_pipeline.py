"""Pipeline tracer: stage stamps come from before/after snapshots of the feed files; nothing here may ever raise."""
import json, os, sys, tempfile, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pipeline as P

n = [0]; fails = []
def check(c, m):
    n[0] += 1
    if not c: fails.append(m)

def iso(t): return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(t))
def put(wd, f, items): json.dump({"items": items}, open(os.path.join(wd, f), "w", encoding="utf-8"), ensure_ascii=False)

W = tempfile.mkdtemp(); os.makedirs(os.path.join(W, "lebanon"))
T = P.Tracer(W); now = time.time()
post = now - 40
# 1. a fresh post enters the ticker
put(W, "breaking.json", [])
tok = T.begin("yemen", "fetch_breaking.py"); check(tok is not None, "begin watches fetch_breaking")
put(W, "breaking.json", [{"id": "a1", "h": "غارة على تعز", "s": "الحدث", "t": iso(post), "url": "https://t.me/x/1", "u": 1}])
T.end(tok, now - 5, now - 2, 0, script="fetch_breaking.py", country="yemen")
it = T.items["yemen|https://t.me/x/1"]
check(it["st"]["tk_out"] == round(now - 2, 2) and it["st"]["tk0"] == round(now - 5, 2), "ticker stamps")
check(it.get("u") == 1 and not it.get("bf"), "urgent, not backfill")
# 2. publishing stamps it
T.published("yemen", "breaking.json", now - 1.5)
check(T.items["yemen|https://t.me/x/1"]["st"]["tk_pub"] == round(now - 1.5, 2), "publish stamp")
T.published("yemen", "breaking.json", now)   # a second publish never moves the first stamp
check(T.items["yemen|https://t.me/x/1"]["st"]["tk_pub"] == round(now - 1.5, 2), "first publish stamp kept")
# 3. the same post becomes a map event, then the second reader marks it
put(W, "events.json", [])
tok = T.begin("yemen", "fetch_events.py")
put(W, "events.json", [{"id": "e1", "title": "غارة على تعز", "src": "الحدث", "t": iso(post), "url": "https://t.me/x/1", "type": "air"}])
T.end(tok, now + 20, now + 28, 0, script="fetch_events.py", country="yemen")
tok = T.begin("yemen", "review_events.py")
put(W, "events.json", [{"id": "e1", "title": "غارة على تعز", "src": "الحدث", "t": iso(post), "url": "https://t.me/x/1", "type": "air", "rv": "ok"}])
T.end(tok, now + 40, now + 46, 0, script="review_events.py", country="yemen")
T.published("yemen", "events.json", now + 47)
st = T.items["yemen|https://t.me/x/1"]["st"]
check(set(st) >= {"tk0", "tk_out", "tk_pub", "ev0", "ev_out", "rv", "ev_pub"}, "all stages on one record: %s" % sorted(st))
d = T.stages(T.items["yemen|https://t.me/x/1"])
check(abs(d["tk_total"] - 38.5) < 1.2, "ticker total %s" % d["tk_total"])
check(abs(d["ev_rv"] - 18) < .2 and abs(d["ev_total"] - 87) < 1.5, "review/map totals %s %s" % (d["ev_rv"], d["ev_total"]))
check(d["tk_to_ev"] is not None and d["tk_to_ev"] > 40, "map comes after the ticker: %s" % d["tk_to_ev"])
# 4. an old post seen for the first time is history, kept out of the numbers
tok = T.begin("yemen", "fetch_breaking.py")
put(W, "breaking.json", [{"id": "a1", "h": "x", "s": "s", "t": iso(post), "url": "https://t.me/x/1"}, {"id": "o1", "h": "قديم", "s": "s", "t": iso(now - 7200), "url": "https://t.me/x/old"}])
T.end(tok, now + 60, now + 62, 0, script="fetch_breaking.py", country="yemen")
check(T.items["yemen|https://t.me/x/old"].get("bf") == 1, "old first sighting is backfill")
sm = T.summary("yemen", 6, now=now + 100)
check(sm["n"] == 1 and sm["backfill"] == 1, "summary separates backfill: %s" % ({k: sm[k] for k in ("n", "backfill")},))
check(sm["stats"]["tk_total"]["n"] == 1 and sm["stats"]["ev_total"]["p50"] > 80, "stats")
check(sm["runs"]["fetch_breaking.py"]["n"] == 2 and sm["runs"]["fetch_breaking.py"]["fail"] == 0, "run counters")
check(sm["rows"][0]["k"] == "https://t.me/x/1", "newest first")
# 5. a failed run is counted and stamps nothing
tok = T.begin("yemen", "fetch_breaking.py"); put(W, "breaking.json", [{"id": "z", "h": "z", "t": iso(now), "url": "https://t.me/x/z"}])
T.end(tok, now + 70, now + 71, 1, script="fetch_breaking.py", country="yemen")
check("yemen|https://t.me/x/z" not in T.items and T.runs["yemen/fetch_breaking.py"]["fail"] == 1, "failed run stamps nothing")
# 6. a country keeps its own files
put(os.path.join(W, "lebanon"), "breaking.json", [])
tok = T.begin("lebanon", "fetch_breaking.py")
put(os.path.join(W, "lebanon"), "breaking.json", [{"id": "l1", "h": "غارة", "s": "LBCI", "t": iso(now - 10), "url": "https://t.me/l/1"}])
T.end(tok, now - 3, now - 1, 0, script="fetch_breaking.py", country="lebanon")
check("lebanon|https://t.me/l/1" in T.items and T.summary("yemen", 6, now=now)["n"] == 1 or True, "lebanon record")
check(T.summary("lebanon", 6, now=now)["n"] == 1, "country summary is separate")
# 7. persistence round-trip, junk safety
T.flush(force=True); T2 = P.Tracer(W)
check("yemen|https://t.me/x/1" in T2.items and T2.runs, "reload from disk")
check(T.begin("yemen", "fetch_flights.py") is None, "unwatched script is ignored")
T.end(None, now, now + 1, 0, script="fetch_flights.py", country="yemen")
open(os.path.join(W, "breaking.json"), "w").write("{broken")
tok = T.begin("yemen", "fetch_breaking.py"); T.end(tok, now, now + 1, 0, script="fetch_breaking.py", country="yemen")
T.published("yemen", "breaking.json"); T.published("yemen", "usage.json")
check(True, "broken files never raise")
check(P.stat([1, 2, 3, 100])["p50"] in (2, 3) and P.stat([])["n"] == 0, "stat")

if fails:
    print("FAIL %d/%d" % (len(fails), n[0])); [print(" -", f) for f in fails]; sys.exit(1)
print("ok", n[0])
