#!/usr/bin/env python3
"""The outlet filters of the Iran and Iraq rooms never drop a report for an everyday word (2 Jan 2027: «العالم» meant the channel, and every report with «the world» was lost)."""
import os, subprocess, sys
R = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'); bad = []
OK = ["ترمب: إيران تصعد هجماتها على الملاحة والتجارة العالمية", "الطائرات المسيرة تستهدف أربيل", "رئيس الأركان الإسرائيلي: أي عدو يحاول اختبارنا سيواجه قوة جيشنا", "حشود في الميادين وسط طهران", "قصف في الاتجاه الشمالي لبغداد", "منظمة الصحة العالمية تحذر"]
NO = ["قناة العالم: انفجارات في طهران", "قناة المسيرة تعلن استهداف سفينة", "المنار: استهداف موقع"]
for c, m in (("iran", "ir_common"), ("iraq", "iq_common")):
    o = subprocess.run([sys.executable, "-B", "-c", "import sys,json;sys.path[:0]=%r;import %s as C;print(json.dumps([bool(C.banned(x)) for x in json.load(sys.stdin)]))" % ([os.path.join(R, "countries", c, "scripts"), os.path.join(R, "scripts")], m)], input=__import__("json").dumps(OK + NO), capture_output=True, text=True)
    r = __import__("json").loads(o.stdout.strip().splitlines()[-1]); bad += [c + " dropped: " + h for h, b in zip(OK, r) if b] + [c + " let through: " + h for h, b in zip(NO, r[len(OK):]) if not b]
print('FAIL ' + ' | '.join(bad) if bad else 'ok'); sys.exit(1 if bad else 0)
