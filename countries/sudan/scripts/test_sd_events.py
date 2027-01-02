#!/usr/bin/env python3
"""Sudan event rules: kinds, places, actors and sides (owner, 18 Dec 2026: army = legitimate government, RSF = militia)."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sd_events as E
bad = []
def chk(name, ok):
    if not ok: bad.append(name)
K = E.kind
chk("drone", K("مسيرات تابعة للدعم السريع تستهدف محطة كهرباء في عطبرة") == "drn")
chk("air", K("غارات جوية للجيش على مواقع الدعم السريع في نيالا") == "air")
chk("shelling", K("قصف مدفعي للدعم السريع على أحياء مدينة الأبيض") == "shl")
chk("control", K("الجيش السوداني يعلن السيطرة على بارا في شمال كردفان") == "clash")
chk("massacre", K("الدعم السريع ترتكب مجزرة في الفاشر") == "cas")
chk("intercept", K("الدفاعات الجوية تتصدى لمسيرات في سماء الخرطوم") == "int")
chk("heard only", K("سماع دوي انفجارات في بورتسودان") == "boom")
chk("meeting", K("البرهان يلتقي المبعوث الأمريكي في بورتسودان") is None)
chk("tally", K("الجيش السوداني: نفذنا 45 غارة جوية على مواقع الميليشيا في دارفور") is None)
chk("south sudan", K("اشتباكات في جوبا عاصمة جنوب السودان") is None)
chk("yemen", K("غارات على مواقع الحوثيين في الحديدة") is None)
e = E.event("مسيرات تابعة للدعم السريع تستهدف محطة كهرباء في عطبرة")
chk("place atbara", e and e["place"] and abs(e["place"]["lat"] - 17.7) < .3)
chk("actor rsf", e and e["actors"] == ["ميليشيا الدعم السريع"])
chk("army actor after لل", E.actors("غارات جوية للجيش") == ["الجيش السوداني"])
e = E.event("قصف في الفاشر ونيالا")
chk("two towns listed = a pin in each (2 Jan 2027)", e and len(e["places"]) == 2)
e = E.event("الجيش السوداني: صدينا هجوما للدعم السريع على بلدة يا ردا شرقي النيل الأزرق")
chk("state only: its centre, wide ring", e and e["place"] and e["place"]["acc"] == 4 and e["place"]["ar"] == "النيل الأزرق")
e = E.event("مسيرات تستهدف سنجة في ولاية سنار")
chk("town beats its state", e and e["place"] and e["place"]["ar"] == "سنجة")
chk("statement is not an event", E.kind("حاكم إقليم دارفور: تقدمنا بشكاوى للمجتمع الدولي حيال الحشود على الحدود") is None)
chk("side darfur", E.side_at(24.88, 12.05) == "hou")
chk("side port sudan", E.side_at(37.22, 19.62) == "gov")
chk("labels", "ميليشيا الدعم السريع" in [a for a, _ in E.ACTORS])
chk("assassinations wave", E.kind("مقتل نحو 20 شخصا في موجة اغتيالات بمدينة النهود السودانية") == "cas")
chk("a leader's view of an attack is not an incident; the attack itself stays (1 Jan)", E.kind("حميدتي يعتبر أن الهجوم على القضارف والنيل الأزرق هدفه تحرير السودان") is None and E.kind("هجوم بمسيرات على مدينة القضارف") is not None)
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "scripts"))
import sd_common as SC
chk("ticker: «بالأسود والأبيض» / «البحر الأبيض» are not El Obeid; «مدينة الأبيض» is (2 Jan 2027)", not SC.KEY.search("حساب مجتبى ينشر فيديو بالأسود والأبيض.. بعد ترجيحات مقتله") and not SC.KEY.search("سفن في البحر الأبيض") and SC.KEY.search("قصف مدفعي على مدينة الأبيض"))
if bad: print("FAIL", bad); sys.exit(1)
print("ok")
