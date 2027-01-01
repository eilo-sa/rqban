import os, sys, time, json, tempfile, threading
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import watchdog as W
d = tempfile.mkdtemp(); os.makedirs(d + "/yemen/data"); os.makedirs(d + "/lebanon/data")
for p in ("index.html", "yemen/index.html", "lebanon/index.html"): open(os.path.join(d, p), "w").write("x" * 6000)
for p in ("yemen/data/breaking.json", "lebanon/data/breaking.json"): open(os.path.join(d, p), "w").write("{}")
T = [1000000.0]; sent = []; ok = {"breaking": T[0], "events": T[0], "civil": T[0], "lebanon/breaking": T[0], "lebanon/events": T[0]}
status = {"v": json.dumps({"updated": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(T[0]))}).encode()}
def fetch(u):
    upd = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(T[0] - status.get("age", 0)))
    if status.get("down"): raise OSError("down")
    return 200, json.dumps({"updated": upd}).encode()
ctx = {"lanes": lambda: ["watchdog-test"], "last_ok": lambda: ok, "started": T[0] - 7200, "feed_on": lambda f: True, "countries": lambda: ["lebanon"],
       "country_on": lambda s: True, "country_feed_on": lambda s, f: True, "www": d, "pages": lambda: ["index.html", "yemen/index.html", "lebanon/index.html"],
       "data": lambda: ["yemen/data/breaking.json", "lebanon/data/breaking.json"]}
threading.Thread(target=lambda: time.sleep(5), name="watchdog-test", daemon=True).start()
w = W.Watchdog(ctx, send=sent.append, now=lambda: T[0], fetch=fetch)
fails = 0
def check(c, m):
    global fails
    if not c: fails += 1; print("FAIL", m)
    else: print("ok", m)
w.step(); w.step(); check(not sent, "healthy: no alert")
T[0] += 15 * 60; ok.update({k: T[0] for k in ok}); ok["breaking"] = T[0] - 40 * 60   # Yemen breaking fetcher stale 40 min
w.step(); check(not sent, "one failure: no alert yet"); w.step(); check(len(sent) == 1 and "breaking" in sent[0], "two failures: one alert")
w.step(); w.step(); check(len(sent) == 1, "no repeat while still broken")
ok["breaking"] = T[0]; w.step(); check(len(sent) == 2 and "عاد" in sent[1], "recovery message")
os.remove(d + "/lebanon/index.html"); w.step(); w.step(); check(len(sent) == 3 and "lebanon/index.html" in sent[2], "missing page alert")
open(d + "/lebanon/index.html", "w").write("x" * 6000); w.step(); check(len(sent) == 4, "page recovered")
status["down"] = 1; w.step(); w.step(); check(len(sent) == 5 and "الموقع العام" in sent[4], "public site down alert")
# the map audit must keep running: a stale audit.json is a problem, a fresh one is not
wk = tempfile.mkdtemp(); os.makedirs(wk + "/lebanon")
stamp = lambda age: json.dumps({"updated": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(T[0] - age))})
status.pop("down", None)
c2 = dict(ctx, work=wk, started=T[0] - 7200); w2 = W.Watchdog(c2, send=lambda m: None, now=lambda: T[0], fetch=fetch)
open(wk + "/audit.json", "w").write(stamp(60)); open(wk + "/lebanon/audit.json", "w").write(stamp(60))
check(not any(k.startswith("audit:") for k in w2.problems()), "fresh audits: no problem")
open(wk + "/audit.json", "w").write(stamp(76 * 60))
pr = w2.problems(); check("audit:yemen" in pr and "audit:lebanon" not in pr, "Yemen audit stalled 76 min: flagged")
open(wk + "/lebanon/audit.json", "w").write(stamp(11 * 60)); check("audit:lebanon" in w2.problems(), "a room without its interval: the default 10-min limit")
w3 = W.Watchdog(dict(c2, audit_every=lambda sl: 600 if sl == "lebanon" else 120), send=lambda m: None, now=lambda: T[0], fetch=fetch)
check("audit:lebanon" not in w3.problems(), "1 Jan: a room auditing every 10 min is not stalled at 11 min (no needless platform restart)")
open(wk + "/lebanon/audit.json", "w").write(stamp(23 * 60)); check("audit:lebanon" in w3.problems(), "the same room stalled 23 min (two intervals missed): flagged")
os.remove(wk + "/lebanon/audit.json"); check("audit:lebanon" in w2.problems(), "missing audit: flagged")
# the second reader (Claude Haiku): only watched when a key is set; an error code or a stale summary is a problem
os.environ.pop("ANTHROPIC_API_KEY", None)
check(not any(k.startswith("review:") for k in w2.problems()), "no key: the second reader is not watched")
os.environ["ANTHROPIC_API_KEY"] = "test"
rv = lambda age, err=None: json.dumps({"updated": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(T[0] - age)), "err": err})
open(wk + "/review.json", "w").write(rv(60)); open(wk + "/lebanon/review.json", "w").write(rv(60))
check(not any(k.startswith("review:") for k in w2.problems()), "fresh reviews: no problem")
open(wk + "/review.json", "w").write(rv(60, "credit")); pr = w2.problems()
check("review:yemen" in pr and "رصيد" in pr["review:yemen"], "credit used up: flagged")
open(wk + "/review.json", "w").write(rv(60, "rate")); check("review:yemen" not in w2.problems(), "a passing rate limit is not an alert")
open(wk + "/lebanon/review.json", "w").write(rv(20 * 60)); check("review:lebanon" in w2.problems(), "stalled 20 min: flagged")
# self-healing + escalation
hw = tempfile.mkdtemp(); rs = []; hs = []; T0 = T[0]
hok = {k: T[0] for k in ok}; hok["breaking"] = T[0] - 40 * 60
c3 = dict(ctx, work=hw, started=T[0] - 7200, last_ok=lambda: hok, restart=lambda: rs.append(1), lanes=lambda: ["dead-lane"])
w3 = W.Watchdog(c3, send=hs.append, now=lambda: T[0], fetch=fetch)
w3.step(); check(not rs, "heal: first failure waits")
w3.step(); check(len(rs) == 1 and any("علاج تلقائي" in m for m in hs), "heal: confirmed dead lane -> automatic restart + message")
for _ in range(2): T[0] += 1; w3.step()
check(len(rs) >= 1, "heal: attempted")
w4 = W.Watchdog(c3, send=hs.append, now=lambda: T[0], fetch=fetch); w4.step(); w4.step(); w4.step(); w4.step(); w4.step(); w4.step()
check(len(rs) <= 3, "heal: at most 3 restarts per hour")
check(any("تعذّر العلاج" in m for m in hs), "heal: limit reached -> says manual action needed")
# a running deploy check holds off automatic restarts (else the check is killed and starts over forever)
gw = tempfile.mkdtemp(); grs = []; json.dump({"checking": {"sha": "x", "at": T[0] - 600}}, open(gw + "/.gate.json", "w"))
w5 = W.Watchdog(dict(c3, work=gw, restart=lambda: grs.append(1)), send=lambda m: None, now=lambda: T[0], fetch=fetch)
for _ in range(4): w5.step()
check(not grs, "heal: no restart while the deploy gate is checking a new version")
json.dump({"checking": {"sha": "x", "at": T[0] - 3 * 3600}}, open(gw + "/.gate.json", "w"))
w6 = W.Watchdog(dict(c3, work=gw, restart=lambda: grs.append(1)), send=lambda m: None, now=lambda: T[0], fetch=fetch)
for _ in range(3): w6.step()
check(grs, "heal: a stale check flag (3 h) no longer blocks restarts")
# a check running for hours must not leave the platform broken: a fault older than POSTPONE_MAX is healed anyway (retried on escalation)
json.dump({"checking": {"sha": "x", "at": T[0] - 600}}, open(gw + "/.gate.json", "w")); g7 = []; hw7 = tempfile.mkdtemp()
json.dump({"checking": {"sha": "x", "at": T[0] - 600}}, open(hw7 + "/.gate.json", "w"))
w7 = W.Watchdog(dict(c3, work=hw7, restart=lambda: g7.append(1)), send=lambda m: None, now=lambda: T[0], fetch=fetch)
w7.step(); w7.step(); check(not g7, "heal: young fault during a check is postponed")
T[0] += 21 * 60; hok.update({k: T[0] for k in hok}); hok["breaking"] = T[0] - 60 * 60
json.dump({"checking": {"sha": "x", "at": T[0] - 600}}, open(hw7 + "/.gate.json", "w")); w7.step()
check(g7, "heal: fault older than 20 min is healed even during a check")
# a dead lane is revived in place: no process restart
rv8 = []; g8 = []
w8 = W.Watchdog(dict(c3, work=tempfile.mkdtemp(), restart=lambda: g8.append(1), revive=lambda n: rv8.append(n) or True, last_ok=lambda: {k: T[0] for k in ok}), send=lambda m: None, now=lambda: T[0], fetch=fetch)
w8.step(); w8.step(); check(rv8 == ["dead-lane"] and not g8, "heal: dead lane revived in place, no restart")
ok.update({k: T[0] for k in ok})
# every alert says WHY: the recorded cause of the last failed run, or an honest "nothing recorded"
LE = {"breaking": (T[0] - 300, "فشل التشغيل (رمز 1): fail alhadath_brk timed out")}
hk = {k: T[0] for k in ok}; hk["breaking"] = T[0] - 40 * 60
w9 = W.Watchdog(dict(ctx, last_err=lambda: LE, last_ok=lambda: hk), send=lambda m: None, now=lambda: T[0], fetch=fetch)
pr9 = w9.problems()
check("late fetcher alert quotes the recorded cause", "feed:breaking" in pr9 and "السبب: فشل التشغيل (رمز 1): fail alhadath_brk timed out (قبل 5 دقيقة)" in pr9["feed:breaking"])
w10 = W.Watchdog(dict(ctx, last_err=lambda: {}, last_ok=lambda: hk), send=lambda m: None, now=lambda: T[0], fetch=fetch)
check("no recorded error: says so instead of guessing", "لا خطأ مسجّل" in w10.problems()["feed:breaking"])
# a fetcher that keeps hitting its time limit: no platform restart (the runner raises its limit itself), one notice
g11 = []; m11 = []
w11 = W.Watchdog(dict(ctx, work=tempfile.mkdtemp(), restart=lambda: g11.append(1), last_err=lambda: {"breaking": (T[0] - 120, "انتهت مهلة التشغيل (60 ثانية) قبل أن ينجح")}, last_ok=lambda: hk), send=m11.append, now=lambda: T[0], fetch=fetch)
w11.step(); w11.step()
check(not g11 and any("المهلة تُرفع تلقائياً" in m for m in m11), "timeout fault: self-adjusting limit, no restart")
_t11 = T[0]; T[0] += 700; w11.step(); T[0] += 700; w11.step()
check(sum("المهلة تُرفع تلقائياً" in m for m in m11) == 1 and not g11, "timeout fault: the healing notice is sent once per fault, not every 10 min"); T[0] = _t11
# escalation: broken page (not healable) re-alerts every 10 min
os.remove(d + "/lebanon/index.html"); es = []; w5 = W.Watchdog(ctx, send=es.append, now=lambda: T[0], fetch=fetch)
w5.step(); w5.step(); n0 = len(es); T[0] += 11 * 60; ok.update({k: T[0] for k in ok}); w5.step()
check(len(es) == n0 + 1 and "مستمر" in es[-1], "escalation after 10 min")
w5.step(); check(len(es) == n0 + 1, "no escalation spam")
open(d + "/lebanon/index.html", "w").write("x" * 6000)
os.environ.pop("ANTHROPIC_API_KEY", None)
# owner, 23 Dec: every alert is also logged on the server for the hourly checker (text only)
lw = tempfile.mkdtemp(); lsent = []
wl = W.Watchdog(dict(ctx, work=lw), send=lsent.append, now=lambda: T[0], fetch=fetch)
wl.send("⚠️ تنبيه رقبان\nتجربة"); wl.send("✅ عاد للعمل")
LG = json.load(open(os.path.join(lw, "watchdog_log.json"), encoding="utf-8"))
check(len(lsent) == 2 and [x["text"] for x in LG] == ["⚠️ تنبيه رقبان\nتجربة", "✅ عاد للعمل"], "alerts logged for the checker and still sent")
check(all(set(x) == {"at", "text"} for x in LG), "log holds the text and time only")
T0 = T[0]; T[0] += 8 * 86400; wl.send("جديد"); T[0] = T0
check([x["text"] for x in json.load(open(os.path.join(lw, "watchdog_log.json"), encoding="utf-8"))] == ["جديد"], "log keeps 7 days")
print("fail", fails); sys.exit(1 if fails else 0)
