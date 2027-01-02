#!/usr/bin/env python3
"""Build countries/iran/index.html from the Yemen template (countries/yemen/index.html). Same method as Lebanon:
every change is an exact, checked replacement, so a template change that breaks an assumption stops the build.
Iran is a NEUTRAL monitoring room (owner, 15 Dec 2026): no control zones, no faction colours, no coalition / Houthi / Saudi-alert parts.
Run after build_page_geo.py:  python3 countries/iran/build/make_page.py"""
import json, os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
SRC = os.path.join(ROOT, "countries/yemen/index.html")
OUT = os.path.join(ROOT, "countries/iran/index.html")
G = json.load(open(os.path.join(HERE, "geo_ir_page.json"), encoding="utf-8"))
s = open(SRC, encoding="utf-8").read()
J = lambda o: json.dumps(o, ensure_ascii=False, separators=(",", ":"))

def rep(old, new, n=1):
    global s
    c = s.count(old)
    if (n and c != n) or (not n and c < 1): sys.exit(f"template mismatch ({c} found, {n or '>=1'} expected): {old[:100]!r}")
    s = s.replace(old, new)
def rex(pat, new, n=1, flags=re.S):
    global s
    m = re.findall(pat, s, flags)
    if len(m) != n: sys.exit(f"template mismatch ({len(m)} found, {n} expected): /{pat[:100]}/")
    s = re.sub(pat, lambda _: new, s, flags=flags)
def line(prefix, new): rex(r"(?m)^" + re.escape(prefix) + r".*$", new, flags=0)

# ---------------------------------------------------------------- head / header
DESC = "خريطة إيران التفاعلية من خرائط رقبان: رصد محايد للأحداث العسكرية والأمنية والداخلية، من مصادر إعلامية موثوقة، على مدار الساعة."
rep("<title>خرائط رقبان | اليمن · RQBAN MAPS</title>", "<title>خرائط رقبان | إيران · RQBAN MAPS</title>")
_i, _j = s.index("<!--seo-->"), s.index("<!--/seo-->") + len("<!--/seo-->\n")
s = s[:_i] + ('<!--seo-->\n<meta name="description" content="%s">\n<link rel="canonical" href="https://rqban.app/iran/">\n<meta property="og:type" content="website">\n<meta property="og:site_name" content="خرائط رقبان">\n<meta property="og:locale" content="ar_SA">\n<meta property="og:title" content="خرائط رقبان | إيران">\n<meta property="og:description" content="%s">\n<meta property="og:url" content="https://rqban.app/iran/">\n<meta property="og:image" content="https://rqban.app/icon-512-v2.png">\n<meta name="twitter:card" content="summary">\n<meta name="twitter:title" content="خرائط رقبان | إيران">\n<meta name="twitter:description" content="%s">\n<!--/seo-->\n' % (DESC, DESC, DESC)) + s[_j:]
line('<meta name="claude:search"', '<meta name="claude:search" content="RQBAN MAPS: dark neutral-monitoring map of Iran with events from trusted sources, provinces, cities and key facilities.">')
rep("var pg=/\\/yemen(\\/|$)/.test(location.pathname)?'yemen':'home';", "var pg=/\\/iran(\\/|$)/.test(location.pathname)?'iran':'home';")
rep("// YEMEN THEATER", "// IRAN THEATER")
rep("<h1>غرفة عمليات اليمن</h1>", "<h1>غرفة رصد إيران</h1>")
rep('<span><i></i>ADS-B</span><span><i></i>AIS</span>', '')
rex(r' <button class="sbtn shwb" id="shwb".*?</button>\n', "\n")
rep('aria-label="خريطة اليمن ومناطق السيطرة"', 'aria-label="خريطة إيران"')
rep('title="عرض اليمن كاملاً (0)"', 'title="عرض إيران كاملاً (0)"')
rex(r'<image id="terr" href="data:image/webp;base64,[^"]+"[^>]*/>', '<image id="terr" href="' + G["terr"]["uri"] + '" x="0" y="0" width="1" height="1" preserveAspectRatio="none"/>')
rex(r'<g id="tcn">.*?</g>', '<g id="tcn"></g>')

# ---------------------------------------------------------------- geography
line("const GEO=", "const GEO=" + J(G["GEO"]) + ";")
line("const AR=", "const AR=" + J(G["AR"]) + ";")
line("const CITIES=", "const CITIES=" + J(G["CITIES"]) + ";")
line("const TERR=", "const TERR=" + J(G["TERR"]) + ";")
rex(r"const CTRL=.*", "const CTRL=" + J(G["CTRL"]) + ";\nconst ZONE={litani:[],idf:[]};", flags=0)
rep("const c=Math.floor((lon-41)*TERR.egr),r=Math.floor((19-lat)*TERR.egr)", "const c=Math.floor((lon-TERR.ex0)*TERR.egr),r=Math.floor((TERR.ey1-lat)*TERR.egr)")
rep("LAT0=Math.cos(15*Math.PI/180)", "LAT0=Math.cos(32.5*Math.PI/180)")
rep("const X0=41.2,Y1=19.6,S=W0/(55.2-X0);", "const X0=43.2,Y1=40.3,S=W0/(64.2-X0);")
rep("const H0=(Y1-11.4)*S/LAT0;\nconst BOX=[24.5,-1.5,72.4,32.6];", "const H0=(Y1-24.3)*S/LAT0;\nconst BOX=[38.5,22,69,42.5];")
rep("const YE_BB=[41.8,12,54.6,19.1];", "const YE_BB=[44.0,25.0,63.4,39.8];")
rep(",[e,f]=P(34.4,32.3),[g,h]=P(60,12),sa=Math.min(r.width/(g-e),r.height/(h-f));return Math.min(cov,sa)}", ";return Math.min(cov,base)}")
rep("const [x1,y1]=P(41.8,19.1),[x2,y2]=P(54.8,12.0)", "const [x1,y1]=P(44.0,39.9),[x2,y2]=P(63.4,25.0)")
rep("for(let x=BOX?25:42;x<=(BOX?72:55);x++){", "for(let x=40;x<=66;x+=2){")
rep("for(let y=BOX?-1:12;y<=(BOX?32:19);y++){", "for(let y=24;y<=40;y+=2){")
_sea = [("الخليج العربي", 51.5, 27.4), ("خليج عُمان", 58.0, 24.9), ("بحر قزوين", 51.0, 38.2), ("العراق", 44.0, 33.6), ("تركيا", 43.8, 38.6), ("أذربيجان", 47.9, 39.6), ("تركمانستان", 58.5, 38.8), ("أفغانستان", 62.3, 34.3), ("باكستان", 62.6, 28.6), ("السعودية", 46.0, 26.8), ("الإمارات", 54.5, 24.5), ("عُمان", 57.2, 24.6)]
rex(r'g\+=`<text class="sea" x="\$\{P\(40\.6,16\.2\)\[0\]\}".*?`;',
    "g+=`" + "".join('<text class="sea" x="${P(%s,%s)[0]}" y="${P(0,%s)[1]}" font-size="${f11}">%s</text>' % (x, y, y, n) for n, x, y in _sea) + "`;")
rep("const gibsU=k=>{const o=GIBS[k],w=k==='night'?1600:1800;", "const gibsU=k=>{const o=GIBS[k],w=k==='night'?1500:1700;")
rep("BBOX=11.5,41.2,19.6,55.2&amp;WIDTH=${w}&amp;HEIGHT=${Math.round(w*8.1/14)}", "BBOX=24.3,43.2,40.3,64.2&amp;WIDTH=${w}&amp;HEIGHT=${Math.round(w*16/21)}")
rep("function gibsImg(k){const [x0,y0]=P(41.2,19.6),[x1,y1]=P(55.2,11.5);", "function gibsImg(k){const [x0,y0]=P(43.2,40.3),[x1,y1]=P(64.2,24.3);")
rep("aS=alt(15.35,44.21,sn)", "aS=alt(35.69,51.39,sn)")
rep("riseSet(15.35,44.21,now)", "riseSet(35.69,51.39,now)")
rep("const [cx0,cy0]=P(44.21,15.35)", "const [cx0,cy0]=P(51.39,35.69)")
rep("g+=[200,400,600,800].map(r=>", "g+=[250,500,750,1000].map(r=>")
rep("'صنعاء الآن'", "'طهران الآن'")
rep("<span>صنعاء الآن</span>", "<span>طهران الآن</span>")
rep("const BXG=[['باب المندب',43.3,12.65],['البحر الأحمر',41.2,17.5],['خليج عدن',47,12.4],['بحر العرب',55,14.5],['الربع الخالي',50,20.5],['مضيق هرمز',56.4,26.5],['البحر العربي',55,14.5]];",
    "const BXG=[['مضيق هرمز',56.4,26.5],['الخليج العربي',51.5,27.4],['خليج عُمان',58,24.9],['بحر قزوين',51,38.2],['بحر العرب',60,23]];")
rex(r"let BGZ=null;\nconst BHOME=\[47\.6,15\.6\],BXG2=\[.*?\];", "let BGZ=null;\nconst BHOME=[53.5,32.5],BXG2=[];")
rep("sea=g.n==='باب المندب'||/^(البحر|بحر|خليج|الربع)/.test(g.n)", "sea=g.n==='مضيق هرمز'||/^(البحر|بحر|خليج|الخليج)/.test(g.n)")

# ---------------------------------------------------------------- features that do not apply are switched off, not deleted
rep("const EMBED=!/claude|frame/.test(location.hostname);", "const EMBED=!/claude|frame/.test(location.hostname);\nconst FEAT={coal:0,show:0,cd:0,ships:0,uk:1,flights:0,airports:0,trn:1};")
for fn, k in [("async function coalPoll(first){", "coal"), ("async function cdPoll(first){", "cd"), ("function cdStart(){", "cd"), ("async function ukLoad(){", "uk"),
              ("async function fltLoad(){", "flights"), ("async function apLoad(){", "airports"), ("async function trnLoad(){", "trn"),
              ("async function shipLoad(){", "ships"), ("async function showRun(){", "show"), ("function showPre(){", "show")]:
    rep(fn, fn + f"if(!FEAT.{k})return;")
rex(r"const JETIMG='data:image/webp;base64,[^']*';", "const JETIMG='';")
rex(r"const JETSND='data:audio/mpeg;base64,[^']*';", "const JETSND='';")
rep("lay={roads:true,nlight:false,tcolor:false,zones:true,terrain:true,events:true,night:true,gps:true,fires:true,cables:true,sats:true,rings:false,track:true,cities:true,lane:true,flights:true,ships:true,ukmto:true,airports:true,hires:true};",
    "lay={nlight:false,tcolor:false,zones:false,terrain:false,events:true,night:true,gps:true,fires:true,cables:false,sats:true,rings:false,track:true,cities:true,lane:false,flights:false,ships:false,ukmto:true,airports:false,hires:true};")
rep("const NM={nlight:'أضواء المدن ليلاً',tcolor:'صورة فضائية يومية',zones:'السيطرة',terrain:'التضاريس',events:'الأحداث',fires:'رصد حراري',cities:'المدن',track:'تتبّع الإنذارات',rings:'المسافات',flights:'الطيران',ships:'السفن',lane:'ممر الملاحة',sats:'أقمار صناعية',night:'الليل والنهار',gps:'تشويش GPS',cables:'كابلات بحرية',ukmto:'حوادث بحرية · UKMTO',airports:'المطارات اليمنية',hires:'صورة عالية الدقة عند التقريب'};",
    "const NM={nlight:'أضواء المدن ليلاً',tcolor:'صورة فضائية يومية',events:'الأحداث',fires:'رصد حراري',cities:'المدن',track:'تتبّع تلقائي',rings:'المسافات',sats:'أقمار صناعية',night:'الليل والنهار',gps:'تشويش GPS',ukmto:'حوادث الملاحة المؤكدة · UKMTO',hires:'صورة عالية الدقة عند التقريب'};")
rep("const GR=[['من الفضاء',['hires','nlight','tcolor']],['الميدان',['zones','terrain','roads','events','track','fires','cities','rings']],['الأجواء والبحر',['flights','airports','ships','ukmto','lane','sats']],['البيئة والاتصالات',['night','gps','cables']]];",
    "const GR=[['من الفضاء',['hires','nlight','tcolor']],['الميدان',['events','track','fires','cities','rings']],['البحر',['ukmto']],['الفضاء',['sats']],['البيئة والاتصالات',['night','gps']]];")

# ---------------------------------------------------------------- neutral room: no control zones, no faction colours
rep("const GS=CTRL.gstat,TOT=CTRL.total,TA=TOT.hou+TOT.gov,PH=+(TOT.hou/TA*100).toFixed(1),PG=+(100-PH).toFixed(1);", "const GS=CTRL.gstat,TOT=CTRL.total,TA=TOT.gov||1,PH=0,PG=100;")
rex(r"function balHTML\(\)\{[^\n]*\n[^\n]*\n(?=function govTable)", "function balHTML(){return ''}\n")
rex(r"function govTable\(\)\{[^\n]*",
    "function govTable(){return '<div class=\"gtab\">'+Object.entries(CTRL.share).sort((a,b)=>GS[b[0]].a-GS[a[0]].a).map(([n,s],i)=>`<button data-gv=\"${esc(n)}\" class=\"${sel===n?'on':''}\"><span class=\"gx\">${String(i+1).padStart(2,'0')}</span><span class=\"gn\">${esc(AR[n]||n)}<small>${kk(GS[n].a)} كم</small></span></button>`).join('')+'</div>'}", flags=0)
rex(r'<div class="gpb"><i class="g"></i><i class="h"></i></div><div class="gpr">.*?</span></div>`;', '`;')
rep("const [gi,hi]=$('gpc').querySelectorAll('.gpb i');gi.style.width=s[1]+'%';hi.style.width=s[0]+'%'", "0")
rex(r"\$\('info'\)\.innerHTML=`<h2>\$\{esc\(AR\[n\]\|\|n\)\}.*?</p>`;",
    "$('info').innerHTML=`<h2>${esc(AR[n]||n)}<span class=\"mono\" style=\"color:var(--dim)\">${esc(n)}</span></h2><p style=\"color:var(--dim);margin:8px 0 0;line-height:1.6\">المساحة: <span class=\"mono\">${kk(GS[n].a)}</span> كم² · أحداث داخل المحافظة: <span class=\"mono\">${cnt}</span></p>`;")
rep("const sideAt=(lon,lat)=>inside({lon,lat},CTRL.hou)?'hou':inside({lon,lat},CTRL.gov)?'gov':null;", "const sideAt=(lon,lat)=>null;")
rep('<br><span class="mono" style="color:var(--dim);font-size:11px">${s[0]}% / ${s[1]}%</span>', '')
line("const FAC=", 'const FAC={hou:{n:"",c:"#888"},gov:{n:"",c:"#888"},stc:{n:"",c:"#f59e0b"},aq:{n:"",c:"#a855f7"},con:{n:"",c:"url(#hatch)"}};')
rep("const FLG=PXF((x,y)=>y<2?'#e11d2e':y<4?'#f1f5f3':'#3b403e','علم اليمن'),", "const FLG=PXF((x,y)=>y<2?'#239f40':y<4?'#f1f5f3':'#da0000','علم إيران'),")
rep("h+=lgSec('◩','السيطرة الميدانية',lgItem(LGS.zone(FAC.hou.c),FAC.hou.n,'حسب الخريطة المرجعية المعتمدة','zones','.cz')+lgItem(LGS.zone(FAC.gov.c),FAC.gov.n,'','zones','.cz'));", "")
rex(r'<div class="mod"><h3>السيطرة حسب المحافظة <span class="tag rl">الخريطة المرجعية</span></h3>\$\{govTable\(\)\}<div class="srcn">[^<]*</div></div>',
    '<div class="mod"><h3>المحافظات</h3>${govTable()}<div class="srcn">مرتبة من الأكبر مساحةً · اضغط على أي محافظة لعرضها على الخريطة</div></div>')
rep("k=Math.max(view.k,base*(g.a>30000?1.3:g.a>8000?2:3))", "k=Math.max(view.k,base*(g.a>60000?1.3:g.a>20000?2:3))")
# ---------------------------------------------------------------- stubs: no demo values on the live page
rex(r"const SAMPLE=\{\n.*?\n \]\};", "const SAMPLE={\n control:{},\n events:[]};")
rex(r"let NEWS=\[\n.*?\}\];", "let NEWS=[];")
rex(r"const FLIGHTS=\[\n.*?\];", "const FLIGHTS=[];")
rex(r"const SOURCES=\[\n.*?\}\];", """const SOURCES=[
 {g:"الأخبار",n:"قائمة المصادر المعتمدة",d:"قنوات إخبارية غير إيرانية رسمية، قائمة مغلقة مع مرشحات سلامة الصياغة. الإعلام الرسمي الإيراني غير مستخدم."},
 {g:"الرصد الفضائي",n:"NASA FIRMS",d:"نقاط الحرائق والحرارة من أقمار VIIRS وMODIS."},
 {g:"الرصد الفضائي",n:"NASA Black Marble",d:"الإضاءة الليلية اليومية."},
 {g:"الجغرافيا",n:"Natural Earth",d:"حدود إيران ومحافظاتها ومدنها (بيانات مفتوحة). مواقع المنشآت تقريبية."}];""")
rex(r"const SNR=\[\n.*?\}\];", "const SNR=[];")
for nm in ["CABLES", "LANDS", "FRONTS", "LANE"]: line("const %s=" % nm, "const %s=[];" % nm)
rep("const FIRES=[[45.35,15.55],[45.7,15.4],[47.0,14.7],[48.6,15.9],[44.95,15.3],[43.0,14.9],[45.9,15.1],[49.3,14.6]];let FIRELIVE=false,FIREU='',FIRETOP='مأرب · شبوة';", "const FIRES=[];let FIRELIVE=false,FIREU='',FIRETOP='';")
rep("let TKQ=[],tkI=-1,tkT=0;", "if(EMBED)NEWS=[];\nlet TKQ=[],tkI=-1,tkT=0;")
rep("gj('data/breaking.json'),gj('data/news.json')", "gj('data/breaking.json'),Promise.resolve({items:[]})")
rep("[NET.now+'%','الإنترنت',NETLIVE?1:0]", "[(EMBED&&!NETLIVE)?'—':NET.now+'%','الإنترنت',NETLIVE?1:(EMBED?2:0)]")
rep("[FIRES.length,'نقاط حرارية',FIRELIVE?1:0]", "[(EMBED&&!FIRELIVE)?'—':FIRES.length,'نقاط حرارية',FIRELIVE?1:(EMBED?2:0)]")


# ---------------------------------------------------------------- Show 2 never runs here; tabs / indicators of Yemen-only feeds
rep("if(/lebanon/i.test(location.pathname))return false;return SHOW2_LIVE", "if(/lebanon|iran/i.test(location.pathname))return false;return SHOW2_LIVE")
rep(",flights:['الطيران',FLIGHTS.length],ships:['الملاحة',SHIPS.length||UK.length||''],tv:['البث',''],coal:['التحالف',''],", ",ships:['الملاحة · هرمز',UK.length||''],tv:['البث',''],")
rep("[FLIGHTS.length,'طائرة',FLTLIVE?1:0],", "")
rep("[TRN?Math.round(TRN.avg7):'—','عبور باب المندب/يوم',TRN?1:0],", "[TRN?Math.round(TRN.avg7):'—','عبور هرمز/يوم',TRN?1:0],")
rep("const CI=['ev','net','gps','fire','fl','sat','st',", "const CI=['ev','net','gps','fire','sat','st',")
rep("⚠ حدود السيطرة حسب الخريطة المرجعية المعتمدة. الأحداث والحركة والمؤشرات المعلّمة DEMO عيّنات للعرض.", "⚠ رصد محايد: الأحداث والمؤشرات المعلّمة DEMO عيّنات للعرض فقط.")
rep("h+=lgSec('⚠','إنذارات الدفاع المدني · السعودية',", "if(FEAT.cd)h+=lgSec('⚠','إنذارات الدفاع المدني · السعودية',")
# the sea legend stays (Hormuz watch)
for a, b in [("أجواء اليمن", "أجواء إيران"), ("فوق اليمن", "فوق إيران"), ("في اليمن", "في إيران"), ("موقف اليمن", "موقف إيران"),
             ("الأوقات بتوقيت اليمن", "الأوقات بتوقيت طهران"), ("'اليمن · الموقع غير محدد'", "'إيران · الموقع غير محدد'")]:
    if a in s: s = s.replace(a, b)


# demo satellites are for the non-live preview only, centred on Iran
rep("function seedDemo(){", "function seedDemo(){if(EMBED)return;")
rep("la=15.4*D2R,lo=(46.5+(cat%3-1)*1.2)*D2R", "la=32.5*D2R,lo=(53.5+(cat%3-1)*1.2)*D2R")


rep('var RQR=(location.pathname.match(/\\/(yemen|lebanon)\\//)||[])[1]||"yemen"', 'var RQR=(location.pathname.match(/\\/(yemen|lebanon|iran)\\//)||[])[1]||"iran"')

# event types of the Iran rules (neutral names), replacing the Yemen set
rex(r'const TYP=\{air:.*?\};', 'const TYP={strike:{n:"ضربة جوية أو صاروخية",c:"#ff4d4d"},intercept:{n:"اعتراض / دفاع جوي",c:"#35d0ff"},blast:{n:"انفجار",c:"#ff9a3c"},fire:{n:"حريق أو حادث صناعي",c:"#ffd23c"},protest:{n:"احتجاج",c:"#b48cff"},security:{n:"إجراء أمني",c:"#8aa0b5"},outage:{n:"انقطاع",c:"#6ee0b0"},naval:{n:"حادث بحري",c:"#4d9bff"},mov:{n:"تحرك عسكري",c:"#d0d0d0"},boom:{n:"دوي انفجارات",c:"#facc15"}};', flags=0)
# ---------------------------------------------------------------- Strait of Hormuz watch (owner, 25 Dec 2026)
# the room's ukmto.json / transits.json / weekly.json come from countries/iran/scripts/fetch_hormuz.py; Yemen's sea layer and transit panel are reused
for a, b in [("العبور في باب المندب", "العبور في مضيق هرمز"), ("tag:'باب المندب <em>عبور السفن</em>'", "tag:'مضيق هرمز <em>عبور السفن</em>'"),
             ("<span>المعتاد يومياً (2023)</span>", "<span>المعتاد يومياً (${j.base_label||'2023'})</span>"), ("<span>من المعتاد قبل الأزمة</span>", "<span>من المعتاد قبل الحرب</span>"),
             ("لا حوادث مسجّلة في البحر الأحمر وخليج عدن خلال 45 يوماً.", "لا حوادث مسجّلة في الخليج العربي ومضيق هرمز وخليج عُمان خلال 45 يوماً."),
             ("في باب المندب وجنوب البحر الأحمر عبر التطبيقات المتخصصة", "في مضيق هرمز والخليج العربي عبر التطبيقات المتخصصة"),
             ("centerx:43.4/centery:13.6/zoom:7", "centerx:56.3/centery:26.4/zoom:8"), ("zoom=7&lat=13.6&lon=43.4", "zoom=8&lat=26.4&lon=56.3"),
             ("تتبّع السفن لحظياً غير متاح مجاناً للبحر الأحمر حالياً", "تتبّع السفن لحظياً غير موثوق في مضيق هرمز حالياً: التشويش يزيّف المواقع وكثير من السفن تطفئ أجهزة التتبع · المعتمد هنا البلاغات الرسمية وأعداد العبور"),
             ("الخط المتقطع = المعتاد قبل الأزمة", "الخط المتقطع = المعتاد قبل الحرب")]:
    if s.count(a) < 1: sys.exit("template mismatch (hormuz): " + a[:60])
    s = s.replace(a, b)
rep("${['air','drone','sea','clash'].filter(t=>TYP[t]).map(t=>`<span><i style=\"background:${TYP[t].c}\"></i>${TYP[t].n}", "${['strike','intercept','naval','seize'].map(t=>`<span><i style=\"background:${TYP[t].c}\"></i>${TYP[t].n}")
rep("rv:x.rv||'',ic:x.ic||'',tr:x.tr,", "rv:x.rv||'',ic:x.ic||'',claim:x.claim||'',tr:x.tr,")
# the new shipping kinds get their own marks (built from the sea mark), and keep their kind
rep("function evKind(e){if(EXT[e.t])return e.t;", "function evKind(e){if(!EVK.seize&&EVK.sea){EVK.naval=EVK.naval||{...EVK.sea};EVK.seize={...EVK.sea,n:'احتجاز أو صعود على سفينة',c:'#fb923c',s:'sh',d:'احتجاز سفينة أو صعود عليها'};EVK.gnss={...EVK.sea,n:'تشويش على الملاحة',c:'#a3e635',s:'dm',d:'تشويش أو تزييف لإشارات تحديد المواقع'}}if(e.t==='seize'||e.t==='gnss')return e.t;if(EXT[e.t])return e.t;")
rep('naval:{n:"حادث بحري",c:"#4d9bff"},', 'naval:{n:"حادث بحري",c:"#4d9bff"},seize:{n:"احتجاز أو صعود على سفينة",c:"#fb923c"},gnss:{n:"تشويش على الملاحة",c:"#a3e635"},')
# confirmed (an official UKMTO report within 12 h and 60 km) / an IRGC claim not confirmed yet: said on the event, never hidden
HZ = r"""
const HZSEA=new Set(['naval','seize','gnss']);
function hzConf(e){if(!HZSEA.has(e.t)||!UK.length||!e.ts)return null;return UK.find(u=>Math.abs(u.ts-e.ts)<12*36e5&&Math.hypot((u.lat-e.lat)*111,(u.lon-e.lon)*111*Math.cos(e.lat*Math.PI/180))<60+(e.approx||0))||null}
function evTag(e){if(!e)return '';if(hzConf(e))return '<span class="hzt ok">مؤكد رسمياً · UKMTO</span>';if(e.claim==='irgc')return '<span class="hzt cl">إعلان الحرس الثوري · لم يتأكد رسمياً بعد</span>';return ''}
let WK=null;async function wkLoad(){if(!EMBED)return;try{const r=await fetch('data/weekly.json?'+Date.now(),{cache:'no-store'});if(r.ok){WK=await r.json();side()}}catch(_){}}
setTimeout(()=>{wkLoad();setInterval(wkLoad,3600000)},1800);
// the platform's own threat indicator per sea area: official UKMTO reports of the last 7 days, weighted (attack / seizure / mine 3, suspicious 1.5, advisory 0.5)
const HZZ=[['hormuz','المضيق',u=>u.lat>=25.6&&u.lat<=27.2&&u.lon>=55.4&&u.lon<=57.2],['oman','خليج عُمان',u=>u.lat<25.6&&u.lon>=56.3],['gulf','الخليج العربي',u=>!(u.lat>=25.6&&u.lat<=27.2&&u.lon>=55.4&&u.lon<=57.2)&&!(u.lat<25.6&&u.lon>=56.3)]];
const HZW=u=>u.seized||u.mine||/attack|hijack|board/i.test(u.type||'')?3:/suspicious/i.test(u.type||'')?1.5:.5;
const HZL=s=>s>=9?['حرج','#ef4444']:s>=5?['شديد','#f97316']:s>=2?['مرتفع','#facc15']:s>0?['متوسط','#38bdf8']:['منخفض','#3dff9a'];
function hzHTML(){const now=Date.now(),m0=Date.parse(new Date().toISOString().slice(0,8)+'01T00:00:00Z'),inS=u=>u.lat>=25.6&&u.lat<=27.2&&u.lon>=55.4&&u.lon<=57.2;
 const mon=UK.filter(u=>u.ts>=m0),st=mon.filter(inS),last=UK[0],cl=(data.events||[]).filter(e=>e.claim==='irgc'&&HZSEA.has(e.t)&&e.h<24&&!hzConf(e)).length;
 const w7=UK.filter(u=>now-u.ts<7*864e5),chips=HZZ.map(([k,n,f])=>{const sc=w7.filter(f).reduce((a,u)=>a+HZW(u),0),[t,c]=HZL(sc);return `<span class="hzl" style="border-color:${c};color:${c}">${n}: ${t}</span>`}).join('');
 return `<div class="mod hz"><h3>مضيق هرمز الآن <span class="tag rl">رصد مباشر</span></h3>
 ${UKLIVE?`<div class="hzr"><small>مؤشر التهديد · تقدير المنصة من بلاغات UKMTO الرسمية خلال 7 أيام</small><div>${chips}</div></div>`:''}
 <div class="kv"><span>حوادث مؤكدة منذ بداية الشهر</span><b style="color:${mon.length?'#f97316':'#3dff9a'}">${mon.length}</b><span>منها داخل المضيق</span><b>${st.length}</b>
 <span>إعلانات الحرس الثوري غير المؤكدة (24 س)</span><b>${cl}</b><span>العبور اليومي</span><b>${TRN?Math.round(TRN.avg7)+(TRN.pct!=null?' ('+TRN.pct+'%)':''):'—'}</b></div>
 ${last?`<div class="hzlast" data-ukl="0" tabindex="0">آخر حادث مؤكد: <b>${esc(ukN(last))}</b> · ${esc(last.place||'')} · <span class="mono">${ago((now-last.ts)/36e5)}</span></div>`:'<div class="srcn">لا حوادث مؤكدة خلال 45 يوماً</div>'}
 ${WK&&WK.url?`<a class="hzwk" href="${esc(WK.url)}" target="_blank" rel="noopener">📄 آخر تقرير أسبوعي رسمي من UKMTO · ${esc(WK.date)}</a>`:''}
 <div class="srcn">المؤكد = بلاغ رسمي من UKMTO · إعلانات الحرس الثوري تُعرض كما هي حتى تتأكد · العبور من IMF PortWatch ويتأخر عدة أيام</div></div>`}
"""
rep("let SHIP404=0;", HZ + "let SHIP404=0;")
rep(" if(tab==='ships')h=ukHTML()+trnHTML()+", " if(tab==='ships')h=hzHTML()+ukHTML()+trnHTML()+")
rep("if(tab==='events'){h=`<div class=\"sub\">", "if(tab==='events'){h=hzHTML()+`<div class=\"sub\">")
rep("<p>${esc(E.title)}</p>${E.fl?", "<p>${esc(E.title)}</p>${evTag(E)}${E.fl?")
rep("<span class=\"m\"><span>${esc(TYP[e.t]?.n||e.t)}</span>", "<span class=\"m\">${evTag(e)}<span>${esc(TYP[e.t]?.n||e.t)}</span>")
s = s.replace("</style>", ".hzt{display:inline-block;font-size:11px;font-weight:700;border-radius:6px;padding:2px 7px;margin:4px 0}.hzt.ok{background:#0f3a24;color:#3dff9a;border:1px solid #1f6b48}.hzt.cl{background:#3a2a0f;color:#fbbf24;border:1px solid #7a5a1a}.hz .hzr{margin:6px 0 8px}.hz .hzr small{color:var(--dim);font-size:11px}.hzl{display:inline-block;border:1px solid;border-radius:7px;padding:2px 8px;margin:4px 0 0 6px;font-size:12px;font-weight:700}.hzwk{display:block;margin-top:8px;font-size:12.5px;color:#7dd3fc}.hzlast{margin-top:8px;font-size:12.5px;cursor:pointer}\n</style>", 1)
rep(" · ادعاءات إعلام الحوثي ×0.5 · تعدد المصادر", " · تعدد المصادر")
rep("</span></h2><p>${esc(E.title)}</p><p style=\"color:var(--dim)\">${esc(E.place||'')} · ${ago(E.h)}</p>", "</span></h2><p>${esc(E.title)}</p>${evTag(E)}<p style=\"color:var(--dim)\">${esc(E.place||'')} · ${ago(E.h)}</p>")
sys.path.insert(0, os.path.join(ROOT, "scripts")); import room_clean; s = room_clean.clean(s, "iran")
open(OUT, "w", encoding="utf-8").write(s)
print("wrote", OUT, len(s.encode()) // 1024, "KB")
