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
if bad: print("FAIL", bad); sys.exit(1)
print("ok")
