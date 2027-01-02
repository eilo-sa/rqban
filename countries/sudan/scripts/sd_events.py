#!/usr/bin/env python3
"""Sudan event rules. Pure functions, no network.
Sides (owner, 18 Dec 2026): the Sudanese army = the legitimate government; the Rapid Support Forces = «ميليشيا الدعم السريع».
An event is placed only when the text names ONE place from places_sd.json; an ambiguous or unknown place is skipped, never guessed.
Kinds use the page's icon keys (EVK): air, drn, mis, shl, clash, cas, int, hum, boom."""
import json, os, re, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "scripts"))
from boom import heard_only
import multiplace
HERE = os.path.dirname(os.path.abspath(__file__))
_N = str.maketrans({"أ": "ا", "إ": "ا", "آ": "ا", "ى": "ي", "ة": "ه"})
def norm(x): return re.sub(r"[ً-ٰٟـ]", "", x or "").translate(_N)
def R(p): return re.compile(norm(p))

LABEL = {"air": "غارة جوية", "drn": "هجوم بمسيّرة", "mis": "صاروخ", "shl": "قصف مدفعي", "hit": "قصف لم يُذكر سلاحه", "disp": "نزوح", "clash": "اشتباكات / هجوم بري", "cas": "استهداف مدنيين",
         "int": "اعتراض / دفاع جوي", "hum": "حدث إنساني (نزوح، حصار، مساعدات)", "boom": "دوي انفجارات — السبب غير معروف"}
TALK = R(r"يدين|تدين|ادانه|ندد|يهدد|تهدد|يحذر|تحذر|يتوعد|مباحثات|مفاوضات|محادثات|يلتقي|اجتماع|مؤتمر|تحليل|خبير|محلل|ذكري|عقوبات|يطالب|تطالب|يدعو|تدعو|يرحب|ترحب|هدنه|الهدن|الرباعيه|جده|منبر|زياره|يستقبل|بحث|شكوي|شكاوي|منفتحون|مبادره|مبادرات|وقف النار|وقف اطلاق النار")
LIVE = R(r"غاره|غارات|قصف|انفجار|اشتباك|معارك|هجوم|مسير|اعتراض|قتلي|مقتل|سيطر|اقتحم|استهدف|تصدت|صد")
OPINION = R(r"(?:يعتبر|تعتبر|اعتبر|اعتبرت|يري|تري|يرى|ترى|يصف|تصف|وصف|وصفت)\s+(?:ان|أن|إن)?\s*(?:ال)?(?:هجوم|هجمات|قصف|غاره|غارات|معارك|عمليه|عمليات|حرب)\S*\s+(?:\S+\s+){0,8}?(?:هدف\S*|غايت\S*|يهدف|تهدف|محاوله|بمثابه|دليل|رساله)")
TALLY = re.compile(r"(?<!\d)(\d{2,4})\s*(?:غارة|غارات|ضربة|عملية|عمليات|هجوم|هجمات)")
RULES = [  # first match wins
    ("int", R(r"(?:الدفاع الجوي|الدفاعات الجويه|المضادات الارضيه)\s+(?:\S+\s+){0,4}?(?:تتصدي|يتصدي|تعترض|اعتراض|تسقط|اسقاط)|اسقاط\s+(?:\S+\s+){0,3}?(?:مسير|طائره)|اعتراض\s+(?:\S+\s+){0,3}?مسير")),
    ("drn", R(r"مسيره|مسيرات|بمسيره|بمسيرات|الطائرات المسيره|طائره مسيره|المسيرات|درون|انتحاريه")),
    ("air", R(r"غاره|غارات|الطيران الحربي|سلاح الجو|قصف جوي|ضربه جويه|ضربات جويه|الطيران العسكري")),
    ("mis", R(r"صاروخ|صواريخ")),
    ("cas", R(r"اغتيال|اغتيالات|موجه اغتيالات|مجزره|مذبحه|اعدامات ميدانيه|اعدام ميداني|قتل مدنيين|استهداف (?:ال)?مدنيين|اغتصاب|انتهاكات (?:ضد|بحق) (?:ال)?مدنيين|استهداف (?:مستشفي|مستشفيات|مخيم|سوق|نازحين)|قصف (?:مستشفي|مخيم|سوق)")),
    ("shl", R(r"قصف مدفعي|قصفا مدفعيا|المدفعيه|قذائف|قذيفه|راجمات|هاون")),
    ("hit", R(r"(?:هجوم|هجوما|الهجوم|استهداف|استهدف\S*|تستهدف|يستهدف)\s+(?:\S+\s+){0,4}?(?:ال)?(?:فندق|مستشفي|سوق|مدرسه|منزل|منازل|مسجد|محطه|احياء)")),   # an attack on a hotel is not a battle
    ("clash", R(r"اشتباك|اشتباكات|معارك|معركه|مواجهات|هجوم|هجوما|توغل|اقتحام|اقتحم|سيطر|السيطره علي|استعاد|استعاده|تحرير|حرر|انسحب|انسحاب|(?:تقدم|يتقدم|تتقدم)\s+(?:\S+\s+){0,2}?(?:قوات|الجيش|الدعم|نحو|باتجاه|في)|حصار|محاصره|كمين|تصدي")),
    ("hit", R(r"(?<![\w])(?:و|ب)?قصف(?![\w])|قصفت|يقصف|تقصف")),   # a bare «قصف»: no weapon named, so none shown (2 Jan 2027)
    ("disp", R(r"(?<!\w)(?:ال)?نزوح(?!\w)|فرار|(?<!\w)(?:ينزح|نزحت|نزح)(?!\w)")),
    ("hum", R(r"المجاعه|مجاعه|الكوليرا|قافله مساعدات|قوافل|المساعدات الانسانيه|اجلاء")),
]
ACTORS = [("الجيش السوداني", R(r"جيش|القوات المسلحه|القوه المشتركه|القوات المشتركه|الفرقه\s+\S+\s+مشاه|المقاومه الشعبيه|هيئه العمليات|القوات الحكوميه|طيران الجيش")),
          ("ميليشيا الدعم السريع", R(r"دعم السريع|الجنجويد|حميدتي|دقلو|ميليشيا|مليشيا|قوات تاسيس|تحالف تاسيس")),
          ("الحركة الشعبية - شمال", R(r"الحركه الشعبيه|الحلو"))]
FOREIGN = R(r"حوثي|الحوثيين|انصار الله|حزب الله|حماس|غزه|الضفه|اليمن|صنعاء|لبنان|بيروت|ايران|طهران|العراق|بغداد|اوكرانيا|روسيا|جنوب السودان|جوبا")
def actors(t):
    t = norm(t); return [a for a, rx in ACTORS if rx.search(t)]

# 2 Jan 2027: a testimony of what used to happen, or a strike of last week told today, is not an incident of now
EARLIER = R(r"كانت\s+(?:تنطلق|تقصف|تستهدف)|(?:السبت|الاحد|الاثنين|الثلاثاء|الاربعاء|الخميس|الجمعه|الاسبوع|الشهر|العام)\s+الماضي|قبل\s+(?:ايام|اسابيع|اسبوع|اشهر|شهر)")
def kind(text):
    t = norm(text)
    if FOREIGN.search(t): return None
    if any(int(n) >= 20 for n in TALLY.findall(text or "")): return None   # a tally of a period, not one incident
    if TALK.search(t) and not LIVE.search(t): return None
    if EARLIER.search(t): return None
    if OPINION.search(t): return None   # 1 Jan: «حميدتي يعتبر أن الهجوم على القضارف والنيل الأزرق هدفه تحرير السودان»: a leader's view of an attack, not an incident
    if heard_only(text): return "boom"
    for k, rx in RULES:
        if rx.search(t): return k
    return None

_P = json.load(open(os.path.join(HERE, "places_sd.json"), encoding="utf-8"))
PLACES = {}
def _add(key, p):
    key = norm(key).strip()
    if len(key) >= 3: PLACES.setdefault(key, []).append(p)
for p in _P["places"]: _add(p["ar"], p)
# a state is a place of last resort: its centre with a wide ring (acc 4), used only when no town / site is named (owner: every incident reported)
for pr in _P["provinces"]: _add(pr["ar"], {"ar": pr["ar"], "k": "province", "acc": 4, "lat": pr.get("lat"), "lon": pr.get("lon")})
GENERIC = {norm(x) for x in ("السودان", "الجيش", "الجزيره")}
def place(text):
    """The ONE place the text names (longest match wins), or None. A state counts only when no town / site is named."""
    t = " " + norm(text) + " "
    hits = []
    for key, ps in PLACES.items():
        if key in GENERIC: continue
        if re.search(r"(?<![\w])(?:[وفبل]{1,2}|في )?(?:ال)?" + re.escape(key) + r"(?![\w])", t): hits.append((len(key), key, ps))
    pts = []
    stated = {k for _, k, _ in hits if re.search(r"(?:ولايه|اقليم)\s+(?:ال)?" + re.escape(re.sub(r"^ال", "", k)) + r"(?![\w])", t)}   # «ولاية سنار» is the state, not the city
    hits = [(ln, k, [p for p in ps if p.get("k") == "province"] if k in stated else ps) for ln, k, ps in hits]
    for ln, key, ps in sorted(hits, key=lambda h: -h[0]):
        if any(key != k2 and key in k2 for _, k2, _ in hits): continue
        ps = [p for p in ps if p.get("lat") is not None]
        if ps: pts.append((key, ps[0]))
    if any(p.get("k") != "province" for _, p in pts): pts = [(k, p) for k, p in pts if p.get("k") != "province"]
    uniq = {(round(p["lat"], 1), round(p["lon"], 1)) for _, p in pts}
    if len(uniq) != 1: return None
    return pts[0][1]

_C = json.load(open(os.path.join(HERE, "ctrl_sd.json"), encoding="utf-8"))
def _in_ring(x, y, r):
    c = False; j = len(r) - 1
    for i in range(len(r)):
        xi, yi = r[i]; xj, yj = r[j]
        if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi) + xi: c = not c
        j = i
    return c
def inside(lon, lat, mp): return any(_in_ring(lon, lat, p[0]) and not any(_in_ring(lon, lat, h) for h in p[1:]) for p in mp)
def side_at(lon, lat):
    """whose area the point lies in: 'hou' = Rapid Support militia, 'gov' = Sudanese army (page keys of the template)"""
    return "hou" if inside(lon, lat, _C["hou"]) else "gov" if inside(lon, lat, _C["gov"]) else None

MANY = {"boom", "int", "air", "drn", "shl", "hit", "clash"}   # a report of these may list several towns, each one an incident of its own (scripts/multiplace.py)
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
