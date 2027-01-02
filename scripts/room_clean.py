"""What the Yemen template brings that is not true in another room leaves that room (2 Jan 2027).
The Israel room showed Yemen's internet providers (YemenNet, AdenNet) with sample numbers, a paragraph on Bab al-Mandab, «مناطق الشرعية», «لم يُربط بعد» on the
approved news sources, and the occupation's flag beside the word «فلسطين». Called last by make_page.py of iran, iraq, sudan and palestine; every change is an exact,
checked replacement (a template change that breaks an assumption stops the build). scripts/test_room_truth.py keeps the built pages clean."""
import json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import approved_sources as AS
NOTE = {"palestine": "⚠ انتشار الاحتلال داخل غزة تقريب أولي بانتظار خريطة مرجعية. الأحداث مستخرجة آلياً من المصادر المعتمدة ومواقعها تقريبية.",
        "sudan": "⚠ حدود السيطرة حسب الخريطة المرجعية المعتمدة. الأحداث مستخرجة آلياً من المصادر المعتمدة ومواقعها تقريبية.",
        "iran": "⚠ الأحداث مستخرجة آلياً من المصادر المعتمدة ومواقعها تقريبية.", "iraq": "⚠ الأحداث مستخرجة آلياً من المصادر المعتمدة ومواقعها تقريبية."}
SIDE = {"palestine": ("داخل قطاع غزة", "مناطق انتشار الاحتلال", "#7dd3fc", "بقية القطاع"), "sudan": ("حسب جهة السيطرة", "مناطق الميليشيا", "#ef4444", "مناطق الجيش السوداني"),
        "iran": None, "iraq": None}
GEO_SRC = {"palestine": ("geoBoundaries", "حدود الضفة الغربية مع القدس الشرقية وقطاع غزة والجولان السوري المحتل ومناطق الداخل (بيانات مفتوحة). مواقع البلدات والأحياء تقريبية.")}
ALERT = {"palestine": ("الجبهة الداخلية الإسرائيلية", "الإنذارات فقط، ومعها «تسيفع أدوم» بديلاً عند الانقطاع.")}
def clean(s, slug):
    def rep(old, new, n=1):
        nonlocal s
        c = s.count(old)
        if c != n: sys.exit("room_clean %s: %d found, %d expected: %s" % (slug, c, n, old[:90]))
        s = s.replace(old, new)
    def cut(a, b, new=""):
        nonlocal s
        if s.count(a) != 1: sys.exit("room_clean %s: %d found: %s" % (slug, s.count(a), a[:90]))
        i = s.index(a); j = s.index(b, i) + len(b); s = s[:i] + new + s[j:]
    # modules with no feed in this room: gone, not «عيّنة»
    cut('${EMBED&&!NETLIVE?\'\':`<div class="mod"><h3>الإنترنت', "NetBlocks'}</div></div>`}")
    cut('<div class="mod"><h3>تشويش GPS <span', "عند ربطها</div></div>")
    cut('${EMBED&&!FIRELIVE?\'\':`<div class="mod"><h3>الرصد الحراري', "NASA FIRMS'}</div></div>`}")
    cut('<div class="mod"><h3>رصد الأقمار الصناعية <span', "`;", "`;")   # this one and the submarine cables are the last two
    rep('isp:[["YemenNet",89],["AdenNet",95],["أخرى",82]]', 'isp:[]')
    rep("$('stats').innerHTML=CD.map((c,i)=>{", "$('stats').innerHTML=CD.map((c,i)=>{if(EMBED&&c[2]!==1)return '';")   # no «N/A» and no «DEMO» card
    i = s.index('<span class="feeds">'); j = s.index("DEMO</span></span>", i) + len("DEMO</span></span>"); s = s[:i] + '<span class="feeds"></span>' + s[j:]
    # the note under the title
    s, n = re.subn(r"if\(n\)n\.textContent='[^']*'", lambda _: "if(n)n.textContent='%s'" % NOTE[slug], s)
    if n != 1: sys.exit("room_clean %s: note %d" % (slug, n))
    s = re.sub(r'(<div class="note" id="dnote">)[^<]*', lambda m: m[1] + NOTE[slug], s)
    # events by side
    a = s.index("${(B.side.hou+B.side.gov)?`<h4>"); b = s.index("`:''}", a) + 5; sd = SIDE[slug]
    s = s[:a] + ("" if not sd else '${(B.side.hou+B.side.gov)?`<h4>%s</h4><div class="br"><span class="bn">%s</span><b class="mono" style="color:%s">${B.side.hou}</b><span class="bn">%s</span><b class="mono" style="color:#22c55e">${B.side.gov}</b></div>`:\'\'}' % sd) + s[b:]
    # sources: the approved list by name, connected
    SRC = [{"g": "الأخبار", "n": n, "d": "مصدر معتمد بالاسم · أخبار عاجلة وأحداث."} for n in dict.fromkeys(AS.SHARED.values())]
    if slug in ALERT: SRC.append({"g": "الإنذارات", "n": ALERT[slug][0], "d": ALERT[slug][1]})
    gn = GEO_SRC.get(slug)
    old = re.search(r'\{g:"الجغرافيا",n:"([^"]+)",d:"([^"]+)"\}', s[s.index("const SOURCES=["):])
    SRC.append({"g": "الجغرافيا", "n": gn[0] if gn else old[1], "d": gn[1] if gn else old[2]})
    i = s.index("const SOURCES=["); j = s.index("}];", i) + 3; s = s[:i] + "const SOURCES=" + json.dumps(SRC, ensure_ascii=False) + ";" + s[j:]
    rep('<span class="st">لم يُربط بعد</span>', '<span class="st">مربوط</span>')
    # the weights of the escalation index, in this room's own kinds
    if slug in ("palestine", "sudan"):
        s, n = re.subn(r"const EW=\{[^}]*\}", "const EW={air:1.5,mis:2,drn:1.5,shl:1.5,hit:1.5,int:1.5,siren:1,hum:0,disp:0,xing:0,evac:.5,protest:.5}", s)
        if n != 1: sys.exit("room_clean %s: weights" % slug)
        rep("${['air','drone','sea','clash'].filter(t=>TYP[t])", "${%s.filter(t=>TYP[t])" % ("['mis','siren','air','drn','hit']" if slug == "palestine" else "['air','drn','shl','clash']"))
        s = re.sub(r'<div class="thf">[^<]*</div>', '<div class="thf">آخر 24 ساعة · الصاروخ ×2 · الغارة والمسيّرة والقصف والاعتراض ×1.5 · بقية الأحداث ×1 · المساعدات والنزوح لا تُحسب · تعدد المصادر يرفع الوزن</div>', s, count=1)
    else:
        s, n = re.subn(r"const EW=\{[^}]*\}", "const EW={strike:2,intercept:1.5,drone:2,naval:2,seize:2,blast:1,boom:1,hum:0}", s)
        if n != 1: sys.exit("room_clean %s: weights" % slug)
        if slug == "iraq": rep("${['air','drone','sea','clash'].filter(t=>TYP[t])", "${['strike','intercept','blast','boom'].filter(t=>TYP[t])")
        s, n = re.subn(r'<div class="thf">[^<]*</div>', '<div class="thf">آخر 24 ساعة · الضربة والحادث البحري ×2 · الاعتراض ×1.5 · بقية الأحداث ×1 · حادث ملاحي عدائي ×2.5 · تعدد المصادر يرفع الوزن</div>', s)
        if n != 1: sys.exit("room_clean %s: gauge text %d" % (slug, n))
    rep("الأجواء فلسطينية", "أجواء فلسطين", s.count("الأجواء فلسطينية"))
    if slug == "palestine": rep("غزة: الخريطة المرجعية", "غزة: تقريب أولي")
    if slug == "sudan": rep("'خريطة السيطرة المرجعية المعتمدة من المالك (22 ديسمبر 2026)'", "'حسب الخريطة المرجعية المعتمدة'")
    return s
