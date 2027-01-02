#!/usr/bin/env python3
"""The generated occupied-Palestine page: own room key, the occupation army deployment in Gaza named as the owner set,
no Houthi / Yemen labels, no militia flag, Show 2 off, no demo values on the live page, the platform's pixel flag."""
import os, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", ".."))
s = open(os.path.join(ROOT, "countries/palestine/index.html"), encoding="utf-8").read()
bad = []
def chk(n, c):
    if not c: bad.append(n)
chk("title", "<title>خرائط رقبان | الاحتلال الإسرائيلي" in s)
chk("own room key", '(yemen|lebanon|iran|sudan|palestine)' in s and '||"palestine"' in s)
chk("show2 off", "/lebanon|iran|sudan|palestine/i.test(location.pathname))return false" in s)
chk("sides", 'hou:{n:"الاحتلال",c:"#7dd3fc"}' in s and 'gov:{n:"فلسطين (الضفة الغربية وقطاع غزة)",c:"#22c55e"}' in s)   # owner 22 Dec: Palestine green, the occupier light blue
chk("zones on", "zones:true" in s and "السيطرة الميدانية" in s)
chk("no houthi wording", "الحوثي" not in s and "الحكومة الشرعية" not in s)
chk("no militia flag", "HBD=PXF((x,y)=>{if(x==0" not in s)
chk("each flag beside its own name (2 Jan 2027: the occupation's flag had been put beside «فلسطين»)", "const FLG=PXF((x,y)=>x<=[0,1,3,3,1,0][y]" in s and "'علم فلسطين')" in s.split("const FLG=")[1][:160] and "علم الاحتلال الإسرائيلي" in s.split("HBD=PXF")[1][:200])
chk("pixel flag (owner, 2 Jan: the occupation flag in the header)", "علم الاحتلال الإسرائيلي" in s and "const FLG=PXF(" in s)
chk("no demo satellites live", "function seedDemo(){if(EMBED)return;" in s)
chk("no sample headlines live", "if(EMBED)NEWS=[];" in s)
chk("state count", s.count('"n":"') >= 8)
if bad: print("FAIL", bad); sys.exit(1)
print("ok")
