#!/usr/bin/env python3
"""The dashboard's backup (owner, 2 Jan 2027: everything, A to Z): complete, and never a key, an entry code or a visitor's device. No network."""
import json, os, sys, tempfile, zipfile
sys.dont_write_bytecode = True; H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
W = tempfile.mkdtemp(prefix="rqbk-"); S = tempfile.mkdtemp(prefix="rqsrc-"); os.environ["RQ_SRC"] = S
import admin as A
A._ctx["work"] = W; A._ctx["countries"] = lambda: {"iran": {}}
def w(p, t):
    os.makedirs(os.path.dirname(p), exist_ok=True); open(p, "w", encoding="utf-8").write(t if isinstance(t, str) else json.dumps(t))
ok = fail = 0
def chk(n, c):
    global ok, fail
    if c: ok += 1
    else: fail += 1; print("FAIL", n)
AD = A.adir(); X = "SECRETVALUE"
for f in ("index.html", "admin.html", "server/admin.py"): w(os.path.join(S, f), "x")
w(os.path.join(S, ".env"), X)
w(AD + "/overrides.json", {"site": {"pin_on": True, "pin_hash": X}, "review": {"on": True}}); w(AD + "/history/20270101-000000000.json", {"site": {"pin_hash": X}})
for f in ("kinds.json", "kinds_iran.json", "push_cfg.json", "stats/2027-01-01.json", "show/show.json"): w(os.path.join(AD, f), {})
w(AD + "/show/media/a.mp4", "v")
for f in ("secret", "vapid_private", "gate_codes.json", "gate_devices.json", "gate_log.json", "push_subs.json", "push_wake.json", "audit.log", "a_new_private_file.json"): w(os.path.join(AD, f), '"%s"' % X)
w(W + "/events.json", {"items": []}); w(W + "/iran/events.json", {"items": []}); w(W + "/usage.json", '"%s"' % X)
p, _ = A.backup_zip("t"); z = zipfile.ZipFile(p); N = set(z.namelist())
for f in ("MANIFEST.txt", "site/index.html", "site/admin.html", "site/server/admin.py", "managed/overrides.json", "managed/kinds.json", "managed/kinds_iran.json", "managed/push_cfg.json",
          "managed/history/20270101-000000000.json", "managed/stats/2027-01-01.json", "managed/show/show.json", "managed/show/media/a.mp4", "data/yemen/events.json", "data/iran/events.json"): chk("holds " + f, f in N)
chk("settings survive", json.loads(z.read("managed/overrides.json"))["review"]["on"] is True)
chk("nothing private", not [n for n in N if X.encode() in z.read(n)]); chk("zip sound", z.testzip() is None)
os.remove(p); print("backup: %d ok, %d failed" % (ok, fail)); sys.exit(1 if fail else 0)
