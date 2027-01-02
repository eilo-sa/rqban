"""Iran news policy (neutral monitoring, owner 15 Dec 2026). Closed list of NON-Iranian-official outlets; Iranian state media are never a source.
Edit the lists here; nothing here touches the other rooms."""
import re
from fetch_ticker import owner_rejects
from fetch_civil import TG, iso

# owner, 2 Jan 2027: the news sources of every room are exactly Yemen's shared list (control.json → news_policy.telegram_channels), nothing added
# here; the names he approved are in scripts/approved_sources.py and a channel outside them does not pass the gate
from fetch_ticker import channels
def ir_channels():
    return channels()

_N = str.maketrans({"أ": "ا", "إ": "ا", "آ": "ا", "ى": "ي", "ة": "ه"})
def _nz(x): return re.sub(r"[ً-ٰٟـ]", "", x).translate(_N)
# Owner, 2 Jan 2027: «أي خبر من مصادرنا المعتمدة حتى لو كان نقلا عن تسنيم أو قناة العالم… نقل الخبر لا يعني حذفه». Who an approved channel quotes never drops its
# report. Sources are controlled by channel only (approved_sources.py, banned_sources.py); what is left here is the list the owner himself types in the dashboard.
def banned(t): return owner_rejects(t)

PFX = r"(?<![\w])(?:و|ف)?(?:ب|ل|لل|ك)?"
KEY = re.compile(_nz(PFX + r"(?:(?:ال)?ايران\w*|طهران|(?:ال)?حرس الثوري|اصفهان|شيراز|مشهد|تبريز|الاهواز|قم|كرج|بندر عباس|بوشهر|نطنز|فوردو|خارك|مضيق هرمز|خوزستان|سيستان|كردستان ايران|خامنئي|بزشكيان|الباسيج|عبادان|تشابهار|كرمان|يزد|همدان|دزفول|اراك|سمنان|بارتشين)(?![\w])"))
SKIP = re.compile(r"مباراة|الدوري|منتخب|كرة القدم|كرة السلة|مهرجان|أسعار|سعر الصرف|الذهب|طقس|الطقس|درجات الحرارة|وحدات دم|للتبرع بالدم|يعزي|تعزية|يهنئ|تهنئة|سينما|فيلم|مسلسل|حفل|معرض")
URG = re.compile(r"عاجل|غارة|غارات|قصف|صاروخ|صواريخ|مسيّرة|مسيرة|انفجار|اشتباك|هجوم|استهداف|اعتراض|قتلى|مقتل|اعتقال|إعدام|اغتيال|انقطاع|احتجاجات|مظاهرات")
