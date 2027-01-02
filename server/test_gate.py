"""deploy gate checks on a real throw-away git repo (no network)"""
import os, sys, json, subprocess, tempfile, shutil
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gate as G
ok = bad = 0
def chk(n, c):
    global ok, bad
    print("ok  " if c else "FAIL", n); ok += c; bad += (not c)
def sh(*a, cwd): return subprocess.run(list(a), cwd=cwd, capture_output=True, text=True, check=True).stdout.strip()
PAGE = "<!DOCTYPE html><html><body>" + "x" * 6000 + "<script>var a=1;</script></body></html>"
root = tempfile.mkdtemp(); up = os.path.join(root, "up"); src = os.path.join(root, "src"); work = os.path.join(root, "work"); os.makedirs(work)
os.makedirs(up); sh("git", "init", "-q", "-b", "main", cwd=up)
for f in G.PAGES: os.makedirs(os.path.dirname(os.path.join(up, f)) or up, exist_ok=True); open(os.path.join(up, f), "w").write(PAGE)
os.makedirs(os.path.join(up, "server")); open(os.path.join(up, "server", "control.json"), "w").write("{}")
open(os.path.join(up, "a.py"), "w").write("x = 1\n")
def commit(m): sh("git", "add", "-A", cwd=up); sh("git", "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-q", "-m", m, cwd=up); return sh("git", "rev-parse", "HEAD", cwd=up)
c1 = commit("one"); sh("git", "clone", "-q", up, src, cwd=root)
fast = lambda s, sha: G.check_commit(s, sha, run_tests=False)
sent = []
chk("good tree has no problems", G.check_commit(src, c1, run_tests=False) == [])
chk("nothing new", G.pull(src, work, check=fast) == "لا جديد")
open(os.path.join(up, "a.py"), "w").write("def broken(:\n"); c2 = commit("broken python")
r = G.pull(src, work, check=fast, send=sent.append)
chk("broken python is rejected", r.startswith("رُفض") and sh("git", "rev-parse", "HEAD", cwd=src) == c1 and sent and "⛔" in sent[0])
chk("a rejected commit is not re-checked", G.pull(src, work, check=fast).startswith("الإصدار"))
open(os.path.join(up, "a.py"), "w").write("x = 2\n"); open(os.path.join(up, "index.html"), "w").write(PAGE.replace("var a=1;", "var a=;"))
c3 = commit("js error")
r = G.pull(src, work, check=fast)
chk("a page JavaScript syntax error is rejected" if shutil.which("node") else "(node missing: JS check skipped)", (r.startswith("رُفض") and "JavaScript" in r) if shutil.which("node") else True)
open(os.path.join(up, "index.html"), "w").write(PAGE); c4 = commit("fixed")
chk("the fix deploys", G.pull(src, work, check=fast, healthy=lambda: True) == "deployed" and sh("git", "rev-parse", "HEAD", cwd=src) == c4)
st = G.load_state(work); chk("deploy recorded with previous good", st["deploy"]["good"] == c1 and st["deploy"]["sha"] == c4)
# boot guard: 3 crashes within 5 min -> back to the previous good commit
t = [st["deploy"]["at"] + 10]
r1 = G.boot_guard(src, work, now=lambda: t[0]); t[0] += 20; r2 = G.boot_guard(src, work, now=lambda: t[0]); t[0] += 20
r3 = G.boot_guard(src, work, now=lambda: t[0], send=sent.append)
chk("boot guard rolls back on the 3rd crash", (r1, r2, r3) == (False, False, True) and sh("git", "rev-parse", "HEAD", cwd=src) == c1 and "↩️" in sent[-1])
chk("rolled-back commit is not redeployed", G.pull(src, work, check=fast).startswith("الإصدار"))
open(os.path.join(up, "a.py"), "w").write("x = 3\n"); c5 = commit("next")
chk("a newer commit deploys again after a rollback", G.pull(src, work, check=fast, healthy=lambda: True) == "deployed" and sh("git", "rev-parse", "HEAD", cwd=src) == c5)
# probation: problems after a healthy deploy -> rollback; healthy -> passes
st = G.load_state(work); st["deploy"]["at"] -= G.PROBATION_MIN * 60 + 5; G.save_state(work, st)
class Stop(Exception): pass
def stop(_): raise Stop
rs = []
try: G.probation(src, work, lambda: {"page:x": "صفحة اليمن مفقودة"}, lambda: rs.append(1), sleep=stop)
except Stop: pass
chk("probation rolls back a deploy that broke a healthy site", rs == [1] and sh("git", "rev-parse", "HEAD", cwd=src) == c1)
open(os.path.join(up, "a.py"), "w").write("x = 4\n"); c6 = commit("good")
G.pull(src, work, check=fast, healthy=lambda: True)
st = G.load_state(work); st["deploy"]["at"] -= G.PROBATION_MIN * 60 + 5; G.save_state(work, st)
try: G.probation(src, work, lambda: {}, lambda: rs.append(2), sleep=stop)
except Stop: pass
chk("a healthy deploy passes probation", G.load_state(work).get("last_good") == c6 and sh("git", "rev-parse", "HEAD", cwd=src) == c6)
chk("severe: one late source never rolls back", G.severe({"feed:a": "x", "audit:yemen": "y", "review:yemen": "z"}) == {})
chk("severe: lane/page or 3+ sources do", set(G.severe({"lane:l": 1, "feed:a": 1})) == {"lane:l"} and len(G.severe({"feed:a": 1, "feed:b": 1, "feed:c": 1})) == 3)
# environment-only failures (the running version fails the same way) never block
calls = []
def envfail(s, sha): calls.append(sha); return ["فشل الاختبار t.py: مكتبة ناقصة"]
open(os.path.join(up, "a.py"), "w").write("x = 5\n"); c7 = commit("env")
chk("a failure the running version also has does not block", G.pull(src, work, check=envfail, healthy=lambda: True) == "deployed")
open(os.path.join(up, "server", "control.json"), "w").write('{"gate": false}'); open(os.path.join(up, "a.py"), "w").write("def x(:\n"); c8 = commit("gate off")
chk("gate can be switched off from control.json", G.pull(src, work, check=fast, healthy=lambda: True) == "deployed")
# deploy announcement: one Telegram message per deployed version, with what changed; once only
open(os.path.join(up, "server", "control.json"), "w").write('{}'); open(os.path.join(up, "a.py"), "w").write("x = 1\n"); commit("ميزة أولى"); open(os.path.join(up, "a.py"), "w").write("x = 2\n"); c9 = commit("ميزة ثانية")
msgs = []
chk("deploy announced", G.pull(src, work, check=fast, healthy=lambda: True, send=lambda t: msgs.append(t) or True) == "deployed" and len(msgs) == 1 and msgs[0].startswith(G.HEAD_OK) and "ميزة ثانية" in msgs[0] and "ميزة أولى" in msgs[0])
chk("announced once (start-up after deploy does not repeat it)", G.announce(src, work, msgs.append) is False and len(msgs) == 1)
st = G.load_state(work); st["deploy"]["announced"] = False; G.save_state(work, st)
chk("start-up announces a deploy the old code did not", G.announce(src, work, lambda t: msgs.append(t) or True) and len(msgs) == 2)

# ---- clear Telegram notices + owner override («انشر») for commits rejected only by automatic tests
def testfail(s_, sha): return ["فشل الاختبار scripts/test_x.py: FAIL case"] if "t_fail" in open(os.path.join(s_, "a.py")).read() or sh("git", "show", sha + ":a.py", cwd=s_).find("t_fail") >= 0 else []
open(os.path.join(up, "a.py"), "w").write("x = 'ميزة'  # t_fail\n"); cf = commit("ميزة تفشل اختباراً")
btn = []; txt = []
r = G.pull(src, work, check=testfail, send=txt.append, send_btn=lambda t, b: btn.append((t, b)))
chk("rejection notice: header, reason, site state, override hint, button", r.startswith("رُفض") and btn and btn[0][0].startswith(G.HEAD_NO) and "سبب عدم النشر" in btn[0][0] and "فشل الاختبار" in btn[0][0] and "الموقع الآن" in btn[0][0] and "انشر" in btn[0][0] and btn[0][1][0][1] == "dp|" + cf[:12] and not txt)
ok_, m_ = G.force(src, work, cf[:7], check=lambda s_, sha, **k: [])
chk("owner override deploys a test-rejected commit", ok_ and sh("git", "rev-parse", "HEAD", cwd=src) == cf and cf not in G.load_state(work)["bad"] and G.load_state(work)["deploy"]["forced"])
fm = []; G.announce(src, work, lambda t: fm.append(t) or True)
chk("forced deploy is announced as forced", fm and fm[0].startswith(G.HEAD_OK) and "بأمرك" in fm[0])
chk("override of an unknown / already deployed commit is refused", G.force(src, work, "deadbee")[0] is False and G.force(src, work, cf[:7])[0] is False)
open(os.path.join(up, "a.py"), "w").write("def zz(:\n"); cb = commit("كود معطوب")
tx2 = []; bt2 = []
G.pull(src, work, send=tx2.append, send_btn=lambda t, b: bt2.append(t))
chk("broken code: notice says it cannot be forced, no button", tx2 and "لا يمكن نشره قسراً" in tx2[0] and not bt2)
chk("broken code is never forced (hard checks still run)", G.force(src, work, cb[:7])[0] is False)
rb = G.fmt_rb(cb, cf, "المشغّل توقف"); chk("rollback notice layout", rb.startswith(G.HEAD_RB) and "السبب:" in rb and "الموقع الآن" in rb)
chk("only test failures are overridable", G.overridable(["فشل الاختبار a: b"]) and not G.overridable(["لا يُترجم: a.py"]) and not G.overridable(["فشل الاختبار a", "صفحة ناقصة: x"]))
# the server never runs the full test suite unless control.json asks for it ("gate_tests": true)
calls = []; real_iso = G.isolated_check
G.isolated_check = lambda d, run_tests=True, **k: calls.append(run_tests) or []
open(os.path.join(up, "a.py"), "w").write("x = 99\n"); c99 = commit("gate tests default")
G.pull(src, work, healthy=lambda: True)
chk("server check skips the full suite by default", calls == [False])
G.isolated_check = real_iso
shutil.rmtree(root, ignore_errors=True)

# the light deploy check (no test suite) must not run at the lowest priority: on the busy server it took 15-17 min instead of seconds
lp = gate.low_prio(light=True)
chk("light check not at lowest CPU priority", "19" not in lp and "-c" not in lp)
chk("full suite still at lowest priority", "19" in gate.low_prio() or not gate.shutil.which("nice"))
print("ok", ok, "fail", bad); sys.exit(1 if bad else 0)
