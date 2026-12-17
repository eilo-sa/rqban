#!/usr/bin/env python3
"""«أخبار لم تُضف على الخريطة» (no network): one organized message per country, each post sent once, nothing new -> nothing sent,
a failed send is retried next time, long lists are split between items."""
import sys, os, tempfile, json
from datetime import datetime, timezone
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
# ---- ticker report: withheld articles + doubtful urgent, each once
import json as _j
D = {"items": [{"t": "2026-12-15T07:00:00Z", "s": "الجزيرة", "h": "ترمب: على الحوثيين أن يتوقفوا", "url": "https://t.me/x/1", "u": 1, "q": 1},
               {"t": "2026-12-15T07:01:00Z", "s": "الحدث", "h": "غارة على صعدة", "url": "https://t.me/x/2", "u": 1}],
     "held": [{"t": "2026-12-15T06:00:00Z", "s": "MTV لبنان", "h": "بين حروب الإسناد ومبادرة سيادة لبنان", "url": "https://t.me/x/3", "c": "opinion", "why": "عنوان مقال رأي/تحليل"},
              {"t": "2026-12-15T06:30:00Z", "s": "MTV لبنان", "h": "فاتورة إطارات الميليشيا من صحة اللبنانيين", "url": "https://t.me/x/4", "c": "ai:opinion", "why": "القارئ الآلي: رأي"}]}
txt, keys = U.ticker_message("lebanon", D, set())
chk("ticker title", txt.startswith("🧹 شريط الأخبار — لبنان"))
chk("held section with AI count", "🚫 حُجب كمقال/تقرير (2" in txt and "بقرار القارئ الآلي" in txt and "🤖 رأي" in txt and "📏 رأي/تحليل" in txt)
chk("doubtful urgent only the flagged one", "⚠️ عاجل مشكوك فيه (1)" in txt and "غارة على صعدة" not in txt)
chk("ticker keys", len(keys) == 3 and U.ticker_message("lebanon", D, set(keys))[0] is None)
www = tempfile.mkdtemp(); os.makedirs(os.path.join(www, "lebanon", "data"))
_j.dump(D, open(os.path.join(www, "lebanon", "data", "breaking.json"), "w"))
w3 = tempfile.mkdtemp(); sent3 = []
chk("ticker tick sends", U.ticker_tick(www, w3, lambda: ["lebanon", "yemen"], lambda t: sent3.append(t) or True) == 1 and len(sent3) == 1)
chk("ticker tick once", U.ticker_tick(www, w3, lambda: ["lebanon"], lambda t: sent3.append(t) or True) == 0)

btn = []; w4 = tempfile.mkdtemp()
U.ticker_tick(www, w4, lambda: ["lebanon"], lambda t: True, lambda text, b: btn.append((text, b)) or True)
chk("delete button for the doubtful urgent", len(btn) == 1 and btn[0][1][0][1] == "td|https://t.me/x/1" and len(btn[0][1][0][1]) <= 64)

w5 = tempfile.mkdtemp()
U.tick("/x", "/x", w5, lambda: ["yemen"], lambda t: True, lambda *a: {"checked_at": "2026-12-15T09:00:00Z", "hours": 2, "posts_read": 9,
       "missing_feed": [{"t": "2026-12-15T08:00:00Z", "s": "الحدث", "h": "خبر", "url": "https://t.me/x/9"}],
       "missing_map": [{"t": "2026-12-15T08:01:00Z", "s": "الجزيرة", "h": "صاروخ باتجاه الرياض", "url": "https://t.me/x/8", "why": "kind=drone | target in the Kingdom: no point inside Saudi territory (rule)"}]})
_d = _j.load(open(os.path.join(w5, "unmapped_last.json"), encoding="utf-8"))["yemen"]
chk("dashboard keeps the last audit", len(_d["rows"]) == 2 and _d["rows"][1]["tag"] == "سياسة" and _d["rows"][0]["tag"] == "جلب")
# every notice says WHY, with the evidence (owner, 17 Dec)
Rz = {"checked_at": "2026-12-17T06:00:00Z", "hours": 2, "missing_feed": [{"t": "2026-12-17T05:40:00Z", "s": "الجزيرة", "h": "غارة على مبنى في طهران اليوم", "url": "https://t.me/q/1", "kw": "طهران", "feed_age_min": 12, "post_age_min": 20}],
      "missing_map": [{"t": "2026-12-17T05:30:00Z", "s": "الحدث", "h": "قصف في منطقة ما", "url": "https://t.me/q/2", "why": "no_place | kind=air", "kw": "قصف", "kind": "air"},
                      {"t": "2026-12-17T05:31:00Z", "s": "الحدث", "h": "تصاعد القتال", "url": "https://t.me/q/3", "why": "no_kind", "kw": "القتال"}]}
txt, _ = U.message("iran", Rz, set())
chk("Iran is named", "إيران" in txt)
chk("a post missing from the ticker says what passed and the likely cause", "مرّ من فلتر الصلة بكلمة «طهران»" in txt and "ليس من القواعد" in txt and "قبل 12 دقيقة" in txt)
chk("no place: says the kind was known and why it is not drawn", "عُرف نوعه «غارة»" in txt and "بدل أن يُخمَّن" in txt)
chk("no kind: names the word seen", "ورد فيه «القتال»" in txt)
chk("the plain 'unknown' reason is gone", "غير مرسوم (لم تُسجَّل" not in txt)
# the second reader's decisions: only what matters, with the evidence, each once
NOW = datetime.now(timezone.utc); AT = NOW.strftime("%Y-%m-%dT%H:%M:%SZ")
RV = {"apply": False, "apply_kind": False, "decisions": [
    {"id": "e1", "at": AT, "act": "move", "why": "", "was": ["air", "الحديدة", 14.8, 43.2, 1], "loc": ["مطار الحديدة", 14.75, 43.0, 2, None],
     "ai": {"incident": True, "kind": "air", "place": "مطار الحديدة", "facility": "مطار الحديدة", "governorate": "الحديدة", "confidence": "high"}},
    {"id": "e2", "at": AT, "act": "keep", "why": "model: not an incident (logged only)", "was": ["air", "صنعاء", 15.3, 44.2, 1], "loc": None,
     "ai": {"incident": False, "kind": "other", "place": "", "facility": "", "governorate": "", "confidence": "high"}},
    {"id": "e3", "at": AT, "act": "keep", "why": "", "was": ["air", "تعز", 13.5, 44.0, 1], "loc": None, "ai": {"incident": True, "kind": "air", "place": "تعز", "confidence": "high"}},
    {"id": "e4", "at": "2020-01-01T00:00:00Z", "act": "move", "why": "", "was": ["air", "x", 1, 1, 1], "loc": ["y", 2, 2, 2, None], "ai": {}}]}
TT = {"e1": {"title": "ضربات جوية بمطار الحديدة"}, "e2": {"title": "ترمب يعلق على الحرب"}, "e3": {"title": "غارة على تعز"}}
txt, ks = U.review_message("yemen", RV, TT, set(), now=NOW)
chk("review report: only what matters (move + not-an-incident), agreement counted", txt and "ضربات جوية بمطار الحديدة" in txt and "ترمب يعلق" in txt and "غارة على تعز" not in txt and "تطابق رأيه مع الخريطة في 1" in txt and len(ks) == 2)
chk("review report: evidence and shadow mode are stated", "تجريبي" in txt and "ما استخرجه من النص" in txt and "سيُنقل لو فُعّل التعديل" in txt and "يبعد" in txt and "ليس حدثاً ميدانياً" in txt)
chk("review report: old decisions (> 6 h) are not reported", "x" not in [l for l in txt.splitlines() if l.startswith("4)")] and len(ks) == 2)
chk("review report: once only", U.review_message("yemen", RV, TT, set(ks), now=NOW) == (None, []))
rsent = []; w6 = tempfile.mkdtemp(); os.makedirs(w6 + "/lebanon")
json.dump(RV, open(w6 + "/review.json", "w")); json.dump({"items": [dict(id=k, **v) for k, v in TT.items()]}, open(w6 + "/events.json", "w"))
chk("review tick sends one message then nothing new", U.review_tick(w6, lambda: ["yemen", "lebanon"], lambda m: rsent.append(m) or True) == 1 and U.review_tick(w6, lambda: ["yemen", "lebanon"], lambda m: rsent.append(m) or True) == 0 and len(rsent) == 1)
print("unmapped report checks: ok", ok, "fail", bad); sys.exit(1 if bad else 0)
