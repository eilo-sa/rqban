#!/usr/bin/env python3
"""Iraq event rules. Pure functions, no network.
Neutral monitoring like Iran (owner decision, 19 Dec 2026): events are described, never coloured. Actors are named only as the text
names them, with descriptive labels («القوات العراقية»، «الحشد الشعبي»، «فصائل مسلحة»، «تنظيم داعش»، «القوات التركية» …); no «legitimate / militia» language.
An event is placed only when the text names ONE place from places_iq.json; an ambiguous or unknown place is skipped, never guessed."""
import json, os, re, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "scripts"))
from boom import heard_only
import multiplace
HERE = os.path.dirname(os.path.abspath(__file__))
_N = str.maketrans({"أ": "ا", "إ": "ا", "آ": "ا", "ى": "ي", "ة": "ه"})
def norm(x): return re.sub(r"[ً-ٰٟـ]", "", x).translate(_N)
def R(p): return re.compile(norm(p))

LABEL = {"strike": "ضربة جوية أو صاروخية", "intercept": "اعتراض / دفاع جوي", "blast": "انفجار", "fire": "حريق أو حادث صناعي",
         "protest": "احتجاج", "security": "إجراء أمني", "outage": "انقطاع (كهرباء/إنترنت/مياه)", "naval": "حادث بحري", "mov": "تحرك عسكري", "boom": "دوي انفجارات — السبب غير معروف"}
# not an incident: stances, talks, analysis, anniversaries
TALK = R(r"يدين|تدين|ادانه|ندد|يهدد|تهدد|تهديد|يحذر|تحذر|يتوعد|تصريح|مباحثات|مفاوضات|محادثات|يلتقي|اجتماع|مؤتمر صحفي|تحليل|خبير|محلل|ذكرى|عقوبات|يعلن عن عقوبات|يطالب|تطالب|يدعو|تدعو|يرحب|ينفي|تنفي|متمسك\w*|موقفنا|شروطنا|شروط\w* للتفاوض|اعاده الوضع الطبيعي|نعمل علي|ملتزم\w*|قمه|قمة")
LIVE = R(r"غاره|غارات|قصف|انفجار|انفجارات|اشتباك|اعتراض|حريق|مظاهرات|احتجاج|اعتقال|انقطاع")
RULES = [  # first match wins; order matters
    ("intercept", R(r"(?:سقوط|تساقط|سقطت)\s+(?:ال)?شظايا\s+(?:\S+\s+){0,1}?(?:ال)?(?:اعتراض|اعتراضي|اعتراضيه|الاعتراض|صواريخ اعتراضيه)|تصدي\s+(?:منظومه\s+|منظومات\s+)?(?:ال)?(?:دفاع|دفاعات)\s+(?:ال)?(?:جوي|جويه)|(?:الدفاع الجوي|الدفاعات الجويه)\s+(?:\S+\s+){0,6}?(?:تتصدي|يتصدي|تصدت|تصدي|تعترض|اعتراض|تفعيل|تشتبك|تسقط|اسقاط)|اعتراض\s+(?:\S+\s+){0,3}?(?:مسير|صاروخ|هدف|اهداف)|اسقاط\s+(?:\S+\s+){0,3}?(?:مسير|طائره)|تفعيل (?:منظومه |منظومات )?(?:ال)?دفاع(?:ات)? (?:ال)?جو")),
    ("strike", R(r"(?<![\w])(?:قصف|اعتداء|ضربه|ضربات|غارات|الضربات|القصف)\s+(?:\S+\s+){0,2}?(?:استهدف|يستهدف|تستهدف|استهدفت|طال|يطال|تطال|علي)\s|(?:اعتداءات|ضربات)\s+(?:\S+\s+){0,1}?(?:تطال|طالت)|استهداف\s+(?:\S+\s+){0,1}?(?:ل|لل|ب)?(?:مقر|مقرات|مقار|معسكر|قاعده|(?:ال)?سفاره|دائره|مبني|منشاه|محطه|مصفي|شركه)|(?:انفجار|سقوط)\s+(?:ال)?(?:مسيره|مسيرتين|مسيرات|طائره مسيره|طائرتين مسيرتين)|(?<![\w])(?:قصف|القصف)\s+(?:ال)?(?:مقر|مقار|مقرات|معسكر|قاعده)|استهداف\s+(?:ثان|ثاني|جديد|اخر)\s|تعرض\S*\s+(?:\S+\s+){0,4}?(?:ل|الي\s+)(?:\d+\s*)?(?:ال)?(?:هجوم|هجمات|اعتداء|اعتداءات|قصف|ضربه|ضربات)|(?:هجوم|استهداف|ضربه|قصف)\s+(?:\S+\s+){0,3}?(?:بطائره مسيره|بطائرات مسيره|بمسيره|بمسيرات|بصاروخ|بصواريخ|بالصواريخ|بقذائف|بالكاتيوشا)|كاتيوشا|سقوط\s+(?:\S+\s+){0,2}?(?:صاروخ|صواريخ|قذيف|مسيره)|قصف (?:تركي|مدفعي|ايراني)|القصف التركي|طائره مسيره (?:تستهدف|تقصف)|مسيره (?:تستهدف|تقصف)|غاره|غارات|غارتان|قصف جوي|ضربه جويه|ضربات جويه|ضربه صاروخيه|ضربات صاروخيه|استهداف\s+(?:\S+\s+){0,4}?(?:بصواريخ|بمسيرات|بصاروخ|بغارات)|قصف\s+(?:\S+\s+){0,3}?(?:بالصواريخ|بالمسيرات)|هجوم (?:جوي|صاروخي)|هجوم بمسيرات|(?<![\w])(?<!لا )(?:\d+\s*)?استهدافات\s+(?:جويه\s+)?(?:طالت|تطال|استهدفت)|(?:مشاهد|لحظه|فيديو)\s+(?:ل|ال)استهداف\s|(?<![\w])(?<!لا )(?<!من )(?:هجوم|هجمات)\s+(?:\S+\s+){0,1}?(?:يستهدف|تستهدف|استهدف|استهدفت)\s|(?<![\w])(?:هجوم|هجمات)\s+(?:بمسيرتين|بطائرتين مسيرتين)")),
    ("blast", R(r"عبوه ناسفه|عبوات ناسفه|سياره مفخخه|حزام ناسف|انتحاري|انفجار|انفجارات|دوي انفجار|دوي انفجارات|تفجير|صوت انفجار")),
    ("fire", R(r"حريق|اندلاع حريق|نشب حريق|احتراق")),
    ("protest", R(r"مظاهرات|تظاهر|احتجاجات|محتجون|متظاهرون|اضراب|اعتصام")),
    ("security", R(r"هجوم\s+(?:\S+\s+){0,2}?(?:لداعش|لتنظيم داعش|ارهابي)|(?:عناصر|خلايا|خليه)\s+(?:من\s+)?(?:تنظيم\s+)?داعش|عمليه (?:امنيه|عسكريه|انزال)|كمين|اختطاف|خطف|اعتقال|اعتقالات|اعدام|اعدمت|اغتيال|اشتباك مسلح|هجوم مسلح|اطلاق نار|اعتقلت|مداهمه")),
    ("outage", R(r"انقطاع (?:ال)?(?:كهرباء|تيار|انترنت|مياه|الاتصالات)|قطع (?:ال)?(?:انترنت|كهرباء)|انقطاع واسع|عتمه")),
    ("naval", R(r"احتجاز\s+(?:\S+\s+){0,2}?(?:ناقله|سفينه)|استهداف\s+(?:\S+\s+){0,2}?(?:ناقل\w*|سفين\w*|سفن)|ناقله نفط|ناقلات نفط|ناقله غاز|(?:اصابه|اصابات|تعرض|تعرضت|انفجار)\s+(?:\S+\s+){0,3}?(?:ناقل\w*|سفين\w*|سفن)|الغام بحريه|لغم بحري|زوارق (?:الحرس|سريعه)|مناوره بحريه")),
    ("mov", R(r"(?:دخول|انتشار|اعاده انتشار)\s+(?:\S+\s+){0,2}?(?:قطعات|قطعاتها|القوات|قوات)|(?:تتم|تكمل|اكمال|اتمام)\s+(?:\S+\s+){0,2}?(?:انتشار|دخول)|تسلم\w*\s+(?:ال)?ملف (?:ال)?امني|(?:حشد|تحرك|نشر|ارسال)\s+(?:\S+\s+){0,3}?(?:قوات|حاملات|حاملة|قاذفات|مقاتلات|منظومه|منظومات)")),
]
# descriptive actors, only when the text names them
ACTORS = [("القوات العراقية", R(r"القوات العراقيه|الجيش العراقي|القوات الامنيه|قياده العمليات|جهاز مكافحه الارهاب|الشرطه الاتحاديه|خليه الاعلام الامني|الدفاع الجوي العراقي")),
          ("الحشد الشعبي", R(r"الحشد الشعبي")), ("فصائل مسلحة", R(r"فصائل مسلحه|الفصائل المسلحه|كتائب حزب الله|النجباء|المقاومه الاسلاميه في العراق|فصيل مسلح")),
          ("تنظيم داعش", R(r"داعش|تنظيم الدوله")), ("البيشمركة", R(r"البيشمركه|اقليم كردستان|حكومه الاقليم")),
          ("القوات التركية", R(r"تركي|تركيا|الجيش التركي")), ("حزب العمال الكردستاني", R(r"العمال الكردستاني|بي كي كي|pkk")),
          ("إيران", R(r"ايران|الحرس الثوري")), ("إسرائيل", R(r"اسرائيل|الجيش الاسرائيلي|سلاح الجو الاسرائيلي")),
          ("الولايات المتحدة / التحالف", R(r"الولايات المتحده|امريكا|القوات الامريكيه|الجيش الامريكي|البنتاغون|القياده المركزيه|التحالف الدولي"))]
# another room's actors / arenas: such a post is not an Iraq event even when it names Iraq in passing
FOREIGN = R(r"حوثي|الحوثيين|انصار الله|حماس|غزه|قطاع غزه|الضفه|اليمن|صنعاء|الحديده|لبنان|بيروت|الضاحيه|السودان|الخرطوم|ليبيا|اوكرانيا|روسيا|طهران|اصفهان")
def actors(t):
    t = norm(t); return [a for a, rx in ACTORS if rx.search(t)]

def kind(text):
    """Event kind or None. A statement / stance / meeting is never an event unless a live incident word is in it."""
    t = norm(text)
    if FOREIGN.search(t): return None
    if TALK.search(t) and not LIVE.search(t): return None
    if heard_only(text): return "boom"   # sounds / explosions heard, cause unknown: still an event (owner, all rooms)
    for k, rx in RULES:
        if rx.search(t): return k
    return None

_P = json.load(open(os.path.join(HERE, "places_iq.json"), encoding="utf-8"))
PLACES = {}
STOP = set()
def _add(key, p):
    key = norm(key).strip()
    if len(key) >= 3: PLACES.setdefault(key, []).append(p)
for p in _P["places"]:
    _add(p["ar"], p)
for pr in _P["provinces"]:
    _add(pr["ar"], {"ar": pr["ar"], "k": "province", "acc": 3, "lat": None, "lon": None})
ALIAS = {"طوز خرماتو": "طوزخورماتو", "طوز خورماتو": "طوزخورماتو", "طوزخرماتو": "طوزخورماتو", "عين الاسد": "قاعدة عين الأسد", "مطار اربيل": "مطار أربيل الدولي", "مطار بغداد": "مطار بغداد الدولي", "السفاره الامريكيه": "السفارة الأمريكية في بغداد", "السفاره الاميركيه": "السفارة الأمريكية في بغداد",
         "خور مور": "حقل خور مور", "قنديل": "جبال قنديل", "قاعده حرير": "قاعدة حرير", "بيجي": "مصفى بيجي", "ام قصر": "ميناء أم قصر", "التاجي": "التاجي",
         "مخمور": "مخيم مخمور", "سد الموصل": "سد الموصل", "المنطقه الخضراء": "المنطقة الخضراء", "بغداد": "بغداد"}
QUALIFY = {"بلد": r"(?:منطقه|قضاء|ناحيه|مدينه|قاعده)\s+بلد(?![\w])"}
def place(text):
    """The ONE place the text names (longest match wins), or None. Governorates carry no point, so they are not placed (a governorate alone is counted as unplaced)."""
    t = " " + norm(text) + " "
    hits = []
    for key, ps in PLACES.items():
        if key in QUALIFY and not re.search(QUALIFY[key], t): continue   # 2 Jan 2027: «بلد» is also the word «a country»: the town only with its qualifier
        if re.search(r"(?<![\w])(?:[وفبل]{1,2}|في )?" + re.escape(key) + r"(?![\w])", t): hits.append((len(key), key, ps))
    for a, full in ALIAS.items():
        if re.search(r"(?<![\w])[وفبل]{0,2}" + re.escape(norm(a)) + r"(?![\w])", t):
            for key, ps in PLACES.items():
                if key == norm(full): hits.append((len(key) + 1, key, ps))
    pts = []
    for ln, key, ps in sorted(hits, key=lambda h: -h[0]):
        # drop a short name that is part of a longer matched name
        if any(key != k2 and key in k2 for _, k2, _ in hits): continue
        ps = [p for p in ps if p.get("lat") is not None]
        if ps: pts.append((key, ps[0]))
    # «X في قضاء / محافظة / ناحية Y»: the place X; Y only names its district / governorate
    if len(pts) > 1:
        ctx = [k for k, _ in pts if re.search(r"(?:محافظه|اقليم|شمال|جنوب|شرق|غرب|شمالي|جنوبي|شرقي|غربي)\s+(?:العاصمه\s+)?(?:ال)?" + re.escape(k) + r"(?![\w])", t)]
        rest = [(k, p) for k, p in pts if k not in ctx]
        if ctx and rest: pts = rest
    # «المنطقة الخضراء ببغداد» / «X في مدينة Y»: Y right after a place 30 km around it only contains it (1 Jan 2027)
    if len(pts) > 1:
        cont = [k for k, p in pts if any(k2 != k and re.search(re.escape(k2) + r"\s+(?:في\s+|ب)(?:مدينه\s+|العاصمه\s+)?(?:ال)?" + re.escape(k) + r"(?![\w])", t) and abs(p2["lat"] - p["lat"]) < .3 and abs(p2["lon"] - p["lon"]) < .3 for k2, p2 in pts)]
        rest = [(k, p) for k, p in pts if k not in cont]
        if cont and rest: pts = rest
    uniq = {(p["lat"], p["lon"]) for _, p in pts}
    if len(uniq) != 1: return None   # none, or several different places: skipped, never guessed
    return pts[0][1]

MANY = {"boom", "strike", "blast", "intercept", "fire", "outage", "protest"}   # a report of these may list several towns, each one an incident of its own (scripts/multiplace.py)
def places(text, k=None):
    p = place(text)
    return [p] if p else multiplace.listed(text, sys.modules[__name__]) if k in MANY else []

def event(text):
    """{'kind','label','actors','place':{ar,lat,lon,acc}|None} or None. Unplaced events are counted, not drawn."""
    k = kind(text)
    if not k: return None
    L = places(text, k); p = L[0] if L else None
    return {"kind": k, "label": LABEL[k], "actors": actors(text), "places": [{"ar": q["ar"], "lat": q["lat"], "lon": q["lon"], "acc": q.get("acc", 3)} for q in L],
            "place": ({"ar": p["ar"], "lat": p["lat"], "lon": p["lon"], "acc": p.get("acc", 3)} if p else None)}
