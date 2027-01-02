#!/usr/bin/env python3
"""Yemen event-kind regression checks (classification only, no network): python3 test_kind_ye.py"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fetch_events as F
ok = bad = 0
def chk(name, cond):
    global ok, bad
    if cond: ok += 1
    else: bad += 1; print("FAIL", name)
chk("ground fight supported by air/drones is a clash", F.kind("الجيش يخوض مواجهات مع الحوثيين على عدة جبهات في تعز، بإسناد من المقاومة الشعبية والطيران الحربي والطائرات المسيّرة") == "clash")
chk("repelling attacks with air participation is a clash", F.kind("تصدّي قواته لهجمات شنّها الحوثيون على جبهات تعز بمشاركة الطيران الحربي والمسيّر") == "clash")
chk("a real air strike stays air", F.kind("6 ضربات جوية على مواقع لميليشيا الحوثي في جبل ثرة") == "air")
chk("smuggling as the reason of an attack is not a seizure", F.kind("وزير الإعلام: استهداف الحوثي لخفر السواحل بعدن عقب اعتراض سفينة تهريب أسلحة إيرانية") != "smg")
chk("a real seizure stays smuggling", F.kind("إحباط محاولة تهريب شحنة أسلحة وذخائر ثقيلة وألغام في حضرموت") == "smg")
chk("funeral is not an incident", F.kind("الآلاف يشيعون 20 من ضحايا هجمات الميليشيات في تعز") is None)
# hourly check 15 Dec: war-plane wording is an air strike, artillery shelling is a clash
chk("'الطائرات الحربية' is an air strike", F.kind("الطائرات الحربية تستهدف الحوثيين في الكريفات شرقي تعز") == "air")
chk("artillery shelling is a clash", F.kind("استهدفنا بالمدفعية تجمعات للحوثي في الأفحام بالأقروض") == "clash")
chk("an artillery anniversary talk is not an incident", F.kind("ندوة عن تاريخ المدفعية اليمنية") is None)
def _pos(t):
    r = F.resolve(t, F.kind(t)); return r[0] if r and r[0] else None
_c = _pos("نخوض مواجهات عنيفة مع الحوثيين على جبهات عدة غرب مدينة تعز")
chk("west of Taiz CITY stays a few km from the city, not the governorate's west", bool(_c) and _c[0] == "مدينة تعز" and abs(_c[2] - 43.968) < .01 and abs(_c[1] - 13.579) < .01 and F.uncertainty("", _c) == 8)
_c = _pos("قصف حوثي على أحياء سكنية في مدينة تعز")
chk("an attack in Taiz city sits on the city with a small ring", bool(_c) and _c[0] == "مدينة تعز" and F.uncertainty("", _c) == 4)
_c = _pos("غارات جوية غربي تعز")
chk("west of Taiz (no 'city') is still the governorate's west", bool(_c) and _c[0] == "تعز" and _c[2] < 43.7)

# Taiz city fronts (live errors of 14 Dec): a named front is never pushed kilometres away by the coarse front-line map,
# a placeholder front follows the text's own bearing from the city, and siege wording means the city's surroundings
def _pos(t, eid="x"):
    p = F.resolve(t, F.kind(t) or "clash")[0]; return p, F.finalize(eid, p), F.uncertainty(t, p)
_p, _f, _r = _pos("القوات الحكومية اليمنية: نفذنا 5 غارات على مخازن أسلحة تابعة لمليشيا الحوثي الإرهابية في تبة سوفتيل شرقي تعز", "1b877dab")
chk("Sofitel stays east of the city centre", _f[1] > 44.02 and abs(_f[0] - 13.582) < .01)
_p, _f, _r = _pos("القوات الحكومية اليمنية: 4 غارات على مواقع لمليشيا الحوثي في وادي حنش ومدرات شمال غرب مدينة تعز", "c7fafb92")
chk("Wadi Haneesh 'north-west of Taiz city' is north-west of the centre", _f[0] > 13.59 and _f[1] < 44.0 and _r == 8)
_p, _f, _r = _pos("القوات الحكومية اليمنية: قصفنا تمركزا لمليشيا الحوثي في وادي أمان شمال مدينة تعز ومقر قيادة لهم بوادي حنش غربا")
chk("Wadi Aman 'north of Taiz city' is north of the centre", _f[0] > 13.6 and abs(_f[1] - 44.018) < .01)
_p, _f, _r = _pos("القوات الحكومية اليمنية: إحباط هجومين حوثيين على مواقع الجيش في قرية كحلان بمديرية صبر الموادم شرقي تعز")
chk("Sabr al-Mawadim district is a district (ring), not Jabal Sabr's summit", _p[0].startswith("صبر الموادم") and _r == 12)
_p, _f, _r = _pos("غارات على مواقع للحوثي في تعز.. \"الأعنف منذ الحصار\"")
chk("'the fiercest since the siege' is around Taiz city, not the governorate's west", abs(_f[0] - 13.579) < .02 and abs(_f[1] - 44.018) < .02)

# the basic rule (owner, 14 Dec): a strike ON Houthi positions is never on government-held ground, whatever path placed it
for _t in ["غارات على مواقع للحوثي في تعز.. \"الأعنف منذ الحصار\"",
           "مصادر من تعز: ضربات جوية على تحشيدات حوثية في منطقة السينة بمديرية صبر الموادم",
           "القوات الحكومية اليمنية: نفذنا غارات على تجمعات الحوثيين في وادي هارب غرب مدينة تعز",
           "غارات تستهدف تحشيدات حوثية على الجبهة الشرقية لمدينة تعز",
           "القوات الحكومية اليمنية: 4 غارات على مواقع لمليشيا الحوثي في وادي حنش ومدرات شمال غرب مدينة تعز"]:
    _p, _f, _r = _pos(_t)
    chk("strike on Houthis on Houthi ground: " + _t[:40], F.side_at(_f[1], _f[0]) == "hou")
chk("Houthi shelling OF the city is not a strike on Houthis", not F.hou_struck("الوكالة اليمنية: قصف حوثي على أحياء وقرى سكنية في مدينة تعز", "clash"))

# hourly review 14 Dec: Al-Awat / Al-Sina are Sabr al-Mawadim fronts (not the governorate's west); Al-Aqroudh is in Al-Misrakh; an updated strike count is the same incident
_p, _f, _r = _pos("القوات الحكومية اليمنية: نفذنا 10 غارات على مواقع للحوثيين في مخيط منطقة العاوات وفي السينة جنوبي تعز")
chk("Al-Awat / Al-Sina strikes sit in Sabr al-Mawadim on Houthi ground", _p[0].startswith("صبر الموادم") and F.side_at(_f[1], _f[0]) == "hou" and _r == 12)
_p, _f, _r = _pos("القوات الحكومية اليمنية: معارك عنيفة ضد الحوثيين في جبهة الأقروض جنوب شرقي تعز")
chk("Al-Aqroudh front is in Al-Misrakh with a ring", _p[0].startswith("الأقروض") and _r == 8)
from dedupe import numbers_conflict as _nc
chk("'ارتفاع عدد الغارات إلى 8' updates '5 غارات', not a second incident", not _nc("نفذنا 5 غارات على مخازن أسلحة في تبة سوفتيل", "ارتفاع عدد الغارات على مخازن أسلحة للحوثيين في تبة سوفتيل إلى 8"))
chk("different counts without update wording stay separate", _nc("صاروخان على مأرب 2", "4 صواريخ على مأرب"))

_a = {"id": "a", "type": "air", "place": "تبة سوفتيل · تعز", "lat": 13.582, "lon": 44.035, "t": "2026-12-13T20:04:01Z", "title": "القوات الحكومية اليمنية: نفذنا 5 غارات على مخازن أسلحة تابعة لمليشيا الحوثي الإرهابية في تبة سوفتيل شرقي تعز"}
_b = {"id": "b", "type": "air", "place": "تبة سوفتيل · تعز", "lat": 13.582, "lon": 44.035, "t": "2026-12-13T20:03:20Z", "title": "مراسل الحدث: ارتفاع عدد الغارات على مخازن أسلحة للحوثيين في تبة سوفتيل شرقي تعز إلى 8"}
chk("stored Sofitel strikes with an updated count are one incident", F.same_incident(_a, _b))

# owner decisions 14 Dec: 'تعز' alone = the city and its fronts; one incident reported twice merges (same facility within a day; same place, two kinds, within the hour)
_p, _f, _r = _pos("\"فجر اليمن\".. غارات عنيفة ضد مواقع حوثية في تعز")
chk("'تعز' alone: city surroundings, Houthi ground, ring 20", _p[0] == "محيط مدينة تعز" and F.side_at(_f[1], _f[0]) == "hou" and _r == 20)
_p, _f, _r = _pos("الطيران الحربي استهدف مواقع وتجمعات مليشيا الحوثي الإرهابية بـ68 غارة في محافظة تعز")
chk("'محافظة تعز' stays governorate-wide", _p[0] == "تعز")
_h1 = {"type": "clash", "place": "هيئة مستشفى الثورة العام - محافظة تعز", "prec": 3, "lat": 13.586, "lon": 44.023, "t": "2026-12-13T21:54:03Z", "title": "القوات الحكومية اليمنية: مليشيا الحوثي قصفت مستشفى الثورة العام في مدينة تعز"}
_h2 = dict(_h1, t="2026-12-14T12:32:10Z", title="وزارة الصحة اليمنية: قصف حوثي على مستشفى الثورة العام في تعز مساء الأحد وأشعل حريقا بمركز الأطراف الاصطناعية")
chk("the same hospital shelling reported 14 h later is one incident", F.same_incident(_h1, _h2))
_s1 = {"type": "air", "place": "محيط مدينة تعز", "prec": 2, "lat": 13.599, "lon": 44.038, "t": "2026-12-13T19:55:00Z", "title": "غارات على مواقع للحوثي في تعز.. \"الأعنف منذ الحصار\""}
_s2 = dict(_s1, type="clash", t="2026-12-13T19:54:00Z", title="مراسل الحدث: القصف على مواقع الحوثيين في محيط تعز هو الأعنف منذ بدء حصار المدينة")
chk("one story worded as air and clash a minute apart is one incident", F.same_incident(_s1, _s2))
# 15 Dec hourly-check errors
chk("explosions with warplanes overhead are an air strike", F.kind("سكان في ذمار باليمن: سماع دوي 5 انفجارات بالتزامن مع تحليق للطيران الحربي") == "air")
chk("explosions heard, cause unknown: boom marker", F.kind("مصادر من صنعاء: سماع دوي انفجارات في المدينة") == "boom")
chk("6 explosions heard in Sanaa: boom", F.kind("مصادر من صنعاء: سماع دوي 6 انفجارات في أنحاء متفرقة من المدينة") == "boom")
chk("explosions heard in a Houthi camp, no cause: boom", F.kind("سماع دوي انفجارات في معسكر للحوثيين شمال صنعاء") == "boom")
chk("explosions heard + interception: not a boom", F.kind("سماع دوي انفجارات ناجمة عن اعتراض مسيّرة حوثية في مأرب") != "boom")
chk("explosions heard after an air strike stay air", F.kind("سماع دوي انفجار عنيف إثر غارة جوية على معسكر في صنعاء") == "air")
chk("strike on Houthi capabilities in a port is air, not artillery", F.kind("مصادر من الحديدة: قصف يستهدف قدرات تشغيلية لميليشيا الحوثي في ميناء رأس عيسى") == "air")
chk("Houthi shelling of depots in Taiz stays shelling", F.kind("قصف حوثي يستهدف مخازن الغذاء في مدينة تعز") == "clash")
chk("artillery stays artillery", F.kind("قصف مدفعي حوثي على قرى في الضالع") == "clash")
chk("a tally of yesterday's strikes is not a new incident", F.kind("القوات الحكومية اليمنية: نواصل القتال مع الحوثيين في جبهات صبر لليوم الثاني و54 غارة على مواقعهم في تعز أمس") is None)
chk("today's strikes with a number are still an incident", F.kind("مقاتلات التحالف تشن 3 غارات على مواقع الحوثي في صرواح") == "air")
chk("'غارتان' is an air strike", F.kind("غارتان على مواقع للحوثي في حرض") == "air")

# 15 Dec: 'بمطار الحديدة' was placed 28 km away in farmland (the attached preposition hid the facility)
os.environ.setdefault("RQ_OFFLINE", "1")
_c = F.locate("مراسل الحدث: 4 غارات استهدفت تجمعات ميليشيا الحوثي في غربي مدينة تَعِز", "air")
chk("vowel marks do not hide the place ('تَعِز')", bool(_c) and _c[0] == "مدينة تعز")
_a = {"type": "air", "t": "2026-12-15T06:31:00Z", "place": "تعز", "lat": 13.353, "lon": 43.526, "prec": 1, "approx": 20, "title": "القوات الحكومية اليمنية: الطائرات الحربية تشن 4 غارات وتستهدف تجمعات لجماعة الحوثي بمناطق سيطرتها غربي تعز"}
_b = {"type": "air", "t": "2026-12-15T08:57:00Z", "place": "مدينة تعز", "lat": 13.5589, "lon": 43.9478, "prec": 2, "approx": 8, "title": "مراسل الحدث: 4 غارات استهدفت تجمعات ميليشيا الحوثي في غربي مدينة تعز"}
chk("the same 4 raids given once at governorate level and once west of the city are one incident", F.same_incident(_a, _b))
chk("a far-away strike with another count stays separate", not F.same_incident(_a, dict(_b, title="مراسل الحدث: 7 غارات على مواقع الحوثي في صعدة", place="صعدة", lat=16.94, lon=43.76)))
chk("'انفجارات تهز مدينة عدن' (no cause) is a boom, not a clash", F.kind("مراسل الجزيرة: انفجارات تهز مدينة عدن") == "boom")
chk("explosions with a named cause keep the cause's kind", F.kind("انفجارات تهز عدن إثر هجوم بمسيرة حوثية") == "drone")
_la, _lo = F.finalize("f6f178e344", ("عدن", 12.785, 45.018, 1, None, None, ["عدن"]))
chk("the spread never leaves a governorate point in the sea (Aden)", F.gov_of(_la, _lo) == "عدن")
chk("yesterday's tally ('شن أمس الاثنين 83 غارة') is no marker", F.kind("ذكر المركز الإعلامي لمحور تعز، الثلاثاء، أن الطيران الحربي شن أمس الاثنين 83 غارة جوية في استهدفت مواقع ومخازن أسلحة") is None)
chk("a casualty tally ('مصرع 313 حوثيا… ب83 غارة') is no marker", F.kind("مصرع 313 حوثيا وتدمير آليات وأسلحة ب83 غارة جوية في تعز") is None)
chk("a ground raid ('عملية إغارة') is a clash, not an air strike", F.kind("القوات المسلحة والمقاومة الشعبية تنفذ عملية إغارة نوعية على تجمعات للحوثيين في منطقة المقضى بعزلة الأقروض") == "clash")
chk("a few strikes with civilian deaths stay an air strike", F.kind("مقتل 3 مدنيين في غارة على صعدة") == "air")
chk("a casualty tally over months is no marker", F.kind("الحكومة اليمنية: حصار الحوثي لتعز أسفر عن 846 قتيلا وجريحا خلال 4 شهور") is None)
chk("a fresh incident with casualties stays a marker", F.kind("مقتل 3 مدنيين بقصف حوثي على حي سكني في تعز") == "clash")
_t = "نشر المركز الإعلامي للقوات المسلحة اليمنية مشاهد قال إنها توثق استهداف طائرات مسيرة تابعة للمنطقة العسكرية السادسة آليات وتجمعات وتحصينات للحوثيين في جبهات جنوب شرقي محافظة الجوف."
_p = F.locate(_t, "drone"); _la, _lo = F.finalize("0323070f53", _p)
chk("drone strikes ON Houthi positions sit on Houthi-held ground (Jawf)", F.side_at(_lo, _la) == "hou" and F.gov_of(_la, _lo) == "الجوف")
chk("'نشدد على…' (a leader's statement) is no marker", F.kind("العليمي: نشدد على تكامل الجهود الحكومية للاستجابة للاحتياجات الإنسانية والمعيشية في تعز") is None)
chk("a real aid delivery stays hum", F.kind("وصول قافلة مساعدات إغاثية إلى مدينة تعز") == "hum")
chk("a 58-strike count is a tally, not one incident", F.kind("القوات الحكومية اليمنية: طائراتنا الحربية شنت 58 غارة جوية على مواقع وتجمعات مليشيا الحوثي في تعز") is None)
chk("a handful of strikes stays an air strike", F.kind("محور تعز العسكري: 3 غارات استهدفت تحشيدات ومواقع للميليشيا في الشقب") == "air" and F.kind("10 غارات على مواقع الحوثي في صبر") == "air")
chk("'672 عملية استهداف… في مختلف الجبهات' is a tally", F.kind("القوات الحكومية اليمنية: نفذنا 672 عملية استهداف ضد مليشيا الحوثي في مختلف جبهات القتال خلال الساعات الماضية") is None)
p = F.locate("مصادر من الحديدة: ضربات جوية تستهدف مواقع عسكرية حوثية بمطار الحديدة", "air")
chk("'بمطار الحديدة' is placed on Hodeidah airport", p and p[0] == "مطار الحديدة" and abs(p[1] - 14.753) < .01 and abs(p[2] - 42.9763) < .01 and p[3] == 3)
chk("a facility keeps its real point (no spreading)", F.finalize("6ffa7a4b49", p) == (14.753, 42.9763))
chk("'قاعدة الديلمي' is Sanaa airport", (F.locate("غارات على قاعدة الديلمي شمال صنعاء", "air") or [None])[0] == "مطار صنعاء")
chk("the preposition is not part of the facility phrase", F.landmark_phrase("قصف بمطار الحديدة") == "مطار الحديدة" and F.landmark_phrase("استهداف لمعسكر خالد") == "معسكر خالد")
chk("no facility -> no facility point", F.facility("دوي انفجارات شرقي الحديدة") is None)

chk("air strike on a missile launch site is air", F.kind("مصادر في ذمار: ضربات جوية استهدفت موقع إطلاق الصاروخين الحوثيين شمال ذمار") == "air")
chk("air strikes on missile stores are air", F.kind("غارات تستهدف مخازن الصواريخ في جبل عطان") == "air")
chk("a Houthi missile launch stays drone", F.kind("الحوثيون يطلقون صاروخا باليستيا باتجاه مأرب") == "drone")
chk("reporter: blasts in Sanaa, no cause = boom", F.kind("مراسل الجزيرة: انفجارات في العاصمة اليمنية صنعاء") == "boom")
chk("blasts from air strikes keep their cause", F.kind("انفجارات في صنعاء جراء غارات جوية") == "air")
chk("artillery and rocket launchers are a clash, not a missile", F.kind('أعلن المركز الإعلامي للقوات المسلحة اليمنية عن استهداف مواقع وتجمعات وإمدادات تابعة للحوثيين في جبهات محافظتي مأرب والجوف باستخدام المدفعية وراجمات الصواريخ ضمن عملية "فجر اليمن".') == "clash")
chk("a ballistic missile on Marib stays drone", F.kind("الحوثيون يطلقون صاروخا باليستيا على مدينة مأرب") == "drone")
chk("a party media center's footage of earlier strikes is not a new incident", F.kind("مشاهد ليلية نشره المركز الإعلامي للقوات المسلحة اليمنية قال إنها من استهدافات القوة الصاروخية مواقع وتجمعات الحوثيين في جبهات مأرب وجنوبي الجوف") is None)
chk("footage of a new blaze is still an incident", F.kind("مشاهد تظهر اشتعال النيران في ميناء الحديدة بعد غارات جوية") == "air")
chk("forces taking positions on a front is fighting", F.kind("القوات الحكومية اليمنية: قواتنا أحكمت السيطرة على مواقع مهمة في جبهة جنوب غرب صبر بتعز") == "clash")
chk("'السيطرة على الحريق' is not fighting", F.kind("الدفاع المدني يسيطر على حريق في سوق بعدن") != "clash")
chk("a 'missile brigade' commander killed in an air strike is air", F.kind("مصادر الحدث: مقتل قائد لواء الصواريخ والدروع بالمنطقة العسكرية الحوثية الخامسة بغارة في تعز") == "air")
chk("the Houthi militia targeting an ambulance is an attack", F.kind("مصادر طبية في تعز: ميليشيا الحوثي تستهدف سيارة إسعاف أثناء مرورها في طريق جبل صبر") == "clash")
chk("'10 ambulances in two months' is a tally", F.kind("مصادر طبية في تعز: ميليشيا الحوثي استهدفت 10 سيارات إسعاف خلال شهرين") is None)
_a = {"type": "clash", "t": "2026-12-17T17:36:02Z", "place": "جبل صبر", "lat": 13.52, "lon": 44.03, "prec": 2, "title": "مصادر طبية في تعز: ميليشيا الحوثي تستهدف سيارة إسعاف أثناء مرورها في طريق جبل صبر"}
_b = {"type": "clash", "t": "2026-12-17T17:50:00Z", "place": "محيط مدينة تعز", "lat": 13.5789, "lon": 44.0178, "prec": 2, "approx": 10, "title": "الوكالة اليمنية: إصابة ثلاثة مدنيين في قصف حوثي استهدف سيارة إسعاف في تعز."}
_c = {"type": "clash", "t": "2026-12-17T15:07:00Z", "place": "جبل صبر", "lat": 13.4979, "lon": 44.0247, "prec": 2, "title": "القوات الحكومية اليمنية: قواتنا أحكمت السيطرة على مواقع مهمة في جبهة جنوب غرب صبر بتعز"}
chk("the same ambulance hit reported twice within the hour is one incident", F.same_incident(_a, _b))
chk("an ambulance hit is not the earlier 'positions taken' story on the same mountain", not F.same_incident(_c, _a))
chk("'طائراتنا الحربية تستهدف' (our warplanes) is an air strike", F.kind("القوات الحكومية اليمنية: طائراتنا الحربية تستهدف تجمعات الحوثيين في سائلة الكسارة ومحيط تبة الميدان غربي تعز") == "air")
_d1 = {"type": "drone", "t": "2026-12-18T05:19:00Z", "place": "مدينة تعز", "lat": 13.5789, "lon": 43.9678, "prec": 2, "approx": 8, "title": "اشتباكات على الجبهة الغربية لتعز.. ودخول المسيرات"}
_d2 = {"type": "drone", "t": "2026-12-18T05:19:30Z", "place": "محيط مدينة تعز", "lat": 13.5789, "lon": 44.0178, "prec": 2, "approx": 10, "title": "لأول مرة.. المسيرات الانقضاضية تدخل خط المواجهة في تعز"}
chk("two outlets' same-minute headlines on drones entering the Taiz front are one story", F.same_incident(_d1, _d2))
_s1 = {"type": "clash", "t": "2026-12-16T12:07:14Z", "place": "جبل صبر", "lat": 13.52, "lon": 44.03, "prec": 2, "title": "القوات الحكومية اليمنية: تصدينا لهجومين منفصلين للحوثيين على جبهتي الشقب والأقروض"}
_s2 = {"type": "clash", "t": "2026-12-16T12:08:00Z", "place": "جبل صبر", "lat": 13.5, "lon": 44.02, "prec": 2, "title": "القوات الحكومية اليمنية: نخوض مواجهات مع الحوثيين في جبل صبر بإسناد من الطائرات الحربية"}
chk("the outlet's attribution word alone does not make two Sabr stories one", not F.same_incident(_s1, _s2))
chk("a UN commissioner's assessment of Taiz civilians is not an incident", F.kind("قال مفوض الأمم المتحدة السامي لحقوق الإنسان، فولكر تورك، إن المدنيين في محافظة تعز اليمنية يواجهون وضعا صعبا بسبب الحصار الذي يفرضه الحوثيون، مشيرا إلى أنهم معرضون للأعمال العدائية، ويواجهون تهديدا مستمرا بالموت والإصابة.") is None)
chk("air defences activated over Aden is a drone/missile incident", F.kind("مراسل الحدث: تفعيل الدفاعات الجوية في عدن") == "drone")
chk("'neutralising 616 Houthis' across three fronts is a tally", F.kind("الجيش اليمني يعلن استهداف مواقع الحوثيين في جبهات مأرب والجوف ولحج، وتحييد 616 من قياداتهم وعناصرهم، وتدمير وإعطاب 124 وسيلة قتالية") is None)
chk("'renewed bombardment of the Kharafi camp' in Sanaa is an air strike (the capital has no ground front)", F.kind("مصادر من صنعاء: تجدد القصف على معسكر الخرافي") == "air")
chk("artillery on a camp at the Nihm front stays a clash", F.kind("قصف مدفعي على معسكر في نهم شرق صنعاء") == "clash")
chk("Houthi shelling of a camp stays a clash", F.kind("قصف حوثي على معسكر للقوات الحكومية في تعز") == "clash")
chk("artillery and drones on front-line gatherings is a clash", F.kind("القوات الحكومية اليمنية: استهداف تجمعات وتحركات للحوثيين بالمدفعية والطائرات المسيرة بمحافظة الجوف") == "clash")
chk("a drone shot down by artillery stays a drone", F.kind("إسقاط طائرة مسيرة حوثية بالمدفعية في تعز") == "drone")
chk("the Coalition 'dealing with 3 smuggling ships' at Ras Isa is its strike, not a smuggling marker", F.kind("التحالف: تعاملنا مع 3 سفن عملت على تهريب ونقل المصادر الحيوية لميناء رأس عيسى الخاضع للميليشيا الحوثية") == "air")
chk("'التحالف يدمر مصادر حيوية… في ميناء رأس عيسى' is an air strike", F.kind("التحالف يدمر مصادر حيوية لميليشيا الحوثي في ميناء رأس عيسى") == "air")
chk("a Coalition warning ('سيتم التعامل مع أي سفينة') is not a strike", F.kind("التحالف: سيتم التعامل مع أي سفينة تحاول خرق آلية الأمم المتحدة للتحقق والتفتيش في الموانئ اليمنية") is None)
_h = {"id": "h", "t": "2026-12-19T17:57:00Z", "type": "clash", "lat": 15.15, "lon": 42.6, "place": "رأس عيسى", "prec": 2, "role": None, "side": None, "tr": 1, "srcs": ["الجزيرة"], "src": "الجزيرة", "url": "u1", "title": "وسائل إعلام تابعة لأنصار الله الحوثيين: هجوم يستهدف ميناء رأس عيسى بالحديدة"}
_c = {"id": "c", "t": "2026-12-19T18:15:00Z", "type": "air", "lat": 15.1817, "lon": 42.6277, "place": "ميناء رأس عيسى النفطي", "prec": 3, "role": None, "side": None, "tr": 2, "srcs": ["الحدث"], "src": "الحدث", "url": "u2", "title": "التحالف: تعاملنا مع 3 سفن عملت على تهريب ونقل المصادر الحيوية لميناء رأس عيسى الخاضع للميليشيا الحوثية"}
chk("the Houthi-media attack report and the Coalition statement on the same port 18 min apart are one incident", F.same_incident(_h, _c))
_e = {"h": dict(_h), "c": dict(_c)}; F.consolidate(_e, {})
chk("the merged event carries the Coalition's own account (air strike)", len(_e) == 1 and list(_e.values())[0]["type"] == "air" and list(_e.values())[0]["title"].startswith("التحالف"))
chk("'the army publishes footage of the battles on the Saber front' is footage, not a new incident", F.kind("الجيش اليمني ينشر مشاهد مصورة توثق جانبا من المعارك الدائرة في جبهة جبل صبر بمحافظة تعز، وسط استمرار المواجهات في المنطقة.") is None)
chk("fighting 'on the fronts of Jawf, Marib, Saada, Lahj and Abyan' is a country-wide roundup", F.kind("القوات اليمنية الحكومية تخوض مواجهات مستمرة على جبهات الجوف ومأرب وصعدة ولحج وأبين.") is None)
chk("the Marib-Jawf fronts (two governorates) stay an incident", F.kind("القوات الحكومية: غارات على مواقع الحوثيين في جبهات محافظتي مأرب والجوف") == "air")
chk("'محاور' (front axes) is never indexed as a village", F.norm("محاور") in F.STOP and F.GI_VER >= 2)
chk("a spokesman's policy statement ('عمليات الجيش تقتصر على استهداف الوسائل القتالية… في مدينة تعز') is not an incident", F.kind("قال الناطق الرسمي باسم القوات المسلحة اليمنية العقيد الركن ماجد النزيلي إن عمليات الجيش تقتصر على استهداف الوسائل القتالية أو اللوجستية التي قال إنها تمول حرب الحوثيين على اليمنيين، لا سيما في مدينة تعز، حيث اتهمهم بقتل المدنيين ومحاصرتهم.") is None)
chk("a denial ('لا صحة لما تروجه الميليشيا') is not an incident", F.kind("القوات المسلحة اليمنية: لا صحة لما تروجه ميليشيا الحوثي بشأن استهداف منشآت مدنية") is None)
chk("a repelled attack reported by the forces stays a clash", F.kind("القوات الحكومية: صد هجوم حوثي على مواقع الجيش في جبهة الكدحة") == "clash")
chk("a government comment ('واشنطن: مقتل … في تعز يكشف همجية الحوثيين') is a statement, not an incident", F.kind("واشنطن: مقتل خوزران الجرادي في تعز يكشف همجية الحوثيين") is None)
chk("...while a killing by Houthi shelling stays a clash", F.kind("مقتل مدني بقصف حوثي في تعز") == "clash")
chk("a casualty tally of the fronts ('178 قتيلا وجريحا في صفوف ميليشيا الحوثي بمواجهات تعز') is a tally, not a new marker", F.kind("178 قتيلا وجريحا في صفوف ميليشيا الحوثي بمواجهات تعز") is None)
chk("...while a strike that kills 25 is still an incident", F.kind("غارة على سوق في صعدة تقتل 25 مدنيا") is not None)
chk("'الجيش اليمني يعلن 1061 استهدافا' is a tally, not a marker", F.kind("معارك تعز تحتدم.. الجيش اليمني يعلن 1061 استهدافا") is None)
chk("a UN statistics report ('تعز تستحوذ على 60% من حالات النزوح') is not an incident", F.kind("مفوضية الأمم المتحدة للاجئين: تعز تستحوذ على 60% من حالات النزوح الجديدة تليها لحج بنسبة 28% والحديدة 11%") is None)
chk("'71 غارة في تعز.. الجيش يكثف ضرباته' is a tally of strikes, not one strike on the city", F.kind("71 غارة في تعز.. الجيش اليمني يكثف ضرباته ضد الحوثيين") is None)
chk("...while 'غارة في تعز تقتل 25' is still an incident", F.kind("غارة في تعز تقتل 25 من عناصر الحوثي") is not None)
chk("'مسيرتان استهدفتا تحصينات للحوثيين في معسكر الحفا' (dual) is a drone strike", F.kind("مصادر من صنعاء: مسيرتان استهدفتا تحصينات للحوثيين في معسكر الحفا") == "drone")
chk("a roundup ('… وغارات جوية تستهدف صنعاء وعددا من المحافظات اليمنية') is not one strike on Sanaa", F.kind("مواجهات متواصلة بين القوات الحكومية اليمنية والحوثيين، وغارات جوية تستهدف صنعاء وعددا من المحافظات اليمنية.") is None)
chk("'انفجار بمحيط مبنى الاتصالات المركزي في مديرية الثورة بصنعاء' (no cause named) is an explosion, not a clash", F.kind("مصادر: انفجار بمحيط مبنى الاتصالات المركزي في مديرية الثورة بصنعاء") == "boom")
chk("...while 'انفجار عبوة ناسفة…' keeps its own kind", F.kind("انفجار عبوة ناسفة بدورية عسكرية في أبين") != "boom")
chk("a UN agency's warning ('أوتشا: 900 ألف شخص في تعز مهددون بنقص حاد في مياه الشرب ما لم…') is not a humanitarian event", F.kind("مكتب الأمم المتحدة للشؤون الإنسانية: نحو 900 ألف شخص في تعز مهددون بنقص حاد في مياه الشرب ما لم تصلهم إمدادات") is None and F.kind("مكتب الأمم المتحدة للشؤون الإنسانية: نحذر من انتشار الأمراض في تعز بفعل تراكم النفايات وتعطل الخدمات الصحية") is None)
chk("'دعت وزيرة الخارجية… المجتمع الدولي إلى… وقف استهداف المدنيين… في تعز' is an appeal, not a clash", F.kind("دعت وزيرة الخارجية اليمنية أفراح الزوبة، الجمعة، المجتمع الدولي إلى ممارسة ضغوط فعالة ومنسقة على الحوثيين لوقف استهداف المدنيين وفتح الطرق وإنهاء الحصار المفروض على مدينة تعز منذ أكثر من 11 عاما.") != "clash")
_old = {"36012b0603": {"id": "36012b0603", "t": "2026-12-23T11:15:44Z"}}
_c = {"k": "air", "t": "2026-12-25T20:15:20Z", "h": "وسائل إعلام تابعة لجماعة أنصار الله الحوثيين: غارات على العاصمة صنعاء"}
_id = F.event_id(_c, "صنعاء", _old)
chk("a new raid on Sanaa whose headline shares 50 letters with a raid 2 days earlier gets its own id (25 Dec)", _id not in (None, "36012b0603"))
_old[_id] = {"id": _id, "t": _c["t"]}
chk("...and is not added twice on the next run", F.event_id(_c, "صنعاء", _old) is None)
chk("...nor once the old raid ages out", F.event_id(_c, "صنعاء", {_id: _old[_id]}) is None)
chk("the same report seen again within hours stays one event", F.event_id(dict(_c, t="2026-12-23T12:00:00Z"), "صنعاء", {"36012b0603": {"id": "36012b0603", "t": "2026-12-23T11:15:44Z"}}) is None)
chk("'الضربات الجوية تدمر 3 مخازن أسلحة…' (definite form) is an air strike", F.kind("مراسل الحدث: الضربات الجوية تدمر 3 مخازن أسلحة لميليشيات الحوثي في معسكر صبير") == "air")
chk("'عدة ضربات تستهدف معسكرات حوثية…' is an air strike, a figurative 'ضربات موجعة للاقتصاد' is not", F.kind("مراسل الحدث: عدة ضربات تستهدف معسكرات حوثية في محيط مدينة عمران شمال اليمن") == "air" and F.kind("الرئيس: ضربات موجعة للاقتصاد") is None)
chk("'قائد محور تعز: قواتنا تخوض المعارك… في مختلف الجبهات' names no front; 'في مختلف جبهات تعز' / 'كافة الجبهات بمأرب' do", F.kind("قائد محور تعز: قواتنا تخوض المعارك ضد ميليشيات الحوثي في مختلف الجبهات") is None and F.kind("اشتباكات عنيفة في مختلف جبهات تعز") == "clash" and F.kind("مواجهات في كافة الجبهات بمأرب") == "clash")
chk("'استهداف مقر قيادة للميليشيا الحوثية في مبنى القصر الجمهوري بصنعاء' is a deep strike (air), fronts of Sanaa governorate stay clashes (26 Dec)", F.kind("مصادر من صنعاء: استهداف مقر قيادة للميليشيا الحوثية في مبنى القصر الجمهوري بصنعاء") == "air" and F.kind("القوات الحكومية: استهداف مواقع الحوثي في نهم بمحافظة صنعاء") == "clash")
chk("'من صنعاء إلى لحج وتعز.. مواجهات مشتعلة ضد ميليشيا الحوثي' is a roundup, not a Sanaa clash (27 Dec)", F.kind("من صنعاء إلى لحج وتعز.. مواجهات مشتعلة ضد ميليشيا الحوثي") is None and F.kind("مواجهات مشتعلة ضد ميليشيا الحوثي في تعز") == "clash")
chk("'41 صاروخا باليستيا تجاه تعز في 24 ساعة' / '14 صاروخا… خلال الساعات الـ24' are tallies; one missile on a market is an incident (27 Dec)", F.kind("القوات المسلحة اليمنية: رصدنا إطلاق ميليشيا الحوثي 41 صاروخا باليستيا تجاه تعز في 24 ساعة") is None and F.kind("أعلنت القوات المسلحة اليمنية، الأحد، أنها رصدت إطلاق الحوثيين 14 صاروخا باليستيا وعددا من المسيرات الانتحارية باتجاه مدينة تعز، خلال الساعات ال24 الماضية") is None and F.kind("القوات المسلحة اليمنية: سقوط صاروخ باليستي أطلقته ميليشيا الحوثي في سوق مفرق شرعب بتعز") is not None)
chk("a report merged into an event that later left the map is released (Shar'ab market missile merged into the removed 41-missile tally, 27 Dec); merges into live events and chains stay", F.release_merged({"mkt": "tally", "a": "b", "c": "a"}, {"b": {}}) == {"a": "b", "c": "a"})
A = "القوات المسلحة اليمنية: ميليشيا الحوثي أطلقت عددا من المسيرات الانتحارية تجاه تعز"; B = "القوات المسلحة اليمنية: سقوط صاروخ باليستي أطلقته ميليشيا الحوثي في سوق مفرق شرعب بتعز"
_e = lambda t, ti: {"type": "drone", "place": "محيط مدينة تعز", "lat": 13.5789, "lon": 44.0178, "prec": 2, "t": t, "title": ti}
chk("a missile-only report and a drone-only report in the same minute are two attacks (Shar'ab market missile vs drones toward Taiz, 27 Dec); 'صاروخ ومسيرات' vs 'صواريخ' may still be one", F.weapons_differ(A, B) and not F.same_incident(_e("2026-12-27T16:36:01Z", A), _e("2026-12-27T16:36:18Z", B)) and not F.weapons_differ("هجوم بصاروخ ومسيرات على مأرب", "صواريخ على مأرب"))
chk("'14 صاروخا باليستيا وعددا من المسيرات نحو مدينة تعز' is the day tally restated; '5 صواريخ تستهدف مواقع للحوثيين في الجبهة الشرقية لتعز' is ground fire on Houthi positions (clash); a Houthi missile on Marib stays drone (27 Dec)", F.kind("الجيش اليمني: الحوثيون أطلقوا 14 صاروخا باليستيا وعددا من المسيرات الانتحارية نحو مدينة تعز.") is None and F.kind("مراسل الحدث: 5 صواريخ تستهدف مواقع للحوثيين في الجبهة الشرقية لتعز") == "clash" and F.kind("الحوثيون أطلقوا صاروخين باليستيين نحو مأرب") == "drone" and F.kind("ميليشيا الحوثي تستهدف مأرب بصاروخين باليستيين") == "drone" and F.kind("التحالف: ضربات بصواريخ دقيقة تستهدف مواقع الحوثي في صعدة") != "clash")
chk("'مقتل 5 مدنيين جراء قصف حوثي عشوائي خلال 24 ساعة' is a day casualty tally; 'إصابة 8 مدنيين بقصف حوثي في تعز' stays an incident (27 Dec)", F.kind("مكتب شؤون الحصار في تعز: مقتل 5 مدنيين جراء قصف حوثي عشوائي خلال 24 ساعة") is None and F.kind("إصابة 8 مدنيين بينهم 4 أطفال بقصف وقنص حوثي في تعز") == "clash")
chk("'التحالف: مزاعم الحوثيين بشأن استهداف القصر الجمهوري مضللة' is a rebuttal, not a strike; a real palace strike stays air (27 Dec)", F.kind("التحالف: مزاعم الحوثيين بشأن استهداف القصر الجمهوري مضللة") is None and F.kind('التحالف: مزاعم الحوثيين بشأن استهداف القصر الجمهوري بصنعاء "مضللة"') is None and F.kind("مصادر من صنعاء: استهداف مقر قيادة للميليشيا الحوثية في مبنى القصر الجمهوري بصنعاء") == "air")
chk("'ما لا يقل عن 260 من عناصر الحوثيين لقوا حتفهم وأصيب أكثر من 400' is a period tally; 'مقتل 3 من عناصر الحوثي في مواجهات بتعز' stays an incident (29 Dec)", F.kind("أعلن المركز الإعلامي لقيادة محور تعز العسكري التابع للجيش اليمني اليوم الثلاثاء أن ما لا يقل عن 260 من عناصر الحوثيين لقوا حتفهم وأصيب أكثر من 400 آخرين") is None and F.kind("مقتل 3 من عناصر الحوثي في مواجهات بتعز") is not None)
chk("'القوات الحكومية تسيطر على مواقع بمديرية ماوية شرق تعز' / 'تقدم القوات الحكومية في عدد من المواقع بمنطقة الصوالحة' are field advances (clash); a takeover named as background stays out of the kind (29 Dec)", F.kind("مصادر عسكرية يمنية: القوات الحكومية تسيطر على مواقع بمديرية ماوية شرق تعز") == "clash" and F.kind("تقدم القوات الحكومية في عدد من المواقع بمنطقة الصوالحة في مديرية المقاطرة") == "clash" and F.kind("محافظ تعز يزور مديرية ماوية") != "clash")
chk("a map answer 'جامعة الحكمة - فرع الحوبان' is not 'جامعة تعز فرع الحوبان'; 'مستشفى الثورة العام' still matches 'مستشفى الثورة' (29 Dec)", not F.name_ok("جامعة الحكمة - فرع الحوبان", "جامعة تعز فرع منطقة") and F.name_ok("مستشفى الثورة العام", "مستشفى الثورة") and F.name_ok("جامعة تعز", "جامعة تعز فرع"))
chk("the OSM POI 'جامعة الحكمة - فرع الحوبان' is not 'جامعة تعز فرع منطقة الحوبان' (29 Dec)", F.inst_conflict("جامعة الحكمة - فرع الحوبان", "غارة جوية تستهدف جامعة تعز فرع منطقة الحوبان") and not F.inst_conflict("جامعة تعز", "غارة تستهدف جامعة تعز"))
chk("'جامعة تعز فرع منطقة الحوبان' is not the main campus 'جامعة تعز' in the city; a POI that names the branch matches (29 Dec)", F.inst_conflict("جامعة تعز", "غارة جوية تستهدف جامعة تعز فرع منطقة الحوبان") and not F.inst_conflict("جامعة تعز فرع الحوبان", "غارة جوية تستهدف جامعة تعز فرع منطقة الحوبان"))
_m1 = {"type": "drone", "t": "2026-12-30T12:51:02Z", "place": "محيط مدينة تعز", "lat": 13.5789, "lon": 44.0178, "prec": 2, "title": "مراسل الحدث: ميليشيا الحوثي تستهدف حي أم القرى وسط تعز بصاروخ باليستي"}
_m2 = {"type": "drone", "t": "2026-12-30T13:55:21Z", "place": "تعز", "lat": 13.5624, "lon": 44.047, "prec": 1, "title": "محافظة تعز: إصابة 10 مدنيين بينهم 5 أطفال في قصف مليشيا الحوثي حي أم القرى بصاروخ باليستي"}
chk("the same named neighbourhood ('حي أم القرى') hit by a ballistic missile, reported again with casualties an hour later, is one incident (30 Dec)", F.same_incident(_m1, _m2))
chk("two different named neighbourhoods stay separate (30 Dec)", not F.same_incident(_m1, dict(_m2, title="محافظة تعز: إصابة مدنيين في قصف مليشيا الحوثي حي الجمهوري بصاروخ باليستي")))
chk("'إصابة 10 مدنيين… جراء القصف الحوثي على حي أم القرى' (worded as shelling) is the same missile on 'حي أم القرى' (30 Dec)", F.same_incident(_m1, dict(_m2, type="clash", t="2026-12-30T14:12:38Z", title="محافظة تعز: إصابة 10 مدنيين بينهم 5 أطفال جراء القصف الحوثي على حي أم القرى")))
chk("'هجوم إرهابي حوثي بصاروخين باليستيين على مدينة تعز' and 'إصابة أكثر من 40 مدنيا في قصف حوثي بصاروخ باليستي على حي سكني' hours later are the same strike (30 Dec)", F.same_incident(_m1, dict(_m1, t="2026-12-30T15:28:02Z", place="مدينة تعز", title="القوات المسلحة اليمنية: هجوم إرهابي حوثي بصاروخين باليستيين على مدينة تعز")) and F.same_incident(_m1, dict(_m1, t="2026-12-30T15:49:12Z", title="تعز.. إصابة أكثر من 40 مدنيا في قصف حوثي بصاروخ باليستي على حي سكني")))
chk("two raw ballistic hit reports on one city hours apart stay separate; a ballistic toll in another city too (30 Dec)", not F.same_incident(_m1, dict(_m1, t="2026-12-30T15:30:00Z", title="مراسل الحدث: صاروخ باليستي حوثي يسقط على حي الروضة في تعز")) and not F.same_incident(_m1, dict(_m1, t="2026-12-30T14:30:00Z", lat=14.8, lon=42.95, title="إصابة مدنيين بصاروخ باليستي في الحديدة")))
chk("'ارتفاع عدد ضحايا القصف الحوثي على حي \"أم القرى\" في تعز إلى 50' four hours later is the same strike (30 Dec)", F.same_incident(_m1, dict(_m1, type="clash", t="2026-12-30T17:06:20Z", title='مراسل الحدث: ارتفاع عدد ضحايا القصف الحوثي على حي "أم القرى" في تعز إلى 50 بين قتيل وجريح')))
_d1 = {"type": "air", "t": "2026-12-30T16:13:57Z", "place": "مأرب", "lat": 15.248, "lon": 45.187, "prec": 1, "approx": 30, "title": "أعلنت القوات المسلحة اليمنية، الأربعاء، أن سلاح الطيران المسير التابع للمنطقة العسكرية السابعة استهدف آليات وعناصر للحوثيين في الجبهات الشمالية بمحافظة مأرب."}
_d2 = {"type": "drone", "t": "2026-12-30T17:21:35Z", "place": "مأرب", "lat": 15.728, "lon": 44.917, "prec": 1, "approx": 30, "title": "القوات الحكومية اليمنية: نفذنا في الجبهة الشمالية لمأرب ضربات عبر المسيرات وأعطبنا آليات للحوثيين"}
chk("two army statements on drone strikes in the northern front of Marib an hour apart are one operation; the southern front shelled stays separate (30 Dec)", F.same_incident(_d1, _d2) and not F.same_incident(_d1, dict(_d2, title="القوات الحكومية اليمنية: نفذنا في الجبهة الجنوبية لمأرب ضربات عبر المسيرات")))
chk("'أعداد النازحين تزداد بشكل كبير جراء الحصار والقصف الحوثي' / 'القصف الحوثي تسبب في موجة نزوح' are humanitarian statements, not incidents (30 Dec)", F.kind("مكتب شؤون الحصار في تعز للحدث: أعداد النازحين تزداد بشكل كبير جراء الحصار والقصف الحوثي") is None and F.kind("وزارة حقوق الإنسان اليمنية للحدث: القصف الحوثي تسبب في موجة نزوح كبيرة في تعز") is None and F.kind("مراسل الحدث: ميليشيا الحوثي تستهدف حي أم القرى وسط تعز بصاروخ باليستي") is not None)
chk("'القوات الحكومية تسيطر على معسكر حوثي شرق تعز' is a ground clash (31 Dec)", F.kind("مصادر عسكرية يمنية: القوات الحكومية تسيطر على معسكر حوثي شرق تعز") == "clash")
chk("'استمرار المواجهات في تعز.. ومشاهد لألغام حوثية بالبحر الأحمر' is a bulletin title, not a mine incident in Taiz (31 Dec)", F.kind("استمرار المواجهات في تعز.. ومشاهد لألغام حوثية بالبحر الأحمر") is None and F.kind("مراسل الحدث: معارك عنيفة تدور في قرى \"حدنان ومشرعة\" بتعز") == "clash")
chk("'محافظ تعز: ميليشيا الحوثي انتقلت إلى مرحلة جديدة من الحصار والاستهدافات' is an assessment, not an incident (31 Dec)", F.kind("محافظ تعز: ميليشيا الحوثي انتقلت إلى مرحلة جديدة من الحصار والاستهدافات") is None)
chk("'16 طفلا و 8 نساء ضمن ضحايا القصف الحوثي على حي \"أم القرى\" بالأمس' is yesterday's toll, not a new incident (31 Dec)", F.kind('محافظ تعز: 16 طفلا و 8 نساء ضمن ضحايا القصف الحوثي على حي "أم القرى" بالأمس') is None and F.kind("مراسل الحدث: ميليشيا الحوثي تستهدف حي أم القرى وسط تعز بصاروخ باليستي") is not None)
chk("'دوي انفجارين في صنعاء' is explosions heard (boom), not a clash (31 Dec)", F.kind("مراسل الجزيرة: دوي انفجارين في صنعاء") == "boom")
_q1 = {"type": "clash", "t": "2027-01-01T10:50:00Z", "place": "محيط مدينة تعز", "lat": 13.5789, "lon": 44.0178, "prec": 2, "approx": 20, "title": "مكتب شؤون الحصار في تعز: عشرات الضحايا إثر قصف مليشيا الحوثي جامع عقبة بن نافع في المدينة أثناء صلاة الجمعة"}
chk("'جامع عقبة بن نافع' / 'مسجد عقبة بن نافع في حي الجحملية' / '3 مقذوفات… باتجاه مسجد عقبة بن نافع' are one strike; another mosque stays apart (1 Jan)", F.same_incident(_q1, dict(_q1, t="2027-01-01T12:03:02Z", place="تعز", lat=13.413, lon=44.066, prec=1, approx=12, title="مراسل الحدث: جرحى في قصف ميليشيا الحوثي مسجد عقبة بن نافع في حي الجحملية شرقي تعز")) and F.same_incident(_q1, dict(_q1, type="drone", t="2027-01-01T12:04:02Z", title="مراسل الحدث: ميليشيا الحوثي أطلقت 3 مقذوفات على الأقل باتجاه مسجد عقبة بن نافع ومحيطه بتعز")) and not F.same_incident(_q1, dict(_q1, t="2027-01-01T12:03:19Z", title="مراسل الحدث: ميليشيات الحوثي قصفت أيضا مسجد التقوى في منطقة المليحا غربي تعز")))
chk("'ميليشيا الحوثي استهدفت مصلين في تعز وتسببت في سقوط عشرات الضحايا' is the mosque strike 'أثناء صلاة الجمعة' (1 Jan)", F.same_incident(_q1, dict(_q1, t="2027-01-01T13:15:18Z", title="القوات المسلحة اليمنية: ميليشيا الحوثي استهدفت مصلين في تعز وتسببت في سقوط عشرات الضحايا")))
chk("'محافظ تعز: المحافظة تعرضت خلال ديسمبر لتصعيد… إغلاق منفذ الضباب' is a month's review, not a clash; a live shelling stays (1 Jan)", F.kind("محافظ تعز نبيل شمسان: المحافظة تعرضت خلال ديسمبر لتصعيد بالغ الخطورة، تمثل في إغلاق الحوثيين منفذ الضباب بالكامل، وتكثيف الهجمات على الأحياء السكنية") is None and F.kind("مراسل الحدث: سقوط 3 قذائف أطلقتها ميليشيات الحوثي على المدنيين في مدينة تعز") is not None)
chk("'غارات في مناطق متفرقة بمدينة تعز ومحيطها' is a strike in one city; 'غارات على صنعاء ومناطق متفرقة' stays a roundup (1 Jan)", F.kind("القوات الحكومية اليمنية: استهداف مواقع وآليات حوثية بغارات في مناطق متفرقة بمدينة تعز ومحيطها") == "air" and F.kind("غارات جوية تستهدف صنعاء ومناطق متفرقة") is None)
chk("'التحالف: تدمير زورق مفخخ للميليشيا الحوثية… بجنوب البحر الأحمر' is a sea incident (1 Jan)", F.kind("التحالف: تدمير زورق مفخخ للميليشيا الحوثية وإحباط عمل إرهابي وشيك بجنوب البحر الأحمر") == "sea")
_rp = {"type": "clash", "t": "2027-01-01T16:17:00Z", "lat": 13.5615, "lon": 44.0296, "place": "حي ثعبات · تعز", "approx": 3, "title": "القوات الحكومية اليمنية: صددنا هجوما لجماعة الحوثي في الجبهة الشرقية لتعز بعد مواجهات استمرت ساعات في حي ثعبات"}
chk("'صددنا هجوما… في الجبهة الشرقية لتعز… ثعبات' and 'صد هجوم… في الجبهة الشرقية لمدينة تعز' 2.5 h later are one repulse; another front stays apart (2 Jan 2027)", F.same_incident(_rp, dict(_rp, t="2027-01-01T18:47:00Z", lat=13.5789, lon=44.0678, place="مدينة تعز", approx=8, title="القوات الحكومية اليمنية: صد هجوم شنته مليشيا الحوثي في الجبهة الشرقية لمدينة تعز")) and not F.same_incident(_rp, dict(_rp, t="2027-01-01T18:47:00Z", lat=13.5789, lon=44.0678, place="مدينة تعز", approx=8, title="القوات الحكومية اليمنية: صد هجوم حوثي في الجبهة الغربية لمدينة تعز")))
print("ok", ok, "fail", bad); sys.exit(1 if bad else 0)
