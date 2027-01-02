"""The icon says what the news says (owner, 2 Jan 2027: «اقرأ الخبر وحلله مع الشعار»).
«الاحتلال استهدف عائلة كاملة… وخيام نازحين» stood on the map under the AID icon because one word matched; sirens stood under «اعتراض», gunfire under «قصف مدفعي».
Every event of every room passes here on every run of its event feed (each second), BEFORE it is written: its kind must be proven by the text itself, and must not be
contradicted by it. When it is not, the icon is corrected on the spot to what the text does prove («ic»), or to the neutral mark when it proves nothing; the event is never withheld, and the audit reports both to the dashboard.
Pure functions, no network."""
import re
_N = str.maketrans({"أ": "ا", "إ": "ا", "آ": "ا", "ى": "ي", "ة": "ه"})
def norm(x): return re.sub(r"[ً-ٰٟـ]", "", x or "").translate(_N)
R = lambda p: re.compile(norm(p))
HURT = r"استهدف|استهداف|قصف|(?<!\w)(?:ال|ب)?غار(?:ه|ات|تين)(?!\w)|رصاص|نيران|مجزره|شهيد|شهداء|قتلت|قتيل|قتلي"
# kind: (one of these words must be there, none of these may be there)
NEED = {
 "int": (r"اعتر[ا]?ض|اسقاط|اسقط|تسقط|تصد|دفاع|مضادات|تدمير|دمر", None),
 "siren": (r"صفار|صافر|انذار", r"(?:انتهاء|زوال|الغاء)\s+(?:\S+\s+)?(?:ال)?انذار"),
 "evac": (r"اخلاء|مغادره|نزوح", None),
 "hum": (r"مساعد|اغاث|معبر|معابر|شاحن|قافل|قوافل|وقود|غذا|دواء|ادويه|خيام|خيمه|مجاعه|الجوع|سوء التغذيه|البرد|كوليرا|نزوح|نازح|فرار|اجلاء|مياه|كهرباء|مستشفي|صحي|اسري|محتجز|مدني", HURT),
 "disp": (r"نزوح|نازح|فرار|ينزح|نزح", HURT),
 "xing": (r"معبر|معابر", HURT),
 "air": (r"غار|طير|طائر|جوي|مقاتل|مروحي", None),
 "drn": (r"مسير|درون|كواد|انتحاري", None),
 "drone": (r"مسير|درون|صاروخ|صواريخ|باليست|مقذوف|منص|دفاع", None),
 "mis": (r"صاروخ|صواريخ|شظايا|باليست|رشق", None),
 "shl": (r"مدفع|قذائف|قذيف|هاون|راجم|دباب|مقذوف", None),
 "gun": (r"رصاص|نيران|(?:ال)?نار(?!\w)|قنا?ص", None),
 "hit": (r"قصف|استهد|مجزر|ضرب|مقذوف|تستهدف|يستهدف|هجوم", None),
 "raid": (r"قتح|توغل|تقدم|عتقل|عتقال|داهم|دهم|مداهم|تسلل|عتد|عسكريه|خطار|ضرب", None),
 "settler": (r"مستوطن", None),
 "demol": (r"هدم|نسف|جرف|جراف|تجريف|خطار", None),
 "atk": (r"طعن|دهس|عبوه|عبوات|كمين|اطلاق نار", None),
 "fire": (r"حريق|حرائق|نيران|اشتعال|يحترق|دخان|حادث|تسرب|انفجار", None),
 "boom": (r"انفجار|دوي|اصوات|سماع|سمع", None),
 "blast": (r"انفجار|دوي|دخان|تفجير|نسف|عبوه|لغم|الغام|هز", None),
 "strike": (r"غار|قصف|ضرب|استهد|صاروخ|صواريخ|هجوم|هجمات|اعتداء|مسير|طائر|تدمير|دمر|موجه|يستهدف|تستهدف", None),
 "intercept": (r"اعتر|اسقاط|اسقط|تسقط|تصد|دفاع|مضادات|تدمير|دمر|سيطر", None),
 "cas": (r"اصاب|مصاب|جريح|جرحي|مقتل|قتل|قتيل|شهيد|شهداء|استشهاد|ارتقاء|خطيره|اغتيال|مجزر|اعدام|استهداف|قصف|مدني|اغتصاب", None),
 "protest": (r"احتجاج|تظاهر|مظاهر|مسيره|مسيرات|اضراب|وقفه|متظاهر|محتج|شغب", None),
 "outage": (r"انقطاع|انقطع|قطع|كهرباء|انترنت|مياه|اتصالات|غاز|وقود|توقف", None),
 "naval": (r"سفين|سفن|ناقل|بحر|زورق|زوارق|مضيق|ميناء|موان|مدمر|فرقاط|ملاح|هرمز|حاويات", None),
 "seize": (r"سفين|سفن|ناقل|احتج|صعود|سيطر", None),
}
NEED = {k: (R(a), R(b) if b else None) for k, (a, b) in NEED.items()}
def why(kind, text):
    """None when the text proves the kind, else a short Arabic reason"""
    n = NEED.get(kind)
    if not n: return None
    t = norm(text)
    if not n[0].search(t): return "لا كلمة في الخبر تثبت هذا النوع"
    if n[1] and n[1].search(t): return "في الخبر ما يناقض هذا النوع"
    return None
# the direct correction (owner, 2 Jan 2027: «أريد التصحيح مباشرة»): when the text does not prove the kind, the kind it does prove is read from it here. First match wins: what was DONE before its victims.
FIX = [(k, R(rx)) for k, rx in [
 ("int", r"اعتراض|(?<!\w)(?:اسقاط|اسقطت)\s+(?:\S+\s+){0,2}?(?:مسير|صاروخ|صواريخ|طائر)|تصد\S*\s+(?:\S+\s+){0,3}?(?:مسير|صاروخ|صواريخ)"),
 ("siren", r"صفارات|صافرات|انذار مبكر"),
 ("settler", r"مستوطن\S*\s+(?:\S+\s+){0,2}?(?:يهاجم|هاجم|يعتد|اعتد|يحرق|احرق|يقتحم|اقتحم)|(?:هجوم|اعتداء)\s+(?:ل)?(?:ال)?مستوطن"),
 ("evac", r"(?:انذار|اوامر|امر|تحذير)\s+(?:\S+\s+){0,2}?(?:ب)?(?:ال)?اخلاء"),
 ("drn", r"(?:غاره|قصف|استهداف|هجوم)\s+(?:\S+\s+){0,2}?(?:من|ب)\s*(?:ال)?(?:طائره\s+|طائرات\s+)?مسير|نيران مسيره|طائره مسيره|طائرات مسيره"),
 ("air", r"(?<!\w)(?:ال|ب)?غار(?:ه|ات|تين|تان)(?!\w)|الطيران الحربي|قصف جوي"),
 ("shl", r"قصف(?:ا)?\s+مدفعي|مدفعيه|قذائف|قذيفه|هاون"),
 ("mis", r"صاروخ|صواريخ|شظايا"),
 ("gun", r"(?:بنيران|برصاص|بالرصاص)|اطلاق\s+(?:ال)?(?:نار|رصاص)|(?:اطلق|تطلق|يطلق)\S*\s+(?:ال)?(?:نار|رصاص)"),
 ("hit", r"(?<!\w)(?:و|ب|ال)?قصف|(?:استهدف|استهدفت|يستهدف|تستهدف)(?!\w)"),
 ("demol", r"(?<!\w)(?:هدم|هدمت|تهدم|نسف|تنسف|تجريف|جرفت)(?!\w)"),
 ("raid", r"(?<!\w)(?:اقتحام|اقتحمت|تقتحم|توغل|تتوغل|اعتقال|اعتقلت|تعتقل)(?!\w)"),
 ("clash", r"اشتباك|معارك|مواجهات"), ("disp", r"(?<!\w)(?:ال)?نزوح(?!\w)"), ("boom", r"دوي|انفجار"),
 ("cas", r"(?<!\w)(?:اصابه|اصيب|مقتل|قتيل|قتلي|شهيد|شهداء|استشهاد)(?!\w)")]]
def read(text):
    """the kind the text itself proves, or None"""
    t = norm(text)
    return next((k for k, rx in FIX if rx.search(t) and not why(k, text)), None)
def apply(events):
    """corrects the icon of every event whose kind the text does not prove («ic» = what it does prove, or the neutral "gen"). Never drops one. Returns how many"""
    c = 0
    for e in events:
        w = why(e.get("type"), e.get("title"))
        if w: e["ic"] = read(e.get("title")) or "gen"; e["ic_why"] = w; c += 1
        else: e.pop("ic", None); e.pop("ic_why", None)
    return c
