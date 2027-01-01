#!/usr/bin/env python3
"""Occupied-Palestine event rules: kinds, places, actors, Gaza sides (owner, 19 Dec 2026)."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ps_events as E
bad = []
def chk(name, ok):
    if not ok: bad.append(name)
K = E.kind
chk("air", K("غارة إسرائيلية على منزل في حي الزيتون بمدينة غزة") == "air")
chk("drone", K("مسيرة إسرائيلية تستهدف مجموعة من المواطنين شرق خان يونس") == "drn")
chk("shelling", K("قصف مدفعي إسرائيلي على المناطق الشرقية لدير البلح") == "shl")
chk("fire", K("إطلاق نار من آليات الاحتلال شرق مدينة غزة") == "shl")
chk("raid", K("قوات الاحتلال تقتحم مخيم جنين وتشن حملة اعتقالات") == "clash")
chk("settlers", K("مستوطنون يهاجمون منازل الفلسطينيين في بلدة ترمسعيا") == "cas")
chk("demolition", K("جرافات الاحتلال تهدم منزلا في سلوان بالقدس") == "cas")
chk("sirens", K("دوي صفارات الإنذار في سديروت") == "int")
chk("heard", K("سماع دوي انفجارات في رفح") == "boom")
chk("statement", K("آيزنكوت: انتشار الجيش الإسرائيلي في غزة سيستمر فترة طويلة جدا") is None)
chk("lebanon", K("غارة إسرائيلية على بلدة في جنوب لبنان") is None)
chk("yemen missile on eilat kept", K("اعتراض صاروخ أطلق من اليمن باتجاه إيلات") == "int")
e = E.event("قوات الاحتلال تقتحم مخيم جنين وتشن حملة اعتقالات")
chk("place jenin camp", e and e["place"] and e["place"]["ar"] == "مخيم جنين")
chk("actor occupation", e and e["actors"][0] == "جيش الاحتلال الإسرائيلي")
e = E.event("غارة إسرائيلية على منزل في حي الزيتون بمدينة غزة")
chk("neighbourhood beats city", e and e["place"] and e["place"]["ar"] == "حي الزيتون")
e = E.event("قصف مدفعي إسرائيلي على مناطق في قطاع غزة")
chk("strip only: wide ring", e and e["place"] and e["place"]["acc"] == 4)
chk("gaza east is occupation zone", E.side_at(34.535, 31.535) == "hou")
chk("gaza city centre outside", E.side_at(34.445, 31.515) == "gov")
chk("west bank no zones", E.side_at(35.28, 32.21) is None)
# owner, 22 Dec: statements and analysis are not incidents; a hospital is the source, not the place; «مناطق متفرقة» = the Strip
PL = lambda h: (E.event(h) or {}).get("place") and E.event(h)["place"]["ar"]
chk("minister calls for", K("بارو يدعو لانسحاب إسرائيل من لبنان ويدين التوسع المحموم للاستيطان في الضفة الغربية حيث شن الجيش الإسرائيلي هجوما بريا ردا على هجمات صاروخية") is None)
chk("press conference", K("خلال مؤتمر صحفي مع نظيره الإسرائيلي.. وزير خارجية فرنسا: قصف المدنيين في غزة أمر غير مقبول") is None)
chk("analysis «despite»", K("رغم تعهد آيزنكوت بتنفيذ اتفاق وقف إطلاق النار.. الغارات الإسرائيلية تواصل حصد الأرواح في غزة") is None)
chk("hospital is the source", PL("مصدر طبي بمستشفى الشفاء: 3 شهداء ومصابون في غارة إسرائيلية استهدفت مواطنين جنوب مدينة غزة") == "غزة")
chk("hospital source, place after it", PL("مستشفى شهداء الأقصى: مصابان بنيران الاحتلال خارج مناطق سيطرته شرقي دير البلح وسط قطاع غزة") == "دير البلح")
chk("scattered areas = the Strip", PL("قتلت غارات جوية إسرائيلية 8 فلسطينيين في مناطق متفرقة من قطاع غزة بالتزامن مع زيارة الوزير إلى معبر كرم أبو سالم") == "قطاع غزة")
chk("reporter prefix still an event", K("مراسل الجزيرة: غارة إسرائيلية تستهدف شقة سكنية غرب مدينة غزة") == "air")
chk("settlers attack still an event", K("مراسلة الجزيرة: مستوطنون يهاجمون منازل فلسطينيين في بلدة بورين جنوب نابلس بالضفة الغربية") == "cas")
import importlib.util as _iu
_sp = _iu.spec_from_file_location("ps_fetch_events", os.path.join(os.path.dirname(os.path.abspath(__file__)), "fetch_events.py")); F = _iu.module_from_spec(_sp); _sp.loader.exec_module(F)
ev = [{"id": a, "t": t, "type": "shl", "place": "حي التفاح", "srcs": [s_]} for a, t, s_ in (("a", "2026-12-21T07:18:00Z", "x"), ("b", "2026-12-21T07:41:00Z", "y"), ("c", "2026-12-21T07:49:00Z", "z"), ("d", "2026-12-21T10:30:00Z", "x"))]
m = F.merge_runs(ev)
chk("three reports in half an hour = one pin", [e["id"] for e in m] == ["a", "d"] and set(m[0]["srcs"]) == {"x", "y", "z"})
# owner, 23 Dec (launch readiness): demolitions, arrests, raids, infiltration, beatings
chk("blowing up buildings", K("مراسل الجزيرة: الجيش الإسرائيلي ينسف مباني سكنية داخل مناطق سيطرته شرقي مدينة غزة") == "cas")
chk("beaten by soldiers", K("الهلال الأحمر الفلسطيني: إصابة 4 فلسطينيين إثر الاعتداء عليهم بالضرب على يد الاحتلال بجنين شمالي الضفة") == "clash")
chk("arrest verb", K("قوات الاحتلال تعتقل شابين من بلدة بيت أمر شمال الخليل") == "clash")
chk("raid verb", K("قوات الاحتلال تدهم منازل في بلدة عزون شرق قلقيلية") == "clash")
chk("special force", K("قوة خاصة إسرائيلية تسللت إلى مخيم بلاطة شرق نابلس") == "clash")
chk("bulldozing", K("جرافات الاحتلال تجرف أراضي زراعية في بلدة الخضر جنوب بيت لحم") == "cas")
chk("unicef tally still not an event", K("اليونيسف: مقتل 31 طفلا في هجمات منذ 1 نوفمبر حتى الآن في قطاع غزة") is None)
# 1 Jan 2027: tallies / recaps, a solidarity march, Syria, a faction statement, two arenas; «X في Y»; settlers «من قبل مستوطنين»
chk("running toll is not an event", K("مصادر في مستشفيات غزة: 17 شهيدا بنيران قوات الاحتلال منذ فجر اليوم بينهم 7 من عائلة واحدة في حي التفاح") is None and K("مراسل الجزيرة: ارتفاع عدد الشهداء إلى 16 بنيران قوات الاحتلال الإسرائيلي اليوم في قطاع غزة") is None)
chk("day recap is not an event", K("استهل قطاع غزة العام الجديد 2027 بموجة غارات إسرائيلية قتلت 15 فلسطينيا على الأقل") is None)
chk("a strike with a running total stays", K("قتلت غارة إسرائيلية ثلاثة أشخاص في ضربة استهدفت مركبة بمنطقة النصيرات وسط قطاع غزة، ليرتفع إجمالي الضحايا في القطاع إلى 15 شخصا") == "air")
chk("solidarity march is not a drone", K("مسيرة في مدينة اسطنبول التركية تضامنا مع الفلسطينيين في قطاع غزة") is None and K("مسيرة إسرائيلية تستهدف مجموعة من المواطنين شرق خان يونس") == "drn")
chk("syria is another room", K("إعلام سوري: القوات الإسرائيلية تتوغل في قرية أوفانيا بريف القنيطرة") is None)
chk("faction statement", K("حماس: غارات الاحتلال على الأحياء السكنية وخيام النازحين في غزة تصعيد عدواني خطير وجرائم جديدة في حق الأبرياء") is None)
chk("gaza and the west bank together: no one place", E.place("وسط تأهب إسرائيلي لمواجهة إيران.. قتلى في غزة واقتحامات بالضفة") is None)
e = E.event("مجمع ناصر الطبي: شهيد في قصف إسرائيلي على مواصي بلدة القرارة في خان يونس جنوبي قطاع غزة")
chk("X في Y: the town, not its city", e and e["place"] and e["place"]["ar"] == "القرارة")
chk("two separate towns stay unplaced", E.place("غارة على رفح وأخرى في خان يونس") is None)
chk("settlers «من قبل مستوطنين»", K("الهلال الأحمر الفلسطيني: إصابة طفلين بالاختناق إثر رشهما بالغاز من قبل مستوطنين قرب حاجز صرة غرب نابلس") == "cas")
chk("«انتهى دون إطلاق أي صاروخ» says nothing was fired; a rocket launch stays", K("إعلام إسرائيلي نقلا عن كوشنير: عام 2026 انتهى دون إطلاق أي صاروخ من قطاع غزة باتجاه إسرائيل") is None and K("إطلاق صاروخ من قطاع غزة باتجاه مستوطنات الغلاف") == "mis")
if bad: print("FAIL", bad); sys.exit(1)
print("ok")
