"""Iraq news policy (neutral monitoring like Iran, owner 19 Dec 2026). Closed list of the general Arabic outlets the platform already trusts;
militia-run and Iranian state outlets are never a source. Edit the lists here; nothing here touches the other rooms."""
import re
from fetch_ticker import BAN as BASE_BAN, HOUSRC
from fetch_civil import TG, iso

CHANNELS = [
    {"ch": "alhadath_brk", "name": "الحدث", "tier": 2, "brk": True},
    {"ch": "AlHadath", "name": "الحدث", "tier": 2, "brk": False},
    {"ch": "AlArabiya", "name": "العربية", "tier": 2, "brk": False},
    {"ch": "ajanews", "name": "الجزيرة", "tier": 2, "brk": False},
    {"ch": "asharqnews", "name": "الشرق", "tier": 2, "brk": False},
    {"ch": "france24_ar", "name": "فرانس 24", "tier": 2, "brk": False},
    {"ch": "dwarabic", "name": "DW عربية", "tier": 2, "brk": False},
]
def iq_channels():
    from banned_sources import banned as _b
    return [dict(c) for c in CHANNELS if not _b(c["ch"], c["name"])]

# armed-faction and Iranian state outlets are not a source (same principle as the Houthi filter)
IQ_BAN = re.compile(r"صابرين\s*نيوز|تسنيم|فارس نيوز|وكالة فارس|برس\s*تي\s*في|press\s*tv|قناة العالم|المسيرة|الميادين|المنار|الاتجاه|النجباء|كتائب حزب الله تقول", re.I)
_N = str.maketrans({"أ": "ا", "إ": "ا", "آ": "ا", "ى": "ي", "ة": "ه"})
def _nz(x): return re.sub(r"[ً-ٰٟـ]", "", x).translate(_N)
def banned(t): return bool(BASE_BAN.search(t) or IQ_BAN.search(t) or HOUSRC.search(t))

PFX = r"(?<![\w])(?:و|ف)?(?:ب|ل|لل|ك)?"
KEY = re.compile(_nz(PFX + r"(?:(?:ال)?عراق\w*|بغداد|(?:ال)?موصل|(?:ال)?بصره|اربيل|كركوك|(?:ال)?سليمانيه|دهوك|(?:ال)?انبار|(?:ال)?فلوجه|(?:ال)?رمادي|نينوي|ديالي|بعقوبه|صلاح الدين|تكريت|سامراء|(?:ال)?نجف|كربلاء|(?:ال)?حله|بابل|(?:ال)?ناصريه|ذي قار|(?:ال)?عماره|ميسان|(?:ال)?كوت|واسط|(?:ال)?ديوانيه|(?:ال)?سماوه|(?:ال)?مثني|سنجار|زاخو|اقليم كردستان|كردستان العراق|(?:ال)?بيشمركه|(?:ال)?حشد الشعبي|عين الاسد|حرير|جرف الصخر|قنديل|خور مور|(?:ال)?سوداني|ام قصر|(?:ال)?قائم|المنطقه الخضراء)(?![\w])"))
SKIP = re.compile(r"مباراة|الدوري|منتخب|كرة القدم|كرة السلة|مهرجان|أسعار|سعر الصرف|الذهب|طقس|الطقس|درجات الحرارة|وحدات دم|للتبرع بالدم|يعزي|تعزية|يهنئ|تهنئة|سينما|فيلم|مسلسل|حفل|معرض|كأس|بطولة|المنتخب العراقي")
URG = re.compile(r"عاجل|غارة|غارات|قصف|صاروخ|صواريخ|مسيّرة|مسيرة|انفجار|اشتباك|هجوم|استهداف|اعتراض|قتلى|مقتل|اعتقال|اغتيال|عبوة|انقطاع|احتجاجات|مظاهرات")
