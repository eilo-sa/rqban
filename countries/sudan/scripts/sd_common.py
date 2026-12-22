"""Sudan news policy (owner, 18 Dec 2026). Closed list of trusted outlets (the platform's general Arabic channels);
the Rapid Support militia's own platforms are never a source. Edit the lists here; nothing here touches the other rooms."""
import re
from fetch_ticker import BAN as BASE_BAN, HOUSRC
from fetch_civil import TG, iso

# owner, 22 Dec: Sudan's sources are exactly Yemen's — the platform's shared trusted list (control.json → news_policy.telegram_channels),
# so a source added to / removed from Yemen changes here too; banned sources are already removed by channels()
from fetch_ticker import channels
def sd_channels():
    return channels()

# the militia's own media / spokesmen as the SOURCE of a post (same principle as the Houthi filter in Yemen)
SD_BAN = re.compile(r"^\s*(?:منصات|إعلام|اعلام|المكتب الإعلامي ل|الناطق باسم|المتحدث باسم)\s*(?:قوات\s+)?الدعم السريع")
def banned(t): return bool(BASE_BAN.search(t) or SD_BAN.search(t) or HOUSRC.search(t))

PFX = r"(?<![\w])(?:و|ف)?(?:ب|ل|لل|ك)?"
KEY = re.compile(PFX + r"(?:(?:ال)?سودان\w*|الخرطوم|أم درمان|ام درمان|دارفور|كردفان|الفاشر|نيالا|(?<!البيت )(?<!البيت )الأبيض(?! المتوسط)|(?<!البيت )الابيض|بابنوسة|كادوقلي|الدلنج|الجنينة|زالنجي|الضعين|"
                 r"بورتسودان|بورت سودان|ود مدني|الجزيرة السودانية|سنار|سنجة|كوستي|ربك|القضارف|كسلا|عطبرة|شندي|مروي|دنقلا|الدمازين|النيل الأزرق|النيل الأبيض|"
                 r"الدعم السريع|البرهان|حميدتي|دقلو|مجلس السيادة|كامل إدريس|(?:منطقة|بلدة|مدينة|محلية|في|إلى|نحو|من) طويلة|معسكر زمزم|مخيم زمزم|أبو شوك|هجليج|بارا|النهود|الفولة|المجلد|كتم|مليط|كبكابية|الطينة|حكومة تأسيس|تحالف تأسيس)")
SKIP = re.compile(r"مباراة|الدوري|منتخب|كرة القدم|كرة السلة|مهرجان|أسعار|سعر الصرف|الذهب|طقس|الطقس|درجات الحرارة|يعزي|تعزية|يهنئ|تهنئة|سينما|فيلم|مسلسل|حفل|معرض|"
                  r"جنوب السودان|جوبا|سلفاكير")
