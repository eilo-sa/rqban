#!/usr/bin/env python3
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ir_events as E
bad = []
def chk(name, ok):
    if not ok: bad.append(name)
K = lambda s: E.kind(s)
chk("strike", K("غارات جوية تستهدف موقعا قرب أصفهان") == "strike")
chk("intercept", K("الدفاع الجوي الإيراني يتصدى لأهداف معادية في سماء طهران") == "intercept")
chk("blast", K("انفجار في مدينة شيراز") == "blast")
chk("heard-only is boom", K("دوي انفجار في مدينة شيراز") == "boom")
chk("fire", K("اندلاع حريق في مصفاة عبادان") == "fire")
chk("protest", K("احتجاجات في مشهد وتبريز") == "protest")
chk("outage", K("انقطاع الكهرباء في الأهواز") == "outage")
chk("naval", K("احتجاز ناقلة نفط في مضيق هرمز") == "naval")
# statements / stances are NOT events
chk("threat", K("خامنئي يهدد برد قاسٍ على إسرائيل") is None)
chk("talks", K("مفاوضات بين طهران وواشنطن في مسقط") is None)
chk("analysis", K("محلل: إيران قد تغلق مضيق هرمز") is None)
# but a statement that carries an incident stays
chk("live in talk", K("الحرس الثوري: غارة إسرائيلية استهدفت منشأة قرب أصفهان") == "strike")
# placing
e = E.event("دوي انفجار في مدينة شيراز")
chk("place shiraz", e and e["place"] and abs(e["place"]["lat"] - 29.6) < 0.5)
e = E.event("غارة على نطنز")
chk("place natanz", e and e["place"] and "نطنز" in e["place"]["ar"])
e = E.event("انفجار في شيراز وتبريز")
chk("two places skipped", e and e["place"] is None)
e = E.event("انفجار في مكان مجهول")
chk("unknown skipped", e and e["place"] is None)
chk("actors", E.actors("الجيش الإسرائيلي والحرس الثوري") == ["الحرس الثوري", "إسرائيل"])
chk("no colouring", all("شرعي" not in v and "ميليشيا" not in v for v in E.LABEL.values()))
# found by the first real-news trial (15 Dec 2026)
chk("stance on hormuz is not an event", K("أمين المجلس الأعلى للأمن القومي الإيراني: متمسكون بموقفنا وشروطنا للتفاوض بشأن فتح مضيق هرمز") is None)
chk("mines hit tankers", K("الحرس الثوري الإيراني يعلن إصابة 8 ناقلات نفط بألغام بحرية شرقي مضيق هرمز") == "naval")
chk("houthi item is not Iran", K("السعودية تعلن إحباط هجوم حوثي على الرياض وإيران تهدد باستهداف السفن") is None)
chk("diplomat statement", K("المتحدث باسم الخارجية الفرنسية: نعمل على إعادة الوضع الطبيعي للملاحة في مضيق هرمز") is None)
chk("summit is not an event", K("ترمب: ناقشنا في قمة مجموعة العشرين قضايا إيران") is None)
if bad: print("FAIL", bad); sys.exit(1)
print("ok")
