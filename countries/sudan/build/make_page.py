#!/usr/bin/env python3
"""Build countries/sudan/index.html from the Yemen template (countries/yemen/index.html). Same method as Lebanon:
every change is an exact, checked replacement, so a template change that breaks an assumption stops the build.
Sudan room (owner, 18 Dec 2026): the Sudanese army (legitimate government) and the Rapid Support militia, with control zones
(CTRL.gov / CTRL.hou of the template); no coalition / Houthi / Saudi-alert parts.
Run after build_page_geo.py:  python3 countries/sudan/build/make_page.py"""
import json, os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
SRC = os.path.join(ROOT, "countries/yemen/index.html")
OUT = os.path.join(ROOT, "countries/sudan/index.html")
G = json.load(open(os.path.join(HERE, "geo_sd_page.json"), encoding="utf-8"))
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
DESC = "خريطة السودان التفاعلية من خرائط رقبان: مناطق سيطرة الجيش السوداني وميليشيا الدعم السريع والأحداث الميدانية من مصادر إعلامية موثوقة، على مدار الساعة."
rep("<title>خرائط رقبان | اليمن · RQBAN MAPS</title>", "<title>خرائط رقبان | السودان · RQBAN MAPS</title>")
_i, _j = s.index("<!--seo-->"), s.index("<!--/seo-->") + len("<!--/seo-->\n")
s = s[:_i] + ('<!--seo-->\n<meta name="description" content="%s">\n<link rel="canonical" href="https://rqban.app/sudan/">\n<meta property="og:type" content="website">\n<meta property="og:site_name" content="خرائط رقبان">\n<meta property="og:locale" content="ar_SA">\n<meta property="og:title" content="خرائط رقبان | إيران">\n<meta property="og:description" content="%s">\n<meta property="og:url" content="https://rqban.app/sudan/">\n<meta property="og:image" content="https://rqban.app/icon-512-v2.png">\n<meta name="twitter:card" content="summary">\n<meta name="twitter:title" content="خرائط رقبان | إيران">\n<meta name="twitter:description" content="%s">\n<!--/seo-->\n' % (DESC, DESC, DESC)) + s[_j:]
line('<meta name="claude:search"', '<meta name="claude:search" content="RQBAN MAPS: dark operations map of Sudan: areas held by the Sudanese army and the Rapid Support militia, events from trusted sources, states and cities.">')
rep("var pg=/\\/yemen(\\/|$)/.test(location.pathname)?'yemen':'home';", "var pg=/\\/sudan(\\/|$)/.test(location.pathname)?'sudan':'home';")
rep("// YEMEN THEATER", "// SUDAN THEATER")
rep("<h1>غرفة عمليات اليمن</h1>", "<h1>غرفة عمليات السودان</h1>")
rep('<span><i></i>ADS-B</span><span><i></i>AIS</span>', '')
rex(r' <button class="sbtn shwb" id="shwb".*?</button>\n', "\n")
rep('aria-label="خريطة اليمن ومناطق السيطرة"', 'aria-label="خريطة السودان ومناطق السيطرة"')
rep('title="عرض اليمن كاملاً (0)"', 'title="عرض السودان كاملاً (0)"')
rex(r'<image id="terr" href="data:image/webp;base64,[^"]+"[^>]*/>', '<image id="terr" href="' + G["terr"]["uri"] + '" x="0" y="0" width="1" height="1" preserveAspectRatio="none"/>')
rex(r'<g id="tcn">.*?</g>', '<g id="tcn"></g>')

# ---------------------------------------------------------------- geography
line("const GEO=", "const GEO=" + J(G["GEO"]) + ";")
line("const AR=", "const AR=" + J(G["AR"]) + ";")
line("const CITIES=", "const CITIES=" + J(G["CITIES"]) + ";")
line("const TERR=", "const TERR=" + J(G["TERR"]) + ";")
rex(r"const CTRL=.*", "const CTRL=" + J(G["CTRL"]) + ";\nconst ZONE={litani:[],idf:[]};", flags=0)
rep("const c=Math.floor((lon-41)*TERR.egr),r=Math.floor((19-lat)*TERR.egr)", "const c=Math.floor((lon-TERR.ex0)*TERR.egr),r=Math.floor((TERR.ey1-lat)*TERR.egr)")
rep("LAT0=Math.cos(15*Math.PI/180)", "LAT0=Math.cos(15.5*Math.PI/180)")
rep("const X0=41.2,Y1=19.6,S=W0/(55.2-X0);", "const X0=21.3,Y1=22.6,S=W0/(39.2-X0);")
rep("const H0=(Y1-11.4)*S/LAT0;\nconst BOX=[24.5,-1.5,72.4,32.6];", "const H0=(Y1-8.2)*S/LAT0;\nconst BOX=[14,3,46,28];")
rep("const YE_BB=[41.8,12,54.6,19.1];", "const YE_BB=[21.8,8.6,38.7,22.1];")
rep(",[e,f]=P(34.4,32.3),[g,h]=P(60,12),sa=Math.min(r.width/(g-e),r.height/(h-f));return Math.min(cov,sa)}", ";return Math.min(cov,base)}")
rep("const [x1,y1]=P(41.8,19.1),[x2,y2]=P(54.8,12.0)", "const [x1,y1]=P(21.8,22.1),[x2,y2]=P(38.7,8.6)")
rep("for(let x=BOX?25:42;x<=(BOX?72:55);x++){", "for(let x=16;x<=44;x+=2){")
rep("for(let y=BOX?-1:12;y<=(BOX?32:19);y++){", "for(let y=4;y<=26;y+=2){")
_sea = [("البحر الأحمر", 38.0, 20.6), ("مصر", 30.0, 22.0), ("ليبيا", 23.0, 21.0), ("تشاد", 21.6, 14.5), ("جنوب السودان", 30.5, 8.6), ("إثيوبيا", 36.6, 11.2), ("إريتريا", 37.9, 16.2), ("أفريقيا الوسطى", 22.2, 9.2)]
rex(r'g\+=`<text class="sea" x="\$\{P\(40\.6,16\.2\)\[0\]\}".*?`;',
    "g+=`" + "".join('<text class="sea" x="${P(%s,%s)[0]}" y="${P(0,%s)[1]}" font-size="${f11}">%s</text>' % (x, y, y, n) for n, x, y in _sea) + "`;")
rep("const gibsU=k=>{const o=GIBS[k],w=k==='night'?1600:1800;", "const gibsU=k=>{const o=GIBS[k],w=k==='night'?1500:1700;")
rep("BBOX=11.5,41.2,19.6,55.2&amp;WIDTH=${w}&amp;HEIGHT=${Math.round(w*8.1/14)}", "BBOX=8.2,21.3,22.6,39.2&amp;WIDTH=${w}&amp;HEIGHT=${Math.round(w*14.4/17.9)}")
rep("function gibsImg(k){const [x0,y0]=P(41.2,19.6),[x1,y1]=P(55.2,11.5);", "function gibsImg(k){const [x0,y0]=P(21.3,22.6),[x1,y1]=P(39.2,8.2);")
rep("aS=alt(15.35,44.21,sn)", "aS=alt(15.5,32.56,sn)")
rep("riseSet(15.35,44.21,now)", "riseSet(15.5,32.56,now)")
rep("const [cx0,cy0]=P(44.21,15.35)", "const [cx0,cy0]=P(32.56,15.5)")
rep("g+=[200,400,600,800].map(r=>", "g+=[250,500,750,1000].map(r=>")
rep("'صنعاء الآن'", "'الخرطوم الآن'")
rep("<span>صنعاء الآن</span>", "<span>الخرطوم الآن</span>")
rep("const BXG=[['باب المندب',43.3,12.65],['البحر الأحمر',41.2,17.5],['خليج عدن',47,12.4],['بحر العرب',55,14.5],['الربع الخالي',50,20.5],['مضيق هرمز',56.4,26.5],['البحر العربي',55,14.5]];",
    "const BXG=[['البحر الأحمر',38.2,20.2],['دارفور',24.6,13.2],['كردفان',29.8,12.4],['الخرطوم',32.55,15.55],['بورتسودان',37.2,19.6]];")
rex(r"let BGZ=null;\nconst BHOME=\[47\.6,15\.6\],BXG2=\[.*?\];", "let BGZ=null;\nconst BHOME=[30.2,15.2],BXG2=[];")
rep("sea=g.n==='باب المندب'||/^(البحر|بحر|خليج|الربع)/.test(g.n)", "sea=/^(البحر|بحر|خليج|الخليج)/.test(g.n)")

# ---------------------------------------------------------------- features that do not apply are switched off, not deleted
rep("const EMBED=!/claude|frame/.test(location.hostname);", "const EMBED=!/claude|frame/.test(location.hostname);\nconst FEAT={coal:0,show:0,cd:0,ships:0,uk:0,flights:0,airports:0,trn:0};")
for fn, k in [("async function coalPoll(first){", "coal"), ("async function cdPoll(first){", "cd"), ("function cdStart(){", "cd"), ("async function ukLoad(){", "uk"),
              ("async function fltLoad(){", "flights"), ("async function apLoad(){", "airports"), ("async function trnLoad(){", "trn"),
              ("async function shipLoad(){", "ships"), ("async function showRun(){", "show"), ("function showPre(){", "show")]:
    rep(fn, fn + f"if(!FEAT.{k})return;")
rex(r"const JETIMG='data:image/webp;base64,[^']*';", "const JETIMG='';")
rex(r"const JETSND='data:audio/mpeg;base64,[^']*';", "const JETSND='';")
rep("lay={roads:true,nlight:false,tcolor:false,zones:true,terrain:true,events:true,night:true,gps:true,fires:true,cables:true,sats:true,rings:false,track:true,cities:true,lane:true,flights:true,ships:true,ukmto:true,airports:true,hires:true};",
    "lay={nlight:false,tcolor:false,zones:true,terrain:false,events:true,night:true,gps:true,fires:true,cables:false,sats:true,rings:false,track:true,cities:true,lane:false,flights:false,ships:false,ukmto:false,airports:false,hires:true};")
rep("const NM={nlight:'أضواء المدن ليلاً',tcolor:'صورة فضائية يومية',zones:'السيطرة',terrain:'التضاريس',events:'الأحداث',fires:'رصد حراري',cities:'المدن',track:'تتبّع الإنذارات',rings:'المسافات',flights:'الطيران',ships:'السفن',lane:'ممر الملاحة',sats:'أقمار صناعية',night:'الليل والنهار',gps:'تشويش GPS',cables:'كابلات بحرية',ukmto:'حوادث بحرية · UKMTO',airports:'المطارات اليمنية',hires:'صورة عالية الدقة عند التقريب'};",
    "const NM={nlight:'أضواء المدن ليلاً',tcolor:'صورة فضائية يومية',zones:'السيطرة',events:'الأحداث',fires:'رصد حراري',cities:'المدن',track:'تتبّع تلقائي',rings:'المسافات',sats:'أقمار صناعية',night:'الليل والنهار',gps:'تشويش GPS',hires:'صورة عالية الدقة عند التقريب'};")
rep("const GR=[['من الفضاء',['hires','nlight','tcolor']],['الميدان',['zones','terrain','roads','events','track','fires','cities','rings']],['الأجواء والبحر',['flights','airports','ships','ukmto','lane','sats']],['البيئة والاتصالات',['night','gps','cables']]];",
    "const GR=[['من الفضاء',['hires','nlight','tcolor']],['الميدان',['zones','events','track','fires','cities','rings']],['الفضاء',['sats']],['البيئة والاتصالات',['night','gps']]];")

# ---------------------------------------------------------------- two sides: the army (gov) and the RSF militia (hou), with zones
line("const FAC=", 'const FAC={hou:{n:"ميليشيا الدعم السريع",c:"#ef4444"},gov:{n:"الجيش السوداني",c:"#22c55e"},stc:{n:"",c:"#f59e0b"},aq:{n:"",c:"#a855f7"},con:{n:"",c:"url(#hatch)"}};')
rep("const FLG=PXF((x,y)=>y<2?'#e11d2e':y<4?'#f1f5f3':'#3b403e','علم اليمن'),", "const FLG=PXF((x,y)=>x<=[0,1,3,3,1,0][y]?'#007229':y<2?'#d21034':y<4?'#f1f5f3':'#3b403e','علم السودان'),")
rep("h+=lgSec('◩','السيطرة الميدانية',lgItem(LGS.zone(FAC.hou.c),FAC.hou.n,'حسب الخريطة المرجعية المعتمدة','zones','.cz')", "h+=lgSec('◩','السيطرة الميدانية',lgItem(LGS.zone(FAC.hou.c),FAC.hou.n,'"+G["zsrc"]+"','zones','.cz')")
rex(r'<div class="mod"><h3>السيطرة حسب المحافظة <span class="tag rl">الخريطة المرجعية</span></h3>',
    '<div class="mod"><h3>السيطرة حسب الولاية <span class="tag rl">الخريطة المرجعية</span></h3>')
rep("k=Math.max(view.k,base*(g.a>30000?1.3:g.a>8000?2:3))", "k=Math.max(view.k,base*(g.a>150000?1.3:g.a>50000?2:3))")
rex(r"HBD=PXF\(\(x,y\)=>\{.*?\},'',7,11\)", "HBD=''", flags=0)   # a militia carries no flag on the platform
s = s.replace("ميليشيا الحوثي", "ميليشيا الدعم السريع").replace("الحكومة الشرعية", "الجيش السوداني").replace("ادعاءات إعلام الحوثي", "ادعاءات إعلام الميليشيا").replace("مناطق الحوثي", "مناطق الميليشيا")
rep("</head>", "<style>html body header .ttl h1{font-size:11.5px!important}@media (min-width:700px){html body header .ttl h1{font-size:15px!important}}</style>\n</head>")   # «السودان» is longer than «اليمن»: the title fits a phone header
# ---------------------------------------------------------------- stubs: no demo values on the live page
rex(r"const SAMPLE=\{\n.*?\n \]\};", "const SAMPLE={\n control:{},\n events:[]};")
rex(r"let NEWS=\[\n.*?\}\];", "let NEWS=[];")
rex(r"const FLIGHTS=\[\n.*?\];", "const FLIGHTS=[];")
rex(r"const SOURCES=\[\n.*?\}\];", """const SOURCES=[
 {g:"الأخبار",n:"قائمة المصادر المعتمدة",d:"قنوات إخبارية عربية موثوقة، قائمة مغلقة مع مرشحات سلامة الصياغة. منصات ميليشيا الدعم السريع ليست مصدراً."},
 {g:"الرصد الفضائي",n:"NASA FIRMS",d:"نقاط الحرائق والحرارة من أقمار VIIRS وMODIS."},
 {g:"الرصد الفضائي",n:"NASA Black Marble",d:"الإضاءة الليلية اليومية."},
 {g:"الجغرافيا",n:"Natural Earth",d:"حدود السودان وولاياته ومدنه (بيانات مفتوحة). مواقع البلدات تقريبية."}];""")
rex(r"const SNR=\[\n.*?\}\];", "const SNR=[];")
for nm in ["CABLES", "LANDS", "FRONTS", "LANE"]: line("const %s=" % nm, "const %s=[];" % nm)
rep("const FIRES=[[45.35,15.55],[45.7,15.4],[47.0,14.7],[48.6,15.9],[44.95,15.3],[43.0,14.9],[45.9,15.1],[49.3,14.6]];let FIRELIVE=false,FIREU='',FIRETOP='مأرب · شبوة';", "const FIRES=[];let FIRELIVE=false,FIREU='',FIRETOP='';")
rep("let TKQ=[],tkI=-1,tkT=0;", "if(EMBED)NEWS=[];\nlet TKQ=[],tkI=-1,tkT=0;")
rep("gj('data/breaking.json'),gj('data/news.json')", "gj('data/breaking.json'),Promise.resolve({items:[]})")
rep("[NET.now+'%','الإنترنت',NETLIVE?1:0]", "[(EMBED&&!NETLIVE)?'—':NET.now+'%','الإنترنت',NETLIVE?1:(EMBED?2:0)]")
rep("[FIRES.length,'نقاط حرارية',FIRELIVE?1:0]", "[(EMBED&&!FIRELIVE)?'—':FIRES.length,'نقاط حرارية',FIRELIVE?1:(EMBED?2:0)]")


# ---------------------------------------------------------------- Show 2 never runs here; tabs / indicators of Yemen-only feeds
rep("if(/lebanon/i.test(location.pathname))return false;return SHOW2_LIVE", "if(/lebanon|iran|sudan/i.test(location.pathname))return false;return SHOW2_LIVE")
rep(",flights:['الطيران',FLIGHTS.length],ships:['الملاحة',SHIPS.length||UK.length||''],tv:['البث',''],coal:['التحالف',''],", ",tv:['البث',''],")
rep("[FLIGHTS.length,'طائرة',FLTLIVE?1:0],", "")
rep("[TRN?Math.round(TRN.avg7):'—','عبور باب المندب/يوم',TRN?1:0],", "")
rep("const CI=['ev','net','gps','fire','fl','sat','st',", "const CI=['ev','net','gps','fire','sat',")
rep("⚠ حدود السيطرة حسب الخريطة المرجعية المعتمدة. الأحداث والحركة والمؤشرات المعلّمة DEMO عيّنات للعرض.", "⚠ حدود السيطرة تقريبية حسب الخريطة المرجعية. المؤشرات المعلّمة DEMO عيّنات للعرض.")
rep("h+=lgSec('⚠','إنذارات الدفاع المدني · السعودية',", "if(FEAT.cd)h+=lgSec('⚠','إنذارات الدفاع المدني · السعودية',")
rep("h+=lgSec('⚓','البحر',", "if(FEAT.uk)h+=lgSec('⚓','البحر',")
for a, b in [("أجواء اليمن", "أجواء السودان"), ("فوق اليمن", "فوق السودان"), ("في اليمن", "في السودان"), ("موقف اليمن", "موقف السودان"),
             ("الأوقات بتوقيت اليمن", "الأوقات بتوقيت الخرطوم"), ("'اليمن · الموقع غير محدد'", "'السودان · الموقع غير محدد'"),
             ("المحافظات", "الولايات"), ("المحافظة", "الولاية"), ("محافظة", "ولاية"), ("حول اليمن", "حول السودان"), ("من اليمن", "من السودان")]:
    if a in s: s = s.replace(a, b)


# demo satellites are for the non-live preview only, centred on Sudan
rep("function seedDemo(){", "function seedDemo(){if(EMBED)return;")
rep("la=15.4*D2R,lo=(46.5+(cat%3-1)*1.2)*D2R", "la=15.5*D2R,lo=(30.5+(cat%3-1)*1.2)*D2R")


rep('var RQR=(location.pathname.match(/\\/(yemen|lebanon)\\//)||[])[1]||"yemen"', 'var RQR=(location.pathname.match(/\\/(yemen|lebanon|iran|sudan)\\//)||[])[1]||"sudan"')

# event types of the Sudan rules (sd_events.py), the page's icon keys
rex(r'const TYP=\{air:.*?\};', 'const TYP={air:{n:"غارة جوية",c:"#ff4d4d"},drn:{n:"مسيّرة",c:"#c084fc"},mis:{n:"صاروخ",c:"#f472d0"},shl:{n:"قصف مدفعي",c:"#ff9a3c"},hit:{n:"قصف لم يُذكر سلاحه",c:"#ff6a4d"},disp:{n:"نزوح",c:"#9ad0ff"},clash:{n:"اشتباكات / هجوم بري",c:"#ffb020"},cas:{n:"استهداف مدنيين",c:"#ff2d55"},int:{n:"اعتراض / دفاع جوي",c:"#35d0ff"},hum:{n:"إنساني",c:"#e5e7eb"},boom:{n:"دوي انفجارات",c:"#facc15"}};')
rep("const EVX=0;", "const EVX=1;")
sys.path.insert(0, os.path.join(ROOT, "scripts")); import room_clean; s = room_clean.clean(s, "sudan")
open(OUT, "w", encoding="utf-8").write(s)
print("wrote", OUT, len(s.encode()) // 1024, "KB")
