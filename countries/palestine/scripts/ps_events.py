#!/usr/bin/env python3
"""Occupied-Palestine event rules. Pure functions, no network.
Owner, 19 Dec 2026: Gaza, the West Bank and the occupied 1948 lands; the occupation's army is named «جيش الاحتلال الإسرائيلي»;
the other actors only as the text names them. An event is placed only when the text names ONE known place (a region only
when no town / site is named: its centre with a wide ring); an unknown place is skipped, never guessed.
Kinds use the page's icon keys (EVK): air, drn, mis, shl, clash, cas, int, hum, boom."""
import json, os, re, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "scripts"))
from boom import heard_only
import multiplace
HERE = os.path.dirname(os.path.abspath(__file__))
_N = str.maketrans({"أ": "ا", "إ": "ا", "آ": "ا", "ى": "ي", "ة": "ه"})
def norm(x): return re.sub(r"[ً-ٰٟـ]", "", x or "").translate(_N)
def R(p): return re.compile(norm(p))

LABEL = {"air": "غارة جوية", "drn": "هجوم بمسيّرة", "mis": "إطلاق صواريخ / قذائف صاروخية", "shl": "قصف مدفعي أو إطلاق نار", "clash": "اقتحام / توغل / اشتباك / اعتقالات",
         "cas": "اعتداء على مدنيين (مستوطنون، هدم، استهداف تجمعات)", "int": "اعتراض / دفاع جوي", "hum": "حدث إنساني (مساعدات، نزوح، معابر)", "boom": "دوي انفجارات — السبب غير معروف"}
TALK = R(r"يدين|تدين|ادانه|ندد|يهدد|تهدد|يحذر|تحذر|يتوعد|مباحثات|مفاوضات|محادثات|يلتقي|اجتماع|مؤتمر|تحليل|خبير|محلل|ذكري|عقوبات|يطالب|تطالب|يدعو|تدعو|يرحب|ترحب|"
         r"زياره|يستقبل|بحث|استراتيجيه|خطه|الكنيست|انتخابات|استطلاع|محكمه|قانون|تصويت|الحكومه الاسرائيليه تقرر|سنضع|سيستمر|نعمل علي|الاوضاع|منظمات|منظمه|اليونيسف|يونيسف|مسؤولون من|لم يؤد|تقرير")
LIVE = R(r"غاره|غارات|قصف|انفجار|اشتباك|اقتحم|اقتحام|توغل|مسير|اعتراض|صاروخ|شهيد|شهداء|استشهاد|قتلي|مقتل|اصابه|اصابات|اعتقال|هدم|اطلاق نار|استهدف")
TALLY = re.compile(r"(?<!\d)(\d{2,4})\s*(?:غارة|غارات|ضربة|عملية|عمليات|هجوم|هجمات|اقتحام|اقتحامات)")
RULES = [
    ("int", R(r"شظايا\s+(?:\S+\s+){0,2}?(?:اعتراضي\S*|الاعتراض)|(?:القبه الحديديه|الدفاع الجوي|الدفاعات الجويه|منظومه حيتس|مقلاع داوود)\s+(?:\S+\s+){0,4}?(?:تعترض|اعتراض|تتصدي)|اعتراض(?:ات)?\s+(?:\S+\s+){0,3}?(?:ال)?(?:صاروخ|صواريخ|مسير|قذيف|هدف)|(?:صفارات|صافرات)\s+(?:ال)?انذار|دوي (?:صفارات|صافرات)")),
    ("drn", R(r"مسيره|مسيرات|بمسيره|طائره مسيره|كواد كابتر|كوادكابتر|درون")),
    ("air", R(r"غاره|غارات|الطيران الحربي|سلاح الجو|قصف جوي|ضربه جويه|ضربات جويه|طائرات حربيه|مقاتلات")),
    ("mis", R(r"اطلاق\s+(?:\S+\s+){0,2}?(?:صاروخ|صواريخ|قذائف صاروخيه|رشقه)|رشقه صاروخيه|صاروخ|صواريخ")),
    ("cas", R(r"(?:من قبل|علي يد|بايدي)\s+(?:\S+\s+)?مستوطن|رش\w*\s+(?:\S+\s+){0,3}?بالغاز\s+(?:\S+\s+){0,3}?مستوطن|مستوطن\w*\s+(?:\S+\s+){0,3}?(?:يهاجم|يهاجمون|هاجم|اعتداء|اعتداءات|يحرقون|احرق|اقتحم|يقتحمون)|اعتداء\w*\s+(?:\S+\s+){0,2}?مستوطن|هجوم\s+(?:\S+\s+){0,2}?مستوطن|"
              r"هدم\s+(?:\S+\s+){0,3}?(?:منزل|منازل|منشا|مبني|مباني)|استهداف\s+(?:\S+\s+){0,3}?[لب]?(?:مخيم|مراكز ايواء|مركز ايواء|منتظري المساعدات|طالبي المساعدات|خيام|خيمه|مدرسه|مستشفي|نازحين)|مجزره")),
    ("shl", R(r"قصف مدفعي|المدفعيه|قذائف|قذيفه|اطلاق نار|اطلاق النار|اطلق النار|رصاص|نيران|اطلاق\s+(?:ال)?نار|(?<![\w])(?:و|ب)?قصف(?![\w])|قصفت|يقصف")),
    ("clash", R(r"اقتحام|اقتحم|تقتحم|يقتحم|توغل|تتوغل|(?:تتقدم|تقدم|يتقدم)\s+(?:\S+\s+){0,3}?(?:من|نحو|باتجاه)|اليات عسكريه|اشتباك|اشتباكات|مواجهات|اعتقال|اعتقالات|حمله اعتقالات|مداهمه|عمليه عسكريه|كمين|تفجير عبوه|عبوه ناسفه|عمليه طعن|طعن|دهس|عمليه اطلاق")),
    ("boom", R(r"(?<![\w])(?:انفجار|انفجارات)\s+(?:ضخم\w*|عنيف\w*|قوي\w*|متتالي\w*|كبير\w*|في|يهز|تهز)")),   # 2 Jan 2027: «انفجارات ضخمة في منطقة تل أبيب ووسط إسرائيل»: explosions, cause not stated
    ("hum", R(r"شاحنات المساعدات|قافله مساعدات|المساعدات|معبر|المعابر|نزوح|نازحين|اخلاء|انذار بالاخلاء|المجاعه|سوء التغذيه|الاونروا|بسبب البرد|غرق الخيام|خيام النازحين")),
]
ACTORS = [("جيش الاحتلال الإسرائيلي", R(r"جيش الاحتلال|الجيش الاسرائيلي|قوات الاحتلال|الاحتلال|القوات الاسرائيليه|الطيران الاسرائيلي|طائرات الاحتلال|اسرائيل")),
          ("المستوطنون", R(r"مستوطن")),
          ("حماس / كتائب القسام", R(r"حماس|القسام")), ("سرايا القدس", R(r"سرايا القدس|الجهاد الاسلامي"))]
OTHER = R(r"لبنان|بيروت|حزب الله|الضاحيه|الليطاني|اليونيفيل|اوكرانيا|كييف|الكرملين|موسكو|اليمن|صنعاء|الحوثي|الحديده|ايران|طهران|سوريا|دمشق|العراق|بغداد")
def actors(t):
    t = norm(t); return [a for a, rx in ACTORS if rx.search(t)]

RECAP = R(r"(?:علي|على)\s+مدار\s+(?:ال)?(?:يوم|ساعات|ليل|الليل)|طوال\s+(?:ال)?يوم|منذ\s+(?:فجر|صباح|بدايه|مطلع)\s+(?:اليوم|العام|عام|الصباح|20\d\d)|منذ\s+الفجر|موجه\s+(?:من\s+)?(?:ال)?غارات|(?:استهل|تستهل|يستهل)\s+(?:\S+\s+){0,3}?العام|في\s+(?:بدايه|مطلع)\s+(?:ال)?عام\s+(?:ال)?جديد")
TEASER = R(r"تفاصيل\s+(?:اوفي|اكثر|اوسع)\s+(?:مع|في)|(?:بيانات|معطيات|ارقام)\s+(?:\S+\s+)?(?:ترصد|تكشف|تظهر)")   # 2 Jan 2027: «بيانات إسرائيلية ترصد إطلاق عشرات الصواريخ… تفاصيل أوفى مع مراسل الشرق»: a summary teaser
RECAP_LEAD = R(r"^(?:[^:]{0,70}:\s*)?(?:ارتفاع|ترتفع)\s+(?:عدد|حصيله)")
SOLIDARITY = R(r"(?:مسيره|مسيرات|وقفه|وقفات|تظاهره|تظاهرات|مظاهره|مظاهرات)\s+(?:\S+\s+){0,6}?تضامن|تضامنا\s+مع")
ON_OTHER = R(r"خامنئي|المرشد الايراني|(?:التقديرات|تقديرات|التقييمات)\s+في\s+(?:تل ابيب|اسرائيل)|(?:ضربات|ضرباتها|ضرباتهما|غارات|غاراتها|هجمات|هجماتها|هجوم|عمليه|عمليات)\s+(?:\S+\s+){0,2}?(?:علي|ضد)\s+(?:ايران|طهران|لبنان|اليمن|الحوثيين|سوريا|العراق)")
SYRIA = R(r"(?:اعلام|الاعلام|التلفزيون|وكاله)\s+(?:ال)?سوري|(?:ب|في\s+)?ريف\s+(?:القنيطره|درعا|دمشق)")
NO_FIRE = R(r"(?:دون|بدون|عدم|لم\s+يتم|لم\s+يسجل|لم\s+تسجل)\s+(?:ال)?(?:اطلاق|سقوط|تسجيل|رصد)\s+(?:اي\s+)?(?:صاروخ|صواريخ|قذيف\w*)")
FACTION_TALK = R(r"^\s*(?:حركه\s+)?(?:حماس|الجهاد الاسلامي|فتح)\s*:\s*(?:\S+\s+){0,12}?(?:تصعيد|جرائم|جريمه|خرق|خروقات|انتهاك)")
CEASE = R(r"(?:اتفاق\s+)?وقف\s+(?:ال)?(?:اطلاق\s+(?:ال)?نار|النار|الحرب)")
LEAD_TALK = R(r"يدعو|تدعو|يدين|تدين|يحث|تحث|يطالب|تطالب|يرحب|ترحب|مؤتمر صحفي|خلال مؤتمر|رغم تعهد|رغم اتفاق|في تصريح|في كلمه|علي المجتمع الدولي|نطالب|نناشد|يناشد|تناشد")
def _lead(t):
    body = t.split(":", 1)[1] if ":" in t[:70] else t   # after a source prefix («مراسل الجزيرة:»), the sentence itself
    return " ".join(t.split()[:7]) + " | " + " ".join(body.split()[:5])
# owner, 22 Dec: field verbs the rules missed — demolitions / bulldozing / demolition orders (cas), arrests, raids, a special
# force infiltrating, beatings by soldiers (clash). Placed before «hum», after the weapon rules.
_HUM = [i for i, (k, _) in enumerate(RULES) if k == "hum"][0]
RULES[_HUM:_HUM] = [
    ("cas", R(r"(?:تنسف|ينسف|نسفت|نسف|عمليات نسف)\s+(?:\S+\s+){0,2}?(?:مبان|مباني|منازل|منزل|بنايات|مربعات)|(?:تجرف|يجرف|جرفت|تجريف)\s+(?:\S+\s+){0,2}?(?:اراض|اراضي|ارض|اشجار|شوارع)|"
              r"اخطار\w*\s+(?:\S+\s+){0,4}?(?:بالهدم|بهدم|هدم|بوقف العمل|بوقف البناء)|(?:تهدم|يهدم|هدمت)\s+(?:\S+\s+){0,2}?(?:منزل|منازل|منشا\w*|مبني|مباني|غرف)")),
    ("clash", R(r"(?<![\w])(?:تعتقل|يعتقل|اعتقلت|اعتقل)(?![\w])|(?:دهمت|داهمت|تداهم|يداهم|تدهم)\s|تسلل\w*\s+(?:\S+\s+){0,2}?(?:قوه|وحده)|قوه (?:خاصه|اسرائيليه خاصه)\s+(?:\S+\s+){0,2}?تسلل|"
                r"(?:الاعتداء|اعتداء|تعتدي|يعتدي|اعتدت|اعتدي)\s+(?:\S+\s+){0,4}?(?:بالضرب|قوات الاحتلال|جنود الاحتلال|الاحتلال|طاقم|طواقم)|بالضرب علي يد")),
]
LIVE = R(LIVE.pattern + r"|نسف|تنسف|ينسف|تجرف|تجريف|تعتقل|يعتقل|اعتقلت|دهمت|داهمت|تداهم|تسلل|اعتداء|تعتدي|بالضرب|اخطار")
def kind(text):
    t = CEASE.sub(" ", norm(text))
    if LEAD_TALK.search(_lead(t)): return None
    if re.search(r"متاثر\w*\s+(?:ب)?(?:اصاب|جراح)", t) and re.search(r"سابق|سابقه|قبل\s+(?:ايام|اسابيع|اشهر)", t): return None   # died of an earlier strike
    if OTHER.search(t) and not place(text): return None   # another arena, no place here: that room's event
    if any(int(n) >= 20 for n in TALLY.findall(text or "")): return None
    if RECAP.search(t) or RECAP_LEAD.search(t) or TEASER.search(t): return None   # 1 Jan: «مصادر في مستشفيات غزة: 17 شهيدا… منذ فجر اليوم», «استهل قطاع غزة العام الجديد بموجة غارات…»: a running toll / day's recap, the strikes themselves are on the map
    if SOLIDARITY.search(t) or SYRIA.search(t): return None
    if ON_OTHER.search(t): return None   # 1 Jan: «الولايات المتحدة وإسرائيل تستأنفان ضرباتهما على إيران… تل أبيب»: strikes on another room's country   # 1 Jan: «مسيرة في مدينة اسطنبول التركية تضامنا مع… غزة» (a march, not a drone); «إعلام سوري: القوات الإسرائيلية تتوغل… بريف القنيطرة» (Syria)
    if FACTION_TALK.search(t): return None
    if NO_FIRE.search(t): return None   # 1 Jan: «كوشنير: عام 2026 انتهى دون إطلاق أي صاروخ من قطاع غزة»: says nothing was fired   # 1 Jan: «حماس: غارات الاحتلال على الأحياء السكنية… تصعيد عدواني خطير وجرائم جديدة»: a faction's statement
    if TALK.search(t) and not LIVE.search(t): return None
    if heard_only(text): return "boom"
    for k, rx in RULES:
        if rx.search(t): return k
    return None

_P = json.load(open(os.path.join(HERE, "places_ps.json"), encoding="utf-8"))
PLACES = {}
def _add(key, p):
    key = norm(key).strip()
    if len(key) >= 3: PLACES.setdefault(key, []).append(p)
for p in _P["places"]:
    if p["ar"] == "غزة": _add("مدينة غزة", p); _add("مدينتي غزة", p); _add("شرق غزة", p); _add("شرقي غزة", p); _add("غرب غزة", p); continue   # bare «غزة» is the Strip (below), the city only when named so
    _add(p["ar"], p)
for pr in _P["provinces"]: _add(pr["ar"], {"ar": pr["ar"], "k": "province", "acc": 4, "lat": pr.get("lat"), "lon": pr.get("lon")})
ALIAS = {"غزه": "قطاع غزة", "الضفه": "الضفة الغربية", "شمال غزه": "بيت لاهيا", "مدينه غزه": "غزة"}
SRC_PRE = R(r"^\s*(?:مصدر|مصادر|مستشفي|مجمع|مراسل|مراسله|الاسعاف|الهلال|وزاره|الدفاع المدني|جهاز|مدير|المدير|رئيس|الناطق|المتحدث)[^:]{0,60}:")
MULTI = R(r"مناطق (?:متفرقه|عده|مختلفه)|عده مناطق|انحاء (?:متفرقه من )?(?:القطاع|قطاع غزه)")
def place(text):
    n = norm(text); m = SRC_PRE.search(n)
    if m:   # «مصدر طبي بمستشفى الشفاء: … جنوب مدينة غزة»: the place is in the report, not in its source
        p = _place(n[m.end():])
        if p: return p
    if MULTI.search(n) and re.search(r"غزه|القطاع", n): return _place("قطاع غزة")
    return _place(text)
def _place(text):
    t = " " + norm(text) + " "
    hits = []
    for key, ps in PLACES.items():
        if re.search(r"(?<![\w])(?:[وفبل]{1,2}|في )?(?:ال)?" + re.escape(key) + r"(?![\w])", t): hits.append((len(key), key, ps))
    if not hits and re.search(r"غلاف\s+(?:قطاع\s+)?غزه", t): return None   # 2 Jan 2027: «صفارات إنذار في ناحل عوز بغلاف غزة» is inside Israel, not the Strip
    if not hits and re.search(r"(?<![\w])(?:[وفبل]{1,2})?(?:قطاع |شمال |جنوب |وسط )?غزه(?![\w])", t) and re.search(r"(?<![\w])(?:[وفبل]{1,2})?الضفه(?![\w])", t): return None   # 1 Jan: «قتلى في غزة واقتحامات بالضفة»: two arenas, no one place
    if not hits and re.search(r"(?<![\w])(?:[وفبل]{1,2})?(?:قطاع |شمال |جنوب |وسط )?غزه(?![\w])", t):
        hits.append((3, "قطاع غزه", PLACES.get(norm("قطاع غزة"), [])))
    if not hits and re.search(r"(?<![\w])(?:[وفبل]{1,2})?الضفه(?![\w])", t):
        hits.append((3, "الضفه الغربيه", PLACES.get(norm("الضفة الغربية"), [])))
    pts = []
    for ln, key, ps in sorted(hits, key=lambda h: -h[0]):
        if any(key != k2 and key in k2 for _, k2, _ in hits): continue
        ps = [p for p in ps if p.get("lat") is not None]
        if ps: pts.append((key, ps[0]))
    if any(p.get("k") != "province" for _, p in pts): pts = [(k, p) for k, p in pts if p.get("k") != "province"]
    # «مدينة غزة» with one of its own neighbourhoods (within 5 km): the neighbourhood
    city = [p for k, p in pts if k in (norm("مدينة غزة"), norm("مدينتي غزة"))]
    if city and len(pts) > 1:
        c = city[0]; near = [(k, p) for k, p in pts if p is not c and abs(p["lat"] - c["lat"]) < .045 and abs(p["lon"] - c["lon"]) < .05]
        if len(near) == len(pts) - 1: pts = near
    # «X قضاء/محافظة Y»: the village X, Y only names its district
    if len(pts) > 1:
        dist = [k for k, _ in pts if re.search(r"(?:قضاء|محافظه|محافظات|شرق|غرب|شمال|جنوب)\s+(?:ال)?" + re.escape(k) + r"(?![\w])", t)]
        rest = [(k, p) for k, p in pts if k not in dist]
        if dist and rest: pts = rest
    # «مواصي بلدة القرارة في خان يونس»: «X في Y» right after a nearer place X, Y (within 10 km) only contains it (1 Jan)
    if len(pts) > 1:
        cont = [k for k, p in pts if any(k2 != k and re.search(r"(?<![\w])(?:ال)?" + re.escape(k2) + r"\s+(?:في|ب)\s*(?:مدينه\s+|محافظه\s+)?(?:ال)?" + re.escape(k) + r"(?![\w])", t) and abs(p2["lat"] - p["lat"]) < .09 and abs(p2["lon"] - p["lon"]) < .1 for k2, p2 in pts)]
        rest = [(k, p) for k, p in pts if k not in cont]
        if cont and rest: pts = rest
    uniq = {(round(p["lat"], 2), round(p["lon"], 2)) for _, p in pts}
    if len(uniq) != 1: return None
    return pts[0][1]

_C = json.load(open(os.path.join(HERE, "ctrl_ps.json"), encoding="utf-8"))
def _in_ring(x, y, r):
    c = False; j = len(r) - 1
    for i in range(len(r)):
        xi, yi = r[i]; xj, yj = r[j]
        if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi) + xi: c = not c
        j = i
    return c
def inside(lon, lat, mp): return any(_in_ring(lon, lat, p[0]) and not any(_in_ring(lon, lat, h) for h in p[1:]) for p in mp)
def side_at(lon, lat):
    """inside Gaza: 'hou' = where the occupation army is deployed, 'gov' = the rest of the Strip; elsewhere None"""
    return "hou" if inside(lon, lat, _C["hou"]) else "gov" if inside(lon, lat, _C["gov"]) else None

MANY = {"boom", "int", "mis", "air", "drn", "shl"}   # a report of these may list several towns, each one an incident of its own (scripts/multiplace.py)
def places(text, k=None):
    p = place(text)
    return [p] if p else multiplace.listed(text, sys.modules[__name__]) if k in MANY else []

def event(text):
    k = kind(text)
    if not k: return None
    L = places(text, k); p = L[0] if L else None
    return {"kind": k, "label": LABEL[k], "actors": actors(text),
            "places": [{"ar": q["ar"], "lat": q["lat"], "lon": q["lon"], "acc": q.get("acc", 3)} for q in L],
            "place": ({"ar": p["ar"], "lat": p["lat"], "lon": p["lon"], "acc": p.get("acc", 3)} if p else None)}
