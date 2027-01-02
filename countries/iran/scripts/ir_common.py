"""Iran news policy (neutral monitoring, owner 15 Dec 2026). Closed list of NON-Iranian-official outlets; Iranian state media are never a source.
Edit the lists here; nothing here touches the other rooms."""
import re
from fetch_ticker import BAN as BASE_BAN, HOUSRC
from fetch_civil import TG, iso

# owner, 2 Jan 2027: the news sources of every room are exactly Yemen's shared list (control.json → news_policy.telegram_channels), nothing added
# here; the names he approved are in scripts/approved_sources.py and a channel outside them does not pass the gate
from fetch_ticker import channels
def ir_channels():
    return channels()

# Iranian state / IRGC-run outlets and their self-descriptions are not a source (same principle as the Houthi filter)
# an outlet is matched by its name as an outlet, never by an everyday word: «العالم» (the world), «المسيرة» (the drone) and «أركان/اختبارنا» dropped real news until 2 Jan 2027
IR_BAN = re.compile(r"تسنيم|فارس نيوز|وكالة فارس|\bIRNA\b|(?<![\u0621-\u064A])[إا]رنا(?![\u0621-\u064A])|برس\s*تي\s*في|press\s*tv|(?:قناة|شبكة|تلفزيون|إذاعة|موقع)\s+(?:العالم|المسيرة|الميادين|المنار)(?![\u0621-\u064A])|^\W*(?:المسيرة|الميادين|المنار)\s*:|مهر\s*نيوز|ایران", re.I)
_N = str.maketrans({"أ": "ا", "إ": "ا", "آ": "ا", "ى": "ي", "ة": "ه"})
def _nz(x): return re.sub(r"[ً-ٰٟـ]", "", x).translate(_N)
def banned(t): return bool(BASE_BAN.search(t) or IR_BAN.search(t) or HOUSRC.search(t))

PFX = r"(?<![\w])(?:و|ف)?(?:ب|ل|لل|ك)?"
KEY = re.compile(_nz(PFX + r"(?:(?:ال)?ايران\w*|طهران|(?:ال)?حرس الثوري|اصفهان|شيراز|مشهد|تبريز|الاهواز|قم|كرج|بندر عباس|بوشهر|نطنز|فوردو|خارك|مضيق هرمز|خوزستان|سيستان|كردستان ايران|خامنئي|بزشكيان|الباسيج|عبادان|تشابهار|كرمان|يزد|همدان|دزفول|اراك|سمنان|بارتشين)(?![\w])"))
SKIP = re.compile(r"مباراة|الدوري|منتخب|كرة القدم|كرة السلة|مهرجان|أسعار|سعر الصرف|الذهب|طقس|الطقس|درجات الحرارة|وحدات دم|للتبرع بالدم|يعزي|تعزية|يهنئ|تهنئة|سينما|فيلم|مسلسل|حفل|معرض")
URG = re.compile(r"عاجل|غارة|غارات|قصف|صاروخ|صواريخ|مسيّرة|مسيرة|انفجار|اشتباك|هجوم|استهداف|اعتراض|قتلى|مقتل|اعتقال|إعدام|اغتيال|انقطاع|احتجاجات|مظاهرات")
