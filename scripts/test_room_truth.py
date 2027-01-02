"""A room shows only what is true in that room (2 Jan 2027). The pages are generated from Yemen's: its internet providers, its Strait, its government's name, sample
cards and «لم يُربط بعد» had stayed in the other rooms, and the occupation's flag stood beside the word «فلسطين»."""
import os, re, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
bad = []
NEVER = ["YemenNet", "AdenNet", "مناطق الشرعية", "مناطق الحوثي", "لم يُربط بعد", "فوق اليمن والبحر الأحمر", "باب المندب ممر لعدد كبير", "مصدر التشويش المجاني (GPSJam)", "ادعاءات إعلام الحوثي", ">DEMO</span></span>", "المؤشرات المعلّمة DEMO"]
for r in ("iran", "iraq", "sudan", "palestine"):
    s = open(os.path.join(ROOT, "countries", r, "index.html"), encoding="utf-8").read()
    bad += [(r, w) for w in NEVER if w in s]
    if "if(EMBED&&c[2]!==1)return ''" not in s: bad.append((r, "a card with no live feed is shown"))
    b = open(os.path.join(ROOT, "countries", r, "build", "make_page.py"), encoding="utf-8").read()
    if "room_clean.clean(s" not in b: bad.append((r, "make_page.py does not call room_clean"))
s = open(os.path.join(ROOT, "countries", "palestine", "index.html"), encoding="utf-8").read()
for var, side in (("FLG", "فلسطين"), ("HBD", "الاحتلال")):
    m = re.search(r"(?:const |\n)%s=PXF\([^\n]*?'(علم [^']+)'" % var, s, re.S)
    if not m or side not in m[1]: bad.append(("palestine", "flag of %s is %s" % (side, m and m[1])))
    if "${%s}%s" % (var, side) not in s: bad.append(("palestine", "%s is not beside %s" % (var, side)))
if "الجولان السوري المحتل" not in s: bad.append(("palestine", "the Golan is not named as occupied Syrian land"))
print("FAIL" if bad else "ok", bad or ""); sys.exit(bool(bad))
