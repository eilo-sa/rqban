"""Lebanon-specific news policy on top of the shared one (scripts/fetch_ticker.py: trusted Telegram channels,
Houthi safety filters). Lebanon adds: its own relevance key and a filter for Hezbollah-side outlets and wording,
mirroring the rule applied to the Houthis for Yemen. Edit the lists here; nothing here touches Yemen."""
import re
from fetch_ticker import channels, BAN as BASE_BAN, HOUSRC
from fetch_civil import TG, iso

# Yemeni outlet in the shared list: not a source for Lebanon
EXCLUDE_CH = {"almasdaronline"}
def lb_channels():
    return [c for c in channels() if c["ch"] not in EXCLUDE_CH]

# Hezbollah-side outlets and self-descriptions are never shown (same principle as the Houthi filter)
LB_BAN = re.compile(r"قناة المنار|al-?manar|المنار|الميادين|al-?mayadeen|المقاومة الإسلامية|العدو الإسرائيلي|الشهيد القائد|شهداء المقاومة|الكيان الغاصب", re.I)
def banned(t): return bool(BASE_BAN.search(t) or LB_BAN.search(t) or HOUSRC.search(t))

PFX = r"(?<![\w])(?:و|ف)?(?:ب|ل|لل|ك)?"
KEY = re.compile(PFX + r"(?:(?:ال)?لبنان\w*|بيروت|الضاحية|حزب الله|(?:ال)?جنوب اللبناني|الجنوب اللبناني|صيدا|النبطية|بعلبك|الهرمل|البقاع|طرابلس|عكار|جبل لبنان|الليطاني|اليونيفيل|بنت جبيل|مرجعيون|حاصبيا|الناقورة|الخيام|الجيش اللبناني|الخط الأزرق|(?:مدينة|قضاء|منطقة|بلدة)\s+صور|زحلة|جونية|جبيل|البترون|زغرتا|الشوف|عاليه|بعبدا|كسروان|المتن|راشيا|صريفا|الزهراني|الدامور|قانا|عيتا الشعب|يارون|مارون الراس|الضنية|المنية|حلبا|القبيات|عرسال|اللبونة|مزارع شبعا|جوزيف عون|الرئيس عون|نواف سلام|نبيه بري|رئيس مجلس النواب بري|نعيم قاسم|السرايا الحكومي|السراي الحكومي|مصرف لبنان|سيادة لبنان|حصر السلاح|نزع سلاح حزب|سلاح حزب|قوات اليونيفيل|الضاحية الجنوبية|مطار رفيق الحريري|مرفأ بيروت|وقف إطلاق النار في لبنان)(?![\w])")
SKIP = re.compile(r"يعزي|يعزّي|تعزية|تعازي|يهنئ|تهنئة|مباراة|الدوري|منتخب|كرة القدم|كرة السلة|مهرجان|أسعار|سعر الصرف|الذهب|طقس|عروض|وظائف|فنانة|فنان|مسلسل")
URG = re.compile(r"عاجل|غارة|غارات|قصف|صاروخ|صواريخ|مسيّرة|مسيرة|انفجار|اشتباك|هجوم|استهداف|يستهدف|اعتراض|قتلى|مقتل|معارك|توغل|إنذار|إخلاء|ضربة|ضربات|تصعيد")
