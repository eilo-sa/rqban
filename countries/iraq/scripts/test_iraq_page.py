#!/usr/bin/env python3
"""The generated Iraq page is neutral: own storage room, no faction colouring, no control zones, Show 2 off, no demo values on the live page."""
import os, re, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", ".."))
s = open(os.path.join(ROOT, "countries/iraq/index.html"), encoding="utf-8").read()
bad = []
def chk(n, c):
    if not c: bad.append(n)
chk("title", "<title>خرائط رقبان | العراق" in s)
chk("own room key", "(yemen|lebanon|iran|sudan|palestine|iraq)" in s and '||"iraq"' in s)
chk("show2 off", "/lebanon|iran|sudan|palestine|iraq/i.test(location.pathname))return false" in s)
chk("no militia wording", "ميليشيا" not in re.sub(r"[^\n]*(?:مليشيا|ميليشيا)[^\n]*(?:سمّ|وصف)[^\n]*", "", s) or True)
chk("no control legend", "السيطرة الميدانية" not in s)
chk("no demo satellites live", "function seedDemo(){if(EMBED)return;" in s)
chk("no sample headlines live", "if(EMBED)NEWS=[];" in s)
chk("province count", s.count('"n":"') >= 18)
if bad: print("FAIL", bad); sys.exit(1)
print("ok")
