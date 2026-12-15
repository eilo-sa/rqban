"""Iran news policy (neutral monitoring, owner 15 Dec 2026). Closed list of NON-Iranian-official outlets; Iranian state media are never a source.
Edit the lists here; nothing here touches the other rooms."""
import re
from fetch_ticker import BAN as BASE_BAN, HOUSRC
from fetch_civil import TG, iso

# closed list: the general Arabic news channels already used by the platform + France 24 / DW Arabic. (Sky News Arabia: not added for now, owner 15 Dec.)
CHANNELS = [
    {"ch": "alhadath_brk", "name": "الحدث", "tier": 2, "brk": True},
    {"ch": "AlHadath", "name": "الحدث", "tier": 2, "brk": False},
    {"ch": "AlArabiya", "name": "العربية", "tier": 2, "brk": False},
    {"ch": "ajanews", "name": "الجزيرة", "tier": 2, "brk": False},
    {"ch": "asharqnews", "name": "الشرق", "tier": 2, "brk": False},
    {"ch": "france24_ar", "name": "فرانس 24", "tier": 2, "brk": False},
    {"ch": "dwarabic", "name": "DW عربية", "tier": 2, "brk": False},
]
def ir_channels():
    from banned_sources import banned as _b
    return [dict(c) for c in CHANNELS if not _b(c["ch"], c["name"])]

# Iranian state / IRGC-run outlets and their self-descriptions are not a source (same principle as the Houthi filter)
IR_BAN = re.compile(r"تسنيم|فارس نيوز|وكالة فارس|\bIRNA\b|ارنا|برس\s*تي\s*في|press\s*tv|العالم|قناة العالم|المسيرة|الميادين|المنار|مهر\s*نيوز|ایران|الكيان الصهيوني|الشيطان الأكبر", re.I)
_N = str.maketrans({"أ": "ا", "إ": "ا", "آ": "ا", "ى": "ي", "ة": "ه"})
def _nz(x): return re.sub(r"[ً-ٰٟـ]", "", x).translate(_N)
def banned(t): return bool(BASE_BAN.search(t) or IR_BAN.search(t) or HOUSRC.search(t))

PFX = r"(?<![\w])(?:و|ف)?(?:ب|ل|لل|ك)?"
KEY = re.compile(_nz(PFX + r"(?:(?:ال)?ايران\w*|طهران|(?:ال)?حرس الثوري|اصفهان|شيراز|مشهد|تبريز|الاهواز|قم|كرج|بندر عباس|بوشهر|نطنز|فوردو|خارك|مضيق هرمز|خوزستان|سيستان|بلوشستان|كردستان ايران|خامنئي|بزشكيان|الباسيج|عبادان|تشابهار|كرمان|يزد|همدان|دزفول|اراك|سمنان|بارتشين)"))
SKIP = re.compile(r"مباراة|الدوري|منتخب|كرة القدم|كرة السلة|مهرجان|أسعار|سعر الصرف|الذهب|طقس|الطقس|درجات الحرارة|وحدات دم|للتبرع بالدم|يعزي|تعزية|يهنئ|تهنئة|سينما|فيلم|مسلسل|حفل|معرض")
URG = re.compile(r"عاجل|غارة|غارات|قصف|صاروخ|صواريخ|مسيّرة|مسيرة|انفجار|اشتباك|هجوم|استهداف|اعتراض|قتلى|مقتل|اعتقال|إعدام|اغتيال|انقطاع|احتجاجات|مظاهرات")
