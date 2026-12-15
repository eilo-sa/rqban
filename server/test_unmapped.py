#!/usr/bin/env python3
"""«أخبار لم تُضف على الخريطة» (no network): one organized message per country, each post sent once, nothing new -> nothing sent,
a failed send is retried next time, long lists are split between items."""
import sys, os, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import unmapped_report as U
ok = bad = 0
def chk(m, c):
    global ok, bad
    if c: ok += 1
    else: bad += 1; print("FAIL", m)
A = {"checked_at": "2026-12-15T06:52:00Z", "hours": 6.0, "missing_feed": [],
     "missing_map": [{"t": "2026-12-14T18:40:03Z", "s": "الحدث", "h": "مصادر من صنعاء: سماع دوي انفجارات في المدينة", "url": "https://t.me/alhadath_brk/144472", "why": "kind=boom"},
                     {"t": "2026-12-14T07:25:40Z", "s": "الجزيرة", "h": "54 غارة على مواقعهم في تعز أمس", "url": "https://t.me/AjaNews/526255", "why": "summary_of_past_day"},
                     {"t": "2026-12-15T00:31:02Z", "s": "الحدث", "h": "اعتراض صاروخ باتجاه الرياض", "url": "https://t.me/alhadath_brk/144507", "why": "kind=drone | target in the Kingdom: no point inside Saudi territory (rule)"}]}
txt, keys = U.message("yemen", A, set())
chk("title", txt.startswith("🟡 أخبار لم تُضف على الخريطة — اليمن"))
chk("Riyadh time", "09:52" in txt and "21:40" in txt)
chk("reasons in Arabic", "دوي انفجارات" in txt and "ملخص" in txt and "داخل المملكة" in txt)
chk("links", "https://t.me/alhadath_brk/144472" in txt and len(keys) == 3)
chk("already sent -> nothing", U.message("yemen", A, set(keys))[0] is None)
w = tempfile.mkdtemp(); sent = []
n = U.tick("", "", w, lambda: ["yemen"], lambda t: sent.append(t) or True, audit=lambda s, ww, slug: A)
chk("first tick sends one message", n == 1 and len(sent) == 1)
n = U.tick("", "", w, lambda: ["yemen"], lambda t: sent.append(t) or True, audit=lambda s, ww, slug: A)
chk("second tick: nothing new, nothing sent", n == 0 and len(sent) == 1)
w2 = tempfile.mkdtemp()
U.tick("", "", w2, lambda: ["yemen"], lambda t: False, audit=lambda s, ww, slug: A)
n = U.tick("", "", w2, lambda: ["yemen"], lambda t: sent.append(t) or True, audit=lambda s, ww, slug: A)
chk("failed send retried", n == 1)
big = dict(A, missing_map=[dict(A["missing_map"][0], url="u%d" % i, h="خبر طويل " * 30) for i in range(40)])
parts = []; U.tick("", "", tempfile.mkdtemp(), lambda: ["lebanon"], lambda t: parts.append(t) or True, audit=lambda s, ww, slug: big)
chk("long list split under the Telegram limit", len(parts) > 1 and all(len(p) <= 4000 for p in parts) and parts[0].startswith("🟡 أخبار لم تُضف على الخريطة — لبنان"))
chk("a failing audit does not stop other countries", U.tick("", "", tempfile.mkdtemp(), lambda: ["yemen", "lebanon"], lambda t: True,
    audit=lambda s, ww, slug: (_ for _ in ()).throw(RuntimeError()) if slug == "yemen" else A) == 1)
print("unmapped report checks: ok", ok, "fail", bad); sys.exit(1 if bad else 0)
