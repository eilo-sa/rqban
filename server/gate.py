"""Deploy gate + automatic rollback for the RQBAN server (no AI, no paid calls).

Every update of `main` is checked BEFORE the server uses it, in a clean copy of that commit:
  - every Python file compiles; every country.json / server json parses
  - every page exists, is complete, and its inline JavaScript parses (node --check, if node is installed)
  - the regression test suites pass (offline, in a throw-away work dir)
A commit that fails is never deployed: the server stays on the last good version, the commit is remembered as rejected,
and one Telegram alert is sent. A newer commit (the fix) is checked again normally.

After a commit is deployed it is on probation:
  - boot guard: if the runner crashes 3 times within 5 minutes on a freshly deployed commit, it switches back to the previous
    good commit before anything else runs (systemd restarts it on the good code)
  - health check: PROBATION_MIN minutes after the deploy, if the platform was healthy before and the watchdog now reports
    problems, the server switches back to the previous good commit and alerts.
State lives in WORK/.gate.json (never in the repo)."""
import os, re, json, time, glob, shutil, subprocess, tempfile, threading, io, tarfile

PROBATION_MIN = 20
STATE = ".gate.json"
TESTS = ["scripts/test_findings.py", "scripts/test_ksa.py", "scripts/test_review.py", "scripts/test_promo.py", "scripts/test_backfill.py", "scripts/test_boom.py", "scripts/test_content_type.py", "scripts/test_ticker_ai.py", "scripts/test_places.py", "scripts/test_kind_ye.py", "scripts/test_dedupe.py", "server/test_watchdog.py", "server/test_unmapped.py", "server/test_takedown.py", "server/test_pipeline.py", "server/test_channels.py",
         "server/test_daily_report.py", "server/test_gate.py", "server/test_push.py", "server/test_admin_names.py", "countries/lebanon/scripts/test_events.py",
         "countries/lebanon/scripts/test_flights.py"]
PAGES = ["index.html", "countries/yemen/index.html", "countries/lebanon/index.html", "admin.html", "panel.html", "app/index.html", "legal/index.html"]
JSONS = ["server/control.json", "server/ops.json"]

def _git(src, *a, timeout=120):
    return subprocess.run(["git", "-C", src] + list(a), capture_output=True, text=True, timeout=timeout)

def load_state(work):
    try: return json.load(open(os.path.join(work, STATE), encoding="utf-8"))
    except Exception: return {}

def save_state(work, st):
    p = os.path.join(work, STATE); tmp = p + ".tmp"
    json.dump(st, open(tmp, "w", encoding="utf-8"), ensure_ascii=False, indent=1); os.replace(tmp, p)

# ---------------------------------------------------------------- the checks
def check_tree(root, node=None, run_tests=True, timeout=420):
    """-> list of problems found in a checked-out tree (empty = good)"""
    probs = []
    root = os.path.abspath(root)
    for f in sorted(glob.glob(os.path.join(root, "**", "*.py"), recursive=True)):
        if "/." in f[len(root):]: continue
        try: compile(open(f, encoding="utf-8").read(), f, "exec")
        except Exception as e: probs.append("لا يُترجم: %s (%s)" % (os.path.relpath(f, root), str(e)[:80]))
    for f in JSONS + [os.path.relpath(p, root) for p in glob.glob(os.path.join(root, "countries", "*", "country.json"))]:
        p = os.path.join(root, f)
        if not os.path.isfile(p): continue
        try: json.load(open(p, encoding="utf-8"))
        except Exception as e: probs.append("JSON تالف: %s (%s)" % (f, str(e)[:60]))
    node = node if node is not None else shutil.which("node")
    for f in PAGES:
        p = os.path.join(root, f)
        if not os.path.isfile(p): probs.append("صفحة مفقودة: " + f); continue
        s = open(p, encoding="utf-8", errors="replace").read()
        if f.endswith("index.html") and (len(s) < 5000 or "</html>" not in s): probs.append("صفحة ناقصة: " + f)
        if node:
            for i, b in enumerate(re.findall(r"<script(?![^>]*\bsrc=)[^>]*>(.*?)</script>", s, re.S)):
                if not b.strip(): continue
                tf = tempfile.NamedTemporaryFile("w", suffix=".js", delete=False, encoding="utf-8"); tf.write(b); tf.close()
                try:
                    r = subprocess.run([node, "--check", tf.name], capture_output=True, text=True, timeout=60)
                    if r.returncode: probs.append("خطأ JavaScript في %s: %s" % (f, next((l for l in r.stderr.splitlines() if "Error" in l), "خطأ صياغة")[:100]))
                finally: os.unlink(tf.name)
    if run_tests and not probs:
        wd = tempfile.mkdtemp(prefix="rqgate-work-")
        env = dict(os.environ, RQ_OFFLINE="1", PYTHONDONTWRITEBYTECODE="1", PYTHONPATH=os.path.join(root, "scripts"))
        env.pop("TG_BOT_TOKEN", None); env.pop("TG_CHAT_ID", None); env.pop("GOOGLE_MAPS_KEY", None)
        try:
            for t in TESTS:
                p = os.path.join(root, t)
                if not os.path.isfile(p): continue
                try:
                    r = subprocess.run(["nice", "-n", "10", "python3", p], cwd=wd, env=env, capture_output=True, text=True, timeout=timeout)
                    if r.returncode:
                        tail = [l for l in (r.stdout + r.stderr).splitlines() if "FAIL" in l or "Error" in l][:2]
                        probs.append("فشل الاختبار %s: %s" % (t, " | ".join(tail)[:160] or "رمز %d" % r.returncode))
                except subprocess.TimeoutExpired: probs.append("الاختبار %s تجاوز المهلة" % t)
        finally: shutil.rmtree(wd, ignore_errors=True)
    return probs

def check_commit(src, sha, **kw):
    """export the commit into a clean temp dir and check it"""
    d = tempfile.mkdtemp(prefix="rqgate-")
    try:
        r = subprocess.run(["git", "-C", src, "archive", "--format=tar", sha], capture_output=True, timeout=180)
        if r.returncode: return ["تعذر استخراج الإصدار: " + r.stderr.decode(errors="replace")[:100]]
        tarfile.open(fileobj=io.BytesIO(r.stdout)).extractall(d)
        return check_tree(d, **kw)
    finally: shutil.rmtree(d, ignore_errors=True)

# ---------------------------------------------------------------- deploy
def pull(src, work, log=print, send=None, healthy=None, check=check_commit):
    """fetch origin/main, check it, deploy it only if good. Returns a short Arabic status line."""
    r = _git(src, "fetch", "-q", "origin", "main")
    if r.returncode: log("git fetch failed:", r.stderr.strip()[:200]); return "فشل السحب: " + r.stderr.strip()[:120]
    head = _git(src, "rev-parse", "HEAD").stdout.strip(); tgt = _git(src, "rev-parse", "FETCH_HEAD").stdout.strip()
    if not tgt or head == tgt: return "لا جديد"
    st = load_state(work)
    if tgt in st.get("bad", []): return "الإصدار %s مرفوض (ينتظر إصلاحا)" % tgt[:7]
    if _git(src, "merge-base", "--is-ancestor", head, tgt).returncode: return "فشل السحب: الإصدار الجديد لا يتبع الحالي"
    try: gate_on = json.loads(_git(src, "show", tgt + ":server/control.json").stdout or "{}").get("gate", True) is not False
    except Exception: gate_on = True
    log("gate: checking", tgt[:7], "" if gate_on else "(gate switched off in control.json)")
    probs = check(src, tgt) if gate_on else []
    if probs:
        # a failure the running version also has comes from the server environment, not from this commit: it must not block deploys
        base = st.get("baseline") or {}
        if base.get("sha") != head:
            base = {"sha": head, "problems": check(src, head)}; st["baseline"] = base
        probs = [p for p in probs if p not in set(base.get("problems") or [])]
        if not probs: log("gate: only problems the running version already has; deploying")
    if probs:
        st.setdefault("bad", []).append(tgt); st["bad"] = st["bad"][-50:]
        st["last_reject"] = {"sha": tgt, "at": int(time.time()), "problems": probs[:10]}; save_state(work, st)
        log("gate: REJECTED", tgt[:7], probs[:3])
        if send: send("⛔ بوابة النشر رفضت التحديث %s\nبقي الموقع على الإصدار السليم %s\n%s" % (tgt[:7], head[:7], "\n".join("• " + p for p in probs[:6])))
        return "رُفض التحديث %s: %s" % (tgt[:7], probs[0][:80])
    r = _git(src, "merge", "-q", "--ff-only", tgt)
    if r.returncode: log("git merge failed:", r.stderr.strip()[:200]); return "فشل السحب: " + r.stderr.strip()[:120]
    try: was_ok = bool(healthy()) if healthy else True
    except Exception: was_ok = False
    st["deploy"] = {"good": head, "sha": tgt, "at": int(time.time()), "healthy_before": was_ok, "boots": []}
    save_state(work, st); log("gate: deployed", tgt[:7], "(previous good", head[:7] + ")")
    announce(src, work, send)
    return "deployed"

def announce(src, work, send):
    """owner, 15 Dec: «بلّغني عبر تيليجرام أول ما ينزل التحديث» — one message per deployed version, listing what changed.
    Called after a deploy and again at start-up (a deploy that restarts the runner is announced by the new code). Once only."""
    if not send: return False
    st = load_state(work); d = st.get("deploy") or {}
    sha, good = d.get("sha"), d.get("good")
    if not sha or d.get("announced"): return False
    try:
        if json.loads(_git(src, "show", sha + ":server/control.json").stdout or "{}").get("deploy_notify", True) is False: return False
    except Exception: pass
    subj = [x.strip() for x in _git(src, "log", "--format=%s", "%s..%s" % (good, sha)).stdout.splitlines() if x.strip()] if good else []
    lines = ["✅ نزل تحديث جديد على الموقع (%s)" % sha[:7]] + ["• " + (x if len(x) <= 160 else x[:157] + "…") for x in subj[:8]]
    if len(subj) > 8: lines.append("… و%d تحديثات أخرى" % (len(subj) - 8))
    ok = False
    try: ok = bool(send("\n".join(lines)))
    except Exception: ok = False
    if ok:
        st = load_state(work); 
        if (st.get("deploy") or {}).get("sha") == sha: st["deploy"]["announced"] = True; save_state(work, st)
    return ok

def rollback(src, work, why, log=print, send=None):
    st = load_state(work); d = st.get("deploy") or {}
    good, bad = d.get("good"), d.get("sha")
    if not good or not bad: return False
    r = _git(src, "checkout", "-q", "--detach", good)
    if r.returncode: log("rollback failed:", r.stderr.strip()[:200]); return False
    st.setdefault("bad", []).append(bad); st["bad"] = st["bad"][-50:]
    st["deploy"] = None; st["last_rollback"] = {"from": bad, "to": good, "at": int(time.time()), "why": why}; save_state(work, st)
    log("gate: ROLLED BACK", bad[:7], "->", good[:7], why)
    if send: send("↩️ تراجع تلقائي: الإصدار %s سبّب عطلا فعاد الموقع إلى %s\nالسبب: %s" % (bad[:7], good[:7], why))
    return True

def boot_guard(src, work, log=print, send=None, now=time.time):
    """call FIRST at runner start. Returns True if it rolled back (the caller must then exit so systemd restarts on good code)."""
    st = load_state(work); d = st.get("deploy")
    if not d: return False
    t = now()
    if t - d.get("at", 0) > PROBATION_MIN * 60: return False
    d["boots"] = [b for b in d.get("boots", []) if t - b < 300] + [t]; save_state(work, st)
    if len(d["boots"]) >= 3: return rollback(src, work, "المشغّل توقف %d مرات خلال 5 دقائق بعد التحديث" % len(d["boots"]), log, send)
    return False

def probation(src, work, problems, restart, log=print, send=None, sleep=time.sleep, now=time.time):
    """thread: at the end of the probation of a deploy, roll back if the deploy broke a healthy platform"""
    while True:
        try:
            st = load_state(work); d = st.get("deploy")
            if d and now() - d.get("at", 0) >= PROBATION_MIN * 60:
                p = problems() if d.get("healthy_before") else {}
                if p:
                    if rollback(src, work, "بعد التحديث: " + "؛ ".join(list(p.values())[:3])[:200], log, send): restart(); return
                else:
                    st["deploy"] = None; st["last_good"] = d.get("sha"); save_state(work, st); log("gate: deploy", d.get("sha", "")[:7], "passed probation")
        except Exception as e: log("gate probation error:", type(e).__name__, e)
        sleep(60)
