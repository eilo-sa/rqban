#!/usr/bin/env python3
"""Owner, 2 Jan 2027: a report of an approved channel is published whoever it quotes («نقل الخبر لا يعني حذفه»). Every room: no agency, party or everyday word drops it.
The agencies themselves are never sources: that is held by channel (scripts/test_approved_sources.py)."""
import json, os, subprocess, sys
R = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'); bad = []
H = ["وكالة تسنيم: دوي انفجارات في شيراز", "وكالة فارس: سماع دوي انفجارات في مدينة مشهد الإيرانية", "قناة العالم: انفجارات في طهران", "إرنا: إغلاق المجال الجوي", "قناة المسيرة: غارات على صنعاء",
     "المنار: غارة على النبطية", "الميادين: استهداف موقع", "صابرين نيوز: قصف في أربيل", "جماعة أنصار الله الحوثيين تستهدف تعز", "المتحدث باسم الدعم السريع: سيطرنا على موقع",
     "ترمب: إيران تصعد هجماتها على التجارة العالمية", "الطائرات المسيرة تستهدف أربيل"]
for c, m in (("iran", "ir"), ("iraq", "iq"), ("lebanon", "lb"), ("palestine", "ps"), ("sudan", "sd"), ("yemen", "")):
    code = "import sys,json;sys.path[:0]=%r;" % [os.path.join(R, "countries", c, "scripts"), os.path.join(R, "scripts")] + ("from %s_common import banned as b;" % m if m else "import fetch_ticker as T;b=lambda t:T.BAN.search(t) or T.owner_rejects(t);") + "print(json.dumps([bool(b(x)) for x in json.load(sys.stdin)]))"
    o = subprocess.run([sys.executable, "-B", "-c", code], input=json.dumps(H), capture_output=True, text=True)
    try: bad += [c + " dropped: " + h for h, x in zip(H, json.loads(o.stdout.strip().splitlines()[-1])) if x]
    except Exception: bad.append(c + ": " + o.stderr[-200:])
print('FAIL ' + ' | '.join(bad) if bad else 'ok'); sys.exit(1 if bad else 0)
