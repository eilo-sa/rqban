#!/usr/bin/env python3
"""Owner's standing order (2 Jan 2027): every change on the platform shows in the dashboard in the same release.
No network. Builds the real state from the real registries and fails the deploy when a room, feed, task, setting, action,
event type or alert source exists on the platform but has no place in admin.html, or when sample data / dead buttons come back."""
import glob, json, os, re, sys, tempfile
SRC = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); T = tempfile.mkdtemp(prefix="rqpanel-")
os.environ.update(RQ_SRC=SRC, RQ_WORK=os.path.join(T, "nowork"), RQ_WWW=os.path.join(T, "www"), PYTHONDONTWRITEBYTECODE="1"); sys.dont_write_bytecode = True
sys.path[:0] = [os.path.join(SRC, "server"), os.path.join(SRC, "scripts")]
import runner as R, admin as A
P = open(os.path.join(SRC, "admin.html"), encoding="utf-8").read(); S = open(os.path.join(SRC, "server", "admin.py"), encoding="utf-8").read()
ok = fail = 0
def chk(name, cond, why=""):
    global ok, fail
    if cond: ok += 1
    else: fail += 1; print("FAIL", name, why)
def keys(const):
    m = re.search(r"const %s=\{(.*?)\};" % const, P, re.S); return set(re.findall(r"(?:^|,)'?([\w.]+)'?:['\[{]", m.group(1))) if m else set()
W = os.path.join(T, "work"); os.makedirs(W)
for s in R.NEW_COUNTRIES: os.makedirs(os.path.join(W, s))
A._ctx.update({"work": W, "www": T, "slugs": lambda: ["yemen"] + list(R.NEW_COUNTRIES), "started": 0, "feeds": lambda: R.FEEDS, "countries": lambda: R.NEW_COUNTRIES,
  "scripts": lambda: {s: {"lane": n, "every": e, "feed": R.SCRIPT_FEED.get(s)} for n, its in R.LANES.items() for s, e, _ in its}, "base_control": R.base_control, "apply": lambda: None,
  "write_status": lambda: None, "version": lambda: "t", "logs": lambda: [], "last_err": lambda: {}, "intervals": lambda: {}, "poll": lambda: 120, "lanes": lambda: {}, "pipeline": lambda *a: None})
D = A.build_state()

# 1. rooms: every folder in countries/ is a room of the panel, by the server's own list
folders = {os.path.basename(os.path.dirname(p)) for p in glob.glob(os.path.join(SRC, "countries", "*", "index.html"))}
chk("all rooms in the state", folders == {r[0] for r in D["rooms"]}, str(folders ^ {r[0] for r in D["rooms"]}))
chk("room names", all(r[1] and r[1] != r[0] for r in D["rooms"]), str(D["rooms"]))
chk("no hand-written room list", "'sudan'" not in P and "'palestine'" not in P)
# 2. data sources and tasks have an Arabic name
feeds = set(R.FEEDS) | {f for c in R.NEW_COUNTRIES.values() for f in (c.get("feeds") or {}).values()}
tasks = {s for its in R.LANES.values() for s, _, _ in its} | {i[0] for c in R.NEW_COUNTRIES.values() for its in c["lanes"].values() for i in its}
chk("feed names", not feeds - keys("FEEDN"), str(feeds - keys("FEEDN"))); chk("task names", not tasks - keys("TASKN"), str(tasks - keys("TASKN")))
# 3. everything the server accepts can be reached from the panel
acts = set(re.findall(r'\ba == "(\w+)"', S)) | {x for g in re.findall(r"\ba in \(([^)]*)\)", S) for x in re.findall(r'"(\w+)"', g)}
sent = set(re.findall(r"action(?:\(|:\s?)'(\w+)'", P)) | set(re.findall(r"'((?:gate|ev)_\w+)'", P))
chk("actions found", len(acts) > 15, str(acts)); chk("every action has a control", not acts - sent, str(acts - sent))
chk("every action has a name in the log", not (acts - {"gate_add"}) - keys("ACT"), str(acts - keys("ACT")))
secs = set(re.findall(r'(?:"(\w+)" in (?:patch|b|p|body))', S[S.index("def validate("):S.index("def merge_save(")]) or re.findall(r'if "(\w+)" in', S[S.index("def validate("):S.index("def merge_save(")]))
SHOWN = {"country_cfg", "lebanon_occ", "lebanon_roads", "feeds", "intervals", "paused", "channels", "ban_phrases_extra", "reject_sources_extra", "budget", "maintenance", "site", "review"}
chk("settings known", secs and not secs - SHOWN, str(secs - SHOWN)); chk("every setting has a control", all(re.search(r"\b%s\b" % s, P[P.index("const siteB="):]) for s in secs), str([s for s in secs if not re.search(r"\b%s\b" % s, P[P.index("const siteB="):])]))
# 4. every event type of every room is known by name (read from the room pages)
K = D["kind_names"]; typ = set()
for p in glob.glob(os.path.join(SRC, "countries", "*", "index.html")):
    m = re.search(r"const TYP=\{(.*?)\};", open(p, encoding="utf-8").read(), re.S)
    if m: typ |= set(re.findall(r"([a-z]\w+):\{n:", m.group(1)))
chk("event types named", len(typ) > 8 and not typ - set(K), str(typ - set(K)))
# 5. approved / alert sources and deploys come from their own files
import approved_sources as AS
F = D["front"]; chk("approved sources shown", F["approved"]["alerts"] == AS.ALERTS and F["approved"]["shared"] == AS.SHARED and F["approved"]["lebanon"] == AS.LEBANON)
chk("deploys from git", "log" in D["deploys"])
# 6. one panel, no sample data, no dead button
chk("one panel", "location.replace(\"/admin\"" in open(os.path.join(SRC, "admin2.html"), encoding="utf-8").read())
chk("no sample data", not re.search(r"samplePipe|sample data|غير مربوط|بيانات تجريبية للعرض", P))
have = set(re.findall(r"(?:^|[\s,{])(?:async )?(\w+)(?:\([^)]*\)\{|:)", P[P.index("const A={"):P.index("document.addEventListener('click',ev=>{const t=ev.target.closest('[data-a]")]))
used = set(re.findall(r'data-a="([a-z]\w*)', P)) | set(re.findall(r"btn\('([a-z]\w*)", P)) | set(re.findall(r"sw\('([a-z]\w*)", P))
chk("every button does something", len(used) > 40 and not used - have, str(used - have))
pages = set(re.findall(r"\['(\w+)','[^']+'(?:,'\w+')?\]", P[P.index("const NAV=["):P.index("const REL=")])); defs = set(re.findall(r"^(\w+)\(\)\{", P, re.M)) | {"overview"}
chk("every page exists", len(pages) > 25 and not pages - defs, str(pages - defs))
# 7. no entry code ever leaves with the state
chk("no code in the state", "hash" not in json.dumps(D["gate"]) and "pin_hash" not in json.dumps(D["overrides"]))
print("panel checks: ok", ok, "fail", fail); sys.exit(1 if fail else 0)
