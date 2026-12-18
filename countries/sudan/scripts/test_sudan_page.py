#!/usr/bin/env python3
"""The generated Sudan page: own room key, the two sides named as the owner set (army / RSF militia), control zones on,
no Houthi / Yemen labels, no militia flag, Show 2 off, no demo values on the live page, the platform's pixel flag."""
import os, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", ".."))
s = open(os.path.join(ROOT, "countries/sudan/index.html"), encoding="utf-8").read()
bad = []
def chk(n, c):
    if not c: bad.append(n)
chk("title", "<title>خرائط رقبان | السودان" in s)
chk("own room key", '(yemen|lebanon|iran|sudan)' in s and '||"sudan"' in s)
chk("show2 off", "/lebanon|iran|sudan/i.test(location.pathname))return false" in s)
chk("sides", 'hou:{n:"ميليشيا الدعم السريع"' in s and 'gov:{n:"الجيش السوداني"' in s)
chk("zones on", "zones:true" in s and "السيطرة الميدانية" in s)
chk("no houthi wording", "الحوثي" not in s and "الحكومة الشرعية" not in s)
chk("no militia flag", "HBD=''" in s)
chk("pixel flag", "علم السودان" in s and "const FLG=PXF(" in s)
chk("no demo satellites live", "function seedDemo(){if(EMBED)return;" in s)
chk("no sample headlines live", "if(EMBED)NEWS=[];" in s)
chk("state count", s.count('"n":"') >= 17)
if bad: print("FAIL", bad); sys.exit(1)
print("ok")
