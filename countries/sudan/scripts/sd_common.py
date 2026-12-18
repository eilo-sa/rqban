"""Sudan news policy (owner, 18 Dec 2026). Closed list of trusted outlets (the platform's general Arabic channels);
the Rapid Support militia's own platforms are never a source. Edit the lists here; nothing here touches the other rooms."""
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
def sd_channels():
    from banned_sources import banned as _b
    return [dict(c) for c in CHANNELS if not _b(c["ch"], c["name"])]

# the militia's own media / spokesmen as the SOURCE of a post (same principle as the Houthi filter in Yemen)
SD_BAN = re.compile(r"^\s*(?:منصات|إعلام|اعلام|المكتب الإعلامي ل|الناطق باسم|المتحدث باسم)\s*(?:قوات\s+)?الدعم السريع")
def banned(t): return bool(BASE_BAN.search(t) or SD_BAN.search(t) or HOUSRC.search(t))

PFX = r"(?<![\w])(?:و|ف)?(?:ب|ل|لل|ك)?"
KEY = re.compile(PFX + r"(?:(?:ال)?سودان\w*|الخرطوم|أم درمان|ام درمان|دارفور|كردفان|الفاشر|نيالا|(?<!البيت )(?<!البيت )الأبيض(?! المتوسط)|(?<!البيت )الابيض|بابنوسة|كادوقلي|الدلنج|الجنينة|زالنجي|الضعين|"
                 r"بورتسودان|بورت سودان|ود مدني|الجزيرة السودانية|سنار|سنجة|كوستي|ربك|القضارف|كسلا|عطبرة|شندي|مروي|دنقلا|الدمازين|النيل الأزرق|النيل الأبيض|"
                 r"الدعم السريع|البرهان|حميدتي|دقلو|مجلس السيادة|كامل إدريس|(?:منطقة|بلدة|مدينة|محلية|في|إلى|نحو|من) طويلة|معسكر زمزم|مخيم زمزم|أبو شوك|هجليج|بارا|النهود|الفولة|المجلد|كتم|مليط|كبكابية|الطينة|حكومة تأسيس|تحالف تأسيس)")
SKIP = re.compile(r"مباراة|الدوري|منتخب|كرة القدم|كرة السلة|مهرجان|أسعار|سعر الصرف|الذهب|طقس|الطقس|درجات الحرارة|يعزي|تعزية|يهنئ|تهنئة|سينما|فيلم|مسلسل|حفل|معرض|"
                  r"جنوب السودان|جوبا|سلفاكير")
