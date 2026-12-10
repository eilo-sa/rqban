#!/usr/bin/env python3
"""Breaking-news ticker: latest Arabic headlines about Yemen from Google News RSS (free).
Writes news.json with headline, outlet, time and link."""
import json, re, sys, hashlib, urllib.request, urllib.parse, xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime
from datetime import datetime, timezone, timedelta
OUT = "news.json"
QS = ['(اليمن OR الحوثي OR الحوثيين OR صنعاء OR عدن OR مأرب OR الحديدة OR تعز) when:1d',
      '("البحر الأحمر" OR "باب المندب" OR "خليج عدن") when:1d']
URG = re.compile(r"عاجل|غارة|غارات|قصف|صاروخ|صواريخ|مسيّرة|مسيرة|انفجار|اشتباك|هجوم|استهداف|اعتراض|قتلى|مقتل|سفينة|يستهدف|تستهدف|ضربات|معارك|مواجهات|تصعيد")
KEY = re.compile(r"اليمن|يمني|الحوثي|حوثي|صنعاء|عدن|مأرب|الحديدة|تعز|باب المندب|خليج عدن|التحالف|الشرعية|ذمار|صعدة|المكلا|حضرموت|شبوة|الضالع|لحج|أبين|إب |الجوف|البيضاء|حجة|المهرة|سقطرى|المخا|الساحل الغربي|مجلس القيادة")
SRC = {"新华网": "شينخوا", "sabanew.net": "سبأ", "alyaum": "اليوم", "Masrawy": "مصراوي"}
SKIP = re.compile(r"محافظة البحر الأحمر|«البحر الأحمر»|الجونة|التعريفة|فندق|الغردقة|تموين|مؤتمر البحر الأحمر|مهرجان البحر الأحمر|مباراة|الدوري|كرة القدم|منتخب|طقس|أسعار الصرف|سعر الصرف|الذهب|برج|وظائف")
# Houthi-affiliated outlets: keep airstrike reports only, label them, neutralise loaded terms
HOU = re.compile(r"26 ?سبتمبر|٢٦ ?سبتمبر|26sep|المسيرة|almasirah|saba\.ye|الثورة نت|althawrah|الساحات|yemen\.ye", re.I)
HOU_LABEL = "الإعلام التابع لمليشيا الحوثي"
STRIKE = re.compile(r"غارة|غارات|قصف|طيران|ضربة|ضربات")
NAT = r"(?:\s+(?:و?ال)?(?:أمريكي|أمريكية|سعودي|سعودية|إسرائيلي|إسرائيلية|صهيوني|صهيونية|بريطاني|بريطانية|إماراتي|إماراتية)(?:[-–](?:ال)?\w+)*)*"
NEUTRAL = [
    (r"(طيران|غارات|غارة|قصف|ضربات|ضربة)\s+(?:لل|ال)?(?:عدوان|عدو)" + NAT, r"\1"),
    (r"لل(?:عدو|كيان)\s+(?:ال)?صهيوني", "إسرائيلية"),
    (r"(?:ال)?(?:عدو|كيان)\s+(?:ال)?صهيوني", "إسرائيل"),
    (r"مرتزقة\s+(?:ال)?(?:عدوان|عدو)" + NAT + r"|(?:ال)?مرتزقة", "القوات الحكومية"),
    (r"(?:لل|ال)?(?:عدوان|عدو)(?!\w)" + NAT, ""),
    (r"استشهاد", "مقتل"), (r"(?:ال)?شهداء", "قتلى"), (r"(?:ال)?شهيدين", "قتيلين"), (r"(?:ال)?شهيدة?(?!\w)", "قتيل"),
    (r"(?:ال)?غاشمة?|(?:ال)?همجية?|(?:ال)?إجرامية?(?!\w)", ""),
]
def neutral(s):
    for a, b in NEUTRAL: s = re.sub(a, b, s)
    if s.startswith("طيران "): s = "ال" + s
    return re.sub(r"\s{2,}", " ", s).strip(" :،-")
def rss(q):
    u = "https://news.google.com/rss/search?" + urllib.parse.urlencode({"q": q, "hl": "ar", "gl": "SA", "ceid": "SA:ar"})
    req = urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0 (rqban-feed)"})
    return ET.fromstring(urllib.request.urlopen(req, timeout=25).read())
now = datetime.now(timezone.utc); items, seen = [], set()
for q in QS:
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
        src = SRC.get(src, src)
        if not title or len(title) < 25 or SKIP.search(title) or not KEY.search(title + " "): continue
        if HOU.search(src):
            if not STRIKE.search(title): continue
            title, src = neutral(title), HOU_LABEL
        try: t = parsedate_to_datetime(it.findtext("pubDate")).astimezone(timezone.utc)
        except Exception: continue
        if now - t > timedelta(hours=24): continue
        key = re.sub(r"\W", "", title)[:60]
        if key in seen: continue
        seen.add(key)
        items.append({"id": hashlib.sha1(key.encode()).hexdigest()[:12], "t": t.strftime("%Y-%m-%dT%H:%M:%SZ"),
                      "s": src[:40], "h": title[:200], "url": (it.findtext("link") or "").strip(), "u": 1 if URG.search(title) else 0})
items.sort(key=lambda x: x["t"], reverse=True)
items = items[:30]
if len(items) < 3:
    print("too few items; keep old"); sys.exit(0)
try: old = json.load(open(OUT, encoding="utf-8")).get("items", [])
except Exception: old = []
if [x["id"] for x in old] == [x["id"] for x in items]:
    print("no change"); sys.exit(0)
json.dump({"updated": now.strftime("%Y-%m-%dT%H:%M:%SZ"), "items": items}, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("saved", len(items), "urgent", sum(x["u"] for x in items))
