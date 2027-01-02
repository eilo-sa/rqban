#!/usr/bin/env python3
"""Golden tests for the Lebanon geocoder/filters. Run: python3 countries/lebanon/scripts/test_events.py (from the repo root).
Run after any change to fetch_events.py, lb_common.py, gov.json or seed_places.json."""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [HERE, os.path.join(HERE, "..", "..", "..", "scripts")]
import fetch_events as E
from lb_common import KEY, banned
ok = bad = 0
def chk(name, cond):
    global ok, bad
    if cond: ok += 1
    else: bad += 1; print("FAIL", name)
GOLD = [  # (text, type, place, governorate)
 ("غارة إسرائيلية تستهدف بلدة الخيام في جنوب لبنان", "air", "الخيام", "النبطية"),
 ("مسيّرة إسرائيلية تستهدف سيارة قرب مدينة صور", "drone", "صور", "الجنوب"),
 ("قصف مدفعي على أطراف بنت جبيل", "clash", "بنت جبيل", "النبطية"),
 ("غارات على بعلبك في البقاع", "air", "بعلبك", "البقاع"),
 ("وصول قافلة مساعدات إلى صيدا", "hum", "صيدا", "الجنوب"),
 ("انفجار في الضاحية الجنوبية لبيروت", "clash", "بيروت", "بيروت"),
 ("مواجهات بين الجيش ومناصري حزب الله عند محيط السراي الحكومي", "unrest", "السراي الحكومي", "بيروت"),
 ("الجيش يلقي قنابل مسيلة للدموع لإبعاد المتظاهرين في زقاق البلاط", "unrest", "زقاق البلاط", "بيروت"),
 ("احتجاج في ساحة الشهداء", "unrest", "ساحة الشهداء", "بيروت"),
]
for t, k, p, g in GOLD:
    r = E.locate(t); chk("kind " + t, E.kind(t) == k); chk("place " + t, bool(r) and r["place"] == p); chk("gov " + t, bool(r) and r["gov"] == g)
for t, pl in [("مراسل الجزيرة: مناصرو حزب الله يغلقون جسر الرينغ وطريق سليم سلام في بيروت", ["جسر الرينغ", "طريق سليم سلام"]),
              ("قطع أنصار لـ\"حزب الله\" عددا من الطرق في بيروت ومحيطها، بينها جسر الرينج وطريق بشارة الخوري", ["جسر الرينغ", "طريق بشارة الخوري"]),
              ("مناصرو حزب الله يغلقون طرق المطار وسليم سلام والرينغ في بيروت", ["طريق المطار", "طريق سليم سلام", "جسر الرينغ"])]:
    chk("road kind " + t[:30], E.kind(t) == "road"); chk("roads " + t[:30], [r["place"] for r in E.roads_in(t)] == pl)
# hourly check 15 Dec: the Israeli army's 'we struck underground sites in the Bekaa' is an air strike, not a clash
chk("Israeli army 'we struck sites' is an air strike", E.kind("الجيش الإسرائيلي: استهدفنا مواقع تحت الأرض تستخدم لتخزين الوسائل القتالية لحزب الله في منطقة البقاع من بينها موقع استخدم سابقا لتصنيع الصواريخ") == "air")
chk("Israeli army 'we struck a squad with a drone' is not turned into an air strike", E.kind("الجيش الإسرائيلي: استهدفنا خلية بمسيرة في بنت جبيل") != "air")
chk("Israeli army 'we attacked a while ago in the Bekaa ... sites' is an air strike", E.kind("الجيش الإسرائيلي: هاجمنا قبل قليل في منطقة البقاع بلبنان مواقع تحت الأرض تستخدم لتخزين وسائل قتالية لحزب الله") == "air")
chk("'the Israeli army announces attacking sites' is an air strike", E.kind("الجيش الإسرائيلي يعلن مهاجمة مواقع تحت الأرض لحزب الله في البقاع شرق لبنان") == "air")
chk("Israeli army ground raid stays a ground kind", E.kind("الجيش الإسرائيلي: استهدفنا مواقع بعد توغل قوة في كفركلا") != "air")
chk("politician statement mentioning an investigation is not a marker", E.kind("محفوض: لإنشاء طوق أمني عسكري شرعي على طريق المطار وتنفيذ قرار الحكومة واحترام مسار التحقيق بقضية المتفجرات") is None)
chk("Zawtar al-Sharqiyya blast", (E.locate("مراسل الجديد: الجيش الاسرائيلي نفذ تفجيرا في بلدة زوطر الشرقية - قضاء النبطية") or {}).get("place") == "زوطر الشرقية")
_d1 = {"id": "d1", "type": "doc", "place": "مرفأ بيروت", "lat": 33.9015, "lon": 35.5185, "prec": 2, "gov": "بيروت", "t": "2026-12-14T09:22:00Z", "title": "القضاء اللبناني يستدعي 30 شخصا من بينهم رئيس وزراء سابق ووزراء سابقون بقضية انفجار مرفأ بيروت"}
_d2 = dict(_d1, id="d2", t="2026-12-15T06:28:00Z", title="استدعاء 30 شخصية للتحقيق في انفجار مرفأ بيروت (الشرق الأوسط)")
_d3 = dict(_d1, id="d3", t="2026-12-14T17:56:00Z", title="معلومات الجديد: تسلم المحقق العدلي القاضي طارق البيطار التقرير التقني النهائي التي أعدته السلطات القضائية الفرنسية والمتعلق بانفجار مرفأ بيروت")
chk("the same judicial file re-published next morning is one marker", E.same_incident(_d1, _d2))
chk("a different development of the same file stays its own marker", not E.same_incident(_d1, _d3) and not E.same_incident(_d3, _d2))
_k = {"id": "kt", "type": "air", "place": "كفر تبنيت", "lat": 33.359, "lon": 35.516, "prec": 2, "gov": "النبطية", "title": "مراسل الحدث: غارة إسرائيلية تستهدف كفرتبنيت جنوبي لبنان"}
chk("a joined spelling in the text matches the spaced place name (Kfar Tebnit)", E.sanity(_k) is None)
chk("a consequence story after a road closure is not a new closure", E.kind('بعد قطع طريق "الكوستا برافا" من قبل مناصري الحزب... تكدس للنفايات في بيروت') is None)
chk("an incident told after a background clause keeps its kind", E.kind("بعد ساعات من الهدوء... غارة إسرائيلية تستهدف بلدة الخيام") == "air")
chk("an army deployment ahead of an announced protest is not unrest", E.kind('قبيل تحرك "حزب الله".. استنفار عسكري في محيط قصر العدليشهد محيط قصر العدل في بيروت انتشارا كثيفا للجيش اللبناني وسط إجراءات أمنية مشددة قبيل الوقفة الاحتجاجية التي ينظمها "حزب الله".') is None)
chk("a protest happening now stays unrest", E.kind("بدء الوقفة الاحتجاجية لمناصري حزب الله أمام قصر العدل في بيروت") == "unrest")
chk("an MP's statement given at a landmark is not a marker", E.kind("النائب علي فياض من امام قصر عدل بيروت: ندعو الشرفاء في الجسم القضائي ان يقولوا لا لهذه السلطة التي تسعى لاخضاع القضاء") is None)
chk("an MP hurt in a strike is still an incident", E.kind("إصابة النائب فلان في غارة إسرائيلية على بلدته في الجنوب") == "air")
chk("'بشأن' is never the village of Shan", not E.locate('رئيس الوزراء اللبناني بشأن "ضهر البيدر": حزب الله لم يتعاون مع المحكمة العسكرية') or E.locate('رئيس الوزراء اللبناني بشأن "ضهر البيدر": حزب الله لم يتعاون مع المحكمة العسكرية')["place"] != "شان")
chk("a head of government's statement 'بشأن …:' is not a marker", E.kind('رئيس الوزراء اللبناني بشأن "ضهر البيدر": حزب الله لم يتعاون مع المحكمة العسكرية') is None)
chk("'بعد الغارات… أمس.. بيان' is a statement, not a new strike", E.kind('بعد الغارات الاسرائيلية على البقاع أمس.. بيان ل "حزب الله"') is None)
chk("street moves resuming at the Grand Serail are unrest", E.kind("تتجدد التحركات في محيط السراي الحكومي...") == "unrest" and (E.locate("تتجدد التحركات في محيط السراي الحكومي...") or {}).get("place") == "السراي الحكومي")
chk("a diplomatic move is not unrest", E.kind("تحرك دبلوماسي فرنسي جديد تجاه لبنان") is None)
chk("a sweep with heavy machine-gun fire is a clash", E.kind("الوكالة الوطنية: إسرائيل تنفذ عملية تمشيط واسعة بالأسلحة الرشاشة الثقيلة في بلدة الخيام") == "clash")
chk("a plain sweep is a ground move", E.kind("الوكالة الوطنية للاعلام: الجيش الإسرائيلي نفذ عملية تمشيط في بلدة الخيام") == "mov" and E.kind("إسرائيل تنفذ عملية تمشيط في بلدة كفركلا") == "mov")
chk("a stun grenade thrown near the Serail is unrest", E.kind("القاء قنبلة صوتية في محيط السراي الحكومي") == "unrest")
chk("a meeting is still talk", E.kind("لقاء بين وزير الداخلية وقائد الجيش في بيروت") is None)
chk("an analysis headline about strikes is not a new strike", E.kind('غارات البقاع... رسائل آيزنكوت إلى الداخل الإسرائيلي و"الحزب"') is None)
chk("a live strike with a message in the text stays a strike", E.kind("غارة إسرائيلية تستهدف بلدة الخيام في رسالة تصعيد") == "air")
chk("the army detonating an unexploded grenade is ordnance", E.kind("معلومات MTV: الصوت القوي الذي سمع في بيروت ناتج عن تفجير الجيش اللبناني قنبلة صوتية غير منفجرة") == "ord" and E.kind("مصدر أمني للlbci: الدوي الذي سمع في بيروت هو كناية عن تفجير الجيش لرمانة يدوية وجدت قرب جسر الرينغ") == "ord")
chk("a party source's statement to an outlet ('…للLBCI:') is not a marker", E.kind("مصدر رفيع في حزب الله للLBCI: نحن أخلينا منشأة علي الطاهر قبل ثلاثة اسابيع من تفجيرها من قبل العدو الاسرائيلي") is None)
chk("a calm report is not unrest", E.kind("مراسلة الحدث: هدوء حذر في بيروت بعد ليلة من احتجاجات أتباع حزب الله") is None)
chk("a feature headline ('… إلى الواجهة..') is not unrest", E.kind("نفايات بيروت إلى الواجهة.. احتجاجات حزب الله تشل المطمر الرئيسي") is None)
chk("'مسيرات مناصري حزب الله' are marches (unrest), not drones", E.kind('انطلاق مسيرات مناصري ميليشيا "حزب الله" في بيروت') == "unrest")
chk("gathering is unrest", E.kind("أتباع حزب الله يتوافدون إلى شارع الحمرا في بيروت") == "unrest")
chk("road reopening news is not a closure verb miss", E.kind("فتح طريق المطار بعد ساعات") != "road")
chk("report on the port blast is a report, not an attack", E.kind("المحقق العدلي بانفجار مرفأ بيروت تسلم التقرير الفرنسي الذي يحدد فنيا أسباب الانفجار") == "doc")
chk("indictment is a report, not an attack", E.kind("محقق انفجار مرفأ بيروت يوجه يوم الإثنين التهم لوزراء سابقين") == "doc")
chk("a live blast is still an attack", E.kind("انفجار قوي في مرفأ بيروت وسقوط جرحى") == "clash")
chk("gaza text is foreign", E.foreign_only("الأمطار مستمرة في إغراق الخيام في كل غزة وسط قيود على وصول الإغاثة"))
chk("gaza + lebanon in one text is not foreign", not E.foreign_only("هاكابي: لا تغييرات في السياسة تجاه غزة ولبنان وإيران"))
chk("closure verb after the road noun", E.kind("جسر الرينج الذي أغلقه متظاهرون ليل السبت") == "road")
chk("sudan (Blue Nile) news is foreign even with 'الخيام' = tents", E.foreign_only("مفوضة العون الإنساني بالنيل الأزرق للجزيرة: 100ألف نزحوا مؤخرا من مدن باو ودندرو وسالي ويحتاجون الغذاء والخيام"))
chk("iraq news is not lebanese", E.foreign_only("العراق ينفي التوجّه لشراء منظومة إس-400 الروسية والبرلمان يدعم حصر السلاح بيد الدولة"))
chk("iraqi passport at the beirut airport stays", not E.foreign_only("سلمان محمد الذي أوقف في المطار يحمل الجنسيتين البحرينية والعراقية وقد دخل إلى لبنان بجواز سفر عراقي"))
chk("gulf states invited to the lebanon initiative stay", not E.foreign_only("السعودية ومصر والإمارات وقطر والبحرين مدعوون لمبادرة سيادة لبنان"))
chk("ticker also rejects foreign-only", __import__("lb_common").foreign_only("الأمطار تغرق الخيام في غزة") )
chk("apartment fire is a fire event", E.kind("اندلع حريق في شقة سكنية بمحيط السراي الحكومي في بيروت جراء مفرقعات نارية أطلقها أنصار حزب الله") == "fire")
chk("arson of a car is a fire event", E.kind("إحراق سيارة في منطقة الحمرا") == "fire")
chk("burning tyres on a road stays a closure/unrest", E.kind("حرق الإطارات وقطع الطريق في الناعمة") in ("road", "unrest"))
chk("talk is not an event", E.kind("الرئيس عون يستقبل السفير الفرنسي ويبحث معه الوضع في الجنوب") is None)
chk("no place -> not placed", E.locate("غارة على إحدى القرى الحدودية") is None)
chk("area fallback", (E.locate("غارات في محافظة البقاع") or {}).get("prec") == 1)
chk("demonstration is unrest, not a drone", E.kind("مسيرة حاشدة في بيروت") == "unrest")
chk("yemen news not relevant", not KEY.search("غارات على الحديدة وصنعاء وباب المندب"))
chk("lebanon news relevant", bool(KEY.search("غارة على جنوب لبنان")))
chk("wording alone is not a ban reason (vetted sources, owner decision)", not banned("العدو السعودي والعدوان الغاشم"))
chk("an approved channel quoting al-Manar passes (owner, 2 Jan 2027)", not banned("نقلت قناة المنار أن المقاومة الإسلامية استهدفت"))
chk("neutral text passes", not banned("الجيش اللبناني يعلن انتشاراً جديداً"))
chk("every seed place inside Lebanon", all(E.gov_of(la, lo) for _, la, lo, _ in [tuple(x) for x in __import__("json").load(open(os.path.join(HERE, "seed_places.json"), encoding="utf-8"))]))
chk("israeli blast in a south village is placed", (E.locate("تفجير إسرائيلي كبير يهز بلدة زوطر الشرقية في قضاء النبطية") or {}).get("place") == "زوطر الشرقية" and E.kind("الجيش الاسرائيلي نفذ تفجيرا في بلدة زوطر الشرقية") == "blast")
chk("vowel marks do not hide the keywords", KEY.search(__import__("re").sub(r"[ً-ْٰـ]", "", "تفجيرٌ إسرائيليٌّ كبير يهزّ بلدة زوطر في قضاء النبطية")) is not None)
chk("car convoy is unrest, not a drone", E.kind("مسيرة سيارات جابت في شوارع مدينة الهرمل") == "unrest" and E.kind("مسيرة سيارات لمناصري حزب الله على أوتوستراد صيدا") == "unrest")
chk("a real drone is still a drone", E.kind("تحليق مسير فوق بيروت وضاحيتها") == "drone")
chk("demolition is a blast", E.kind("عملية نسف كبيرة بين الخيام وخراج جديدة مرجعيون") == "blast" and E.kind('الجيش الإسرائيلي يفجر "روبوتا" في وادي زبقين') == "blast")
chk("israeli armour movement is mov", E.kind("تحرك دبابة ميركافا وجنود للجيش الإسرائيلي في زوطر الشرقية قضاء النبطية") == "mov")
chk("found ordnance is ord, placed by area", E.kind("الجيش اللبناني يعثر على 3 صواريخ RPG قديمة في بلدة العمارة – عكار") == "ord" and (E.locate("الجيش اللبناني يعثر على 3 صواريخ RPG قديمة في بلدة العمارة – عكار") or {}).get("gov") == "الشمال")
chk("port anniversary is a doc", E.kind("ذكرى تفجير مرفأ بيروت") == "doc")
chk("old shells teaser is ord, not a clash", E.kind("قذائف قديمة وحضور عناصر الجيش.. ماذا حصل في عكار؟") == "ord")
def _ev(i, ty, pl, la, lo, t, title, prec=2, gov="الشمال"):
    return {"id": i, "t": t, "type": ty, "place": pl, "lat": la, "lon": lo, "prec": prec, "approx": 2, "gov": gov, "title": title, "src": "x", "srcs": ["x"], "tr": 2}
_a = _ev("1", "ord", "عماره", 34.53, 36.01, "2026-12-13T11:41:00Z", "مراسل الجديد: الجيش اللبناني يعثر على 3 قذائف RPG قديمة في بلدة العمارة – عكار")
_b = _ev("2", "ord", "الشمال", 34.4, 36.1, "2026-12-13T13:48:00Z", "العثور على ثلاث قذائف قديمة من نوع RPG داخل إحدى الأراضي في بلدة العمارة", prec=1)
_c = _ev("3", "blast", "زوطر الشرقية", 33.34, 35.53, "2026-12-13T13:21:00Z", "الجيش الاسرائيلي نفذ تفجيرا في بلدة زوطر الشرقية", gov="الجنوب")
_d = _ev("4", "mov", "زوطر الشرقية", 33.34, 35.53, "2026-12-13T12:01:00Z", "تحرك دبابة ميركافا وجنود للجيش الإسرائيلي في زوطر الشرقية", gov="الجنوب")
_e = _ev("5", "clash", "السراي الحكومي", 33.89, 35.5, "2026-12-12T20:16:00Z", "مراسل الجديد : سماع إطلاق نار في محيط السراي الحكومي", gov="بيروت")
_f = _ev("6", "clash", "السراي الحكومي", 33.89, 35.5, "2026-12-12T20:23:00Z", "اطلاق نار في محيط السراي الحكومي", gov="بيروت")
_l = [_a, _b, _c, _d, _e, _f]; _n = E.consolidate(_l)
chk("duplicate reports of one incident become one event", _n == 2 and len(_l) == 4)
chk("different kinds at the same place stay separate", {x["type"] for x in _l} >= {"blast", "mov"})
chk("politician statements are not incidents", E.kind("جبران باسيل ل وهلق شو: كيف يقوم حزب بقطع الطريق وهو في الحكومة") is None and E.kind("النائب نبيل بدر ل هنا بيروت: قائد الجيش يتهاون مع المتظاهرين") is None)
chk("a word that is also a village name is not a place", (E.locate("أنصار حزب الله يطلقون مفرقعات") or {}).get("place") is None and (E.locate("قطع أوتوستراد تمنين") or {}).get("place") != "قطع")
chk("singular car march is unrest", E.kind("مسيرة سيارة وبالدراجات النارية لمناصري حزب الله في منطقة برج رحال") == "unrest")

# a village named before "قضاء X" is the incident's spot, the district name is only context
_saved = dict(E.PL)
E.PL[E.norm("حاريص")] = [("حاريص", 33.1803, 35.377, "village")]
E.PL[E.norm("بنت جبيل")] = [("بنت جبيل", 33.12, 35.433, "town")]
E.PL_RX = E._rx(list(E.PL))
_h = E.locate("تعرض أطراف بلدتي حاريص وحداثا محلة العرايش في قضاء بنت جبيل لقصف مدفعي إسرائيلي") or {}
chk("village wins over the district named after قضاء", _h.get("place") == "حاريص")
_h = E.locate("قصف مدفعي على أطراف قضاء بنت جبيل") or {}
chk("district name alone is still used", _h.get("place") == "بنت جبيل")
E.PL.clear(); E.PL.update(_saved); E.PL_RX = E._rx(list(E.PL))

# self-correction of stored events (only with the place index present)
_e = {"id": "r1", "type": "air", "title": "محفوض: نطالب بحصر السلاح بيد الدولة", "lat": 33.9, "lon": 35.5, "place": "بيروت"}
chk("reverify drops a stored item that is no longer an incident", E.reverify(_e) == "drop")
_e = {"id": "r2", "type": "road", "title": "قطع طريق", "lat": 33.9, "lon": 35.5, "place": "x"}
chk("reverify leaves roads alone", E.reverify(_e) is None)

# a hand-verified landmark wins over a same-named OSM entry far away (Zawtar al-Sharqiyya was falling back to Nabatieh)
_saved = dict(E.PL)
E.PL[E.norm("زوطر الشرقية")] = [("زوطر الشرقية", 33.34, 35.53, "landmark"), ("زوطر الشرقية", 33.40, 35.60, "village")]
E.PL_RX = E._rx(list(E.PL))
_z = E.locate("مراسل الجديد: الجيش الاسرائيلي نفذ تفجيرا في بلدة زوطر الشرقية - قضاء النبطية") or {}
chk("Zawtar uses its verified landmark even if OSM has a far twin", _z.get("place") == "زوطر الشرقية" and abs(_z.get("lat", 0) - 33.34) < .01)
E.PL.clear(); E.PL.update(_saved); E.PL_RX = E._rx(list(E.PL))

# 14 Dec live errors: a governorate named in the text excludes same-named villages elsewhere; a head of government's statement is not a marker
_saved = dict(E.PL)
E.PL[E.norm("عمارة")] = [("عماره", 34.532, 36.01, "village")]
E.PL_RX = E._rx(list(E.PL))
_t = E.locate("مراسل الجديد: قطع طريق تل عمارة - أبلح في البقاع") or {}
chk("'تل عمارة ... في البقاع' is not the Akkar village", _t.get("gov") == "البقاع" and _t.get("place") != "عماره")
E.PL.clear(); E.PL.update(_saved); E.PL_RX = E._rx(list(E.PL))
chk("prime minister's statement is not a marker", E.kind("رئيس الوزراء اللبناني: حرية التعبير والتظاهر سلميا مكفول ولكن لن نقبل بأن يمارس على حساب حقوق الآخرين") is None)
chk("'بأن' is never read as the village Bann", (E.locate("لن نقبل بأن يمارس على حساب حقوق الآخرين") or {}).get("place") != "بان")
# 15 Dec hourly-check errors
_saved = dict(E.PL)
E.PL[E.norm("الحدث")] = [("الحدث", 33.84, 35.53, "village")]
E.PL[E.norm("شمسطار")] = [("شمسطار", 33.965, 36.017, "village")]
E.PL[E.norm("الشويفات")] = [("الشويفات", 33.8085, 35.5115, "landmark")]
E.PL_RX = E._rx(list(E.PL))
_t = "مراسلة الحدث: غارتان إسرائيليتان تستهدفان جرود شمسطار ومنطقة الشعرة في البقاع شرق لبنان"
chk("the outlet 'الحدث' after مراسلة is never the place", (E.locate(_t) or {}).get("place") == "شمسطار")
chk("'غارتان' is an air strike", E.kind(_t) == "air")
chk("'مصادر الحدث:' is not the place either", (E.locate("مصادر الحدث: غارة على بلدة شمسطار") or {}).get("place") == "شمسطار")
chk("the town الحدث itself is still found", (E.locate("غارة على حي في بلدة الحدث") or {}).get("place") == "الحدث")
_t = 'مشاهد متداولة، قال ناشروها إنها تظهر ما يبدو أنها اشتباكات بين عناصر من الجيش اللبناني ومجموعة من أنصار "حزب الله" في منطقة الشويفات، جنوب العاصمة بيروت.'
chk("Choueifat, not central Beirut", (E.locate(_t) or {}).get("place") == "الشويفات")
E.PL.clear(); E.PL.update(_saved); E.PL_RX = E._rx(list(E.PL))
chk("army statement about 'missile-manufacturing sites' is not a drone marker", E.kind('الجيش الإسرائيلي: المواقع المستهدفة في البقاع شرق لبنان بينها مواقع "لتصنيع الصواريخ"') != "drone")
chk("a real missile launch still is", E.kind("إطلاق صواريخ من جنوب لبنان باتجاه الجليل") == "drone")
chk("judicial summons in the financial-engineering file: no marker", E.kind('مصادر الحدث: بعد استدعاءات تفجير مرفأ بيروت البدء باستدعاءات قضائية مرتبطة ب"الهندسة المالية"') is None)
chk("'قطع الطريق' is a road closure", E.kind("مراسل الجديد: قطع الطريق أمام الحمرا بلازا - زحلة") == "road")
from lb_common import foreign_only
chk("Iraqi militia story is foreign", foreign_only("قصف يستهدف مقرا لكتائب حزب الله في جرف الصخر"))
chk("PMF story is foreign", foreign_only("الحشد الشعبي يعلن مقتل اثنين من عناصره"))
chk("Lebanese Hezbollah story is not", not foreign_only("حزب الله ينعى أحد عناصره في جنوب لبنان"))

# a new geocoder version re-checks stored events, it never deletes them (15 Dec: 11 valid events were lost this way)
import json as _j, tempfile as _tf
from datetime import datetime as _dt, timezone as _tz, timedelta as _td
_cwd = os.getcwd(); _d = _tf.mkdtemp(); os.chdir(_d)
_t2 = (_dt.now(_tz.utc) - _td(hours=2)).strftime("%Y-%m-%dT%H:%M:%SZ")
_old = {"id": "k1", "type": "clash", "place": "الخيام", "lat": 33.33, "lon": 35.61, "prec": 2, "approx": 2, "gov": "النبطية", "gv": E.GV - 1, "t": _t2,
        "title": "الوكالة الوطنية: قصف مدفعي اسرائيلي يستهدف بلدة الخيام", "src": "x", "srcs": ["x"], "tr": 1}
_j.dump({"items": []}, open("breaking.json", "w")); _j.dump({"items": [_old]}, open("events.json", "w"))
_rf = os.path.join(E.HERE, "restore_events.json"); _had = os.path.isfile(_rf)
if _had: os.rename(_rf, _rf + ".off")
try: E.main()
finally:
    if _had: os.rename(_rf + ".off", _rf)
_out = _j.load(open("events.json"))["items"]
chk("an event stored under the previous geocoder version is kept and re-checked", [x["id"] for x in _out] == ["k1"] and _out[0]["gv"] == E.GV)
# 26 Dec: one past the 24 h window (not re-checked) is kept too: the GV 14 bump had dropped 12 valid events of 23-25 Dec
_t30 = (_dt.now(_tz.utc) - _td(hours=30)).strftime("%Y-%m-%dT%H:%M:%SZ")
_j.dump({"items": []}, open("breaking.json", "w")); _j.dump({"items": [dict(_old, id="k2", t=_t30)]}, open("events.json", "w"))
if _had: os.rename(_rf, _rf + ".off")
try: E.main()
finally:
    if _had: os.rename(_rf + ".off", _rf)
_out = _j.load(open("events.json"))["items"]
chk("an event 30 h old under the previous geocoder version is kept (outside the re-check window, never deleted)", [x["id"] for x in _out] == ["k2"])
os.chdir(_cwd)

chk("'كبيرة' (big) is not the village Bireh", not E.PL_RX or not any(m.group(1) == E.norm("بيرة") for m in E.PL_RX.finditer(E.norm("سيكون جاهزا ل عملية كبيرة خلال أيام"))))
chk("a road shut by snow is traffic news, not a security closure", E.kind("التحكم المروري: طريق ترشيش زحلة مقطوعة أمام كافة الآليات بسبب تراكم الثلوج") is None)
chk("protesters closing a road is still a closure", E.kind("مراسل الجديد: مناصرو \"حزب الله\" قطعوا جسر الرينغ") == "road")
chk("'قضاء بنت جبيل' names the Nabatieh governorate, not Jbeil's", [E.QADA_GOV[m.group(1)] for m in E.QADA_NAME_RX.finditer(E.norm("بلدية برج قلاوية في قضاء بنت جبيل: سقوط قذيفة مدفعية في حي الكساير ليلا"))] == ["النبطية"])
chk("'قضاء جبيل' alone is Mount Lebanon", [E.QADA_GOV[m.group(1)] for m in E.QADA_NAME_RX.finditer(E.norm("في بلدة عمشيت قضاء جبيل"))] == ["جبل لبنان"])
chk("a speaker's condemnation ('ندين هذه الجريمة') is a statement, not a movement", E.kind("بري عن استهداف موقع لقوات حفظ السلام في سوريا: ندين هذه الجريمة وهي جزء من الجرائم التي ارتكبتها ولاتزال ترتكبها قوات الاحتلال الاسرائيلي") is None)
chk("garbage piling up 'because of the road closures' is not a new closure", E.kind('مشاهد خاصة للشرق توثق تراكم النفايات في شوارع العاصمة اللبنانية بيروت لليوم الثالث على التوالي بسبب قطع الطرقات من قبل أنصار "حزب الله"') is None)
chk("footage of earlier clashes ('خلال المواجهات التي دارت') is not a new incident", E.kind("قنبلة صوتية تدمر واجهة محل في بيروتاظهر مقطع فيديو لحظة تحطم واجهة محل في منطقة بشارة الخوري خلال المواجهات التي دارت بين القوى الامنية والمحتجين") is None)
chk("a live closure is still a closure", E.kind("مناصرو حزب الله يقطعون طريق المطار بالإطارات المشتعلة") == "road")
chk("an official speaking 'ل\"الجديد\":' (quoted outlet) is a statement", E.kind('محافظ بيروت القاضي مروان عبود ل"الجديد": رئيس الحكومة يبذل جهودا قصوى لحل أزمة النفايات، وبدأنا تطبيق خطة طوارئ لرفعها من الشوارع') is None)
import lb_common as _LC
chk("Iraqi Hezbollah brigades leaving Jurf al-Nasr / Akashat are Iraqi news", _LC.foreign_only("مصادر الحدث: اكتمال عملية انسحاب مقاتلي حزب الله من الألوية الملغاة من جرف النصر وعكاشات والقائم"))
chk("a Hamas statement on Gaza tents (no Lebanese place) is foreign news", _LC.foreign_only("حماس: رفض الاحتلال إدخال الخيام والبيوت المتنقلة يفاقم معاناة أكثر من 1.4 مليون نازح ويخالف اتفاق وقف النار"))
chk("Hamas in a Lebanese camp stays Lebanese", not _LC.foreign_only("اشتباك بين عناصر من حماس وفتح في مخيم عين الحلوة قرب صيدا"))
chk("an Israeli sweep with machine guns in Khiam is shooting", E.kind("عملية تمشيط إسرائيلية واسعة بالأسلحة الرشاشة في بلدة الخيام") == "clash")
chk("foreign ministers meeting (R4) is not a report marker", E.kind("اجتمع وزراء خارجية دول المجموعة الرباعية الإقليمية اليوم الجمعة في العاصمة الألمانية برلين… أقر الوزراء النهج والوثائق ذات الصلة الرامية إلى تحقيق هذه الأهداف") is None)
chk("'الرامية إلى' is not the village Ramiyeh", E.locate("أقر الوزراء الوثائق الرامية إلى تحقيق الأهداف") is None or E.locate("أقر الوزراء الوثائق الرامية إلى تحقيق الأهداف")["place"] != "رامية")
chk("the Iraqi PM al-Zaidi's adviser is Iraqi news", _LC.foreign_only("المستشار الأمني للزيدي: حصر السلاح بيد الدولة وترسيخ هيبتها وتوحيد القرار العسكري هي مرتكزات الرؤية الحكومية"))
chk("plans for Sunday's protest ('اعتراض بيئة المقاومة') are not a drone or an incident", E.kind("معلومات الجديد: لا توجه لإقامة اعتصام دائم أمام السراي الحكومي أو اقتحامه خلال تظاهرة الأحد في ساحة رياض الصلح والهدف إظهار حجم اعتراض بيئة المقاومة على قرارات الحكومة") is None)
chk("money offered to join Sunday's sit-in is not unrest yet", E.kind("معلومات موقع MTV: عناصر من حزب الله زاروا خلال الأيام الماضية عددا من منازل بلدات منطقة البقاع الشمالي وعرضوا مبالغ مالية وتأمين المواصلات إلى رياض الصلح والعودة مقابل المشاركة في اعتصام الأحد") is None)
chk("an interception of a drone is still a drone", E.kind("الجيش الإسرائيلي يعلن اعتراض مسيرة أطلقت من جنوب لبنان") == "drone")
chk("a car set ablaze near the Serail is a fire", E.kind('مراسل الجديد: اشتعال النيران في سيارة بفعل هجمات مناصري "حزب الله" في محيط السراي الحكومي وتعمل فرق الإطفاء على إخمادها') == "fire")
chk("'نشرت قوى الأمن مشاهد لتفجير قنبلة… ليل أمس' is footage of last night, not a new blast", E.kind('نشرت قوى الأمن الداخلي اللبنانية مشاهد لتفجير قنبلة يدوية، قالت إن محتجين ألقوها باتجاه عناصر مكافحة الشغب، ليل أمس، قرب مدخل السراي الحكومي') is None)
_a = {"type": "air", "t": "2026-12-19T17:53:00Z", "lat": 33.35963, "lon": 35.5911, "place": "مرجعيون", "prec": 2, "gov": "النبطية", "title": "أفادت وسائل إعلام لبنانية، نقلا عن وزارة الصحة، بسقوط شخصين جراء غارة جوية إسرائيلية استهدفت قضاء مرجعيون في جنوب لبنان."}
_b = {"type": "air", "t": "2026-12-19T17:46:00Z", "lat": 33.38832, "lon": 35.54028, "place": "جرمق", "prec": 2, "gov": "الجنوب", "title": "وزارة الصحة اللبنانية: شهيدان في غارة إسرائيلية على بلدة الجرمق بقضاء جزين جنوبي البلاد"}
chk("a strike reported on 'قضاء مرجعيون' is the same as the village strike minutes earlier", E.same_incident(_a, _b))
chk("...but not a strike on another village", not E.same_incident(dict(_b, place="الخيام", lat=33.328, lon=35.61, title="غارة على الخيام"), _b))
_ev = [dict(_b, id="v", srcs=["الجزيرة"], approx=3.0), dict(_a, id="q", srcs=["الشرق"], approx=1.2)]; E.consolidate(_ev)
chk("the merged strike stays on the village, not on the district name", len(_ev) == 1 and _ev[0]["place"] == "جرمق" and "الشرق" in _ev[0]["srcs"])
chk("protesters assaulting a TV crew 'during a live report' (رسالة مباشرة) is unrest, not an analysis", E.kind('مراسل الجزيرة: المحتجون في وسط بيروت يعتدون على مراسل ومصور قناة الجزيرة أثناء تقديم رسالة مباشرة على الهواء') == "unrest")
chk("an analysis of 'messages' is still not an incident", E.kind('غارات البقاع... رسائل آيزنكوت إلى الداخل') is None)
chk("supporters gathering now around the Serail 'on the eve of the upcoming protest' is unrest", E.kind('مناصرو “حزب الله” يتجمعون في محيط السراي الحكومي عشية التظاهرة المرتقبة في ساحة رياض الصلح') == "unrest")
chk("a call to Sunday's protest is still not an incident", E.kind('حزب الله يحشد جمهوره إلى رياض الصلح الأحد') is None)
chk("supporters attacking army soldiers at a checkpoint is unrest", E.kind('مراسلة الحدث: أتباع حزب الله يعتدون على عناصر الجيش اللبناني عند حاجز حربتا في بعلبك') == "unrest")
chk("'بدء توافد أتباع… إلى وسط بيروت' (verb first) is a gathering now", E.kind('بدء توافد أتباع ميليشيا حزب الله إلى وسط بيروت') == "unrest")
chk("buses laid on to bring supporters is preparation, not an incident", E.kind('ميليشيا حزب الله توزع سيارات وباصات على المناطق لحث أتباعها ونقلهم إلى بيروت') is None)
chk("supporters refusing an army search of their buses is a standoff (unrest)", E.kind('أتباع ميليشيا حزب الله يرفضون تفتيش الجيش اللبناني حافلاتهم في بعلبك شرقي لبنان') == "unrest")
chk("gunfire greeting the start of a speech is unrest, not a clash", E.kind('إطلاق نار وسط بيروت عند بدء كلمة زعيم ميليشيا حزب الله') == "unrest")
chk("a gunfight between supporters and security forces stays a clash", E.kind('مواجهة وإطلاق نار في "قصقص" ببيروت بين أتباع ميليشيا حزب الله والقوى الأمنية') == "clash")
chk("'إشكال في منطقة قصقص' (a scuffle) is unrest", E.kind('إشكال في منطقة قصقص في بيروت') == "unrest")
chk("'إشكال دستوري' (a legal problem) is not an incident", E.kind('إشكال دستوري حول صلاحيات الحكومة') is None)
_q = {"type": "clash", "t": "2026-12-20T11:40:00Z", "lat": 33.876, "lon": 35.50893, "place": "قصقص", "prec": 2, "gov": "بيروت", "title": "مواجهة وإطلاق نار في قصقص ببيروت بين أتباع ميليشيا حزب الله والقوى الأمنية"}
_c = {"type": "clash", "t": "2026-12-20T14:28:00Z", "lat": 33.87592, "lon": 35.49577, "place": "الكولا", "prec": 2, "gov": "بيروت", "title": "مصدر أمني لبناني للجزيرة: قتيل وعدد من الجرحى في إطلاق نار بمنطقة الكولا في بيروت"}
chk("a fatal shooting in Cola 2.5 h after the Qasqas clash 1 km away is a separate incident", not E.same_incident(_q, _c))
chk("two reports of the Cola shooting are one incident", E.same_incident(_c, dict(_c, t="2026-12-20T15:00:00Z", title="لبنان: مقتل شخص وإصابة آخرين بإطلاق نار بمنطقة الكولا ببيروت")))
_saved_bla = dict(E.PL); E.PL[E.norm("بلا")] = [("بلا", 34.26527, 35.89183, "village")]; E.PL_RX = E._rx(list(E.PL))
_r = E.locate('تزامنا مع تصعيد جديد لحزب الله بأكثر من مئة وخمسين ألف متظاهر.. إطلاق للنار يودي بحياة شخصين ويصيب آخرين، والحكومة تستنفر وتعتقل مشتبها به، والأمين العام لحزب الله يقول إن سقف التحركات بلا حدود.')
chk("'سقف التحركات بلا حدود' (without limits) is not the village of Bla", not _r or _r["place"] != "بلا")
chk("...but a strike on the village of Bla is still placed there", (E.locate('غارة إسرائيلية على بلدة بلا') or {}).get("place") == "بلا")
import tempfile as _tf, os as _os
_cwd = _os.getcwd(); _td = _tf.mkdtemp(); _os.chdir(_td); open("geo_lb.tsv", "w").close()
_ev = {"type": "unrest", "place": "بلا", "lat": 34.26527, "lon": 35.89183, "prec": 2, "title": 'تزامنا مع تصعيد جديد لحزب الله بأكثر من مئة وخمسين ألف متظاهر.. إطلاق للنار يودي بحياة شخصين ويصيب آخرين، والحكومة تستنفر وتعتقل مشتبها به، والأمين العام لحزب الله يقول إن سقف التحركات بلا حدود.'}
chk("a stored event placed on 'بلا' from 'بلا حدود' leaves the map", E.reverify(_ev) == "drop")
_os.chdir(_cwd)
E.PL.clear(); E.PL.update(_saved_bla); E.PL_RX = E._rx(list(E.PL))
chk("a clip of an earlier disposal ('بالفيديو: تفجير قنبلة…') is not a new blast", E.kind('بالفيديو: تفجير قنبلة بالقرب من السراي الحكومي') is None)
chk("'نشرت قوى الأمن مقطع فيديو يوثق لحظة تفجير…' is footage, not a new blast", E.kind('لحظة تفجير قنبلة حربية قرب السراي الحكومينشرت قوى الأمن الداخلي مقطع فيديو يوثق لحظة تفجير خبير المتفجرات في وحدة الشرطة القضائية قنبلة يدوية قرب السراي الحكومي') is None)
chk("a live strike report is untouched by the clip rule", E.kind('مراسل الجديد: غارة استهدفت بلدة بيت ياحون قضاء بنت جبيل') == "air")
chk("an unnamed machine-gun sweep of a border village is the Israeli army: shooting", E.kind('الوكالة الوطنية: عملية تمشيط جديدة بالأسلحة الرشاشة في بلدة الخيام') == "clash")
chk("a Lebanese army sweep of the barrens is not an Israeli sweep", E.kind('الجيش اللبناني ينفذ عملية تمشيط في جرود عرسال') is None)
chk("a grenade thrown by protesters, defused by a judicial-police explosives expert, is unrest", E.kind('قوى الامن الداخلي: خبير متفجرات من وحدة الشرطة القضائية بيفجير قنبلة يدوية هجومية شرقية الصنع ألقاها محتجون منذ قليل باتجاه عناصر مكافحة الشغب وذلك قرب مدخل السراي الحكومي لجهة زقاق البلاط') == "unrest")
_sr = dict(id="s1", t="2026-12-20T19:21:21Z", type="unrest", lat=33.8963, lon=35.5077, place="السراي الحكومي", prec=2, gov="بيروت", srcs=["الحدث"], tr=1, title="أتباع حزب الله يطلقون قنابل صوتية وأعيرة نارية بمحيط السراي الحكومي")
_sg = dict(_sr, id="s2", t="2026-12-20T21:01:28Z", type="clash", srcs=["الجديد"], tr=2, title="مراسل الجديد: سماع اطلاق نار مجددا في محيط السراي الحكومي")
chk("renewed gunfire at the Serail riot 1.7 h later is the same incident", E.same_incident(_sr, _sg))
_ev = [dict(_sr, srcs=list(_sr["srcs"])), dict(_sg)]; E.consolidate(_ev)
chk("...one marker survives, still a riot", len(_ev) == 1 and _ev[0]["type"] == "unrest" and "الجديد" in _ev[0]["srcs"])
chk("...but gunfire at another place is not merged", not E.same_incident(_sr, dict(_sg, place="الكولا", lat=33.873, lon=35.4935)))
chk("...nor a riot and a clash both placed only on the city name", not E.same_incident(dict(_sr, place="بيروت", prec=1, title="إشكال في بيروت"), dict(_sg, place="بيروت", prec=1, title="اشتباك في بيروت")))
chk("arrest warrants in the port-blast case are a judicial file", E.kind("مراسلة الجزيرة: مذكرتا توقيف بحق قائد الجيش السابق جان قهوجي ومدير المخابرات كميل ضاهر بقضية انفجار مرفأ بيروت") == "doc")
chk("...placed in Beirut, not on the port the case is named after", (E.locate("مراسلة الحدث: مثول مدير المخابرات السابق كميل ضاهر أمام المحقق العدلي بقضية تفجير مرفأ بيروت") or {}).get("place") == "بيروت")
chk("...also 'المحقق العدلي بانفجار مرفأ بيروت'", (E.locate("المحقق العدلي بانفجار مرفأ بيروت يصدر مذكرتي توقيف بحق قائد الجيش السابق") or {}).get("place") == "بيروت")
chk("a fire IN the port stays on the port", (E.locate("حريق في مرفأ بيروت") or {}).get("place") == "مرفأ بيروت")
chk("'عودة الهدوء إلى الكولا بعد توتر' is a calm report, not an incident", E.kind("لبنان.. عودة الهدوء إلى الكولا بعد توتر أعقب تظاهرة لحزب الله") is None)
chk("'قرار بإخلاء العميد … بقضية مرفأ بيروت' is a release order (judicial), not an evacuation", E.kind('مراسلة الحدث: قرار بإخلاء العميد المتقاعد في الأمن العام "نجم الأحمدية" مع منع السفر بقضية مرفأ بيروت') == "doc")
chk("...placed in Beirut, not on the port the case is named after", (E.locate("مراسلة الحدث: إخلاء سبيل وزير الداخلية السابق نهاد المشنوق بقضية مرفأ بيروت") or {}).get("place") == "بيروت")
chk("an Israeli evacuation order is its own kind (27 Dec)", E.kind("الجيش الإسرائيلي يطلب إخلاء بلدة يارين") == "evac")
chk("an arrest 'على خلفية تفجير مرفأ بيروت' is part of the judicial file, not a clash", E.kind("مصدر لبناني للحدث: توقيف عباس إبراهيم مدير عام الأمن العام السابق بمستشفى CMC على خلفية تفجير مرفأ بيروت") == "doc")
_saved_q = dict(E.PL); E.PL[E.norm("قصير")] = [("قصير", 34.60583, 36.2389, "village")]; E.PL_RX = E._rx(list(E.PL))
_mac = "معلومات الLBCI: من المرتقب أن يشارك ماكرون في نشاط رياضي قصير مع العسكريين الموجودين في القاعدة وأن تقام مراسم أرادها بشكل خاص تتمثل في وضع إكليل من الزهور تكريما لذكرى الجنود الفرنسيين الذين سقطوا في لبنان"
chk("a visit programme ('من المرتقب أن يشارك ماكرون…') is not an incident", E.kind(_mac) is None)
chk("'نشاط رياضي قصير' (short) is not the village of Qusayr", (E.locate(_mac) or {}).get("place") != "قصير")
chk("...but 'غارة على بلدة قصير' is", (E.locate("غارة على بلدة قصير") or {}).get("place") == "قصير")
chk("...and 'قصف مدفعي في قصير'", (E.locate("قصف مدفعي في قصير") or {}).get("place") == "قصير")
E.PL.clear(); E.PL.update(_saved_q); E.PL_RX = E._rx(list(E.PL))
chk("the prosecutor's brief in the port-blast case ('مطالعة… عند انفجار مرفأ بيروت') is a judicial file, not a clash", E.kind("مطالعة للمحامي التمييزي محمد صعب:كمية النيترات في العنبر عند انفجار مرفأ بيروت قدرت ب 2750 طنا") == "doc")
chk("...and is placed in Beirut, not on the port", (E.locate("مطالعة للمحامي التمييزي محمد صعب:كمية النيترات في العنبر عند انفجار مرفأ بيروت قدرت ب 2750 طنا") or {}).get("place") != "مرفأ بيروت")
chk("the PM on 'أهالي ضحايا انفجار مرفأ بيروت' is a statement, never a clash", E.kind("رئيس وزراء لبنان: أهالي ضحايا انفجار مرفأ بيروت انتظروا هذه اللحظة منذ6 سنوات") in (None, "doc"))
chk("port-case news ('لم يكن يعلم بأمر النيترات بمرفأ بيروت') is court news in Beirut, not a spot at the port", (E.locate("مطالعة للمحامي التمييزي: قائد الجيش اللبناني في وقته جوزيف عون لم يكن يعلم بأمر النيترات بمرفأ بيروت") or {}).get("place") == "بيروت")
chk("...also 'في قضية المرفأ'", (E.locate("مصادر الحدث: حزب الله أبلغ المسؤولين الأمنيين الذين ادعى عليهم البيطار في قضية المرفأ أنه غير قادر على حمايتهم") or {}).get("place") == "بيروت")
chk("...and 'لكل متهم في انفجار مرفأ بيروت الحق في محاكمة' is never a clash", E.kind("رئيس وزراء لبنان: سيكون لكل متهم في انفجار مرفأ بيروت الحق في محاكمة عادلة") != "clash")
chk("a blast IN the port today stays at the port", (E.locate("انفجار في مرفأ بيروت") or {}).get("place") == "مرفأ بيروت")
chk("the indictment's finding on the 2020 blast ('… لم ينجم عن تفجير متعمد بل عن مفرقعات') is court news, not a blast", E.kind("مصدر رسمي لبناني للجزيرة: القرار الاتهامي يشير إلى أن انفجار مرفأ بيروت لم ينجم عن تفجير متعمد بل عن مفرقعات") == "doc")
chk("'ما حصل في مرفأ بيروت في 4 آب' (the 2020 blast) is placed in Beirut, not on the port", (E.locate("معلومات MTV: القرار الاتهامي يقول إن ما حصل في مرفأ بيروت في 4 آب انفجار غير كامل ويعد غير مدبر") or {}).get("place") == "بيروت")
_saved_h = dict(E.PL); E.PL[E.norm("حالات")] = [("حالات", 34.08421, 35.65847, "village")]; E.PL[E.norm("السراي الحكومي")] = [("السراي الحكومي", 33.8963, 35.5077, "landmark")]; E.PL_RX = E._rx(list(E.PL))
chk("'حالات اختناق بمحيط السراي' (cases of choking) is at the Serail, not the village of Halat", (E.locate("مراسلة الجديد: حالات اختناق بمحيط السراي الحكومي جراء إلقاء القنابل المسيلة للدموع") or {}).get("place") == "السراي الحكومي")
chk("...but 'غارة على بلدة حالات' is Halat", (E.locate("إشكال في بلدة حالات") or {}).get("place") == "حالات")
E.PL.clear(); E.PL.update(_saved_h); E.PL_RX = E._rx(list(E.PL))
chk("'نقيب المحامين عن قرار انفجار بيروت: فترة السجن ستكون قصيرة' is court news, not a clash", E.kind("نقيب المحامين عن قرار انفجار بيروت: فترة السجن ستكون قصيرة") in (None, "doc"))
chk("'رئيس مجلس النواب نبيه بري أجرى اتصالات' is a title, not the parliament building", (E.locate('"ما تلعبوا معي".. بري أبلغ المعنيين!أفادت صحيفة "الديار" بأن رئيس مجلس النواب نبيه بري أجرى اتصالات بالمعنيين بملف انفجار مرفأ بيروت') or {}).get("place") != "مجلس النواب")
chk("'البعريني من السرايا: نؤكد…' is a politician's statement, not unrest", E.kind("البعريني من السرايا: نؤكد الوقوف إلى جانب مواقف سلام ومسؤولية أحداث بيروت تقع على من دعا إلى التظاهر والتحشيد وأطلق النار") is None)
chk("'الكتائب: القرار الاتهامي… خطوة' is a party statement, not a marker", E.kind("الكتائب: القرار الاتهامي في جريمة انفجار مرفأ بيروت خطوة على طريق إنهاء الإفلات من العقاب") is None)
chk("...but a clash in a village is still a clash", E.kind("اشتباك مسلح في بلدة عرسال") == "clash")
chk("an Israeli quadcopter ('محلقة') exploding over a house is a drone strike", E.kind("مراسل الجديد :محلقة اسرائيلية انفجرت فوق سطح منزل في بلدة شوكين - قضاء النبطية") == "drone")
chk("'مسيرة بالسيارات والدراجات النارية لمناصري حزب الله في بيروت' is unrest (as 'مسيرة سيارة')", E.kind("مراسل الجزيرة: مسيرة بالسيارات والدراجات النارية لمناصري حزب الله في بيروت للمطالبة بطرد السفير الأمريكي") == "unrest")
_m1 = dict(id="m1", t="2026-12-22T16:41:02Z", type="unrest", lat=33.888, lon=35.495, place="بيروت", prec=2, approx=4, gov="بيروت", srcs=["الجزيرة"], tr=1, src="الجزيرة", title="مراسل الجزيرة: مسيرة بالسيارات والدراجات النارية لمناصري حزب الله في بيروت")
_m2 = dict(_m1, id="m2", t="2026-12-22T16:56:24Z", lat=33.8965, lon=35.5065, place="وسط بيروت", approx=1.2, srcs=["الجديد"], tr=2, src="الجديد", title="مسيرة سيارة لمناصرو حزب الله في وسط بيروت")
_mv = [dict(_m1, srcs=list(_m1["srcs"])), dict(_m2, srcs=list(_m2["srcs"]))]; E.consolidate(_mv)
chk("a merged event that takes the better place also shows the text naming it (else sanity drops it)", len(_mv) == 1 and _mv[0]["place"] == "وسط بيروت" and E.sanity(_mv[0]) is None)
chk("'مناصرو حزب الله نفذوا مسيرة بالدراجات النارية جابت شوارع بيروت… للمطالبة' is the march, not a statement", E.kind('الوكالة الوطنية للإعلام: مناصرو "حزب الله" نفذوا مسيرة بالدراجات النارية جابت شوارع بيروت وتوقفت أمام الجامعة الأميركية للمطالبة بطرد السفير الأميركي') == "unrest")
chk("supporters burning the ambassador's pictures in front of the Serail is a protest act (unrest)", E.kind('مناصرو "حزب الله" يحرقون صور السفير الأميركي ميشال عيسى أمام السراي الحكومي في بيروت') == "unrest")
_saved_d = dict(E.PL); E.PL[E.norm("دوار")] = [("دوار", 33.9069, 35.69702, "village")]; E.PL[E.norm("الطيونة")] = [("الطيونة", 33.86986, 35.51351, "landmark")]; E.PL_RX = E._rx(list(E.PL))
chk("'يقطعون دوار الطيونة بشاحنات الرمل' is a road closure", E.kind("مناصرو حزب الله يقطعون دوار الطيونة بشاحنات الرمل") == "road")
chk("...at Tayouneh, not the village of Dawwar", (E.locate("مناصرو حزب الله يقطعون دوار الطيونة بشاحنات الرمل") or {}).get("place") == "الطيونة")
chk("...but 'غارة على بلدة دوار' stays on Dawwar", (E.locate("غارة على بلدة دوار") or {}).get("place") == "دوار")
E.PL.clear(); E.PL.update(_saved_d); E.PL_RX = E._rx(list(E.PL))
chk("'آيزنكوت: لن نستعجل في سحب القوات…' is a stated intention, not an incident", E.kind("آيزنكوت: لن نستعجل في سحب القوات الاسرائيلية من غزة أو لبنان ولا مطالب إقليمية لإسرائيل في سوريا") is None)
chk("'يقفلون طريق القنطاري' is a road closure", E.kind('مناصرو ميليشيا "حزب الله" يقفلون طريق القنطاري في بيروت') == "road")
chk("'اقفال طريق المطار القديم' is a road closure", E.kind("اقفال طريق المطار القديم من قبل مناصري حزب الله") == "road")
chk("'والمغادرون … السير على الأقدام بسبب قطع … لطريقي المطار' is the road closure, not a drone ('درون' inside 'والمغادرون')", E.kind("الواصلون إلى بيروت والمغادرون اضطروا إلى السير على الأقدام بسبب قطع ميليشيا حزب الله لطريقي المطار") == "road")
chk("...while 'درون إسرائيلي' / 'الدرون' stay drones", E.kind("درون إسرائيلي يستهدف سيارة في بنت جبيل") == "drone" and E.kind("الدرون استهدف دراجة نارية") == "drone")
chk("'الميليشيا تقطع نهر الموت - المتن السريع' is a road closure", E.kind("بالفيديو: الميليشيا تقطع نهر الموت - المتن السريع") == "road")
chk("'احتجاجا على إحالة قضية ضهر البيدر للمجلس العدلي': the case's name is not where the roads are closed", (E.locate("مراسل الجزيرة: مناصرو حزب الله يغلقون طرقات في مناطق لبنانية احتجاجا على إحالة قضية ضهر البيدر للمجلس العدلي") or {}).get("place") != "ضهر البيدر")
_ua = {"type": "unrest", "place": "وسط بيروت", "lat": 33.8955, "lon": 35.5055, "prec": 2, "gov": "بيروت", "t": "2026-12-23T05:23:00Z", "title": "مناصرو حزب الله يحرقون شجرة الميلاد وسط بيروت.. ويقطعون مداخل العاصمة"}
_fb = {"type": "fire", "place": "ساحة الشهداء", "lat": 33.8963, "lon": 35.5072, "prec": 2, "gov": "بيروت", "t": "2026-12-23T07:30:00Z", "title": "مشاهد متداولة تظهر اشتعال النيران في شجرة الميلاد المنصوبة بساحة الشهداء في العاصمة اللبنانية بيروت، بعدما أشعلها أشخاص"}
chk("the Christmas tree burnt by protesters (unrest) and the footage of it burning (fire) are one marker", E.same_incident(_ua, _fb))
chk("...but a fire on another street with nothing in common stays its own", not E.same_incident(_ua, dict(_fb, title="اندلاع حريق في مبنى سكني في الأشرفية")))
_geo_made = not os.path.isfile("geo_lb.tsv")
if _geo_made: open("geo_lb.tsv", "w").close()
_e = {"type": "road", "place": "ضهر البيدر", "lat": 33.81, "lon": 35.77, "prec": 2, "t": "2026-12-23T07:21:40Z", "title": "مراسل الجزيرة: مناصرو حزب الله يغلقون طرقات في مناطق لبنانية احتجاجا على إحالة قضية ضهر البيدر للمجلس العدلي"}
chk("a stored closure placed on a case name ('قضية ضهر البيدر') leaves when nothing else places it", E.reverify(dict(_e)) == "drop")
chk("...a closure on a road the text names stays", E.reverify(dict(_e, place="طريق المطار", title="مناصرو حزب الله يقطعون طريق المطار")) != "drop")
if _geo_made: os.remove("geo_lb.tsv")
chk("'أنصار حزب الله يحرقون المزيد من الأشجار في بيروت' is a protest act", E.kind('أنصار "حزب الله" يحرقون المزيد من الأشجار في بيروت') == "unrest")
chk("'قطعوا طريق الأشرفية – كرم الزيتون' sits on Achrafieh (Beirut)", (E.locate('مناصرو ميليشيا "حزب الله" قطعوا طريق الأشرفية – كرم الزيتون') or {}).get("place") in ("الأشرفية", "الاشرفية"))
chk("'سلاح الجو الإسرائيلي هاجم منشأة… النبي شيت' is an air strike", E.kind("يديعوت أحرونوت: سلاح الجو الإسرائيلي هاجم منشأة إنتاج أسلحة لحزب الله قرب قرية النبي شيت بالبقاع شرق لبنان") == "air")
chk("'سلاح الجو قصف منشأة…' / 'شن هجوما على مخازن' are air strikes", E.kind("هيئة البث الإسرائيلية: سلاح الجو قصف منشأة لصنع وسائل قتالية تابعة لحزب الله بمنطقة النبي شيت بالبقاع اللبناني") == "air" and E.kind("يديعوت أحرونوت: سلاح الجو الإسرائيلي شن هجوما على مخازن أسلحة تابعة لحزب الله شرقي لبنان") == "air")
chk("'الجيش الإسرائيلي استهدف مستودع أسلحة لحزب الله في البقاع' is an air strike, not a clash", E.kind("يديعوت أحرونوت: الجيش الإسرائيلي استهدف مستودع أسلحة لحزب الله في البقاع") == "air")
chk("'قطعوا ساحة شتورة بالسواتر الترابية' is a road closure", E.kind('مناصرو ميليشيا "حزب الله" قطعوا ساحة شتورة بالسواتر الترابية في الاتجاهين') == "road")
_saved_z = dict(E.PL); E.PL[E.norm("زيتون")] = [("زيتون", 34.2, 35.9, "village")]; E.PL_RX = E._rx(list(E.PL))
chk("'أحرقوا أشجار الزيتون بين زقاق البلاط والسراي' is not on the village Zaytoun", (E.locate("عناصر من حزب الله أحرقوا أشجار الزيتون بين زقاق البلاط والسراي الحكومي") or {}).get("place") != "زيتون")
chk("...'غارة على بلدة زيتون' still is", (E.locate("غارة على بلدة زيتون") or {}).get("place") == "زيتون")
E.PL.clear(); E.PL.update(_saved_z); E.PL_RX = E._rx(list(E.PL))
chk("'الجيش اللبناني يعيد فتح طريق شتورا بعد إغلاقه' is the end of a mapped closure, not a new one", E.kind("الجيش اللبناني يعيد فتح طريق شتورا في البقاع بعد إغلاقه من قبل ميليشيا حزب الله") is None)
chk("...'التحكم المروري: إعادة فتح السير على أوتوستراد المتن السريع' too", E.kind("التحكم المروري: إعادة فتح السير على أوتوستراد المتن السريع") is None)
chk("'إسرائيل تستهدف منشأة صواريخ لحزب الله في البقاع' is an air strike on a site, not a drone/rocket", E.kind("إسرائيل تستهدف منشأة صواريخ لحزب الله في البقاع") == "air")
chk("'تمشيط معاد واسع بالقنابل والرشاشات… في الخيام' (NNA's word for an Israeli sweep) is fire on the town", E.kind("الوكالة الوطنية: تمشيط معاد واسع بالقنابل والرشاشات الثقيلة والمتوسطة في منطقة الجلاحية في الخيام") == "clash")
_saved_m = dict(E.PL); E.PL[E.norm("معاد")] = [("معاد", 34.12, 35.68, "village")]; E.PL[E.norm("الخيام")] = [("الخيام", 33.32811, 35.60998, "town")]; E.PL_RX = E._rx(list(E.PL))
chk("'تمشيط معاد واسع… في الخيام' sits on Khiam, not the village of Maad", (E.locate("الوكالة الوطنية: تمشيط معاد واسع بالقنابل والرشاشات الثقيلة والمتوسطة في منطقة الجلاحية في الخيام") or {}).get("place") == "الخيام")
chk("...'غارة على بلدة معاد' still is Maad", (E.locate("غارة على بلدة معاد") or {}).get("place") == "معاد")
E.PL.clear(); E.PL.update(_saved_m); E.PL_RX = E._rx(list(E.PL))
chk("'متحدث باسم الخارجية الأمريكية للجزيرة: نرحب بالقرار الاتهامي…' is a statement to a channel, no marker", E.kind("متحدث باسم الخارجية الأمريكية للجزيرة: نرحب بالقرار الاتهامي الصادر عن القاضي البيطار بشأن انفجار مرفأ بيروت") is None)
chk("a TV programme's topic ('القرار الاتهامي… على طاولة \"الأربعا بنص الجمعة\" مع رياض قبيسي') is not news", E.kind('القرار الاتهامي في قضية انفجار مرفأ بيروت على طاولة "الأربعا بنص الجمعة" مع رياض قبيسي') is None)
chk("'لا شهداء ولا جرحى جراء الغارات الإسرائيلية على البقاع اليوم' is a follow-up, not a new strike", E.kind("مراسل الجديد: لا شهداء ولا جرحى جراء الغارات الإسرائيلية على البقاع اليوم") is None)
chk("...while 'غارة على البقاع ولا إصابات' is still the strike", E.kind("غارة إسرائيلية على بلدة جنتا في البقاع ولا إصابات") == "air")
chk("'قطع أوتوستراد الناعمة وخلدة في اتجاه بيروت' sits on Naameh, not on Beirut (the direction)", (E.locate('"الوكالة الوطنية": قطع أوتوستراد الناعمة وخلدة في اتجاه بيروت احتجاجا على توقيفات حادثة الكولا') or {}).get("place") == "الناعمة")
chk("'أتباع حزب الله يلقون قنبلة يدوية باتجاه قوى الأمن' is riot violence", E.kind("مراسلة الحدث: أتباع حزب الله يلقون قنبلة يدوية باتجاه قوى الأمن بمحيط السراي الحكومي ببيروت") == "unrest")
chk("...'ألقوا \"قنبلة حربية\"' too", E.kind('مراسلة الحدث: أتباع حزب الله ألقوا "قنبلة حربية" باتجاه عناصر قوى الأمن') == "unrest")
chk("an embassies' joint statement ('بيان مشترك من سفارات…: نرحب بالخطوات…') is not a record on Beirut", E.kind("بيان مشترك من سفارات بريطانيا وأستراليا وكندا وهولندا: نرحب بالخطوات المهمة التي اتخذها القاضي البيطار نحو الحقيقة والعدالة والمساءلة في ملف انفجار مرفأ بيروت") is None)
chk("'بعد تحركات حزب الله أمس.. سحابة سوداء تخيم فوق بيروت' looks back, no new closure", E.kind('بعد تحركات "حزب الله" أمس.. سحابة سوداء تخيم فوق بيروت عقب تحركات مناصري "حزب الله" أمس، التي تخللها قطع الطرقات وإحراق الإطارات') is None)
chk("'حزب الله يعلن تعليق تحركاته الاحتجاجية… اعتراضا على إحالة ملف… ضهر البيدر' is an announcement, not unrest", E.kind("حزب الله يعلن تعليق تحركاته الاحتجاجية في لبنان يومي الخميس والجمعة بمناسبة عيد الميلاد، مؤكدا استئنافها بعد العطلة، اعتراضا على إحالة ملف شحنة المتفجرات في ضهر البيدر") is None)
chk("the army's nationwide roundup ('تدابير أمنية في البقاع والشمال والجنوب ويوقف 59 شخصا ويضبط قذائف') is not one incident in the Bekaa", E.kind("الجيش ينفذ تدابير أمنية في البقاع والشمال والجنوب ويوقف 59 شخصا ويضبط قذائف صاروخية") is None)
_saved_b = dict(E.PL); E.PL[E.norm("بنيه")] = [("بنيه", 33.79, 35.6, "village")]; E.PL[E.norm("زبقين")] = [("زبقين", 33.2111, 35.2667, "village")]; E.PL_RX = E._rx(list(E.PL))
_h = "الجيش الإسرائيلي: دمرنا خلال الأيام الأخيرة بنية تحتية تضم 5 أنفاق تابعة لحزب الله في منطقة أودية زبقين جنوب لبنان"
chk("'دمرنا… بنية تحتية تضم 5 أنفاق… في أودية زبقين' is a demolition (blast)", E.kind(_h) == "blast")
chk("...on Zebqine, not the village of Bnayyeh ('بنية تحتية' = infrastructure)", (E.locate(_h) or {}).get("place") == "زبقين")
chk("...and 'الجيش الإسرائيلي يعلن تدمير 5 أنفاق… في بيان' is the same demolition, not a document", E.kind("الجيش الإسرائيلي يعلن تدمير 5 أنفاق لحزب الله جنوب لبنان زعمت المتحدثة باسم الجيش الإسرائيلي في بيان، أن قواته دمرت خلال الأيام الأخيرة خمسة أنفاق تابعة لحزب الله في أودية زبقين") == "blast")
E.PL.clear(); E.PL.update(_saved_b); E.PL_RX = E._rx(list(E.PL))
chk("'الجيش اللبناني يتحسب لقطع أتباع حزب الله لبعض الطرقات ببيروت' is a closure feared, not a closure (26 Dec)", E.kind("مراسلة الحدث: الجيش اللبناني يتحسب لقطع أتباع حزب الله لبعض الطرقات ببيروت") is None and E.kind("مناصرو حزب الله يقطعون طريق المطار") == "road")
_l = E.locate("وسائل إعلام لبنانية: سماع دوي إطلاق نار في محيط السرايا الحكومية في بيروت")
chk("'في محيط السرايا الحكومية' (feminine) sits on the Grand Serail, not central Beirut (26 Dec)", _l and abs(_l["lat"] - 33.8963) < .002 and abs(_l["lon"] - 35.5077) < .002)
# 26 Dec: the airport road closure, told four ways within 30 min
for _t in ["مراسل الجزيرة: مناصرو حزب الله يغلقون أحد مسالك طريق مطار رفيق الحريري في بيروت", "مراسل الجديد :أنصار حزب الله يقطعون كافة مداخل مطار بيروت", "ميليشيا \"حزب الله\" قطعت كل مداخل مطار بيروت"]:
    _l = E.locate(_t); chk("'%s' is a closure on the airport road (Mount Lebanon on the map, 'Beirut' in the text)" % _t[:40], E.kind(_t) == "road" and _l and abs(_l["lat"] - 33.854) < .002)
_a = {"id": "a", "type": "road", "place": "طريق المطار", "lat": 33.854, "lon": 35.4905, "t": "2026-12-26T10:13:00Z", "title": "قطع طريق المطار من قبل مناصري حزب الله", "srcs": ["LBCI"], "tr": 1, "prec": 2}
_b = dict(_a, id="b", place="مداخل مطار بيروت", t="2026-12-26T10:41:00Z", title="مراسل الجديد :أنصار حزب الله يقطعون كافة مداخل مطار بيروت")
chk("two names of one road on one point, 30 min apart = one closure", E.same_incident(_a, _b))
chk("...but two different roads stay two closures", not E.same_incident(_a, dict(_b, place="طريق سليم سلام", lat=33.87, lon=35.496, title="قطع طريق سليم سلام")))
_l = E.locate("مراسلة الحدث: أتباع حزب الله يغلقون كافة الطرقات المؤدية إلى مطار بيروت"); chk("'الطرقات المؤدية إلى مطار بيروت' is the airport road, not the airport", _l and abs(_l["lat"] - 33.854) < .002)
chk("'دبابة إسرائيلية تقصف الخيام' is shelling; 'دبابات… تتحرك… باتجاه المنصوري' stays a movement (26 Dec)", E.kind("الوكالة الوطنية للإعلام: دبابة إسرائيلية تقصف الخيام قرب المدافن") == "clash" and E.kind("دبابات إسرائيلية تتحرك من جهة البياضة باتجاه بلدة المنصوري") == "mov")
chk("'حزب الله يلوح بإغلاق الطرقة المؤدية إلى مطار بيروت لعدة أيام' is a threat, not a closure (26 Dec)", E.kind("مراسل الحدث: حزب الله يلوح بإغلاق الطرقة المؤدية إلى مطار بيروت لعدة أيام") is None and E.kind("مراسل الجديد: مناصرو حزب الله يقطعون طريق زحلة الكرك امام محطة سلهب بالاطارات المشتعلة") == "road")
chk("'مسيرة لميليشيا حزب الله في مدينة صور' is a march, 'مسيرة إسرائيلية تستهدف سيارة' a drone (26 Dec)", E.kind('مسيرة لميليشيا "حزب الله" في مدينة صور') == "unrest" and E.kind("مسيرة إسرائيلية تستهدف سيارة في صور") == "drone")
_l = E.locate('قطع عدد من أنصار "حزب الله"، السبت، الطريق الرئيسي المؤدي إلى مطار رفيق الحريري الدولي في بيروت'); chk("'الطريق الرئيسي المؤدي إلى مطار رفيق الحريري' is the airport road", _l and abs(_l["lat"] - 33.854) < .002)
chk("'الجيش الإسرائيلي: استهداف مسؤول في حزب الله قرب دوحة الحص' / 'هاجمنا قياديا بارزا…' are an air strike (26 Dec)", E.kind("الجيش الإسرائيلي: استهداف مسؤول في حزب الله قرب دوحة الحص") == "air" and E.kind("الجيش الإسرائيلي: هاجمنا قياديا بارزا في حزب الله في منطقة جبل لبنان لإزالة تهديد فوري") == "air" and E.kind("الجيش الإسرائيلي: لن نسمح لعناصر حزب الله بالعودة") is None)
_a = {"id": "d1", "type": "air", "place": "دوحة", "lat": 33.762, "lon": 35.462, "t": "2026-12-26T19:26:00Z", "title": "غارة على منطقة دوحة الحص جنوب بيروت", "srcs": ["الحدث"], "tr": 1, "prec": 2, "gov": "جبل لبنان"}
chk("...and the army's claim 4 min later at the same place is the same strike", E.same_incident(_a, dict(_a, id="d2", t="2026-12-26T19:30:00Z", title="الجيش الإسرائيلي: استهداف مسؤول في حزب الله قرب دوحة الحص")))
_b = dict(_a, id="d3", place="جبل لبنان", lat=33.864, lon=35.694, prec=1, approx=18, t="2026-12-26T19:46:00Z", title='الجيش الإسرائيلي يستهدف مسؤولا بارزا في حزب الله في جبل لبنان.. والتفاصيل مع مراسل "الجديد"')
chk("'الجيش الإسرائيلي يستهدف مسؤولا بارزا… في جبل لبنان' is the same air strike, merged with Doha al-Hoss", E.kind(_b["title"]) == "air" and E.same_incident(_a, dict(_b, type="air")))
chk("'جرى إبلاغ الأميركيين مسبقا بعملية الاستهداف في جبل لبنان' is background, not an incident", E.kind("إعلام إسرائيلي: جرى إبلاغ الأميركيين مسبقا بعملية الاستهداف في جبل لبنان") is None)
chk("'استهداف إسرائيلي لشقة سكنية في منطقة دوحة الحص' is an air strike (26 Dec)", E.kind("وكالة الأنباء اللبنانية: استهداف إسرائيلي لشقة سكنية في منطقة دوحة الحص بمحافظة جبل لبنان.") == "air")
chk("'الاستهدافات في لبنان وغزة اليوم جاءت استنادا إلى فرصة عملياتية' is an explanation, and 'غزة' there is not a Lebanese village (26 Dec)", E.kind("مسؤول عسكري إسرائيلي: الاستهدافات في لبنان وغزة اليوم جاءت استنادا إلى فرصة عملياتية") is None and "غزه" not in E.loc_clean("الاستهدافات في لبنان وغزة اليوم"))
_c = dict(_a, id="d4", place="بيروت", lat=33.892, lon=35.487, t="2026-12-26T20:09:00Z", title="هيئة البث الإسرائيلية: سلاح الجو استهدف رئيس أركان حزب الله بلال أبو عيسى في شقة سرية جنوب بيروت", gov="بيروت")
chk("'…في شقة سرية جنوب بيروت' (pinned on Beirut) is the Doha al-Hoss strike 43 min earlier", E.same_incident(_a, _c))
chk("...but a strike IN Beirut 40 min later is not merged with it", not E.same_incident(_a, dict(_c, title="غارة إسرائيلية على الضاحية الجنوبية لبيروت")))
chk("'القيادة الشمالية في حالة تأهب بعد عملية استهداف رئيس أركان حزب الله' is an alert status, not an incident (26 Dec)", E.kind("القناة 12 الإسرائيلية: القيادة الشمالية في حالة تأهب بعد عملية استهداف رئيس أركان حزب الله بجبل لبنان") is None and E.kind("اطلاق نار كثيف في محيط السراي الحكومي") == "clash")
chk("'الجيش الإسرائيلي يعلن عن استهداف رئيس أركان حزب الله… بمنطقة جبل لبنان' is the air strike", E.kind('الجيش الإسرائيلي يعلن عن استهداف رئيس أركان "حزب الله" بلال أبو عيسى بمنطقة جبل لبنان') == "air")
chk("'استهداف غير مسبوق.. إسرائيل تكشف هوية المستهدف في جبل لبنان' is about who was hit, not another strike", E.kind("استهداف غير مسبوق.. إسرائيل تكشف هوية المستهدف في جبل لبنان") is None)
chk("'حزب الله: نعلق اعتصامنا على طريق المطار' ends the protest, not a new one (27 Dec)", E.kind("حزب الله: نعلق اعتصامنا على طريق المطار على أن نعلن عن تحركاتنا في الشارع لاحقا") is None and E.kind("بعد مهلة الجيش اللبناني.. ميليشيا حزب الله تعلق اعتصام طريق مطار بيروت") is None and E.kind("مناصرو حزب الله يقطعون طريق المطار") == "road")
chk("an evacuation warning is «إنذار إخلاء», placed on the named village, not on a hamlet called «قرية» (27 Dec)", E.kind("الجيش الإسرائيلي يصدر تحذيرا بالإخلاء لسكان مبان في قرية النبي شيت بلبنان") == "evac" and (E.locate("الجيش الإسرائيلي يصدر تحذيرا بالإخلاء لسكان مبان في قرية النبي شيت بلبنان") or {}).get("place") == "النبي شيت")
chk("a warning before a strike stays a warning; a judicial release stays out; aid stays aid", E.kind("إنذار بإخلاء مبنى في الضاحية قبل استهدافه") == "evac" and E.kind("مراسلة الحدث: قرار بإخلاء سبيل وزير سابق") != "evac" and E.kind("وصول مساعدات إلى النازحين في صيدا") == "hum")
chk("generic words are never a place", all(E.norm(w) in E.STOP for w in ("قرية", "بلدة", "مدينة", "منطقة")))
chk("'في قرية النبي شيت': the noun «قرية» is stripped (27 Dec)", "قريه" not in E.loc_clean("الجيش الإسرائيلي يصدر تحذيرا بالإخلاء لسكان مبان في قرية النبي شيت بلبنان"))
chk("'الحدث ترصد الوضع في طريق مطار بيروت بعد تعليق أتباع حزب الله اعتصامهم' is not a new protest", E.kind("الحدث ترصد الوضع في طريق مطار بيروت بعد تعليق أتباع حزب الله اعتصامهم") is None)
chk("'إسرائيل تستهدف قياديا بحزب الله في أول غارة قرب بيروت' (pinned on Beirut) is the Doha al-Hoss strike", E.same_incident(_a, dict(_c, t="2026-12-26T20:51:00Z", title="إسرائيل تستهدف قياديا بحزب الله في أول غارة قرب بيروت بعهد آيزنكوت")))
chk("'أنصار حزب الله يغادرون طريق المطار… أنهى أنصار حزب الله اعتصامهم' / '…ليعلق اعتصام طريق المطار' end the protest (27 Dec)", E.kind("أنصار حزب الله يغادرون طريق المطارأنهى أنصار حزب الله اعتصامهم على طريق مطار رفيق الحريري الدولي، عقب بيان أصدره الحزب، وذلك للمشاركة في تشييع القيادي الذي اغتالته إسرائيل في غارة") is None and E.kind('مصادر الحدث: حزب الله تذرع باغتيال رئيس أركانه ليعلق اعتصام طريق المطار حتى "لا يظهر رضوخه لقرارات الدولة"') is None and E.kind("مناصرو حزب الله يقطعون طريق المطار") == "road")
chk("'سلسلة جبال لبنان الشرقية' is not the village Sharqiyeh, 'سلسلة غارات على الشرقية' still is (27 Dec)", "شرقيه" not in E.loc_clean("مراسل الحدث: 23 غارة إسرائيلية على سلسلة جبال لبنان الشرقية") and "شرقيه" in E.loc_clean("سلسلة غارات على بلدة الشرقية في النبطية"))
chk("'عون وسلام: قطع الطرق المؤدية إلى مطار… اعتداء على حق التنقل' is a statement, not a closure", E.kind("عون وسلام: قطع الطرق المؤدية إلى مطار رفيق الحريري اعتداء على حق التنقل بحرية وأمن وكرامة") is None)
chk("'لحظة استهداف المبنى المهدد في النبي شيت' is the air strike on the warned building", E.kind("لحظة استهداف المبنى المهدد في النبي شيت - البقاع") == "air")
chk("'الرئيسان عون وسلام: قطع طريق المطار ألحق أضرارا…' is a statement too", E.kind("الرئيسان عون وسلام: قطع طريق المطار ألحق أضرارا كبيرة بالمسافرين والمغتربين") is None)
chk("'وزارة الصحة: ٣ شهداء ومصابان في الغارة الإسرائيلية على دوحة الحص' 10 h later is the toll of that strike (27 Dec)", E.same_incident(_a, dict(_a, id="d5", t="2026-12-27T05:15:00Z", title="وزارة الصحة اللبنانية: ٣ شهداء ومصابان في الغارة الإسرائيلية على دوحة الحص في جبل لبنان")))
chk("...but a new strike on the same place the next morning is not", not E.same_incident(_a, dict(_a, id="d6", t="2026-12-27T05:15:00Z", title="غارة إسرائيلية جديدة تستهدف دوحة الحص")))
chk("'نعى حزب الله رئيس أركانه… الذي اغتالته إسرائيل في غارة جوية على منطقة جبل لبنان' (on the governorate) is the Doha al-Hoss strike", E.same_incident(_a, dict(_a, id="d7", place="جبل لبنان", prec=1, approx=18, lat=33.864, lon=35.694, t="2026-12-27T05:15:00Z", title='نعى "حزب الله" اللبناني، صباح الأحد، رئيس أركانه محمد علي شرف أبو عيسى، الذي اغتالته إسرائيل في غارة جوية على منطقة جبل لبنان.')))
chk("an assault on a TV crew near the airport road is unrest, not a closure (27 Dec)", E.kind('مراسل "الجديد" اختار علم لبنان بدل الحزب.. فاعتدوا على الفريق!تعرض فريق "الجديد" لاعتداء على يد عدد من أنصار "حزب الله" مساء السبت، اثناء تغطيتهم المباشرة لقطع الطريق المؤدي إلى المطار') == "unrest")
_l = E.locate("قصف مدفعي إسرائيلي يستهدف أطراف بلدة ميس الجبل في قضاء مرجعيون")
chk("a village missing from the index, named 'في قضاء مرجعيون', falls back to the district with a wide ring (27 Dec)", _l is None or _l["place"] != "مرجعيون" or _l["approx"] >= 10)
chk("the Lebanese army's rebuttal ('لا استخدام عسكريا لها ما يدحض ادعاءاتها') is not an incident; its account ('الاحتلال الإسرائيلي استهدف منازل سكنية… في النبي شيت') is the air strike (27 Dec)", E.kind("الجيش اللبناني: المباني التي استهدفتها اعتداءات إسرائيل في النبي شيت لا استخدام عسكريا لها ما يدحض ادعاءاتها") is None and E.kind("الجيش اللبناني: الاحتلال الإسرائيلي استهدف منازل سكنية عائدة لأحد عسكريي الجيش وشقيقه العسكري المتقاعد في النبي شيت") == "air")
_n = {"id": "n1", "type": "air", "place": "النبي شيت", "lat": 33.875, "lon": 36.115, "t": "2026-12-27T07:48:00Z", "title": "مراسل الحدث: غارة تحذيرية إسرائيلية تستهدف النبي شيت في البقاع شرق لبنان", "srcs": ["الحدث"], "tr": 1, "prec": 2, "gov": "البقاع"}
chk("...and that account 8 h later merges with the strike on the same village", E.same_incident(_n, dict(_n, id="n2", t="2026-12-27T15:56:00Z", title="الجيش اللبناني: الاحتلال الإسرائيلي استهدف منازل سكنية عائدة لأحد عسكريي الجيش وشقيقه العسكري المتقاعد في النبي شيت")))
_l = E.locate("مناصرو ميليشيا حزب الله يقطعون نفق المدينة الرياضية المؤدي الى المطار بالاتجاهين")
chk("'يقطعون نفق المدينة الرياضية المؤدي الى المطار' is placed at the Sports City tunnel in Beirut (27 Dec)", E.kind("مناصرو ميليشيا حزب الله يقطعون نفق المدينة الرياضية المؤدي الى المطار بالاتجاهين") == "road" and _l and _l["place"] == "نفق المدينة الرياضية" and abs(_l["lat"] - 33.8656) < .01)
_h1 = E.locate("أنباء عن إصابة ٧ عناصر من قوى الأمن الداخلي في الحمرا جراء المواجهات مع عناصر ميليشيا حزب الله"); _h2 = E.locate("مواجهات بين القوى الامنية ومناصري \"حزب الله\" في شارع بلس في الحمرا منذ قليل")
chk("'في الحمرا' / 'شارع بلس في الحمرا' are placed in Hamra, Beirut (clashes with security forces, 27 Dec)", _h1 and _h1["place"] == "الحمرا" and _h1["gov"] == "بيروت" and _h2 and _h2["place"] == "شارع بلس" and abs(_h2["lat"] - 33.8998) < .01)
_h3 = E.locate("أعلنت قوى الأمن الداخلي اللبنانية إصابة 8 عناصر من وحدات مكافحة الشغب، إثر إلقاء محتجين قنبلة باتجاههم في شارع بليس بالعاصمة بيروت")
chk("'شارع بليس' (spelling of Bliss Street) is Bliss Street in Hamra, not the generic Beirut point (27 Dec)", _h3 and _h3["place"] == "شارع بليس" and abs(_h3["lat"] - 33.8998) < .01)
_s1 = E.locate("مراسل MTV: الصوت القوي الذي سمع في بيروت ناجم عن قنبلة صوتية رميت في نفق شاتيلا")
chk("'قنبلة صوتية رميت في نفق شاتيلا' is placed at the Shatila tunnel, not the generic Beirut point (27 Dec)", _s1 and _s1["place"] == "نفق شاتيلا" and abs(_s1["lat"] - 33.8628) < .01)
_d = lambda id_, t, k, pl, la, lo, ti: {"id": id_, "t": t, "type": k, "place": pl, "lat": la, "lon": lo, "prec": 2, "approx": 4, "gov": "بيروت", "title": ti, "srcs": ["x"], "src": "x", "tr": 2}
_D = [_d("a", "2026-12-27T23:29:02Z", "air", "بيروت", 33.89196, 35.48672, "مراسلة الحدث: غارة إسرائيلية تستهدف الضاحية الجنوبية لبيروت دون إنذار"),
      _d("b", "2026-12-27T23:36:27Z", "air", "الضاحية الجنوبية", 33.84526, 35.50705, "3 غارات تستهدف الضاحية الجنوبية احداها بمحيط حي ماضي"),
      _d("c", "2026-12-27T23:51:18Z", "clash", "بيروت", 33.89196, 35.48672, "فيديو آخر من استهداف الضاحية الجنوبية لبيروت لبنان عاجل"),
      _d("e", "2026-12-28T00:01:40Z", "clash", "الضاحية الجنوبية", 33.84526, 35.50705, "من مكان الانفجارات في الضاحية الجنوبية"),
      _d("f", "2026-12-27T23:40:00Z", "air", "صور", 33.27, 35.2, "غارة على صور")]
E.consolidate(_D)
chk("one strike on the Dahiyeh reported on the Beirut point, on 'الضاحية الجنوبية' and as footage = one air marker; a strike on Tyre stays apart (27 Dec)", len(_D) == 2 and {x["type"] for x in _D} == {"air"})
_D2 = [_d("a", "2026-12-27T23:29:02Z", "air", "بيروت", 33.89196, 35.48672, "مراسلة الحدث: غارة إسرائيلية تستهدف الضاحية الجنوبية لبيروت دون إنذار"),
       dict(_d("b", "2026-12-27T23:36:27Z", "air", "الضاحية الجنوبية", 33.84526, 35.50705, "3 غارات تستهدف الضاحية الجنوبية احداها بمحيط حي ماضي"), approx=2),
       dict(_d("g", "2026-12-27T23:40:00Z", "air", "بيروت", 33.89196, 35.48672, "انفجارات في حي ماضي في ضاحية بيروت الجنوبية"), tr=1)]
E.consolidate(_D2)
chk("the merged Dahiyeh strike keeps a headline that names its place, so sanity() keeps it on the map (28 Dec)", len(_D2) == 1 and E.sanity(_D2[0]) is None)
_D3 = [_d("a", "2026-12-27T23:29:02Z", "air", "الضاحية الجنوبية", 33.84526, 35.50705, "انفجارات في حي ماضي في ضاحية بيروت الجنوبية"),
       _d("h", "2026-12-28T01:38:50Z", "boom", "الضاحية الجنوبية", 33.84526, 35.50705, "النائب عن حزب الله إبراهيم الموسوي: تفاعل مواد كيميائية في معمل أدى لاندلاع النيران وحصول انفجارات في الضاحية الجنوبية")]
E.consolidate(_D3)
chk("Dahiyeh explosions first reported as strikes, then as a chemical fire (no strike): one marker, «انفجارات — السبب غير معروف» (28 Dec)", len(_D3) == 1 and _D3[0]["type"] == "boom")
_D4 = [_d("a", "2026-12-27T23:29:02Z", "air", "الضاحية الجنوبية", 33.84526, 35.50705, "غارة إسرائيلية تستهدف الضاحية الجنوبية"), _d("h", "2026-12-28T00:10:00Z", "boom", "الضاحية الجنوبية", 33.84526, 35.50705, "دوي انفجارات في الضاحية الجنوبية")]
E.consolidate(_D4)
chk("...but explosions heard after a strike report stay the strike", len(_D4) == 1 and _D4[0]["type"] == "air")
_m = "إنفجار في حي ماضي بالضاحية الجنوبية... الموسوي: ناجم عن حريق في معمل للأحذية لا عن غارات"
_D5 = [_d("a", "2026-12-27T23:29:02Z", "boom", "الضاحية الجنوبية", 33.84526, 35.50705, "انفجارات في حي ماضي في ضاحية بيروت الجنوبية"), _d("m", "2026-12-28T06:03:39Z", E.kind(_m) or "x", "الضاحية الجنوبية", 33.84526, 35.50705, _m)]
E.consolidate(_D5)
chk("'إنفجار… ناجم عن حريق… لا عن غارات' is an explosion (not a strike) and joins the night's Dahiyeh marker 6.5 h later (28 Dec)", E.kind(_m) == "boom" and len(_D5) == 1 and _D5[0]["type"] == "boom" and E.kind("غارة إسرائيلية على بلدة عيترون") == "air")
chk("'القنبلة التي ألقاها محتجون على قوات الأمن في الحمرا هي قنبلة حربية' identifies last night's device, not a new incident; a bomb thrown now stays unrest (28 Dec)", E.kind("قوى الأمن الداخلي اللبناني: القنبلة التي ألقاها محتجون على قوات الأمن في الحمرا هي قنبلة حربية شديدة الخطورة") is None and E.kind("قوى الأمن الداخلي اللبناني: إصابة 8 عناصر من مكافحة الشغب جراء إلقاء قنبلة من قبل المحتجين") is not None)
_a1 = "معلومات للLBCI: الهيئة العامة للطيران المدني والنقل الجوي في سوريا طرحت خلال اليومين الماضيين مبادرة تقضي بوضع مطار دمشق الدولي في خدمة حركة النقل الجوي اللبنانية كبديل عن مطار بيروت في حال اقتضت الحاجة على خلفية أزمة إقفال طريق المطار"
_a2 = "الجيش اللبناني عن الانفجارات في الضاحية الجنوبية: حريق نشب في أحد المباني في حي ماضي في الضاحية ما أدى إلى وقوع عدة انفجارات داخل المبنى وتجري المتابعة للوقوف على أسباب الحادثة وملابساتها"
_D6 = [_d("a", "2026-12-27T23:29:02Z", "boom", "الضاحية الجنوبية", 33.84526, 35.50705, "انفجارات في حي ماضي في ضاحية بيروت الجنوبية"), _d("j", "2026-12-28T12:11:24Z", E.kind(_a2) or "x", "الضاحية الجنوبية", 33.84526, 35.50705, _a2)]
E.consolidate(_D6)
chk("Damascus-airport initiative 'على خلفية أزمة إقفال طريق المطار' is not a road closure; the army's 'حريق نشب… أدى إلى وقوع عدة انفجارات' is the night's explosion, merged 13 h later (28 Dec)", E.kind(_a1) != "road" and E.kind(_a2) == "boom" and len(_D6) == 1 and E.kind("مناصرو حزب الله يقطعون طريق المطار") == "road")
_q = ["القناة ١٢ الإسرائيلية عن مصدر عسكري: لم تكن هناك غارة للجيش الإسرائيلي في منطقة بيروت", "انفجارات ضخمة بحي ماضي في الضاحية الجنوبية لبيروت دون تحديد مصدرها", "فيديو لانتشار الدفاع المدني والإسغعاف في موقع الانفجار بالضاحية الجنوبية", "معلومات الجديد: حزب الله يحضر لسيناريو تصعيدي بعد رأس السنة قد يشمل العودة إلى إقفال طريق المطار"]
chk("a denial ('لم تكن هناك غارة') is not a strike; 'انفجارات… دون تحديد مصدرها' / 'في موقع الانفجار' are explosions, not clashes; 'سيناريو… قد يشمل إقفال طريق المطار' is not a closure (28 Dec)", [E.kind(x) for x in _q] == [None, "boom", "boom", None] and E.kind("الجيش الإسرائيلي: لم ننفذ أي غارة على الضاحية") is None and E.kind("غارة إسرائيلية على الضاحية الجنوبية") == "air")
_D7 = [_d("p", "2026-12-28T00:21:02Z", "boom", "بيروت", 33.89196, 35.48672, _q[1]), _d("q", "2026-12-28T00:35:02Z", "boom", "الضاحية الجنوبية", 33.84526, 35.50705, _q[2])]
E.consolidate(_D7)
chk("...and the two Dahiyeh explosion reports (one on the Beirut point) are one marker", len(_D7) == 1)
chk("'هيئة البث عن الجيش الإسرائيلي: لا صحة للتقارير عن شن غارات على بيروت' is a denial; 'شهود عيان يتحدثون عن انفجار سيارات مفخخة في حي ماضي' is an explosion, not a clash (28 Dec)", E.kind("هيئة البث عن الجيش الإسرائيلي: لا صحة للتقارير عن شن غارات على بيروت الليلة") is None and E.kind("شهود عيان يتحدثون عن انفجار سيارات مفخخة في حي ماضي بضاحية بيروت الجنوبية") == "boom")
_D8 = [_d("r", "2026-12-28T00:17:02Z", "boom", "الضاحية الجنوبية", 33.84526, 35.50705, "انفجارات في حي ماضي في ضاحية بيروت الجنوبية"), _d("s", "2026-12-28T00:41:25Z", "clash", "الضاحية الجنوبية", 33.84526, 35.50705, "لحظة الانفجار الثاني في الضاحية الجنوبية لبيروت")]
E.consolidate(_D8)
chk("an explosion marker merged with an explosion-footage report stays «انفجار», never «اشتباكات»; an analysis piece ('ملفان يضعان الحزب في دائرة التساؤلات') is not an incident (28 Dec)", len(_D8) == 1 and _D8[0]["type"] == "boom" and E.kind("انفجار حي ماضي ومطار بيروت... ملفان يضعان الحزب في دائرة التساؤلات") is None)
chk("'مشاهد من محاولات إخماد الحريق في الضاحية الجنوبية بعد الإنفجار' / 'لحظة الانفجار الثاني' are the explosion (re-checked every run), not «اشتباكات» (28 Dec)", E.kind("مشاهد من محاولات إخماد الحريق في الضاحية الجنوبية بعد الإنفجار") == "boom" and E.kind("لحظة الانفجار الثاني في الضاحية الجنوبية لبيروت") == "boom" and E.kind("اشتباكات بعد انفجار عبوة في بلدة كذا") != "boom")
chk("'مصنع الأحذية الذي يقول حزب الله إنه سبب انفجار ضاحية بيروت مقفل منذ 2024' disputes the cause of an earlier blast, not a new incident (29 Dec)", E.kind("مصادر الحدث: مصنع الأحذية الذي يقول حزب الله إنه سبب انفجار ضاحية بيروت مقفل منذ 2024") is None and E.kind("انفجار في الضاحية الجنوبية لبيروت") is not None)
chk("'فوج الهندسة… لم يتمكن من الدخول إلى موقع الانفجار في حي ماضي' follows up an earlier blast; footage 'في موقع الانفجار' of a fresh one stays an explosion (29 Dec)", E.kind("معلومات الجديد: فوج الهندسة في الجيش اللبناني لم يتمكن حتى هذه اللحظة من الدخول إلى موقع الانفجار في حي ماضي بالضاحية الجنوبية والكشف عليه") is None and E.kind("فيديو لانتشار الدفاع المدني والإسغعاف في موقع الانفجار بالضاحية الجنوبية") == "boom")
chk("'…توجهه إلى الشقة التي استهدف فيها في دوحة الحص' is background of an earlier strike, not a new incident (29 Dec)", E.kind("معلومات موقع MTV: القائد العسكري لحزب الله محمد شرف كان شارك في حفلة خطوبة قبل وقت قصير من توجهه إلى الشقة التي استهدف فيها في دوحة الحص") is None and E.kind("غارة إسرائيلية تستهدف شقة في دوحة الحص") == "air")
chk("'عن انفجارات الضاحية وإغلاق مداخل المطار.. مواقف جديدة للكتائب' is a statements piece, not a closure (29 Dec)", E.kind("عن انفجارات الضاحية وإغلاق مداخل المطار.. مواقف جديدة للكتائب") is None and E.kind("مناصرو حزب الله يقطعون مداخل المطار") == "road")
chk("'فوكس نيوز نقلا عن مصادر استخباراتية إقليمية: انفجار الضاحية الجنوبية نجم عن خلل مرتبط بالذخائر' explains an earlier blast; not a new incident (29 Dec)", E.kind("فوكس نيوز نقلا عن مصادر استخباراتية إقليمية: انفجار الضاحية الجنوبية نجم عن خلل مرتبط بالذخائر داخل منشأة تابعة لحزب الله لتصنيع المسيرات") is None and E.kind("انفجار مسيرة مفخخة فوق منزل في شوكين") is not None)
chk("'هيئة البث الإسرائيلية: الانفجار الذي وقع في بيروت حدث داخل مصنع لإنتاج المسيرات' explains an earlier blast (29 Dec)", E.kind("هيئة البث الإسرائيلية : الانفجار الذي وقع في بيروت حدث داخل مصنع لإنتاج المسيرات تابع لحزب الله") is None and E.kind("انفجار في الضاحية الجنوبية لبيروت") is not None)
chk("'انفجار الضاحية الجنوبية نجم عن اشتعال مواد' / 'حزب الله يشتبه بعمل تخريبي… تسبب بانفجارات حي ماضي' explain an earlier blast; a fresh 'انفجار في بلدة…' stays (29 Dec)", E.kind('مصادر إسرائيلية لقناة "كان": انفجار الضاحية الجنوبية لبيروت نجم عن اشتعال مواد متفجرة داخل مختبر تابع لحزب الله لإنتاج المسيرات') is None and E.kind("أ ف ب عن مصدر مطلع: حزب الله يشتبه بعمل تخريبي تقف خلفه إسرائيل تسبب بانفجارات حي ماضي في الضاحية الجنوبية") is None and E.kind("انفجار في الضاحية الجنوبية لبيروت") is not None and E.kind("انفجار مسيرة مفخخة فوق منزل في شوكين") is not None)
chk("'الطريق قرب الفوروم دو بيروت تعرضت للإقفال' / 'ألقى أشخاص… إطارات مشتعلة على الطريق بالقرب من فوروم دو بيروت' are road closures (29 Dec)", E.kind("الطريق قرب الفوروم دو بيروت تعرضت للإقفال الليلة للمرة الأولى") == "road" and E.kind('ألقى أشخاص على متن سيارة من نوع "شيروكي" إطارات مشتعلة على الطريق بالقرب من "فوروم دو بيروت" وفروا من المكان') == "road")
chk("'جميع طرقات بيروت سالكة بعد مغادرة المتظاهرين' ends a closure, not a protest; 'سالكة باستثناء محيط السراي' and a fresh closure stay (30 Dec)", E.kind("مراسل الجديد: جميع طرقات بيروت سالكة بعد مغادرة المتظاهرين") is None and E.kind("متظاهرو حزب الله غادروا كل نقاط القطع وأصبحت كل الطرقات سالكة") is None and E.kind('"الوكالة الوطنية": كل الطرق التي كان قطعها مناصرو "حزب الله" في بيروت أصبحت سالكة باستثناء محيط السراي') is not None and E.kind("مناصرو حزب الله يقطعون جسر الرينغ") is not None)
_b1 = {"type": "clash", "t": "2026-12-30T14:28:18Z", "place": "طرابلس", "lat": 34.43718, "lon": 35.83493, "prec": 2, "srcs": ["LBCI"], "tr": 2, "src": "LBCI", "title": "معلومات اولية عن محاولة استهداف حافلة في طرابلس"}
_b2 = {"type": "fire", "t": "2026-12-30T14:31:24Z", "place": "البداوي", "lat": 34.4511, "lon": 35.86526, "prec": 2, "srcs": ["الجديد"], "tr": 2, "src": "الجديد", "title": "اندلاع حريق في حافلة إثر انفجار وقع على أوتوستراد البداوي باتجاه مرفأ طرابلس"}
_b3 = {"type": "drone", "t": "2026-12-30T14:37:22Z", "place": "طرابلس", "lat": 34.43718, "lon": 35.83493, "prec": 2, "srcs": ["الحدث"], "tr": 2, "src": "الحدث", "title": "إعلام لبناني: الحافلة المستهدفة بمسيرة باتجاه مرفأ طرابلس بشمال لبنان تحمل لوحة ترقيم سورية"}
_b4 = {"type": "air", "t": "2026-12-30T14:56:19Z", "place": "طرابلس", "lat": 34.43718, "lon": 35.83493, "prec": 2, "srcs": ["الجديد"], "tr": 2, "src": "الجديد", "title": '"خطوات قبل الغارة".. اسرائيل تتبنى استهداف طرابلس وبيان!'}
_ev = [dict(x, srcs=list(x["srcs"])) for x in (_b1, _b2, _b3, _b4)]; E.consolidate(_ev)
chk("one drone strike on a bus near Tripoli reported as 'محاولة استهداف حافلة', 'حريق في حافلة… البداوي', 'الحافلة المستهدفة بمسيرة' and 'اسرائيل تتبنى استهداف طرابلس' is one drone marker (30 Dec)", len(_ev) == 1 and _ev[0]["type"] == "drone")
chk("a bus fire in another city stays separate (30 Dec)", not E.same_incident(_b2, dict(_b3, place="صيدا", lat=33.56, lon=35.37)))
chk("'الاستهداف هو الأول بهذا العمق… ما يعني أن تل أبيب وسعت نطاق الاستهداف' is analysis, not an incident (30 Dec)", E.kind("مصادر MTV: الاستهداف هو الأول بهذا العمق منذ حرب 2026 ما يعني أن تل أبيب وسعت نطاق الاستهداف لخطوط تهريب السلاح من البقاع والشمال") is None and E.kind("غارة إسرائيلية على بلدة الخيام") is not None)
chk("'مخابرات الجيش دخلت إلى موقع الانفجار في حي ماضي' follows up the 28 Dec blast; a fresh blast stays (30 Dec)", E.kind("معلومات الجديد: مخابرات الجيش دخلت إلى موقع الانفجار في حي ماضي في الضاحية الجنوبية") is None and E.kind("انفجار في الضاحية الجنوبية لبيروت") is not None)
chk("'شحنة الأسلحة التي تم استهدافها شمالي لبنان نقلت بمركبة مدنية' describes the Tripoli strike, not a new one (30 Dec)", E.kind("الجيش الإسرائيلي: شحنة الأسلحة التي تم استهدافها شمالي لبنان نقلت بمركبة مدنية") is None and E.kind("مسيرة إسرائيلية تستهدف حافلة على طريق مرفأ طرابلس البداوي شمالي لبنان") is not None)
_b5 = {"type": "clash", "t": "2026-12-30T15:28:08Z", "place": "الشمال", "gov": "الشمال", "lat": 34.42, "lon": 36.0425, "prec": 1, "title": "معلومات للLBCI: مديرية المخابرات في الجيش اللبناني أوقفت شخصين كانا على متن الباص المستهدف الذي كان متوجها من الشمال باتجاه بيروت"}
chk("'المخابرات… أوقفت شخصين كانا على متن الباص المستهدف' placed on the North governorate is the Tripoli bus strike (30 Dec)", E.same_incident(dict(_b3, gov="الشمال"), _b5) and not E.same_incident(dict(_b3, gov="الشمال"), dict(_b5, gov="الجنوب", place="الجنوب", lat=33.27, lon=35.2)))
chk("'الكشف الأولي أظهر عدم وجود أسلحة… داخل الحافلة المستهدفة' is the inquiry after the strike; the strike report itself stays (30 Dec)", E.kind("الجيش اللبناني: الكشف الأولي أظهر عدم وجود أسلحة أو ذخائر داخل الحافلة المستهدفة في طرابلس") is None and E.kind("إعلام لبناني: الحافلة المستهدفة بمسيرة باتجاه مرفأ طرابلس بشمال لبنان تحمل لوحة ترقيم سورية") is not None)
chk("'بيان للجيش بعد استهداف حافلة سورية في طرابلس: تبين من خلال الكشف الأولي…' is the inquiry after the strike (30 Dec)", E.kind("بيان للجيش بعد استهداف حافلة سورية في طرابلس: تبين من خلال الكشف الأولي الميداني عدم وجود أسلحة داخلها") is None)
chk("the army's account 'مسيرة إسرائيلية معادية استهدفت حافلة مدنية سورية في طرابلس… عدم وجود أسلحة أو ذخائر' (typed ord) is the same bus strike (30 Dec)", E.same_incident(_b3, dict(_b3, type="ord", t="2026-12-30T18:13:17Z", title="الجيش اللبناني: مسيرة إسرائيلية معادية استهدفت حافلة مدنية سورية في طرابلس من دون وقوع إصابات وتبين من خلال الكشف الأولي الميداني عدم وجود أسلحة أو ذخائر حربية داخلها")))
_z1 = {"type": "air", "t": "2026-12-30T21:36:03Z", "place": "زبقين", "lat": 33.16438, "lon": 35.26654, "prec": 2, "srcs": ["الحدث"], "tr": 2, "src": "الحدث", "title": "مراسل الحدث: غارة إسرائيلية تستهدف وادي زبقين في جنوبي لبنان"}
_z2 = dict(_z1, type="clash", t="2026-12-30T22:06:19Z", srcs=["الجديد"], src="الجديد", title="الجيش الإسرائيلي: استهدفنا فتحة نفق تابعة لحزب الله بالقرب من مسجد في بلدة زبقين جنوب لبنان")
_ev = [dict(_z1, srcs=list(_z1["srcs"])), dict(_z2, srcs=list(_z2["srcs"]))]; E.consolidate(_ev)
chk("'الجيش الإسرائيلي: استهدفنا فتحة نفق… في بلدة زبقين' half an hour after 'غارة إسرائيلية تستهدف وادي زبقين' is one air marker; another village stays separate (30 Dec)", len(_ev) == 1 and _ev[0]["type"] == "air" and not E.same_incident(_z1, dict(_z2, place="شقرا", lat=33.19, lon=35.48)))
chk("'الجيش الإسرائيلي بالفيديو: هذا ما استهدفناه في طرابلس' (typed clash) is the Tripoli drone strike (31 Dec)", E.same_incident(_b3, dict(_b3, type="clash", t="2026-12-30T14:57:23Z", title="الجيش الإسرائيلي بالفيديو: هذا ما استهدفناه في طرابلس")))
chk("'مناصرو حزب الله يقطعون شارع الحمرا الرئيسي أمام مصرف لبنان' is a road closure; a banking file stays off the map (31 Dec)", E.kind("مراسل الجديد: مناصرو حزب الله يقطعون شارع الحمرا الرئيسي أمام مصرف لبنان") == "road" and E.kind("حاكم مصرف لبنان: الهندسة المالية لن تتكرر") is None)
chk("closures 'المؤدية إلى مصرف لبنان' / 'أمام مصرف لبنان المركزي' / 'شارع المصارف… بالقرب من مصرف لبنان' are road closures on Hamra street, where the central bank stands (31 Dec)", all(E.kind(x) == "road" for x in ("مراسل الجزيرة: مناصرو حزب الله يغلقون الطرق المؤدية إلى مصرف لبنان المركزي في بيروت", "مراسلة الحدث: أتباع حزب الله يقطعون الطريق أمام مصرف لبنان المركزي", "مناصرو حزب الله يقطعون شارع المصارف والطريق بالقرب من مصرف لبنان")) and (E.locate("مراسلة الحدث: أتباع حزب الله يقطعون الطريق أمام مصرف لبنان المركزي") or {}).get("place") == "شارع الحمرا")
chk("'إخماد حريق بحافلة جراء اعتداء بمسيرة… أوتوستراد البداوي' and 'الجيش أوقف سوريين فرا من حافلة مدنية قبيل استهدافها… طرابلس' are the same bus strike (31 Dec)", E.same_incident(dict(_b2, type="drone", t="2026-12-30T14:28:18Z", title="الدفاع المدني اللبناني: إخماد حريق بحافلة جراء اعتداء بمسيرة إسرائيلية على أوتوستراد البداوي دون إصابات بشرية"), dict(_b3, t="2026-12-30T15:59:02Z", title="مصدر عسكري لبناني للجزيرة: الجيش أوقف سوريين فرا من حافلة مدنية قبيل استهدافها من مسيرة إسرائيلية في طرابلس")))
chk("'حزب الله يقول إن استهداف إسرائيل للحافلة في طرابلس هو محاولة لفرض معادلات جديدة' is a statement, not a strike (31 Dec)", E.kind('حزب الله اللبناني يقول إن استهداف إسرائيل للحافلة في طرابلس هو "محاولة لفرض معادلات جديدة "') is None and E.kind("مسيرة إسرائيلية تستهدف حافلة على طريق مرفأ طرابلس") is not None)
_r1 = {"type": "unrest", "t": "2026-12-31T19:17:23Z", "place": "بيروت", "gov": "بيروت", "lat": 33.89196, "lon": 35.48672, "prec": 2, "approx": 4, "title": "مصدر أمني لبناني للجزيرة: إصابات بين جنود الجيش اللبناني خلال تفريقهم احتجاجات لمناصري حزب الله في بيروت"}
_r2 = {"type": "clash", "t": "2026-12-31T19:31:34Z", "place": "شارع الحمرا", "gov": "بيروت", "lat": 33.8956, "lon": 35.4835, "prec": 2, "approx": 1.2, "title": "لحظة استهداف الجيش اللبناني بقنبلة في شارع الحمرا وسقوط اصابات"}
chk("'إصابات بين جنود الجيش خلال تفريقهم احتجاجات… في بيروت' and 'استهداف الجيش بقنبلة في شارع الحمرا وسقوط اصابات' are one riot; a road closure in Beirut stays apart (31 Dec)", E.same_incident(_r1, _r2) and not E.same_incident(dict(_r1, type="road", title="مناصرو حزب الله يقطعون طرقات في بيروت"), _r2))
chk("'مواجهات بين انصار حزب الله والقوى الأمنية والجيش في محيط فينيسيا - بيروت' sits on the Phoenicia landmark, not the city point (31 Dec)", (E.locate('مواجهات بين انصار "حزب الله" من جهة والقوى الأمنية والجيش من جهة أخرى في محيط فينيسيا - بيروت') or {}).get("place") == "فينيسيا")
chk("'اتباع ميليشيا حزب الله يهاجمون قوات الجيش اللبناني قرب فنيسيا' is unrest at Phoenicia (31 Dec)", E.kind("اتباع ميليشيا حزب الله يهاجمون قوات الجيش اللبناني قرب فنيسيا في بيروت") == "unrest" and (E.locate("اتباع ميليشيا حزب الله يهاجمون قوات الجيش اللبناني قرب فنيسيا في بيروت") or {}).get("place") == "فينيسيا")
chk("'بعد احتجاجات بلس.. وزير الصحة… للعسكريين الذين أصيبوا خلال الاحتجاجات' follows up last night's riot (1 Jan)", E.kind("بعد احتجاجات بلس.. وزير الصحة يتدخل لإنقاذ عسكريتابع وزير الصحة العامة الدكتور ركان ناصر الدين، الأوضاع الصحية للعسكريين الذين أصيبوا خلال الاحتجاجات التي شهدتها منطقة بلس في محيط الجامعة الأميركية") is None and E.kind("لحظة استهداف الجيش اللبناني بقنبلة في شارع الحمرا وسقوط اصابات") is not None)
chk("the army's review of last night's protests ('الاحتجاجات تصاعدت أمس وشملت قطع طرقات… طريق المطار', 'إصابة 24 جنديا… خلال الاحتجاجات في بيروت أمس') is not a new incident; a closure today stays (1 Jan)", E.kind("الجيش اللبناني : الاحتجاجات تصاعدت أمس وشملت قطع طرقات حيوية في بيروت وامتدت إلى طريق المطار") is None and E.kind("الجيش اللبناني: إصابة ٢٤ جنديا في اعتداءات بالأسلحة الحربية على قوى الأمن خلال الاحتجاجات في بيروت أمس") is None and E.kind("مناصرو حزب الله يقطعون طريق المطار") is not None)
chk("'إصابة 24 عسكريا باحتجاجات بيروت.. والجيش اللبناني يحذر' is a recap headline (1 Jan)", E.kind("إصابة 24 عسكريا باحتجاجات بيروت.. والجيش اللبناني يحذر") is None and E.kind('"الوكالة الوطنية": قصف مدفعي لحولا في قضاء مرجعيون') is not None)
chk("'حزب الله يتوعد باستمرار الاحتجاجات خلال عام 2027' is a threat, not an incident (1 Jan)", E.kind("لبنان.. حزب الله يتوعد باستمرار الاحتجاجات خلال عام 2027، وسط تصاعد التوترات والصدامات في بيروت.") is None)
chk("'إصابتان خطرتان بصفوف الجيش خلال شغب… في الحمرا' is the Hamra grenade riot already on 'شارع الحمرا' (1 Jan)", E.same_incident(dict(_r2, t="2026-12-31T19:17:23Z", place="شارع الحمرا", lat=33.8956, lon=35.4835), {"type": "unrest", "t": "2026-12-31T19:42:19Z", "place": "الحمرا", "gov": "بيروت", "lat": 33.8963, "lon": 35.4828, "prec": 2, "approx": 1.5, "title": "مصادر الحدث: إصابتان خطرتان بصفوف الجيش اللبناني خلال شغب أتباع حزب الله في الحمرا ببيروت"}))
chk("'الجيش اللبناني يعلن إصابة 24 من عناصره… خلال احتجاجات بيروت' is the army's riot tally, not a new incident; a live riot report stays (1 Jan)", E.kind("الجيش اللبناني يعلن إصابة 24 من عناصره وعناصر القوى الأمنية خلال احتجاجات بيروت.") is None and E.kind("لحظة استهداف الجيش اللبناني بقنبلة في شارع الحمرا وسقوط اصابات") is not None)
chk("'استهداف الجيش بقنبلة في شارع الحمرا' and an hour later 'نقل أحد جرحى الجيش… في الحمرا' are one marker; a clash 2 km away stays apart (1 Jan)", E.same_incident({"type": "clash", "t": "2026-12-31T19:17:23Z", "place": "شارع الحمرا", "gov": "بيروت", "lat": 33.8956, "lon": 35.4835, "prec": 2, "approx": 1.2, "title": "لحظة استهداف الجيش اللبناني بقنبلة في شارع الحمرا وسقوط اصابات"}, {"type": "clash", "t": "2026-12-31T20:18:40Z", "place": "الحمرا", "gov": "بيروت", "lat": 33.8963, "lon": 35.4828, "prec": 2, "approx": 1.2, "title": "مشاهد تظهر نقل أحد جرحى الجيش اللبناني بعد استهدافه من قبل ميليشيا حزب الله في الحمرا ببيروت"}) and not E.same_incident({"type": "clash", "t": "2026-12-31T19:17:23Z", "place": "شارع الحمرا", "gov": "بيروت", "lat": 33.8956, "lon": 35.4835, "prec": 2, "approx": 1.2, "title": "لحظة استهداف الجيش اللبناني بقنبلة في شارع الحمرا"}, {"type": "clash", "t": "2026-12-31T20:48:40Z", "place": "زقاق البلاط", "gov": "بيروت", "lat": 33.8915, "lon": 35.5125, "prec": 2, "approx": 1.2, "title": "اشتباك مسلح في زقاق البلاط"}))
chk("'اللواء عبدالله يتفقد الضباط والعناصر المصابين خلال احتجاجات بيروت' is a visit to the wounded, not a riot; 'إصابة عناصر من الجيش خلال احتجاجات' stays (1 Jan)", E.kind("اللواء عبدالله يتفقد الضباط والعناصر المصابين خلال احتجاجات بيروت ويطمئن إلى صحتهم") is None and E.kind("لحظة استهداف الجيش اللبناني بقنبلة في شارع الحمرا وسقوط اصابات") is not None)
_zr = E.locate('أنصار "حزب الله" يقطعون اوتوستراد زياد الرحباني') or {}
chk("'يقطعون اوتوستراد زياد الرحباني' is the airport road (its new name), not unplaced (1 Jan)", E.kind('أنصار "حزب الله" يقطعون اوتوستراد زياد الرحباني') == "road" and abs(_zr.get("lat", 0) - 33.854) < .01 and E.DISP.get(_zr.get("place"), _zr.get("place")) == "طريق المطار")
chk("'جسر الرينغ هو الطريق الوحيد الذي يقطعه أتباع حزب الله حاليا' is a closure on the Ring bridge (1 Jan)", E.kind("مراسلة الحدث: جسر الرينغ هو الطريق الوحيد الذي يقطعه أتباع حزب الله في بيروت حاليا") == "road" and (E.locate("مراسلة الحدث: جسر الرينغ هو الطريق الوحيد الذي يقطعه أتباع حزب الله في بيروت حاليا") or {}).get("place") == "جسر الرينغ")
chk("'قوى الأمن: سنفجر قنبلة يدوية داخل نفق' is a controlled detonation announced, not a blast; a real explosion stays (2 Jan 2027)", E.kind('"قوى الأمن" بالصور: سنفجر قنبلة يدوية داخل نفق في بيروت') is None and E.kind("وفاة احد مناصري حزب الله بانفجار رمانة يدوية في يده") is not None)
chk("'أفادت قوى الأمن بإصابة 3 ضباط و13 عنصرا خلال الاحتجاجات' is a tally of past riots (2 Jan 2027)", E.kind("أفادت قوى الأمن الداخلي اللبنانية، اليوم الجمعة، بإصابة 3 ضباط و13 عنصرا من صفوفها خلال الاحتجاجات التي نظمها أتباع حزب الله في بيروت") is None and E.kind("لحظة استهداف الجيش اللبناني بقنبلة في شارع الحمرا وسقوط اصابات") is not None)
chk("'نعيم قاسم يقرأ كلمة… مع بدء الغارات على إيران' is not a strike in Beirut; a strike on a Lebanese town stays (2 Jan 2027)", E.kind("مراقبون في بيروت: نعيم قاسم يقرأ كلمة مسجلة لم يتم تحديثها مع بدء الغارات على إيران") is None and E.kind("غارة إسرائيلية على بلدة عيتا الشعب") == "air")
print("ok", ok, "fail", bad); sys.exit(1 if bad else 0)
