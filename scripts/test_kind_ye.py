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
def _pos(t):
    r = F.resolve(t, F.kind(t)); return r[0] if r and r[0] else None
_c = _pos("نخوض مواجهات عنيفة مع الحوثيين على جبهات عدة غرب مدينة تعز")
chk("west of Taiz CITY stays a few km from the city, not the governorate's west", bool(_c) and _c[0] == "مدينة تعز" and abs(_c[2] - 43.968) < .01 and abs(_c[1] - 13.579) < .01 and F.uncertainty("", _c) == 8)
_c = _pos("قصف حوثي على أحياء سكنية في مدينة تعز")
chk("an attack in Taiz city sits on the city with a small ring", bool(_c) and _c[0] == "مدينة تعز" and F.uncertainty("", _c) == 4)
_c = _pos("غارات جوية غربي تعز")
chk("west of Taiz (no 'city') is still the governorate's west", bool(_c) and _c[0] == "تعز" and _c[2] < 43.7)
print("ok", ok, "fail", bad); sys.exit(1 if bad else 0)
