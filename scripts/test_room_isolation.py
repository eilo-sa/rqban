"""Rooms share one origin (rqban.app), so browser storage is shared between them. Anything that holds a room's own content
(alert history, seen-flags of a room's alerts) must be keyed by room, or one room's alerts show up in the other
(owner, 15 Dec: Bab al-Mandab shipping alert inside the Lebanon room). Only these keys are shared on purpose."""
import os, re, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SHARED = {"rq_in", "rq_tok", "rq_gd", "rq-theme", "rq_perf", "rq_tv", "rq-snd", "rq_dsp", "rq_show_t", "rq_back", "rq_beta_x", "ye-map", "rq-tle"}
fails = []
for f in ("countries/yemen/index.html", "countries/lebanon/index.html", "countries/iran/index.html", "countries/sudan/index.html", "countries/palestine/index.html", "countries/iraq/index.html"):
    s = open(os.path.join(ROOT, f), encoding="utf-8").read()
    keys = set(re.findall(r"(?:localStorage|sessionStorage)\.(?:getItem|setItem|removeItem)\('([\w\-]+)'(\+RQR)?", s))
    for k, ns in keys:
        if k not in SHARED and not ns: fails.append("%s: storage key '%s' is not keyed by room" % (f, k))
    if "var RQR=" not in s: fails.append(f + ": RQR (room id) missing")
print("FAIL" if fails else "ok", *fails, sep="\n" if fails else " ")
sys.exit(1 if fails else 0)
