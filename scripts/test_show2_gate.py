"""Show 2 must never reach visitors without the owner's approval: the switch stays false in the page code.
To approve, the owner says so; only then is SHOW2_LIVE flipped AND this test changed in the same commit."""
import re, os, sys
root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ok = 0
def check(c, m):
    global ok
    if not c: print("FAIL", m); sys.exit(1)
    ok += 1
for rel in ("countries/yemen/index.html", "countries/lebanon/index.html"):
    h = open(os.path.join(root, rel), encoding="utf-8").read()
    check(re.search(r"const SHOW2_LIVE=false;", h), rel + ": SHOW2_LIVE is false (show 2 not approved for visitors)")
    check(not re.search(r"SHOW2_LIVE\s*=\s*true", h), rel + ": never switched on")
    check("function s2Enabled(){if(/lebanon/i.test(location.pathname))return false;return SHOW2_LIVE===true||/[?&#]show2=1/.test(location.href)}" in h, rel + ": only the private ?show2=1 link or the approved switch enables it; never in Lebanon")
    check("if(s2Enabled()){setTimeout(s2Mk,1800)}" in h, rel + ": nothing is created unless enabled")
    check(len(re.findall(r"s2Go\(\)(?!\{)", h)) == 1 and "m.addEventListener('click',e=>{e.stopPropagation();s2Go()});" in h, rel + ": show 2 starts only from a tap on the green triangle, never by itself")
    check("R.querySelector('.skip')" not in h and "e.key==='Escape'){e.stopImmediatePropagation();end()" not in h, rel + ": no skip button or key: show 2 always plays to its end")
check(os.path.getsize(os.path.join(root, "countries/yemen/show2/voice.mp3")) > 100000, "voice clip present")
check(os.path.getsize(os.path.join(root, "countries/yemen/show2/portrait.webp")) > 20000, "portrait present")
check(os.path.getsize(os.path.join(root, "countries/yemen/show2/pix8.woff2")) > 2000, "8-bit pixel font present")
check(os.path.exists(os.path.join(root, "countries/yemen/show2/LICENSE-Unifont.txt")), "pixel lettering license kept with the files")
try:
    import json as _j
    _w = _j.load(open(os.path.join(root, "countries/yemen/show2/words.json"), encoding="utf-8"))
    _need = ["آمنة", "بفضل", "الله", "مطمئنة", "ودونها", "رجال", "للخير نخلة", "وللشر سيفين"]
    check(all(k in _w and _w[k]["svg"].startswith("<svg") and "<path d=\"M" in _w[k]["svg"] for k in _need), "pre-shaped words (iPhone-safe) present for every show word")
except Exception as _e:
    check(False, "words.json readable: %s" % _e)
print("test_show2_gate: %d ok" % ok)
