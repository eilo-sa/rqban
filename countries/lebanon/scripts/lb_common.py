"""Lebanon-specific news policy on top of the shared one (scripts/fetch_ticker.py: trusted Telegram channels,
Houthi safety filters). Lebanon adds: its own relevance key and a filter for Hezbollah-side outlets and wording,
mirroring the rule applied to the Houthis for Yemen. Edit the lists here; nothing here touches Yemen."""
import re
from fetch_ticker import channels, owner_rejects
from fetch_civil import TG, iso

# channels of the shared list that are not a source for Lebanon (banned sources are already removed in fetch_ticker.channels)
EXCLUDE_CH = set()
def lb_channels():
    return [c for c in channels() if c["ch"] not in EXCLUDE_CH]

# Text about another country that never mentions Lebanon is not Lebanese news, whatever Lebanese place name it happens to contain
# (e.g. «الخيام» = tents in Gaza). Applied to the ticker AND to map events.
_N = str.maketrans({"أ": "ا", "إ": "ا", "آ": "ا", "ى": "ي", "ة": "ه"})
def _nz(x): return re.sub(r"[ً-ٰٟـ]", "", x).translate(_N)
FOREIGN = re.compile(_nz(r"حماس|الزيدي|للزيدي|جرف الصخر|جرف النصر|عكاشات|الحشد الشعبي|كتائب حزب الله|عصائب اهل الحق|النجباء|الانبار|الأنبار|ديالى|كربلاء|النجف|عين الاسد|عين الأسد|غزة|قطاع غزة|رفح|خان يونس|الضفة الغربية|اليمن|اليمني|الحديدة|صنعاء|ايران|إيران|الايراني|طهران|العراق|العراقي|العراقية|بغداد|اربيل|أربيل|كردستان|البصرة|الموصل|السودان|الخرطوم|النيل الازرق|النيل الأزرق|دارفور|الفاشر|كردفان|الدعم السريع|بورتسودان|اوكرانيا|أوكرانيا|روسيا|الكويت|مصر\b|المصري|الاردن|الأردن|الاردني|ليبيا|الليبي|الليبية|عراقجي|نيامي|النيجر|افريقيا|إفريقيا|الافريقية|الأفريقية|تونس|الجزائر|المغرب|قطر|البحرين|سلطنة عمان|مسقط|تركيا|التركي|باكستان|افغانستان|الهند|الصين|امريكا اللاتينية|فنزويلا"))
LEB_WORD = re.compile(_nz(r"لبنان|اللبناني|لبنانية|اللبنانيين|بيروت|صيدا|طرابلس|بعلبك|النبطية|الهرمل|زحلة|بنت جبيل|مرجعيون|حاصبيا|الضاحية|البقاع|عكار|الناقورة"))
LIBYA_CTX = re.compile(_nz(r"ليبيا|الليبي|الليبية|الدبيبة|حفتر|نيامي|النيجر|افريقيا|إفريقيا|الافريقية|الأفريقية"))
def foreign_only(t):
    n = _nz(t)
    if LIBYA_CTX.search(n): n = n.replace(_nz("طرابلس"), " ")   # Tripoli is also the capital of Libya: with Libyan context it is not the Lebanese city
    return bool(FOREIGN.search(n)) and not LEB_WORD.search(n)
# Owner, 2 Jan 2027: «أي خبر من مصادرنا المعتمدة حتى لو كان نقلا عن تسنيم أو قناة العالم… نقل الخبر لا يعني حذفه». Who an approved channel quotes never drops its
# report. Sources are controlled by channel only (approved_sources.py, banned_sources.py); what is left here is the list the owner himself types in the dashboard.
def banned(t): return owner_rejects(t)

PFX = r"(?<![\w])(?:و|ف)?(?:ب|ل|لل|ك)?"
KEY = re.compile(PFX + r"(?:(?:ال)?لبنان\w*|بيروت|الضاحية|حزب الله|(?:ال)?جنوب اللبناني|الجنوب اللبناني|صيدا|النبطية|بعلبك|الهرمل|البقاع|طرابلس|عكار|جبل لبنان|الليطاني|اليونيفيل|بنت جبيل|مرجعيون|حاصبيا|الناقورة|الخيام|الجيش اللبناني|الخط الأزرق|(?:مدينة|قضاء|منطقة|بلدة)\s+صور|زحلة|جونية|جبيل|البترون|زغرتا|الشوف|عاليه|بعبدا|كسروان|المتن|راشيا|صريفا|الزهراني|الدامور|قانا|عيتا الشعب|يارون|مارون الراس|الضنية|المنية|حلبا|القبيات|عرسال|اللبونة|مزارع شبعا|جوزيف عون|الرئيس عون|نواف سلام|نبيه بري|رئيس مجلس النواب بري|نعيم قاسم|السرايا الحكومي|السراي الحكومي|مصرف لبنان|سيادة لبنان|حصر السلاح|نزع سلاح حزب|سلاح حزب|قوات اليونيفيل|الضاحية الجنوبية|مطار رفيق الحريري|مرفأ بيروت|وقف إطلاق النار في لبنان)(?![\w])")
SKIP = re.compile(r"وحدات دم|بحاجة ماسة|للتبرع بالدم|الرجاء الاتصال|يعزي|يعزّي|تعزية|تعازي|يهنئ|تهنئة|مباراة|الدوري|منتخب|كرة القدم|كرة السلة|مهرجان|أسعار|سعر الصرف|الذهب|طقس|عروض|وظائف|فنانة|فنان|مسلسل|كازينو|Balloons|Wonderland|Wonders|سيرك|غينيس|موسوعة|غوغل تكشف|ماذا بحث اللبنانيون|على خطى داليدا|مطلوب دم|فئة\s*(?:AB|A|B|O)\s*[+-]|للتبرع|حفل (?:ختام|افتتاح|توقيع)|إطلاق ألبوم|شجرة ميلاد|مجموعة أزياء")
URG = re.compile(r"عاجل|غارة|غارات|قصف|صاروخ|صواريخ|مسيّرة|مسيرة|انفجار|اشتباك|هجوم|استهداف|يستهدف|اعتراض|قتلى|مقتل|معارك|توغل|إنذار|إخلاء|ضربة|ضربات|تصعيد")
