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

LABEL = {"air": "غارة جوية", "drn": "هجوم بمسيّرة", "mis": "إطلاق صواريخ أو سقوط شظايا", "shl": "قصف مدفعي", "gun": "إطلاق نار", "hit": "قصف لم يُذكر سلاحه",
         "raid": "اقتحام أو اعتقال أو اعتداء قوات", "clash": "اشتباكات", "atk": "طعن أو دهس أو عبوة", "settler": "اعتداء مستوطنين", "demol": "هدم أو نسف أو تجريف",
         "cas": "قتلى أو مصابون (السلاح غير مذكور)", "int": "اعتراض / دفاع جوي", "siren": "صفارات إنذار أو إنذار مبكر", "evac": "إنذار إخلاء", "fire": "حريق",
         "hum": "مساعدات وإغاثة", "disp": "نزوح", "xing": "فتح معبر أو إغلاقه", "boom": "دوي انفجارات — السبب غير معروف"}
TALK = R(r"يدين|تدين|ادانه|ندد|يهدد|تهدد|يحذر|تحذر|يتوعد|مباحثات|مفاوضات|محادثات|يلتقي|اجتماع|مؤتمر|تحليل|خبير|محلل|ذكري|عقوبات|يطالب|تطالب|يدعو|تدعو|يرحب|ترحب|"
         r"زياره|يستقبل|بحث|استراتيجيه|خطه|الكنيست|انتخابات|استطلاع|محكمه|قانون|تصويت|الحكومه الاسرائيليه تقرر|سنضع|سيستمر|نعمل علي|الاوضاع|منظمات|منظمه|اليونيسف|يونيسف|مسؤولون من|لم يؤد|تقرير")
LIVE = R(r"غاره|غارات|قصف|انفجار|اشتباك|اقتحم|اقتحام|توغل|مسير|اعتراض|صاروخ|شهيد|شهداء|استشهاد|قتلي|مقتل|اصابه|اصابات|اعتقال|هدم|اطلاق نار|استهدف")
TALLY = re.compile(r"(?<!\d)(\d{2,4})\s*(?:غارة|غارات|ضربة|عملية|عمليات|هجوم|هجمات|اقتحام|اقتحامات)")
_W = r"(?:\S+\s+)"
# 2 Jan 2027 (owner: «كل حدث أيقونته والحدث»): a kind is what the text SAYS happened, never what one of its words reminds of. Sirens are not an interception,
# gunfire is not artillery, «قصف» without a weapon is not artillery, a strike on tents is not aid. First match wins.
RULES = [
    ("int", R(r"شظايا\s+" + _W + r"{0,2}?(?:اعتراضي\S*|الاعتراض|اعتراض)|(?:القبه الحديديه|الدفاع الجوي|الدفاعات الجويه|منظومه حيتس|مقلاع داوود)\s+" + _W + r"{0,4}?(?:تعترض|اعتراض|تتصدي|اعترضت)|اعتراض(?:ات)?\s+" + _W + r"{0,3}?(?:ال|لل|ل)?(?:صاروخ|صواريخ|مسير|قذيف|هدف|اهداف)|صواريخ\s+(?:ال)?اعتراض|(?<!\w)(?:تعترض|اعترضت|اعترضنا)(?!\w)")),
    ("evac", R(r"(?:انذار\w*|اوامر|امر|امرا)\s+" + _W + r"{0,3}?(?:بال|بـ|ب)?اخلاء|(?:ينذر|انذر|يطالب|طالب|يامر|امر|يدعو)\s+" + _W + r"{0,5}?(?:بال|بـ|ب|الي )?اخلاء")),
    ("mis", R(r"(?:سقوط|سقط|سقطت|اصابه مباشره)\s+" + _W + r"{0,3}?(?:صاروخ|صواريخ|شظايا)")),
    ("siren", R(r"(?:صفار\w{0,2}|صافر\w{0,2})\s+(?:ال)?انذار|(?:دوي|دوت|تدوي)\s+(?:ال)?(?:صفار|صافر)|(?:ال)?انذار\s+(?:ال)?مبكر|انذار(?:ات)?\s+(?:من|ب)\s*" + _W + r"{0,2}?(?:صاروخ|صواريخ|مسير)")),
    ("drn", R(r"(?<!\w)(?:ال|ب|بال)?(?:مسيره|مسيرات|مسيرتين)(?!\w)|كواد كابتر|كوادكابتر|درون")),
    ("air", R(r"(?<!\w)(?:و|ب|بال|ال|ل)?(?:غاره|غارات|غارتين|غارتان)(?!\w)|(?:الطيران|طيران)\s+(?:الحربي|الاسرائيلي|الاحتلال)|سلاح الجو|قصف(?:ا)?\s+جوي|ضربه جويه|ضربات جويه|طائرات حربيه|مقاتلات|مقاتله حربيه|(?:قصف|قصفت|استهداف|استهدفت|تقصف)\s+" + _W + r"{0,2}?(?:ال)?طائرات|طائرات\s+(?:الاحتلال|اسرائيليه|الاسرائيليه)\s+(?:تقصف|قصفت|تستهدف|استهدفت)|مروحي\w+\s+" + _W + r"{0,2}?(?:تقصف|تستهدف|تطلق)")),
    ("settler", R(r"(?:من قبل|علي يد|بايدي|برصاص|بنيران)\s+" + _W + r"{0,2}?(?:ال)?مستوطن|مستوطن\w*\s+" + _W + r"{0,3}?(?:يهاجم|يهاجمون|هاجم|هاجموا|اعتداء|اعتداءات|يعتدون|اعتدوا|يحرقون|احرقوا|احرق|اقتحموا|اقتحم|يقتحمون|يطلقون|يضرمون|اضرموا|يقطعون|يرشقون|يسرقون)|(?:اعتداء\w*|هجوم|هجمات)\s+" + _W + r"{0,2}?(?:ال)?مستوطن")),
    ("demol", R(r"هدم\s+" + _W + r"{0,3}?(?:منزل|منازل|منشا|مبني|مباني|بنايه)|(?:تنسف|ينسف|نسفت|نسف|عمليات نسف)\s+" + _W + r"{0,2}?(?:مبان|مباني|منازل|منزل|بنايات|مربعات|بنايه)|(?:تجرف|يجرف|جرفت|تجريف)\s+" + _W + r"{0,2}?(?:اراض|اراضي|ارض|اشجار|شوارع)|"
                r"اخطار\w*\s+" + _W + r"{0,4}?(?:بالهدم|بهدم|هدم|بوقف العمل|بوقف البناء)|(?:تهدم|يهدم|هدمت)\s+" + _W + r"{0,2}?(?:منزل|منازل|منشا\w*|مبني|مباني|غرف|بنايه)|عمليات نسف|عمليه نسف")),
    ("shl", R(r"قصف(?:ا)?\s+(?:" + _W + r")?مدفعي|(?<!\w)(?:ال|ب|بال)?مدفعيه(?!\w)|قذائف(?!\s+صاروخيه)|قذيفه|هاون|(?:دبابات|دبابه)\s+" + _W + r"{0,3}?(?:تقصف|قصفت|تطلق|تستهدف)")),
    ("mis", R(r"(?:اطلاق|اطلقت|تطلق|دفعه|دفعات|رشقه|موجه)\s+" + _W + r"{0,3}?(?:صاروخ\w*|صواريخ|رشقه)|رشقه صاروخيه|قذائف صاروخيه|(?<!\w)(?:ال|ب|بال)?(?:صاروخ|صواريخ)(?!\w)")),
    ("atk", R(r"(?:عمليه|محاوله|هجوم)\s+" + _W + r"{0,2}?(?:طعن|دهس)|(?<!\w)(?:طعن|دهس)(?!\w)|(?:تفجير|انفجار)\s+" + _W + r"{0,2}?عبوه|عبوه ناسفه|عبوات ناسفه|(?<!\w)كمين(?!\w)|عمليه اطلاق نار")),
    ("gun", R(r"اطلاق\s+(?:ال)?(?:نار|رصاص)|(?:اطلق|اطلقت|تطلق|يطلق|يطلقون)\s+" + _W + r"{0,3}?(?:النار|نار|الرصاص|رصاص|نيران\w*)|(?<!\w)(?:ب|ال|بال)?(?:رصاص|رصاصه|نيران)(?!\w)|قناص")),
    ("hit", R(r"(?<!\w)(?:و|ب|ال|بال|ل|لل)?قصف(?:ا|ها|ه)?(?!\w)|قصفت|يقصف|تقصف|(?<!\w)(?:استهداف|استهدف|استهدفت|يستهدف|تستهدف|مجزره|ضربه اسرائيليه)(?!\w)")),
    ("clash", R(r"(?<!\w)(?:ال|ب|و)?(?:اشتباك|اشتباكات|معارك)(?!\w)|(?:اندلاع|تجدد)\s+(?:ال)?مواجهات|مواجهات\s+" + _W + r"{0,2}?(?:مع|بين|عنيفه)")),
    ("raid", R(r"اقتحام|اقتحم|تقتحم|يقتحم|توغل|تتوغل|(?:تتقدم|تقدم|يتقدم)\s+" + _W + r"{0,3}?(?:اليات|دبابات)|(?:اليات|دبابات)\s+" + _W + r"{0,3}?(?:تتقدم|تقدم|تتوغل)|(?<!\w)(?:اعتقال|اعتقالات|تعتقل|يعتقل|اعتقلت|اعتقل)(?!\w)|مداهمه|مداهمات|(?<!\w)(?:دهمت|داهمت|تداهم|يداهم|تدهم)(?!\w)|عمليه عسكريه|"
               r"تسلل\w*\s+" + _W + r"{0,2}?(?:قوه|وحده)|قوه (?:خاصه|اسرائيليه خاصه)\s+" + _W + r"{0,2}?تسلل|(?:الاعتداء|اعتداء|تعتدي|يعتدي|اعتدت|اعتدي)\s+" + _W + r"{0,4}?(?:بالضرب|قوات الاحتلال|جنود الاحتلال|الاحتلال|طاقم|طواقم)|بالضرب علي يد|اخطار\w*")),
    ("fire", R(r"(?:اندلاع|نشوب|اشتعال|اخماد)\s+" + _W + r"{0,2}?(?:حريق|حرائق|نيران|النيران)|(?<!\w)حريق\s+(?:ضخم|كبير|هائل|في)")),
    ("boom", R(r"(?<!\w)(?:انفجار|انفجارات)\s+(?:ضخم\w*|عنيف\w*|قوي\w*|متتالي\w*|كبير\w*|في|يهز|تهز)")),   # explosions, cause not stated
    # aid is aid: lorries, a distribution, a crossing opened or shut, people displaced, tents flooded. The bare words «نازحين», «المساعدات», «معبر» prove nothing.
    ("xing", R(r"(?:فتح|اغلاق|اعاده فتح|يغلق|يفتح|اغلقت|فتحت|تغلق|اغلق)\s+" + _W + r"{0,2}?(?:ال)?(?:معبر|معابر)")),
    ("disp", R(r"(?<!\w)(?:ال)?نزوح(?!\w)|(?<!\w)(?:ينزح|ينزحون|نزحت|نزح)(?!\w)")),
    ("hum", R(r"(?:دخول|ادخال|وصول|عبور|توزيع|منع|ادخلت|دخلت|وصلت|عبرت|انزال)\s+" + _W + r"{0,4}?(?:ال)?مساعدات|(?:شاحنات|شاحنه|قافله|قوافل)\s+" + _W + r"{0,2}?(?:ال)?(?:مساعدات|وقود|ادويه|اغاث\w*)|(?:غرق|تطاير|انهيار)\s+" + _W + r"{0,3}?(?:خيام|خيمه)|(?:وفاه|وفيات|استشهاد)\s+" + _W + r"{0,5}?(?:البرد|سوء التغذيه|الجوع|المجاعه)")),
    ("cas", R(r"(?<!\w)(?:و)?(?:اصابه|اصابات|مصاب|مصابان|مصابون|مصابين|المصاب|جرحي|جريح|مقتل|قتيل|قتيلان|قتلي|شهيد|شهيدان|شهداء|استشهاد|ارتقاء)(?!\w)|في حاله خطيره")),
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
LIVE = R(LIVE.pattern + r"|نسف|تنسف|ينسف|تجرف|تجريف|تعتقل|يعتقل|اعتقلت|دهمت|داهمت|تداهم|تسلل|اعتداء|تعتدي|بالضرب|اخطار|صفار|صافر|انذار|حريق|جروح|رصاص|نيران|مساعدات")
# 2 Jan 2027: words of an incident inside something that is not one: old footage, a count over days, a service's statement, people sheltering, an all-clear, a death from an earlier wound
FOOTAGE = R(r"(?:مشاهد|لقطات|صور|فيديو|مقطع)\s+(?:\S+\s+){0,7}?(?:توثق|يوثق|تظهر|يظهر|اثار)")
STATEMENT = R(r"(?<!\w)(?:سجلنا|وثقنا|فقدنا|نؤكد|ننعي|ننعي زميلنا|نحذر|نناشد|ندعو|نطالب|اشتدت|نواصل|ننتظر|نفذنا|لم نتلق)(?!\w)|(?:خلال|في)\s+(?:اقل من|اخر|ال)\s*(?:24|48|72)\s*ساعه|(?:مئات|الاف|عشرات)\s+(?:ال)?(?:اعتقالات|غارات|هجمات)|(?<!\w)(?:ال)?تقديرات(?!\w)|منذ\s+\d|منذ\s+(?:بدء|بدايه|اندلاع)\s+(?:ال)?(?:حرب|عدوان)|حصيله|اجمالي\s+(?:ال)?(?:ضحايا|شهداء)\s+(?:منذ|يرتفع)")
ALLCLEAR = R(r"(?:انتهاء|زوال|رفع|الغاء)\s+(?:\S+\s+)?(?:ال)?(?:انذار|خطر)")
SHELTER = R(r"(?:لجا|لجوء|توجه\w*|يتوجه\w*|هرع\w*)\s+(?:\S+\s+){0,6}?(?:ملاجئ|الملاجئ|للملاجئ|محطات)")
WOUND = R(r"متاثر\w*\s+(?:ب)?(?:\S+\s+)?(?:اصاب|جراح|جروح)")
ROUTINE = R(r"(?:السبت|الاحد|الاثنين|الثلاثاء|الاربعاء|الخميس|الجمعه|الاسبوع|الشهر|العام)\s+الماضي|قبل\s+(?:ايام|اسابيع|اسبوع|اشهر|شهر)|كانت\s+(?:تنطلق|تقصف|تستهدف)|حادث\s+(?:سير|مروري|طرق)|سيظل مغلق|يظل مغلق")
def not_incident(t):
    return next((n for n, rx in (("footage", FOOTAGE), ("statement", STATEMENT), ("allclear", ALLCLEAR), ("shelter", SHELTER), ("wound", WOUND), ("routine", ROUTINE)) if rx.search(t)), None)
def kind(text):
    t = CEASE.sub(" ", norm(text))
    if LEAD_TALK.search(_lead(t)): return None
    if not_incident(t): return None
    if OTHER.search(t) and not (place(text) or siren_places(text)): return None   # another arena, no place here: that room's event
    if any(int(n) >= 20 for n in TALLY.findall(text or "")): return None
    if RECAP.search(t) or RECAP_LEAD.search(t) or TEASER.search(t): return None   # 1 Jan: «مصادر في مستشفيات غزة: 17 شهيدا… منذ فجر اليوم», «استهل قطاع غزة العام الجديد بموجة غارات…»: a running toll / day's recap, the strikes themselves are on the map
    if SOLIDARITY.search(t) or SYRIA.search(t): return None
    if ON_OTHER.search(t): return None   # 1 Jan: «الولايات المتحدة وإسرائيل تستأنفان ضرباتهما على إيران… تل أبيب»: strikes on another room's country   # 1 Jan: «مسيرة في مدينة اسطنبول التركية تضامنا مع… غزة» (a march, not a drone); «إعلام سوري: القوات الإسرائيلية تتوغل… بريف القنيطرة» (Syria)
    if FACTION_TALK.search(t): return None
    if re.search(r"(?:تحذير|تحذيرات|انذار مبكر)\s+من\s+(?:هجوم|هجمات|اطلاق|رشقه|رشقات)\s+(?:\S+\s+){0,1}?(?:صاروخي|صاروخيه|صواريخ|الصواريخ)", t) and not re.search(r"صفار|دوي|سقوط|اعتراض|انفجار|اصاب", t): return None   # 2 Jan 2027: «الجبهة الداخلية: تحذير من هجوم صاروخي إيراني ثان خلال دقائق يستهدف منطقة تل أبيب»: a warning of fire to come, nothing hit yet (sirens, impacts and interceptions are their own reports)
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
    if p["ar"] == "القدس الشرقية": _add("شرقي القدس", p); _add("شرق القدس", p)
for pr in _P["provinces"]:
  if pr["ar"] != "الوسط": _add(pr["ar"], {"ar": pr["ar"], "k": "province", "acc": 4, "r": pr.get("r"), "lat": pr.get("lat"), "lon": pr.get("lon")})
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
    if any("غلاف" in k for _, k, _ in hits): hits = [h for h in hits if norm(h[1]) != norm("قطاع غزة")]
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
    for wide in ("province", "region"):   # a named town beats the wide area it is told with
        if any(p.get("k") != wide for _, p in pts): pts = [(k, p) for k, p in pts if p.get("k") != wide]
    if len(pts) > 1 and all(p.get("k") == "region" for _, p in pts): pts = [min(pts, key=lambda x: x[1].get("r") or 99)]   # the more exact area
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

MANY = {"boom", "int", "mis", "air", "drn", "shl", "gun", "hit", "raid", "demol", "settler"}   # a report of these may list several towns, each one an incident of its own (scripts/multiplace.py)
_DIR = {"وسط": "وسط اسرائيل", "شمال": "شمال اسرائيل", "جنوب": "جنوب اسرائيل"}
def _regions(t):
    """«جنوب إسرائيل ووسطها», «بوسط وشمال وجنوب إسرائيل»: each part said in full"""
    t = re.sub(r"(?<!\w)(ب?)(وسط|شمال|جنوب)ي?((?:\s+و(?:وسط|شمال|جنوب)ي?)+)\s+اسرائيل", lambda m: " و".join([_DIR[m[2]]] + [_DIR[x] for x in re.findall(r"و(وسط|شمال|جنوب)", m[3])]), t)
    t = re.sub(r"(?:ال)?مناطق\s+ال(وسطي|شماليه|جنوبيه)\s+(?:من\s+|في\s+)?اسرائيل", lambda m: _DIR[{"وسطي": "وسط", "شماليه": "شمال", "جنوبيه": "جنوب"}[m[1]]], t)
    t = re.sub(r"(?<!\w)(وسط|شمال|جنوب)ي\s+اسرائيل", lambda m: _DIR[m[1]], t)
    return re.sub(r"(?<!\w)و(وسط|شمال|جنوب)ها(?!\w)", lambda m: "و" + _DIR[m[1]], t) if "اسرائيل" in t else t
def siren_places(text):
    """an alert is given for every place it names (2 Jan 2027: «القدس وتل أبيب والنقب» stood on Jerusalem alone)"""
    t = _regions(norm(text)); m = multiplace.SPEAKER.match(t); t = t[m.end():] if m else t
    out, last = [], 0
    for x in multiplace._scan(t, sys.modules[__name__]):
        if last and not x[2] and x[3].get("k") == "region" and not t[last:x[0]].strip(): last = x[1]; continue   # «ناحل عوز بغلاف غزة»: the area only says where the town is
        last = x[1]
        if re.search(r"(?:^|\s)من\s*$", t[:x[0]]): continue   # «إطلاق صواريخ من …» is where they came from
        if not any(abs(x[3]["lat"] - q["lat"]) < .02 and abs(x[3]["lon"] - q["lon"]) < .02 for q in out): out.append(x[3])
    return out[:8]
def places(text, k=None):
    if k == "siren": return siren_places(text) or ([place(text)] if place(text) else [])
    p = place(text)
    return [p] if p else multiplace.listed(_regions(norm(text)), sys.modules[__name__]) if k in MANY else []

def event(text):
    k = kind(text)
    if not k: return None
    L = places(text, k); p = L[0] if L else None
    return {"kind": k, "label": LABEL[k], "actors": actors(text),
            "places": [{"ar": q["ar"], "lat": q["lat"], "lon": q["lon"], "acc": q.get("acc", 3), "r": q.get("r")} for q in L],
            "place": ({"ar": p["ar"], "lat": p["lat"], "lon": p["lon"], "acc": p.get("acc", 3), "r": p.get("r")} if p else None)}
