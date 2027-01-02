"""Sudan news policy (owner, 18 Dec 2026). Closed list of trusted outlets (the platform's general Arabic channels);
the Rapid Support militia's own platforms are never a source. Edit the lists here; nothing here touches the other rooms."""
import re
from fetch_ticker import owner_rejects
from fetch_civil import TG, iso

# owner, 22 Dec: Sudan's sources are exactly Yemen's — the platform's shared trusted list (control.json → news_policy.telegram_channels),
# so a source added to / removed from Yemen changes here too; banned sources are already removed by channels()
from fetch_ticker import channels
def sd_channels():
    return channels()

# Owner, 2 Jan 2027: «أي خبر من مصادرنا المعتمدة حتى لو كان نقلا عن تسنيم أو قناة العالم… نقل الخبر لا يعني حذفه». Who an approved channel quotes never drops its
# report. Sources are controlled by channel only (approved_sources.py, banned_sources.py); what is left here is the list the owner himself types in the dashboard.
def banned(t): return owner_rejects(t)

PFX = r"(?<![\w])(?:و|ف)?(?:ب|ل|لل|ك)?"
KEY = re.compile(PFX + r"(?:(?:ال)?سودان\w*|الخرطوم|أم درمان|ام درمان|دارفور|كردفان|الفاشر|نيالا|(?<!البيت )(?<!البيت )(?<!البحر )(?<!الأسود و)(?<!بالأسود و)(?<!الاسود و)(?<!بالاسود و)الأبيض(?! المتوسط)|(?<!البيت )(?<!البيت )(?<!البحر )(?<!الأسود و)(?<!بالأسود و)(?<!الاسود و)(?<!بالاسود و)الابيض(?! المتوسط)|بابنوسة|كادوقلي|الدلنج|الجنينة|زالنجي|الضعين|"
                 r"بورتسودان|بورت سودان|ود مدني|الجزيرة السودانية|سنار|سنجة|كوستي|ربك|القضارف|كسلا|عطبرة|شندي|مروي|دنقلا|الدمازين|النيل الأزرق|النيل الأبيض|"
                 r"الدعم السريع|البرهان|حميدتي|دقلو|مجلس السيادة|كامل إدريس|(?:منطقة|بلدة|مدينة|محلية|في|إلى|نحو|من) طويلة|معسكر زمزم|مخيم زمزم|أبو شوك|هجليج|بارا|النهود|الفولة|المجلد|كتم|مليط|كبكابية|الطينة|حكومة تأسيس|تحالف تأسيس)")
SKIP = re.compile(r"مباراة|الدوري|منتخب|كرة القدم|كرة السلة|مهرجان|أسعار|سعر الصرف|الذهب|طقس|الطقس|درجات الحرارة|يعزي|تعزية|يهنئ|تهنئة|سينما|فيلم|مسلسل|حفل|معرض|"
                  r"جنوب السودان|جوبا|سلفاكير")
