"""Iraq news policy (neutral monitoring like Iran, owner 19 Dec 2026). Closed list of the general Arabic outlets the platform already trusts;
militia-run and Iranian state outlets are never a source. Edit the lists here; nothing here touches the other rooms."""
import re
from fetch_ticker import BAN as BASE_BAN, HOUSRC
from fetch_civil import TG, iso

# owner, 2 Jan 2027: the news sources of every room are exactly Yemen's shared list (control.json → news_policy.telegram_channels), nothing added
# here; the names he approved are in scripts/approved_sources.py and a channel outside them does not pass the gate
from fetch_ticker import channels
def iq_channels():
    return channels()

# armed-faction and Iranian state outlets are not a source (same principle as the Houthi filter)
# an outlet is matched by its name as an outlet, never by an everyday word: «العالم» (the world), «المسيرة» (the drone) and «أركان/اختبارنا» dropped real news until 2 Jan 2027
IQ_BAN = re.compile(r"صابرين\s*نيوز|تسنيم|فارس نيوز|وكالة فارس|برس\s*تي\s*في|press\s*tv|(?:قناة|شبكة|تلفزيون|إذاعة|موقع)\s+(?:العالم|المسيرة|الميادين|المنار|الاتجاه)(?![\u0621-\u064A])|^\W*(?:المسيرة|الميادين|المنار)\s*:|النجباء|كتائب حزب الله تقول", re.I)
_N = str.maketrans({"أ": "ا", "إ": "ا", "آ": "ا", "ى": "ي", "ة": "ه"})
def _nz(x): return re.sub(r"[ً-ٰٟـ]", "", x).translate(_N)
def banned(t): return bool(BASE_BAN.search(t) or IQ_BAN.search(t) or HOUSRC.search(t))

PFX = r"(?<![\w])(?:و|ف)?(?:ب|ل|لل|ك)?"
KEY = re.compile(_nz(PFX + r"(?:(?:ال)?عراق\w*|بغداد|(?:ال)?موصل|(?:ال)?بصره|اربيل|كركوك|(?:ال)?سليمانيه|دهوك|(?:ال)?انبار|(?:ال)?فلوجه|(?:ال)?رمادي|نينوي|ديالي|بعقوبه|صلاح الدين|تكريت|سامراء|(?:ال)?نجف|كربلاء|(?:ال)?حله|بابل|(?:ال)?ناصريه|ذي قار|(?:ال)?عماره|ميسان|(?:ال)?كوت|واسط|(?:ال)?ديوانيه|(?:ال)?سماوه|(?:ال)?مثني|سنجار|زاخو|اقليم كردستان|كردستان العراق|(?:ال)?بيشمركه|(?:ال)?حشد الشعبي|عين الاسد|حرير|جرف الصخر|قنديل|خور مور|(?:ال)?سوداني|ام قصر|(?:ال)?قائم|المنطقه الخضراء)(?![\w])"))
SKIP = re.compile(r"مباراة|الدوري|منتخب|كرة القدم|كرة السلة|مهرجان|أسعار|سعر الصرف|الذهب|طقس|الطقس|درجات الحرارة|وحدات دم|للتبرع بالدم|يعزي|تعزية|يهنئ|تهنئة|سينما|فيلم|مسلسل|حفل|معرض|كأس|بطولة|المنتخب العراقي")
URG = re.compile(r"عاجل|غارة|غارات|قصف|صاروخ|صواريخ|مسيّرة|مسيرة|انفجار|اشتباك|هجوم|استهداف|اعتراض|قتلى|مقتل|اعتقال|اغتيال|عبوة|انقطاع|احتجاجات|مظاهرات")
