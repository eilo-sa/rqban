#!/usr/bin/env python3
"""Effective source list (no network): the dashboard's saved list keeps what it switched off, a repo source missing from it is still
fetched, a country never takes another country's outlet, and a permanently banned source (المصدر أونلاين, 15 Dec 2026) never comes back:
not from the repo, a saved dashboard list, a country list, a re-save or another handle with the same name."""
import sys, os, json, tempfile
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H); sys.path.insert(0, os.path.join(os.path.dirname(H), "scripts"))
os.environ.setdefault("RQ_ADMIN_DIR", tempfile.mkdtemp())
import admin as A
A._ctx["work"] = tempfile.mkdtemp()
import banned_sources as B
ok = bad = 0
def chk(m, c):
    global ok, bad
    if c: ok += 1
    else: bad += 1; print("FAIL", m)
chs = lambda c: [e["ch"] for e in c["news_policy"]["telegram_channels"]]
REPO = [{"ch": "AlHadath", "name": "الحدث"}, {"ch": "ajanews", "name": "الجزيرة"}, {"ch": "asharqnews", "name": "الشرق", "tier": 2}]
base = {"news_policy": {"telegram_channels": REPO}}
OV = {}
A.load_overrides = lambda: json.loads(json.dumps(OV))
A._countries = lambda: {"lebanon": {"exclude_channels": ["ajanews"], "extra_channels": [{"ch": "LBCI_NEWS", "name": "LBCI"}]}}
chk("no dashboard list -> repo list", chs(A.effective_control(base)) == ["AlHadath", "ajanews", "asharqnews"])
OV = {"channels": [{"ch": "AlHadath", "name": "الحدث"}, {"ch": "ajanews", "name": "الجزيرة", "enabled": False}]}
c = chs(A.effective_control(base))
chk("a repo source missing from the saved list is fetched", "asharqnews" in c)
chk("switched off in the dashboard stays off", "ajanews" not in c)
OV = {"countries": {"lebanon": {"channels": [{"ch": "LBCI_NEWS", "name": "LBCI"}]}}}
A.write_country_controls(base)
lb = chs(json.load(open(os.path.join(A.adir(), "control_eff_lebanon.json"), encoding="utf-8")))
chk("country list keeps its own", "LBCI_NEWS" in lb)
chk("excluded outlet is not added to a country's list", "ajanews" not in lb)
# ---- the permanent ban
BAD = [{"ch": "almasdaronline", "name": "المصدر أونلاين", "tier": 3}, {"ch": "AlMasdarOnline2", "name": "المصدر اونلاين"}, {"ch": "x_news", "name": "المصدر أون لاين"}]
chk("banned lists identical", A.BANNED_CH == B.BANNED_CH and A.BANNED_NAME.pattern == B.BANNED_NAME.pattern)
for e in BAD: chk("banned: " + e["ch"], A.banned_src(e) and B.banned(e["ch"], e["name"]))
chk("approved sources not banned", not any(A.banned_src(e) for e in REPO))
OV = {}
chk("banned in the repo list -> dropped", chs(A.effective_control({"news_policy": {"telegram_channels": REPO + BAD}})) == ["AlHadath", "ajanews", "asharqnews"])
OV = {"channels": [dict(BAD[0], enabled=True), {"ch": "AlHadath", "name": "الحدث"}]}
chk("banned in a saved dashboard list -> dropped", "almasdaronline" not in chs(A.effective_control(base)))
chk("a dashboard save cannot add it", [e["ch"] for e in A._channels(BAD + REPO)] == ["AlHadath", "ajanews", "asharqnews"])
OV = {"countries": {"lebanon": {"channels": [BAD[0], {"ch": "LBCI_NEWS", "name": "LBCI"}]}}}
A.write_country_controls({"news_policy": {"telegram_channels": REPO + BAD}})
lb = chs(json.load(open(os.path.join(A.adir(), "control_eff_lebanon.json"), encoding="utf-8")))
chk("banned never in a country list", not any(B.banned(x) for x in lb) and "LBCI_NEWS" in lb)
R = os.path.dirname(H)
cj = json.load(open(os.path.join(R, "server", "control.json"), encoding="utf-8"))
chk("not in server/control.json", not any(B.banned(e.get("ch"), e.get("name")) for e in cj["news_policy"]["telegram_channels"]))
import fetch_ticker as T
chk("not in the scripts' default list", not any(B.banned(e["ch"], e["name"]) for e in T.DEFAULT_CH))
os.environ["RQ_CONTROL"] = os.path.join(A.adir(), "c.json"); json.dump({"news_policy": {"telegram_channels": REPO + BAD}}, open(os.environ["RQ_CONTROL"], "w"))
chk("scripts drop it even if a control file lists it", [c["ch"] for c in T.channels()] == ["AlHadath", "ajanews", "asharqnews"])
print("channel checks: ok", ok, "fail", bad); sys.exit(1 if bad else 0)
