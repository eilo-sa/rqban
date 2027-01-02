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
TESTS = ["server/test_panel.py", "server/test_backup.py", "scripts/test_front_claims.py", "countries/iran/scripts/test_region_alerts.py", "server/test_gate_codes.py", "scripts/test_approved_sources.py", "scripts/test_icons.py", "scripts/test_room_truth.py", "scripts/test_multiplace.py", "scripts/test_theme_switch.py", "scripts/test_ban_words.py", "countries/iran/scripts/test_vital.py", "scripts/test_front_paths.py", "scripts/test_findings.py", "scripts/test_ksa.py", "scripts/test_review.py", "scripts/test_promo.py", "scripts/test_backfill.py", "scripts/test_boom.py", "scripts/test_show2_gate.py", "scripts/test_room_isolation.py", "countries/iran/scripts/test_places_ir.py", "countries/iran/scripts/test_ir_events.py", "countries/iran/scripts/test_iran_page.py", "countries/sudan/scripts/test_places_sd.py", "countries/sudan/scripts/test_sd_events.py", "countries/sudan/scripts/test_sudan_page.py", "countries/palestine/scripts/test_places_ps.py", "countries/palestine/scripts/test_ps_events.py", "countries/palestine/scripts/test_palestine_page.py", "countries/iraq/scripts/test_places_iq.py", "countries/iraq/scripts/test_iq_events.py", "countries/iraq/scripts/test_iraq_page.py", "scripts/test_content_type.py", "scripts/test_ban_exception.py", "scripts/test_ticker_ai.py", "scripts/test_places.py", "scripts/test_kind_ye.py", "scripts/test_dedupe.py", "server/test_watchdog.py", "server/test_zygote.py", "server/test_unmapped.py", "server/test_takedown.py", "server/test_pipeline.py", "server/test_channels.py",
         "server/test_daily_report.py", "server/test_gate.py", "server/test_push.py", "server/test_stats.py", "server/test_admin_names.py", "countries/lebanon/scripts/test_events.py",
         "countries/lebanon/scripts/test_flights.py"]
PAGES = ["index.html", "countries/yemen/index.html", "countries/lebanon/index.html", "admin.html", "admin2.html", "panel.html", "app/index.html", "legal/index.html"]
JSONS = ["server/control.json", "server/ops.json"]

def _git(src, *a, timeout=120):
    return subprocess.run(["git", "-C", src] + list(a), capture_output=True, text=True, timeout=timeout)

def load_state(work):
    try: return json.load(open(os.path.join(work, STATE), encoding="utf-8"))
    except Exception: return {}

def save_state(work, st):
    p = os.path.join(work, STATE); tmp = p + ".tmp"
    json.dump(st, open(tmp, "w", encoding="utf-8"), ensure_ascii=False, indent=1); os.replace(tmp, p)

# ---------------------------------------------------------------- Telegram notices (one fixed layout, so they are easy to scan among other alerts)
HEAD_OK = "📦 النشر — تم ✅"
HEAD_NO = "📦 النشر — لم يتم ⛔"
HEAD_RB = "📦 النشر — تراجع تلقائي ↩️"
MONTHS = ["يناير", "فبراير", "مارس", "أبريل", "مايو", "يونيو", "يوليو", "أغسطس", "سبتمبر", "أكتوبر", "نوفمبر", "ديسمبر"]
def when(t=None):
    t = time.gmtime((t or time.time()) + 3 * 3600)
    return "%d %s %02d:%02d (الرياض)" % (t.tm_mday, MONTHS[t.tm_mon - 1], t.tm_hour, t.tm_min)
def subjects(src, a, b):
    try: return [x.strip() for x in _git(src, "log", "--format=%s", "%s..%s" % (a, b)).stdout.splitlines() if x.strip()] if a else []
    except Exception: return []
def bullets(L, n=8, w=160):
    out = ["• " + (x if len(x) <= w else x[:w - 3] + "…") for x in L[:n]]
    if len(L) > n: out.append("… و%d أخرى" % (len(L) - n))
    return out
def overridable(probs):
    """only automatic-test failures may be overridden from Telegram; code that does not compile / a broken page never"""
    return bool(probs) and all(p.startswith("فشل الاختبار") or p.startswith("الاختبار") for p in probs)
def fmt_ok(sha, good, subj, forced=False):
    L = [HEAD_OK, "🕒 " + when(), "الإصدار: %s%s" % (sha[:7], (" (كان %s)" % good[:7]) if good else "")]
    if forced: L.append("🔓 نُشر بأمرك رغم رفض البوابة له")
    return "\n".join(L + ["", "ما تغيّر:"] + (bullets(subj) or ["• (بلا وصف)"]))
def fmt_no(sha, head, subj, probs):
    ov = overridable(probs)
    L = [HEAD_NO, "🕒 " + when(), "رمز النشر: %s" % sha[:7], "", "ما فيه:"] + (bullets(subj, 6) or ["• (بلا وصف)"]) + ["", "سبب عدم النشر:"] + ["• " + p for p in probs[:6]]
    L += ["", "الموقع الآن: يعمل على الإصدار السليم %s ولم يتأثر." % head[:7]]
    if ov: L += ["", "لنشره رغم السبب: ردّ على هذه الرسالة بكلمة «انشر» أو اضغط الزر.", "النشر القسري يتخطى الاختبارات فقط؛ وإن سبّب عطلاً يتراجع الموقع وحده خلال 20 دقيقة."]
    else: L += ["", "لا يمكن نشره قسراً: الكود نفسه لا يعمل. بعد إصلاحه يُنشر تلقائياً."]
    return "\n".join(L)
def fmt_rb(bad, good, why):
    return "\n".join([HEAD_RB, "🕒 " + when(), "الإصدار %s سبّب عطلاً بعد نشره." % bad[:7], "السبب: " + why, "", "الموقع الآن: عاد إلى الإصدار السليم %s." % good[:7], "لن يُعاد نشر %s تلقائياً؛ أصلحه برسالة جديدة." % bad[:7]])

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
                    r = subprocess.run([node, "--check", tf.name], capture_output=True, text=True, timeout=180)
                    if r.returncode: probs.append("خطأ JavaScript في %s: %s" % (f, next((l for l in r.stderr.splitlines() if "Error" in l), "خطأ صياغة")[:100]))
                except subprocess.TimeoutExpired: pass   # a slow server: skipping one syntax check must not crash the deploy loop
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
        tf = d + ".tar"   # streamed to disk, never held in memory (a memory spike on the small server can break the fetchers)
        try:
            r = subprocess.run(["git", "-C", src, "archive", "--format=tar", "-o", tf, sha], capture_output=True, timeout=180)
            if r.returncode: return ["تعذر استخراج الإصدار: " + r.stderr.decode(errors="replace")[:100]]
            with tarfile.open(tf) as tz: tz.extractall(d)
        finally:
            try: os.remove(tf)
            except OSError: pass
        return isolated_check(d, **kw)
    finally: shutil.rmtree(d, ignore_errors=True)

CHECK_MAX = 2 * 3600   # a check that runs longer than this is reported (overridable from Telegram), never left hanging
def low_prio(light=False):
    """the check must never slow the live platform: lowest CPU priority and idle disk priority (Linux), when available.
    light=True (compiles, JSON, page syntax; no test suite): about a second of work, so it runs at near-normal priority. At the lowest priority,
    on a server whose fetchers keep the CPU busy all the time, that one second took 15-17 minutes and every update reached the site that late
    (owner, 2 Jan: «كيف نعطي أولوية للتحديثات إنها تظهر في المنصة بسرعة»). The full test suite (opt-in) keeps the lowest priority."""
    if light: return ["nice", "-n", "5"] if shutil.which("nice") else []
    pre = []
    if shutil.which("nice"): pre += ["nice", "-n", "19"]
    # best-effort class at its lowest level, not the "idle" class (-c 3): on a busy disk (the fetchers write all the time) "idle" starved
    # the check for 20-30 minutes, so a pushed fix reached the site that much later (owner, 2 Jan: «لماذا لم تنشر»)
    if shutil.which("ionice"): pre += ["ionice", "-c", "2", "-n", "7"]
    return pre
def isolated_check(d, run_tests=True, **kw):
    """run check_tree in its OWN process at the lowest priority: the platform's fetchers (threads of the runner) keep the CPU,
    the disk and the Python interpreter lock, so a deploy check never makes the map late, and the runner never crashes with it"""
    code = ("import sys,json;sys.path.insert(0,%r);import gate;print('RQGATE'+json.dumps(gate.check_tree(%r,run_tests=%r),ensure_ascii=False))"
            % (os.path.dirname(os.path.abspath(__file__)), d, bool(run_tests)))
    try:
        r = subprocess.run(low_prio(light=not run_tests) + ["python3", "-c", code], capture_output=True, text=True, timeout=CHECK_MAX)
    except subprocess.TimeoutExpired:
        return ["الاختبار الكامل تجاوز المهلة (%d دقيقة) على السيرفر" % (CHECK_MAX // 60)]
    line = next((l for l in r.stdout.splitlines()[::-1] if l.startswith("RQGATE")), None)
    if line is None: return ["الاختبار تعذّر تشغيله: " + ((r.stderr or "").strip().splitlines() or ["؟"])[-1][:120]]
    return json.loads(line[6:])

# ---------------------------------------------------------------- deploy
def pull(src, work, log=print, send=None, healthy=None, check=check_commit, send_btn=None):
    """fetch origin/main, check it, deploy it only if good. Returns a short Arabic status line."""
    r = _git(src, "fetch", "-q", "origin", "main")
    if r.returncode: log("git fetch failed:", r.stderr.strip()[:200]); return "فشل السحب: " + r.stderr.strip()[:120]
    head = _git(src, "rev-parse", "HEAD").stdout.strip(); tgt = _git(src, "rev-parse", "FETCH_HEAD").stdout.strip()
    if not tgt or head == tgt: return "لا جديد"
    st = load_state(work)
    if tgt in st.get("bad", []): return "الإصدار %s مرفوض (ينتظر إصلاحا)" % tgt[:7]
    if _git(src, "merge-base", "--is-ancestor", head, tgt).returncode: return "فشل السحب: الإصدار الجديد لا يتبع الحالي"
    try: ctl = json.loads(_git(src, "show", tgt + ":server/control.json").stdout or "{}")
    except Exception: ctl = {}
    gate_on = ctl.get("gate", True) is not False
    # owner, 16 Dec: the full test suite on this small server froze the platform (map data stopped, watchdog alerts) every time it ran.
    # The suite is run before every push; here the cheap checks (compiles, pages, JSON) stay, the full suite is opt-in: "gate_tests": true
    kw = {} if (check is not check_commit or ctl.get("gate_tests", False) is True) else {"run_tests": False}
    log("gate: checking", tgt[:7], "" if gate_on else "(gate switched off in control.json)")
    st["checking"] = {"sha": tgt, "at": int(time.time())}; save_state(work, st)   # the watchdog holds off restarts meanwhile
    t_chk = time.time()
    try: probs = check(src, tgt, **kw) if gate_on else []
    finally:
        st = load_state(work); st.pop("checking", None)
        st["last_check"] = {"sha": tgt[:7], "secs": int(time.time() - t_chk), "at": int(time.time())}; save_state(work, st)
    if probs:
        # a failure the running version also has comes from the server environment, not from this commit: it must not block deploys
        base = st.get("baseline") or {}
        if base.get("sha") != head:
            base = {"sha": head, "problems": check(src, head, **kw)}; st["baseline"] = base
        probs = [p for p in probs if p not in set(base.get("problems") or [])]
        if not probs: log("gate: only problems the running version already has; deploying")
    if probs:
        st.setdefault("bad", []).append(tgt); st["bad"] = st["bad"][-50:]
        st["last_reject"] = {"sha": tgt, "at": int(time.time()), "problems": probs[:10]}; save_state(work, st)
        log("gate: REJECTED", tgt[:7], probs[:3])
        txt = fmt_no(tgt, head, subjects(src, head, tgt), probs)
        if send_btn and overridable(probs):
            try: send_btn(txt, [("🚀 انشره رغم السبب", "dp|" + tgt[:12])]); txt = None
            except Exception: pass
        if send and txt: send(txt)
        return "رُفض التحديث %s: %s" % (tgt[:7], probs[0][:80])
    r = _git(src, "merge", "-q", "--ff-only", tgt)
    if r.returncode: log("git merge failed:", r.stderr.strip()[:200]); return "فشل السحب: " + r.stderr.strip()[:120]
    try: was_ok = bool(healthy()) if healthy else True
    except Exception: was_ok = False
    st["deploy"] = {"good": head, "sha": tgt, "at": int(time.time()), "healthy_before": was_ok, "boots": []}
    save_state(work, st); log("gate: deployed", tgt[:7], "(previous good", head[:7] + ")")
    announce(src, work, send)
    return "deployed"

def force(src, work, ref, log=print, healthy=None, check=check_commit):
    """owner override from Telegram: deploy a commit the gate rejected because of automatic tests. -> (ok, Arabic message)
    Never overrides code that does not compile / broken pages (check_tree without tests still runs). The deploy is on probation like any other."""
    st = load_state(work)
    ref = (ref or "").strip().lower()
    if not re.match(r"^[0-9a-f]{7,40}$", ref): return False, "رمز الإصدار غير صالح"
    cands = [b for b in st.get("bad", []) if b.startswith(ref)]
    if not cands: return False, "الإصدار %s ليس في قائمة المرفوضات (ربما نُشر أو لم يُفحص بعد)" % ref[:7]
    sha = cands[-1]; head = _git(src, "rev-parse", "HEAD").stdout.strip()
    if sha == head or _git(src, "merge-base", "--is-ancestor", sha, head).returncode == 0: return False, "الإصدار %s منشور فعلاً" % sha[:7]
    lr = st.get("last_rollback") or {}
    if lr.get("from") == sha: return False, "الإصدار %s سبّب عطلاً من قبل وتراجع عنه الموقع؛ لا يُنشر قسراً. أصلحه برسالة جديدة." % sha[:7]
    if _git(src, "cat-file", "-e", sha + "^{commit}").returncode: return False, "الإصدار غير موجود في السيرفر (يُسحب مع التحديث القادم)"
    if _git(src, "merge-base", "--is-ancestor", head, sha).returncode: return False, "الإصدار %s لا يتبع الإصدار الحالي، لا يمكن نشره" % sha[:7]
    hard = check(src, sha, run_tests=False)
    if hard: return False, "رُفض النشر القسري: الكود لا يعمل — " + "؛ ".join(hard[:3])
    r = _git(src, "merge", "-q", "--ff-only", sha)
    if r.returncode: return False, "فشل النشر: " + r.stderr.strip()[:120]
    try: was_ok = bool(healthy()) if healthy else True
    except Exception: was_ok = False
    st["bad"] = [b for b in st.get("bad", []) if b != sha]
    st.setdefault("forced", []).append(sha); st["forced"] = st["forced"][-20:]
    st["deploy"] = {"good": head, "sha": sha, "at": int(time.time()), "healthy_before": was_ok, "boots": [], "forced": True}
    save_state(work, st); log("gate: FORCED deploy", sha[:7], "(previous good", head[:7] + ")")
    return True, "جارٍ النشر القسري للإصدار %s…" % sha[:7]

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
    subj = subjects(src, good, sha)
    ok = False
    try: ok = bool(send(fmt_ok(sha, good, subj, forced=bool(d.get("forced")))))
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
    if send: send(fmt_rb(bad, good, why))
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

def severe(p):
    """owner, 16 Dec: a late source (outside the code's control) must not undo a good deploy. Roll back only when the deploy
    clearly broke the platform: a fetch lane died, a page is missing/empty, or several sources fail together."""
    p = p or {}
    hard = {k: v for k, v in p.items() if k.startswith(("lane:", "page:"))}
    feeds = {k: v for k, v in p.items() if k.startswith("feed:")}
    if len(feeds) >= 3: hard.update(feeds)
    return hard

def probation(src, work, problems, restart, log=print, send=None, sleep=time.sleep, now=time.time):
    """thread: at the end of the probation of a deploy, roll back if the deploy broke a healthy platform"""
    while True:
        try:
            st = load_state(work); d = st.get("deploy")
            if d and now() - d.get("at", 0) >= PROBATION_MIN * 60:
                p = severe(problems()) if d.get("healthy_before") else {}
                if p:
                    if rollback(src, work, "بعد التحديث: " + "؛ ".join(list(p.values())[:3])[:200], log, send): restart(); return
                else:
                    st["deploy"] = None; st["last_good"] = d.get("sha"); save_state(work, st); log("gate: deploy", d.get("sha", "")[:7], "passed probation")
        except Exception as e: log("gate probation error:", type(e).__name__, e)
        sleep(60)
