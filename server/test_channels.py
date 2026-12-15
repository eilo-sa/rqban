#!/usr/bin/env python3
"""Source lists: a list saved from the dashboard keeps its choices (a channel switched off stays off), but a source added to the
repo later is still fetched (15 Dec: المصدر أونلاين was never read because an older saved list replaced the repo list).
A country never takes another country's own outlet (exclude_channels). No network."""
import os, sys, json, tempfile
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import admin as A
bad = ok = 0
def chk(m, c):
    global ok, bad
    if c: ok += 1
    else: bad += 1; print("FAIL", m)
W = tempfile.mkdtemp(); A._ctx["work"] = W; A._ctx["src"] = W
REPO = [{"ch": "AlHadath", "name": "الحدث"}, {"ch": "ajanews", "name": "الجزيرة"}, {"ch": "almasdaronline", "name": "المصدر أونلاين", "tier": 3}]
base = {"news_policy": {"telegram_channels": REPO}}
OV = {}
A.load_overrides = lambda: OV
A._countries = lambda: {"lebanon": {"exclude_channels": ["almasdaronline"], "extra_channels": [{"ch": "LBCI_NEWS", "name": "LBCI"}, {"ch": "aljadeed_news", "name": "الجديد"}]}}
A.adir = lambda: W
chs = lambda c: [e["ch"] for e in c["news_policy"]["telegram_channels"]]
# no saved list: the repo list as is
chk("no dashboard list -> repo list", chs(A.effective_control(base)) == ["AlHadath", "ajanews", "almasdaronline"])
# an older saved list that never had المصدر أونلاين, and Al Jazeera switched off
OV.update({"channels": [{"ch": "AlHadath", "name": "الحدث", "enabled": True}, {"ch": "ajanews", "name": "الجزيرة", "enabled": False}]})
c = chs(A.effective_control(base))
chk("a repo source missing from the saved list is fetched", "almasdaronline" in c)
chk("a source switched off in the dashboard stays off", "ajanews" not in c)
chk("saved choices keep their order first", c[0] == "AlHadath")
chk("no 'enabled' key leaks to the scripts", all("enabled" not in e for e in A.effective_control(base)["news_policy"]["telegram_channels"]))
# country without its own saved list: shared list minus the excluded Yemeni outlet, plus its own channels
A.write_country_controls(base)
lb = json.load(open(os.path.join(W, "control_eff_lebanon.json")))
chk("Lebanon never takes the Yemeni outlet", "almasdaronline" not in chs(lb))
chk("Lebanon gets its own channels", {"LBCI_NEWS", "aljadeed_news"} <= set(chs(lb)))
# country with its own saved list that predates a new Lebanese channel, and LBCI switched off
OV["countries"] = {"lebanon": {"channels": [{"ch": "LBCI_NEWS", "name": "LBCI", "enabled": False}, {"ch": "AlHadath", "name": "الحدث", "enabled": True}]}}
A.write_country_controls(base)
lb = chs(json.load(open(os.path.join(W, "control_eff_lebanon.json"))))
chk("a country's new channel is added to its old saved list", "aljadeed_news" in lb)
chk("a country's switched-off channel stays off", "LBCI_NEWS" not in lb)
chk("excluded outlet is not added to a country's saved list", "almasdaronline" not in lb)
print("channels checks: ok", ok, "fail", bad); sys.exit(1 if bad else 0)
