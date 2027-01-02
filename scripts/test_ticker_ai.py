#!/usr/bin/env python3
"""AI reader of the ticker (no network, fake model): only unsettled posts are read, a field incident or a reporter's
dispatch never waits, the deadline is hard, a dead model never blocks the ticker, verdicts are cached."""
import os, sys, time, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.chdir(tempfile.mkdtemp())
import ticker_ai as T
ok = bad = 0
def chk(m, c):
    global ok, bad
    if c: ok += 1
    else: bad += 1; print("FAIL", m)
chk("urgent never waits", not T.needs("غارة إسرائيلية تستهدف كفرتبنيت", True))
chk("reporter dispatch never waits", not T.needs("مراسل الجديد: مناصرو حزب الله يقطعون طريق سليم سلام", False))
chk("agency never waits", not T.needs("\"الوكالة الوطنية\": قطع طريق كركول الدروز في بيروت", False))
chk("attributed statement is now read (owner 15 Dec: only a statement carrying a fact is news)", T.needs("مصادر دبلوماسية ل\"الجديد\": مبادرة سيادة لبنان لا تزال موقفا سياسيا", False))
chk("hezbollah MP statement is read", T.needs("النائب عن حزب الله إيهاب حمادة للجزيرة: نواف سلام وقع على اتفاق إطار", False))
chk("new classes exist", "stance" in T.CLASSES and "other_room" in T.CLASSES)
chk("unsettled headline is read", T.needs("فاتورة إطارات الميليشيا من صحة اللبنانيين", False))
def fake(country, h, src):
    if "بطيء" in h: time.sleep(3); return {"c": "news", "u": False, "why": ""}
    if "يكسر" in h: raise RuntimeError("down")
    return {"c": "opinion" if "فاتورة" in h else "news", "u": "غارة" in h, "why": "رأي"}
C = {}
T.DEADLINE = 1.0
t0 = time.time()
n = T.judge("lebanon", [("فاتورة إطارات الميليشيا من صحة اللبنانيين", "MTV"), ("خبر بطيء جداً عن لبنان", "MTV"),
                        ("خبر يكسر القارئ", "MTV"), ("اتصال بين سلام وعون", "LBCI")], C, asker=fake)
chk("deadline is hard", time.time() - t0 < 2.0)
chk("answers within the deadline are kept", n == 2 and T.verdict(C, "فاتورة إطارات الميليشيا من صحة اللبنانيين")["c"] == "opinion")
chk("slow / failed posts have no verdict (shown by the rules, read later)", T.verdict(C, "خبر بطيء جداً عن لبنان") is None and T.verdict(C, "خبر يكسر القارئ") is None)
import os as _o
_o.path.isfile(T.DOWN_F) and _o.remove(T.DOWN_F)
T.judge("lebanon", [("خبر يكسر القارئ مرة أخرى", "x")], {}, asker=fake)
calls = []
T.judge("lebanon", [("خبر جديد آخر", "x")], {}, asker=lambda *a: calls.append(a))
chk("model down: skipped for a minute (no stall per cycle)", not calls and _o.path.isfile(T.DOWN_F))
_o.remove(T.DOWN_F)
calls = []
T.judge("lebanon", [("فاتورة إطارات الميليشيا من صحة اللبنانيين", "MTV")], C, asker=lambda *a: calls.append(a))
chk("cached: never read twice", not calls)
os.environ.pop("ANTHROPIC_API_KEY", None)
chk("no key: off, nothing read, no error", T.judge("yemen", [("أي خبر", "x")], {}) == 0)
T.save(C); chk("cache saved and reloaded", T.verdict(T.load(), "اتصال بين سلام وعون")["c"] == "news")
# top officials' statements are ordinary news in every room (owner, 2 Jan 2027)
for h in ["الرئيس عون: لن نسمح بأن تكون مصلحة الوطن رهينة أي مغامرة", "سلام يحذر من زج لبنان مجددا في الحرب: دفعنا أثمانا غالية", "مع تجدد الحرب على إيران.. سلام يحذر من زج لبنان بالصراع",
          "دعا الرئيس اللبناني جوزاف عون اليوم السبت اللبنانيين إلى عدم توريط لبنان", "بزشكيان يتوعد برد قاس على الهجوم", "البيت الأبيض: معلوماتنا الاستخبارية تشير", "الخارجية السعودية: المملكة تدعو لتجنيب المنطقة",
          "السعودية تعرب عن قلقها البالغ من التصعيد", "وزير الدفاع الإسرائيلي: أمامنا أيام مليئة بالتحديات", "رئيس الأركان الإسرائيلي: نحن على أهبة الاستعداد", "رئيس مجلس السيادة السوداني: آثرنا عدم الرد",
          "عضو مجلس القيادة الرئاسي الفريق الركن محمود الصبيحي: تحرير تعز مدخل", "الرئيس العليمي: المعركة مستمرة", "رئيس الوزراء العراقي: لن نقبل أن تكون أراضينا هدفا"]: chk("official shown: " + h, T.official(h))
for h in ["حميدتي: لا قوات لنا في إثيوبيا", "قائد الدعم السريع: نرفض استقدام جيش البرهان مقاتلين", "وزير الدفاع الحوثي: سنرد", "رئيس حكومة الحوثيين: لن نتراجع", "الحرس الثوري الإيراني: قواتنا ستلقن العدو درسا",
          "مخزومي: لن نقبل بأن يزج لبنان مجددا", "القائمة المشتركة بالكنيست: نطالب حكومة آيزنكوت بوقف العدوان", "مسؤول أميركي رفيع: إذا كان خامنئي داخل المبنى فقد قتل", "مستشار الرئيس عون: الوضع صعب", "وزير الدفاع السابق: أخطأنا",
          "مصادر مقربة من الرئيس عون: لا قرار", "حزب الله يهاجم الرئيس عون: خان الأمانة", "سلام على لبنان: قصيدة جديدة"]: chk("not an official: " + h, not T.official(h))
H = [{"h": "الرئيس عون: حماية لبنان مسؤولية الجميع", "s": "LBCI", "t": "2027-01-02T08:03:32Z", "url": "https://t.me/LBCI_NEWS/12", "c": "ai:stance"}, {"h": "مخزومي: لن نقبل", "s": "LBCI", "t": "2027-01-02T06:12:15Z", "url": "https://t.me/LBCI_NEWS/9", "c": "ai:stance"},
     {"h": "عون: لن نسمح بأن يكون لبنان رهينة", "s": "مصدر محذوف", "t": "2027-01-02T07:29:02Z", "url": "https://t.me/x/5", "c": "ai:stance"}]
B = {}; n = T.release(H, B, {"LBCI"})
chk("withheld statements come back once, only from approved sources", n == 1 and list(B) == ["LBCI_NEWS/12"] and len(H) == 1)
chk("never urgent, marked as a statement", B["LBCI_NEWS/12"]["u"] == 0 and B["LBCI_NEWS/12"]["st"] == 1)
chk("other classes stay withheld", not T.statement({"c": "opinion"}, "الرئيس عون: كذا") and T.statement({"c": "stance"}, "الرئيس عون: كذا"))
import glob
_R = _o.path.dirname(_o.path.dirname(_o.path.abspath(T.__file__)))
for p in [_R + "/scripts/fetch_breaking.py"] + glob.glob(_R + "/countries/*/scripts/fetch_breaking.py"): chk("statements shown in " + p[len(_R):], "ticker_ai.statement(_v" in open(p, encoding="utf-8").read())
for p in [_R + "/scripts/fetch_events.py"] + glob.glob(_R + "/countries/*/scripts/fetch_events.py"): chk("statements never on the map: " + p[len(_R):], 'if not x.get("st")' in open(p, encoding="utf-8").read())
print("ticker AI checks: ok", ok, "fail", bad); sys.exit(1 if bad else 0)
