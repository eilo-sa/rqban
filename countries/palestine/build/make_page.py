#!/usr/bin/env python3
"""Build countries/palestine/index.html from the Yemen template (countries/yemen/index.html). Same method as Lebanon:
every change is an exact, checked replacement, so a template change that breaks an assumption stops the build.
Occupied-Palestine room (owner, 19 Dec 2026): Gaza, the West Bank and the 1948 lands; inside Gaza the occupation army's deployment
(CTRL.hou) and the rest of the Strip (CTRL.gov); no coalition / Houthi / Saudi-alert parts.
Run after build_page_geo.py:  python3 countries/palestine/build/make_page.py"""
import json, os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
SRC = os.path.join(ROOT, "countries/yemen/index.html")
OUT = os.path.join(ROOT, "countries/palestine/index.html")
G = json.load(open(os.path.join(HERE, "geo_ps_page.json"), encoding="utf-8"))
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
DESC = "خريطة فلسطين المحتلة التفاعلية من خرائط رقبان: غزة والضفة الغربية والداخل المحتل، انتشار جيش الاحتلال في غزة والأحداث الميدانية من مصادر إعلامية موثوقة، على مدار الساعة."
rep("<title>خرائط رقبان | اليمن · RQBAN MAPS</title>", "<title>خرائط رقبان | الاحتلال الإسرائيلي · RQBAN MAPS</title>")
_i, _j = s.index("<!--seo-->"), s.index("<!--/seo-->") + len("<!--/seo-->\n")
s = s[:_i] + ('<!--seo-->\n<meta name="description" content="%s">\n<link rel="canonical" href="https://rqban.app/palestine/">\n<meta property="og:type" content="website">\n<meta property="og:site_name" content="خرائط رقبان">\n<meta property="og:locale" content="ar_SA">\n<meta property="og:title" content="خرائط رقبان | إيران">\n<meta property="og:description" content="%s">\n<meta property="og:url" content="https://rqban.app/palestine/">\n<meta property="og:image" content="https://rqban.app/icon-512-v2.png">\n<meta name="twitter:card" content="summary">\n<meta name="twitter:title" content="خرائط رقبان | إيران">\n<meta name="twitter:description" content="%s">\n<!--/seo-->\n' % (DESC, DESC, DESC)) + s[_j:]
line('<meta name="claude:search"', '<meta name="claude:search" content="RQBAN MAPS: dark operations map of occupied Palestine: Gaza, the West Bank and the 1948 lands, the occupation army deployment in Gaza, events from trusted sources.">')
rep("var pg=/\\/yemen(\\/|$)/.test(location.pathname)?'yemen':'home';", "var pg=/\\/palestine(\\/|$)/.test(location.pathname)?'palestine':'home';")
rep("// YEMEN THEATER", "// PALESTINE THEATER")
rep("<h1>غرفة عمليات اليمن</h1>", "<h1><span class=\"h1p\">غرفة عمليات </span>الاحتلال الإسرائيلي</h1>")
rep("</head>", "<style>@media(max-width:480px){header .ttl h1 .h1p{display:none}}</style></head>")  # the longer room name fits on a phone
rep('<span><i></i>ADS-B</span><span><i></i>AIS</span>', '')
rex(r' <button class="sbtn shwb" id="shwb".*?</button>\n', "\n")
rep('aria-label="خريطة اليمن ومناطق السيطرة"', 'aria-label="خريطة فلسطين المحتلة"')
rep('title="عرض اليمن كاملاً (0)"', 'title="عرض فلسطين كاملة (0)"')
rex(r'<image id="terr" href="data:image/webp;base64,[^"]+"[^>]*/>', '<image id="terr" href="' + G["terr"]["uri"] + '" x="0" y="0" width="1" height="1" preserveAspectRatio="none"/>')
rex(r'<g id="tcn">.*?</g>', '<g id="tcn"></g>')

# ---------------------------------------------------------------- geography
line("const GEO=", "const GEO=" + J(G["GEO"]) + ";")
line("const AR=", "const AR=" + J(G["AR"]) + ";")
line("const CITIES=", "const CITIES=" + J(G["CITIES"]) + ";")
line("const TERR=", "const TERR=" + J(G["TERR"]) + ";")
rex(r"const CTRL=.*", "const CTRL=" + J(G["CTRL"]) + ";\nconst ZONE={litani:[],idf:[]};", flags=0)
rep("const c=Math.floor((lon-41)*TERR.egr),r=Math.floor((19-lat)*TERR.egr)", "const c=Math.floor((lon-TERR.ex0)*TERR.egr),r=Math.floor((TERR.ey1-lat)*TERR.egr)")
rep("LAT0=Math.cos(15*Math.PI/180)", "LAT0=Math.cos(31.5*Math.PI/180)")
rep("const X0=41.2,Y1=19.6,S=W0/(55.2-X0);", "const X0=33.9,Y1=33.5,S=W0/(36.1-X0);")
rep("const H0=(Y1-11.4)*S/LAT0;\nconst BOX=[24.5,-1.5,72.4,32.6];", "const H0=(Y1-29.3)*S/LAT0;\nconst BOX=[32.5,28.5,37.5,34.3];")
rep("const YE_BB=[41.8,12,54.6,19.1];", "const YE_BB=[34.2,29.45,35.9,33.35];")
rep(",[e,f]=P(34.4,32.3),[g,h]=P(60,12),sa=Math.min(r.width/(g-e),r.height/(h-f));return Math.min(cov,sa)}", ";return Math.min(cov,base)}")
rep("const [x1,y1]=P(41.8,19.1),[x2,y2]=P(54.8,12.0)", "const [x1,y1]=P(34.2,33.35),[x2,y2]=P(35.9,29.45)")
rep("for(let x=BOX?25:42;x<=(BOX?72:55);x++){", "for(let x=33;x<=37;x+=.5){")
rep("for(let y=BOX?-1:12;y<=(BOX?32:19);y++){", "for(let y=29;y<=34;y+=.5){")
_sea = [("البحر المتوسط", 34.25, 32.3), ("مصر", 34.0, 30.3), ("الأردن", 35.85, 31.0), ("لبنان", 35.6, 33.4), ("سوريا", 35.95, 32.9), ("خليج العقبة", 34.95, 29.4)]
rex(r'g\+=`<text class="sea" x="\$\{P\(40\.6,16\.2\)\[0\]\}".*?`;',
    "g+=`" + "".join('<text class="sea" x="${P(%s,%s)[0]}" y="${P(0,%s)[1]}" font-size="${f11}">%s</text>' % (x, y, y, n) for n, x, y in _sea) + "`;")
rep("const gibsU=k=>{const o=GIBS[k],w=k==='night'?1600:1800;", "const gibsU=k=>{const o=GIBS[k],w=k==='night'?1500:1700;")
rep("BBOX=11.5,41.2,19.6,55.2&amp;WIDTH=${w}&amp;HEIGHT=${Math.round(w*8.1/14)}", "BBOX=29.3,33.9,33.5,36.1&amp;WIDTH=${w}&amp;HEIGHT=${Math.round(w*4.2/2.2)}")
rep("function gibsImg(k){const [x0,y0]=P(41.2,19.6),[x1,y1]=P(55.2,11.5);", "function gibsImg(k){const [x0,y0]=P(33.9,33.5),[x1,y1]=P(36.1,29.3);")
rep("aS=alt(15.35,44.21,sn)", "aS=alt(31.78,35.23,sn)")
rep("riseSet(15.35,44.21,now)", "riseSet(31.78,35.23,now)")
rep("const [cx0,cy0]=P(44.21,15.35)", "const [cx0,cy0]=P(35.23,31.78)")
rep("g+=[200,400,600,800].map(r=>", "g+=[250,500,750,1000].map(r=>")
rep("'صنعاء الآن'", "'القدس الآن'")
rep("<span>صنعاء الآن</span>", "<span>القدس الآن</span>")
rep("const BXG=[['باب المندب',43.3,12.65],['البحر الأحمر',41.2,17.5],['خليج عدن',47,12.4],['بحر العرب',55,14.5],['الربع الخالي',50,20.5],['مضيق هرمز',56.4,26.5],['البحر العربي',55,14.5]];",
    "const BXG=[['قطاع غزة',34.38,31.42],['الضفة الغربية',35.25,32.0],['القدس',35.23,31.78],['البحر المتوسط',34.3,32.4],['البحر الميت',35.5,31.5]];")
rex(r"let BGZ=null;\nconst BHOME=\[47\.6,15\.6\],BXG2=\[.*?\];", "let BGZ=null;\nconst BHOME=[35.0,31.4],BXG2=[];")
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
line("const FAC=", 'const FAC={hou:{n:"الاحتلال",c:"#7dd3fc"},gov:{n:"فلسطين (الضفة الغربية وقطاع غزة)",c:"#22c55e"},stc:{n:"",c:"#f59e0b"},aq:{n:"",c:"#a855f7"},con:{n:"",c:"url(#hatch)"}};')
# each flag beside its own name. 2 Jan 2027: the occupation's flag had been put beside the word «فلسطين» in the balance and on every region's card
PALF = "PXF((x,y)=>x<=[0,1,3,3,1,0][y]?'#ce1126':y<2?'#3b403e':y<4?'#f1f5f3':'#007a3d','علم فلسطين')"   # the platform's own pixel flag of Palestine (19 Dec 2026)
OCCF = "PXF((x,y)=>(y===1||y===6)?'#0038b8':((y===2||y===5)&&x===5)||((y===3||y===4)&&x>=3&&x<=7&&!(x===5&&false))?'#0038b8':'#f1f5f3','علم الاحتلال الإسرائيلي',11,8)"
rep("const FLG=PXF((x,y)=>y<2?'#e11d2e':y<4?'#f1f5f3':'#3b403e','علم اليمن'),", "const FLG=" + PALF + ",")
rep("h+=lgSec('◩','السيطرة الميدانية',lgItem(LGS.zone(FAC.hou.c),FAC.hou.n,'حسب الخريطة المرجعية المعتمدة','zones','.cz')", "h+=lgSec('◩','السيطرة الميدانية',lgItem(LGS.zone(FAC.hou.c),FAC.hou.n,'"+G["zsrc"]+"','zones','.cz')")
rex(r'<div class="mod"><h3>السيطرة حسب المحافظة <span class="tag rl">الخريطة المرجعية</span></h3>',
    '<div class="mod"><h3>المناطق <span class="tag rl">غزة: الخريطة المرجعية</span></h3>')
rep("k=Math.max(view.k,base*(g.a>30000?1.3:g.a>8000?2:3))", "k=Math.max(view.k,base*(g.a>5000?1.3:g.a>1000?2:3))")
rex(r"HBD=PXF\(\(x,y\)=>\{.*?\},'',7,11\)", "HBD=" + OCCF, flags=0)   
s = s.replace("ميليشيا الحوثي", "الاحتلال").replace("الحكومة الشرعية", "فلسطين").replace("ادعاءات إعلام الحوثي", "ادعاءات إعلام الاحتلال").replace("مناطق الحوثي", "مناطق انتشار الاحتلال").replace("لمواقع الالاحتلالة", "لمواقع الاحتلال")
rep("</head>", "<style>html body header .ttl h1{font-size:11.5px!important}@media (min-width:700px){html body header .ttl h1{font-size:15px!important}}</style>\n</head>")   # «فلسطين» is longer than «اليمن»: the title fits a phone header
# ---------------------------------------------------------------- stubs: no demo values on the live page
rex(r"const SAMPLE=\{\n.*?\n \]\};", "const SAMPLE={\n control:{},\n events:[]};")
rex(r"let NEWS=\[\n.*?\}\];", "let NEWS=[];")
rex(r"const FLIGHTS=\[\n.*?\];", "const FLIGHTS=[];")
rex(r"const SOURCES=\[\n.*?\}\];", """const SOURCES=[
 {g:"الأخبار",n:"قائمة المصادر المعتمدة",d:"قنوات إخبارية عربية موثوقة، قائمة مغلقة مع مرشحات سلامة الصياغة."},
 {g:"الرصد الفضائي",n:"NASA FIRMS",d:"نقاط الحرائق والحرارة من أقمار VIIRS وMODIS."},
 {g:"الرصد الفضائي",n:"NASA Black Marble",d:"الإضاءة الليلية اليومية."},
 {g:"الجغرافيا",n:"Natural Earth",d:"حدود فلسطين المحتلة ومناطقها ومدنها (بيانات مفتوحة). مواقع البلدات والأحياء تقريبية."}];""")
rex(r"const SNR=\[\n.*?\}\];", "const SNR=[];")
for nm in ["CABLES", "LANDS", "FRONTS", "LANE"]: line("const %s=" % nm, "const %s=[];" % nm)
rep("const FIRES=[[45.35,15.55],[45.7,15.4],[47.0,14.7],[48.6,15.9],[44.95,15.3],[43.0,14.9],[45.9,15.1],[49.3,14.6]];let FIRELIVE=false,FIREU='',FIRETOP='مأرب · شبوة';", "const FIRES=[];let FIRELIVE=false,FIREU='',FIRETOP='';")
rep("let TKQ=[],tkI=-1,tkT=0;", "if(EMBED)NEWS=[];\nlet TKQ=[],tkI=-1,tkT=0;")
rep("gj('data/breaking.json'),gj('data/news.json')", "gj('data/breaking.json'),Promise.resolve({items:[]})")
rep("[NET.now+'%','الإنترنت',NETLIVE?1:0]", "[(EMBED&&!NETLIVE)?'—':NET.now+'%','الإنترنت',NETLIVE?1:(EMBED?2:0)]")
rep("[FIRES.length,'نقاط حرارية',FIRELIVE?1:0]", "[(EMBED&&!FIRELIVE)?'—':FIRES.length,'نقاط حرارية',FIRELIVE?1:(EMBED?2:0)]")


# ---------------------------------------------------------------- Show 2 never runs here; tabs / indicators of Yemen-only feeds
rep("if(/lebanon/i.test(location.pathname))return false;return SHOW2_LIVE", "if(/lebanon|iran|sudan|palestine/i.test(location.pathname))return false;return SHOW2_LIVE")
rep(",flights:['الطيران',FLIGHTS.length],ships:['الملاحة',SHIPS.length||UK.length||''],tv:['البث',''],coal:['التحالف',''],", ",tv:['البث',''],")
rep("[FLIGHTS.length,'طائرة',FLTLIVE?1:0],", "")
rep("[TRN?Math.round(TRN.avg7):'—','عبور باب المندب/يوم',TRN?1:0],", "")
rep("const CI=['ev','net','gps','fire','fl','sat','st',", "const CI=['ev','net','gps','fire','sat',")
rep("⚠ حدود السيطرة حسب الخريطة المرجعية المعتمدة. الأحداث والحركة والمؤشرات المعلّمة DEMO عيّنات للعرض.", "⚠ انتشار جيش الاحتلال في غزة تقريبي حسب الخريطة المرجعية. المؤشرات المعلّمة DEMO عيّنات للعرض.")
rep("h+=lgSec('⚠','إنذارات الدفاع المدني · السعودية',", "if(FEAT.cd)h+=lgSec('⚠','إنذارات الدفاع المدني · السعودية',")
rep("h+=lgSec('⚓','البحر',", "if(FEAT.uk)h+=lgSec('⚓','البحر',")
for a, b in [("أجواء اليمن", "أجواء فلسطين"), ("فوق اليمن", "فوق فلسطين"), ("في اليمن", "في فلسطين المحتلة"), ("موقف اليمن", "موقف فلسطين"),
             ("الأوقات بتوقيت اليمن", "الأوقات بتوقيت القدس"), ("'اليمن · الموقع غير محدد'", "'فلسطين · الموقع غير محدد'"),
             ("المحافظات", "المناطق"), ("المحافظة", "المنطقة"), ("محافظة", "منطقة"), ("حول اليمن", "حول فلسطين"), ("من اليمن", "من فلسطين")]:
    if a in s: s = s.replace(a, b)


# demo satellites are for the non-live preview only, centred on Palestine
rep("function seedDemo(){", "function seedDemo(){if(EMBED)return;")
rep("la=15.4*D2R,lo=(46.5+(cat%3-1)*1.2)*D2R", "la=31.5*D2R,lo=(35+(cat%3-1)*1.2)*D2R")


rep('var RQR=(location.pathname.match(/\\/(yemen|lebanon)\\//)||[])[1]||"yemen"', 'var RQR=(location.pathname.match(/\\/(yemen|lebanon|iran|sudan|palestine)\\//)||[])[1]||"palestine"')

# event types of the Palestine rules (ps_events.py), the page's icon keys
rex(r'const TYP=\{air:.*?\};', 'const TYP={siren:{n:"صفارات إنذار",c:"#ffe14d"},mis:{n:"صواريخ أو سقوط شظايا",c:"#f472d0"},int:{n:"اعتراض / دفاع جوي",c:"#35d0ff"},air:{n:"غارة جوية",c:"#ff4d4d"},drn:{n:"مسيّرة",c:"#c084fc"},hit:{n:"قصف لم يُذكر سلاحه",c:"#ff6a4d"},shl:{n:"قصف مدفعي",c:"#ff9a3c"},gun:{n:"إطلاق نار",c:"#ff9f6b"},raid:{n:"اقتحام أو اعتقال",c:"#e8b45a"},clash:{n:"اشتباكات",c:"#ffb020"},atk:{n:"طعن أو دهس أو عبوة",c:"#ffcf5c"},settler:{n:"اعتداء مستوطنين",c:"#ff7fb0"},demol:{n:"هدم أو نسف أو تجريف",c:"#d8b877"},cas:{n:"قتلى أو مصابون",c:"#ff2d55"},evac:{n:"إنذار إخلاء",c:"#f9a8d4"},disp:{n:"نزوح",c:"#9ad0ff"},xing:{n:"معابر",c:"#a7e3c4"},hum:{n:"مساعدات وإغاثة",c:"#e5e7eb"},fire:{n:"حريق",c:"#ffb020"},boom:{n:"دوي انفجارات",c:"#facc15"}};')
rep("cas:{n:'ضحايا مدنيون'", "cas:{n:'قتلى أو مصابون'"); rep("d:'قتلى أو مصابون من المدنيين'", "d:'إصابات أو قتلى لم يذكر الخبر سلاحها'")
rep("const EVX=0;", "const EVX=1;"); rep("مستوى المديرية أو المنطقة", "مستوى البلدة أو المنطقة")
rep("</head>", "<style>.bal .bx.h b,.gpr .h b{color:#7dd3fc!important}.bal .bb i.h,.gpb i.h{background:#7dd3fc!important}</style>\n</head>")   # the balance in the map's own colours
sys.path.insert(0, os.path.join(ROOT, "scripts")); import room_clean; s = room_clean.clean(s, "palestine")
open(OUT, "w", encoding="utf-8").write(s)
print("wrote", OUT, len(s.encode()) // 1024, "KB")
