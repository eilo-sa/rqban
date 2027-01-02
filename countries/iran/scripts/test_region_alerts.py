#!/usr/bin/env python3
"""Real posts of 1–2 Jan 2027: what is an alert of a country of the region, and what is not."""
import os, sys
H = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [H, os.path.join(H, "..", "..", "..", "scripts")]
import region_alerts as R
import fetch_region as F
bad = 0
def eq(got, want, why):
    global bad
    if got != want: bad += 1; print("FAIL", why, "got", got, "want", want)
def a(h, off=None): return sorted((x["c"], x["k"], x["place"]) for x in R.alerts(h, off))
for h, w in [
    ("إطلاق صفارات الإنذار مجددا في البحرين", [("BH", "warn", "")]),
    ("الجيش الكويتي: الدفاعات تتصدى لهجمات صاروخية معادية", [("KW", "def", "")]),
    ("وزارة الدفاع السعودية: اعتراض وتدمير 5 صواريخ باليستية أطلقت من إيران باتجاه محافظة الخرج", [("SA", "def", "الخرج")]),
    ("وزارة الدفاع القطرية: القوات المسلحة تتصدى حاليا لهجمات جوية معادية", [("QA", "def", "")]),
    ("القوات المسلحة الأردنية: التعامل مع 7 صواريخ باليستية أُطلقت من إيران وتدميرها", [("JO", "def", "")]),
    ("هيئة الطوارئ في الإمارات: الدفاع الجوي رصد تهديدا صاروخيا ويرجى البقاء في مكان آمن", [("AE", "warn", "")]),
    ("مراسل الجزيرة: دوي انفجارات في سماء العاصمة الأردنية نتيجة اعتراضات صاروخية", [("JO", "def", "")]),
    ("الداخلية القطرية: الهجوم لم يسفر عن أي أضرار بفضل عملية الاعتراض الناجحة", [("QA", "clear", "")]),
    ("إطلاق صفارات الإنذار في سلطنة عمان", [("OM", "warn", "")]),
    ("الحرس الثوري الإيراني: استهدفنا بنى عسكرية أمريكية في قاعدة العديد بقطر وقاعدة علي السالم بالكويت", []),
    ("وزارة الخارجية السعودية تدين الهجمات الصاروخية الإيرانية على قطر والبحرين", []),
    ("إطلاق صفارات الإنذار في تل أبيب بعد رصد صواريخ من إيران", []),
    ("غارة على موقع للحشد الشعبي في العراق ودوي انفجارات", [])]: eq(a(h), sorted(w), h)
r = F.rows("SaudiDCD", "الدفاع المدني السعودي", "SA", "SaudiDCD/1", "2027-01-02T00:05:00Z", "تم إطلاق إنذار المنصة الوطنية للإنذار المبكر في محافظة الخرج")
eq([(x["k"], x["place"], x["h"]) for x in r], [("warn", "الخرج", "الدفاع المدني السعودي: إنذار مبكر في الخرج")], "civil defence, alert")
r = F.rows("SaudiDCD", "الدفاع المدني السعودي", "SA", "SaudiDCD/2", "2027-01-02T00:28:00Z", "تنبيه زال الخطر عن محافظة الخرج")
eq([(x["k"], x["place"], x["h"]) for x in r], [("clear", "الخرج", "الدفاع المدني السعودي: زال الخطر عن الخرج")], "civil defence, clear")
b = dict(id="1", c="QA", k="def", place="", t="2027-01-02T02:50:00Z", s="الجزيرة", h="أ", o=0)
eq([x["s"] for x in F.merge([b, dict(b, id="2", s="الحدث", t="2027-01-02T02:52:00Z")])], ["الجزيرة، الحدث"], "two sources, one alert")
eq(len(F.merge([b, dict(b, id="2", t="2027-01-02T03:10:00Z")])), 2, "a new alert 20 minutes later stays")
for c in ("SA", "KW", "BH", "QA", "AE", "OM", "JO", "IQ"): eq(c in R.C and c in R.NM, True, c)
print("region alerts:", "OK" if not bad else "%d failed" % bad); sys.exit(1 if bad else 0)
