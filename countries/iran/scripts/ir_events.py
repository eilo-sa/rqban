#!/usr/bin/env python3
"""Iran event rules (phase 2). Pure functions, no network, nothing runs from here yet.
Neutral monitoring (owner decision, 15 Dec 2026): events are described, never coloured. Actors are named only as the text
names them, with descriptive labels («النظام الإيراني»، «الحرس الثوري»، «إسرائيل»، «الولايات المتحدة»); no «legitimate / militia» language.
An event is placed only when the text names ONE place from places_ir.json; an ambiguous or unknown place is skipped, never guessed."""
import json, os, re, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "scripts"))
from boom import heard_only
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
    ("intercept", R(r"(?:الدفاع الجوي|الدفاعات الجويه)\s+(?:\S+\s+){0,4}?(?:تتصدي|يتصدي|تعترض|اعتراض|تفعيل|تشتبك|تسقط|اسقاط)|اعتراض\s+(?:\S+\s+){0,3}?(?:مسير|صاروخ|هدف|اهداف)|(?:اسقاط|تدمير|سيطرنا علي|السيطره علي)\s+(?:\S+\s+){0,3}?(?:مسير|طائره)|تفعيل (?:ال)?دفاع(?:ات)? الجو")),
    ("strike", R(r"غاره|غارات|غارتان|قصف جوي|ضربه جويه|ضربات جويه|ضربه صاروخيه|ضربات صاروخيه|استهداف\s+(?:\S+\s+){0,4}?(?:بصواريخ|بمسيرات|بصاروخ|بغارات)|قصف\s+(?:\S+\s+){0,3}?(?:بالصواريخ|بالمسيرات)|هجوم (?:جوي|صاروخي)|هجوم بمسيرات|(?:عدوان|هجوم|اعتداء)\s+(?:امريكي|اسرائيلي|صهيوني|معادي)")),
    ("naval", R(r"احتجاز\s+(?:\S+\s+){0,2}?(?:ناقله|سفينه)|استهداف\s+(?:\S+\s+){0,2}?(?:ناقله|سفينه)|ناقله نفط|ناقلات نفط|ناقله غاز|(?:اصابه|اصابات|تعرض|تعرضت|انفجار)\s+(?:\S+\s+){0,3}?(?:ناقل\w*|سفين\w*|سفن)|الغام بحريه|بالغام بحريه|حادث امني\s+(?:\S+\s+){0,3}?(?:سفين\w*|ناقل\w*)|ربان\s+(?:\S+\s+)?(?:سفينه|ناقله)|(?:ناقل\w*|سفين\w*)\s+(?:\S+\s+){0,6}?(?:بتعرضها|تعرضها|تعرضت)\s+(?:\S+\s+){0,2}?[لب]?(?:ضربه|مقذوف|هجوم)|(?:مقذوف|مقذوفين)\s+(?:\S+\s+){0,4}?(?:ناقل\w*|سفين\w*)|(?:ناقل\w*|سفين\w*)\s+(?:\S+\s+){0,4}?[لبو]?(?:مقذوف|لغم|الغام)|لغم بحري|زوارق (?:الحرس|سريعه)|مناوره بحريه")),
    ("blast", R(r"انفجار|انفجارات|دوي انفجار|دوي انفجارات|تفجير|صوت انفجار")),
    ("fire", R(r"حريق|اندلاع حريق|نشب حريق|احتراق")),
    ("protest", R(r"مظاهرات|تظاهر|احتجاجات|محتجون|متظاهرون|اضراب|اعتصام")),
    ("security", R(r"اعتقال|اعتقالات|اعدام|اعدمت|اغتيال|اشتباك مسلح|هجوم مسلح|اطلاق نار|اعتقلت|مداهمه")),
    ("outage", R(r"انقطاع (?:ال)?(?:كهرباء|تيار|انترنت|مياه|الاتصالات)|قطع (?:ال)?(?:انترنت|كهرباء)|انقطاع واسع|عتمه")),
    ("mov", R(r"(?:مدمره|فرقاطه|حامله طائرات|سفن حربيه|سفينه حربيه|قطع بحريه|قطع حربيه|غواصه)\s+(?:\S+\s+){0,4}?(?:تعبر|عبرت|تتجه|توجهت|تصل|وصلت|تدخل|دخلت|تبحر|ترسو|رست|تنتشر|انتشرت)|(?:حشد|تحرك|نشر|ارسال)\s+(?:\S+\s+){0,3}?(?:قوات|حاملات|حاملة|قاذفات|مقاتلات|منظومه|منظومات)")),
]
# descriptive actors, only when the text names them
ACTORS = [("الحرس الثوري", R(r"الحرس الثوري|حرس الثوره")), ("النظام الإيراني", R(r"السلطات الايرانيه|الحكومه الايرانيه|النظام الايراني|وزاره الداخليه الايرانيه|القضاء الايراني|الشرطه الايرانيه|قوات الامن الايرانيه")),
          ("إسرائيل", R(r"اسرائيل|الجيش الاسرائيلي|سلاح الجو الاسرائيلي|الاحتلال")), ("الولايات المتحدة", R(r"الولايات المتحده|امريكا|القوات الامريكيه|الجيش الامريكي|البنتاغون|القياده المركزيه"))]
# another room's actors / arenas: such a post is not an Iran event even when it names Iran or Tehran in passing
FOREIGN = R(r"حوثي|الحوثيين|انصار الله|حزب الله|حماس|غزه|قطاع غزه|الضفه|اليمن|صنعاء|الحديده|لبنان|بيروت|السودان|الخرطوم|ليبيا|اوكرانيا|روسيا")
def actors(t):
    t = norm(t); return [a for a, rx in ACTORS if rx.search(t)]

SUMMARY = R(r"في بيانين|في بيانات منفصله|يومي (?:السبت|الاحد|الاثنين|الثلاثاء|الاربعاء|الخميس|الجمعه)|خلال (?:ال)?(?:ايام|الاسبوع|الاسابيع)|منذ (?:بدايه|مطلع)")
def kind(text):
    """Event kind or None. A statement / stance / meeting is never an event unless a live incident word is in it."""
    t = norm(text)
    if SUMMARY.search(t): return None
    if FOREIGN.search(t): return None
    if TALK.search(t) and not LIVE.search(t): return None
    if dict(RULES)["naval"].search(t): return "naval"   # a ship / tanker hit is a sea incident even when «explosions» are mentioned
    if heard_only(text): return "boom"   # sounds / explosions heard, cause unknown: still an event (owner, all rooms)
    for k, rx in RULES:
        if rx.search(t): return k
    return None

_P = json.load(open(os.path.join(HERE, "places_ir.json"), encoding="utf-8"))
PLACES = {}
STOP = {norm(w) for w in "ايران طهران_الكبري الخليج البحر".split()}
def _add(key, p):
    key = norm(key).strip()
    if len(key) >= 3: PLACES.setdefault(key, []).append(p)
for p in _P["places"]:
    _add(p["ar"], p)
    if p["k"] == "city" and p["ar"] == "طهران": pass
for pr in _P["provinces"]:
    _add(pr["ar"], {"ar": pr["ar"], "k": "province", "acc": 3, "lat": None, "lon": None})
ALIAS = {"بندرعباس": "ميناء بندر عباس", "بندر عباس": "ميناء بندر عباس", "نطنز": "منشأة نطنز النووية", "فوردو": "منشأة فوردو", "بوشهر": "بوشهر", "خارك": "جزيرة خارك",
         "مضيق هرمز": "مضيق هرمز", "بارتشين": "مجمع بارتشين", "بارشين": "مجمع بارتشين", "قشم": "جزيرة قشم", "خصب": "مضيق هرمز", "مسندم": "مضيق هرمز", "لارك": "جزيرة لارك", "صفا دشت": "صفادشت", "ايفين": "سجن إيفين", "اراك": "أراك"}
def place(text):
    """The ONE place the text names (longest match wins), or None. Provinces carry no point, so they are not placed."""
    t = " " + norm(text) + " "
    hits = []
    for key, ps in PLACES.items():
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
    # «X غربي طهران» / «في محافظة طهران» / «باتجاه خليج عمان»: that name only gives the area or the heading, X is the place
    if len(pts) > 1:
        ctx = [k for k, _ in pts if re.search(r"(?:محافظه|اقليم|شمال|جنوب|غرب|شرق|شمالي|جنوبي|غربي|شرقي|باتجاه|نحو|الي)\s+(?:ال)?" + re.escape(k) + r"(?![\w])", t)]
        rest = [(k, p) for k, p in pts if k not in ctx]
        if ctx and rest: pts = rest
    uniq = {(p["lat"], p["lon"]) for _, p in pts}
    if len(uniq) != 1: return None   # none, or several different places: skipped, never guessed
    return pts[0][1]

def event(text):
    """{'kind','label','actors','place':{ar,lat,lon,acc}|None} or None. Unplaced events are counted, not drawn."""
    k = kind(text)
    if not k: return None
    p = place(text)
    return {"kind": k, "label": LABEL[k], "actors": actors(text), "place": ({"ar": p["ar"], "lat": p["lat"], "lon": p["lon"], "acc": p.get("acc", 3)} if p else None)}
