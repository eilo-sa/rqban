"""Show 2 gate. The owner approved publishing Show 2 to visitors on 15 Dec 2026 ("انشر شو تو مباشرة"), so SHOW2_LIVE is true.
What stays enforced: never in Lebanon; it starts only from a tap on the green triangle; no skip; it always plays with sound
and gives the platform's sound and TV back afterwards. Turning it off again = SHOW2_LIVE=false and this test changed in the same commit."""
import re, os, sys
root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ok = 0
def check(c, m):
    global ok
    if not c: print("FAIL", m); sys.exit(1)
    ok += 1
for rel in ("countries/yemen/index.html", "countries/lebanon/index.html"):
    h = open(os.path.join(root, rel), encoding="utf-8").read()
    check(re.search(r"const SHOW2_LIVE=true;", h), rel + ": SHOW2_LIVE is true (owner approved, 15 Dec 2026)")
    check("S2.snd=SND;SND=true;" in h and "function s2Back(){if(S2.snd!=null){SND=S2.snd;S2.snd=null}" in h and h.count("s2Back();") >= 2, rel + ": show 2 forces sound on and gives the visitor's sound setting back at every ending")
    check("function s2Enabled(){if(/lebanon/i.test(location.pathname))return false;return SHOW2_LIVE===true||/[?&#]show2=1/.test(location.href)}" in h, rel + ": only the private ?show2=1 link or the approved switch enables it; never in Lebanon")
    check("if(s2Enabled()){setTimeout(s2Mk,1800)}" in h, rel + ": nothing is created unless enabled")
    check(len(re.findall(r"s2Go\(\)(?!\{)", h)) == 1 and "m.addEventListener('click',e=>{e.stopPropagation();s2Go()});" in h, rel + ": show 2 starts only from a tap on the green triangle, never by itself")
    check("R.querySelector('.skip')" not in h and "e.key==='Escape'){e.stopImmediatePropagation();end()" not in h, rel + ": no skip button or key: show 2 always plays to its end")
    check("const fsP=showFS(1,true);" in h and "await fsP;await new Promise(r=>S2T(r,40));try{s2Pos()}catch(_){}await s2Run()" in h and "S2.end=null;s2Back();s2Freeze(0);showFS(0);" in h, rel + ": the tap forces full screen and the visitor's own screen state comes back at the end")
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
