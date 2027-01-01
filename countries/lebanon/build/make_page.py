#!/usr/bin/env python3
"""Build countries/lebanon/index.html from the Yemen template (countries/yemen/index.html).

The Yemen page is the single template: every change here is an exact, checked replacement, so a
template change that breaks an assumption stops the build instead of producing a half-converted page.
Run after build_geo.py:  python3 countries/lebanon/build/make_page.py
"""
import json, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
SRC = os.path.join(ROOT, "countries/yemen/index.html")
OUT = os.path.join(ROOT, "countries/lebanon/index.html")
G = json.load(open(os.path.join(HERE, "geo_lb.json")))
s = open(SRC, encoding="utf-8").read()
J = lambda o: json.dumps(o, ensure_ascii=False, separators=(",", ":"))


def rep(old, new, n=1):
    """Replace exactly n occurrences (n=0: all, at least one)."""
    global s
    c = s.count(old)
    if (n and c != n) or (not n and c < 1):
        sys.exit(f"template mismatch ({c} found, {n or '>=1'} expected): {old[:90]!r}")
    s = s.replace(old, new)


def rex(pat, new, n=1, flags=re.S):
    global s
    m = re.findall(pat, s, flags)
    if len(m) != n:
        sys.exit(f"template mismatch ({len(m)} found, {n} expected): /{pat[:90]}/")
    s = re.sub(pat, lambda _: new, s, flags=flags)


def line(prefix, new):
    """Replace the whole line that starts with prefix."""
    rex(r"(?m)^" + re.escape(prefix) + r".*$", new, flags=0)


# ------------------------------------------------------------------ head, header, static markup
rep("<title>خرائط رقبان | اليمن · RQBAN MAPS</title>", "<title>خرائط رقبان | لبنان · RQBAN MAPS</title>")
_i, _j = s.index("<!--seo-->"), s.index("<!--/seo-->") + len("<!--/seo-->\n")   # search / share text of the Lebanon page
s = s[:_i] + '<!--seo-->\n<meta name="description" content="خريطة لبنان التفاعلية من خرائط رقبان: الأحداث الميدانية في الجنوب والبقاع والضاحية، تُحدَّث على مدار الساعة من مصادر رسمية وإعلامية موثوقة.">\n<link rel="canonical" href="https://rqban.app/lebanon/">\n<meta property="og:type" content="website">\n<meta property="og:site_name" content="خرائط رقبان">\n<meta property="og:locale" content="ar_SA">\n<meta property="og:title" content="خرائط رقبان | لبنان">\n<meta property="og:description" content="خريطة لبنان التفاعلية من خرائط رقبان: الأحداث الميدانية في الجنوب والبقاع والضاحية، تُحدَّث على مدار الساعة من مصادر رسمية وإعلامية موثوقة.">\n<meta property="og:url" content="https://rqban.app/lebanon/">\n<meta property="og:image" content="https://rqban.app/icon-512-v2.png">\n<meta name="twitter:card" content="summary">\n<meta name="twitter:title" content="خرائط رقبان | لبنان">\n<meta name="twitter:description" content="خريطة لبنان التفاعلية من خرائط رقبان: الأحداث الميدانية في الجنوب والبقاع والضاحية، تُحدَّث على مدار الساعة من مصادر رسمية وإعلامية موثوقة.">\n<!--/seo-->\n' + s[_j:]
line('<meta name="claude:search"', '<meta name="claude:search" content="RQBAN MAPS: dark tactical intelligence map of Lebanon with events from trusted sources, the south-of-the-Litani area, terrain, thermal, internet and satellite layers.">')
rep("var pg=/\\/yemen(\\/|$)/.test(location.pathname)?'yemen':'home';", "var pg=/\\/lebanon(\\/|$)/.test(location.pathname)?'lebanon':'home';")
rep("// YEMEN THEATER", "// LEBANON THEATER")
rep("<h1>غرفة عمليات اليمن</h1>", "<h1>غرفة عمليات لبنان</h1>")
rep('<span><i></i>ADS-B</span><span><i></i>AIS</span>', '')
rex(r' <button class="sbtn shwb" id="shwb".*?</button>\n', "\n")
rep('aria-label="خريطة اليمن ومناطق السيطرة"', 'aria-label="خريطة لبنان"')
rep('title="عرض اليمن كاملاً (0)"', 'title="عرض لبنان كاملاً (0)"')
x, y, w, h = G["terr"]["box"]
rex(r'<image id="terr" href="data:image/webp;base64,[^"]+"[^>]*/>',
    f'<image id="terr" href="{G["terr"]["uri"]}" x="{x}" y="{y}" width="{w}" height="{h}" preserveAspectRatio="none"/>')
rex(r'<g id="tcn">.*?</g>', '<g id="tcn">' + G["tcn"] + "</g>")

# extra styles for Lebanon-only map items (appended to the last <style> block)
CSS = """
/* Lebanon: south-of-the-Litani zone, the Litani river and Israeli army positions */
.litani{fill:none;stroke:#7dd3fc;stroke-width:1.4px;stroke-dasharray:6 3;stroke-opacity:.9;vector-effect:non-scaling-stroke;stroke-linejoin:round;pointer-events:none}
.cz.zi{fill-opacity:.45;stroke:#60a5fa;stroke-width:1.2px;vector-effect:non-scaling-stroke}
.idf rect{fill:#60a5fa;stroke:#000;stroke-width:.8px;vector-effect:non-scaling-stroke}
.idf .idr{fill:none;stroke:#60a5fa;stroke-opacity:.55;stroke-width:1px;vector-effect:non-scaling-stroke;animation:blink 2s infinite}
.lb.lz text{fill:#bcd7ff}.lb.lr text{fill:#9fd4ff;font-style:italic}
.tcn:not(.fine) [class$="50"]{display:none}
.bal .bx.h b,.gtab .gp .h,.gpr .h b{color:#facc15;text-shadow:0 0 12px rgba(250,204,21,.4)}
.bal .bx.i b,.gtab .gp .x,.gpr .x b{color:#60a5fa;text-shadow:0 0 12px rgba(96,165,250,.4)}
.bal .bx.i{align-items:flex-end;text-align:left}.gpr span.x{align-items:flex-end;text-align:left}
.bal .bb i.h,.gpb i.h{background:linear-gradient(90deg,#a16207,#facc15)}
.bal .bb i.x,.gpb i.x{background:linear-gradient(90deg,#1d4ed8,#60a5fa)}
.gtab .gb{display:flex}.gtab .gb i{position:static;flex:none;inset:auto;height:100%}.gtab .gb .gg{background:#22c55e}.gtab .gb .gh2{background:#facc15}.gtab .gb .gi{background:#60a5fa}
"""
i = s.rfind("</style>", 0, s.find("<!-- rq-offline:start") if "<!-- rq-offline:start" in s else len(s))   # the main stylesheet, not the offline block's
s = s[:i] + CSS + s[i:]

# ------------------------------------------------------------------ embedded geography
# the movement box is centred on Lebanon with equal margins, so neighbours outside the old clip frame are added (build/geo_nb_wide.json: Natural Earth 50m, outside the frame only)
G["GEO"]["nb"] = G["GEO"]["nb"] + json.load(open(os.path.join(HERE, "geo_nb_wide.json"), encoding="utf-8"))
line("const GEO=", "const GEO=" + J(G["GEO"]) + ";")
OCCA = json.load(open(os.path.join(HERE, "occ_area.json"), encoding="utf-8"))
# ---- the Israeli-occupied area (blue) becomes the third control category: it is taken out of Hezbollah-influence and government areas
import math
from shapely.geometry import shape as _sh, Polygon as _Pg, mapping as _mp
from shapely.ops import unary_union as _un
def _km2(g):
    if g.is_empty: return 0.0
    return sum(q.area * 111.32 * math.cos(math.radians(q.centroid.y)) * 110.574 for q in getattr(g, "geoms", [g]))
def _g(z): return _Pg() if not z.get("c") else _sh({"type": z["t"], "coordinates": z["c"]}).buffer(0)
def _zj(g):
    if g.is_empty: return {"t": "Polygon", "c": []}
    m = _mp(g.simplify(0.0004)); r = lambda c: [r(x) for x in c] if isinstance(c[0], (list, tuple)) else [round(c[0], 4), round(c[1], 4)]
    return {"t": m["type"], "c": r(m["coordinates"])}
_C = G["CTRL"]; _hou, _gov = _g(_C["hou"]), _g(_C["gov"])
_gv = [(x["n"], _g(x)) for x in G["GEO"]["lb"]]
_LB = _un([g for _, g in _gv]).buffer(0)
GEMZ = json.load(open(os.path.join(HERE, "gem_zones.json"), encoding="utf-8"))   # adopted by the owner: AI-prepared reference zones (estimates)
OCCA = {"n": GEMZ["n"], "d": GEMZ["d"], "s": GEMZ["s"], "rings": GEMZ["idf"]}
_hou = _un([_Pg(r).buffer(0) for r in GEMZ["hou"]]).intersection(_LB).buffer(0)
_gov = _LB.difference(_hou).buffer(0)
_idf = _un([_Pg(r).buffer(0) for r in OCCA["rings"]]).intersection(_LB).buffer(0)
# logic pass (owner's instruction): a small government patch that is cut off from the rest of the government area, wedged between the occupied area
# and/or Hezbollah areas (border strips south of the occupation line, notches between the two), cannot be government-held: it goes to the neighbour it touches most.
_rest = _LB.difference(_hou).difference(_idf).buffer(0)
for _q in list(getattr(_rest, "geoms", [_rest])):
    if _km2(_q) >= 60: continue
    _b = _q.boundary; _L = _b.length or 1
    _ah = _b.intersection(_hou.buffer(0.004)).length / _L; _ai = _b.intersection(_idf.buffer(0.004)).length / _L
    if max(_ah, _ai) < 0.5: continue
    if _ah >= _ai: _hou = _hou.union(_q.buffer(0.0006)).buffer(0)
    else: _idf = _idf.union(_q.buffer(0.0006)).buffer(0)
    print("zone logic: %.1f km2 patch at (%.3f,%.3f) -> %s" % (_km2(_q), _q.centroid.y, _q.centroid.x, "hou" if _ah >= _ai else "idf"))
_gov = _LB.difference(_hou).difference(_idf).buffer(0)
_hou2, _gov2 = _hou.difference(_idf).buffer(0), _gov.difference(_idf).buffer(0)
_sh2 = {}
for n, g in _gv:
    a = _km2(g) or 1
    ph, pi = round(_km2(g.intersection(_hou2)) / a * 100, 1), round(_km2(g.intersection(_idf)) / a * 100, 1)
    _sh2[n] = [ph, round(100 - ph - pi, 1), pi]
G["CTRL"] = dict(_C, hou=_zj(_hou2), gov=_zj(_gov2), idf=_zj(_idf), share=_sh2,
                 total={"hou": int(round(_km2(_hou2))), "gov": int(round(_km2(_gov2))), "idf": int(round(_km2(_idf)))})
print("control areas km2:", G["CTRL"]["total"])
line("const CTRL=", "const CTRL=" + J(G["CTRL"]) + ";\nconst ZONE=" + J(G["ZONE"]) + ";")
line("const TERR=", "const TERR=" + J(G["TERR"]) + ";")
line("const AR=", "const AR=" + J(G["AR"]) + ";")
line("const CITIES=", "const CITIES=" + J(G["CITIES"]) + ";")
rep("const c=Math.floor((lon-41)*TERR.egr),r=Math.floor((19-lat)*TERR.egr)",
    "const c=Math.floor((lon-TERR.ex0)*TERR.egr),r=Math.floor((TERR.ey1-lat)*TERR.egr)")
rep("GEO.ye", "GEO.lb", 0)
rep("g+=GEO.sa.concat(GEO.om).map(", "g+=GEO.nb.map(")

# projection / frame
rep("LAT0=Math.cos(15*Math.PI/180)", "LAT0=Math.cos(34*Math.PI/180)")
rep("const X0=41.2,Y1=19.6,S=W0/(55.2-X0);", "const X0=34.4,Y1=35.2,S=W0/(37.4-X0);")
rep("const H0=(Y1-11.4)*S/LAT0;\nconst BOX=[24.5,-1.5,72.4,32.6];", "const H0=(Y1-32.6)*S/LAT0;\nconst BOX=[31.45,30.28,40.25,37.48];")
rep(",[e,f]=P(34.4,32.3),[g,h]=P(60,12),sa=Math.min(r.width/(g-e),r.height/(h-f));return Math.min(cov,sa)}", ";return Math.min(cov,base)}")
rep("const [x1,y1]=P(41.8,19.1),[x2,y2]=P(54.8,12.0)", "const [x1,y1]=P(35.05,34.72),[x2,y2]=P(36.66,33.03)")
rep("for(let x=BOX?25:42;x<=(BOX?72:55);x++){", "for(let x=32;x<=40;x+=.5){")
rep("if(gk>.6||x%2===0)g+=", "if(gk>.6||x%1===0)g+=")
rep("for(let y=BOX?-1:12;y<=(BOX?32:19);y++){", "for(let y=30.5;y<=37.5;y+=.5){")
line("function nightSVG(){", "function nightSVG(){const s=sun(new Date());let h='';for(let la=30.28;la<37.48;la+=.1){let run=null;const fl=v=>{if(run&&run.v){const [x1]=P(run.a,0),[x2]=P(v,0),[,y]=P(0,la+.1);h+=`<rect x=\"${x1}\" y=\"${y}\" width=\"${(x2-x1).toFixed(1)}\" height=\"${(.1*S/LAT0+.5).toFixed(1)}\" fill=\"#000814\" opacity=\"${run.v===2?.5:.25}\"/>`}};for(let lo=31.45;lo<=40.25;lo+=.1){const a=alt(la+.05,lo,s),v=a<-6?2:a<0?1:0;if(!run||run.v!==v){fl(lo);run={a:lo,v}}}fl(40.25)}return h}")
rex(r'g\+=`<text class="sea" x="\$\{P\(40\.6,16\.2\)\[0\]\}".*?`;',
    'g+=`<text class="sea" x="${P(34.62,34.05)[0]}" y="${P(0,34.05)[1]}" font-size="${f11}">البحر المتوسط</text><text class="sea" x="${P(36.95,34.05)[0]}" y="${P(0,34.05)[1]}" font-size="${f11}">سوريا</text><text class="sea" x="${P(35.3,32.85)[0]}" y="${P(0,32.85)[1]}" font-size="${f11}">إسرائيل</text><text class="sea" x="${P(33.0,35.05)[0]}" y="${P(0,35.05)[1]}" font-size="${f11}">قبرص</text><text class="sea" x="${P(36.4,36.8)[0]}" y="${P(0,36.8)[1]}" font-size="${f11}">تركيا</text><text class="sea" x="${P(38.9,33.2)[0]}" y="${P(0,33.2)[1]}" font-size="${f11}">العراق</text><text class="sea" x="${P(32.6,30.8)[0]}" y="${P(0,30.8)[1]}" font-size="${f11}">مصر</text><text class="sea" x="${P(38.4,31.0)[0]}" y="${P(0,31.0)[1]}" font-size="${f11}">السعودية</text><text class="sea" x="${P(36.4,31.4)[0]}" y="${P(0,31.4)[1]}" font-size="${f11}">الأردن</text>`;')
rep("const gibsU=k=>{const o=GIBS[k],w=k==='night'?1600:1800;", "const gibsU=k=>{const o=GIBS[k],w=k==='night'?1400:1600;")
rep("BBOX=11.5,41.2,19.6,55.2&amp;WIDTH=${w}&amp;HEIGHT=${Math.round(w*8.1/14)}", "BBOX=32.6,34.4,35.2,37.4&amp;WIDTH=${w}&amp;HEIGHT=${Math.round(w*2.6/3)}")
rep("function gibsImg(k){const [x0,y0]=P(41.2,19.6),[x1,y1]=P(55.2,11.5);", "function gibsImg(k){const [x0,y0]=P(34.4,35.2),[x1,y1]=P(37.4,32.6);")
rep("const YE_BB=[41.8,12,54.6,19.1];", "const YE_BB=[35.0,33.0,36.7,34.75];")

# ------------------------------------------------------------------ feature switches (off for Lebanon)
rep("const EMBED=!/claude|frame/.test(location.hostname);",
    "const EMBED=!/claude|frame/.test(location.hostname);\n"
    "/* Lebanon: features that do not apply here are switched off, not deleted, so they can be enabled later */\n"
    "const FEAT={coal:0,show:0,cd:0,ships:0,uk:0,flights:1,airports:1,trn:0};")
for fn, k in [("async function coalPoll(first){", "coal"), ("async function cdPoll(first){", "cd"), ("function cdStart(){", "cd"),
              ("async function ukLoad(){", "uk"), ("async function fltLoad(){", "flights"), ("async function apLoad(){", "airports"),
              ("async function trnLoad(){", "trn"), ("async function shipLoad(){", "ships"), ("async function showRun(){", "show"), ("function showPre(){", "show")]:
    rep(fn, fn + f"if(!FEAT.{k})return;")
rex(r"const JETIMG='data:image/webp;base64,[^']*';", "const JETIMG='';")
rex(r"const JETSND='data:audio/mpeg;base64,[^']*';", "const JETSND='';")
rep("lay={roads:true,nlight:false,tcolor:false,zones:true,terrain:true,events:true,night:true,gps:true,fires:true,cables:true,sats:true,rings:false,track:true,cities:true,lane:true,flights:true,ships:true,ukmto:true,airports:true,hires:true};",
    "lay={roads:true,nlight:false,tcolor:false,zones:true,terrain:true,events:true,night:true,gps:true,fires:true,cables:false,sats:true,rings:false,track:true,cities:true,lane:false,flights:true,ships:false,ukmto:false,airports:true,hires:true};")
rep(" const L={roads:'الطرق',nlight:'أضواء المدن ليلاً',tcolor:'صورة فضائية',zones:'السيطرة',terrain:'التضاريس',events:'الأحداث',night:'الليل والنهار',gps:'تشويش GPS',fires:'رصد حراري',cables:'كابلات بحرية',sats:'أقمار صناعية',rings:'المسافات',flights:'الطيران',ships:'السفن',ukmto:'حوادث بحرية',airports:'المطارات',hires:'صورة عالية الدقة',cities:'المدن',lane:'ممر الملاحة'};",
    " const L={roads:'الطرق',nlight:'أضواء المدن ليلاً',tcolor:'صورة فضائية',zones:'مناطق السيطرة',terrain:'التضاريس',events:'الأحداث',night:'الليل والنهار',gps:'تشويش GPS',fires:'رصد حراري',sats:'أقمار صناعية',flights:'الطيران',airports:'المطارات',rings:'المسافات',hires:'صورة عالية الدقة',cities:'المدن'};")
rep("zones:'السيطرة',terrain:'التضاريس',events:'الأحداث',fires:'رصد حراري'", "zones:'مناطق السيطرة',terrain:'التضاريس',events:'الأحداث',fires:'رصد حراري'")
rep("airports:'المطارات اليمنية'", "airports:'المطارات'")
rep("['الأجواء والبحر',['flights','airports','ships','ukmto','lane','sats']],['البيئة والاتصالات',['night','gps','cables']]]",
    "['الأجواء والفضاء',['flights','airports','sats']],['البيئة والاتصالات',['night','gps']]]")
rep(",flights:['الطيران',FLIGHTS.length],ships:['الملاحة',SHIPS.length||UK.length||''],tv:['البث',''],coal:['التحالف',''],",
    ",flights:['الطيران',FLIGHTS.length],tv:['البث',''],")
rep("[FLIGHTS.length,'طائرة',FLTLIVE?1:0],", "")
rep("[TRN?Math.round(TRN.avg7):'—','عبور باب المندب/يوم',TRN?1:0],", "")
rep("const CI=['ev','net','gps','fire','fl','sat','st',", "const CI=['ev','net','gps','fire','sat',")
rep("'صنعاء الآن'", "'بيروت الآن'")
rep("<span>صنعاء الآن</span>", "<span>بيروت الآن</span>")
rep("aS=alt(15.35,44.21,sn)", "aS=alt(33.89,35.5,sn)")
rep("riseSet(15.35,44.21,now)", "riseSet(33.89,35.5,now)")
rep("const [cx0,cy0]=P(44.21,15.35)", "const [cx0,cy0]=P(35.495,33.888)")
rep("g+=[200,400,600,800].map(r=>", "g+=[25,50,75,100].map(r=>")
rep(" · حادث UKMTO عدائي ×2.5 · ادعاءات إعلام الحوثي ×0.5", "")
rep("h+=lgSec('⚠','إنذارات الدفاع المدني · السعودية',", "if(FEAT.cd)h+=lgSec('⚠','إنذارات الدفاع المدني · السعودية',")
rep("h+=lgSec('⚓','البحر',", "if(FEAT.uk)h+=lgSec('⚓','البحر',")
m = re.search(r"(?m)^ h\+=lgSec\('✈','الأجواء',(\[\['civ'.*)$", s)
if not m: sys.exit("template mismatch: flights legend line")
s = s[:m.start()] +  " h+=lgSec('✈','الأجواء',(FEAT.flights?" + m.group(1).replace("[['civ','تجاري','#fde047'],['cargo','شحن جوي','#e5e7eb']]", "[['civ','تجاري','#fde047'],['cargo','شحن جوي','#e5e7eb'],['mil','عسكري إسرائيلي','#fb923c']]") + ":'')" + s[m.end():]
rep("lgItem(LGS.cont(),'خط كنتور','كل 500 متر ارتفاع'", "lgItem(LGS.cont(),'خط كنتور','كل 250 متر ارتفاع'")
rep("if(gk/base>2.8)g+=`<use href=\"#tcn\" class=\"tcn${gk/base>5.5?' fine':''}\"/>`", "if(gk/base>1.4)g+=`<use href=\"#tcn\" class=\"tcn${gk/base>3?' fine':''}\"/>`")

# ------------------------------------------------------------------ control -> south of the Litani

# ---- three control categories: Lebanese government / Hezbollah influence / Israeli army
rep("const FLG=PXF((x,y)=>y<2?'#e11d2e':y<4?'#f1f5f3':'#3b403e','علم اليمن'),",
    "const FLG=PXF((x,y)=>y<2||y>3?'#e11d2e':(x===4?'#16a34a':'#f1f5f3'),'علم لبنان'),")
line("HBD=PXF(", "HBD=PXF((x,y)=>(x+y)%3?'#facc15':'#3a3000','',9,6),IDB=PXF((x,y)=>(y===1||y===4)?'#2563eb':'#f1f5f3','',9,6);")
line("const FAC=", 'const FAC={hou:{n:"ميليشيا حزب الله",c:"#facc15"},gov:{n:"الحكومة اللبنانية",c:"#22c55e"},idf:{n:"جيش الاحتلال الإسرائيلي",c:"#3b82f6"},stc:{n:"",c:"#f59e0b"},aq:{n:"",c:"#a855f7"},con:{n:"",c:"url(#hatch)"}};')
rep("const GS=CTRL.gstat,TOT=CTRL.total,TA=TOT.hou+TOT.gov,PH=+(TOT.hou/TA*100).toFixed(1),PG=+(100-PH).toFixed(1);",
    "const GS=CTRL.gstat,TOT=CTRL.total,TA=TOT.hou+TOT.gov+TOT.idf,PH=+(TOT.hou/TA*100).toFixed(1),PI=+(TOT.idf/TA*100).toFixed(1),PG=+(100-PH-PI).toFixed(1);")
rex(r"function balHTML\(\)\{[^\n]*\n[^\n]*\n(?=function govTable)",
    "function balHTML(){return `<div class=\"bal\"><div class=\"bh\"><h2>مناطق السيطرة</h2><small>من مساحة لبنان · تقريبي</small></div><div class=\"bn\"><div class=\"bx g\"><b>${PG}%</b><span class=\"pty\">${FLG}الحكومة اللبنانية</span><em>≈ ${kk(TOT.gov)} كم²</em></div><div class=\"bx h\"><b>${PH}%</b><span class=\"pty\">${HBD}ميليشيا حزب الله</span><em>≈ ${kk(TOT.hou)} كم²</em></div><div class=\"bx i\"><b>${PI}%</b><span class=\"pty\">${IDB}الاحتلال</span><em>≈ ${kk(TOT.idf)} كم²</em></div></div><div class=\"bb\"><i class=\"g\" data-w=\"${PG}\" style=\"width:0\"></i><i class=\"h\" data-w=\"${PH}\" style=\"width:0\"></i><i class=\"x\" data-w=\"${PI}\" style=\"width:0\"></i></div></div>`}\n")
rex(r"function govTable\(\)\{[^\n]*",
    "function govTable(){return '<div class=\"gtab\">'+Object.entries(CTRL.share).sort((a,b)=>GS[b[0]].a-GS[a[0]].a).map(([n,s],i)=>`<button data-gv=\"${esc(n)}\" class=\"${sel===n?'on':''}\"><span class=\"gx\">${String(i+1).padStart(2,'0')}</span><span class=\"gn\">${esc(AR[n]||n)}<small>${kk(GS[n].a)} كم</small></span><span class=\"gb\"><i class=\"gg\" style=\"width:${s[1]}%\"></i><i class=\"gh2\" style=\"width:${s[0]}%\"></i><i class=\"gi\" style=\"width:${s[2]}%\"></i></span><span class=\"gp\"><b class=\"g\">${s[1]}%</b> <b class=\"h\">${s[0]}%</b> <b class=\"x\">${s[2]}%</b></span></button>`).join('')+'</div>'}")
rex(r'<div class="gpb"><i class="g"></i><i class="h"></i></div><div class="gpr">.*?</span></div>`;',
    '<div class="gpb"><i class="g"></i><i class="h"></i><i class="x"></i></div><div class="gpr"><span class="g"><b data-n="${s[1]}">0%</b><i class="pty">${FLG}الحكومة</i></span><span class="h"><b data-n="${s[0]}">0%</b><i class="pty">${HBD}حزب الله</i></span><span class="x"><b data-n="${s[2]}">0%</b><i class="pty">${IDB}الاحتلال</i></span></div>`;')
rep("const [gi,hi]=$('gpc').querySelectorAll('.gpb i');gi.style.width=s[1]+'%';hi.style.width=s[0]+'%'",
    "const [gi,hi,xi]=$('gpc').querySelectorAll('.gpb i');gi.style.width=s[1]+'%';hi.style.width=s[0]+'%';xi.style.width=s[2]+'%'")
rex(r"\$\('info'\)\.innerHTML=`<h2>\$\{esc\(AR\[n\]\|\|n\)\}.*?</p>`;",
    "$('info').innerHTML=`<h2>${esc(AR[n]||n)}<span class=\"mono\" style=\"color:var(--dim)\">${esc(n)}</span></h2>${[['gov',1],['hou',0],['idf',2]].map(([k,j])=>`<div class=\"bar\" style=\"grid-template-columns:9em minmax(0,1fr) 3em\"><span style=\"color:${FAC[k].c}\">${FAC[k].n}</span><i><b style=\"width:${s[j]}%;background:${FAC[k].c}\"></b></i><span class=\"mono\">${s[j]}%</span></div>`).join('')}<p style=\"color:var(--dim);margin:8px 0 0;line-height:1.6\">أحداث داخل المحافظة: <span class=\"mono\">${cnt}</span></p>`;")
rep("const sideAt=(lon,lat)=>inside({lon,lat},CTRL.hou)?'hou':inside({lon,lat},CTRL.gov)?'gov':null;",
    "const sideAt=(lon,lat)=>inside({lon,lat},CTRL.idf)?'idf':inside({lon,lat},CTRL.hou)?'hou':inside({lon,lat},CTRL.gov)?'gov':null;")
rep('<span class="mono" style="color:var(--dim);font-size:11px">${s[0]}% / ${s[1]}%</span>', '<span class="mono" style="color:var(--dim);font-size:11px">حكومة ${s[1]}% · حزب الله ${s[0]}% · احتلال ${s[2]}%</span>')
rep('if(lay.zones)g+=`<path class="cz" d="${path(CTRL.hou)}" fill="${FAC.hou.c}"/><path class="cz" d="${path(CTRL.gov)}" fill="${FAC.gov.c}"/>`;',
    'if(lay.zones)g+=`<path class="cz" d="${path(CTRL.gov)}" fill="${FAC.gov.c}"/><path class="cz" d="${path(CTRL.hou)}" fill="${FAC.hou.c}"/><path class="cz zi" d="${path(CTRL.idf)}" fill="${FAC.idf.c}"/>`;')
rep('<h3>السيطرة حسب المحافظة <span class="tag rl">الخريطة المرجعية</span></h3>${govTable()}<div class="srcn">مرتبة من الأكبر مساحةً · النسبة من مساحة كل محافظة (المساحة بالكيلومتر المربع) · اضغط على أي محافظة لعرضها على الخريطة</div>',
    '<h3>المحافظات <span class="tag">تقريبي</span></h3>${govTable()}<div class="srcn" style="line-height:1.7"><b>تنبيه المصداقية:</b> لا يوجد مصدر واحد يحدد مناطق النفوذ. نسبة مناطق «ميليشيا حزب الله» تقدير مبني على مصادر متفرقة تصفه بالضاحية الجنوبية والجنوب والبقاع (بعلبك الهرمل)، دون حدود دقيقة. أما مواقع جيش الاحتلال فلا تُرسم إلا بمصدر وتاريخ، ولم يُدخل منها شيء بعد.<br>مرتبة من الأكبر مساحةً · النسب: <b style="color:#22c55e">الحكومة</b> · <b style="color:#facc15">ميليشيا حزب الله</b> · <b style="color:#60a5fa">الاحتلال</b> · اضغط على أي محافظة لعرضها على الخريطة</div>')
rep("h+=lgSec('◩','السيطرة الميدانية',lgItem(LGS.zone(FAC.hou.c),FAC.hou.n,'حسب الخريطة المرجعية المعتمدة','zones','.cz')+lgItem(LGS.zone(FAC.gov.c),FAC.gov.n,'','zones','.cz'));",
    "h+=lgSec('◩','مناطق السيطرة',lgItem(LGS.zone(FAC.gov.c),FAC.gov.n,'صاحب الأرض والسيادة','zones','.cz')+lgItem(LGS.zone(FAC.hou.c),FAC.hou.n+' (تقريبي)','لا يوجد مصدر واحد يحدد هذه المناطق · اجتهاد وتحليل لأحداث سابقة ومجريات الميدان، معزَّز بالذكاء الاصطناعي · ليس حدوداً مؤكدة بمصدر ميداني منشور · الضاحية الجنوبية والجنوب وبعلبك الهرمل','zones','.cz')+lgItem(LGS.zone(FAC.idf.c),FAC.idf.n+' (لم تُضف بعد)','تُضاف المواقع من لوحة التحكم بتاريخ ومصدر · المصادر تختلف بين خمس نقاط (2025) و«منطقة عازلة» (2026)','zones','.zi')"
    "+lgItem('<path d=\\\"M3 16C10 6 18 18 26 9S36 6 38 6\\\" fill=\\\"none\\\" stroke=\\\"#7dd3fc\\\" stroke-width=\\\"2\\\"/>','نهر الليطاني','مستخرج من نموذج الارتفاعات','','.litani'));")
rep("<h4>حسب جهة السيطرة</h4><div class=\"br\"><span class=\"bn\">مناطق الحوثي</span>", "<h4>حسب المنطقة</h4><div class=\"br\"><span class=\"bn\">ميليشيا حزب الله</span>")
rep("<span class=\"bn\">مناطق الشرعية</span>", "<span class=\"bn\">الحكومة اللبنانية</span>")
rep('<b class="mono" style="color:#ef4444">${B.side.hou}</b>', '<b class="mono" style="color:#facc15">${B.side.hou}</b>')
rep("⚠ حدود السيطرة حسب الخريطة المرجعية المعتمدة.", "⚠ مناطق السيطرة (ميليشيا حزب الله والاحتلال الإسرائيلي) اجتهاد وتحليل لأحداث سابقة ومجريات الميدان، معزَّز بالذكاء الاصطناعي، وليست حدوداً مؤكدة بمصدر ميداني منشور.", 2)

# Litani line (with the roads/terrain) and the Israeli positions (with labels), inserted before the peaks
rep(" if(lay.terrain)g+=TERR.peaks.filter(",
    " g+=`<path class=\"litani\" d=\"M${ZONE.litani.map(p=>P(...p).join(',')).join('L')}\"/>`;if(k/base>1.2){const q=ZONE.litani[Math.floor(ZONE.litani.length*.62)],[x,y]=P(...q);LB.push({x,y,r:0,pri:5,pref:'bt',cls:'lr',ln:[['نهر الليطاني',fs*.62*k]]})}\n"
    " if(lay.zones)g+=ZONE.idf.map(q=>{const [x,y]=P(...q.p),z=3.4/SQ(k);LB.push({x,y,r:z*k*1.6,pri:8,pref:'lrtb',cls:'lz',ln:[[q.n,fs*.68*k]]});return `<g class=\"idf\" data-idf=\"${esc(q.n)}\"><circle class=\"idr\" cx=\"${x}\" cy=\"${y}\" r=\"${z*2.6}\"/><rect x=\"${x-z}\" y=\"${y-z}\" width=\"${2*z}\" height=\"${2*z}\" transform=\"rotate(45 ${x} ${y})\"/></g>`}).join('');\n"
    " if(lay.terrain)g+=TERR.peaks.filter(")
rep("const s=CTRL.share[n]||[0,0],cnt=", "const s=CTRL.share[n]||[0,0],cnt=")
rep("k=Math.max(view.k,base*(g.a>30000?1.3:g.a>8000?2:3))", "k=Math.max(view.k,base*(g.a>3000?1.5:g.a>1000?2:4))")
rep("pri:s.a>30000?8:6.5", "pri:s.a>1500?8:6.5")
rep("fs*k*(s.a>30000?.9:.76)", "fs*k*(s.a>1500?.9:.76)")
rep("موقف اليمن", "موقف لبنان", 0)
rex(r'\n  <div class="mod"><h3>الكابلات البحرية <span class="tag">تقريبي</span></h3>.*?</div></div>`;', '`;')
rep("لا توجد بيانات استقبال فوق اليمن والبحر الأحمر حالياً.", "لا توجد بيانات استقبال فوق لبنان حالياً.")

# ------------------------------------------------------------------ demo data shown only in preview (EMBED=false), labelled DEMO
rex(r"const SAMPLE=\{\n.*?\n \]\};", """const SAMPLE={
 control:{},
 events:[
  {t:"air",title:"غارة على أطراف بلدة في قضاء بنت جبيل",lon:35.43,lat:33.13,h:1,place:"بنت جبيل · النبطية"},
  {t:"drone",title:"مسيّرة تستهدف سيارة على طريق في قضاء صور",lon:35.27,lat:33.25,fl:[35.16,33.06],h:3,place:"صور · الجنوب"},
  {t:"clash",title:"قصف مدفعي على أطراف بلدة الخيام",lon:35.61,lat:33.33,h:5,place:"الخيام · النبطية"},
  {t:"air",title:"غارة في البقاع الشمالي",lon:36.25,lat:34.1,h:9,place:"بعلبك الهرمل"},
  {t:"hum",title:"دخول قافلة مساعدات إلى الجنوب",lon:35.37,lat:33.56,h:14,place:"صيدا · الجنوب"},
  {t:"drone",title:"تحليق مسيّرة استطلاع فوق الضاحية الجنوبية",lon:35.51,lat:33.85,h:20,place:"الضاحية · جبل لبنان"},
  {t:"clash",title:"انتشار للجيش اللبناني جنوب الليطاني",lon:35.35,lat:33.2,h:30,place:"الجنوب"},
  {t:"air",title:"غارة على مرتفعات في إقليم التفاح",lon:35.5,lat:33.47,h:44,place:"النبطية"}
 ]};""")
rex(r"let NEWS=\[\n.*?\}\];", """let NEWS=[
 {u:1,s:"قناة إخبارية",m:4,h:"عيّنة: غارة على أطراف بلدة في جنوب لبنان"},
 {u:0,s:"جهة رسمية",m:23,h:"عيّنة: الجيش اللبناني يعزز انتشاره في منطقة جنوب الليطاني"},
 {u:0,s:"أمم متحدة",m:38,h:"عيّنة: اليونيفيل تدعو إلى الالتزام بالقرار 1701"},
 {u:0,s:"قناة إخبارية",m:75,h:"عيّنة: تقرير عن حركة النزوح والعودة في قرى الجنوب"},
 {u:0,s:"قناة إخبارية",m:160,h:"عيّنة: تحليل حول مسار المفاوضات وترتيبات الحدود"}];""")
rex(r"const FLIGHTS=\[\n.*?\];", "const FLIGHTS=[];")
rep("let BGZ=null;\nconst BHOME=[47.6,15.6],BXG2=[", "let BGZ=null;\nconst BHOME=[35.85,33.85],BXG2=[];const _BX2=[")
rep("const BXG=[['باب المندب',43.3,12.65],['البحر الأحمر',41.2,17.5],['خليج عدن',47,12.4],['بحر العرب',55,14.5],['الربع الخالي',50,20.5],['مضيق هرمز',56.4,26.5],['البحر العربي',55,14.5]];",
    "const BXG=[['البحر المتوسط',34.9,33.9],['الضاحية الجنوبية',35.51,33.85],['الضاحية',35.51,33.85],['جبل الشيخ',35.86,33.42],['مزارع شبعا',35.74,33.28],['إقليم التفاح',35.5,33.47],['البقاع الغربي',35.73,33.6],['الجنوب اللبناني',35.4,33.25]];")
rep("sea=g.n==='باب المندب'||/^(البحر|بحر|خليج|الربع)/.test(g.n)", "sea=/^(البحر|بحر)/.test(g.n)")
rex(r"const SOURCES=\[\n.*?\}\];", """const SOURCES=[
 {g:"الأخبار",n:"قائمة المصادر المعتمدة",d:"الحدث، العربية، الجزيرة، الشرق · قائمة مغلقة مع مرشحات سلامة الصياغة."},
 {g:"الاتصالات والإنترنت",n:"IODA · Georgia Tech",d:"رصد انقطاعات الإنترنت لكل دولة ومزوّد خدمة، شبه لحظي وواجهته مجانية."},
 {g:"الاتصالات والإنترنت",n:"Cloudflare Radar",d:"حركة الإنترنت والانقطاعات من شبكة Cloudflare العالمية."},
 {g:"الرصد الفضائي",n:"NASA FIRMS",d:"نقاط الحرائق والحرارة من أقمار VIIRS وMODIS خلال ساعات من الرصد."},
 {g:"الرصد الفضائي",n:"NASA Black Marble",d:"الإضاءة الليلية اليومية، تكشف انقطاع الكهرباء والنزوح."},
 {g:"الرصد الفضائي",n:"CelesTrak",d:"بيانات مدارات الأقمار الصناعية لحساب المرور فوق لبنان."},
 {g:"الرصد الفضائي",n:"Copernicus Sentinel",d:"صور أقمار أوروبية مجانية، بصرية ورادارية، كل بضعة أيام."},
 {g:"الجغرافيا",n:"OpenStreetMap · Natural Earth · AWS Terrain",d:"الحدود والمحافظات والطرق ونموذج الارتفاعات (التضاريس ومسار نهر الليطاني)."}];""")
rex(r"const SNR=\[\n.*?\}\];", "const SNR=[];")
rep("const FIRES=[[45.35,15.55],[45.7,15.4],[47.0,14.7],[48.6,15.9],[44.95,15.3],[43.0,14.9],[45.9,15.1],[49.3,14.6]];let FIRELIVE=false,FIREU='',FIRETOP='مأرب · شبوة';",
    "const FIRES=[[35.45,33.2],[35.55,33.25],[35.3,33.15],[36.2,34.0]];let FIRELIVE=false,FIREU='',FIRETOP='النبطية · الجنوب';")
line("const CABLES=", "const CABLES=[];")
line("const LANDS=", "const LANDS=[];")
line("const FRONTS=", "const FRONTS=[];")
line("const LANE=", "const LANE=[];")
rep('isp:[["YemenNet",89],["AdenNet",95],["أخرى",82]]', 'isp:[["Ogero",90],["Alfa / Touch",92],["أخرى",85]]')

# ------------------------------------------------------------------ remaining wording
for a, b in [("أجواء اليمن", "أجواء لبنان"), ("فوق اليمن", "فوق لبنان"), ("يقترب من اليمن", "يقترب من لبنان"),
             ("في اليمن", "في لبنان"), ("داخل الأجواء اليمنية", "داخل الأجواء اللبنانية"), ("عابرة حول اليمن", "عابرة حول لبنان"),
             ("مطارات اليمن اليوم", "مطارات لبنان اليوم"), ("الأوقات بتوقيت اليمن", "الأوقات بتوقيت بيروت"),
             ("'اليمن · الموقع غير محدد'", "'لبنان · الموقع غير محدد'")]:
    if a in s: s = s.replace(a, b)

# ------------------------------------------------------------------ flights layer (free adsb.lol feed): Israeli military aircraft are shown here only
rep("j.ac.filter(a=>a.k!=='mil'&&(", "j.ac.filter(a=>(")   # the Lebanon feed already keeps only Israeli military; coalition and anything inside the Kingdom are dropped server-side
rep('const AK={civ:"تجاري",cargo:"شحن جوي",mil:"عسكري / دورية"};', 'const AK={civ:"تجاري",cargo:"شحن جوي",mil:"عسكري إسرائيلي"};')
rep("فوق الأجواء لبنانية", "فوق الأجواء اللبنانية", 2)
rep("طائرات حقيقية فوق لبنان والبحر الأحمر", "طائرات حقيقية فوق لبنان وشرق المتوسط")
rex(r"شبكات الاستقبال المجانية لا تملك محطات تقريباً في لبنان[^<]*الطائرات المدنية التي تُلتقط فعلاً\. الطائرات العسكرية لا تُعرض\.",
    "تظهر هنا فقط الطائرات التي تبث إشارتها وتلتقطها شبكة الاستقبال المجتمعية. معظم الطائرات الحربية والمسيّرات الإسرائيلية تطفئ إشارتها، فغيابها عن الخريطة لا يعني أنها غير موجودة.")
rep("<h3>لا توجد تغطية استقبال حالياً فوق لبنان</h3>", "<h3>لا توجد طائرات ملتقطة حالياً فوق لبنان</h3>")
# Beirut airport: arrivals / departures logged from the same free feed (fetch_flights.py -> airports.json), times in Beirut time
rep("const APMAIN=['OYSN','OYAA','OYSY','OYRN','OYSQ'];", "const APMAIN=['OLBA'];")
rep("<p class=\"evsrc\"><b>المصدر</b> Flightradar24 · الأوقات بتوقيت بيروت · آخر تحديث ${agoM(AP.updated)}<br>تظهر الرحلات التي تبث إشارتها فقط.</p>",
    "<p class=\"evsrc\"><b>المصدر</b> adsb.lol (شبكة استقبال مجتمعية) · الأوقات بتوقيت بيروت · آخر تحديث ${agoM(AP.updated)}<br>تُرصد الرحلة عند إقلاعها أو هبوطها قرب المطار، ومن وإلى بحسب جدول رحلتها المسجّل. تظهر فقط الرحلات التي تبث إشارتها.</p>")
rep("const yK=t=>t?new Date(Date.parse(t)+108e5).toISOString().slice(0,10):'',yT=t=>t?new Date(Date.parse(t)+108e5).toISOString().slice(11,16):'--:--',",
    "const yK=t=>t?new Date(t).toLocaleDateString('en-CA',{timeZone:'Asia/Beirut'}):'',yT=t=>t?new Date(t).toLocaleTimeString('en-GB',{timeZone:'Asia/Beirut',hour:'2-digit',minute:'2-digit',hour12:false}):'--:--',")
rep("const AL={IYE:'اليمنية',", "const AL={MEA:'طيران الشرق الأوسط',PGT:'بيغاسوس',AFR:'الفرنسية',DLH:'لوفتهانزا',AEE:'إيجه',IAW:'العراقية',CYP:'القبرصية',MSC:'إير القاهرة',IYE:'اليمنية',")

# ------------------------------------------------------------------ occupation positions: only from the dashboard, each with a named source
rep('data-idf="${esc(q.n)}">', 'data-idf="${esc(q.n)}"><title>${esc(q.n+" · "+(q.d||"")+" · المصدر: "+(q.s||""))}</title>')
rep("function refreshAll(){", "async function occLoad(){if(!EMBED)return;try{const r=await fetch('data/occupation.json?t='+Date.now(),{cache:'no-store'});if(!r.ok)return;const j=await r.json();ZONE.idf=(j.items||[]).filter(x=>x&&x.n&&Array.isArray(x.p)).map(x=>({n:x.n,p:x.p,d:x.d,s:x.s}));draw()}catch(_){}}\nfunction refreshAll(){try{occLoad()}catch(_){}")
rep("newsLoad();if(EMBED)setInterval(newsLoad,10000);", "newsLoad();if(EMBED)setInterval(newsLoad,10000);occLoad();if(EMBED)setInterval(occLoad,300000);")


# ------------------------------------------------------------------ Israeli-occupied area (blue): traced from Annahar's published map, approximate, dated, with its named source
rep("if(lay.zones)g+=ZONE.idf.map(", "if(lay.zones)g+=ZONE.idf.map(")   # no separate outline: the occupied area is the clipped blue zone itself and merges with the real Lebanon border
rep(".litani{", ".occa{fill:#3b82f6;fill-opacity:.03;stroke:#60a5fa;stroke-width:1.6px;stroke-opacity:.95;vector-effect:non-scaling-stroke;stroke-linejoin:round}.litani{")
rep("const ZONE={", "const OCCA=" + J(OCCA) + ";\nconst ZONE={")

# ------------------------------------------------------------------ road status (closed / slow / reopened): dashboard-entered, each with a named source
rep('transform="rotate(45 ${x} ${y})"/></g>`}).join(\'\');',
    'transform="rotate(45 ${x} ${y})"/></g>`}).join(\'\');\n if(lay.roads&&RSTAT.length)g+=RSTAT.map(q=>{const [x,y]=P(q.p[0],q.p[1]),z=3.2/SQ(k),c=q.st===\'closed\'?\'#ef4444\':q.st===\'slow\'?\'#f59e0b\':\'#22c55e\',w={closed:\'مقطوع\',slow:\'حركة بطيئة\',open:\'أُعيد فتحه\'}[q.st];return `<g class="rst" data-rst="${esc(q.n)}"><title>${esc(q.n+\' · \'+w+\' · \'+(q.d||\'\')+\' · المصدر: \'+(q.s||\'\'))}</title><circle cx="${x}" cy="${y}" r="${z*2.4}" fill="none" stroke="${c}" stroke-opacity=".5" stroke-width="1" vector-effect="non-scaling-stroke"/><circle cx="${x}" cy="${y}" r="${z}" fill="${c}" stroke="#000" stroke-width=".8" vector-effect="non-scaling-stroke"/>${q.st===\'closed\'?`<path d="M${x-z*.6} ${y} H${x+z*.6}" stroke="#fff" stroke-width="1.4" vector-effect="non-scaling-stroke"/>`:\'\'}</g>`}).join(\'\');')
rep("async function occLoad(){", "let RSTAT=[];async function rstLoad(){if(!EMBED)return;try{const r=await fetch('data/roadstatus.json?t='+Date.now(),{cache:'no-store'});if(!r.ok)return;const j=await r.json();RSTAT=(j.items||[]).filter(x=>x&&x.n&&Array.isArray(x.p)&&['closed','slow','open'].includes(x.st));draw()}catch(_){}}\nasync function occLoad(){")
rep("function refreshAll(){try{occLoad()}catch(_){}", "function refreshAll(){try{occLoad()}catch(_){}try{rstLoad()}catch(_){}")
rep("occLoad();if(EMBED)setInterval(occLoad,300000);", "occLoad();if(EMBED)setInterval(occLoad,300000);rstLoad();if(EMBED)setInterval(rstLoad,120000);")

# ------------------------------------------------------------------ OSM road network: add the secondary tier (thinner) next to trunk/primary
rep("r.c==='t'?'rt':'rp'", "r.c==='t'?'rt':r.c==='s'?'rs':'rp'")
rep(".rp{stroke:#b89a58;stroke-width:1;opacity:.5}", ".rp{stroke:#b89a58;stroke-width:1;opacity:.5}.rs{stroke:#8f7a52;stroke-width:.7;opacity:.4}")

# ------------------------------------------------------------------ Lebanon: same platform as Yemen; the demo values never appear as if live
# no sample headlines on the live page (samples stay only in the non-live preview)
rep("let TKQ=[],tkI=-1,tkT=0;", "if(EMBED)NEWS=[];\nlet TKQ=[],tkI=-1,tkT=0;")
# no invented heat points
rep("const FIRES=[[35.45,33.2],[35.55,33.25],[35.3,33.15],[36.2,34.0]];", "const FIRES=[];")
# the roads layer had no label / icon in the layer drawer
rep("const NM={nlight:", "const NM={roads:'الطرق',nlight:")
rep("const GR=[['من الفضاء',['hires','nlight','tcolor']],['الميدان',['zones','terrain','roads','events','track','fires','cities','rings']]", "IC.roads='<path d=\"M5 21L9 3M19 21L15 3M12 5v3M12 11v3M12 17v3\"/>';\n const GR=[['من الفضاء',['hires','nlight','tcolor']],['الميدان',['zones','terrain','roads','events','track','fires','cities','rings']]")
# indicators without a live Lebanon feed yet read "N/A", never a demo number
rep("[NET.now+'%','الإنترنت',NETLIVE?1:0]", "[(EMBED&&!NETLIVE)?'—':NET.now+'%','الإنترنت',NETLIVE?1:(EMBED?2:0)]")
rep("[FIRES.length,'نقاط حرارية',FIRELIVE?1:0]", "[(EMBED&&!FIRELIVE)?'—':FIRES.length,'نقاط حرارية',FIRELIVE?1:(EMBED?2:0)]")
# area-tab modules that would show invented numbers on the live page are hidden until their feed is live
rep(" $('pane').innerHTML=h;", " if(EMBED){const d=document.createElement('div');d.innerHTML=h;d.querySelectorAll('.mod').forEach(m=>{const t=((m.querySelector('h3')||{}).textContent||'').trim();if((/^الإنترنت/.test(t)&&!NETLIVE)||(/^الرصد الحراري/.test(t)&&!FIRELIVE))m.remove()});h=d.innerHTML}\n $('pane').innerHTML=h;")

# ------------------------------------------------------------------ Lebanon event type: protests / unrest (the main street news now), with its own icon
rep('hum:{n:"إنساني",c:"#e5e7eb"}};', 'hum:{n:"إنساني",c:"#e5e7eb"},unrest:{n:"احتجاج واضطراب",c:"#f472b6"},road:{n:"قطع طرق",c:"#fb923c"},doc:{n:"تقرير / تحقيق",c:"#94a3b8"},fire:{n:"حريق وتخريب",c:"#ef4444"},blast:{n:"نسف وتفجير",c:"#f59e0b"},mov:{n:"تحرك قوات إسرائيلية",c:"#38bdf8"},ord:{n:"ذخائر وعبوات",c:"#a3e635"},evac:{n:"إنذار إخلاء",c:"#f472b6"}};')
rep('hum:"مساعدات وإغاثة ومعاناة المدنيين"}', 'hum:"مساعدات وإغاثة ومعاناة المدنيين",unrest:"مظاهرات ومواجهات مع القوى الأمنية",road:"إغلاق طرق وجسور وأوتوسترادات",doc:"تقارير وتحقيقات وقرارات قضائية: ليست هجوماً",fire:"حرائق وإحراق وتخريب ممتلكات",blast:"نسف وتفجير منازل وجسور ومنشآت",mov:"تحرك دبابات وآليات وجنود إسرائيليين",ord:"العثور على ذخائر وقذائف وعبوات وتفكيكها",evac:"تحذيرات وأوامر إخلاء لسكان مبانٍ أو بلدات (تسبق عادةً ضربة)"}')
rep("air:\"غارات التحالف والطيران الحربي\"", "air:\"غارات الطيران الحربي\"")
rep("const EW={air:1.5,drone:2,sea:2,clash:1,hum:0}", "const EW={air:1.5,drone:2,sea:2,clash:1,hum:0,unrest:.5,road:.7,doc:0,fire:.6,blast:1,mov:.8,ord:.3,evac:.8}")
rep(" gen:{n:'حدث',", " prt:{n:'احتجاج واضطراب',c:'#f472b6',s:'sq',d:'مظاهرات وقطع طرق وإطلاق مفرقعات ومواجهات مع القوى الأمنية',g:'<g fill=\"#fff\"><circle cx=\"6.5\" cy=\"6.5\" r=\"2.2\"/><circle cx=\"12\" cy=\"5\" r=\"2.2\"/><circle cx=\"17.5\" cy=\"6.5\" r=\"2.2\"/><path d=\"M3 17.5c0-3.4 1.6-5.4 3.5-5.4s3.5 2 3.5 5.4zM8.5 17.5c0-3.4 1.6-5.4 3.5-5.4s3.5 2 3.5 5.4zM14 17.5c0-3.4 1.6-5.4 3.5-5.4s3.5 2 3.5 5.4z\"/></g>'},\n gen:{n:'حدث',")
rep("const EVCIV=", "EVR.unshift([/./,'prt',['unrest']]);\nconst EVCIV=")
ICON_RBK = """ rbk:{n:'قطع طرق',c:'#fb923c',s:'sq',d:'إغلاق طرق وجسور وأوتوسترادات (حواجز بشرية أو إطارات أو سواتر)',g:'<g><rect x="3" y="9" width="18" height="4.2" rx=".8" fill="#fff"/><path d="M6.5 9l-2 4.2M11.5 9l-2 4.2M16.5 9l-2 4.2M21 9.6l-1.4 3.6" stroke="#c2410c" stroke-width="1.7"/><rect x="4.2" y="13.2" width="2.2" height="6.3" fill="#fff"/><rect x="17.6" y="13.2" width="2.2" height="6.3" fill="#fff"/></g>'},
 gen:{n:'حدث',"""
ICON_RBK = ICON_RBK.replace(" gen:{n:'حدث',", """ frm:{n:'حريق وتخريب',c:'#ef4444',s:'sq',d:'حرائق وإحراق وتخريب ممتلكات',g:'<path d=\"M12 3c.6 3-2.8 4.6-2.8 8a3 3 0 0 0 1.4 2.6c-.2-1.5.7-2.6 1.6-3.4.2 1.6 2.6 2.4 2.6 4.8a3.3 3.3 0 0 1-6.6 0c-1.6-.9-2.5-2.4-2.5-4.2C5.7 7.4 10 6 12 3z\" fill=\"#fff\"/>'},\n bls:{n:'نسف وتفجير',c:'#f59e0b',s:'sq',d:'نسف وتفجير منازل وجسور ومنشآت',g:'<path d=\"M12 2.5l2 5 5-2-2 5 5 2-5 2 2 5-5-2-2 5-2-5-5 2 2-5-5-2 5-2-2-5 5 2z\" fill=\"#fff\"/>'},\n mvf:{n:'تحرك قوات إسرائيلية',c:'#38bdf8',s:'sq',d:'تحرك دبابات وآليات وجنود إسرائيليين',g:'<g fill=\"#fff\"><rect x=\"3\" y=\"13\" width=\"18\" height=\"5\" rx=\"2.5\"/><path d=\"M7 13v-3h8l2 3z\"/><rect x=\"14\" y=\"8.2\" width=\"8\" height=\"1.8\"/></g>'},\n ord:{n:'ذخائر وعبوات',c:'#a3e635',s:'sq',d:'العثور على ذخائر وقذائف وعبوات وتفكيكها',g:'<g fill=\"#fff\"><path d=\"M12 3c2.2 2 3 4.3 3 7v9H9v-9c0-2.7 .8-5 3-7z\"/><rect x=\"8\" y=\"19.5\" width=\"8\" height=\"1.8\" rx=\".6\"/></g>'},\n doc:{n:'تقرير / تحقيق',c:'#94a3b8',s:'sq',d:'تقارير وتحقيقات وقرارات قضائية: ليست هجوماً',g:'<g><path d=\"M6 3h8l4 4v14H6z\" fill=\"#fff\"/><path d=\"M14 3v4h4\" fill=\"#cbd5e1\"/><path d=\"M8.5 11h7M8.5 14h7M8.5 17h4.5\" stroke=\"#475569\" stroke-width=\"1.4\"/></g>'},\n gen:{n:'حدث',""")
ICON_RBK = ICON_RBK.replace(" gen:{n:'حدث',", """ evc:{n:'إنذار إخلاء',c:'#f472b6',s:'tr',d:'تحذير أو أمر إخلاء لسكان مبنى أو بلدة، يسبق عادةً ضربة',g:'<path d=\"M12 4.5v8.5\" stroke=\"#fff\" stroke-width=\"2.6\" stroke-linecap=\"round\"/><circle cx=\"12\" cy=\"17.6\" r=\"1.7\" fill=\"#fff\"/>'},
 gen:{n:'حدث',""", 1)
rep(" gen:{n:'حدث',", ICON_RBK)
rep("const EVCIV=", "EVR.unshift([/./,'rbk',['road']]);\nEVR.unshift([/./,'doc',['doc']]);\nEVR.unshift([/./,'frm',['fire']]);\nEVR.unshift([/./,'bls',['blast']]);\nEVR.unshift([/./,'mvf',['mov']]);\nEVR.unshift([/./,'ord',['ord']]);\nEVR.unshift([/./,'evc',['evac']]);\nconst EVCIV=")

# Lebanon has no news.json (only breaking.json): do not request a file that does not exist on every refresh
rep("gj('data/breaking.json'),gj('data/news.json')", "gj('data/breaking.json'),Promise.resolve({items:[]})")

# no early-warning / all-clear feed exists for Lebanon: the auto-follow layer is renamed so it does not promise alerts
rep("track:'تتبّع الإنذارات'", "track:'تتبّع تلقائي'")

open(OUT, "w", encoding="utf-8").write(s)
left = sorted(set(re.findall(r"[^\s\"'<>`]{0,12}(?:اليمن|صنعاء|الحوثي|عدن|مأرب|باب المندب)[^\s\"'<>`]{0,12}", s)))
print("wrote", OUT, len(s.encode()) // 1024, "KB")
print("remaining Yemen words:", len(left)); [print("  ", w) for w in left[:60]]
