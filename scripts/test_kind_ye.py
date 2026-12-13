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
print("ok", ok, "fail", bad); sys.exit(1 if bad else 0)
