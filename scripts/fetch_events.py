#!/usr/bin/env python3
"""Real map events from trusted news: classify each headline (airstrike / clash / missile-drone /
maritime / humanitarian), geocode it with a Yemen gazetteer, merge duplicates across outlets and
keep the last 72 hours in events.json. Inputs: news.json, breaking.json and two incident-focused
Google News searches (same outlet whitelist and Houthi-outlet rules as the ticker)."""
import json, re, sys, hashlib, time
from datetime import datetime, timezone, timedelta
sys.path.insert(0, __file__.rsplit("/", 1)[0])
from fetch_ticker import KEY, BAN
from dedupe import same_story, load_place_names, numbers_conflict
from ksa import in_ksa
_PLACE_TOK = frozenset()   # filled on first use: stemmed words of every gazetteer name (a different named place on each side = a different incident)

OUT, KEEP_H = "events.json", 72

# Gazetteer: name pattern -> (display, lat, lon, level). level 2 = district/town/front, 1 = governorate/city, 0 = sea area
G = [
 # sea areas and ports
 (r"باب المندب", "باب المندب", 12.62, 43.33, 0), (r"خليج عدن", "خليج عدن", 12.45, 47.2, 0),
 (r"البحر الأحمر|البحر الاحمر", "البحر الأحمر", 15.2, 41.85, 0), (r"البحر العربي", "البحر العربي", 14.2, 53.6, 0),
 (r"رأس عيسى|راس عيسى", "رأس عيسى", 15.15, 42.6, 2), (r"الصليف", "الصليف", 15.31, 42.68, 2), (r"كمران", "كمران", 15.35, 42.6, 2),
 (r"ميون|بريم", "ميون", 12.66, 43.42, 2), (r"ذوباب", "ذوباب", 12.95, 43.42, 2), (r"ميناء الحديدة", "ميناء الحديدة", 14.83, 42.93, 2),
 # Taiz fronts whose exact spot is unverified: placed at the centre of the district/side the sources describe, drawn with an uncertainty ring (see TAIZ_APPROX)
 (r"الشقب", "الشقب · تعز", 13.52, 44.04, 2), (r"وادي حنش|حنش", "وادي حنش · تعز", 13.575, 44.008, 2),
 (r"مدرات", "مدرات · تعز", 13.575, 44.008, 2), (r"سوفتيل", "تبة سوفتيل · تعز", 13.582, 44.035, 2), (r"وادي أمان|وادي امان", "وادي أمان · تعز", 13.5789, 44.0178, 2),
 # Taiz fronts
 (r"الصراري", "الصراري · تعز", 13.43, 44.13, 2), (r"صبر الموادم|صبر موادم", "صبر الموادم · تعز", 13.52, 44.04, 2), (r"العاوات|السينة|السينه", "صبر الموادم · تعز", 13.52, 44.04, 2), (r"الأقروض|الاقروض", "الأقروض · تعز", 13.435, 44.051, 2), (r"(?:تبة |جبل )?(?:ال)?[أا]فحام", "الأفحام · الأقروض · تعز", 13.435, 44.051, 2), (r"(?:ال)?كريفات", "الكريفات · شرق مدينة تعز", 13.59, 44.06, 2), (r"(?:منطقة|قمة|جبل|موقع|تبة)\s+العروس", "العروس · جبل صبر · تعز", 13.5257, 44.0336, 2), (r"جبل صبرة?|صبر(?!\s*(?:ال)?موادم)", "جبل صبر", 13.52, 44.03, 2), (r"الحوبان", "الحوبان · تعز", 13.59, 44.08, 2),
 (r"مقبنة", "مقبنة · تعز", 13.53, 43.73, 2), (r"الوازعية", "الوازعية · تعز", 13.36, 43.61, 2), (r"المخا", "المخا", 13.32, 43.25, 2),
 (r"ذباب", "ذباب", 12.95, 43.42, 2), (r"الكدحة", "الكدحة · تعز", 13.46, 43.85, 2), (r"حيفان", "حيفان · تعز", 13.22, 44.28, 2),
 (r"المسراخ", "المسراخ · تعز", 13.43, 44.0, 2), (r"جبل حبشي", "جبل حبشي · تعز", 13.57, 43.9, 2), (r"الضباب", "الضباب · تعز", 13.53, 43.95, 2),
 # Hodeidah / west coast
 (r"الخوخة", "الخوخة", 13.78, 43.25, 2), (r"حيس", "حيس", 13.93, 43.48, 2), (r"التحيتا", "التحيتا", 14.0, 43.24, 2),
 (r"الدريهمي", "الدريهمي", 14.62, 43.03, 2), (r"بيت الفقيه", "بيت الفقيه", 14.51, 43.32, 2), (r"زبيد", "زبيد", 14.2, 43.32, 2),
 (r"الساحل الغربي", "الساحل الغربي", 13.75, 43.3, 1), (r"ميدي", "ميدي", 16.33, 42.8, 2), (r"حرض", "حرض", 16.42, 43.06, 2), (r"عبس", "عبس", 16.0, 43.2, 2),
 # Marib / Jawf / Shabwa / Baydha fronts
 (r"صرواح", "صرواح · مأرب", 15.45, 45.0, 2), (r"حريب", "حريب · مأرب", 14.93, 45.5, 2), (r"الجوبة", "الجوبة · مأرب", 15.15, 45.28, 2),
 (r"العبدية", "العبدية · مأرب", 14.7, 45.4, 2), (r"رغوان", "رغوان · مأرب", 15.75, 45.15, 2), (r"الكسارة", "الكسارة · مأرب", 15.57, 45.18, 2),
 (r"مدغل", "مدغل · مأرب", 15.73, 45.0, 2), (r"البلق", "البلق · مأرب", 15.38, 45.3, 2), (r"نهم", "نهم", 15.55, 44.6, 2),
 (r"الحزم", "الحزم · الجوف", 16.16, 44.78, 2), (r"خب والشعف", "خب والشعف", 16.9, 45.4, 2), (r"بيحان", "بيحان · شبوة", 14.8, 45.73, 2),
 (r"عسيلان", "عسيلان · شبوة", 15.0, 45.85, 2), (r"مكيراس", "مكيراس", 13.95, 45.68, 2), (r"رداع", "رداع", 14.42, 44.83, 2),
 (r"قانية", "قانية", 14.35, 45.15, 2), (r"لودر", "لودر · أبين", 13.88, 45.87, 2), (r"مودية", "مودية · أبين", 13.95, 46.09, 2), (r"شقرة", "شقرة · أبين", 13.36, 45.69, 2),
 # Dhale / Lahj / Ibb
 (r"قعطبة", "قعطبة · الضالع", 13.86, 44.7, 2), (r"مريس", "مريس · الضالع", 13.92, 44.75, 2), (r"دمت", "دمت", 14.09, 44.67, 2),
 (r"الفاخر", "الفاخر · الضالع", 13.8, 44.55, 2), (r"كرش", "كرش · لحج", 13.3, 44.75, 2), (r"طور الباحة", "طور الباحة · لحج", 13.2, 44.35, 2),
 (r"المسيمير", "المسيمير · لحج", 13.4, 44.6, 2), (r"يافع", "يافع", 13.6, 45.3, 2), (r"ردفان", "ردفان", 13.55, 44.9, 2), (r"يريم", "يريم", 14.3, 44.38, 2),
 # Saada / Hajjah border
 (r"باقم", "باقم · صعدة", 17.18, 43.6, 2), (r"كتاف", "كتاف · صعدة", 17.05, 44.15, 2), (r"رازح", "رازح · صعدة", 16.95, 43.42, 2),
 (r"شدا", "شدا · صعدة", 16.98, 43.33, 2), (r"البقع", "البقع", 17.4, 44.6, 2), (r"منبه", "منبه · صعدة", 16.85, 43.2, 2), (r"الملاحيظ", "الملاحيظ", 16.65, 43.4, 2),
 # Saudi places: matched ONLY so that a report about the Kingdom is never moved to a Yemeni village of the same name.
 # Their points fall inside ksa.ZONE, so such events are dropped before saving: nothing is ever placed inside the Kingdom.
 (r"جازان|جيزان", "جازان", 16.89, 42.57, 1), (r"نجران", "نجران", 17.49, 44.13, 1), (r"ظهران الجنوب", "ظهران الجنوب", 17.66, 43.5, 2),
 (r"خميس مشيط", "خميس مشيط", 18.3, 42.73, 2), (r"أبها|ابها", "أبها", 18.22, 42.5, 2), (r"صامطة", "صامطة", 16.6, 42.94, 2),
 (r"الخوبة", "الخوبة", 16.73, 43.13, 2), (r"شرورة", "شرورة", 17.47, 47.12, 2), (r"الطوال", "الطوال", 16.52, 42.98, 2),
 (r"جدة", "جدة", 21.5, 39.2, 2), (r"الرياض", "الرياض", 24.7, 46.7, 2),
 # governorates / cities
 (r"صنعاء", "صنعاء", 15.354, 44.207, 1), (r"عدن", "عدن", 12.785, 45.018, 1), (r"تعز", "تعز", 13.579, 44.021, 1),
 (r"الحديدة", "الحديدة", 14.798, 42.954, 1), (r"مأرب|مارب", "مأرب", 15.462, 45.322, 1), (r"إب", "إب", 13.967, 44.183, 1),
 (r"ذمار", "ذمار", 14.542, 44.405, 1), (r"صعدة", "صعدة", 16.94, 43.76, 1), (r"حجة", "حجة", 15.695, 43.605, 1),
 (r"عمران", "عمران", 15.659, 43.944, 1), (r"(?<!الدار )البيضاء", "البيضاء", 13.986, 45.573, 1), (r"الضالع", "الضالع", 13.696, 44.731, 1),
 (r"لحج", "لحج", 13.05, 44.88, 1), (r"أبين|ابين", "أبين", 13.13, 45.38, 1), (r"شبوة", "شبوة", 14.535, 46.83, 1), (r"عتق", "عتق · شبوة", 14.535, 46.83, 2),
 (r"المكلا", "المكلا", 14.542, 49.124, 2), (r"سيئون", "سيئون", 15.943, 48.789, 2), (r"حضرموت", "حضرموت", 15.3, 48.5, 1),
 (r"المهرة", "المهرة", 16.2, 52.17, 1), (r"الغيضة", "الغيضة", 16.208, 52.176, 2), (r"سقطرى", "سقطرى", 12.65, 54.03, 1),
 (r"الجوف اليمني|محافظة الجوف|الجوف", "الجوف", 16.16, 44.78, 1), (r"ريمة", "ريمة", 14.63, 43.7, 1), (r"المحويت", "المحويت", 15.47, 43.545, 1),
]
PFX = r"(?<![\w])(?:و|ف)?(?:ب|ل|لل|ك)?"
G = [(re.compile(PFX + "(?:" + p + r")(?![\w])"), n, la, lo, lv) for p, n, la, lo, lv in G]

ATTACK = r"تدمير|دمرت|دمر|إغراق|أغرقت|هجوم|هجمات|استهداف|استهدف|يستهدف|تستهدف|اعتراض|اعترض|إصابة|أصيبت|انفجار|حادث|حادثة|اختطاف|احتجاز|قرصنة|ضربة|إطلاق|أطلق"
T = [
 ("sea",   re.compile(r"(?:سفينة|سفن|ناقلة|ناقلات|زورق|زوارق|قارب|قوارب|خفر السواحل|بحارة|طاقم|ملاحة)"), re.compile(ATTACK)),
 ("drone", re.compile(r"مسيّرة|مسيرة|مسيرات|مسيّرات|مسيرتان|مسيرتين|مسيّرتان|مسيّرتين|صاروخان|صاروخين|طائرة بدون طيار|صاروخ|صواريخ|باليستي|بالستي|مقذوف"), None),
 ("air",   re.compile(r"(?<![\w])(?:و|ف)?(?:أغار|اغار)\w{0,3}\s+(?:\S+\s+){0,3}?على|(?<![\w])(?:يغير|تغير)\s+(?:مجدد\w*\s+)?على\s+(?:بلد|مواقع|موقع|منطق|قري|محيط|أطراف|اطراف|منزل|مبنى|مبان|تجمع|مخزن|مخازن|معسكر)|(?<![إا])غارة|غارات|غارتان|غارتين|للطيران|تحليق\w* (?:ل|لل)?(?:ال)?طيران|(?:ال)?ضربات (?:ال)?جوية|(?<![\w])(?:ال)?ضربات\s+(?:\S+\s+){0,1}?(?:تستهدف|استهدفت|على)\s+(?:معسكر|معسكرات|مواقع|موقع|مخازن|مخزن|تحشيدات|تجمعات)|(?:ال)?ضربة (?:ال)?جوية|عمليات جوية|قصف جوي|طيران التحالف|مقاتلات|(?:ال)?طائرات(?:نا|هم)? (?:ال)?حربية|(?:ال)?طائرة (?:ال)?حربية|(?:ال)?مقاتلات(?:نا)?|(?<![\w])الطيران"), None),
 ("clash", re.compile(r"(?:الحوثي|الحوثيين|الحوثية|ميليشيا|مليشيا|الميليشيا|المليشيا)\w*\s+(?:\S+\s+){0,2}?(?:تستهدف|يستهدف|استهدفت|استهدف)(?!\w)|(?:أحكم|احكم|بسط|بسطت|فرض|فرضت)\w*\s+(?:ال)?سيطرت?\w*\s+على\s+(?:\S+\s+){0,1}?(?:مواقع|موقع|مناطق|منطقة|تباب|تبة|جبل|قرى|قرية|سلسلة|مرتفعات)|(?<![\w])(?:تحرير|حررت|حرروا)\s+(?:\S+\s+){0,1}?(?:مواقع|مناطق|قرى|تباب|تبة|مرتفعات)|راجمات|راجمة|إغارة|اغارة|اشتباك|اشتباكات|معارك|معركة|مواجهات|هجوم|هجمات|قصف|قنص|قناص|تسلل|كمين|عبوة|لغم|ألغام|انفجار|مقتل|قتلى|قتيل|جرحى|إصابة|إصابات|ضحايا|استهداف|استهدفنا|اغتيال|(?:بال|ال)?مدفعي\w*|قذائف|قذيفة"), None),
 ("hum",   re.compile(r"مساعدات|إغاثة|إغاثية|إنسانية|كوليرا|نازح|نازحين|النزوح|سيول|فيضانات|مياه صالحة|مركز الملك سلمان|البرنامج السعودي|إعمار|مجاعة|أمن غذائي|حملة طبية|مشروع مسام|نزع الألغام"), None),
]
AIR_ON_LAUNCH = re.compile(r"(?:(?<![إا])غار\w*|ضرب\w* جوي\w*)\s+(?:\S+\s+){0,6}?(?:موقع|مواقع|منصة|منصات|مخزن|مخازن|مستودع\w*|ورش\w*)\s+(?:\S+\s+){0,2}?(?:لل|ال)?(?:صاروخ|صواريخ|مسير|طائر)")
NOT_DRONE = re.compile(r"مسيرة (?:حاشدة|جماهيرية|سلمية)|مسيرات (?:حاشدة|جماهيرية)|المسيرة القرآنية|قناة المسيرة")
TALK = re.compile(r"أدان|أدانت|استنكر|استنكرت|ندد|ندّد|أستاذ دراسات|أستاذ العلوم|محلل سياسي|خبير|باحث|تبحث|يبحث|يلتقي|التقى|تلتقي|لقاء|اجتماع|يستقبل|استقبل|تستقبل|مباحثات|تدين|يدين|إدانة|يدعو|تدعو|يطالب|تطالب|ندوة|ورشة|مؤتمر|يناقش|تناقش|اتصال هاتفي|سفير|سفيرة|محادثات|مفاوضات|تصريح|تحذر|يحذر|تحذير|يرحب|ترحب|نشدد|يشدد|تشدد|نرحب|تقرير أممي|مزاعم|يزعم|تزعم|ينفي|تنفي|نفى|عارية|يفند|تفند|أكاذيب")


# ---- Geographic accuracy -------------------------------------------------------------------
# Who did what and from where. A launch "from X" is located AT X (not at the target), and the
# launching side must be inside ITS OWN territory: a Houthi launch cannot sit on a government-held
# point, so the point is moved to the nearest point of the correct side (within SNAP_MAX degrees).
import os
GV = 56  # geocoder version: bump to re-validate every stored event on the next run
_C = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "ctrl.json")))
HOU_RX = re.compile(r"(?<![\w])(?:و|ف|ب|ل|لل|ك)?(?:ال)?(?:ميليشيا|ميليشيات|مليشيا|مليشيات|جماعة|الجماعة)?\s*(?:ال)?حوثي\w*")
GOV_RX = re.compile(r"(?<![\w])(?:الجيش الوطني|القوات الحكومية|القوات المشتركة|(?:ال|لل)حكومة|(?:ال|لل)شرعية|(?:ال|لل)مقاومة|ألوية العمالقة|(?:ال|لل)عمالقة|المجلس الانتقالي|الجيش اليمني|قوات التحالف|(?:ال|لل)تحالف|الطيران السعودي|الجيش السعودي)")
LAUNCH = re.compile(r"أطلق\w*|اطلق\w*|إطلاق|يطلق|تطلق|انطلق\w*|قصف\w*|شن\w*|قذائف|قذيفة|مدفعي\w*")
ORIGIN_W = re.compile(r"(?<![\w])(?:انطلاقا|انطلاقاً|انطلاق|إطلاقا|إطلاقاً)?\s*(?:من|من مناطق|من داخل|من جبهة|من مواقع|من مناطق تمركز\w*\s*(?:في|ب)?|من مواقع\w*\s+(?:في|ب)?|من أماكن تمركز\w*\s*(?:في|ب)?)\s*(?:(?:شمال|جنوب|شرق|غرب)\w*\s*)*(?:مدينة|محافظة|منطقة|مديرية|مناطق)?\s*$")
TARGET_W = re.compile(r"(?<![\w])(?:(?:و|ف)?(?:سقط|سقطت|سقوطه|سقوطها|انفجر|انفجرت|ارتطم|ارتطمت)\s+(?:\S+\s+){0,1}?(?:في|فى|على|ب)\s*(?:مدينة|محافظة|منطقة|مديرية)?\s*$|(?:باتجاه|بإتجاه|بإتجاه|نحو|صوب|تجاه|على|ضد|استهداف\w*|تستهدف|يستهدف|استهدفت|استهدف|قصف\w*)\s*(?:أحياء\s+|احياء\s+|منازل\s+(?:في\s+)?|قرى\s+)?(?:مدينة|محافظة|منطقة|مديرية|مواقع في|مواقع|مناطق)?\s*$)")
SNAP_MAX = 0.5

def _ring(x, y, r):
    ins = False; j = len(r) - 1
    for i in range(len(r)):
        xi, yi = r[i]; xj, yj = r[j]
        if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi + 1e-12) + xi: ins = not ins
        j = i
    return ins

def inside(lon, lat, mp):
    for poly in mp:
        if _ring(lon, lat, poly[0]) and not any(_ring(lon, lat, h) for h in poly[1:]): return True
    return False

def side_at(lon, lat):
    return "hou" if inside(lon, lat, _C["hou"]) else "gov" if inside(lon, lat, _C["gov"]) else None

_GOV = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "gov.json")))
GOVN = set(_GOV)
GOV_ALIAS = {"صنعاء": ("أمانة العاصمة", "صنعاء")}
# a text that names several governorates as ONE front / border area ("جبهات محافظتي مأرب والجوف", "بين البيضاء ومأرب")
FRONT_JOIN = re.compile(r"محافظتي|جبه|حدود|الحدودي|بين\s|تخوم|التماس")   # the name is used for both the capital and its governorate

def gov_of(lat, lon):
    for n, mp in _GOV.items():
        if inside(lon, lat, mp): return n
    return None

def in_govs(lat, lon, govs):
    return not govs or any(inside(lon, lat, _GOV[g]) for g in govs if g in _GOV)

def snap(lat, lon, want, govs=None, rmax=SNAP_MAX):
    """nearest point (<= rmax deg) that lies safely inside `want` territory (and inside the governorates named by the text); None if there is none"""
    mp = _C[want]; M = 0.02
    ok = lambda x, y: all(inside(x + dx, y + dy, mp) for dx, dy in ((0, 0), (M, 0), (-M, 0), (0, M), (0, -M))) and in_govs(y, x, govs)
    if ok(lon, lat): return lat, lon
    best = None; n = int(rmax / 0.02)
    for i in range(-n, n + 1):
        for k in range(-n, n + 1):
            d = (i * i + k * k) ** .5 * .02
            if d > rmax or (best and d >= best[0]): continue
            y, x = lat + i * .02, lon + k * .02
            if ok(x, y): best = (d, y, x)
    return (round(best[1], 4), round(best[2], 4)) if best else None

def near_govs(lat, lon, govs, tol=.07):
    """inside, or within `tol` degrees (~8 km) of, one of the governorates: the simplified coastline must not push ports inland"""
    return in_govs(lat, lon, govs) or any(in_govs(lat + dy, lon + dx, govs) for dy in (-tol, 0, tol) for dx in (-tol, 0, tol))

_GRID = {}
def _gov_grid(g, step=.04):
    """sample points safely inside a governorate polygon (cached)"""
    k = (g, step)
    if k in _GRID: return _GRID[k]
    mp = _GOV[g]; xs = [x for poly in mp for x, y in poly[0]]; ys = [y for poly in mp for x, y in poly[0]]
    pts = []; y = min(ys)
    while y <= max(ys):
        x = min(xs)
        while x <= max(xs):
            if inside(x, y, mp) and inside(x + .02, y, mp) and inside(x - .02, y, mp) and inside(x, y + .02, mp) and inside(x, y - .02, mp): pts.append((y, x))
            x += step
        y += step
    _GRID[k] = pts; return pts

def compass_in_gov(g, dy, dx):
    """'north-eastern Abyan' = the north-eastern part of the governorate's real outline (not a few km from its centre)"""
    n = (dy * dy + dx * dx) ** .5
    sub = [(la, lo) for rx, nm, la, lo, lv in G if lv == 2 and nm.endswith(" \u00b7 " + g)]   # curated towns of this governorate are far more trustworthy than its simplified outline
    if sub:
        b = max(sub, key=lambda q: (dy * q[0] + dx * q[1]) / n)
        return b
    pts = _gov_grid(g)
    if not pts: return None
    sc = sorted(pts, key=lambda q: -(dy * q[0] + dx * q[1]) / n)[:max(3, len(pts) // 2)]
    return round(sum(q[0] for q in sc) / len(sc), 4), round(sum(q[1] for q in sc) / len(sc), 4)

_BRD = {}
def border_point(a, b):
    """'between Al-Bayda and Abyan' = the stretch of the border the two governorates share"""
    k = tuple(sorted((a, b)))
    if k in _BRD: return _BRD[k]
    A, B = _GOV[a], _GOV[b]; hits = []
    for la, lo in _gov_grid(a, .03):
        if any(inside(lo + dx, la + dy, B) for dx, dy in ((.07, 0), (-.07, 0), (0, .07), (0, -.07), (.05, .05), (-.05, -.05), (.05, -.05), (-.05, .05))): hits.append((la, lo))
    r = (round(sum(h[0] for h in hits) / len(hits), 4), round(sum(h[1] for h in hits) / len(hits), 4)) if hits else None
    _BRD[k] = r; return r

BETWEEN = re.compile(r"بين\s+(?:محافظة\s+|مدينة\s+)?(\S+?)\s+و(?:محافظة\s+|مدينة\s+)?([^\s،,.:]+)")
def between_govs(text):
    m = BETWEEN.search(text)
    if not m: return None
    out = []
    for tok in (m.group(1), m.group(2)):
        g = None
        for rx, n, la, lo, lv in G:
            if lv == 1 and n in GOVN and rx.search(tok): g = n; break
        if not g: return None
        out.append(g)
    return tuple(out) if out[0] != out[1] else None

FEAT = re.compile(r"(?<![\w])(?:جبل|جبال|وادي|عقبة|عزلة|قرية|منطقة|حي|سد|تلال)\s+(?:ال)?[ء-ي]{3,}(?:\s+(?:ال)?[ء-ي]{3,})?")
def feat_name_ok(nm, ph):
    """the map answer must carry the distinctive word of the feature asked for (not just 'jabal')"""
    gen = set(norm(w) for w in "جبل جبال وادي عقبة عزلة قرية منطقة حي سد تلال محافظة مديرية".split())
    a = set(norm(nm).split())
    return any(len(w) >= 3 and w not in gen and w in a for w in norm(ph).split())

def feature_refine(text, govs):
    """A named feature the gazetteer does not know ('جبل عقبة ثرة', 'وادي X', 'عزلة Y') is looked up on OpenStreetMap (Nominatim; each answer kept for
    good in landmarks.cache, capped per day). Accepted ONLY if it lies inside a governorate the text names and its name really shares the distinctive word."""
    if not govs or os.environ.get("RQ_OFFLINE"): return None
    gv = [g for g in govs if g in _GOV]
    if not gv: return None
    phs = []
    for m in FEAT.finditer(text):
        w = m.group().split(); phs.append(" ".join(w)); phs.append(w[0] + " " + w[-1]); phs.append(" ".join(w[1:]) if len(w) > 2 else w[-1])
    C = _lm_cache(); today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    for ph in dict.fromkeys(x for x in phs if len(x) > 4):
        q = ph + " " + gv[0] + " اليمن"; key = "feat:" + q; hit = C["q"].get(key)
        if hit is None:
            if C.get("fday") == today and C.get("fn", 0) >= 60: return None
            try:
                import urllib.request, urllib.parse
                u = "https://nominatim.openstreetmap.org/search?" + urllib.parse.urlencode({"q": q, "format": "jsonv2", "countrycodes": "ye", "accept-language": "ar", "limit": 5})
                time.sleep(1.1)
                r = json.loads(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "rqban-feed/1.0"}), timeout=20).read().decode())
                hit = [[re.split(r"[\u060c,]", x.get("display_name", ""))[0].strip(), float(x["lat"]), float(x["lon"])] for x in r]
            except Exception as e:
                print("nominatim fail", str(e)[:80]); return None
            C["fn"] = (C.get("fn", 0) + 1) if C.get("fday") == today else 1; C["fday"] = today
            C["q"][key] = hit; json.dump(C, open(LM_CACHE_F, "w", encoding="utf-8"), ensure_ascii=False)
        for nm, pla, plo in hit:
            if in_govs(pla, plo, gv) and label_ok(nm) and feat_name_ok(nm, ph): return nm + " \u00b7 " + gv[0], pla, plo
    return None

def uncertainty(text, p):
    """how sure is the position? None = a real place (district/facility) · km = the text only supports an area of about this radius.
    The map then draws the icon with an honest dashed uncertainty ring instead of a precise-looking pin."""
    n, la, lo, lv = p[:4]
    if (n, round(la, 4), round(lo, 4)) in INFER: return INFER[(n, round(la, 4), round(lo, 4))]
    for (tn, _a, _b), km in TAIZ_APPROX.items():   # the position may have been nudged (side snap / compass), the ring must stay
        if n == tn: return km
    if lv >= 2 or lv == 0: return None
    return 40 if n in GOVN else 15

_DEM = None
def alt_at(lat, lon):
    """ground height in metres from the same elevation grid the map draws (dem.bin: 700x350, 50 px/deg, lon 41-55, lat 19-12, 15 m steps)"""
    global _DEM
    if _DEM is None:
        try: _DEM = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "dem.bin"), "rb").read()
        except OSError: _DEM = b""
    c, r = int((lon - 41) * 50), int((19 - lat) * 50)
    if len(_DEM) != 245000 or c < 0 or r < 0 or c >= 700 or r >= 350: return None
    return _DEM[r * 700 + c] * 15

TAIZ_CITY = (13.5789, 44.0178)
CITY_FRONT = re.compile(r"(?:الجبهة|الجبهات|جبهة|جبهات|الأحياء|الاحياء|أحياء|احياء|الحارات|حارات)\s+((?:ال)?(?:شرقي|غربي|شمالي|جنوبي|شمال)(?:ة|ه)(?:\s+(?:ال)?(?:شرقي|غربي|شمالي|جنوبي)(?:ة|ه))?)\s+(?:ل|في\s+)?(?:(?:ال)?مدينة\s+(?:ال)?تعز|تعز(?![\w])(?!.*محافظة\s+تعز))")   # 'الجبهة الغربية لتعز' (no 'محافظة'): the city's front
# 'جبهة الدفاع الجوي غربي تعز': a NAMED front with a bearing of Taiz is one of the city's fronts (used only when no place was found, so 'جبهة مقبنة غربي تعز' keeps its district)
NAMED_FRONT = re.compile(r"(?:جبهة|جبهات)\s+(?:(?!(?:ال)?(?:شرق|غرب|شمال|جنوب))\S+\s+){1,3}?((?:ال)?(?:شرق|غرب|شمال|جنوب)(?:ي|ية|يه)?(?:\s+و(?:ال)?(?:شرق|غرب|شمال|جنوب)(?:ي|ية|يه)?)?)\s+(?:(?:ال)?مدينة\s+(?:ال)?)?تعز(?![\w])(?!.*محافظة\s+تعز)")
CITY_DIR = re.compile(r"((?:(?:و)?(?:شمال|جنوب|شرق|غرب)\w*\s*){1,3})(?:ال)?مدينة\s+(?:ال)?تعز(?![\w])")
NAMED_SNAP = .05
TAIZ_GOV_WIDE = re.compile(r"محافظ[ةه]\s+(?:ال)?تعز|محافظات|ريف\s+(?:ال)?تعز|مديريات|الساحل\s+الغربي")
HOU_TGT = re.compile(r"مواقع|موقع|معسكر|تجمعات|تجمع|مخازن|مخزن|أهداف|آليات|تعزيزات|تحشيدات|تحشيد|تمركز|تمركزات|مقر|عناصر|مليشيات|ميليشيات|للجماعة|شبكات|منصات|منصة")
def hou_struck(text, k):
    """the text reports strikes / shelling ON Houthi positions (not by them): the icon must sit on Houthi-held ground"""
    if not HOU_RX.search(text) or not HOU_TGT.search(text): return False
    if k == "air": return True
    text = re.sub(r"من\s+(?:مناطق|أماكن|اماكن|مواقع)\s+(?:تمركز|سيطرت|سيطرة|انتشار)\w*", " ", text)   # 'قصف مدفعي من مناطق تمركزها بجبل صبر': fired FROM their positions, not on them
    return bool(re.search(r"(?:قصف|قصفنا|استهدف|استهدفنا|استهداف|غارات|غارة|ضربات|ضربة|دك|دكت)\w*\s+(?:\w+\s+){0,7}?(?:على\s+|ل)?(?:و)?(?:مواقع|تجمعات|تمركز|تحشيدات|مخازن|معسكر|مقر|تحصينات|آليات|اليات)", text)) and not re.search(r"(?:قصف|هجوم|استهداف)\s+(?:\w+\s+)?(?:ال)?حوثي", text)
def on_hou(n, la, lo, text, k, rmax=.05):
    """keep a Taiz position honest about sides: strikes on Houthi positions go to the nearest Houthi-held ground (a few km at most)"""
    if hou_struck(text, k) and side_at(lo, la) != "hou":
        sp = snap(la, lo, "hou", ["تعز"], rmax)
        if sp: return sp[0], sp[1], "hou"
    return la, lo, None
SIEGE_TAIZ = re.compile(r"محيط\s+(?:مدينة\s+)?تعز|حصار\s+(?:ال)?مدينة|حصار\s+تعز|منذ\s+(?:بدء\s+)?(?:ال)?حصار")   # centre of Taiz city (district centres list; matches the hospital/old-city area)
# the main city held by the legitimate government in each governorate where it holds one (owner, 18 Dec)
LEGIT_CITY = {"تعز": ("مدينة تعز", 13.5789, 44.0178), "عدن": ("عدن", 12.7855, 45.0187), "لحج": ("الحوطة", 13.05, 44.8833),
              "أبين": ("زنجبار", 13.1286, 45.3806), "شبوة": ("عتق", 14.5377, 46.8319), "حضرموت": ("المكلا", 14.5425, 49.1242),
              "المهرة": ("الغيضة", 16.2079, 52.1761), "مأرب": ("مدينة مأرب", 15.462, 45.3253), "الضالع": ("مدينة الضالع", 13.6957, 44.7314)}
# Saudi Arabia (or its programmes) as the GIVER of support: 'قدمت السعودية…', 'عبر البرنامج السعودي…', 'مركز الملك سلمان…'
SA_GIVE = re.compile(r"مركز\s+الملك\s+سلمان|سلمان\s+للإغاثة|البرنامج\s+السعودي|الدعم\s+السعودي|المنحة\s+السعودية|الوديعة\s+السعودية|المشروع\s+السعودي"
                     r"|(?:قدّ?مت|تقدّ?م|دعمت|تدعم|منحت|تمنح|سلّ?مت|تسلّ?م|موّ?لت|تموّ?ل|دشّ?نت|تدشّ?ن|موّ?لته|بتمويل|بدعم|بتوجيه)\s+(?:من\s+)?(?:ال)?(?:مملكة|سعودية|السعودية|المملكة)"
                     r"|(?:السعودية|المملكة)\s+(?:العربية\s+السعودية\s+)?(?:تقدّ?م|قدّ?مت|تدعم|دعمت|تمنح|منحت|تسلّ?م|سلّ?مت|تموّ?ل|موّ?لت|تدشّ?ن|دشّ?نت)")
CITY_TAIZ = re.compile(r"(?<![\w])(?:ال)?مدينة\s+(?:ال)?تعز(?![\w])")
INFER = {}   # (name, lat, lon) -> km: positions that were INFERRED from the text's constraints (area + compass + side + terrain), not looked up
TAIZ_APPROX = {("الشقب · تعز", 13.52, 44.04): 12, ("وادي حنش · تعز", 13.575, 44.008): 15, ("مدرات · تعز", 13.575, 44.008): 15, ("تبة سوفتيل · تعز", 13.582, 44.035): 8, ("وادي أمان · تعز", 13.5789, 44.0178): 15, ("صبر الموادم · تعز", 13.52, 44.04): 12, ("الأقروض · تعز", 13.435, 44.051): 8, ("الأفحام · الأقروض · تعز", 13.435, 44.051): 8, ("الكريفات · شرق مدينة تعز", 13.59, 44.06): 8}   # see places_ye.json for the research behind each
INFER.update(TAIZ_APPROX)   # centre of the described district/side, not a surveyed spot: always drawn with an uncertainty ring
MOUNT = re.compile(r"(?<![\w])(?:جبل|جبال|جبلي|عقبة|تلال|قمة|قمم|سلسلة)")
_POOL = {}
def refine_area(text, govs, dr, bg, side, mountain):
    """Combine every constraint the text gives, exactly the way an analyst would:
    1) inside the governorate(s) it names ('between A and B' = along their shared border)
    2) on the side it implies ('Houthi sites' = inside Houthi-held ground, a government strike target is on government ground)
    3) in the compass part it names ('north-east of Abyan')
    4) a mountain/ridge = the highest ground (from the map's own elevation data) among what is left.
    Returns (lat, lon, km_uncertainty) or None when the constraints leave nothing."""
    gv = [g for g in govs if g in _GOV]
    if not gv or not (dr or bg or mountain or side): return None
    key = (tuple(sorted(gv)), side)
    if key not in _POOL:
        pts = []
        for g in gv:
            for la, lo in _gov_grid(g, .03): pts.append((la, lo, g))
        if side:
            mp = _C[side]; ok = []
            for la, lo, g in pts:
                if inside(lo, la, mp) or any(inside(lo + dx, la + dy, mp) for dx, dy in ((.05, 0), (-.05, 0), (0, .05), (0, -.05))): ok.append((la, lo, g))
            pts = ok
        _POOL[key] = pts
    pool = list(_POOL[key])
    if bg and len(gv) == 2:   # shared border: within ~13 km of the other governorate
        A, B = gv
        pool = [q for q in pool if any(inside(q[1] + dx, q[0] + dy, _GOV[B if q[2] == A else A]) for dx, dy in ((.12, 0), (-.12, 0), (0, .12), (0, -.12), (.09, .09), (-.09, -.09), (.09, -.09), (-.09, .09)))]
    if dr and len(pool) > 3:   # the named half of the governorate (judged against the governorate's whole outline, not the leftover patch)
        allp = [q for g in gv for q in _gov_grid(g, .04)]
        n = (dr[0] ** 2 + dr[1] ** 2) ** .5
        sc = sorted((dr[0] * q[0] + dr[1] * q[1]) / n for q in allp)
        thr = sc[len(sc) // 2] if sc else -1e9
        part = [q for q in pool if (dr[0] * q[0] + dr[1] * q[1]) / n >= thr]
        if part: pool = part
    if not pool: return None
    if mountain:
        hs = [(alt_at(q[0], q[1]) or 0, q) for q in pool]
        hs.sort(key=lambda t: -t[0])
        top = [q for a, q in hs[:max(1, len(hs) // 20)]]
        la = sum(q[0] for q in top) / len(top); lo = sum(q[1] for q in top) / len(top)
        best = max(top, key=lambda q: -((q[0] - la) ** 2 + (q[1] - lo) ** 2))   # the highest ground nearest the cluster of highest ground
        return round(best[0], 4), round(best[1], 4), 12
    la = sum(q[0] for q in pool) / len(pool); lo = sum(q[1] for q in pool) / len(pool)
    best = min(pool, key=lambda q: (q[0] - la) ** 2 + (q[1] - lo) ** 2)
    return round(best[0], 4), round(best[1], 4), 20

def fit_gov(lat, lon, govs):
    """keep the point inside the governorate(s) the text names; move it to the nearest point inside if it is clearly outside"""
    if near_govs(lat, lon, govs): return lat, lon
    best = None
    for g in govs:
        mp = _GOV.get(g)
        if not mp: continue
        for i in range(-30, 31):
            for k in range(-30, 31):
                y, x = lat + i * .02, lon + k * .02
                d = (i * i + k * k) ** .5
                if (not best or d < best[0]) and inside(x, y, mp) and inside(x + .02, y, mp) and inside(x - .02, y, mp) and inside(x, y + .02, mp) and inside(x, y - .02, mp): best = (d, y, x)
    return (round(best[1], 4), round(best[2], 4)) if best else (lat, lon)

def actor(text):
    """who performs the action: the Houthi or the government / coalition term that comes first (before the launch verb when there is one)"""
    m = LAUNCH.search(text); cut = m.start() if m else len(text)
    h, g = HOU_RX.search(text[:cut]), GOV_RX.search(text[:cut])
    hs = h.start() + len(h.group()) - len(h.group().lstrip()) if h else 0
    if h and (not g or hs < g.start()): return "hou"
    if g and (not h or g.start() < hs): return "gov"
    return None

_NORM = str.maketrans({"أ": "ا", "إ": "ا", "آ": "ا", "ى": "ي", "ة": "ه"})
TASH = re.compile(r"[\u064B-\u065F\u0670\u0640]")
def norm(x): return re.sub(r"[\u064B-\u065F\u0670]", "", x).translate(_NORM)
STOP = set(norm(w) for w in "المحاور محاور المحور الجبهات المعارك المواجهات الجبل المدينة المحافظة المديرية الحوثي الحوثيين الجيش القوات الحكومة الشرعية السعودية الإمارات اليمن اليمني الوطني الطريق الشارع المركز الميناء الوادي الساحل الحدود الجبهة الجنوبية الشمالية الغربية الشرقية الوسطى العاصمة المنطقة القرية الحي المستشفى المدرسة الجامعة المطار البحر الأحمر العربي الرئاسي الانتقالي التحالف الأمم المتحدة".split())
_GI = None
_POI = []
def geo_index(build=False):
    """every known small place, indexed by normalised name -> [(name, lat, lon, governorate, district, source, ring)]:
    OpenStreetMap (geo_ye.tsv) + Overture facilities (ov_ye.tsv) + OCHA settlements (ocha_ye.tsv: official village list with its
    district) + curated researched places (places_ye.json, with a confidence ring). The same name may have several rows: places
    that share a name are told apart by the clues of the text (see pick_place); never guessed."""
    global _GI, _POI
    if _GI is not None: return _GI
    if not build:   # warm runner (server/zygote.py): this script runs as __main__, the warm process already loaded the same index
        m = sys.modules.get("fetch_events")   # file into its own copy of this module (it restarts if that file changes)
        if m is not None and m.__dict__ is not globals() and getattr(m, "_GI", None):
            _GI = m._GI; _POI[:] = m._POI; return _GI
    stamp = gi_stamp()
    try:   # the built index is cached: rebuilt only when a source list changes (building it takes seconds; runs are every minute)
        import pickle
        c = pickle.load(open(GI_CACHE, "rb"))
        if c["stamp"] == stamp or not build:   # a stale cache is still used until build_geo_index.py refreshes it
            _GI = c["gi"]; _POI[:] = c["poi"]
            if build and c["stamp"] == stamp and not os.path.isfile(GI_CACHE + ".stamp"):
                try: json.dump(stamp, open(GI_CACHE + ".stamp", "w"))
                except OSError: pass
            return _GI
    except Exception: c = None
    if not build:   # never build inside a timed fetch/audit run: the geo lane (build_geo_index.py, long timeout) does it
        _GI = {}; return _GI
    _GI = {}; seen = set()
    def add(nm, la, lo, g, dist, src, ring):
        key = re.sub(r"^ال", "", norm(nm).strip())
        if len(key) < 4 or key in STOP or key.replace(" ", "") in STOP: return
        cell = (key, round(la, 2), round(lo, 2))
        if src != "curated":
            if cell in seen: return   # same place from two lists (constant time: a common name can have thousands of rows)
            seen.add(cell)
        _GI.setdefault(key, []).append((nm, la, lo, g, dist, src, ring))
    for path in ("geo_ye.tsv", "ov_ye.tsv", "ocha_ye.tsv"):   # OpenStreetMap names + Overture Maps facilities + OCHA settlements (frozen, private)
        try:
            for line in open(path, encoding="utf-8"):
                f = line.rstrip("\n").split("\t")
                if len(f) < 3: continue
                la, lo = float(f[1]), float(f[2]); g = gov_of(la, lo)
                if f[3:4] and f[3].startswith("poi:"):
                    if g: _POI.append((norm(f[0]), f[0], la, lo, g))
                    continue
                if g: add(f[0], la, lo, g, (f[5] if len(f) > 5 else ""), path.split("_")[0], None)
        except (OSError, ValueError): continue
    for c in curated():
        for nm in [c["name"]] + c.get("alt", []):
            add(nm, c["lat"], c["lon"], c.get("gov") or gov_of(c["lat"], c["lon"]) or "", c.get("district", ""), "curated", CONF_RING.get(c.get("conf"), c.get("ring")) if c.get("conf") != "inferred" else c.get("ring", 12))
    for k in list(_GI):   # a name shared by dozens of places (mosque / school names) can never single out one: not used for placing
        if len(_GI[k]) > GENERIC_N and not any(r[5] == "curated" for r in _GI[k]): del _GI[k]
    try:
        import pickle
        tmp = "%s.%d.tmp" % (GI_CACHE, os.getpid()); pickle.dump({"stamp": stamp, "gi": _GI, "poi": list(_POI)}, open(tmp, "wb"), protocol=4); os.replace(tmp, GI_CACHE)
        json.dump(stamp, open(GI_CACHE + ".stamp", "w"))   # lets the geo lane see «up to date» without loading the whole index
    except Exception as ex: print("geo index cache not written:", ex)
    return _GI

GI_CACHE, GI_VER, GENERIC_N = "geo_index.cache", 2, 40   # 2: «المحاور» / «المحور» (= front axes) are never a village
def gi_stamp():
    srcs = [f for f in ("geo_ye.tsv", "ov_ye.tsv", "ocha_ye.tsv", os.path.join(os.path.dirname(os.path.abspath(__file__)), "places_ye.json")) if os.path.isfile(f)]
    return [[f, os.path.getmtime(f)] for f in srcs] + [GI_VER]

CONF_RING = {"verified": None, "probable": 3}
_CUR = None
def curated():
    global _CUR
    if _CUR is None:
        try: _CUR = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "places_ye.json"), encoding="utf-8")).get("places", [])
        except (OSError, ValueError): _CUR = []
    return _CUR

def near_district(la, lo, g):
    """district a point most likely lies in: the nearest district centre of the same governorate (approximate, for clue matching only)"""
    best = None
    for rows in dist_index().values():
        for n, dla, dlo, dg in rows:
            if dg != g: continue
            d = abs(dla - la) + abs(dlo - lo)
            if best is None or d < best[0]: best = (d, n)
    return best[1] if best and best[0] < .5 else ""

def districts_named(text):
    """district names the text itself mentions ('مديرية المسراخ', 'بالمسراخ')"""
    out = set(); t = norm(text)
    for key, rows in dist_index().items():
        if len(key) >= 4 and re.search(r"(?<![\w])(?:و|ب|ل|في )?(?:ال)?" + re.escape(key) + r"(?![\w])", t):
            out.update(r[0] for r in rows)
    return out

def pick_place(name, hits, text, ctx):
    """one place among same-named ones, by the text's clues; None if the clues cannot single one out (never guess).
    Clue order: a curated researched entry > the governorate the text names > the district it names > all close together."""
    cur = [h for h in hits if h[5] == "curated"]
    c = cur or hits
    if ctx:
        c = [h for h in c if h[3] in ctx]
        if not c: return None
    spread = lambda L: max(abs(h[1] - L[0][1]) + abs(h[2] - L[0][2]) for h in L)
    if len(c) > 1 and spread(c) > .1:
        dn = districts_named(text)
        if dn:
            dc = [h for h in c if (h[4] or near_district(h[1], h[2], h[3])) in dn]
            if dc: c = dc
    if len(c) > 1 and spread(c) > (.1 if ctx else .25):
        import placeq
        placeq.note(name, "ambiguous", text, [h[3] for h in c], {"candidates": [[h[0], round(h[1], 3), round(h[2], 3), h[3], h[4], h[5]] for h in c[:6]]})
        return None
    la = sum(h[1] for h in c) / len(c); lo = sum(h[2] for h in c) / len(c)
    return (c[0][0], la, lo, c[0][3], c[0][6])

_DI = None
DIST_KM = 12   # a district centre is not an event position: it is always drawn as an uncertainty ring
def dist_index():
    """district centres from a third-party list (districts_ye.json: cross-checked, 28 doubtful entries excluded). Fallback only:
    used when OSM/curated places have no match AND the text names the district's own governorate"""
    global _DI
    if _DI is not None: return _DI
    _DI = {}
    try:
        for n, g, la, lo in json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "districts_ye.json"), encoding="utf-8")):
            key = re.sub(r"^ال", "", norm(n).strip())
            if key in STOP or key.replace(" ", "") in STOP: continue
            _DI.setdefault(key, []).append((n, la, lo, g))
    except (OSError, ValueError): pass
    return _DI

PLACE_CUE = {norm(w) for w in "قرية قريتي قرى منطقة منطقتي مناطق بلدة بلدتي عزلة مديرية جبل جبال وادي حي مدينة سوق تبة جبهة جبهات مخيم محلة مفرق نقطة عقبة سد".split()}

def geo_places(text, taken, ctx):
    """small places named in the text (villages, valleys, peaks...) -> [(display, lat, lon, 2, start)]; a name that exists in several
    places is only used when a governorate named in the text singles one out"""
    gi = geo_index()
    if not gi and not dist_index(): return []
    toks = [(norm(m.group()), m.start(), m.end()) for m in re.finditer(r"[\u0600-\u06FF]+", text)]
    out, used = [], set()
    for n in (3, 2, 1):
        for i in range(len(toks) - n + 1):
            if any(j in used for j in range(i, i + n)): continue
            st, en = toks[i][1], toks[i + n - 1][2]
            if any(st < te and en > ts for ts, te in taken): continue
            ph = " ".join(t[0] for t in toks[i:i + n]); vars_ = [ph]
            if ph[:1] in "وبلكف": vars_.append(ph[1:])
            if ph[:2] in ("وب", "ول", "وك", "فب", "لل"): vars_.append(ph[2:])
            hit = None
            for v in vars_:
                v = re.sub(r"^ال", "", v)
                if v in gi and v not in STOP: hit = gi[v]; break   # STOP also at lookup: a cached index built before a word joined STOP ('محاور') never yields it
            if hit and n == 1 and not any(h[5] == "curated" for h in hit) and not (i and toks[i - 1][0] in PLACE_CUE):
                hit = None   # a single word from the big lists ('المستشفى', 'الضربة', 'المحاولة'...) is a place only after a place cue: 'قرية X', 'منطقة X'
            if not hit:
                dh = [h for v in vars_ for h in dist_index().get(re.sub(r"^ال", "", v), [])] if ctx else []
                dh = [h for h in dh if h[3] in ctx]
                if len(dh) != 1: continue
                nm, la, lo, g = dh[0]; INFER[(nm + " · " + g, round(la, 4), round(lo, 4))] = DIST_KM
                out.append((nm + " · " + g, la, lo, 2, st)); used.update(range(i, i + n))
                if len(out) >= 3: return out
                continue
            pk = pick_place(ph, hit, text, ctx)
            if not pk: continue
            nm, la, lo, g, ring = pk
            if ring: INFER[(nm + " · " + g, round(la, 4), round(lo, 4))] = ring
            out.append((nm + " · " + g, la, lo, 2, st)); used.update(range(i, i + n))
            if len(out) >= 3: return out
    return out

def queue_names(h, why, p):
    """places research queue: local names the news uses that the map could not pin (unresolved), or pinned only by
    inference (approx); a name later pinned by a gazetteer or the curated list is closed as resolved"""
    try:
        import placeq
        names = placeq.names_in(h)
        if not names: return
        govs = [g for g in GOVN if g in h]
        if why in ("no_place", "weak_place"):
            for n in names: placeq.note(n, "unresolved", h, govs)
        elif p:
            core = lambda n: re.sub(r"^ال", "", norm(n.split()[-1]))
            disp = norm(p[0])
            for n in names:
                if core(n) in disp and p[3] >= 2 and not uncertainty(h, p): placeq.resolved(n, p[0])
                elif core(n) not in disp: placeq.note(n, "approx" if p[3] >= 1 else "unresolved", h, govs, {"placed_at": p[0]})
    except Exception as ex: print("places queue:", ex)

def places(text):
    """every gazetteer mention with its role (origin / target / other), chained through 'and'"""
    found = {}
    for rx, n, la, lo, lv in G:
        for m in rx.finditer(text):
            if n not in found or m.start() < found[n][0]: found[n] = (m.start(), m.end(), la, lo, lv)
    ctx = set()
    for n, v in found.items():
        if n in GOV_ALIAS: ctx.update(GOV_ALIAS[n])
        elif v[4] == 1 and n in GOVN: ctx.add(n)
    taken = [(v[0], v[1]) for n, v in found.items() if v[4] < 2 or not ctx or gov_of(v[2], v[3]) in ctx or gov_of(v[2], v[3]) is None]   # a curated place that contradicts the text's governorate does not block the gazetteer
    for n, la, lo, lv, st in geo_places(text, taken, ctx):
        if n not in found: found[n] = (st, st + len(n.split(" · ")[0]), la, lo, lv)
    L = sorted(((v[0], v[1], n, v[2], v[3], v[4]) for n, v in found.items()))
    out = []; prev = None
    for st, en, n, la, lo, lv in L:
        w = text[max(0, st - 26):st]
        role = "origin" if (ORIGIN_W.search(w) and LAUNCH.search(text[:st])) else "target" if TARGET_W.search(w) else None
        if role is None and prev and prev[0] in ("origin", "target") and re.fullmatch(r"\s*[،,]?\s*(?:و)?\s*", text[prev[1]:st] + ("" if text[st:st + 1] != "و" else "")): role = prev[0]
        if role is None and prev and prev[0] in ("origin", "target") and text[st:st + 1] == "و" and re.fullmatch(r"\s*[،,]?\s*", text[prev[1]:st]): role = prev[0]
        out.append((n, la, lo, lv, role, st)); prev = (role, en)
    return out

DIRS = [("north", re.compile(r"شمال\w*|الشمالي\w*")), ("south", re.compile(r"جنوب\w*|الجنوبي\w*")), ("east", re.compile(r"شرق\w*|الشرقي\w*")), ("west", re.compile(r"غرب\w*|الغربي\w*"))]
DIRV = {"north": (1, 0), "south": (-1, 0), "east": (0, 1), "west": (0, -1)}

def direction(text, st):
    """compass words just before the place ('غربي تعز', 'شرق وجنوب تعز', 'جنوب شرقي محافظة الجوف') -> (dlat, dlon) unit offset"""
    w = text[max(0, st - 40):st]
    m = re.search(r"((?:(?:و)?(?:شمال|جنوب|شرق|غرب)\w*\s*){1,3})(?:ال)?(?:مدينة|محافظة|مديرية|منطقة|جبهة)?\s*$", w + " ")
    if not m: return None
    dy = dx = 0
    for nm, rx in DIRS:
        if rx.search(m.group(1)): dy += DIRV[nm][0]; dx += DIRV[nm][1]
    return (dy, dx) if dy or dx else None


# ---- Landmarks (coast guard HQ, ports, airports, hospitals, camps...) -> their real location -----------------------
LM_KW = ["خفر السواحل", "قاعدة", "معسكر", "ثكنة", "مطار", "ميناء", "مصفاة", "مستشفى", "سجن", "جامعة", "قصر", "قيادة", "مقر", "كلية", "مركز شرطة", "إدارة أمن", "محطة"]
LM_RX = re.compile(r"(?<![\w])(?:و?[بلف])?((?:" + "|".join(LM_KW) + r")(?:\s+(?:ال)?\w+){0,3})")   # 'بمطار الحديدة' / 'لمعسكر' / 'وميناء': the attached preposition is not part of the name

# ---- Verified facilities: their own position, before any area guess (airports: ICAO data, the same table as fetch_airports.py) ----------
FACILITIES = [
    (r"مطار\s+(?:صنعاء|الديلمي)|قاعدة\s+الديلمي", "مطار صنعاء", 15.4763, 44.2197, "أمانة العاصمة"),
    (r"مطار\s+عدن", "مطار عدن", 12.8295, 45.0288, "عدن"),
    (r"مطار\s+الحديدة", "مطار الحديدة", 14.7530, 42.9763, "الحديدة"),
    (r"مطار\s+تعز", "مطار تعز", 13.6859, 44.1391, "تعز"),
    (r"مطار\s+سيئون", "مطار سيئون", 15.9661, 48.7883, "حضرموت"),
    (r"مطار\s+(?:الريان|المكلا)", "مطار الريان · المكلا", 14.6626, 49.3750, "حضرموت"),
    (r"مطار\s+سقطرى", "مطار سقطرى", 12.6307, 53.9058, "حضرموت"),
    (r"مطار\s+الغيضة", "مطار الغيضة", 16.1917, 52.1750, "المهرة"),
]
FAC_RX = [(re.compile(r"(?<![\w])(?:و?[بلف])?(?:" + rx + r")"), n, la, lo, g) for rx, n, la, lo, g in FACILITIES]
def facility(text):
    """a verified facility named in the text -> (name, lat, lon, governorate); the first one named wins"""
    best = None
    for rx, n, la, lo, g in FAC_RX:
        m = rx.search(text)
        if m and (best is None or m.start() < best[0]): best = (m.start(), n, la, lo, g)
    return best[1:] if best else None
LM_CACHE_F = "landmarks.cache"   # private working file, never published
def _lm_cache():
    try: return json.load(open(LM_CACHE_F, encoding="utf-8"))
    except Exception: return {"q": {}, "day": "", "n": 0}

def landmark_phrase(text):
    """'مقر قوات خفر السواحل بمديرية التواهي في عدن' -> the facility phrase used to find its real position"""
    m = LM_RX.search(text)
    return m.group(1).strip() if m else None

BAD_LABEL = re.compile(r"جمهور|مجموع|حزب|جماع|منظم|أبناء|ابناء|ديمقراط|الشعبي|مجلس|جبهة|حركة|تجمع|ائتلاف|إئتلاف|نقابة|جمعية|مؤسسة|رابطة|اتحاد|إتحاد|لجنة|منتدى|شركة|مكتب")
def label_ok(nm):
    """a place label must be a place or facility, not a party / group / association that merely has 'headquarters' in its name"""
    return bool(nm) and not BAD_LABEL.search(nm)

POI_GENERIC = {re.sub(r"^ال", "", norm(w)) for w in "يمني يمنية عام عامة حكومي حكومية مركزي مركزية جديد جديدة كبير رئيسي رئيسية محافظة مدينة عسكري عسكرية".split()} | {re.sub(r"^ال", "", norm(k)) for k in LM_KW}
# a governorate / capital name is where the text already put the point, never what identifies the facility: «مصادر من صنعاء… مركز قيادة» is not «مدرسة صنعاء لتعليم قيادة السيارات»
POI_GOVW = {re.sub(r"^ال", "", norm(g)) for g in list(GOVN) + ["صنعاء", "عدن", "تعز", "الحديدة", "المكلا", "مأرب"]}

def poi_refine(text, la, lo, lv, govs):
    """OpenStreetMap institution (coast guard, port, camp...) named in the text near the located point; only when unambiguous"""
    geo_index()
    if not _POI: return None
    ntext = norm(text); rad = .08 if lv >= 2 else .18
    ttok = {re.sub(r"^ال", "", w) for w in re.findall(r"[\u0600-\u06FF]+", ntext)}   # whole words only: 'اليمني' is not in 'اليمنية'

    cands = []
    for kw in LM_KW:
        if norm(kw) not in ntext: continue
        for nn, nm, pla, plo, g in _POI:
            if norm(kw) in nn and label_ok(nm) and (not govs or g in govs) and abs(pla - la) < rad and abs(plo - lo) < rad and not inst_conflict(nn, ntext):
                # the facility name must also share a distinctive word with the text, not just the keyword
                if any(len(w) > 3 and w in ttok and w not in POI_GENERIC and w not in POI_GOVW for w in (re.sub(r"^ال", "", x) for x in nn.split())) or nn == norm(kw): cands.append((((pla - la) ** 2 + (plo - lo) ** 2) ** .5, nm, pla, plo))
    if not cands: return None
    cands.sort()
    if len(cands) > 1 and cands[1][0] < cands[0][0] * 2 and cands[1][0] > .02: return None   # ambiguous
    return cands[0][1], cands[0][2], cands[0][3]

def inst_conflict(a, b):
    """29 Dec: 'جامعة تعز فرع الحوبان' was placed on 'جامعة الحكمة - فرع الحوبان': a named university / hospital is only itself"""
    a, b = norm(a), norm(b)
    for kw in ("مستشفي", "جامعه"):
        ma, mb = re.search(norm(kw) + r"\s+(?:ال)?(\S+)", a), re.search(norm(kw) + r"\s+(?:ال)?(\S+)", b)
        if ma and mb and ma.group(1) != mb.group(1) and "فرع" not in (ma.group(1), mb.group(1)) and ma.group(1) != "-": return True
    fb = re.search(r"فرع\s+(?:منطقه\s+|مدينه\s+|مديريه\s+)?(?:ال)?(\S{3,})", b)   # '…فرع منطقة الحوبان': the main campus elsewhere is not the branch
    if fb and re.search(r"جامعه|مستشفي|كليه", a) and fb.group(1) not in a: return True
    return False

def name_ok(nm, ph):
    """a map answer must really be the facility asked for: it shares a distinctive word with the phrase (or the specific keyword)"""
    a, b = norm(nm), norm(ph or "")
    if inst_conflict(a, b): return False
    for kw in ("خفر السواحل", "مطار", "ميناء", "مصفاه", "مستشفي", "جامعه"):
        if norm(kw) in a and norm(kw) in b: return True
    gen = set(norm(w) for w in "مقر قوات قيادة قاعدة معسكر ثكنة مركز محطة قصر سجن كلية بمديرية مديرية في على من الى إلى".split())
    return any(len(w) > 3 and w not in gen and w in a for w in b.split())

def google_refine(text, label, la, lo, lv, govs):
    if os.environ.get("RQ_OFFLINE"): return None
    """Google Places lookup of the facility (needs GOOGLE_MAPS_KEY in the server environment). Cached; capped per day; the answer is
    only accepted when it lies in the governorate the text names and near the already-located point."""
    key = os.environ.get("GOOGLE_MAPS_KEY", "").strip(); ph = landmark_phrase(text)
    if not key or not ph: return None
    q = (ph + " " + label.split(" · ")[0] + " " + (sorted(govs)[0] if govs else "") + " اليمن").strip()
    C = _lm_cache(); day = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    if C.get("day") != day: C["day"], C["n"] = day, 0
    hit = C["q"].get(q)
    if hit is None:
        if C["n"] >= 150: return None
        C["n"] += 1
        try:
            import urllib.request
            body = json.dumps({"textQuery": q, "languageCode": "ar", "regionCode": "YE", "maxResultCount": 3,
                               "locationBias": {"circle": {"center": {"latitude": la, "longitude": lo}, "radius": 15000.0 if lv >= 2 else 30000.0}}}).encode()
            req = urllib.request.Request("https://places.googleapis.com/v1/places:searchText", data=body, headers={"Content-Type": "application/json",
                "X-Goog-Api-Key": key, "X-Goog-FieldMask": "places.displayName,places.location"})
            pl = (json.loads(urllib.request.urlopen(req, timeout=20).read().decode()).get("places") or [])
            hit = [[(p.get("displayName") or {}).get("text", ""), p["location"]["latitude"], p["location"]["longitude"]] for p in pl if p.get("location")]
        except Exception as e:
            print("google places fail", str(e)[:80]); json.dump(C, open(LM_CACHE_F, "w", encoding="utf-8"), ensure_ascii=False); return None
        C["q"][q] = hit; json.dump(C, open(LM_CACHE_F, "w", encoding="utf-8"), ensure_ascii=False)
    for nm, pla, plo in hit:
        if abs(pla - la) < (.15 if lv >= 2 else .3) and abs(plo - lo) < (.15 if lv >= 2 else .3) and (not govs or near_govs(pla, plo, [g for g in govs if g in _GOV], .03)) and label_ok(nm) and name_ok(nm, ph): return nm, pla, plo
    return None

def nominatim_refine(text, label, la, lo, lv, govs):
    if os.environ.get("RQ_OFFLINE"): return None   # tests and the deploy gate never touch the network
    """OpenStreetMap's own free search (Nominatim, 1 request/second max, every answer kept for good in landmarks.cache): the facility named in
    the text, accepted only inside the governorate the text names, near the already-located point, and only if its name matches the facility"""
    ph = landmark_phrase(text)
    if not ph: return None
    gv = sorted(govs)[0] if govs else ""; lab = label.split(" · ")[0]
    words = ph.split()
    qs = [ph + " " + lab + " " + gv, ph + " " + gv, " ".join(words[:2]) + " " + lab, " ".join(words[:2]) + " " + gv]
    C = _lm_cache(); today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    for q in dict.fromkeys(x.strip() + " اليمن" for x in qs):
        key = "nom2:" + q; hit = C["q"].get(key)
        if hit is None:
            if C.get("nday") == today and C.get("nn", 0) >= 80: return None
            try:
                import urllib.request, urllib.parse
                u = "https://nominatim.openstreetmap.org/search?" + urllib.parse.urlencode({"q": q, "format": "jsonv2", "countrycodes": "ye", "accept-language": "ar", "limit": 4})
                time.sleep(1.1)
                r = json.loads(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "rqban-feed/1.0"}), timeout=20).read().decode())
                hit = [[re.split(r"[،,]", x.get("display_name", ""))[0].strip(), float(x["lat"]), float(x["lon"])] for x in r]
            except Exception as e:
                print("nominatim fail", str(e)[:80]); return None
            C["nn"] = (C.get("nn", 0) + 1) if C.get("nday") == today else 1; C["nday"] = today
            C["q"][key] = hit; json.dump(C, open(LM_CACHE_F, "w", encoding="utf-8"), ensure_ascii=False)
        for nm, pla, plo in hit:
            if abs(pla - la) < (.15 if lv >= 2 else .3) and abs(plo - lo) < (.15 if lv >= 2 else .3) and (not govs or near_govs(pla, plo, [g for g in govs if g in _GOV], .03)) and label_ok(nm) and name_ok(nm, ph): return nm, pla, plo
    return None

def locate(text, k, force_tgt=False):
    """-> (name, lat, lon, level, role, side, govs): the most specific place the text supports, consistent with the governorate it names"""
    text = re.sub(r"[\u064B-\u065F\u0670\u0640]", "", text)   # vowel marks / tatweel ('تَعِز', 'بعُزْلَة') never hide a place name
    text = re.sub(r"(?<![\w])(?:ب|و)?(مفرق|جولة)\s+(?:ال)?\S+(?=\s+(?:ب|في\s+)?مديرية\s)", r"\1", text)   # 'مفرق المخا بمديرية موزع': a junction named after a town lies in the district named, not in that town
    hd = re.split(r"\s*(?:\.{2,}|…)\s*", text, maxsplit=1)   # 'غارات تستهدف مواقع حوثية بمأرب.. وفك حصار تعز أولوية': a headline's second clause is another topic
    if len(hd) == 2 and len(hd[0]) >= 12 and places(hd[0]): text = hd[0]
    P = places(text)
    fc = facility(text)
    if fc and not force_tgt:   # a verified facility is the most precise place the text can give
        return (fc[0], fc[1], fc[2], 3, None, None, [fc[3]])
    if not P: return None
    act = actor(text)
    org = [p for p in P if p[4] == "origin"]; tgt = [p for p in P if p[4] == "target"]
    if force_tgt and not tgt: return None
    use_org = bool(org and (LAUNCH.search(text) or k in ("drone", "air"))) and not force_tgt and not (k == "clash" and tgt)   # 'قصف مدفعي من مناطق تمركزها بجبل صبر باتجاه أحياء تعز': shelling lands on its target, the gun position is context
    base = org if use_org else (tgt or P)
    # governorates the text itself names (for a launch: the launching side's governorates only)
    named = set()
    for n, la, lo, lv, role, st in (org if use_org else P):
        if n in GOV_ALIAS: named.update(GOV_ALIAS[n])
        elif lv == 1 and n in GOVN: named.add(n)
        else:
            g = gov_of(la, lo)
            if g and lv == 2 and re.search(r"\u00b7 " + re.escape(g) + "$", n): named.add(g)
    govs = set(named)
    # a specific place is only valid if it lies in a governorate the text names (e.g. 'الكسارة' in Marib is wrong when the text says 'غربي تعز')
    def ok_place(p):
        n, la, lo, lv, role, st = p
        if lv != 2 or not govs: return True
        g = gov_of(la, lo)
        return g is None or g in govs
    ctxg = set()
    for n, la, lo, lv, role, st in P:
        if n in GOV_ALIAS: ctxg.update(GOV_ALIAS[n])
        elif lv == 1 and n in GOVN: ctxg.add(n)
    if not use_org: govs = ctxg or govs
    pool = [p for p in base if ok_place(p)] or [p for p in P if ok_place(p)] or base
    pool = sorted(pool, key=lambda p: (-p[3], p[5]))
    n, la, lo, lv, role, st = pool[0]
    la0, lo0 = la, lo
    # compass offset: '3 غارات غربي تعز' is west of Taiz, not on top of it
    dr = direction(text, st)
    bg = between_govs(text) if lv == 1 else None
    bp = border_point(*bg) if bg and all(x in _GOV for x in bg) else None
    if bp: la, lo = bp; govs = set(govs) | set(bg)
    elif dr and lv >= 1:
        cg = compass_in_gov(n, *dr) if (lv == 1 and n in _GOV) else None
        if cg: la, lo = cg
        else:
            step = .09 if lv == 1 else .035
            dy, dx = dr; nrm = (dy * dy + dx * dx) ** .5
            la, lo = la + step * dy / nrm, lo + step * dx / nrm
    # owner, 18 Dec: Saudi Arabia works only with the legitimate government. Saudi support «in governorate X» means X's
    # main government-held city, never the governorate's centre (Taiz's centre lies on the Houthi side)
    if lv == 1 and n in LEGIT_CITY and not bp and not dr and SA_GIVE.search(text):
        cn, cla, clo = LEGIT_CITY[n]
        INFER[(cn, cla, clo)] = 5
        return (cn, cla, clo, 2, role, None, [n])
    # a Taiz front whose own spot is only approximate ('وادي أمان شمال مدينة تعز'): the text's own bearing from the city is the better evidence
    if lv == 2 and TAIZ_APPROX.get((n, la0, lo0), 0) >= 12:
        cm = CITY_DIR.search(text, st)
        if cm and cm.start() - st < 60:
            dy = dx = 0
            for nm, rx in DIRS:
                if rx.search(cm.group(1)): dy += DIRV[nm][0]; dx += DIRV[nm][1]
            if dy or dx:
                nrm = (dy * dy + dx * dx) ** .5
                la, lo = round(TAIZ_CITY[0] + .04 * dy / nrm, 4), round(TAIZ_CITY[1] + .04 * dx / nrm, 4)
                la, lo, sd = on_hou(n, la, lo, text, k)
                INFER[(n, round(la, 4), round(lo, 4))] = 8
                return (n, round(la, 4), round(lo, 4), 2, role, sd, ["تعز"])
    if lv == 2 and (n, la0, lo0) in TAIZ_APPROX:   # a listed Taiz front: its own point and ring, never pushed far by the coarse front-line map
        la, lo, sd = on_hou(n, la0, lo0, text, k)
        INFER[(n, round(la, 4), round(lo, 4))] = TAIZ_APPROX[(n, la0, lo0)]
        return (n, round(la, 4), round(lo, 4), 2, role, sd, ["تعز"])
    # 'مدينة تعز' is the besieged CITY (a few km across), not the governorate: anchor on the city, and a compass word ('غرب مدينة تعز') moves only a few km out of it
    # 'الجبهة الشرقية لمدينة تعز': a few km out of the city on that side
    # 'منطقة عراعر بالجبهة الشمالية لمدينة تعز': the text ties the spot to the city's front, so a same-named village far out in the governorate is a homonym
    cf = CITY_FRONT.search(text) if (n == "تعز" and lv == 1 or lv == 2 and km_between(la0, lo0, TAIZ_CITY[0], TAIZ_CITY[1]) > 15 and "تعز" in govs) and not bp else None
    if not cf and n == "تعز" and lv == 1 and not bp: cf = NAMED_FRONT.search(text)
    if cf:
        dy = dx = 0   # 'الجبهة الشمالية الغربية' (also typed 'الشمالة الغربية'): both bearings add up
        for w in cf.group(1).split():
            w = re.sub(r"^و?ال", "", re.sub(r"^و(?=(?:ال)?(?:شرق|غرب|شمال|جنوب))", "", w))
            if w.startswith("شرق"): dx += 1
            elif w.startswith("غرب"): dx -= 1
            elif w.startswith("شمال"): dy += 1
            elif w.startswith("جنوب"): dy -= 1
        nrm = (dy * dy + dx * dx) ** .5 or 1; dy, dx = dy / nrm, dx / nrm
        la, lo = TAIZ_CITY[0] + .05 * dy, TAIZ_CITY[1] + .05 * dx
        la, lo, sd = on_hou("مدينة تعز", la, lo, text, k)
        INFER[("مدينة تعز", round(la, 4), round(lo, 4))] = 8
        return ("مدينة تعز", round(la, 4), round(lo, 4), 2, role, sd, ["تعز"])
    # 'محيط تعز' / 'الأعنف منذ الحصار': the siege lines around the city, not the governorate's far west
    if n == "تعز" and lv == 1 and not bp and not dr and SIEGE_TAIZ.search(text) and not landmark_phrase(text):
        la, lo, sd = on_hou("محيط مدينة تعز", TAIZ_CITY[0], TAIZ_CITY[1], text, k)
        INFER[("محيط مدينة تعز", round(la, 4), round(lo, 4))] = 10
        return ("محيط مدينة تعز", round(la, 4), round(lo, 4), 2, role, sd, ["تعز"])
    if n == "تعز" and lv == 1 and not bp and CITY_TAIZ.search(text) and not landmark_phrase(text):
        la, lo = TAIZ_CITY
        if not dr:   # 'مصادر من تعز: غارات… شمال غربي مدينة تعز': the compass word sits before the city phrase, not before the source's 'تعز'
            for m_ in CITY_TAIZ.finditer(text):
                dr = direction(text, m_.start()) or dr
        if dr:
            dy, dx = dr; nrm = (dy * dy + dx * dx) ** .5
            la, lo = la + .05 * dy / nrm, lo + .05 * dx / nrm
        ring = 8 if dr else 4
        la, lo, sd = on_hou("مدينة تعز", la, lo, text, k)
        if sd: ring = max(ring, 8)
        INFER[("مدينة تعز", round(la, 4), round(lo, 4))] = ring
        return ("مدينة تعز", round(la, 4), round(lo, 4), 2, role, sd, ["تعز"])
    # owner decision 14 Dec: 'تعز' alone (no 'محافظة', no district, no bearing) means the city and its front lines, where almost all of the fighting is
    if n == "تعز" and lv == 1 and not bp and not dr and not TAIZ_GOV_WIDE.search(text) and not landmark_phrase(text):
        la, lo, sd = on_hou("محيط مدينة تعز", TAIZ_CITY[0], TAIZ_CITY[1], text, k)
        INFER[("محيط مدينة تعز", round(la, 4), round(lo, 4))] = 20
        return ("محيط مدينة تعز", round(la, 4), round(lo, 4), 2, role, sd, ["تعز"])
    ra = None; side0 = None
    if lv == 1 and n in GOVN or (lv == 1 and bg):
        side0 = act if use_org else None
        if side0 is None and (k == "air" or hou_struck(text, k)) and HOU_RX.search(text) and re.search(r"مواقع|معسكر|تجمعات|مخازن|أهداف|آليات|تعزيزات|تحشيدات|عناصر|مليشيات|ميليشيات|للجماعة|شبكات|مخازن", text): side0 = "hou"
        rg = set(govs) | set(bg or ())
        if not bg and len(rg) > 1 and n in GOVN and not FRONT_JOIN.search(text):   # 'غارات… بصنعاء والحديدة وحصار تعز': separate places in one roundup, not one area spanning them
            rg = (rg & (set(GOV_ALIAS.get(n, ())) | {n})) or rg; govs = set(rg)   # and the event belongs to that governorate (a stored copy averaged elsewhere is re-placed)
        city_named = not dr and not bg and (re.search(r"(?<![\w])(?:(?:ال)?مدينة|(?:ال)?عاصمة(?:\s+اليمنية)?)\s+" + re.escape(n) + r"(?![\w])", text) or (re.search(r"^[^:]{0,40}من\s+" + re.escape(n) + r"\s*:", text) and re.search(r"(?:أنحاء|انحاء|أحياء|احياء)\s+(?:\S+\s+){0,1}?(?:من\s+)?(?:ال)?مدينة(?![\w])", text))) and (side0 is None or side_at(lo, la) == side0)   # 25 Dec: 'ضربات تستهدف معسكرات حوثية في محيط مدينة عمران' is the city (Houthi-held), not the pooled Houthi ground of the governorate
        ra = None if city_named else refine_area(text, rg, dr, bool(bg), side0, bool(MOUNT.search(text)))
        if ra: la, lo = ra[0], ra[1]
    if lv == 1 and FEAT.search(text):
        fm = feature_refine(text, govs)
        if fm: n, la, lo, lv = fm[0], fm[1], fm[2], 2; ra = None
    lm = None
    if lv >= 1 and landmark_phrase(text):
        lm = google_refine(text, n, la, lo, lv, govs) or poi_refine(text, la, lo, lv, govs) or nominatim_refine(text, n, la, lo, lv, govs)
        if lm: n, la, lo, lv = lm[0], lm[1], lm[2], 3
    want = act if (use_org and not lm) else None
    if lm: return (n, round(la, 5), round(lo, 5), 3, role, None, sorted(govs))
    if want is None and (k == "air" or hou_struck(text, k)) and HOU_RX.search(text) and re.search(r"مواقع|معسكر|تجمعات|مخازن|أهداف|آليات|تعزيزات|تحشيدات|عناصر|مليشيات|ميليشيات|للجماعة", text): want = "hou"   # coalition strikes hit Houthi positions
    side = None
    if ra:
        INFER[(n, round(la, 4), round(lo, 4))] = ra[2]
        return (n, round(la, 4), round(lo, 4), lv, role, side0, sorted(govs))
    if want and lv >= 1:
        # a NAMED place is evidence: the coarse front-line map may move it only ~2 km (a governorate-level guess may move further)
        sp = snap(la, lo, want, govs or None, .3 if lv == 1 else NAMED_SNAP)
        if sp: la, lo = sp; side = want
    if govs:
        la, lo = fit_gov(la, lo, [g for g in govs if g in _GOV])
    return (n, round(la, 4), round(lo, 4), lv, role, side, sorted(govs))

BG_AFTER = re.compile(r"\s(?:عقب|بعد|إثر|اثر|عقيب)\s+(?:\S+\s+){0,1}?(?:سيطرة|سيطرت|سقوط|تقدم|انسحاب|استعادة|تحرير|السيطرة)")
def resolve(text, k):
    """-> (position, launch_point or None, launch place names). When the text gives BOTH ends ('launched from Dhale and Bayda towards Aden',
    'the missiles that targeted Aden were launched from north Dhale') the event sits at the TARGET and the launch point is returned
    separately so the map can draw the trajectory; with only a launch place the event stays at the launch point."""
    m_bg = BG_AFTER.search(text)
    if m_bg:   # 26 Dec: 'اشتداد المعارك في مشرعة وحدنان عقب سيطرة الحوثيين على صبر الموادم': the fighting is in Mashraa; the takeover is background
        pf = locate(text, k); pre = text[:m_bg.start()]
        for ctx in [""] + [" في " + g for g in ((pf[6] if pf else None) or [])]:   # the cut text keeps the governorate the whole text implies (the gazetteer never guesses a homonym without it)
            pb = locate(pre + ctx, k)
            if pb and (pb[3] >= 2 or not ctx): return pb, None, None
    p = locate(text, k)
    if not p: return None, None, None
    if p[4] == "origin":
        P = places(text)
        if any(x[4] == "target" for x in P):
            pt = locate(text, k, True)
            if pt and pt[4] == "target" and km_between(p[1], p[2], pt[1], pt[2]) >= 8:
                return pt, [round(p[2], 4), round(p[1], 4)], [x[0].split(" \u00b7 ")[0] for x in P if x[4] == "origin"][:3]
    return p, None, None

def place(text):
    best = None
    for rx, n, la, lo, lv in G:
        m = rx.search(text)
        if m and (best is None or lv > best[4] or (lv == best[4] and m.start() < best[5])):
            best = (n, la, lo, lv, lv, m.start())
    return best

def _load_kinds():
    """extra event kinds (icon + rule) from the dashboard-managed registry, or the repo seed; also published for the map and the dashboard"""
    here = os.path.dirname(os.path.abspath(__file__)); out = []
    try: reg = json.load(open(os.environ.get("RQ_KINDS") or os.path.join(here, "eventkinds.json"), encoding="utf-8"))
    except Exception:
        try: reg = json.load(open(os.path.join(here, "eventkinds.json"), encoding="utf-8"))
        except Exception: reg = {"kinds": []}
    for k in reg.get("kinds", []):
        try:
            if k.get("on", True) and k.get("key") and k.get("rx"):
                out.append((k["key"], re.compile(k["rx"]), re.compile(k["need"]) if k.get("need") else None, re.compile(k["not"]) if k.get("not") else None))
        except re.error: pass
    try:
        data = json.dumps(reg, ensure_ascii=False, indent=1)
        if not os.path.isfile("eventkinds.json") or open("eventkinds.json", encoding="utf-8").read() != data: open("eventkinds.json", "w", encoding="utf-8").write(data)
    except OSError: pass
    return out
EXT_KINDS = _load_kinds()

COALITION_STRIKE = re.compile(r"(?<![\w])التحالف\s*:?\s*(?:\S+\s+){0,1}?(?:استهدفنا|دمرنا|تعاملنا\s+مع|نفذنا\s+(?:ضربة|ضربات|عملية)|يدمر|يستهدف|استهدف|دمر)(?![\w])")
TALK_FUT = re.compile(r"(?<![\w])(?:سن|سي|ست)(?:تعامل|ستهدف|دمر|ضرب)\w*|سيتم|لن\s|تحذر|يحذر|ندين|يدين")
SMG_REASON = re.compile(r"(?:هجوم|اعتداء|استهداف|يستهدف|استهدف|قصف|هاجم|يهاجم)[^.]{0,60}(?:الحوثي|الحوثيين|المليشيا|الميليشيا)|(?:الحوثي|الحوثيين|المليشيا|الميليشيا)\s+(?:\S+\s+){0,3}?(?:يستهدف|استهدف|هاجم|يهاجم|قصف)|مسؤولية الهجوم|الهجوم الذي وقع|عقب اعتراض|انتقاما")   # smuggling named only as the REASON of an attack = an attack, not a seizure
GROUND = re.compile(r"مواجهات|اشتباكات|معارك|يخوض|تصد[يّ]|جبهات")
SUPPORT = re.compile(r"بإسناد|مسنود\w*|بمشاركة|إسناد")   # air / drones named only as support of a ground fight = clash
FUNERAL = re.compile(r"تشييع|يشيع\w*|مراسم دفن|جنازة|تأبين|تشييعهم")
# a tally of a past day ('54 غارة ... أمس') is a summary, not an incident happening now: it stays in the news ticker only
SUMMARY = re.compile(r"\d+\s*(?:غارة|غارات|ضربة|ضربات|هجوم|هجمات)[^.\n]{0,60}(?<![\w])(?:أمس|امس|الأمس|خلال (?:ال)?(?:يوم|ساعات|أسبوع|اسبوع|24))|حصيلة (?:غارات|ضربات|هجمات|يوم)"
                     r"|(?<![\w])(?:أمس|امس)\s+(?:\S+\s+){0,2}?\d+\s*(?:غارة|غارات|ضربة|ضربات)"   # 'شن أمس الاثنين 83 غارة' (yesterday's tally)
                     r"|(?:مصرع|مقتل)\s+\d{2,}\s+\S+[^.\n]{0,60}?\d{2,}\s*(?:غارة|غارات|ضربة|ضربات)"
                     r"|\d+\s*(?:قتيلا|قتيل|قتلى|جريحا|جرحى|ضحية|ضحايا|مدنيا|سيارات|سيارة|منازل|منزلا|مستشفيات|مدارس)[^.\n]{0,40}?خلال\s+(?:\d+\s+)?(?:شهر|شهرين|شهور|أشهر|اشهر|أسابيع|اسابيع|سنوات|سنة|عام|أعوام|أيام|ايام|يوما)")   # 'أسفر عن 846 قتيلا وجريحا خلال 4 شهور' (a period tally)   # 'مصرع 313 حوثيا… ب83 غارة' (a tally)
# only explosions heard, nobody / nothing named as their cause: marker «دوي انفجارات — السبب غير معروف» (scripts/boom.py)
from boom import heard_only, absorb_booms
HEARD_ONLY = re.compile(r"(?:سماع|سمع|دوي)\s+(?:\S+\s+){0,2}?(?:انفجار|انفجارات)")
CAUSE = re.compile(r"غار|طيران|قصف|صاروخ|صواريخ|مسير|مسيّر|حوثي|استهد|هجوم|اشتباك|قذيف|مدفع|عبوة|لغم")
# 'قصف' on a Houthi facility far from any front line (port, airport, depots, 'capabilities') is a strike from the air, not artillery
FACILITY_STRIKE = re.compile(r"قصف\w*\s+(?:\S+\s+){0,3}?(?:قدرات|منشأ\w*|ميناء|مطار|مخازن|مخزن|مستودع\w*|منصات|منصة|معسكر)|(?<![\w])استهداف\s+(?:\S+\s+){0,2}?(?:مقر|مقرات|موقع تخزين|مواقع تخزين|مخازن|مخزن|القصر الجمهوري|دار الرئاسة)")   # 26 Dec: 'استهداف مقر قيادة للميليشيا الحوثية في مبنى القصر الجمهوري بصنعاء' / 'استهداف موقع تخزين… في حي الجراف': a deep strike in Sanaa
SANAA_DEEP = re.compile(r"(?<![\w])(?:ب|في\s+|من\s+)?(?:صنعاء|أمانة العاصمة)(?![\w])")
SANAA_FRONT = re.compile(r"نهم|بني حشيش|صرواح|خولان|جبه|خطوط التماس|محافظة صنعاء")
ARTY = re.compile(r"مدفع\w*|هاون|قذائف|قذيفة|كاتيوشا|دبابة|دبابات|قنص|مواجهات|اشتباك\w*|معارك|جبهة|جبهات")
AD_ACTIVE = re.compile(r"(?:تفعيل|تشغيل|استنفار|إطلاق|اطلاق)\s+(?:ال)?(?:دفاعات|منظومات|منظومة|مضادات|المضادات)\s+(?:ال)?(?:جوية|الجوية|أرضية|الأرضية|الدفاع الجوي)")
POLICY_STMT = re.compile(r"(?:يكشف|تكشف|يؤكد|تؤكد|يعكس|تعكس|يظهر|تظهر)\s+(?:\S+\s+){0,1}?(?:همجية|إجرام|اجرام|وحشية|إرهاب|ارهاب|نهج|طبيعة|حقيقة)|(?:عمليات|عملياتنا|ضربات|ضرباتنا)\s+(?:\S+\s+){0,1}?(?:تقتصر|لا\s+تستهدف|لم\s+تستهدف)|(?<![\w])لا\s+صحة\s+(?:لما|ل)|(?:حريصون|حريصة)\s+على|(?:ينفي|تنفي|نفى|نفت)\s+(?:\S+\s+){0,2}?(?:استهداف|قصف)")
OFFICIAL_SAYS = re.compile(r"^\s*(?:قال|قالت|أكد|أكدت|اكد|حذر|حذرت|أعرب|أعربت|اعتبر|اعتبرت|وصف|وصفت|دعا|دعت|طالب|طالبت|ناشد|ناشدت)\s+(?:\S+\s+){0,1}?(?:وزير|وزيرة|الوزير|الوزيرة|رئيس|رئيسة|مفوض|المفوض|المبعوث|منسق|المنسق|الأمين العام|الامين العام|مسؤول|المسؤول|مسؤولة|مدير|المدير|مديرة|ممثل|الممثل|السفير|المتحدث باسم الأمم|رئيس بعثة|المقرر)")
ARMY_FOOTAGE = re.compile(r"(?:الجيش|القوات|المقاومة|الإعلام العسكري|التوجيه المعنوي)\S*\s+(?:\S+\s+){0,2}?(?:ينشر|تنشر|نشر|نشرت|يبث|تبث|بث|بثت)\s+(?:\S+\s+){0,1}?(?:مشاهد|لقطات|فيديو|مقطع|مقاطع|صور)")
PARTY_FOOTAGE = re.compile(r"(?:مشاهد|لقطات|فيديو|مقطع|صور)\S*\s+(?:\S+\s+){0,3}?(?:نشر|نشره|نشرها|نشرته|بث|بثه|بثها|بثته|يبث|تبث|ينشر|تنشر)\s+(?:ال)?(?:مركز الإعلامي|المركز الاعلامي|الإعلام الحربي|الاعلام الحربي)")
def kind(text):
    if SUMMARY.search(text): return None
    if re.search(r"(?:خلال|طوال|على مدار)\s+(?:شهر\s+)?(?:يناير|فبراير|مارس|أبريل|ابريل|مايو|يونيو|يوليو|أغسطس|اغسطس|سبتمبر|أكتوبر|اكتوبر|نوفمبر|ديسمبر|كانون|شباط|آذار|نيسان|أيار|حزيران|تموز|آب|أيلول|تشرين|الشهر\s+الماضي|العام\s+الماضي)", text): return None   # 1 Jan: 'محافظ تعز: المحافظة تعرضت خلال ديسمبر لتصعيد… إغلاق منفذ الضباب…': a month's review, not an incident
    if re.search(r"(?<![\w])(?:ب)?(?:الأمس|الامس)(?![\w])|(?:يوم|مساء|صباح|ظهر)\s+(?:أمس|امس)(?![\w])", text) and re.search(r"ضحايا|قتلى|قتيل|جرحى|جريح|مصاب|إصابة|اصابة|شهداء", text) and not re.search(r"ارتفاع\s+(?:عدد|حصيلة)|حصيلة\s+جديدة|(?<![\w])اليوم(?![\w])", text): return None   # 31 Dec: 'محافظ تعز: 16 طفلا و 8 نساء ضمن ضحايا القصف الحوثي على حي "أم القرى" بالأمس': the toll of yesterday's strike already on the map
    if re.search(r"(?:انتقلت|انتقل|دخلت|دخل)\s+(?:إلى|الى)\s+مرحلة\s+(?:جديدة|أخطر|اخطر)|مرحلة\s+جديدة\s+من\s+(?:ال)?(?:حصار|تصعيد|استهداف)", text): return None   # 31 Dec: 'محافظ تعز: ميليشيا الحوثي انتقلت إلى مرحلة جديدة من الحصار والاستهدافات': an assessment, not one incident
    if re.match(r"\s*(?:استمرار|تواصل|تتواصل|تستمر)\s+(?:ال)?(?:مواجهات|معارك|اشتباكات|المعارك|المواجهات)\s+(?:في|ب)\s*\S+\s*(?:\.{2,}|…)", text): return None   # 31 Dec: 'استمرار المواجهات في تعز.. ومشاهد لألغام حوثية بالبحر الأحمر': a news-bulletin title joining two topics, not one incident
    if re.search(r"(?:أعداد|اعداد|عدد)\s+(?:ال)?نازحين|(?:ال)?نازحون|موجة\s+نزوح|(?:أسرة|اسرة|عائلة)\s+نزحت|الوضع\s+(?:ال)?إنساني|الوضع\s+(?:ال)?انساني", text): return None   # 30 Dec: 'مكتب شؤون الحصار: أعداد النازحين تزداد بشكل كبير جراء الحصار والقصف الحوثي': a humanitarian statement, not one incident
    if re.search(r"(?<![\w])(?:و|ب)?تحييد\s+(?:أكثر من\s+|نحو\s+)?\d{2,}", text): return None   # 'تحييد 616 من قياداتهم وعناصرهم… وتدمير 124 وسيلة': an army tally of a period, not one incident
    if PARTY_FOOTAGE.search(text) or ARMY_FOOTAGE.search(text): return None
    if re.search(r"\d+(?:[.,]\d+)?\s*%|بنسبة\s+\d", text) and re.search(r"مفوضية|الأمم المتحدة|الامم المتحدة|منظمة|تقرير|إحصائي|احصائي|مكتب تنسيق|يونيسف|اليونيسف|الصليب", text): return None   # 'مفوضية اللاجئين: تعز تستحوذ على 60% من حالات النزوح الجديدة': a statistics report, not an incident at Taiz
    if re.search(r"(?:و)?(?:عددا|عدداً|عدد)\s+من\s+(?:ال)?محافظات|(?:و)?(?:محافظات|مناطق)\s+(?:يمنية\s+)?(?:أخرى|اخرى|عدة|متفرقة)(?!\s*(?:ب|في\s+|من\s+)(?:مدينة|محافظة|مديرية|ريف)\s)|(?:عدة|عده)\s+محافظات|(?:في\s+)?(?:مختلف|كافة|كل|جميع)\s+(?:ال)?جبهات(?!\s+(?:محافظ[ةه]\s+|مدينة\s+)?(?!القتال)\w)", text): return None   # 25 Dec: «قائد محور تعز: قواتنا تخوض المعارك… في مختلف الجبهات» names no front (the place is the speaker\'s title)   # 'مواجهات متواصلة… وغارات جوية تستهدف صنعاء وعددا من المحافظات': a country roundup, not one strike
    if re.match(r"^\s*من\s+\S+\s+(?:إلى|الى)\s+\S+", text) and len({g for g in GOVN if re.search(r"(?<![\w])(?:و|ب|في\s|من\s|إلى\s|الى\s)?" + re.escape(g) + r"(?![\w])", text)}) >= 2: return None   # 27 Dec: 'من صنعاء إلى لحج وتعز.. مواجهات مشتعلة ضد ميليشيا الحوثي': a roundup across governorates, not an incident in Sanaa
    if re.search(r"(?:مزاعم|ادعاءات|إدعاءات|رواية)\s+(?:\S+\s+){0,4}?(?:مضلل\w*|كاذب\w*|عارية عن الصحة|لا\s+أساس|ملفق\w*)|(?:مضلل\w*|كاذب\w*)[\"»”]?\s*$", text) and re.search(r"مزاعم|ادعاءات|إدعاءات|رواية", text): return None   # 27 Dec: 'التحالف: مزاعم الحوثيين بشأن استهداف القصر الجمهوري مضللة' is a rebuttal, not a strike
    if POLICY_STMT.search(text): return None   # 'عمليات الجيش تقتصر على استهداف الوسائل القتالية…' / 'لا صحة لما تروجه الميليشيا': a statement of policy or a denial, not an incident   # 'الجيش اليمني ينشر مشاهد مصورة توثق جانباً من المعارك': footage, not a new incident
    if re.search(r"جبهات", text) and len({g for g in GOVN if re.search(r"(?<![\w])(?:و|ب|في\s)?" + re.escape(g) + r"(?![\w])", text)}) >= 4: return None   # 'مواجهات مستمرة على جبهات الجوف ومأرب وصعدة ولحج وأبين': a country-wide roundup, not one incident
    if OFFICIAL_SAYS.search(text): return None
    if re.search(r"^[^:]{0,70}(?:الأمم المتحدة|الامم المتحدة|أوتشا|اوتشا|يونيسف|اليونيسف|برنامج الأغذية|الصحة العالمية|المفوضية|الصليب الأحمر|منظمة)[^:]{0,40}:", text) and re.search(r"مهدد|يهدد|تهدد|نحذر|تحذر|يحذر|ما لم|خطر|قد\s|يواجه|تواجه|بحاجة|يحتاج|تحتاج|نناشد|ندعو", text): return None   # 'مكتب الأمم المتحدة للشؤون الإنسانية: نحو 900 ألف شخص في تعز مهددون بنقص حاد في المياه ما لم…': an agency's warning, not an event   # 'قال مفوض الأمم المتحدة السامي… إن المدنيين في تعز… معرضون للموت والإصابة': an official's assessment, not an incident   # 'مشاهد ليلية نشره المركز الإعلامي… قال إنها من استهدافات…': a party's footage of earlier strikes, already on the map, not a new incident
    # a count of 20+ air strikes in one report is a tally of a period ('شنت 58 غارة جوية على مواقع… في تعز'), not one incident
    if any(int(n) >= 20 for n in re.findall(r"(?<!\d)(\d{2,4})\s*(?:غارة|غارات|ضربة جوية|ضربات جوية|عملية استهداف|عمليات استهداف|استهدافا|استهدافاً|عملية|عمليات|هجوم|هجمات|قتيلا|قتيلاً|قتيل|قتلى|جريحا|جريحاً|جريح|جرحى|عنصرا|عنصراً)", text)) and not re.search(r"(?<!\d)(?<!\d\s)(?:غارة|غارات|قصف|انفجار|هجوم)\s+(?:\S+\s+){0,3}?(?:على|استهدف|في)\s", text[:40]): return None   # '672 عملية استهداف… في مختلف الجبهات' (a tally)
    if re.search(r"(?<!\d)(\d{2,4})\s*(?:صاروخ\w*|مسير\w*|طائرة|قذيفة|قذائف)", text) and re.search(r"(?:خلال|في)\s+(?:ال)?(?:24|٢٤|48)\s*(?:ساعة|الساعة)|(?:خلال|في)\s+(?:الساعات|الأيام|الايام|الأسبوع|الاسبوع)\s+(?:ال)?(?:24|٢٤|الماضية|الأخيرة|الاخيرة)", text): return None   # 27 Dec: 'رصدنا إطلاق ميليشيا الحوثي 41 صاروخا باليستيا تجاه تعز في 24 ساعة': a tally of a period, not one incident
    if any(int(n) >= 10 for n in re.findall(r"(?<!\d)(\d{2,4})\s*صاروخ\w*\s+باليستي\w*\s+(?:و\s*)?(?:عددا|عدداً|عدد)\s+من\s+(?:ال)?(?:مسيرات|طائرات)", text)): return None   # 27 Dec: 'الحوثيون أطلقوا 14 صاروخا باليستيا وعددا من المسيرات الانتحارية نحو مدينة تعز': the army's day tally restated, not one attack
    if re.search(r"(?:صاروخ\w*|صواريخ|قصف صاروخي)\s+(?:\S+\s+){0,2}?(?:ت|ي)?(?:ستهدف|استهدف)\w*\s+(?:مواقع|تجمعات|تحصينات|معاقل|مواقعا)\s+(?:لل|ل)?(?:ميليشيا\s+|مليشيا\s+|جماعة\s+|ميليشيات\s+)?(?:ال)?حوثي", text) and not re.search(r"غارة|غارات|جوي|طيران|التحالف|مقاتلات|ضربات|ضربة", text): return "clash"   # 27 Dec: '5 صواريخ تستهدف مواقع للحوثيين في الجبهة الشرقية لتعز': fire ON Houthi positions at a front is ground fighting, not a Houthi missile attack
    if re.search(r"(?:مقتل|مصرع|إصابة|اصابة|سقوط)\s+\d+\s*(?:مدني\w*|أشخاص|اشخاص|قتلى|قتيل\w*|جريح\w*|جرحى|ضحايا|أطفال|اطفال|مواطن\w*)|\d+\s*(?:قتيلا|قتلى|جريحا|جرحى|ضحايا)", text) and re.search(r"خلال\s+(?:ال)?(?:24|٢٤|48)\s*(?:ساعة|الساعة)|خلال\s+(?:الساعات|الأيام|الايام|الأسبوع|الاسبوع)\s+(?:ال)?(?:24|٢٤|الماضية|الأخيرة|الاخيرة)", text): return None   # 27 Dec: 'مكتب شؤون الحصار في تعز: مقتل 5 مدنيين جراء قصف حوثي عشوائي خلال 24 ساعة': a casualty tally of a day, not one incident
    if any(int(n) >= 20 for n in re.findall(r"(?<!\d)(\d{2,4})\s+(?:من\s+)?(?:عناصر|عنصرا|مقاتلي|مسلحي|أفراد|افراد)", text)) and re.search(r"لقوا\s+حتفهم|لقي\w*\s+حتف|قتلوا|مصرع|مقتل|أصيب|اصيب|جرحى", text): return None   # 29 Dec: 'ما لا يقل عن 260 من عناصر الحوثيين لقوا حتفهم وأصيب أكثر من 400': a casualty tally of a period, not one incident
    if heard_only(text): return "boom"
    if re.search(r"(?<![\w])(?:انفجار|انفجارات|انفجارين|انفجاران)(?![\w])", text) and not CAUSE.search(text) and not re.search(r"خزان|غاز|اسطوانة|أسطوانة|محطة وقود|حريق|ماس كهربائي", text): return "boom"   # 'انفجار بمحيط مبنى الاتصالات المركزي في مديرية الثورة بصنعاء': an explosion, cause not named (no ground front in the capital)   # explosions heard, cause not named: its own honest marker (owner, 15 Dec), absorbed later by the cause report
    if FACILITY_STRIKE.search(text) and not ARTY.search(text) and SANAA_DEEP.search(text) and not SANAA_FRONT.search(text) and not re.search(r"(?:قصف|قصفت|قصفوا)\s+(?:ال)?حوثي|حوثي\w*\s+(?:\S+\s+){0,2}?(?:يقصف|قصف)", text): return "air"   # 'مصادر من صنعاء: تجدد القصف على معسكر الخرافي': the capital has no ground front, a camp bombed there is struck from the air
    if FACILITY_STRIKE.search(text) and not ARTY.search(text) and re.search(r"حوثي", text) and not re.search(r"(?:قصف|قصفت|قصفوا)\s+(?:ال)?حوثي|حوثي\w*\s+(?:\S+\s+){0,2}?(?:يقصف|قصف)", text): return "air"
    if FUNERAL.search(text) and not re.search(r"غارة|غارات|هجوم|استهداف", text): return None
    if re.search(r"نزع الألغام|إزالة الألغام|تفكيك (?:الألغام|ألغام)|مشروع مسام", text): return "hum"
    if COALITION_STRIKE.search(text) and not TALK_FUT.search(text): return "air"   # 'التحالف: تعاملنا مع 3 سفن عملت على تهريب…' / 'استهدفنا مصادر حيوية بميناء رأس عيسى': the Coalition's own strike (smuggling is only its reason)
    for k, rx, need, no in EXT_KINDS:   # specific kinds first (they may also be talk-like, e.g. an appeal)
        if k == "smg" and SMG_REASON.search(text): continue
        if rx.search(text) and (need is None or need.search(text)) and not (no and no.search(text)): return k
    if TALK.search(text): return None
    if re.search(r"(?:القوات|الجيش|قوات|ألوية|الوية|لواء)\s+(?:\S+\s+){0,3}?(?:تسيطر|سيطرت|يسيطر|تتقدم|تقدمت|يتقدم|تحرر|حررت|يحرر|تستعيد|استعادت|يستعيد)\s+(?:\S+\s+){0,2}?(?:على\s+)?(?:مواقع|موقع|مناطق|منطقة|قرى|قرية|جبل|تبة|مديرية|معسكر|معسكرات|في)|(?:سيطرة|تقدم|تحرير|استعادة)\s+(?:ال)?(?:قوات|القوات|الجيش)\s+(?:\S+\s+){0,3}?(?:على|في)\s+(?:\S+\s+){0,2}?(?:ال)?(?:مواقع|موقع|مناطق|منطقة|قرى|مديرية|جبل)", text) and not re.search(r"(?:عقب|بعد|إثر|اثر)\s+(?:سيطرة|تقدم|تحرير|استعادة)", text): return "clash"   # 29 Dec: 'القوات الحكومية تسيطر على مواقع بمديرية ماوية شرق تعز' / 'تقدم القوات في عدد من المواقع بمنطقة الصوالحة' are field advances (fighting), they had no marker
    if AD_ACTIVE.search(text): return "drone"   # 'تفعيل الدفاعات الجوية في عدن': air defences engaging an incoming drone/missile
    for k, rx, need in T:
        if k == "drone" and NOT_DRONE.search(text) and not re.search(r"صاروخ|صواريخ|باليستي", text): continue
        if k in ("drone", "air") and GROUND.search(text) and SUPPORT.search(text) and not re.search(r"غارة|غارات|ضربة|ضربات|استهدف\w* (?:ب|بـ)", text): continue
        if k == "drone" and not rx.search(re.sub(r"(?:راجم\w*|منصات|منصة)\s+(?:ال)?صواريخ|(?:لواء|ألوية|الوية|كتيبة|وحدة|سلاح|دائرة)\s+(?:ال)?(?:صواريخ|مسيرات|المسيرات|الطيران المسير)", " ", text)): continue   # 'المدفعية وراجمات الصواريخ': ground artillery rockets, never a missile/drone attack -> clash
        if k == "drone" and AIR_ON_LAUNCH.search(text): return "air"   # 'ضربات جوية استهدفت موقع إطلاق الصاروخين': the missiles are the target of an air strike
        if k == "drone" and rx.search(text) and re.search(r"(?:بال|و|ال)?مدفعية|مدفعي", text) and not re.search(r"صاروخ|صواريخ|باليستي|إسقاط|اسقاط|اعتراض", text): return "clash"   # 'استهداف تجمعات… بالمدفعية والطائرات المسيرة بالجوف': front-line fire with drones in support, as a ground fight with air support is
        if rx.search(text) and (need is None or need.search(text)): return k
    return None

def jitter(seed, lv):
    h = hashlib.sha1(seed.encode()).digest(); r = (0.012, 0.03, 0.02)[min(lv, 2)] if lv else 0.25
    return (h[0] / 255 - .5) * 2 * r, (h[1] / 255 - .5) * 2 * r

def event_id(c, n, ev):
    """Id of a new candidate, or None when it is an event already stored.
    The plain id hashes type + place + the first 50 letters, and Houthi-media headlines share a long prefix
    («وسائل إعلام تابعة لجماعة أنصار الله الحوثيين: غارات…»): 25 Dec, a new raid on Sanaa got the id of the 23 Dec raid
    and was dropped as already stored. A stored event more than 6 h away is another incident: the candidate takes an id
    that also hashes its time (checked first, so it keeps that id once the old event ages out)."""
    base = c["k"] + n + c["h"][:50]
    eid = hashlib.sha1(base.encode()).hexdigest()[:10]
    alt = hashlib.sha1((base + c["t"]).encode()).hexdigest()[:10]
    if alt in ev: return None
    if eid not in ev: return eid
    try:
        dt = abs((datetime.fromisoformat(ev[eid]["t"].replace("Z", "+00:00")) - datetime.fromisoformat(c["t"].replace("Z", "+00:00"))).total_seconds()) / 3600
    except Exception: return None
    return alt if dt > 6 else None


def finalize(eid, p):
    """final map position of an event: the located point + a tiny stable spread so several events do not stack,
    kept on the right side of the front line and inside the governorate the text names"""
    n, la, lo, lv, role, side, govs = p
    if lv >= 3 or (n, round(la, 4), round(lo, 4)) in INFER: return round(la, 5), round(lo, 5)   # a named facility / a position inferred from hard constraints: its real position, no spreading
    dx, dy = jitter(eid, lv); la2, lo2 = la + dy, lo + dx
    if side:
        sp = snap(la2, lo2, side, govs or None, .08 if lv <= 1 else NAMED_SNAP)
        la2, lo2 = sp if sp else (la, lo)
    if govs: la2, lo2 = fit_gov(la2, lo2, [g for g in govs if g in _GOV])
    if not gov_of(la2, lo2) and gov_of(la, lo): la2, lo2 = la, lo   # the spread never pushes a point off the land into the sea (Aden, 15 Dec)
    return round(la2, 4), round(lo2, 4)

# ---- the same incident reported by several outlets must be ONE icon; separate incidents must stay separate ----------------
GENERIC = set(norm(w) for w in "ضربات ضربة غارات غارة جوية جوي جوية مواقع موقع الحوثي الحوثيين الحوثية ميليشيا ميليشيات مليشيا مصادر يمنية يمني أعلن المركز الإعلامي للقوات المسلحة اليمنية القوات الطيران الحربي شن شنت استهدفت استهدف تابعة تابعه محافظة مديرية مدينة بين على في من إلى عن تم بعد قبل خلال أن إن التحالف العربي الجيش الوطني اليوم أمس السبت الأحد الاثنين الثلاثاء الأربعاء الخميس الجمعة".split())
def _prep(t):
    t = re.sub(r"(غارتان|غارتين|ضربتان|ضربتين)", "2", t)
    t = re.sub(r"(ثلاث|ثلاثة)\s+(غارات|ضربات)", "3 \\2", t)
    return t
def _nums(t): return set(re.findall(r"\d+", _prep(t)))
def _feats(t):
    out = set()
    for m in FEAT.finditer(t):
        for w in m.group().split()[1:]:
            w = re.sub(r"^ال", "", norm(w))
            if len(w) >= 3 and w not in GENERIC and w not in ("عقبه", "جبل", "وادي"): out.add(w)
    return out
def _cw(t): return set(re.sub(r"^(ال|ب|ل)", "", w) for w in (norm(x) for x in re.findall(r"[\u0621-\u064A]{3,}", t)) if re.sub(r"^ال", "", w) not in GENERIC and w not in GENERIC)
def similarity(a, b):
    sc = 0.0; na, nb = _nums(a), _nums(b)
    if na and na == nb: sc += .35
    if _feats(a) & _feats(b): sc += .4
    wa, wb = _cw(a), _cw(b); sc += .5 * len(wa & wb) / max(1, min(len(wa), len(wb)))
    return sc
def km_between(la1, lo1, la2, lo2):
    import math
    dy = (la1 - la2) * 111; dx = (lo1 - lo2) * 111 * math.cos(math.radians((la1 + la2) / 2)); return (dx * dx + dy * dy) ** .5
def _same_facility(a, b, dt, d, sc):
    """different kinds, but the same named facility hit within a few hours (e.g. the Tawahi coast-guard HQ reported as sea / clash / smuggling)"""
    na_, nb_ = _nums(a["title"]), _nums(b["title"])
    if dt <= 6 and d <= 25 + 1.5 * max(a.get("approx") or 0, b.get("approx") or 0) and (sc >= .2 or dt <= 2) and not (na_ and nb_ and na_ != nb_):   # within 2 h the named facility alone decides ('هجوم يستهدف ميناء رأس عيسى' / 'التحالف: تعاملنا مع 3 سفن… لميناء رأس عيسى')
        pa, pb = landmark_phrase(a["title"]), landmark_phrase(b["title"])
        if pa and pb:
            gen = set(norm(w) for w in "مقر قوات قيادة قاعدة معسكر ثكنة مركز محطة قصر سجن كلية بمديرية مديرية في على من الى إلى".split())
            return len({w for w in norm(pa).split() if len(w) >= 3 and w not in gen} & {w for w in norm(pb).split() if len(w) >= 3 and w not in gen}) >= 2
    return False
def _story(a, b):
    global _PLACE_TOK
    if not _PLACE_TOK: _PLACE_TOK = load_place_names("geo_ye.tsv") or frozenset({"_"})
    """the two headlines say the same thing (shared content-word check, numbers and place names must agree)"""
    try: return same_story(a["title"], b["title"], _PLACE_TOK)
    except Exception: return False
_MSL = re.compile(r"صاروخ|صواريخ|باليستي")
_UAV = re.compile(r"مسير|مسيّر|طائرات? بدون طيار|درون")
def weapons_differ(ta, tb):
    """27 Dec: 'سقوط صاروخ باليستي… في سوق مفرق شرعب' and 'أطلقت عددا من المسيرات الانتحارية تجاه تعز' came in the same minute from one outlet:
    a missile-only report and a drone-only report are two attacks, never one marker"""
    wa = (bool(_MSL.search(ta)), bool(_UAV.search(ta))); wb = (bool(_MSL.search(tb)), bool(_UAV.search(tb)))
    return {wa, wb} == {(True, False), (False, True)}


def _front(t):
    """the front a text names ('الجبهة الشمالية لمأرب', 'الجبهات الشمالية بمحافظة مأرب') -> (side, governorate) or None"""
    m = re.search(r"(?:ال)?جبه(?:ة|ه|ات)\s+(?:ال)?(شمال|جنوب|شرق|غرب)\w*\s+(?:ل|ب|في\s+)?(?:محافظة\s+|مدينة\s+)?(\S+)", t)
    return (m.group(1), re.sub(r"^(?:ال)|[.،,]$", "", m.group(2))) if m else None
def _named_site(t):
    """a named mosque / school / hospital the text gives ('مسجد عقبة بن نافع' = 'جامع عقبة بن نافع')"""
    s = {norm(m) for m in re.findall(r"(?<![\w])(?:ال)?(?:مسجد|جامع|مدرسة|مدرسه|مستشفى|مستشفي)\s+[\"«“']?((?:ال)?[ء-ي]{3,}(?:\s+(?:بن|ابن|أبو|ابو)\s+[ء-ي]{3,})?)", t) if not re.match(r"(?:ال)?(?:مدين|منطق|حي|قري|بلد)", m)}
    if re.search(r"(?:ال)?مصلين|صلاة\s+الجمعة", t): s.add("__prayer__")   # 1 Jan: 'استهدفت مصلين في تعز' is the strike on the mosque 'أثناء صلاة الجمعة'
    return s
def _hoods(t):
    """the named neighbourhoods a text gives ('حي أم القرى'), not a generic 'حي سكني'"""
    return {norm(m) for m in re.findall(r"(?<![\w])حي\s+[\"«“']?((?:ال)?[ء-ي]{2,}(?:\s+(?:ال)?[ء-ي]{3,})?)", t) if not re.match(r"سكن|مدني|شعبي|كامل|بأكمله", m)}
def same_incident(a, b):
    """a, b: stored events. Same kind, within 6h, located within ~50 km of each other (or the same place) and worded as the same incident"""
    if a["type"] == b["type"] == "drone" and weapons_differ(a["title"], b["title"]): return False
    same_kind = a["type"] == b["type"]
    dt = abs((datetime.fromisoformat(a["t"].replace("Z", "+00:00")) - datetime.fromisoformat(b["t"].replace("Z", "+00:00"))).total_seconds()) / 3600
    # owner decision 14 Dec: the same named facility (prec 3: a hospital, a camp...) reported again within a day = one incident
    if a["place"] == b["place"] and min(a.get("prec", 0), b.get("prec", 0)) >= 3 and dt <= 24 and similarity(a["title"], b["title"]) >= .25: return True
    if dt > 6: return False
    d = km_between(a["lat"], a["lon"], b["lat"], b["lon"])
    # a governorate-level point (prec 1) can sit up to its uncertainty ring away from where the incident really was
    wide = max([(e.get("approx") or 0) for e in (a, b) if e.get("prec", 2) <= 1] or [0])
    if a["place"] != b["place"] and d > 50 + wide: return False
    sc = similarity(a["title"], b["title"])
    # 30 Dec: 'تستهدف حي أم القرى وسط تعز بصاروخ باليستي' then 'إصابة 10 مدنيين… في قصف… حي أم القرى بصاروخ باليستي': the same named neighbourhood hit by the same weapon within hours = one incident
    if (same_kind or {a["type"], b["type"]} == {"drone", "clash"}) and (dt <= 3 or (dt <= 8 and any(re.search(r"ارتفاع\s+(?:عدد|حصيلة)|حصيلة", x["title"]) for x in (a, b)))) and d <= 25 + 1.5 * max(a.get("approx") or 0, b.get("approx") or 0) and not (_nums(a["title"]) and _nums(b["title"]) and not _nums(a["title"]) & _nums(b["title"])):   # 'إصابة 10 مدنيين… جراء القصف الحوثي على حي أم القرى' (worded as shelling) is the same missile
        if _hoods(a["title"]) & _hoods(b["title"]): return True
    # 30 Dec: 'تستهدف حي أم القرى وسط تعز بصاروخ باليستي' (12:51), then 'هجوم إرهابي حوثي بصاروخين باليستيين على مدينة تعز' and 'إصابة أكثر من 40 مدنيا في قصف حوثي بصاروخ باليستي على حي سكني' hours later: the statements and casualty tolls of one ballistic strike on the same city
    if a["type"] == b["type"] == "drone" and dt <= 4 and d <= 5 and all(re.search(r"باليستي", x["title"]) for x in (a, b)) and any(re.search(r"إصابة|اصابة|قتلى|جرحى|ضحايا|حصيلة|شهداء|إرهابي|ارهابي|أعلن|اعلن|تعلن|أدان|ادان|يدين", x["title"]) for x in (a, b)) and not (_nums(a["title"]) and _nums(b["title"]) and not _nums(a["title"]) & _nums(b["title"])) and not (_hoods(a["title"]) and _hoods(b["title"]) and not _hoods(a["title"]) & _hoods(b["title"])): return True
    # 30 Dec: 'سلاح الطيران المسير… استهدف آليات وعناصر للحوثيين في الجبهات الشمالية بمحافظة مأرب' and 'نفذنا في الجبهة الشمالية لمأرب ضربات عبر المسيرات وأعطبنا آليات' an hour later: one drone operation told twice
    # 2 Jan 2027: 'صددنا هجوما… في الجبهة الشرقية لتعز… في حي ثعبات' and 2.5 h later 'صد هجوم شنته مليشيا الحوثي في الجبهة الشرقية لمدينة تعز': one repulsed attack on one front
    if a["type"] == b["type"] == "clash" and dt <= 4 and d <= 15 and _front(a["title"]) and _front(a["title"]) == _front(b["title"]) and all(re.search(r"(?:صد|صددنا|تصد|احباط|إحباط|يحبط|كسر|افشال|إفشال)\S*\s+(?:\S+\s+){0,1}?هجوم", x["title"]) for x in (a, b)): return True
    if {a["type"], b["type"]} <= {"air", "drone"} and dt <= 3 and d <= 60 + 1.5 * max(a.get("approx") or 0, b.get("approx") or 0) and all(re.search(r"(?:ال)?مسير(?:ات|ة)|(?:ال)?طيران\s+(?:ال)?مسير", x["title"]) for x in (a, b)) and _front(a["title"]) == _front(b["title"]) and _front(a["title"]) and all(re.search(r"القوات|الجيش|نفذنا|استهدفنا", x["title"]) for x in (a, b)): return True
    # 1 Jan: 'قصف مليشيا الحوثي جامع عقبة بن نافع… أثناء صلاة الجمعة', 'جرحى في قصف… مسجد عقبة بن نافع في حي الجحملية' and 'أطلقت 3 مقذوفات… باتجاه مسجد عقبة بن نافع': one strike on one named mosque
    if dt <= 6 and {a["type"], b["type"]} <= {"clash", "drone", "air"} and d <= 30 + 1.5 * max(a.get("approx") or 0, b.get("approx") or 0) and _named_site(a["title"]) & _named_site(b["title"]): return True
    if not same_kind: return _same_facility(a, b, dt, d, sc) or (dt <= 3 and (sc >= .65 or _story(a, b))) or (a["place"] == b["place"] and dt <= 1 and sc >= .35)   # owner decision 14 Dec: same place, within the hour, clearly the same story   # one story worded with a different kind (air / clash) by two outlets
    # 'ارتفاع عدد الغارات ... إلى 8' right after '5 غارات' on the same place = the same incident with an updated count
    from dedupe import UPDATE_RX
    if a["place"] == b["place"] and dt <= 3 and (UPDATE_RX.search(a["title"]) or UPDATE_RX.search(b["title"])): return True
    # same number of strikes in the same area within a few hours = one incident reported with different precision (one gives the area, one the mountain)
    STRK = re.compile(r"غارة|غارات|ضربة|ضربات|غارتين|غارتان|ضربتين|ضربتان")
    if (_nums(a["title"]) & _nums(b["title"]) and STRK.search(a["title"]) and STRK.search(b["title"]) and dt <= 4
            and d <= 30 + 1.5 * max(a.get("approx") or 0, b.get("approx") or 0) and sc >= .3): return True
    # the same named facility (coast guard HQ in Tawahi, an airport, a camp...) hit within a few hours, whatever else each outlet adds => one incident
    na_, nb_ = _nums(a["title"]), _nums(b["title"])
    if dt <= 4 and d <= 25 + 1.5 * max(a.get("approx") or 0, b.get("approx") or 0) and sc >= .2 and not (na_ and nb_ and na_ != nb_):
        pa, pb = landmark_phrase(a["title"]), landmark_phrase(b["title"])
        if pa and pb:
            gen = set(norm(w) for w in "مقر قوات قيادة قاعدة معسكر ثكنة مركز محطة قصر سجن كلية بمديرية مديرية في على من الى إلى".split())
            if len({w for w in norm(pa).split() if len(w) >= 3 and w not in gen} & {w for w in norm(pb).split() if len(w) >= 3 and w not in gen}) >= 2: return True
    # the same distinctive target (an ambulance, a hospital, a school…) hit in the same area within the hour = one incident told with different precision
    if dt <= 1 and d <= 25 + 1.5 * max(a.get("approx") or 0, b.get("approx") or 0):
        ta, tb = set(TARGET_RX.findall(a["title"])), set(TARGET_RX.findall(b["title"]))
        if ta & tb and not (na_ and nb_ and na_ != nb_): return True
    # two outlets, the same minute, the same city, the same key word ('المسيرات' entering the Taiz front) = one story, two headlines
    if dt <= .25 and d <= 10 + max(a.get("approx") or 0, b.get("approx") or 0) and not (na_ and nb_ and na_ != nb_):
        kw = lambda t: {w for w in re.findall(r"[ء-ي]{5,}", norm(t.split(":", 1)[-1] if ":" in t[:60] else t)) if w not in GENERIC and w not in KW_NOISE}   # the outlet's attribution ('القوات الحكومية اليمنية:') is not the story
        if kw(a["title"]) & kw(b["title"]): return True
    return sc >= .6 or (a["place"] == b["place"] and dt <= 3 and sc >= .45) or _story(a, b)
KW_NOISE = set(norm(w) for w in "الحكومية الحكومي الحوثيون الحوثيين جماعة وسائل إعلام الإعلام المسلحة اليمنيين محافظة مديرية مصادر مصدر عسكري عسكرية مواجهات اشتباكات معارك".split())
TARGET_RX = re.compile(r"(سيارة إسعاف|سيارات إسعاف|مستشفى|مدرسة|مسجد|سوق|خزان مياه|محطة كهرباء|محطة وقود|مخيم)")
def _geo_rank(e): return (0 if e.get("approx") else 1, e.get("prec", 0))
def merge_incident(keep, drop):
    for sx in drop.get("srcs", []):
        if sx not in keep["srcs"]: keep["srcs"].append(sx)
    if drop["tr"] < keep["tr"]: keep.update(title=drop["title"], src=drop["src"], tr=drop["tr"], url=drop["url"])
    if drop["type"] != keep["type"] and COALITION_STRIKE.search(drop["title"]) and not TALK_FUT.search(drop["title"]) and not COALITION_STRIKE.search(keep["title"]):   # the striker's own account ('التحالف: تعاملنا مع 3 سفن… لميناء رأس عيسى') names the act: it carries the merged event
        keep.update(title=drop["title"], src=drop["src"], tr=drop["tr"], url=drop["url"], type=drop["type"])
    if _geo_rank(drop) > _geo_rank(keep):   # keep the better-located position
        for k2 in ("lat", "lon", "place", "prec", "role", "side"): keep[k2] = drop[k2]
        if drop.get("approx"): keep["approx"] = drop["approx"]
        else: keep.pop("approx", None)
    if drop.get("fl") and not keep.get("fl"): keep["fl"], keep["from"] = drop["fl"], drop.get("from")
    if drop["t"] < keep["t"]: keep["t"] = drop["t"]
def release_merged(merged, ev):
    """Keep a merge only while the event it was merged into is still on the map; a report whose keeper was removed must be free to stand on its own."""
    def root(k):
        seen = 0
        while k in merged and seen < 50: k = merged[k]; seen += 1
        return k
    return {k: v for k, v in merged.items() if root(v) in ev}


def consolidate(ev, merged):
    """merge duplicates in place; remembers which ids were absorbed so they are not re-added on the next run"""
    ids = sorted(ev, key=lambda i: ev[i]["t"]); n = 0
    for i, ka in enumerate(ids):
        if ka not in ev: continue
        for kb in ids[i + 1:]:
            if kb not in ev or ka not in ev: continue
            if same_incident(ev[ka], ev[kb]):
                merge_incident(ev[ka], ev[kb]); merged[kb] = ka; del ev[kb]; n += 1
    return n

def purge_disabled(old, src, allowed):
    """a source switched off in the dashboard leaves nothing behind: events reported only by it disappear; events that other allowed outlets also
    reported stay, but carry the allowed outlet's own headline / link (never text written by the switched-off source)"""
    out = []; dropped = 0; rewritten = 0
    for e in old:
        srcs = [x for x in (e.get("srcs") or [e.get("src")]) if x in allowed]
        if not srcs: dropped += 1; continue
        if e.get("src") not in allowed:
            tt = datetime.fromisoformat(e["t"].replace("Z", "+00:00")); best = None
            for it in src:
                if it.get("s") not in srcs: continue
                try: ti = datetime.fromisoformat(it["t"].replace("Z", "+00:00"))
                except Exception: continue
                if abs((ti - tt).total_seconds()) > 6 * 3600: continue
                sc = similarity(e["title"], it["h"])
                if sc >= .3 and (best is None or sc > best[0]): best = (sc, it)
            if not best: dropped += 1; continue
            it = best[1]; e.update(title=it["h"][:2000], src=it["s"], url=it["url"], tr=it.get("tr", e.get("tr", 2))); rewritten += 1
        e["srcs"] = srcs; out.append(e)
    if dropped or rewritten: print("sources switched off: removed %d events, re-based %d on allowed outlets" % (dropped, rewritten))
    return out

SKIPPED = []   # military-looking reports that were dropped, with the reason (diagnosis only)

FIXES = []
def main():
    now = datetime.now(timezone.utc)
    src = []
    for f in ("news.json", "breaking.json"):
        try: src += [x for x in json.load(open(f, encoding="utf-8")).get("items", []) if not x.get("st")]
        except Exception as e: print("no", f, e)
    try: old = json.load(open(OUT, encoding="utf-8")).get("items", [])
    except Exception: old = []
    try: merged = json.load(open(OUT, encoding="utf-8")).get("merged", {})
    except Exception: merged = {}
    purged = False
    old = [e for e in old if e.get("tr") != 5 and not BAN.search(e.get("title", ""))]  # purge any previously-ingested Houthi/hostile items
    try:
        from fetch_ticker import channels as _channels
        allowed = {c["name"] for c in _channels()}
        try: allowed |= {x.get("s") for x in json.load(open("news.json", encoding="utf-8")).get("items", []) if x.get("s")}
        except Exception: pass
        if allowed:
            sig0 = [(e["id"], tuple(e.get("srcs") or []), e.get("src")) for e in old]
            old = purge_disabled(old, src, allowed)
            purged = sig0 != [(e["id"], tuple(e.get("srcs") or []), e.get("src")) for e in old]
    except Exception as ex: print("purge skipped:", ex)
    for e in old: e["title"] = TASH.sub("", e.get("title", ""))
    old0 = [e["id"] for e in old]
    FIXES.clear()
    FIXES.extend({"id": e["id"], "what": "removed", "why": "no longer an incident under the current rules", "place": e.get("place"), "src": e.get("src")} for e in old if not kind(e["title"]))
    old = [e for e in old if kind(e["title"])]
    fixed = 0
    for e in old:   # continuous verification: every run re-checks every stored event against the current rules and the map
        if e.get("rv") == "fix": continue   # the second reader (review_core) already put it on its checked place / kind
        k = kind(e["title"]); p, fl, frm = resolve(re.sub(r"\s+", " ", e["title"]), k) if k else (None, None, None)
        if not p:
            if e.get("gv") != GV:   # the current rules can no longer place it (e.g. a common word was read as a village): it leaves the map
                FIXES.append({"id": e["id"], "what": "removed", "why": "no reliable place under the current rules", "place": e.get("place"), "src": e.get("src")}); e["_drop"] = 1
            continue
        if fl: e["fl"], e["from"] = fl, frm
        else: e.pop("fl", None); e.pop("from", None)
        if e.get("type") != k: FIXES.append({"id": e["id"], "what": "icon", "before": e.get("type"), "after": k, "place": e.get("place"), "src": e.get("src")}); e["type"] = k   # reclassified (e.g. a new icon kind): the stored event follows, so it is never kept next to its re-ingested twin
        n, la, lo, lv, role, side, govs = p
        wrong = e["place"] != n or e.get("gv") != GV or not near_govs(e["lat"], e["lon"], [g for g in govs if g in _GOV]) or (side and side_at(e["lon"], e["lat"]) != side)
        if wrong:
            nl, ng = finalize(e["id"], p)
            if (nl, ng) != (e["lat"], e["lon"]) or e["place"] != n:
                fixed += 1
                if e["place"] != n or abs(nl - e["lat"]) + abs(ng - e["lon"]) > .01: FIXES.append({"id": e["id"], "what": "location", "before": [e["place"], e["lat"], e["lon"]], "after": [n, nl, ng], "place": n, "src": e.get("src")})
            e.update(place=n, lat=nl, lon=ng, prec=lv, role=role, side=side, gv=GV)
        gl = [g for g in govs if g in _GOV]
        if not e.get("gov") and len(gl) == 1 and not gov_of(e["lat"], e["lon"]): e["gov"] = gl[0]   # a coastal point outside the boundary file keeps the governorate its text names
        ax = uncertainty(e["title"], p)
        if ax: e["approx"] = ax
        else: e.pop("approx", None)
    for e in old:   # Saudi territory guard: an event never stays on a point inside the Kingdom
        if not e.get("_drop") and in_ksa(e["lat"], e["lon"]):
            FIXES.append({"id": e["id"], "what": "removed", "why": "point inside Saudi territory", "place": e.get("place"), "src": e.get("src")}); e["_drop"] = 1
    old = [e for e in old if not e.get("_drop")]
    if fixed: print("re-verified, corrected", fixed)
    if FIXES:
        try:
            import findings; findings.log_fix(FIXES)
        except Exception as ex: print("fix log failed:", ex)
    cand = []; SKIPPED.clear()
    for it in src:
        h = re.sub(r"\s+", " ", TASH.sub("", it.get("h", ""))).strip()   # «تَعِز» is تعز
        if not h or not KEY.search(h + " ") or BAN.search(h): continue
        k = kind(h); p, fl, frm = resolve(h, k) if k else (None, None, None)
        why = "no_kind" if not k else "no_place" if not p else "weak_place" if (p[3] == 0 and k not in ("sea", "drone", "air")) else "low_tier" if (it.get("tr", 9) == 5 and k != "air") else None
        if k: queue_names(h, why, p)
        if why:
            if re.search(r"غار[ةا]|قصف|استهداف|صاروخ|مسير|هجوم|انفجار|اشتباك", h): SKIPPED.append({"t": it.get("t"), "why": why, "kind": k, "h": h[:110]})
            continue
        cand.append({"t": it["t"], "k": k, "p": p, "fl": fl, "from": frm, "h": h, "s": it.get("s", ""), "tr": it.get("tr", 9), "url": it.get("url", "")})
    cand.sort(key=lambda c: (c["t"], -c["tr"]))
    ev = {e["id"]: e for e in old if now - datetime.fromisoformat(e["t"].replace("Z", "+00:00")) < timedelta(hours=KEEP_H)}
    merged = release_merged(merged, ev)   # 27 Dec: 'سقوط صاروخ باليستي… في سوق مفرق شرعب' was merged into '41 صاروخا… في 24 ساعة'; when the tally left the map the incident stayed blocked by `merged`
    words = lambda s: set(w for w in re.findall(r"\w{3,}", s))
    for c in cand:
        t = datetime.fromisoformat(c["t"].replace("Z", "+00:00"))
        if now - t > timedelta(hours=KEEP_H): continue
        n, la, lo, lv = c["p"][:4]; role, fside = c["p"][4:6]
        hit = None
        for e in ev.values():
            if e["type"] != c["k"] or e["place"] != n: continue
            if numbers_conflict(e["title"], c["h"]) or (c["k"] == "drone" and weapons_differ(e["title"], c["h"])): continue   # '2 صاروخين' then '4 صواريخ': a second wave, not the same report
            dt = abs((datetime.fromisoformat(e["t"].replace("Z", "+00:00")) - t).total_seconds()) / 3600
            if dt > 6: continue
            a, b = words(e["title"]), words(c["h"])
            if dt <= 1 or len(a & b) / max(1, min(len(a), len(b))) > .35: hit = e; break   # 17 Dec: an ambulance hit on the Sabr road 2.5 h after 'positions taken on Sabr' was swallowed by it; later same-place reports must share wording (consolidate() still merges true duplicates)
        if hit:
            if c["s"] not in hit["srcs"]: hit["srcs"].append(c["s"])
            if c["tr"] < hit["tr"]: hit.update(title=c["h"][:2000], src=c["s"], tr=c["tr"], url=c["url"])
            continue
        eid = event_id(c, n, ev)
        if eid is None or (eid in merged and c["k"] != "boom"): continue   # a boom is never kept out by an old merge (absorb_booms re-decides every run)
        nl, ng = finalize(eid, c["p"])
        ev[eid] = {"id": eid, "t": c["t"], "type": c["k"], "lat": nl, "lon": ng, "place": n,
                   "prec": lv, "role": role, "side": fside, "gv": GV, "title": c["h"][:2000], "src": c["s"], "tr": c["tr"], "srcs": [c["s"]], "url": c["url"],
                   "gov": (c["p"][6][0] if len(c["p"][6] or []) == 1 else "")}   # the governorate the text names: kept when the point sits on the coast outside the boundary file (Ras Isa port, 17 Dec)
        if c.get("fl"): ev[eid]["fl"], ev[eid]["from"] = c["fl"], c["from"]
        ax = uncertainty(c["h"], c["p"])
        if ax: ev[eid]["approx"] = ax
    for e in ev.values():   # governorate of every event (the daily brief groups by it)
        try: e["gov"] = gov_of(e["lat"], e["lon"]) or e.get("gov") or next((g for g in sorted(_GOV) if near_govs(e["lat"], e["lon"], [g], .1)), "")   # a port point just off the coast line (Ras Isa) takes the governorate it touches
        except Exception: e.setdefault("gov", "")
    for k in [k for k, e in ev.items() if in_ksa(e["lat"], e["lon"])]:   # never a point inside the Kingdom
        print("dropped (inside Saudi territory):", ev[k].get("place")); del ev[k]
    nm = consolidate(ev, merged)
    if nm: print("merged duplicate reports of the same incident:", nm)
    nb = absorb_booms(ev, merged, km_between)
    if nb: print("explosions heard, now explained by a cause report:", nb)
    merged = {k: v for k, v in list(merged.items())[-400:]}
    items = sorted(ev.values(), key=lambda e: e["t"], reverse=True)[:120]
    try:
        import review_core; review = review_core.apply(items)
    except Exception as ex: print("review apply skipped:", ex); review = {"on": False}
    import icon_check; icon_check.apply(items)   # the icon must be proven by the text, every event, every run (each second)
    try: prev = json.load(open(OUT, encoding="utf-8"))
    except Exception: prev = {}
    sig = lambda L: [(e.get("id"), e.get("rv"), e.get("lat"), e.get("lon"), e.get("type"), e.get("place"), e.get("gov")) for e in L]   # a governorate filled in (Ras Isa) is a change worth saving
    rv_same = sig(prev.get("items") or []) == sig(items) and (prev.get("review") or {"on": False}) == review
    if rv_same and not fixed and not purged and old0 == [e["id"] for e in items] and all(len(a["srcs"]) == len(b["srcs"]) for a, b in zip(old, items)):
        print("no change", len(items)); return
    json.dump({"updated": now.strftime("%Y-%m-%dT%H:%M:%SZ"), "keep_h": KEEP_H, "audit": {"geocoder": GV, "checked": len(items), "corrected_last_run": fixed, "skipped": SKIPPED[-40:]}, "merged": merged, "review": review, "items": items},
              open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    from collections import Counter
    print("saved", len(items), dict(Counter(e["type"] for e in items)))

if __name__ == "__main__":
    main()
