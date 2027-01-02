#!/usr/bin/env python3
"""The entry codes (owner, 2 Jan 2027): several named codes, readable, each on its own switch, and who entered with which. No network."""
import json, os, stat, sys, tempfile, time
sys.dont_write_bytecode = True; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import admin as A
A._ctx["work"] = tempfile.mkdtemp(prefix="rqcodes-"); A.time.sleep = lambda s: None
ok = fail = 0
def chk(n, c):
    global ok, fail
    if c: ok += 1
    else: fail += 1; print("FAIL", n)
def no(f, *a, **k):
    try: f(*a, **k); return False
    except ValueError: return True
json.dump({"site": {"pin_on": True, "pin_hash": A._gh("old-one")}}, open(os.path.join(A.adir(), "overrides.json"), "w"))
chk("first run keeps the code in use", A.gate_codes()[0]["hash"] == A._gh("old-one") and not A.gate_view()["codes"][0]["known"])
chk("unreadable before use", no(A.gate_edit, "gate_reveal", {"id": "main"}, "o"))
t0 = A.gate_login("old-one", "1.1.1.1", "devA", "SA", "mobile"); chk("old code enters", A.gate_check(t0))
chk("readable after use", A.gate_edit("gate_reveal", {"id": "main"}, "o")["code"] == "old-one")
legacy = A._sign({"k": "gate", "h": A._gh("old-one")[:12], "exp": time.time() + 99}); chk("a session from before this release goes on", A.gate_check(legacy))
A.gate_edit("gate_add", {"name": "فهد", "code": "fahd77"}, "o"); f = [c for c in A.gate_codes() if c["name"] == "فهد"][0]["id"]
chk("short refused", no(A.gate_edit, "gate_add", {"name": "x", "code": "123"}, "o")); chk("same code refused", no(A.gate_edit, "gate_add", {"name": "x", "code": "fahd77"}, "o"))
chk("same name refused", no(A.gate_edit, "gate_add", {"name": "فهد", "code": "other1"}, "o"))
t1 = A.gate_login("fahd77", "2.2.2.2", "devB", "AE", "desktop"); A.gate_login("fahd77", "2.2.2.2", "devC", "AE", "mobile"); chk("second code enters", A.gate_check(t1))
V = {c["id"]: c for c in A.gate_view()["codes"]}; chk("who entered", V[f]["n"] == 2 and V[f]["devices"] == 2 and V["main"]["n"] == 1)
chk("the log names the code", [r["c"] for r in A.gate_view()["log"]] == [f, f, "main"])
chk("wrong code refused and logged", no(A.gate_login, "nope99", "3.3.3.3", "d", "SA", "mobile") and A.gate_view()["fails24"] == 1)
A.gate_edit("gate_on", {"id": f, "on": False}, "o"); chk("paused", no(A.gate_login, "fahd77", "4.4.4.4") and not A.gate_check(t1) and A.gate_check(t0))
chk("the last live code stays", no(A.gate_edit, "gate_on", {"id": "main", "on": False}, "o") and no(A.gate_edit, "gate_del", {"id": "main"}, "o") and A.gate_check(t0))
A.gate_edit("gate_on", {"id": f, "on": True}, "o"); chk("back on", A.gate_check(t1))
A.gate_edit("gate_edit", {"id": f, "name": "فهد", "code": "", "until": "2020-01-01"}, "o"); chk("expired", no(A.gate_login, "fahd77", "5.5.5.5"))
A.gate_edit("gate_edit", {"id": f, "name": "أبو فهد", "code": "new777", "until": ""}, "o"); chk("changed code ends the old one", not A.gate_check(t1) and A.gate_check(A.gate_login("new777", "6.6.6.6")))
A.gate_edit("gate_del", {"id": "main"}, "o"); chk("deleted", not A.gate_check(t0) and no(A.gate_login, "old-one", "7.7.7.7"))
chk("forged token", not A.gate_check("x.y") and not A.gate_check("") and not A.gate_check(A._sign({"k": "gate", "h": "", "exp": time.time() + 99})))
for p in (A._codes_p(), A._glog_p()): chk("private file", stat.S_IMODE(os.stat(p).st_mode) == 0o600)
pub = json.dumps(A.gate_view(), ensure_ascii=False) + open(os.path.join(A.adir(), "overrides.json")).read() + json.dumps(A.load_overrides()); chk("no code in the view", "new777" not in pub and "6.6.6.6" not in open(A._glog_p()).read())
# who is inside now (owner, 2 Jan 2027)
IP = {"User-Agent": "Mozilla/5.0 (iPhone; CPU iPhone OS 19_2 like Mac OS X) AppleWebKit/605 Version/19.2 Mobile/15E Safari/604.1", "CF-IPCountry": "SA", "CF-IPCity": "Jeddah", "CF-Connecting-IP": "9.9.9.9"}
AN = {"User-Agent": "Mozilla/5.0 (Linux; Android 16; SM-S938B Build/X) AppleWebKit/537.36 Chrome/140.0 Mobile Safari/537.36", "CF-IPCountry": "YE"}
tk = A.gate_login("new777", "9.9.9.9", "devZ", "SA", "mobile"); tk2 = A.gate_login("new777", "9.9.9.8", "devY", "YE", "mobile")
B = lambda t, p="yemen", h=IP, **k: A.gate_beat(dict({"tok": t, "p": p, "z": "Asia/Riyadh", "g": "ar", "w": "402×874"}, **k), h)
chk("present", B(tk) == {"ok": True} and B(tk2, "front", AN) == {"ok": True}); L = {x["cc"]: x for x in A.devs_view()}; z = L["SA"]
chk("what is known", z["on"] and z["p"] == "yemen" and z["os"] == "iOS 19.2" and z["md"] == "iPhone" and z["br"] == "Safari" and z["city"] == "Jeddah" and L["YE"]["md"] == "SM-S938B" and L["YE"]["br"] == "Chrome")
chk("only our own tokens count", not B("x.y")["ok"] and not B(tk, "nowhere")["ok"] and "9.9.9.9" not in open(A._devs_p()).read() and stat.S_IMODE(os.stat(A._devs_p()).st_mode) == 0o600)
chk("no markup from a browser", "<" not in json.dumps((B(tk, m="<img src=x>", z="<b>"), A.devs_view())))
A.dev_edit("dev_name", {"id": z["d"], "name": "جوال أحمد"}, "o"); B(tk); chk("named", [x["name"] for x in A.devs_view() if x["d"] == z["d"]] == ["جوال أحمد"])
A.dev_edit("dev_kick", {"id": z["d"]}, "o"); chk("put out, the others stay", B(tk).get("out") and not A.gate_check(tk) and A.gate_check(tk2) and B(tk2, "front", AN)["ok"] and not [x for x in A.devs_view() if x["d"] == z["d"]][0]["on"])
tk = A.gate_login("new777", "9.9.9.9", "devZ", "SA", "mobile"); chk("comes back with the code", A.gate_check(tk) and B(tk)["ok"])
A.dev_edit("dev_block", {"id": z["d"], "on": True}, "o"); chk("blocked", B(tk).get("out") and no(A.gate_login, "new777", "9.9.9.9", "devZ") and A.gate_check(tk2))
A.dev_edit("dev_block", {"id": z["d"], "on": False}, "o"); chk("unblocked", A.gate_check(A.gate_login("new777", "9.9.9.9", "devZ")))
for q in A._PRES.values(): q["l"] -= 80
chk("gone after a minute", not any(x["on"] for x in A.devs_view())); A.dev_edit("dev_del", {"id": z["d"]}, "o"); chk("deleted with its log", z["d"] not in json.dumps(A.gate_view()))
root = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); import glob, re as _re
W = {(_re.search(r"<script>/\* who is inside.*?</script>", open(p, encoding="utf-8").read(), _re.S) or [""])[0] for p in [os.path.join(root, "index.html")] + glob.glob(os.path.join(root, "countries", "*", "index.html"))}
chk("same code in every page", len(W) == 1 and "" not in W); chk("said in the privacy page and at the door", "متصل الآن" in open(os.path.join(root, "legal", "index.html"), encoding="utf-8").read() and "يرى مدير المنصة جهازك" in open(os.path.join(root, "index.html"), encoding="utf-8").read())
print("gate code checks: ok", ok, "fail", fail); sys.exit(1 if fail else 0)
