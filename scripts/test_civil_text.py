import sys, os
sys.path.insert(0, os.path.dirname(__file__))
import fetch_civil as f
ok = 0
def eq(a, b):
    global ok
    assert a == b, (a, b); ok += 1
eq(f.short_text("warn", ["جازان"], "x"), "الدفاع المدني السعودي: إنذار مبكر في منطقة جازان")
eq(f.short_text("clear", ["جازان", "نجران"], "x"), "الدفاع المدني السعودي: زال الخطر في مناطق جازان ونجران")
eq(f.short_text("clear", [], "x"), "الدفاع المدني السعودي: زال الخطر")
t = f.short_text("warn", ["جازان"], "تجنب التجمهر والتصوير 998")
assert "تصوير" not in t and "998" not in t; ok += 1
print("test_civil_text: %d ok" % ok)
