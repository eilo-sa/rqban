#!/usr/bin/env python3
"""Ticker promotions (15 Dec live examples): dropped; real headlines with similar words: kept; programme tags: cut."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from promo import is_promo, untag, note
bad = ok = 0
def chk(m, c):
    global ok, bad
    if c: ok += 1
    else: bad += 1; print("FAIL", m)
DROP = ["حزب الله على أبواب المؤسسات وتصد من داخلها... التفاصيل في النشرة بعد قليل",
        "فيدرالية ميليشيا حزب الله تبدأ بالنفايات؟ التفاصيل في نشرة الأخبار",
        "حزب الله يصعد بوجه المؤسسات الرسمية والدولة تتحرك.. بث مباشر لنشرة الأخبار",
        "شاهد الحلقة الكاملة من برنامج صار الوقت مع ضيف الحلقة",
        "تابعونا على قناتنا لمزيد من الأخبار عن لبنان",
        "ضيف الحلقة: الحكومة اللبنانية أمام امتحان صعب",
        "نشرة الأخبار بعد قليل على شاشة الحدث"]
KEEP = ["الجيش الإسرائيلي: نفذنا الغارة في منطقة البقاع بعد رصد نشاط لعناصر تابعين لحزب الله",
        "سماع دوي في منطقة البقاع جاري المتابعه",
        "مشاهد لهجمات أتباع حزب الله على الجيش اللبناني بالمفرقعات قرب السراي الحكومي ببيروت",
        "غارة إسرائيلية على بلدة الخيام جنوب لبنان والنشرة الجوية تحذر من عاصفة",
        "قوات الحكومة اليمنية تواصل التقدم في جبهة صبر وتنشر وحدات جديدة",
        "مقتل مدني بقصف حوثي على حي سكني في تعز",
        "الرئاسة اللبنانية: بث مباشر لكلمة الرئيس عون غداً"]   # a state announcement of a speech is borderline: see below
for h in DROP: chk("drop: " + h[:40], is_promo(h))
for h in KEEP[:-1]: chk("keep: " + h[:40], not is_promo(h))
# 'بث مباشر لكلمة الرئيس' is an announcement, not news: dropped as well
chk("live-stream announcement dropped", is_promo(KEEP[-1]))
chk("tag cut, headline kept", untag("شلل الطرقات في موسم الأعياد.. فاتورة اقتصادية بملايين الدولارات يومياالجديد نشرة الأخبار لبنان") == "شلل الطرقات في موسم الأعياد.. فاتورة اقتصادية بملايين الدولارات يوميا")
chk("tag with keywords cut", untag('"حزب الله" يحول بوصلته باتجاه المركزي.. فماذا يريد من مصرف لبنان؟ الجديد نشرة الأخبار لبنان المركزي') == '"حزب الله" يحول بوصلته باتجاه المركزي.. فماذا يريد من مصرف لبنان؟')
chk("programme name cut", untag("المشهد السياسي | حزب الله ينقل المواجهة إلى المؤسسات.. والتصعيد مستمرالجديد نشرة الأخبار لبنان") == "حزب الله ينقل المواجهة إلى المؤسسات.. والتصعيد مستمر")
chk("plain headline untouched", untag(KEEP[0]) == KEEP[0])
L = []; note(L, DROP[0], "MTV لبنان", "t1"); note(L, DROP[0], "MTV لبنان", "t2"); note(L, DROP[1], "MTV لبنان", "t3")
chk("dropped posts recorded once, newest first", len(L) == 2 and L[0]["h"] == DROP[1])
print("promo checks: ok", ok, "fail", bad); sys.exit(1 if bad else 0)
