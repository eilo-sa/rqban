#!/usr/bin/env python3
"""Breaking-news ticker: latest Arabic headlines about Yemen from Google News RSS (free).
Writes news.json with headline, outlet, time and link."""
import json, re, sys, hashlib, urllib.request, urllib.parse, xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime
from datetime import datetime, timezone, timedelta
OUT = "news.json"
QS = ['(اليمن OR الحوثي OR الحوثيين OR صنعاء OR عدن OR مأرب OR الحديدة OR تعز) when:1d',
      '("البحر الأحمر" OR "باب المندب" OR "خليج عدن") when:1d']
URG = re.compile(r"عاجل|غارة|غارات|قصف|صاروخ|صواريخ|مسيّرة|مسيرة|انفجار|اشتباك|هجوم|استهداف|اعتراض|قتلى|مقتل|سفينة|يستهدف|تستهدف|ضربات|معارك|مواجهات|تصعيد|استهدف|اعتداء|إصابات|إصابة|ضربة|ضربات|مواجهات|تصعيد")
KEY = re.compile(r"(?<![\w])(?:و|ف)?(?:ب|ل|لل)?(?:(?:ال)?يمن\w*|(?:ال)?حوثي\w*|صنعاء|عدن|مأرب|الحديدة|تعز|باب المندب|خليج عدن|البحر الأحمر|تحالف دعم الشرعية|الشرعية|ذمار|صعدة|المكلا|حضرموت|شبوة|الضالع|لحج|أبين|إب|البيضاء|حجة|المهرة|سقطرى|المخا|الساحل الغربي|مجلس القيادة|العليمي|الصراري|صبر|الجوف اليمني)(?![\w])")
# Whitelist: (pattern on outlet name/domain, display name, tier). Anything else is dropped.
# tier 1 official, 2 major Saudi/Gulf/Arab, 3 pro-government Yemeni, 4 international wires
WL = [
    (r"واس|spa\.gov\.sa|وكالة الأنباء السعودية", "واس", 1),
    (r"sabanew", "سبأ (الشرعية)", 1),  # legitimate government Saba (Aden, sabanew.net) ONLY — bare "سبأ" is ambiguous with Houthi Saba, so it is not matched
    (r"ukmto", "UKMTO", 1), (r"centcom|القيادة المركزية", "CENTCOM", 1),
    (r"العربية|alarabiya", "العربية", 2), (r"الحدث|alhadath", "الحدث", 2),
    (r"الشرق الأوسط|aawsat", "الشرق الأوسط", 2), (r"^الشرق$|asharq\b|asharqbusiness|الشرق للأخبار|Asharq News", "الشرق", 2),
    (r"سكاي نيوز|skynewsarabia", "سكاي نيوز عربية", 2), (r"عكاظ|okaz", "عكاظ", 2),
    (r"جريدة الرياض|alriyadh|^الرياض$", "الرياض", 2), (r"^اليوم$|alyaum|صحيفة اليوم", "اليوم", 2),
    (r"جريدة الجزيرة|al-jazirah|صحيفة الجزيرة", "الجزيرة السعودية", 2), (r"البلاد", "البلاد", 2),
    (r"الإخبارية|alekhbariya", "الإخبارية", 2),
    (r"الجزيرة نت|aljazeera|قناة الجزيرة|^الجزيرة$|الجزيرة مباشر", "الجزيرة", 2),
    (r"المصدر أونلاين|almasdaronline", "المصدر أونلاين", 3), (r"المشهد اليمني|almashhad", "المشهد اليمني", 3),
    (r"الساحل الغربي|alsahil", "الساحل الغربي", 3), (r"الأيام|alayyam", "الأيام عدن", 3), (r"عدن الغد|adengad", "عدن الغد", 3),
]
WL = [(re.compile(a, re.I), b, c) for a, b, c in WL]
def outlet(src):
    for rx, name, tier in WL:
        if rx.search(src): return name, tier
    return None, 0
SKIP = re.compile(r"محافظة البحر الأحمر|«البحر الأحمر»|الجونة|التعريفة|فندق|الغردقة|تموين|مؤتمر البحر الأحمر|مهرجان البحر الأحمر|مباراة|الدوري|كرة القدم|منتخب|طقس|أسعار الصرف|سعر الصرف|الذهب|برج|وظائف")
# Houthi / hostile outlets: rejected outright, never ingested (no "neutralising").
HOUSRC = re.compile(r"26 ?سبتمبر|٢٦ ?سبتمبر|26sep|المسيرة|almasirah|saba\.ye|الثورة نت|althawrah|الساحات|yemen\.ye|"
                    r"أنصار ?الله|ansarollah|ansarallah|يمن ?برس|yemen ?press|صعدة ?نيوز|المسيرة ?نت", re.I)
# Hostile / Houthi framing in the TEXT -> drop the item whatever the source (second safety net).
BAN = re.compile(r"العدو\s*(?:ال)?(?:سعودي|أمريكي|امريكي|إسرائيلي|اسرائيلي|صهيوني|بريطاني|إماراتي|اماراتي)|"
                 r"(?:ال)?عدوان\s*(?:ال)?(?:سعودي|أمريكي|امريكي|إماراتي|اماراتي|غاشم)|تحالف\s*العدوان|"
                 r"قوى\s*العدوان|دول\s*العدوان|العدوان\s*الغاشم|العدو\s*الصهيوني|الكيان\s*الصهيوني|"
                 r"(?:ال)?مرتزقة|(?:ال)?غاشمة?|(?:ال)?همجية?|أنصار\s*الله|صنعاء\s*الحرة")
def rss(q):
    u = "https://news.google.com/rss/search?" + urllib.parse.urlencode({"q": q, "hl": "ar", "gl": "SA", "ceid": "SA:ar"})
    req = urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0 (rqban-feed)"})
    return ET.fromstring(urllib.request.urlopen(req, timeout=25).read())
def collect(qs, hours=24):
    now = datetime.now(timezone.utc); items, seen = [], set()
    for q in qs:
        try:
            root = rss(q)
        except Exception as e:
            print("skip", q[:30], type(e).__name__, e); continue
        for it in root.iter("item"):
            title = (it.findtext("title") or "").strip()
            src = (it.findtext("source") or "").strip()
            if src and title.endswith(" - " + src): title = title[: -len(src) - 3].strip()
            elif " - " in title and not src: title, src = title.rsplit(" - ", 1)
            if src.startswith("http"): src = urllib.parse.urlparse(src).netloc.replace("www.", "")
            if not title or len(title) < 25 or SKIP.search(title) or not KEY.search(title + " "): continue
            if HOUSRC.search(src) or BAN.search(title): continue  # reject Houthi/hostile source or framing outright
            src, tier = outlet(src)
            if not src: continue
            try: t = parsedate_to_datetime(it.findtext("pubDate")).astimezone(timezone.utc)
            except Exception: continue
            if now - t > timedelta(hours=hours): continue
            key = re.sub(r"\W", "", title)[:60]
            if key in seen: continue
            seen.add(key)
            items.append({"id": hashlib.sha1(key.encode()).hexdigest()[:12], "t": t.strftime("%Y-%m-%dT%H:%M:%SZ"),
                          "s": src[:40], "h": title[:200], "url": (it.findtext("link") or "").strip(), "tr": tier,
                          "u": 1 if tier <= 2 and URG.search(title) else 0})
    return items
if __name__ == "__main__":
    now = datetime.now(timezone.utc)
    items = collect(QS)
    items.sort(key=lambda x: x["t"], reverse=True)
    items = items[:30]
    if len(items) < 1:
        print("too few items; keep old"); sys.exit(0)
    try: old = json.load(open(OUT, encoding="utf-8")).get("items", [])
    except Exception: old = []
    if [x["id"] for x in old] == [x["id"] for x in items]:
        print("no change"); sys.exit(0)
    json.dump({"updated": now.strftime("%Y-%m-%dT%H:%M:%SZ"), "items": items}, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("saved", len(items), "urgent", sum(x["u"] for x in items))
