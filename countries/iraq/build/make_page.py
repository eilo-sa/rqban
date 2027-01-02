#!/usr/bin/env python3
"""Build countries/iraq/index.html from the Yemen template (countries/yemen/index.html). Same method as Lebanon:
every change is an exact, checked replacement, so a template change that breaks an assumption stops the build.
Iraq is a NEUTRAL monitoring room like Iran (owner, 19 Dec 2026): no control zones, no faction colours, no coalition / Houthi / Saudi-alert parts.
Run after build_page_geo.py:  python3 countries/iraq/build/make_page.py"""
import json, os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
SRC = os.path.join(ROOT, "countries/yemen/index.html")
OUT = os.path.join(ROOT, "countries/iraq/index.html")
G = json.load(open(os.path.join(HERE, "geo_iq_page.json"), encoding="utf-8"))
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
DESC = "خريطة العراق التفاعلية من خرائط رقبان: رصد محايد للأحداث العسكرية والأمنية والداخلية، من مصادر إعلامية موثوقة، على مدار الساعة."
rep("<title>خرائط رقبان | اليمن · RQBAN MAPS</title>", "<title>خرائط رقبان | العراق · RQBAN MAPS</title>")
_i, _j = s.index("<!--seo-->"), s.index("<!--/seo-->") + len("<!--/seo-->\n")
s = s[:_i] + ('<!--seo-->\n<meta name="description" content="%s">\n<link rel="canonical" href="https://rqban.app/iraq/">\n<meta property="og:type" content="website">\n<meta property="og:site_name" content="خرائط رقبان">\n<meta property="og:locale" content="ar_SA">\n<meta property="og:title" content="خرائط رقبان | العراق">\n<meta property="og:description" content="%s">\n<meta property="og:url" content="https://rqban.app/iraq/">\n<meta property="og:image" content="https://rqban.app/icon-512-v2.png">\n<meta name="twitter:card" content="summary">\n<meta name="twitter:title" content="خرائط رقبان | العراق">\n<meta name="twitter:description" content="%s">\n<!--/seo-->\n' % (DESC, DESC, DESC)) + s[_j:]
line('<meta name="claude:search"', '<meta name="claude:search" content="RQBAN MAPS: dark neutral-monitoring map of Iraq with events from trusted sources, governorates, cities and key facilities.">')
rep("var pg=/\\/yemen(\\/|$)/.test(location.pathname)?'yemen':'home';", "var pg=/\\/iraq(\\/|$)/.test(location.pathname)?'iraq':'home';")
rep("// YEMEN THEATER", "// IRAQ THEATER")
rep("<h1>غرفة عمليات اليمن</h1>", "<h1>غرفة رصد العراق</h1>")
rep('<span><i></i>ADS-B</span><span><i></i>AIS</span>', '')
rex(r' <button class="sbtn shwb" id="shwb".*?</button>\n', "\n")
rep('aria-label="خريطة اليمن ومناطق السيطرة"', 'aria-label="خريطة العراق"')
rep('title="عرض اليمن كاملاً (0)"', 'title="عرض العراق كاملاً (0)"')
rex(r'<image id="terr" href="data:image/webp;base64,[^"]+"[^>]*/>', '<image id="terr" href="' + G["terr"]["uri"] + '" x="0" y="0" width="1" height="1" preserveAspectRatio="none"/>')
rex(r'<g id="tcn">.*?</g>', '<g id="tcn"></g>')

# ---------------------------------------------------------------- geography
line("const GEO=", "const GEO=" + J(G["GEO"]) + ";")
line("const AR=", "const AR=" + J(G["AR"]) + ";")
line("const CITIES=", "const CITIES=" + J(G["CITIES"]) + ";")
line("const TERR=", "const TERR=" + J(G["TERR"]) + ";")
rex(r"const CTRL=.*", "const CTRL=" + J(G["CTRL"]) + ";\nconst ZONE={litani:[],idf:[]};", flags=0)
rep("const c=Math.floor((lon-41)*TERR.egr),r=Math.floor((19-lat)*TERR.egr)", "const c=Math.floor((lon-TERR.ex0)*TERR.egr),r=Math.floor((TERR.ey1-lat)*TERR.egr)")
rep("LAT0=Math.cos(15*Math.PI/180)", "LAT0=Math.cos(33.2*Math.PI/180)")
rep("const X0=41.2,Y1=19.6,S=W0/(55.2-X0);", "const X0=38.3,Y1=37.7,S=W0/(49.2-X0);")
rep("const H0=(Y1-11.4)*S/LAT0;\nconst BOX=[24.5,-1.5,72.4,32.6];", "const H0=(Y1-28.8)*S/LAT0;\nconst BOX=[30,22,60,44];")
rep("const YE_BB=[41.8,12,54.6,19.1];", "const YE_BB=[38.8,29.1,48.6,37.4];")
rep(",[e,f]=P(34.4,32.3),[g,h]=P(60,12),sa=Math.min(r.width/(g-e),r.height/(h-f));return Math.min(cov,sa)}", ";return Math.min(cov,base)}")
rep("const [x1,y1]=P(41.8,19.1),[x2,y2]=P(54.8,12.0)", "const [x1,y1]=P(38.8,37.4),[x2,y2]=P(48.6,29.1)")
rep("for(let x=BOX?25:42;x<=(BOX?72:55);x++){", "for(let x=36;x<=52;x+=2){")
rep("for(let y=BOX?-1:12;y<=(BOX?32:19);y++){", "for(let y=26;y<=40;y+=2){")
_sea = [("الخليج العربي", 48.7, 29.3), ("سوريا", 39.6, 35.4), ("تركيا", 41.5, 37.45), ("إيران", 47.6, 34.6), ("الكويت", 47.6, 29.35), ("السعودية", 42.5, 29.6), ("الأردن", 38.6, 32.0)]
rex(r'g\+=`<text class="sea" x="\$\{P\(40\.6,16\.2\)\[0\]\}".*?`;',
    "g+=`" + "".join('<text class="sea" x="${P(%s,%s)[0]}" y="${P(0,%s)[1]}" font-size="${f11}">%s</text>' % (x, y, y, n) for n, x, y in _sea) + "`;")
rep("const gibsU=k=>{const o=GIBS[k],w=k==='night'?1600:1800;", "const gibsU=k=>{const o=GIBS[k],w=k==='night'?1500:1700;")
rep("BBOX=11.5,41.2,19.6,55.2&amp;WIDTH=${w}&amp;HEIGHT=${Math.round(w*8.1/14)}", "BBOX=28.8,38.3,37.7,49.2&amp;WIDTH=${w}&amp;HEIGHT=${Math.round(w*8.9/10.9)}")
rep("function gibsImg(k){const [x0,y0]=P(41.2,19.6),[x1,y1]=P(55.2,11.5);", "function gibsImg(k){const [x0,y0]=P(38.3,37.7),[x1,y1]=P(49.2,28.8);")
rep("aS=alt(15.35,44.21,sn)", "aS=alt(33.31,44.37,sn)")
rep("riseSet(15.35,44.21,now)", "riseSet(33.31,44.37,now)")
rep("const [cx0,cy0]=P(44.21,15.35)", "const [cx0,cy0]=P(44.37,33.31)")
rep("g+=[200,400,600,800].map(r=>", "g+=[150,300,450,600].map(r=>")
rep("'صنعاء الآن'", "'بغداد الآن'")
rep("<span>صنعاء الآن</span>", "<span>بغداد الآن</span>")
rep("const BXG=[['باب المندب',43.3,12.65],['البحر الأحمر',41.2,17.5],['خليج عدن',47,12.4],['بحر العرب',55,14.5],['الربع الخالي',50,20.5],['مضيق هرمز',56.4,26.5],['البحر العربي',55,14.5]];",
    "const BXG=[['الخليج العربي',49.3,29.0],['شط العرب',48.3,30.3]];")
rex(r"let BGZ=null;\nconst BHOME=\[47\.6,15\.6\],BXG2=\[.*?\];", "let BGZ=null;\nconst BHOME=[43.7,33.2],BXG2=[];")
rep("sea=g.n==='باب المندب'||/^(البحر|بحر|خليج|الربع)/.test(g.n)", "sea=g.n==='شط العرب'||/^(البحر|بحر|خليج|الخليج)/.test(g.n)")

# ---------------------------------------------------------------- features that do not apply are switched off, not deleted
rep("const EMBED=!/claude|frame/.test(location.hostname);", "const EMBED=!/claude|frame/.test(location.hostname);\nconst FEAT={coal:0,show:0,cd:0,ships:0,uk:1,flights:0,airports:0,trn:0};")
for fn, k in [("async function coalPoll(first){", "coal"), ("async function cdPoll(first){", "cd"), ("function cdStart(){", "cd"), ("async function ukLoad(){", "uk"),
              ("async function fltLoad(){", "flights"), ("async function apLoad(){", "airports"), ("async function trnLoad(){", "trn"),
              ("async function shipLoad(){", "ships"), ("async function showRun(){", "show"), ("function showPre(){", "show")]:
    rep(fn, fn + f"if(!FEAT.{k})return;")
rex(r"const JETIMG='data:image/webp;base64,[^']*';", "const JETIMG='';")
rex(r"const JETSND='data:audio/mpeg;base64,[^']*';", "const JETSND='';")
rep("lay={roads:true,nlight:false,tcolor:false,zones:true,terrain:true,events:true,night:true,gps:true,fires:true,cables:true,sats:true,rings:false,track:true,cities:true,lane:true,flights:true,ships:true,ukmto:true,airports:true,hires:true};",
    "lay={nlight:false,tcolor:false,zones:false,terrain:false,events:true,night:true,gps:true,fires:true,cables:false,sats:true,rings:false,track:true,cities:true,lane:false,flights:false,ships:false,ukmto:true,airports:false,hires:true};")
rep("const NM={nlight:'أضواء المدن ليلاً',tcolor:'صورة فضائية يومية',zones:'السيطرة',terrain:'التضاريس',events:'الأحداث',fires:'رصد حراري',cities:'المدن',track:'تتبّع الإنذارات',rings:'المسافات',flights:'الطيران',ships:'السفن',lane:'ممر الملاحة',sats:'أقمار صناعية',night:'الليل والنهار',gps:'تشويش GPS',cables:'كابلات بحرية',ukmto:'حوادث بحرية · UKMTO',airports:'المطارات اليمنية',hires:'صورة عالية الدقة عند التقريب'};",
    "const NM={nlight:'أضواء المدن ليلاً',tcolor:'صورة فضائية يومية',events:'الأحداث',fires:'رصد حراري',cities:'المدن',track:'تتبّع تلقائي',rings:'المسافات',sats:'أقمار صناعية',night:'الليل والنهار',gps:'تشويش GPS',hires:'صورة عالية الدقة عند التقريب'};")
rep("const GR=[['من الفضاء',['hires','nlight','tcolor']],['الميدان',['zones','terrain','roads','events','track','fires','cities','rings']],['الأجواء والبحر',['flights','airports','ships','ukmto','lane','sats']],['البيئة والاتصالات',['night','gps','cables']]];",
    "const GR=[['من الفضاء',['hires','nlight','tcolor']],['الميدان',['events','track','fires','cities','rings']],['الفضاء',['sats']],['البيئة والاتصالات',['night','gps']]];")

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
rep("const FLG=PXF((x,y)=>y<2?'#e11d2e':y<4?'#f1f5f3':'#3b403e','علم اليمن'),", "const FLG=PXF((x,y)=>y<2?'#e11d2e':y<4?((y===3&&x>=2&&x<=6)?'#16a34a':'#f1f5f3'):'#3b403e','علم العراق'),")
rep("h+=lgSec('◩','السيطرة الميدانية',lgItem(LGS.zone(FAC.hou.c),FAC.hou.n,'حسب الخريطة المرجعية المعتمدة','zones','.cz')+lgItem(LGS.zone(FAC.gov.c),FAC.gov.n,'','zones','.cz'));", "")
rex(r'<div class="mod"><h3>السيطرة حسب المحافظة <span class="tag rl">الخريطة المرجعية</span></h3>\$\{govTable\(\)\}<div class="srcn">[^<]*</div></div>',
    '<div class="mod"><h3>المحافظات</h3>${govTable()}<div class="srcn">مرتبة من الأكبر مساحةً · اضغط على أي محافظة لعرضها على الخريطة</div></div>')
rep("k=Math.max(view.k,base*(g.a>30000?1.3:g.a>8000?2:3))", "k=Math.max(view.k,base*(g.a>60000?1.3:g.a>15000?2:3))")
# ---------------------------------------------------------------- stubs: no demo values on the live page
rex(r"const SAMPLE=\{\n.*?\n \]\};", "const SAMPLE={\n control:{},\n events:[]};")
rex(r"let NEWS=\[\n.*?\}\];", "let NEWS=[];")
rex(r"const FLIGHTS=\[\n.*?\];", "const FLIGHTS=[];")
rex(r"const SOURCES=\[\n.*?\}\];", """const SOURCES=[
 {g:"الأخبار",n:"قائمة المصادر المعتمدة",d:"قنوات إخبارية عربية عامة، قائمة مغلقة مع مرشحات سلامة الصياغة. إعلام الفصائل المسلحة والإعلام الرسمي الإيراني غير مستخدم."},
 {g:"الرصد الفضائي",n:"NASA FIRMS",d:"نقاط الحرائق والحرارة من أقمار VIIRS وMODIS."},
 {g:"الرصد الفضائي",n:"NASA Black Marble",d:"الإضاءة الليلية اليومية."},
 {g:"الجغرافيا",n:"Natural Earth",d:"حدود العراق ومحافظاته ومدنه (بيانات مفتوحة). مواقع المنشآت والقواعد تقريبية."}];""")
rex(r"const SNR=\[\n.*?\}\];", "const SNR=[];")
for nm in ["CABLES", "LANDS", "FRONTS", "LANE"]: line("const %s=" % nm, "const %s=[];" % nm)
rep("const FIRES=[[45.35,15.55],[45.7,15.4],[47.0,14.7],[48.6,15.9],[44.95,15.3],[43.0,14.9],[45.9,15.1],[49.3,14.6]];let FIRELIVE=false,FIREU='',FIRETOP='مأرب · شبوة';", "const FIRES=[];let FIRELIVE=false,FIREU='',FIRETOP='';")
rep("let TKQ=[],tkI=-1,tkT=0;", "if(EMBED)NEWS=[];\nlet TKQ=[],tkI=-1,tkT=0;")
rep("gj('data/breaking.json'),gj('data/news.json')", "gj('data/breaking.json'),Promise.resolve({items:[]})")
rep("[NET.now+'%','الإنترنت',NETLIVE?1:0]", "[(EMBED&&!NETLIVE)?'—':NET.now+'%','الإنترنت',NETLIVE?1:(EMBED?2:0)]")
rep("[FIRES.length,'نقاط حرارية',FIRELIVE?1:0]", "[(EMBED&&!FIRELIVE)?'—':FIRES.length,'نقاط حرارية',FIRELIVE?1:(EMBED?2:0)]")


# ---------------------------------------------------------------- Show 2 never runs here; tabs / indicators of Yemen-only feeds
rep("if(/lebanon/i.test(location.pathname))return false;return SHOW2_LIVE", "if(/lebanon|iran|sudan|palestine|iraq/i.test(location.pathname))return false;return SHOW2_LIVE")
rep(",flights:['الطيران',FLIGHTS.length],ships:['الملاحة',SHIPS.length||UK.length||''],tv:['البث',''],coal:['التحالف',''],", ",ships:['الملاحة · الخليج',UK.length||''],tv:['البث',''],")
rep("[FLIGHTS.length,'طائرة',FLTLIVE?1:0],", "")
rep("[TRN?Math.round(TRN.avg7):'—','عبور باب المندب/يوم',TRN?1:0],", "")
rep("const CI=['ev','net','gps','fire','fl','sat','st',", "const CI=['ev','net','gps','fire','sat',")
rep("⚠ حدود السيطرة حسب الخريطة المرجعية المعتمدة. الأحداث والحركة والمؤشرات المعلّمة DEMO عيّنات للعرض.", "⚠ رصد محايد: الأحداث والمؤشرات المعلّمة DEMO عيّنات للعرض فقط.")
rep("h+=lgSec('⚠','إنذارات الدفاع المدني · السعودية',", "if(FEAT.cd)h+=lgSec('⚠','إنذارات الدفاع المدني · السعودية',")
rep("h+=lgSec('⚓','البحر',", "if(FEAT.uk)h+=lgSec('⚓','البحر',")
for a, b in [("أجواء اليمن", "أجواء العراق"), ("فوق اليمن", "فوق العراق"), ("في اليمن", "في العراق"), ("موقف اليمن", "موقف العراق"),
             ("الأوقات بتوقيت اليمن", "الأوقات بتوقيت بغداد"), ("'اليمن · الموقع غير محدد'", "'العراق · الموقع غير محدد'")]:
    if a in s: s = s.replace(a, b)


# demo satellites are for the non-live preview only, centred on Iraq
rep("function seedDemo(){", "function seedDemo(){if(EMBED)return;")
rep("la=15.4*D2R,lo=(46.5+(cat%3-1)*1.2)*D2R", "la=33.2*D2R,lo=(43.7+(cat%3-1)*1.2)*D2R")


rep('var RQR=(location.pathname.match(/\\/(yemen|lebanon)\\//)||[])[1]||"yemen"', 'var RQR=(location.pathname.match(/\\/(yemen|lebanon|iran|sudan|palestine|iraq)\\//)||[])[1]||"iraq"')

# event types of the Iraq rules (neutral names), replacing the Yemen set
rex(r'const TYP=\{air:.*?\};', 'const TYP={strike:{n:"ضربة جوية أو صاروخية",c:"#ff4d4d"},intercept:{n:"اعتراض / دفاع جوي",c:"#35d0ff"},blast:{n:"انفجار",c:"#ff9a3c"},fire:{n:"حريق أو حادث صناعي",c:"#ffd23c"},protest:{n:"احتجاج",c:"#b48cff"},security:{n:"إجراء أمني",c:"#8aa0b5"},outage:{n:"انقطاع",c:"#6ee0b0"},naval:{n:"حادث بحري",c:"#4d9bff"},mov:{n:"تحرك عسكري",c:"#d0d0d0"},boom:{n:"دوي انفجارات",c:"#facc15"}};', flags=0)
# ---- northern Gulf watch (owner, 25 Dec 2026): official UKMTO incidents off Basra / Umm Qasr / Khor al-Zubair (countries/iraq/scripts/fetch_sea.py)
for a, b in [("لا حوادث مسجّلة في البحر الأحمر وخليج عدن خلال 45 يوماً.", "لا حوادث مسجّلة قبالة البصرة وأم قصر وخور الزبير خلال 45 يوماً."),
             (" if(tab==='ships')h=ukHTML()+trnHTML()+", " if(tab==='ships')h=ukHTML()+'<div class=\"srcn\">المصدر: البلاغات الرسمية لمركز عمليات التجارة البحرية البريطاني (UKMTO) في شمال الخليج العربي</div>';else if(0)h=ukHTML()+trnHTML()+")]:
    rep(a, b)
sys.path.insert(0, os.path.join(ROOT, "scripts")); import room_clean; s = room_clean.clean(s, "iraq")
open(OUT, "w", encoding="utf-8").write(s)
print("wrote", OUT, len(s.encode()) // 1024, "KB")
