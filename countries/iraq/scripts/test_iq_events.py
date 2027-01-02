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
import re as _re
_bx = [float(x) for x in _re.search(r"not \(([0-9.]+) <= la <= ([0-9.]+) and ([0-9.]+) <= lo <= ([0-9.]+)\)", open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "audit_map.py"), encoding="utf-8").read()).groups()]
_in = lambda la, lo: _bx[0] <= la <= _bx[1] and _bx[2] <= lo <= _bx[3]
chk("the audit's Iraq box holds al-Qaim, al-Rutba and Basra, not Tehran (1 Jan 2027)", _in(34.38, 41.0) and _in(33.03, 40.28) and _in(30.5, 47.8) and not _in(35.7, 51.4))
chk("«تفعيل منظومة الدفاع الجوي» is an interception (2 Jan 2027)", E.kind("تفعيل منظومة الدفاع الجوي التابعة للسفارة الأميركية داخل المنطقة الخضراء في بغداد") == "intercept")
chk("«استهداف جديد للسفارة الأمريكية» is a strike; «الدفاع الجوي… تصدت» an interception (2 Jan 2027)", E.kind("مراسل الحدث: استهداف جديد للسفارة الأمريكية في بغداد") == "strike" and E.kind("مصدر أمني ل الحدث: منظومة الدفاع الجوي التابعة للسفارة الأميركية في بغداد تصدت لهجمات بالمسيرات") == "intercept")
chk("attacks on the embassy / Erbil airport, a second strike, «مقار» (2 Jan 2027)", all(E.kind(h) == "strike" for h in ("مكتب القائد العام للقوات المسلحة العراقية: تعرض السفارة الأمريكية في بغداد ل5 هجمات بمسيرات", "خلية الإعلام الأمني في العراق: مطار أربيل تعرض صباح اليوم إلى 4 اعتداءات", "مكتب القائد العام: مقتل وإصابة عدد من الأشخاص في استهداف ثان بمنطقة البوبيات في كربلاء", "مراسل الحدث: استهداف مقار للحشد الشعبي في محيط بغداد")))
chk("«منطقة بلد» is Balad; the word «بلد» alone is not a place (2 Jan 2027)", (E.place("مراسل الحدث: قصف جوي يستهدف منطقة بلد شمال العاصمة بغداد") or {}).get("ar") == "بلد" and E.place("انفجار في بلد عربي مجاور") is None)
chk("«استهداف دائرة الاتصالات» / «قصف مقر شركة» are strikes (2 Jan 2027)", E.kind("الإعلام الأمني العراقي: إصابة شرطي و4 مدنيين في استهداف دائرة الاتصالات بقضاء الخالص في ديالى") == "strike" and E.kind("الإعلام الأمني العراقي: سقوط قتلى و جرحى بعد قصف مقر شركة المهندس في بادية السماوة") == "strike")
chk("«بقضاء الخالص في ديالى» is al-Khalis (OSM, 2 Jan 2027)", (E.place("الإعلام الأمني العراقي: إصابة شرطي و4 مدنيين في استهداف دائرة الاتصالات بقضاء الخالص في ديالى") or {}).get("ar") == "الخالص")
chk("«انفجار مسيرتين» over the Basra platform is a drone strike (2 Jan 2027)", E.kind("رويترز: تعليق عمليات تحميل النفط في منصة قرب ميناء البصرة في العراق بعد انفجار مسيرتين فوقه") == "strike")
chk("«6 استهدافات جوية طالت» / «مشاهد لاستهداف» are strikes; «لا استهدافات» is not (2 Jan 2027)", E.kind("مصدر أمني ل الحدث: 6 استهدافات جوية طالت مواقع ونقاطا أمنية في ناحية القيروان جنوب سنجار") == "strike" and E.kind("مصدر أمني ل الحدث: 3 استهدافات طالت مقرا عسكريا بالقرب من ثكنة للجيش العراقي في جبل سنجار") == "strike" and E.kind("مشاهد لاستهداف قرب الحدود العراقية في محيط ناحية السيبة التابعة لمحافظة البصرة") == "strike" and E.kind("مسؤول: لا استهدافات طالت المطار") is None and E.kind("دعوات لوقف الاستهدافات") is None)
chk("«ناحية السيبة التابعة لمحافظة البصرة» is al-Siba, not Basra city (OSM, 2 Jan 2027)", (E.place("مشاهد لاستهداف قرب الحدود العراقية في محيط ناحية السيبة التابعة لمحافظة البصرة") or {}).get("ar") == "السيبة")
if bad: print("FAIL", bad); sys.exit(1)
print("ok")
