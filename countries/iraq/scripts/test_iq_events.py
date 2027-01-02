#!/usr/bin/env python3
"""Iraq event rules: neutral kinds, one named place or nothing, other rooms' arenas excluded."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import iq_events as E
bad = []
def chk(n, c):
    if not c: bad.append(n)
K, P = E.kind, (lambda t: (E.place(t) or {}).get("ar"))
chk("drone on erbil airport", K("هجوم بطائرة مسيرة يستهدف مطار أربيل الدولي") == "strike" and P("هجوم بطائرة مسيرة يستهدف مطار أربيل الدولي") == "مطار أربيل الدولي")
chk("katyusha green zone", K("سقوط صاروخي كاتيوشا قرب المنطقة الخضراء وسط بغداد") == "strike")
chk("turkish shelling", K("قصف تركي يستهدف قرى في قضاء العمادية بمحافظة دهوك") == "strike" and P("قصف تركي يستهدف قرى في قضاء العمادية بمحافظة دهوك") == "العمادية")
chk("ied", K("انفجار عبوة ناسفة على رتل للجيش العراقي في الطارمية") == "blast" and P("انفجار عبوة ناسفة على رتل للجيش العراقي في الطارمية") == "الطارمية")
chk("isis attack", K("هجوم لداعش على نقطة للحشد الشعبي في صلاح الدين") == "security")
chk("protest", K("متظاهرون يغلقون طرقاً في الناصرية احتجاجاً على انقطاع الكهرباء") in ("protest", "outage"))
chk("ain al-asad alias", P("استهداف قاعدة عين الأسد بصواريخ") == "قاعدة عين الأسد")
chk("governorate alone not placed", P("اشتباكات في محافظة الأنبار") is None)
chk("two places not guessed", P("قصف في سنجار وتلعفر") is None)
chk("statement", K("السوداني يدين الهجوم ويدعو إلى ضبط النفس") is None)
chk("iran arena excluded", K("انفجار في طهران والعراق يعلن الحداد") is None)
chk("lebanon arena excluded", K("غارة إسرائيلية على الضاحية الجنوبية لبيروت") is None)
chk("heard", K("سماع دوي انفجار في أربيل") == "boom")
chk("actors", "تنظيم داعش" in E.actors("هجوم لداعش على نقطة للجيش العراقي"))
chk("deployment", K("قيادة قوات الشرطة الاتحادية في العراق تعلن إتمام دخول قطعاتها إلى ناحية جرف الصخر شمال بابل.") == "mov" and P("قيادة قوات الشرطة الاتحادية في العراق تعلن إتمام دخول قطعاتها إلى ناحية جرف الصخر شمال بابل.") == "جرف الصخر")
chk("threat is not an event", K("كتائب حزب الله في العراق تهدد ب عواقب وخيمة إذا تعرضت عناصرها للضرر") is None)
chk("two tankers targeted off basra", K("مكتب القائد العام للقوات المسلحة العراقية: استهداف ناقلتي نفط بالمياه الإقليمية العراقية جنوب ميناء البصرة") == "naval")
chk("committee on ship attacks is not an event", K("بيان حكومي عراقي: تشكيل لجنة برئاسة مستشار الأمن القومي للتحقيق في الجهات التي تستهدف السفن العراقية") is None)
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "scripts"))
import iq_common as IC
chk("ticker: «قائمة» is not the town «القائم»; «القائم» and «العراقية» still are Iraq (1 Jan)", not IC.KEY.search(IC._nz('صحيفة "واشنطن بوست" عن مسؤولين أميركيين: "منشأة جبل الفأس" ضمن قائمة الأهداف الأميركية في إيران.')) and IC.KEY.search(IC._nz("قصف قرب مدينة القائم غرب الأنبار")) and IC.KEY.search(IC._nz("الحكومة العراقية تعلن")))
chk("«قصف استهدف مقر… في المنطقة الخضراء ببغداد» is a strike on the Green Zone (1 Jan 2027)", (E.event("القوات المسلحة العراقية: قصف استهدف مقر رئاسة أركان الحشد الشعبي في المنطقة الخضراء ببغداد") or {}).get("kind") == "strike" and ((E.event("القوات المسلحة العراقية: قصف استهدف مقر رئاسة أركان الحشد الشعبي في المنطقة الخضراء ببغداد") or {}).get("place") or {}).get("ar") == "المنطقة الخضراء")
chk("«اعتداء استهدف مقر اللواء 19… القائم», «طوز خرماتو» (1 Jan 2027)", E.kind("القوات المسلحة العراقية: اعتداء غاشم استهدف مقر اللواء 19 في الحشد الشعبي بعكاشات جنوبي قضاء القائم") == "strike" and (E.place("قصف استهدف مقر الدعم اللوجستي للحشد الشعبي في قضاء طوز خرماتو بمحافظة صلاح الدين") or {}).get("ar") == "طوزخورماتو")
chk("a statement on attacks stays out; two cities stay unplaced", E.kind("بيان حكومي عراقي: تشكيل لجنة للتحقيق في الجهات التي تستهدف السفن العراقية") is None and E.place("قصف على بغداد وأربيل") is None)
if bad: print("FAIL", bad); sys.exit(1)
print("ok")
