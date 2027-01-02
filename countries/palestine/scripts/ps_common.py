"""Occupied-Palestine news policy (owner, 19 Dec 2026). Closed list of trusted outlets (the platform's general Arabic channels);
the general platform filters apply. Edit the lists here; nothing here touches the other rooms."""
import re
from fetch_ticker import owner_rejects
from fetch_civil import TG, iso

# owner, 2 Jan 2027: the news sources of every room are exactly Yemen's shared list (control.json → news_policy.telegram_channels), nothing added
# here; the names he approved are in scripts/approved_sources.py and a channel outside them does not pass the gate
from fetch_ticker import channels
def ps_channels():
    return channels()

# Owner, 2 Jan 2027: «أي خبر من مصادرنا المعتمدة حتى لو كان نقلا عن تسنيم أو قناة العالم… نقل الخبر لا يعني حذفه». Who an approved channel quotes never drops its
# report. Sources are controlled by channel only (approved_sources.py, banned_sources.py); what is left here is the list the owner himself types in the dashboard.
def banned(t): return owner_rejects(t)

PFX = r"(?<![\w])(?:و|ف)?(?:ب|ل|لل|ك)?"
KEY = re.compile(PFX + r"(?:غزة|قطاع غزة|الضفة|الضفة الغربية|القدس|الأقصى|الاحتلال|إسرائيل\w*|اسرائيل\w*|الإسرائيلي\w*|تل أبيب|حيفا|عسقلان|أسدود|سديروت|النقب|الجليل|"
                 r"جنين|طولكرم|نابلس|رام الله|الخليل|بيت لحم|أريحا|طوباس|قلقيلية|سلفيت|خان يونس|رفح|دير البلح|النصيرات|جباليا|بيت لاهيا|بيت حانون|الشجاعية|المواصي|"
                 r"حماس|القسام|سرايا القدس|الجهاد الإسلامي|المستوطن\w*|مستوطن\w*|نتنياهو|كاتس|زامير|الشاباك|الكنيست|الأونروا|فلسطين\w*|الفلسطيني\w*|الخط الأصفر|قوة الاستقرار)")
SKIP = re.compile(r"مباراة|الدوري|منتخب|كرة القدم|كرة السلة|مهرجان|أسعار|سعر الصرف|الذهب|طقس|الطقس|درجات الحرارة|يعزي|تعزية|يهنئ|تهنئة|سينما|فيلم|مسلسل|حفل|معرض|يوروفيجن|الدوري الإسرائيلي")

# another arena (Lebanon, Yemen, Iran, Syria, Iraq) named and no place of occupied Palestine: that room's news, not this one's
OTHER = re.compile(r"لبنان|بيروت|حزب الله|الضاحية|الليطاني|اليونيفيل|أوكرانيا|كييف|الكرملين|موسكو|البيت الأبيض|اليمن|صنعاء|الحوثي|الحديدة|إيران|ايران|طهران|سوريا|السورية|دمشق|العراق|بغداد")
OWN = re.compile(r"غزة|الضفة|القدس|الأقصى|جنين|طولكرم|نابلس|رام الله|الخليل|بيت لحم|أريحا|طوباس|قلقيلية|خان يونس|رفح|دير البلح|النصيرات|جباليا|بيت لاهيا|بيت حانون|"
                 r"تل أبيب|حيفا|عسقلان|أسدود|سديروت|إيلات|النقب|الجليل|صفد|نهاريا|كريات شمونة|عكا|طبريا|مطار بن غوريون|حماس|القسام|مستوطن")
def foreign_only(t): return bool(OTHER.search(t)) and not OWN.search(t)
