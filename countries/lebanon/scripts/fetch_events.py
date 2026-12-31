#!/usr/bin/env python3
"""Lebanon events: turns the trusted breaking news (breaking.json) into map events.
Honest by construction: an event is placed ONLY when the text names a place found in the gazetteer
(seed cities + the frozen OpenStreetMap list geo_lb.tsv) and that place lies inside Lebanon; an ambiguous
name (several distant places) is skipped, never guessed. Every position is a place centre with an uncertainty
ring (approx, km); nothing is drawn as a precise strike point. Unplaced items are only counted (audit)."""
import json, os, re, hashlib, math, sys
from datetime import datetime, timezone, timedelta
HERE = os.path.dirname(os.path.abspath(__file__))
KEEP_H, GV = 72, 68
_NORM = str.maketrans({"أ": "ا", "إ": "ا", "آ": "ا", "ى": "ي", "ة": "ه"})
def norm(x): return re.sub(r"[ً-ٰٟـ]", "", x).translate(_NORM)

TALK = re.compile(norm(r"^(?:\S+\s+){0,1}?(?:رئيس الوزراء|رئيس وزراء|رئيس الحكومة|رئيس حكومة|رئيس الجمهورية|رئيس جمهورية|الرئيس)\s+(?:اللبناني\S*\s+|لبنان\s+)?(?:بشأن|حول|عن)\s+[^:\n]{2,40}:|^(?:\S+\s+){0,1}?(?:النائب|النائبة|الوزير|الوزيرة|النائب السابق|الوزير السابق)\s+[^:\n]{2,60}:|أدان|أدانت|استنكر|استنكرت|ندد|ندّد|(?<![\w])(?:ل|لـ)\s*[\x22«“]?\s*(?:هنا بيروت|وهلق شو|MTV|LBCI|الجديد|الحدث|الجزيرة|العربية)\s*[\x22»”]?\s*:|^(?![^:]{0,30}?(?:مصدر|مصادر|معلومات|مراسل|مسؤول|مسؤولون|متحدث عسكري|الجيش))[^:]{0,60}?(?<![\w])لل(?:جزيرة|جزيره|حدث|عربية|عربيه|جديد)\s*:|أستاذ|محلل سياسي|خبير|باحث|(?:^|\s)(?:النائب|النائبة|الوزير|الوزيرة|المحامي|المفتي|البطريرك|المطران|الشيخ|السيد)\s+(?:\S+\s+){0,3}?(?:ل\S*|يقول|قال|يرى|يعتبر|يؤكد|يتهاون|يطالب)\b|^(?:\S+\s+){0,2}(?:باسيل|جعجع|بري|ميقاتي|قاسم|جنبلاط|الحريري|فرنجية|قبلان|الراعي|رعد|فضل الله|سلام|عون|مخزومي|الجميل|كنعان|محفوظ|محفوض|ضو|بدر)\s*(?:(?:ل|لـ)\S*(?:\s+\S+)?\s*)?:|^(?:\S+\s+){0,3}(?:رئيس الوزراء|رئيس الحكومة|رئيس الجمهورية|رئيس مجلس النواب|رئيس البرلمان|قائد الجيش|وزير\s+\S+)(?:\s+(?:اللبناني|اللبنانية|\S+)){0,2}\s*:|تبحث|يبحث|اجتمع|اجتمعوا|يجتمع|تجتمع|وزراء خارجية|يلتقي|التقى|تلتقي|(?<!ا)لقاء|اجتماع|يستقبل|استقبل|تستقبل|مباحثات|تدين|يدين|ندين|نستنكر|نندد|إدانة|يدعو|تدعو|يطالب|تطالب|ندوة|مؤتمر|يناقش|تناقش|اتصال هاتفي|سفير|سفيرة|محادثات|مفاوضات|تصريح|يرحب|ترحب|تنفي|ينفي|نفى|يزعم|تزعم|مزاعم"))
NOT_DRONE = re.compile(norm(r"مسير(?:ه|ة|ات)\s+(?:ل)?(?:مناصري|مناصرو|انصار|أنصار|اتباع|أتباع|ميليشيا|مليشيا)|مسيرة\s+(?:ب)?(?:ال)?(?:سيار|دراج|آلي|مركب|نار)\w*|مسيرة (?:حاشدة|جماهيرية|سلمية|احتجاجية|شعبية|راجلة|سيارات|دراجات|آليات|مركبات|نارية)|مسيرات (?:حاشدة|احتجاجية|سيارات|دراجات)|مسيرة\s+(?:في|ب)\s*(?:ال)?(?:شارع|شوارع|ساحة|ساحات)|مسيرة\s+(?:\S+\s+){0,5}?بمشاركة"))
REPORT_RX = re.compile(norm(r"استدعاء\w*|قضائي\w*|الهندسة المالية|ذكرى|تقرير|التقرير|تقارير|المحقق العدلي|محقق|يوجه التهم|التهم|اتهام|مدعي|التحقيق|تحقيق|قرار ظني|لائحة اتهام|محكمة|المحكمة|القضاء|قاض|دعوى|مذكرة توقيف|مذكرت(?:ا|ي|ين)\s+(?:ال)?توقيف|مذكرات\s+(?:ال)?توقيف|(?:قضية|القضية|ملف|خلفية)\s+(?:ال)?(?:انفجار|تفجير|مرفأ|المرفأ)|مطالعة|القرار\s+الاتهامي|(?:ال)?محامي\s+(?:العام\s+)?(?:ال)?تمييزي|(?:عند|بعد|قبل|منذ|يوم)\s+(?:ال)?(?:انفجار|تفجير)\s+(?:ال)?مرفأ|(?:ضحايا|شهداء|جريمة)\s+(?:ال)?(?:انفجار|تفجير)\s+(?:ال)?مرفأ|إخلاء\s+سبيل|اخلاء\s+سبيل|استجواب|ادعاء|النيابة"))
LIVE_RX = re.compile(norm(r"غارة|غارات|قصف|اشتباك|مسير|درون|يغلقون|يقطعون|قطعوا|متظاهر|احتجاج|مفرقعات|مناصر\w*|اتباع|انصار"))
RULES = [  # (type, regex): first match wins
    ("fire",  re.compile(norm(r"(?:اندلع|اندلاع|نشب|نشوب)\s+حريق|(?:اشتعال|اشتعلت|اشتعل)\s+(?:ال)?(?:نيران|النار|نار)\s+(?:في|ب)|(?:حريق|احتراق|حرق|احراق|إحراق|أحرق\w*|احرق\w*|يحرق\w*|اضرام|إضرام|تخريب|تحطيم|تكسير|اتلاف|إتلاف)\s+(?:\S+\s+){0,3}?(?:شقة|شقق|منزل|منازل|مبنى|بناية|سيارة|سيارات|آلية|محل|محلات|متجر|مطعم|مكتب|مقر|ممتلكات|خيمة|خيم|مركز|كنيسة|مسجد|مستودع|مصنع|مبان)"))),
    ("road",  re.compile(norm(r"(?:قطع|يقطع\w*|قطعوا|قطعت|اغلاق|إغلاق|غلق|يغلق\w*|اغلق\w*|أغلق\w*|مغلق\w*|مقطوع\w*|سد|يسد\w*|اقفال|إقفال|يقفل\w*|أقفل\w*|اقفل\w*|مقفل\w*)\s+(?:\S+\s+){0,6}?(?:ل|ب)?(?:المتن السريع|نهر الموت|ساحة|ساحه|مداخل|مدخل|منافذ|طريق|الطريق|طرق|الطرق|جسر|جسور|اوتوستراد|أوتوستراد|نفق|معبر|مسلك|شارع|شوارع|دوار|مستديرة|تقاطع)|(?:طريق|طرق|الطرق|جسر|جسور|اوتوستراد|أوتوستراد|نفق|معبر|شارع)\s+(?:\S+\s+){0,8}?(?:مقطوع\w*|مغلق\w*|قطع|اغلاق|إغلاق|اغلق\w*|أغلق\w*|يغلق\w*|قطعو\w*)"))),
    ("ord",   re.compile(norm(r"(?:قذائف|قذيفة|صواريخ|صاروخ|ذخائر|ذخيرة|الغام|ألغام|قنبلة|قنابل|رمانة|رمانات)\s+(?:\S+\s+){0,1}?(?:قديمة|غير منفجرة|من مخلفات)|تفجير\s+(?:\S+\s+){0,3}?(?:ل)?(?:رمانة|قنبلة|قذيفة|عبوة)\s+(?:\S+\s+){0,2}?(?:وجدت|عثر|غير منفجرة)|(?:عثر|العثور|يعثر|عثرت|ضبط|ضبطت|يضبط|كشف|يكشف|تفكيك|يفكك|فكك|فككت|اكتشاف)\s+(?:\S+\s+){0,4}?(?:قذائف|قذيفة|صواريخ|صاروخ|ذخائر|ذخيرة|عبوة|عبوات|متفجرات|اسلحة|أسلحة|RPG|قنابل|قنبلة|الغام|ألغام|لغم)"))),
    ("air",   re.compile(norm(r"سلاح\s+(?:ال)?جو\s+(?:ال)?(?:اسرائيلي\s+|إسرائيلي\s+)?(?:\S+\s+){0,1}?(?:قصف|يقصف|هاجم|يهاجم|شن|يشن|استهدف|يستهدف|ضرب|يضرب|اغار|أغار|يغير)|(?:(?:الجيش|جيش)\s+(?:ال)?(?:اسرائيلي|إسرائيلي)|(?<![\w])(?:اسرائيل|إسرائيل))\s+(?:\S+\s+){0,1}?(?:استهدف|يستهدف|تستهدف|استهدفت|هاجم|يهاجم|تهاجم|هاجمت|قصف|يقصف|تقصف|قصفت|ضرب|يضرب|تضرب|ضربت)\s+(?:\S+\s+){0,1}?(?:مستودع|مستودعات|منشأة|منشاة|منشآت|مخزن|مخازن|مصنع|مصانع)|(?<![\w])(?:و|ف)?(?:اغار)\w{0,3}\s+(?:\S+\s+){0,3}?على|(?<![\w])(?:يغير|تغير)\s+(?:مجدد\w*\s+)?على\s+(?:بلد|مواقع|موقع|منطق|قري|محيط|أطراف|اطراف|منزل|مبنى|مبان|تجمع|مخزن|مخازن|معسكر)|غارة|غارات|غارتان|غارتين|الطيران الحربي|قصف جوي|ضربة جوية|بغارة"))),
    ("drone", re.compile(norm(r"مسير|(?<![\w])(?:ال|و|ب)?درون|محلق(?:ة|ه|ات)(?![\w])|صاروخ|صواريخ|اعتراض|اعترض"))),
    ("blast", re.compile(norm(r"نسف|تفجير(?!\s+(?:المرفأ|مرفأ))\w*|(?:ي|ت|ن)?فجّ?ر(?:وا|ت)?\s+(?:\S+\s+){0,3}?[\x22“”]?(?:منزل|منازل|مبنى|مبان|بيوت|بيت|روبوت|جسر|عبوة|عبوات|مخزن|مستودع|نفق|مربع)"))),
    ("clash", re.compile(norm(r"(?:دبابة|دبابات|ميركافا)\s+(?:\S+\s+){0,3}?(?:تقصف|قصفت|يقصف|تستهدف|استهدفت|تطلق|أطلقت|اطلقت)(?![\w])"))),   # 26 Dec: 'دبابة إسرائيلية تقصف الخيام قرب المدافن': a tank firing is shelling, not a movement
    ("mov",   re.compile(norm(r"(?:دبابة|دبابات|ميركافا|آلية|آليات|جرافة|جرافات|دورية|دوريات|قوة|قوات|جنود|تحرك|تحركات|تقدم|توغل)\s+(?:\S+\s+){0,5}?(?:\S*اسرائيل\w*|الاحتلال)|(?:الجيش الاسرائيلي|قوة اسرائيلية|قوات اسرائيلية|جنود اسرائيل\w*|الاحتلال|(?<![\w])اسرائيل)\s+(?:\S+\s+){0,4}?(?:يتقدم|تقدم|يتوغل|توغل|تحرك|يتحرك|يقيم|اقام|يستحدث|يجرف|جرف|يمشط|تمشيط)"))),
    ("unrest", re.compile(norm(r"(?:بدء\s+|بدا\s+|يتواصل\s+)?(?:توافد|تجمع|احتشاد|تجمهر)\s+(?:\S+\s+){0,1}?(?:اتباع|أتباع|مناصري|انصار|أنصار|محتجين|متظاهرين)|(?:اتباع|أتباع|مناصر\w*|انصار|أنصار|محتج\w*|متظاهر\w*)\s+(?:\S+\s+){0,4}?(?:يعتدون|اعتدوا|يهاجمون|هاجموا)\s+على|(?<![\w])(?:إشكال|اشكال)\s+(?:أمني|امني|فردي|مسلح|في\s+منطقة|في\s+محيط|بين|عند|قرب)|(?:اتباع|أتباع|مناصر\w*|انصار|أنصار)\s+(?:\S+\s+){0,3}?(?:يرفضون|رفضوا|يمنعون|منعوا)\s+(?:تفتيش|دخول|مرور)\s+(?:ال)?(?:جيش|قوى|عناصر|دورية|دوريات)|(?:اتباع|مناصر\w*|انصار|أتباع|أنصار)[^.\n]{0,40}(?:يتوافدون|توافد|يتجمعون|يحتشدون|يتوجهون|التوجه|تجمع)|مسيرات?\s+(?:ل)?(?:مناصري|مناصرو|انصار|أنصار|اتباع|أتباع)"))),
    # 'تتجدد التحركات في محيط السراي الحكومي...' (street moves resume at a named spot)
    ("unrest", re.compile(norm(r"(?:تتجدد|تجددت|تجدد|عودة|استئناف|عادت)\s+(?:ال)?(?:تحركات|تحرك|التحركات)\s+(?:الشعبية\s+|الاحتجاجية\s+)?(?:في|امام|أمام|عند|قرب)"))),
    ("unrest", re.compile(norm(r"احتجاج|احتجاجات|محتج|(?:اتباع|أتباع|مناصر\w*|انصار|أنصار|محتج\w*|متظاهر\w*)\s+(?:\S+\s+){0,3}?(?:يلقون|ألقوا|القوا|يرمون|رموا|يرشقون|رشقوا)\s+(?:\S+\s+){0,1}?[\x22«“]?(?:قنبلة|قنابل|رمانة|رمانات|حجارة|الحجارة|زجاجات)|(?:يحرقون|أحرقوا|احرقوا|يضرمون|أضرموا|اضرموا)\s+(?:\S+\s+){0,2}?(?:ال)?(?:شجرة|شجره|اشجار|أشجار)|(?:يحرقون|يحرق|أحرقوا|احرقوا|حرق|إحراق|احراق)\s+(?:ال)?(?:صور|صورة|علم|أعلام|اعلام|مجسم|دمية)|مسيرة (?:ب|بال)?(?:حاشدة|احتجاجية|جماهيرية|شعبية|راجلة|سيارات|سيارة|دراجات|دراجة|آليات|مركبات|نارية)|مسيرة\s+(?:ب)?(?:ال)?(?:سيار|دراج|آلي|مركب)\w*|مسيرات (?:احتجاجية|سيارات|دراجات)|مسيرة\s+(?:في|ب)\s*(?:ال)?(?:شارع|شوارع|ساحة|ساحات)|موكب سيارات|قافلة سيارات|متظاهر|تظاهر|مظاهرة|مظاهرات|اعتصام|مفرقعات|قنبلة صوتية|قنابل صوتية|رصاص عشوائي|ألعاب نارية|العاب نارية|قطع (?:ال)?طر|يقطعون|قطعوا|قطع الطريق|مسيلة للدموع|مسيل للدموع|شغب|حرق (?:ال)?إطارات|احراق (?:ال)?اطارات|إحراق (?:ال)?إطارات|مواجهات"))),
    ("evac",  re.compile(norm(r"(?:تحذير|تحذيرا|تحذيرات|انذار|إنذار|انذارا|إنذارا|انذارات|إنذارات|يطلب|طلب|يدعو|دعا|يأمر|أمر|اوامر|أوامر|بلاغ)\s+(?:\S+\s+){0,3}?(?:ب|ل)?(?:ال)?(?:اخلاء|إخلاء)(?!\s+سبيل)|(?:ب|ل)?(?:ال)?(?:اخلاء|إخلاء)\s+(?:فوري\w*\s+)?(?:\S+\s+){0,2}?(?:سكان|مبنى|مبان|مباني|بلدة|بلدات|قرية|قرى|منازل|المنطقة|الحي)"))),
    ("clash", re.compile(norm(r"اشتباك|قصف مدفعي|مدفعي|قذائف|قذيفة|توغل|إطلاق نار|نسف|تفجير|إطلاق قذائف|انفجار|استهدف|يستهدف|تستهدف|استهداف"))),
    ("hum",   re.compile(norm(r"مساعدات|إغاثة|نزوح|نازحين|إجلاء|إخلاء"))),
    ("unrest", NOT_DRONE),   # 26 Dec: a march / car procession of supporters ('مسيرة لميليشيا "حزب الله" في مدينة صور') once not a drone is a protest
]
def _load_kinds():
    """extra event kinds (icon + rule) managed from the Lebanon dashboard (RQ_KINDS); also published for the map"""
    out = []
    try: reg = json.load(open(os.environ.get("RQ_KINDS") or os.path.join(HERE, "eventkinds.json"), encoding="utf-8"))
    except Exception: reg = {"kinds": []}
    for k in reg.get("kinds", []):
        try:
            if k.get("on", True) and k.get("key") and k.get("rx"):
                out.append((k["key"], re.compile(k["rx"]), re.compile(k["need"]) if k.get("need") else None, re.compile(k["not"]) if k.get("not") else None))
        except re.error: pass
    try:
        data = json.dumps(reg, ensure_ascii=False, indent=1)
        if not os.path.isfile("eventkinds.json") or open("eventkinds.json", encoding="utf-8").read() != data: open("eventkinds.json", "w", encoding="utf-8").write(data)
    except OSError: pass
    return out
EXT_KINDS = _load_kinds()
WEATHER_CLOSE = re.compile(norm(r"(?:بسبب|جراء|نتيجة|بفعل|لـ?)\s*(?:\S+\s+){0,2}?(?:ال)?(?:ثلوج|ثلج|العاصفة|عاصفة|السيول|سيول|الأمطار|أمطار|امطار|الضباب|ضباب|الجليد|جليد|انهيار|الانهيار|تساقط)"))
NONSEC = re.compile(norm(r"الهندسة المالية|مصرف لبنان|حاكم المصرف|المصارف|الودائع|المودعين"))   # financial / banking files: not a map subject at all
# a weapon named only as what a targeted site makes or stores ('sites for manufacturing missiles') is not a missile / drone attack
WEAPON_SITE = re.compile(norm(r"(?:تصنيع|لتصنيع|انتاج|لانتاج|مخزن|مخازن|لتخزين|تخزين|مستودع\w*|منصة|منصات|ورشة|ورش|مصنع|مصانع)\s+(?:\S+\s+){0,1}?[\x22“”]?(?:ال)?(?:صواريخ|صاروخ|مسيرات|مسيرة)"))
# the reporter / outlet a report is attributed to ('مراسلة الحدث:', 'مصادر الجديد:') is never the place of the incident
ATTRIB = re.compile(r"^\s*(?:\S+\s+){0,1}?(?:مراسل|مراسله|مراسلة|مصادر|موفد|موفده|موفدة|مندوب|مندوبه|مندوبة)\s+[^:\n]{1,30}:")
REL_DIR = re.compile(r"(?<![\w])(?:الى\s+)?(?:شمال|جنوب|شرق|غرب)ي?\s+(?:العاصمه\s+|مدينه\s+)?\S+|(?<![\w])(?:في\s+|ب)اتجاه\s+(?:العاصمه\s+|مدينه\s+)?\S+")   # 'قطع أوتوستراد الناعمة… في اتجاه بيروت': the direction of traffic is not where it happens
# the Israeli army's own statement 'we struck sites / depots / infrastructure ...' deep in Lebanon is an air strike, not a clash
# (a ground move, artillery or a drone named in the same text keeps its own kind)
ISR_HIT_HOME = re.compile(norm(r"(?:استهداف|غارة|ضربة)\s+(?:جوي\w*\s+)?(?:إسرائيلي\w*|اسرائيلي\w*|معادي\w*)\s+(?:\S+\s+){0,1}?(?:ل|على\s+)(?:ال)?(?:شقة|شقه|منزل|مبنى|بناية|سيارة|سياره|دراجة|مكتب)"))   # 26 Dec: 'استهداف إسرائيلي لشقة سكنية في دوحة الحص': a strike from the air, not a clash
OP_EXPLAIN = re.compile(norm(r"(?:تكشف|كشفت|يكشف|كشف|تعلن|يعلن|أعلنت|اعلنت)\s+(?:عن\s+)?(?:هوية|اسم|هويه)|(?:في\s+)?حالة\s+(?:تأهب|تاهب|استنفار|الاستنفار|التأهب)|(?:رفع|ترفع|يرفع)\s+(?:حالة\s+)?(?:التأهب|الجاهزية|الاستنفار)|تأهب\s+قصوى|(?:الاستهدافات|الاستهداف|الغارات|الغارة|الضربات|الضربة|الهجوم|الهجمات|العملية|عملية الاغتيال)\s+(?:\S+\s+){0,4}?(?:جاءت|جاء|تمت|تم|نفذت|نفذ)\s+(?:\S+\s+){0,1}?(?:استنادا|استناداً|بناء|بناءً|ردا|رداً|بذخائر|بقرار|بعد توفر)"))   # 26 Dec: 'مسؤول عسكري إسرائيلي: الاستهدافات في لبنان وغزة اليوم جاءت استنادا إلى فرصة عملياتية': how a strike was decided, not a strike
OP_NOTICE = re.compile(norm(r"(?:جرى|تم|قد)\s+(?:إبلاغ|ابلاغ|إخطار|اخطار|إطلاع|اطلاع|تنسيق|إعلام)\s+(?:\S+\s+){0,3}?(?:مسبقا|مسبقاً|سلفا|قبل)?\s*(?:ب|عن|حول)?(?:ال)?(?:عملية|العملية|الهجوم|الغارة|الضربة)"))   # 26 Dec: 'إعلام إسرائيلي: جرى إبلاغ الأميركيين مسبقا بعملية الاستهداف في جبل لبنان': background on a strike already on the map
ISR_TARGETED = re.compile(norm(r"(?:الجيش الإسرائيلي|جيش الاحتلال|المتحدث باسم الجيش الإسرائيلي|أدرعي|سلاح الجو)[^\n]{0,40}?(?:استهداف|استهدف|استهدفنا|يستهدف|تستهدف|استهدفت|هاجمنا|هاجم|يهاجم|مهاجمة|اغتيال|اغتلنا|يغتال|قصفنا|ضربنا|قضينا على)\s+(?:\S+\s+){0,1}?(?:مسؤول\w*|قيادي\w*|القيادي|عنصر\w*|إرهابي\w*|ارهابي\w*|قائد\w*|القائد|رئيس|نائب|أمين|امين)(?![\w])"))   # 26 Dec: 'الجيش الإسرائيلي: استهداف مسؤول في حزب الله قرب دوحة الحص': a targeted killing from the air, not a clash
ISR_STRIKE = re.compile(norm(r"(?:الجيش الإسرائيلي|جيش الاحتلال|المتحدث باسم الجيش الإسرائيلي|أدرعي)(?:[^:\n]{0,40}:\s*(?:\S+\s+){0,2}?(?:استهدفنا|هاجمنا|ضربنا|قصفنا|أغرنا|دمرنا)|\s+(?:يعلن|أعلن|تعلن)\s+(?:عن\s+)?(?:مهاجمة|استهداف|ضرب|قصف))\s+(?:\S+\s+){0,6}?(?:مواقع|موقع|بنى تحتية|بنية تحتية|مخازن|مخزن|مستودع\w*|منصات|منصة|مقر\w*|مباني|مبنى|أهداف|هدف)"))
ISR_GROUND = re.compile(norm(r"مدفعي|قذائف|قذيفة|توغل|قوة|قوات|جنود|دبابة|دبابات|اشتباك|مسير|درون"))
def strip_attrib(t): return ATTRIB.sub(" ", t, count=1)
from boom import heard_only, absorb_booms
# a protest announced / still to come ('قبيل الوقفة الاحتجاجية التي ينظمها…', 'قبل التظاهرة') is not unrest on the ground yet
PRE_PROTEST = re.compile(norm(r"(?:قبيل|قبل|استعدادا ل|تحضيرا ل)\s*(?:\S+\s+){0,1}?\S*(?:احتجاج|تظاهر|مظاهر|وقف|اعتصام|تحرك)\S*(?:\s+\S+){0,4}"))
# 'بعد قطع طريق الكوستا برافا... تكدس للنفايات في بيروت': a leading 'after X' clause is the background; the story is what follows
AFTER_BG = re.compile(r"^\s*(?:و)?بعد\s+[^\n]{3,80}?(?:\.{2,}|…|،|:)\s*")
# an analysis / opinion headline about strikes ('غارات البقاع... رسائل آيزنكوت إلى الداخل') is not a new strike
ANALYSIS = re.compile(norm(r"(?<![\w])(?:رسائل|رسالة|دلالات|أبعاد|ابعاد|قراءة في|خلفيات|ما وراء|ماذا وراء|تداعيات|كواليس|سيناريوهات|إلى الواجهة|الى الواجهة)(?![\w])"))
ANALYSIS_LIVE = re.compile(norm(r"تستهدف|يستهدف|استهدفت|استهدف|تضرب|ضربت|اغارت|أغارت|على بلدة|على منطقة|على محيط|سقوط|قتلى|شهداء|جرحى|إصابة|اصابة"))
# 'هدوء حذر في بيروت بعد ليلة من الاحتجاجات': a calm report, not an incident
PORT_CASE = re.compile(norm(r"(?:قرار|القرار|قضية|القضية|ملف|ضحايا|جريمة|أهالي|اهالي|محاكمة)\s+(?:ال)?(?:انفجار|تفجير)\s+بيروت|(?:انفجار|تفجير)\s+(?:ال)?مرفأ|(?:قضية|القضية|ملف)\s+(?:ال)?مرفأ|نيترات|النيترات|البيطار|(?<![\d٠-٩])[٤4]\s+آب"))   # the 2020 port-blast CASE: its news is court news in Beirut
PORT_LIVE = re.compile(norm(r"غارة|غارات|قصف|اشتباك|مسير|درون|الآن|منذ قليل|حاليا"))
VENUE_STMT = re.compile(norm(r"^(?:\S+\s+){1,3}?من\s+(?:قصر\s+)?(?:السرايا|السراي|بعبدا|عين التينة|معراب|بيت الوسط|كليمنصو|الصيفي|ميرنا الشالوحي|ساحة النجمة|بكركي|دار الفتوى)\s*:"))
PARTY_STMT = re.compile(norm(r"^(?:حزب\s+)?(?:الكتائب|الكتائب اللبنانية|القوات اللبنانية|التيار الوطني الحر|حركة أمل|تيار المستقبل|الحزب التقدمي الاشتراكي|الحزب الشيوعي)\s*:"))
MARCH_NOW = re.compile(norm(r"(?:مناصر\w*|أنصار|انصار|أتباع|اتباع|محتجون|المحتجون)\s+(?:\S+\s+){0,3}?(?:يحرقون|أحرقوا|احرقوا)\s+(?:ال)?(?:صور|صورة|علم|أعلام|اعلام|مجسم|دمية)|(?:مناصر\w*|أنصار|انصار|أتباع|اتباع)\s+(?:\S+\s+){0,4}?مسير(?:ة|ات)\s+(?:ب|بال)?(?:سيار|دراج|راجل|حاشد|آلي|مركب)\w*|مسير(?:ة|ات)\s+(?:ب|بال)?(?:سيار|دراج|راجل|حاشد|آلي|مركب)\w*\s+(?:\S+\s+){0,4}?(?:ل|من)?(?:مناصري|مناصرو|أنصار|انصار|أتباع|اتباع|المحتجين|محتجين)"))
FUT_STMT = re.compile(norm(r"^[^:]{2,40}:\s*(?:لن|سوف|سن(?:عمل|واصل|رد|قوم|ستمر))\s"))
PLANNED = re.compile(norm(r"^(?:\S+\s+){0,4}?(?:من\s+)?(?:المرتقب|المتوقع|المقرر)\s+(?:أن|ان)\s"))
CALM = re.compile(norm(r"^(?:\S+\s+){0,3}?(?:(?:هدوء|الهدوء)\s+(?:حذر|تام|يسود|نسبي|يخيم)|(?:عودة|عاد|يعود|تعود)\s+(?:ال)?هدوء)"))   # 'عودة الهدوء إلى الكولا بعد توتر': a calm report, not an incident
# a party's source speaking to an outlet ('مصدر رفيع في حزب الله للLBCI: …') is a statement, not an incident
PARTY_SRC = re.compile(norm(r"^(?:\S+\s+){0,3}?(?:في|من)\s+(?:حزب الله|حركة امل|حركة أمل|التيار الوطني الحر|القوات اللبنانية|الحزب)\s*[^:\n]{0,15}:"))
LIVE_GATHER = re.compile(norm(r"(?:اتباع|أتباع|مناصر\w*|انصار|أنصار|محتج\w*|متظاهر\w*)\s+(?:\S+\s+){0,3}?(?:يتجمعون|يحتشدون|يتوافدون|احتشدوا|تجمعوا|توافدوا|يعتصمون)\s+(?:\S+\s+){0,2}?(?:في|امام|أمام|عند|قرب|بمحيط|محيط)"))
FUTURE_PROTEST = re.compile(norm(r"(?:تظاهرة|التظاهرة|تظاهرات|اعتصام|الاعتصام|مسيرة|المسيرة|تجمع|التجمع|تحرك|التحرك)\s+(?:يوم\s+)?(?:الأحد|الاحد|الاثنين|الإثنين|الثلاثاء|الأربعاء|الاربعاء|الخميس|الجمعة|السبت|غدا|غداً|المقبل|المقبلة|المرتقب|المرتقبة|المقرر|المقررة)(?!\w)"))
CAUSE_CLAUSE = re.compile(norm(r"(?:بسبب|جراء|نتيجة|بفعل)\s+(?:استمرار\s+)?(?:قطع|اغلاق|إغلاق|إقفال|اقفال)\s+(?:\S+\s+){0,8}?(?:الطرقات|الطرق|طرق|طريق|الطريق)(?:\s+\S+){0,6}"))
PAST_FOOTAGE = re.compile(norm(r"(?:أظهر|اظهر|يظهر|تظهر|أظهرت|اظهرت|يوثق|توثق|وثق)\s+(?:مقطع|مقاطع|فيديو|صور|مشاهد|لقطات)\S*\s+(?:\S+\s+){0,12}?(?:التي|الذي)\s+(?:دارت|جرت|شهدتها|شهدها|حصلت|وقعت)"))
# a clip of something already reported: 'بالفيديو: تفجير قنبلة بالقرب من السراي' / 'نشرت قوى الأمن مقطع فيديو يوثق لحظة تفجير…' (the disposal of the night before)
ANTICIPATE = re.compile(norm(r"(?<![\w])(?:يلوح|يلوحون|لوح|لوحت|تلوح|يهدد|يهددون|هدد|هددت|تهدد|يتوعد|توعد)\s+(?:\S+\s+){0,1}?(?:ب|با)?(?:قطع|إغلاق|اغلاق|إقفال|اقفال|ال?تصعيد)|(?<![\w])(?:يتحسب|تتحسب|يتحسبون|تحسبا|تحسباً|خشية|تخوفا|تخوفاً|يتخوف|تتخوف)\s+(?:من\s+)?(?:\S+\s+){0,1}?(?:ل|ال|لل)?(?:قطع|إقفال|اقفال|إغلاق|اغلاق|تحركات|تحرك|احتجاجات|تظاهرات)"))
REOPEN = re.compile(norm(r"(?:(?:اتباع|أتباع|انصار|أنصار|مناصرو|مناصري)\s+(?:\S+\s+){0,3}?(?:يغادرون|غادروا|ينسحبون|انسحبوا)\s+(?:من\s+)?(?:طريق|الطريق|طرق|ساحة|محيط|مداخل))|(?<![\w])(?:ل|و|ف)?(?:نعلق|يعلق|تعلق|علق|علقت|تعليق|إنهاء|انهاء|ننهي|أنهى|انهى|أنهوا|انهوا|ينهون|فض|فك)\s+(?:\S+\s+){0,4}?(?:اعتصام\w*|الاعتصام|التحركات|تحركاتنا|الاحتجاجات|احتجاجاتنا)|(?<![\w])(?:يعيد|يعيدون|تعيد|أعاد|اعاد|أعادت|اعادت|إعادة|اعادة|أعيد|اعيد)\s+(?:\S+\s+){0,1}?فتح|(?<![\w])(?:فتح|يفتح|يفتحون|فتحت|افتتاح)\s+(?:ال)?(?:طريق|طرق|طرقات|اوتوستراد|أوتوستراد|جسر|السير)"))
ROAD_NOW = re.compile(norm(r"(?<![\w])(?:ت|ي)(?:قطع|قفل|غلق|سد)(?:ون)?\s"))
CLIP = re.compile(norm(r"^\s*(?:بالفيديو|بالصور|بالصورة|فيديو|صور)\s*[:\-–]|(?:نشرت|تنشر|نشر|ينشر)\s+(?:\S+\s+){0,4}?(?:مقطع|مقاطع|فيديو|صور|لقطات|مشاهد)"))
CELEB_FIRE = re.compile(norm(r"(?:إطلاق|اطلاق)\s+(?:ال)?(?:نار|رصاص)\s+(?:\S+\s+){0,3}?(?:عند|خلال|مع|اثناء|أثناء|ابتهاجا|احتفالا)\s+(?:بدء\s+|بداية\s+|انتهاء\s+)?(?:ال)?(?:كلمة|خطاب|إطلالة|اطلالة|اعلان|إعلان|كلمه)"))
ISR_SWEEP = re.compile(norm(r"(?:تمشيط|عمليه تمشيط|عملية تمشيط)\s+(?:\S+\s+){0,2}?(?:اسرائيلي\w*|إسرائيلي\w*|معاد|معادي|للجيش الاسرائيلي|للاحتلال)|(?:عمليه|عملية)\s+تمشيط\s+(?:جديد\w*\s+|واسع\w*\s+)?(?:بالأسلحة|بالاسلحة|بالرشاشات|بالرشاش)\w*\s+(?:\S+\s+){0,2}?(?:في|على|ب)\s*(?:بلدة|أطراف|اطراف|محيط|منطقة)"))   # 'عملية تمشيط جديدة بالأسلحة الرشاشة في بلدة الخيام': a machine-gun sweep of a border village is the Israeli army even unnamed
UNIT_NAME = re.compile(norm(r"(?:خبير|خبراء)\s+(?:ال)?متفجرات(?:\s+(?:من|في|تابع\w*\s+ل)\s*(?:وحدة\s+)?(?:ال)?شرطة\s+(?:ال)?قضائية)?"))
TUNNEL_DEMO = re.compile(norm(r"(?:تدمير|دمر|دمرنا|دمرت|يدمر|هدم|هدمت|نسف|نسفت|تفجير|فجر|فجرت)\s+(?:\S+\s+){0,8}?(?:\d+\s+)?(?:نفق|أنفاق|انفاق|الأنفاق|الانفاق|مسارات تحت الأرض|مسارات تحت الارض)"))
NO_HARM = re.compile(norm(r"^(?:[^:]{0,40}:\s*)?(?:لا|لم\s+(?:تسجل|يسجل|تسفر|يسفر)\s+(?:عن\s+)?(?:اي|أي)?)\s*(?:شهداء|شهيد|ضحايا|إصابات|اصابات|جرحى|قتلى|خسائر)"))
STMT_1P = re.compile(norm(r"(?:تدابير|اجراءات|إجراءات|عمليات|مداهمات|حملة|حملات)\s+(?:أمنية|امنية|دهم)?\s*(?:\S+\s+){0,2}?(?:في|ب)\s*(?:ال)?(?:بقاع|شمال|جنوب|بيروت|جبل)\S*\s*(?:و\s*(?:ال)?(?:بقاع|شمال|جنوب|بيروت|جبل)\S*\s*){1,4}|(?:يعلن|نعلن|أعلن|اعلن|أعلنت|اعلنت|تعلن)\s+(?:عن\s+)?(?:تعليق|وقف|إنهاء|انهاء|استئناف)\s+(?:جميع\s+|كل\s+)?(?:ال)?تحرك|^[^:]{3,90}:\s*(?:نرحب|نؤكد|ندين|نستنكر|نطالب|ندعو|نشدد|نأمل|نعرب)\s|^[^:]{0,60}(?:سفارة|سفارات|السفير|سفير)\s[^:]{0,60}:"))
RETRO = re.compile(norm(r"^بعد\s+(?:\S+\s+){1,4}?(?:امس|أمس)(?![\w])"))
TV_SHOW = re.compile(norm(r"(?:على طاولة|ضيف|ضيوف|في حلقة|حلقة الليلة|الليلة في|عبر برنامج|في برنامج|ببرنامج)\s+[\x22«“]|(?:برنامج|حلقة)\s+[\x22«“][^\x22»”]{2,40}[\x22»”]\s+(?:مع|الليلة|عند|عبر)"))
def kind(t):
    if re.search(norm(r"(?:ال)?(?:حافلة|حافله|باص|شاحنة|شاحنه|سيارة|سياره)\s+(?:السورية\s+)?(?:ال)?مستهدف|(?:بعد|إثر|اثر|عقب)\s+(?:ال)?استهداف\s+(?:ال)?(?:حافلة|حافله|باص|شاحنة|شاحنه|سيارة|سياره)"), norm(t)) and re.search(norm(r"الكشف|كشف\s+(?:ال)?أولي|تحقيق|التحقيق|استجواب|أظهر|اظهر|تبين|لم\s+(?:ت|ي)عثر|الموقوف|موقوف|أوقف|اوقف"), norm(t)): return None   # 30 Dec: 'الكشف الأولي أظهر عدم وجود أسلحة أو ذخائر داخل الحافلة المستهدفة في طرابلس': the inquiry after a strike already on the map
    if re.search(norm(r"(?:التي|الذي)\s+(?:تم|جرى)\s+(?:استهداف|قصف)\w*"), norm(t)) and not re.search(norm(r"(?:غارة|غاره|غارات|مسيرة|مسيره)\s+(?:\S+\s+){0,2}?(?:جديد|ثاني|أخرى|اخرى)"), norm(t)): return None   # 30 Dec: 'الجيش الإسرائيلي: شحنة الأسلحة التي تم استهدافها شمالي لبنان نقلت بمركبة مدنية' describes a strike already reported
    if re.search(norm(r"(?:ال)?(?:استهداف|غارة|غاره|ضربة|ضربه|هجوم)\s+(?:هو|هي)\s+(?:ال)?(?:أول|اول|أولى|اولى)|ما\s+يعني\s+(?:أن|ان)\s"), norm(t)): return None   # 30 Dec: 'مصادر MTV: الاستهداف هو الأول بهذا العمق منذ حرب 2026 ما يعني أن تل أبيب وسعت نطاق الاستهداف…': analysis of a strike, not one
    if re.search(norm(r"(?:جميع|كل|كافة)\s+(?:ال)?(?:طرقات|طرق)\s+(?:\S+\s+){0,2}?(?:سالكة|سالكه|مفتوحة|اعيد\s+فتح|أعيد\s+فتح)|(?:اصبحت|أصبحت|باتت|عادت)\s+(?:كل|جميع)\s+(?:ال)?(?:طرقات|طرق)\s+سالك"), norm(t)) and not re.search(norm(r"باستثناء|ما\s+عدا|(?<![\w])عدا\s|إلا\s|الا\s"), norm(t)): return None   # 30 Dec: 'جميع طرقات بيروت سالكة بعد مغادرة المتظاهرين': the end of a closure, not a new incident
    if re.search(norm(r"(?:انفجار|انفجارات)\s+(?:ال\S+|حي\s+\S+|بيروت)"), norm(t)) and re.search(norm(r"(?:نجم|نتج|ناجم|ناتج)\w*\s+عن|تسبب\w*\s+(?:ب|في)|(?:ي|ت)شتبه|يرجح|ترجح|(?:خلف|وراء)\s+(?:ال)?انفجار"), norm(t)): return None   # 29 Dec: 'مصادر إسرائيلية لقناة كان: انفجار الضاحية الجنوبية نجم عن اشتعال مواد' / 'حزب الله يشتبه بعمل تخريبي… تسبب بانفجارات حي ماضي' explain an earlier blast
    if re.search(norm(r"(?:ال)?انفجار\w*\s+(?:الذي|التي)\s+(?:وقع|وقعت|حدث|حدثت|دوى|دوت|هز|هزت)"), norm(t)): return None   # 29 Dec: 'هيئة البث الإسرائيلية: الانفجار الذي وقع في بيروت حدث داخل مصنع لإنتاج المسيرات' explains an earlier blast
    if re.search(norm(r"انفجار\w*\s+(?:\S+\s+){0,3}?(?:نجم|نتج|ناجم|ناتج)\w*\s+عن"), norm(t)) and re.search(norm(r"نقلا\s+عن|مصادر\s+استخبار|استخبارات\w*|فرضي\w*|تحقيق\w*|ترجح|يرجح"), norm(t)): return None   # 29 Dec: 'فوكس نيوز نقلا عن مصادر استخباراتية: انفجار الضاحية نجم عن خلل مرتبط بالذخائر' explains an earlier blast
    if re.search(norm(r"(?:مواقف|موقف|تصريحات)\s+(?:جديد\w*\s+)?(?:لل|ل|من|عن)\S*"), norm(t)) and re.match(norm(r"^\s*(?:عن|حول|بشأن)\s"), norm(t)): return None   # 29 Dec: 'عن انفجارات الضاحية وإغلاق مداخل المطار.. مواقف جديدة للكتائب' is a statement round-up
    if re.search(norm(r"(?:الشقة|الشقه|المبنى|المبني|المنزل|السيارة|السياره|الموقع)\s+(?:التي|الذي)\s+(?:استهدف|استهدفت|اغتيل|قتل|قصف)\w*\s+فيه"), norm(t)): return None   # 29 Dec: 'محمد شرف كان شارك في حفلة خطوبة قبل… توجهه إلى الشقة التي استهدف فيها في دوحة الحص' is background of an earlier strike
    if re.search(norm(r"(?:موقع|مكان|منطقة)\s+(?:ال)?انفجار|التي\s+حصل\s+فيها\s+(?:ال)?انفجار"), norm(t)) and re.search(norm(r"فوج\s+الهندسة|الخبير|خبير\s+(?:ال)?متفجرات|الكشف|لم\s+يتمكن|يمنع|منع\w*\s+(?:من\s+)?(?:الدخول|دخول)|طوق\w*\s+أمني|تحقيق|مخابرات|(?<![\w])(?:دخل|دخلت|دخول|وصل|وصلت|عاين|عاينت|زار|زارت)\s"), norm(t)): return None   # 30 Dec: 'مخابرات الجيش دخلت إلى موقع الانفجار في حي ماضي'. 29 Dec: 'فوج الهندسة… لم يتمكن من الدخول إلى موقع الانفجار في حي ماضي' follows up the 28 Dec blast; not a new one
    if re.search(norm(r"(?:الذي|التي)\s+(?:يقول|تقول|قال|قالت|يزعم|تزعم)\s+(?:\S+\s+){0,3}?(?:إنه|انه|إنها|انها)\s+سبب|مقفل\w*\s+منذ\s+\d{4}"), norm(t)): return None   # 29 Dec: 'مصنع الأحذية الذي يقول حزب الله إنه سبب انفجار الضاحية مقفل منذ 2024' disputes a cause; no new incident
    if re.search(norm(r"دائرة\s+(?:ال)?تساؤلات|ملف(?:ان|ين)\s+(?:ي|ت)ضع|(?:قراءة|تحليل)\s+في\s"), norm(t)): return None   # 28 Dec: 'انفجار حي ماضي ومطار بيروت... ملفان يضعان الحزب في دائرة التساؤلات' is analysis
    t = re.sub(r"(?:على خلفية|في ظل|بسبب)\s+(?:أزمة|ازمة)\s+(?:إقفال|اقفال|قطع|إغلاق|اغلاق)[^.]*", " ", t)   # 28 Dec: 'مبادرة… مطار دمشق… على خلفية أزمة إقفال طريق المطار': the closure is background, not a new one
    if CALM.search(norm(t)) or PARTY_SRC.search(norm(t)): return None
    if TUNNEL_DEMO.search(norm(t)) and not re.search(norm(r"(?:مسؤول|متحدث|المتحدث)\S*\s+(?:\S+\s+){0,3}?:"), norm(t)[:60]): return "blast"   # 'الجيش الإسرائيلي: دمرنا… بنية تحتية تضم 5 أنفاق… في أودية زبقين': a demolition, not an air strike nor a document
    if OP_NOTICE.search(norm(t)) or OP_EXPLAIN.search(norm(t)): return None
    if re.search(norm(r"(?:ال)?(?:قنبلة|قنبله|العبوة|عبوة|الصاروخ|المسيرة|المسيره|القذيفة)\s+(?:التي|الذي)\s+(?:ألقا|القا|ألقي|القي|أطلق|اطلق|استهدف|سقط|انفجر)\w*[^.:]{0,60}?\s(?:هي|هو|كانت|كان)\s"), norm(t)): return None   # 28 Dec: 'القنبلة التي ألقاها محتجون على قوات الأمن في الحمرا هي قنبلة حربية': identifies what was used in last night's incident, not a new one
    if re.search(norm(r"انفجار|إنفجار"), norm(t)) and NOT_STRIKE.search(norm(t)): return "boom"
    if NOT_STRIKE.search(norm(t)): return None
    if re.search(norm(r"(?:الطريق|طريق|الطرقات)\s+(?:\S+\s+){0,5}?تعرض\w*\s+(?:لل|ل)?(?:إقفال|اقفال|قطع|إغلاق|اغلاق)|(?:ألقى|القى|ألقوا|القوا|أشعل\w*|اشعل\w*)\s+(?:\S+\s+){0,9}?إطارات\s+مشتعلة\s+(?:\S+\s+){0,1}?(?:على|في|وسط)\s+(?:ال)?(?:طريق|اوتوستراد|أوتوستراد)"), norm(t)): return "road"   # 29 Dec: 'الطريق قرب الفوروم دو بيروت تعرضت للإقفال' / 'ألقى أشخاص… إطارات مشتعلة على الطريق بالقرب من فوروم دو بيروت' were closures with no marker   # 28 Dec: 'القناة 12 عن مصدر عسكري: لم تكن هناك غارة للجيش الإسرائيلي في منطقة بيروت' is a denial, not a strike
    if re.search(norm(r"انفجار|إنفجار"), norm(t)) and re.search(norm(r"دون\s+تحديد\s+(?:مصدر|سبب)\w*|مجهول\w*\s+(?:المصدر|السبب)|(?:موقع|مكان)\s+(?:ال)?انفجار|(?:سيارة|سيارات)\s+مفخخ\w*|بعد\s+(?:ال)?انفجار|(?:لحظة|لحظات)\s+(?:ال)?انفجار|إخماد|اخماد"), norm(t)) and not re.search(norm(r"غارة|غارات|استهدف|قصف|اشتباك|مواجه"), norm(t)): return "boom"   # 28 Dec: 'انفجارات ضخمة بحي ماضي… دون تحديد مصدرها' / 'فيديو لانتشار الدفاع المدني… في موقع الانفجار' were 'clash'
    if re.search(norm(r"سيناريو|قد\s+(?:يشمل|تشمل)|(?:يحضر|تحضر|يحضرون)\s+(?:ل|إلى|الى)"), norm(t)) and re.search(norm(r"إقفال|اقفال|قطع|إغلاق|اغلاق"), norm(t)): return None   # 28 Dec: 'حزب الله يحضر لسيناريو تصعيدي… قد يشمل العودة إلى إقفال طريق المطار' is a possibility, not a closure   # 28 Dec: 'إنفجار في حي ماضي… الموسوي: ناجم عن حريق في معمل للأحذية لا عن غارات' is the explosion, said NOT to be a strike
    if re.search(norm(r"يدحض|تدحض|ادعاءات|ادعاءاته|ادعاءاتها|لا استخدام عسكري|ليس لها أي استخدام"), norm(t)): return None   # 27 Dec: 'الجيش اللبناني: المباني التي استهدفتها اعتداءات إسرائيل… لا استخدام عسكريا لها ما يدحض ادعاءاتها': a rebuttal, not an incident
    if re.search(norm(r"(?:الاحتلال|الجيش)\s+(?:ال)?(?:إسرائيلي|اسرائيلي)\s+(?:\S+\s+){0,1}?(?:استهدف|قصف|دمر|يستهدف)\s+(?:\S+\s+){0,1}?(?:منازل|منزل|مبنى|مباني|مبان|شقة|شقق)"), norm(t)): return "air"   # 27 Dec: 'الاحتلال الإسرائيلي استهدف منازل سكنية… في النبي شيت': the air strike
    if re.search(norm(r"(?:استهداف|قصف|تدمير|غارة على)\s+(?:ال)?(?:مبنى|المبنى|مبان|منزل|المنزل)\s+(?:ال)?(?:مهدد|المهدد|المستهدف بالإنذار|المنذر)"), norm(t)): return "air"   # 27 Dec: 'لحظة استهداف المبنى المهدد في النبي شيت': the strike on the building the army had warned
    if re.match(norm(r"^\s*(?:(?:الرئيس|الرئيسان|الرئيسين|رئيسا)\s+(?:اللبناني\s+)?)?(?:جوزيف\s+)?(?:عون|سلام|نواف سلام|بري|نبيه بري)(?:\s+و\s*(?:عون|سلام|بري))?\s*:"), norm(t)): return None   # 27 Dec: 'عون وسلام: قطع الطرق المؤدية إلى مطار رفيق الحريري اعتداء على حق التنقل': a statement, not a closure
    if ISR_HIT_HOME.search(norm(t)) and not FUT_STMT.search(norm(t)): return "air"
    if ISR_TARGETED.search(norm(t)) and not FUT_STMT.search(norm(t)): return "air"
    if NO_HARM.search(norm(t)): return None   # 'لا شهداء ولا جرحى جراء الغارات الإسرائيلية على البقاع اليوم': a follow-up on strikes already on the map
    if TV_SHOW.search(norm(t)): return None
    if STMT_1P.search(norm(t)) or RETRO.search(norm(t)): return None   # 'بيان مشترك من سفارات…: نرحب بالخطوات…' / 'بعد تحركات حزب الله أمس.. سحابة سوداء…': a statement, a look back   # 'القرار الاتهامي… على طاولة "الأربعا بنص الجمعة" مع رياض قبيسي': a programme's topic, not news
    if ANALYSIS.search(re.sub(norm(r"رسال(?:ة|ه)\s+(?:مباشر(?:ة|ه)|على الهواء)|رسالته المباشرة"), " ", norm(t))) and not ANALYSIS_LIVE.search(norm(t)): return None   # 'أثناء تقديم رسالة مباشرة على الهواء' is a live broadcast, not 'رسائل' (messages) of an analysis
    m = AFTER_BG.match(t)
    if m and len(t) - m.end() >= 10: t = t[m.end():]
    raw = t; t = UNIT_NAME.sub(" ", norm(t))   # 'خبير متفجرات من وحدة الشرطة القضائية فجّر قنبلة ألقاها محتجون': a unit's name is not a report or a statement
    if NONSEC.search(t): return None
    if FUT_STMT.search(t): return None   # 'آيزنكوت: لن نستعجل في سحب القوات الاسرائيلية من غزة أو لبنان': an official's stated intention, not an incident
    if VENUE_STMT.search(t) or PARTY_STMT.search(t): return None   # 'البعريني من السرايا: نؤكد…', 'الكتائب: القرار الاتهامي… خطوة': a politician / party speaking, not an incident
    if PLANNED.search(t) and not LIVE_RX.search(t): return None
    if ANTICIPATE.search(t): return None   # 26 Dec: 'الجيش اللبناني يتحسب لقطع أتباع حزب الله لبعض الطرقات ببيروت': a closure feared, not one that happened   # 'من المرتقب أن يشارك ماكرون… وأن تقام مراسم… تكريما لذكرى': a visit's programme, still to happen
    if WEATHER_CLOSE.search(t): return None   # 'طريق ترشيش زحلة مقطوعة بسبب تراكم الثلوج': a road shut by snow/storm is traffic news, not a security closure
    if (REPORT_RX.search(t) or PORT_CASE.search(t)) and not LIVE_RX.search(t): return None if TALK.search(t) else "doc"
    if PORT_CASE.search(t) and not PORT_LIVE.search(t): return None if TALK.search(t) else "doc"   # 'القرار الاتهامي: انفجار مرفأ بيروت لم ينجم عن تفجير متعمد بل عن مفرقعات': the 2020 blast's cause, a court finding   # a politician's statement that mentions an investigation is a statement, not a report marker   # a report / court / investigation about something: its own marker, never an attack
    if heard_only(raw): return "boom"   # explosions heard, cause not named: «دوي انفجارات — السبب غير معروف» (owner, 15 Dec), absorbed later by the cause report
    for key, rx, need, no in EXT_KINDS:   # dashboard-defined kinds first
        if rx.search(raw) and (not need or need.search(raw)) and not (no and no.search(raw)): return key
    if TALK.search(t) and not MARCH_NOW.search(t): return None   # 'مسيرة بالسيارات… للمطالبة بطرد السفير': a march under way, its demand is not a statement
    if FUTURE_PROTEST.search(t) and not LIVE_GATHER.search(t): return None   # 'مناصرو حزب الله يتجمعون في محيط السراي عشية التظاهرة المرتقبة': a gathering now, ahead of the protest still to come   # 'تظاهرة الأحد في ساحة رياض الصلح', 'المشاركة في اعتصام الأحد': a protest still to come is not an incident yet
    if REOPEN.search(t): return None   # 'الجيش يعيد فتح طريق شتورا بعد إغلاقه': the closure is over and already on the map
    if PAST_FOOTAGE.search(t) or (CLIP.search(t) and not ROAD_NOW.search(t)): return None   # 'بالفيديو: الميليشيا تقطع نهر الموت': a closure filmed as it happens is the closure   # 'أظهر مقطع فيديو لحظة… خلال المواجهات التي دارت': footage of an earlier, already mapped incident
    if CELEB_FIRE.search(t) and not re.search(norm(r"(?<![\w])بين\s|اشتباك|مواجه|مع القوى|مع الجيش|استهدف"), t): return "unrest"   # 'إطلاق نار وسط بيروت عند بدء كلمة زعيم حزب الله': gunfire greeting a speech, not a fight (kept apart from a real clash nearby)
    if ISR_STRIKE.search(t) and not ISR_GROUND.search(t): return "air"
    if ISR_SWEEP.search(t): return "clash" if re.search(norm(r"رشاش|الرشاشة|رصاص|إطلاق نار|اطلاق نار|بالأسلحة|قذائف"), t) else "mov"   # 'عملية تمشيط إسرائيلية واسعة بالأسلحة الرشاشة في بلدة الخيام'
    if re.search(norm(r"(?:اعتدوا|اعتدى|اعتداء|الاعتداء|هاجموا|تعرض\s+\S+\s+لاعتداء)\s+(?:\S+\s+){0,2}?(?:على\s+)?(?:ال)?(?:فريق|مراسل|مراسلة|صحفي|صحافي|صحفيين|طاقم|مصور)"), t): return "unrest"   # 27 Dec: '…فاعتدوا على الفريق! تعرض فريق "الجديد" لاعتداء على يد أنصار "حزب الله"': an assault on a press crew, not a road closure
    tc = CAUSE_CLAUSE.sub(" ", t)   # 'تراكم النفايات… بسبب قطع الطرقات من قبل أنصار…': a closure named as the background cause of another story is not itself the incident
    for k, rx in RULES:
        if rx.search(tc):
            if k == "mov" and re.search(norm(r"رشاش|الرشاشة|رصاص|إطلاق نار|اطلاق نار|بالأسلحة|قذائف|مدفعي"), t): return "clash"   # a 'sweep' with machine-gun fire is shooting, not just a move
            if k == "unrest" and not rx.search(PRE_PROTEST.sub(" ", t)): continue   # only a protest still to come ('قبيل الوقفة الاحتجاجية')
            if k == "drone" and NOT_DRONE.search(t) and not re.search(r"صاروخ|صواريخ", t): continue
            if k == "drone" and not re.search(norm(r"صاروخ|صواريخ|مسير|طائر|قذيف|مقذوف|اجسام|أجسام|هدف جوي"), t) and not rx.search(re.sub(norm(r"(?:اعتراض|اعترض)\w*"), " ", t)): continue   # 'اعتراض بيئة المقاومة على قرارات الحكومة' is an objection, not an interception
            if k == "drone" and WEAPON_SITE.search(t) and not re.search(norm(r"مسير\w*\s+(?:اسرائيلي|تستهدف|استهدفت)|اطلاق|اطلق|اعتراض|اعترض"), WEAPON_SITE.sub(" ", t)): continue
            return k
    return None

# ---- geography -------------------------------------------------------------------------------------------------
def _rings(g): return [g["c"]] if g["t"] == "Polygon" else g["c"]
def pip(lon, lat, g):
    for poly in _rings(g):
        r = poly[0]; c = False; j = len(r) - 1
        for i in range(len(r)):
            xi, yi = r[i]; xj, yj = r[j]
            if (yi > lat) != (yj > lat) and lon < (xj - xi) * (lat - yi) / (yj - yi) + xi: c = not c
            j = i
        if c: return True
    return False
GOV = json.load(open(os.path.join(HERE, "gov.json"), encoding="utf-8"))
def gov_of(lat, lon):
    for n, g in GOV.items():
        if pip(lon, lat, g): return n
    return None
def km(a, b):
    return 111.2 * math.hypot((a[0] - b[0]), (a[1] - b[1]) * math.cos(math.radians((a[0] + b[0]) / 2)))

STOP = set(norm(w) for w in "لبنان اللبناني الجنوب الشمال الشرق الغرب البقاع المدينة المنطقة الحدود الجيش القوات الدولة الحكومة الطريق الميناء المطار المستشفى الجامعة الجبل الوادي النهر السهل المركز الساحل بان بأن لان ان البحر البلدة القرية الحي الشارع الضاحية قطع أنصار انصار مناصرين مناصر اتباع أتباع شباب سلام نصر حرب سيارة سيارات دراجة دراجات نار مسيرة مسيرات قرية قرى بلدة بلدات مدينة مدن منطقة مناطق حي احياء أحياء محلة مبنى مبان مباني بناية سكان".split())
ZERO = {"kind": ""}
SKIPPED = []
from dedupe import same_story, load_place_names
from lb_common import foreign_only   # one shared rule for the ticker and the map
DISP = {"جسر الرينج": "جسر الرينغ", "الرينغ": "جسر الرينغ", "الرينج": "جسر الرينغ", "جسر فؤاد شهاب": "جسر الرينغ", "سليم سلام": "طريق سليم سلام", "جسر سليم سلام": "طريق سليم سلام", "بشارة الخوري": "طريق بشارة الخوري", "اوتوستراد المطار": "طريق المطار", "طرق المطار": "طريق المطار", "سراي الحكومي": "السراي الحكومي", "سرايا الحكومي": "السراي الحكومي", "السراي الكبير": "السراي الحكومي", "مقر الحكومة": "السراي الحكومي", "مقر حكومة لبنان": "السراي الحكومي", "مقر الحكومة اللبنانية": "السراي الحكومي"}   # landmark spellings -> one display name
def load_places():
    P = {}
    def add(nm, la, lo, kd):
        k = norm(nm).strip()
        if len(k) < 3 or k in STOP or k == norm("صور"): return
        P.setdefault(k, []).append((DISP.get(nm, nm), float(la), float(lo), kd))
    try:
        for nm, la, lo, kd in json.load(open(os.path.join(HERE, "seed_places.json"), encoding="utf-8")): add(nm, la, lo, kd)
    except OSError: pass
    try:   # hand-listed central landmarks (approximate positions, wide ring)
        for nm, la, lo, kd in json.load(open(os.path.join(HERE, "landmarks.json"), encoding="utf-8")): add(nm, la, lo, kd)
    except OSError: pass
    tsv = "geo_lb.tsv"
    if os.path.isfile(tsv):
        for ln in open(tsv, encoding="utf-8"):
            f = ln.rstrip("\n").split("\t")
            if len(f) == 4 and f[3] != "district": add(f[0], f[1], f[2], f[3])
    # villages written both joined and spaced ('كفرتبنيت' / 'كفر تبنيت', 'عينبعال' / 'عين بعال'): both spellings find the same place
    # (15 Dec: «غارة إسرائيلية تستهدف كفرتبنيت» was left off the map)
    for k in list(P):
        m = re.match(r"(%s)\s+(\S{3,})$" % "|".join(norm(x) for x in ("كفر", "عين", "دير", "بيت", "مجدل", "بير", "عيتا", "كفار")), k)
        alt = (m.group(1) + m.group(2)) if m else None
        if not m:
            m = re.match(r"(%s)(\S{3,})$" % "|".join(norm(x) for x in ("كفر", "مجدل", "عيتا")), k)
            alt = (m.group(1) + " " + m.group(2)) if m else None
        if alt and alt not in P and alt not in STOP: P[alt] = P[k]
    return P
PL = load_places()
TYRE = ("صور", 33.271, 35.196, "seed")
PFX = r"(?<![\w])(?:و|ف)?(?:ب|ل|لل|ك)?(?:ال)?"
PL_PFX = r"(?<![\w])(?:و|ف)?(?:ب|ل|لل)?(?:ال)?"   # no 'ك' (= like) before a village: 'عملية كبيرة' is not the village of Bireh
def _rx(names): return re.compile(PL_PFX + "(" + "|".join(re.escape(n) for n in sorted(names, key=len, reverse=True)) + r")(?![\w])") if names else None
PL_RX = _rx(list(PL))
QADA_RX = re.compile(norm(r"(?:قضاء|محافظة|محافظه)\s*$"))
TYRE_RX = re.compile(norm(r"(?<![\w])(?:مدينة|قضاء|منطقة|بلدة|ميناء)\s+صور(?![\w])"))
GOVN = {norm(n): n for n in GOV}; GOVN.update({norm("محافظة " + n): n for n in GOV})
GOV_ALIAS = {norm("جنوب لبنان"): "الجنوب", norm("شمال لبنان"): "الشمال", norm("النبطيه"): "النبطية", norm("بعلبك"): "البقاع", norm("الهرمل"): "البقاع", norm("عكار"): "الشمال", norm("جبل لبنان"): "جبل لبنان",
             norm("جنوبي لبنان"): "الجنوب", norm("شمالي لبنان"): "الشمال", norm("شرق لبنان"): "البقاع", norm("شرقي لبنان"): "البقاع"}   # 15 Dec: «غارات ... شرقي لبنان» was left off the map
QADA_GOV = {norm(q): g for g, qs in {"النبطية": ["النبطية", "بنت جبيل", "مرجعيون", "حاصبيا"], "الجنوب": ["صيدا", "صور", "جزين", "الزهراني"],
             "البقاع": ["زحلة", "راشيا", "البقاع الغربي", "بعلبك", "الهرمل"], "الشمال": ["طرابلس", "الكورة", "زغرتا", "بشري", "البترون", "عكار", "المنية الضنية", "المنية", "الضنية"],
             "جبل لبنان": ["بعبدا", "عاليه", "الشوف", "المتن", "كسروان", "جبيل"]}.items() for q in qs}   # Lebanon's districts (أقضية) -> governorate (as the map groups them)
QADA_NAME_RX = re.compile(norm(r"(?:قضاء|قضاء\s+ال)\s*") + "(" + "|".join(sorted(QADA_GOV, key=len, reverse=True)) + r")(?![\w])")
APPROX = {"road": 1.5, "landmark": 1.2, "city": 5, "town": 4, "seed": 4, "village": 2, "hamlet": 1.5, "suburb": 2.5, "locality": 2, "neighbourhood": 2}
def gov_centre(name):
    g = GOV[name]; ring = max(_rings(g), key=lambda p: len(p[0]))[0]
    xs = [p[0] for p in ring]; ys = [p[1] for p in ring]
    c = ((min(ys) + max(ys)) / 2, (min(xs) + max(xs)) / 2)
    return c if pip(c[1], c[0], g) else None

def roads_in(text):
    """every named road / bridge in the text (kind 'road'), one position each, in order of appearance"""
    t = norm(text); out = []
    if PL_RX:
        for m in PL_RX.finditer(t):
            cand = [c for c in PL.get(m.group(1), []) if c[3] == "road"]
            if cand and not any(o["place"] == cand[0][0] for o in out):
                g = gov_of(cand[0][1], cand[0][2])
                out.append({"place": cand[0][0], "lat": round(cand[0][1], 5), "lon": round(cand[0][2], 5), "prec": 2, "approx": APPROX["road"], "gov": g or "بيروت", "also": []})
    return out
def loc_clean(text):
    """the text as locate() reads it: attribution off, words that only look like villages removed"""
    t = strip_attrib(norm(text))
    t = re.sub(r"(?<![\w])(?:و|ف)?(?:ب|ل)شان(?![\w])", " ", t)
    t = re.sub(norm(r"(?<![\w])(?:(?:ال)?سلسلة\s+(?:جبال\s+)?(?:لبنان\s+)?|جبال\s+(?:لبنان\s+)?)(?:ال)?(?:شرقية|شرقيه|غربية|غربيه)(?![\w])"), " ", t)   # 27 Dec: '23 غارة… على سلسلة جبال لبنان الشرقية': the Eastern range, not the village Sharqiyeh
    t = re.sub(norm(r"(?<![\w])(?:في\s+|ب)?(?:ال)?(?:قرية|قريه|بلدة|بلده)(?=\s+\S)"), " ", t)   # 27 Dec: 'في قرية النبي شيت': the noun «قرية» is not the place called Qariyeh
    t = re.sub(norm(r"(?<![\w])(?:قطاع\s+غزة|(?:لبنان|سوريا|سورية|اليمن|الضفة)\s+و\s*غزة|غزة\s+و\s*(?:لبنان|سوريا|اليمن))(?![\w])"), " ", t)   # 26 Dec: 'الاستهدافات في لبنان وغزة': the Gaza Strip, not the West Bekaa village
    t = re.sub(norm(r"(?<![\w])(?:ال)?(?:بنية|بنيه|بنى)\s+(?:ال)?(?:تحتية|تحتيه)"), " ", t)   # 'بنية تحتية تضم 5 أنفاق': infrastructure, not the village of Bnayyeh
    t = re.sub(norm(r"(?<![\w])((?:تمشيط|قصف|رصد|تحليق|نشاط|استهداف|اعتداء|خرق|توغل|إطلاق نار|اطلاق نار)\s+)(?:معاد|معادي|معادية|معاديه)(?![\w])"), r"\1", t)   # 'تمشيط معاد واسع… في الخيام': NNA's 'hostile', not the village of Maad
    t = re.sub(norm(r"(?<![\w])((?:ال)?(?:اشجار|أشجار|شجر|شجرة|حقول|حقل|كروم|بساتين|زيت|زيتها)\s+)(?:ال)?زيتون(?:ها)?(?![\w])"), r"\1", t)   # 'أحرقوا أشجار الزيتون بين زقاق البلاط والسراي': olive trees, not the village of Zaytoun
    t = re.sub(norm(r"(?<![\w])(?:(?:ا|إ)حال(?:ة|ه)\s+)?(?:قضية|قضيه|ملف|جريمة|جريمه|حادثة|حادثه)\s+(?:\S+\s+){1,3}?(?:لل|الى|إلى)\s*(?:ال)?مجلس\s+(?:ال)?عدلي"), " ", t)   # 'احتجاجا على إحالة قضية ضهر البيدر للمجلس العدلي': the case is named after a place, the protest is elsewhere
    t = re.sub(norm(r"(?<![\w])(?:ال)?(?:رامية|راميه)\s+(?:الى|إلى)"), " ", t)
    t = re.sub(norm(r"(?<![\w])بلا\s+(?:حدود|شروط|قيود|توقف|مقابل|هوادة|رجعة|جدوى|نهاية|سقف|أي|اي|ضوابط|استثناء|تردد|خوف)"), " ", t)   # 'سقف التحركات بلا حدود' (= without limits) is not the village of Bla   # 'الرامية إلى' (aimed at) is not the village of Ramiyeh   # 'بشأن' (= about) is never the village of Shan
    # 'بقضية انفجار مرفأ بيروت' / 'المحقق العدلي بانفجار مرفأ بيروت': the 2020 port-blast CASE names the port, the story (a court, a warrant) is in Beirut, not at the port
    t = re.sub(norm(r"(?:(?:ب|ل|في\s+)?(?:ال)?(?:انفجار|تفجير)|(?:ب|ل|في\s+)?(?:ال)?(?:قضية|ملف))\s+(?:ال)?مرفأ\s+(?=بيروت)"), " ", t)   # also 'بقضية مرفأ بيروت'
    t = re.sub(norm(r"(?<![\w])حالات\s+(?=(?:ال)?(?:اختناق|إغماء|اغماء|تسمم|إصابة|اصابة|إصابات|ضيق|هلع|ذعر|نزوح|وفاة|فرار|توقيف|اعتقال|خطف|سرقة|طوارئ|إسعاف|اسعاف))"), " ", t)   # 'حالات اختناق بمحيط السراي' (= cases of choking) is not the village of Halat
    t = re.sub(norm(r"(?:رئيس|رئاسة|نائب\s+رئيس|أمين\s+عام|امين\s+عام)\s+(?:ال)?(?:مجلس\s+(?:ال)?(?:النواب|نواب|الوزراء|وزراء)|الحكومة|حكومة)"), " ", t)   # 'رئيس مجلس النواب نبيه بري أجرى اتصالات': a person's title, not the parliament building
    t = re.sub(norm(r"(?<!بلدة )(?<!قرية )(?<![\w])(?:ال)?(?:دوار|مستديرة)\s+(?=(?:ال)?\S{3,})"), " ", t)   # 'دوار الطيونة' (Tayouneh roundabout) is at Tayouneh, not the village of Dawwar
    # 'نشاط رياضي قصير' (= a short activity) is not the village of Qusayr: only a word that introduces a place keeps it
    t = re.sub(norm(r"(?<![\w])(\S+)\s+قصير(?:ة|ه)?(?![\w])"), lambda m: m.group(0) if re.fullmatch(norm(r"(?:و)?(?:في|فى|ب|من|الى|إلى|على|عن|بلدة|قرية|منطقة|محيط|أطراف|اطراف|خراج|بلدتي|بلدات|قرى|و)"), m.group(1)) else m.group(1) + " ", t)
    if PORT_CASE.search(t): t = re.sub(norm(r"(?<![\w])(?:ب|في\s+|داخل\s+(?:حرم\s+)?)?(?:ال)?مرفأ(?:\s+بيروت)?(?![\w])"), " بيروت ", t)   # 'لم يكن يعلم بأمر النيترات بمرفأ بيروت', 'في قضية المرفأ': the case, not a spot at the port
    return t

def locate(text):
    """-> dict(place, lat, lon, prec, approx, gov, also) or None"""
    t = loc_clean(text); hits = []
    if PL_RX:
        for m in PL_RX.finditer(t): hits.append((m.start(1), m.group(1)))
    mt = TYRE_RX.search(t)
    if mt: hits.append((mt.end() - 3, "صور"))
    # a place written as the district of another ("في بلدة حاريص ... في قضاء بنت جبيل") is context, not the incident's spot:
    # villages come first, names right after قضاء/محافظة only when nothing finer is named
    hits.sort(key=lambda h: (bool(QADA_RX.search(t[max(0, h[0] - 12):h[0]])), h[0]))
    named_g = set(); tg = REL_DIR.sub(" ", t)   # 'south of the capital Beirut' says where it is NOT: no governorate filter from it
    for k_, v_ in list(GOVN.items()) + list(GOV_ALIAS.items()):
        if re.search(PFX + re.escape(k_) + r"(?![\w])", tg): named_g.add(GOV_ALIAS.get(k_, v_) if k_ in GOV_ALIAS else v_)
    for m_ in QADA_NAME_RX.finditer(tg): named_g.add(QADA_GOV[m_.group(1)])   # 'في قضاء بنت جبيل': a same-named place in another governorate is not it
    named_g = {g for g in named_g if g in GOV}
    if named_g & {"الجنوب", "النبطية"}: named_g |= {"الجنوب", "النبطية"}   # 'the south' is said of both southern governorates
    found = []
    for pos, nm in hits:
        if nm == "صور": cand = [TYRE]
        else: cand = PL.get(nm, [])
        if not cand: continue
        if named_g:   # the text names a governorate ('تل عمارة - أبلح في البقاع'): a same-named village elsewhere is not it
            cand = [c for c in cand if gov_of(c[1], c[2]) in named_g or ("بيروت" in named_g and c[3] in ("landmark", "road") and km((33.888, 35.495), (c[1], c[2])) < 8)]   # 26 Dec: 'طريق مطار رفيق الحريري في بيروت': the airport and its road are 'Beirut' in every report, though in Mount Lebanon (Baabda) on the map
            if not cand: continue
        lmk = [c for c in cand if c[3] == "landmark"]   # a hand-verified position beats same-named OSM entries (which may be far apart and make the name 'ambiguous')
        if lmk: cand = lmk
        if len(cand) > 1:   # same name in several places: only if all are close; otherwise ambiguous -> skip, never guess
            c0 = (cand[0][1], cand[0][2])
            if any(km(c0, (c[1], c[2])) > 4 for c in cand): continue
        la = sum(c[1] for c in cand) / len(cand); lo = sum(c[2] for c in cand) / len(cand)
        if not any(n == cand[0][0] for n, *_ in found): found.append((cand[0][0], la, lo, cand[0][3]))
    if found and found[0][3] in ("city", "town", "seed") and any(f[3] in ("landmark", "road") and km((found[0][1], found[0][2]), (f[1], f[2])) < 12 for f in found[1:]):   # 'دوي في بيروت… باتجاه السراي الحكومي': the named landmark inside the city is the spot
        found = [f for f in found if f[3] in ("landmark", "road")] + [f for f in found if f[3] not in ("landmark", "road")]   # 27 Dec: 'الصوت الذي سمع في بيروت… قنبلة صوتية رميت في نفق شاتيلا': the named tunnel, not the city
    if found:
        n, la, lo, kd = found[0]
        g = gov_of(la, lo)
        if not g: return None
        ap = APPROX.get(kd, 2)
        also = [x[0] for x in found[1:4]]
        if also and any(km((la, lo), (x[1], x[2])) > 3 for x in found[1:]): ap = max(ap, 6)   # several places named: honest wider ring
        if re.search(norm(r"(?:قضاء|قضا)\s+(?:ال)?") + re.escape(norm(n)) + r"(?![\w])", t) and re.search(norm(r"(?:بلدة|بلده|قرية|قريه|أطراف|اطراف|خراج|محيط)\s+\S"), norm(text)): ap = max(ap, 10)   # 27 Dec: 'أطراف بلدة ميس الجبل في قضاء مرجعيون': the village is not in the index, so the pin is the district only — a district-wide ring, not the town's 4 km
        return {"place": n, "lat": round(la, 5), "lon": round(lo, 5), "prec": 2, "approx": ap, "gov": g, "also": also}
    for m_ in QADA_NAME_RX.finditer(tg):   # district-level fallback: 'في قضاء بنت جبيل' and no place inside it found -> the district's own town, wide ring
        g_ = QADA_GOV[m_.group(1)]
        cand = [c for c in PL.get(m_.group(1), []) if gov_of(c[1], c[2]) == g_]
        if cand:
            la = sum(c[1] for c in cand) / len(cand); lo = sum(c[2] for c in cand) / len(cand)
            if all(km((la, lo), (c[1], c[2])) <= 4 for c in cand): return {"place": "قضاء " + cand[0][0], "lat": round(la, 5), "lon": round(lo, 5), "prec": 1, "approx": 8, "gov": g_, "also": []}
    for k, v in list(GOVN.items()) + list(GOV_ALIAS.items()):   # area-level fallback: governorate named, no finer place
        if re.search(PFX + re.escape(k) + r"(?![\w])", t):
            v = GOV_ALIAS.get(k, v) if k in GOV_ALIAS else v
            c = gov_centre(v) if v in GOV else None
            if c: return {"place": v, "lat": round(c[0], 4), "lon": round(c[1], 4), "prec": 1, "approx": 18, "gov": v, "also": []}
    return None

# ---- pipeline ----------------------------------------------------------------------------------------------------
def build(items, now):
    out, unplaced, nokind = [], 0, 0
    global SKIPPED; SKIPPED = []
    for x in sorted(items, key=lambda i: i["t"]):
        h = x["h"]
        if foreign_only(h): nokind += 1; SKIPPED.append({"t": x["t"], "s": x["s"], "h": h[:140], "why": "foreign"}); continue
        k = kind(h)
        if not k: nokind += 1; SKIPPED.append({"t": x["t"], "s": x["s"], "h": h[:140], "why": "no_kind"}); continue
        plist = roads_in(h) if k == "road" else []   # a closure naming several roads = one marker on each road
        if not plist:
            p = locate(h)
            if not p:
                unplaced += 1; SKIPPED.append({"t": x["t"], "s": x["s"], "h": h[:140], "why": "no_place", "kind": k})
                try:
                    import placeq
                    for n in placeq.names_in(h): placeq.note(n, "unresolved", h)
                except Exception as ex: print("places queue:", ex)
                continue
            plist = [p]
        for n, p in enumerate(plist):
            ev = {"id": x["id"] + ("-%d" % n if n else ""), "t": x["t"], "type": k, "lat": p["lat"], "lon": p["lon"], "place": p["place"], "prec": p["prec"], "role": None,
                  "side": None, "gv": GV, "title": h, "src": x["s"], "tr": x.get("tr", 2), "srcs": [x["s"]], "url": x.get("url"), "approx": p["approx"], "gov": p["gov"]}
            for e in out:   # the same incident reported by several outlets = ONE event (same kind + same place within 6 h); roads merge only on the same road
                dt = abs((datetime.fromisoformat(ev["t"].replace("Z", "+00:00")) - datetime.fromisoformat(e["t"].replace("Z", "+00:00"))).total_seconds()) / 3600
                same = e["place"] == ev["place"] or (k != "road" and km((e["lat"], e["lon"]), (ev["lat"], ev["lon"])) < 3 and dt <= 1)   # two named neighbourhoods hours apart ('قصقص' 11:40, 'الكولا' 14:11) are two incidents
                if e["type"] == ev["type"] and dt < 6 and same:
                    if ev["src"] not in e["srcs"]: e["srcs"].append(ev["src"])
                    break
            else: out.append(ev)
    return out, unplaced, nokind

_PT = []
def _hours(a, b): return abs((datetime.fromisoformat(a["t"].replace("Z", "+00:00")) - datetime.fromisoformat(b["t"].replace("Z", "+00:00"))).total_seconds()) / 3600
DAHIYA = re.compile(norm(r"الضاحية|ضاحية بيروت"))
# 28 Dec: the Dahiyeh explosions first told as '3 غارات إسرائيلية', then by every side as no strike ('ليس ناجما عن غارات',
# 'تفاعل مواد كيميائية بمعمل', 'لحظة وقوع التفجيرات… تظهر أنها غير ناتجة عن غارة'): the merged marker shows explosions, cause not established
NOT_STRIKE = re.compile(norm(r"(?:ليس|ليست|غير)\s+(?:ناجم\w*|ناتج\w*)\s+عن\s+(?:غار|اعتداء)|لم\s+(?:ي|ن|ت)?تعرض\w*\s+(?:ل)?(?:أي|اي)\s+غار|لا\s+(?:إصابات\s+ولا\s+قتلى\s+ولا\s+)?غارات|تفاعل\s+مواد\s+كيميائي|(?:نتج|نتجت|ناتج\w*|ناجم\w*)\s+عن\s+حريق|لا\s+عن\s+(?:غار|اعتداء)|حريق\s+(?:نشب|اندلع)[^.]{0,80}?(?:أدى|ادى)\s+(?:إلى|الى)\s+(?:وقوع\s+)?(?:عدة\s+)?انفجار|(?:نجمت|نجم|نتجت)\s+عن\s+حريق|لم\s+(?:تكن|يكن)\s+هناك\s+(?:أي\s+|اي\s+)?غار|لا\s+صحة\s+(?:لل|ل)?(?:تقارير|أنباء|انباء|ما)\s+(?:\S+\s+){0,3}?(?:غار|ضرب)|لم\s+(?:ن|ي|ت)?(?:نفذ|شن|ينفذ|يشن)\w*\s+(?:أي\s+|اي\s+)?(?:غار|ضرب|هجوم)"))
VEHICLE_HIT = re.compile(norm(r"(?<![\w])(?:ال)?(?:حافلة|حافله|باص|بوسطة|شاحنة|شاحنه)(?![\w])"))
def same_incident(a, b):
    """two stored events that report ONE incident: close in time and place, and either the same kind (as build() merges new ones)
    or worded as the same story whatever the kind"""
    dt = _hours(a, b)
    if a["type"] == b["type"] == "doc" and a["place"] == b["place"] and dt <= 24:   # a judicial / report file re-published next morning (press digest) is the same story
        from dedupe import tokens
        A, B = tokens(a["title"]), tokens(b["title"])
        NA, NB = {x for x in A if x.isdigit()}, {x for x in B if x.isdigit()}
        if NA and NA == NB and len(A & B) >= 4: return True
    if a["type"] == b["type"] == "air" and a.get("place") and a["place"] == b["place"] and dt <= 24 and any(re.match(norm(r"^\s*(?:بيان\s+)?(?:ل)?الجيش\s+اللبناني\s*:"), norm(x.get("title", ""))) for x in (a, b)): return True   # 27 Dec: the Lebanese army's account, 8 h later, of the strike on the same village
    if a["type"] == b["type"] == "air" and a.get("place") and (a["place"] == b["place"] or (min(a.get("prec", 2), b.get("prec", 2)) <= 1 and (a["place"] == b.get("gov") or b["place"] == a.get("gov")))) and dt <= 24 and any(re.search(norm(r"(?:في|جراء|بسبب|حصيلة)\s+(?:ال)?(?:غارة|غارات|ضربة|استهداف|عدوان|اعتداء)\s+(?:ال)?(?:جوي\w*\s+)?(?:إسرائيلي\w*\s+|اسرائيلي\w*\s+)?(?:جوي\w*\s+)?(?:على|التي استهدفت|في)\s+(?:منطقة\s+|بلدة\s+)?") + re.escape(norm(x["place"])), norm(x.get("title", ""))) for x in (a, b)):   # 27 Dec: 'وزارة الصحة: ٣ شهداء ومصابان في الغارة الإسرائيلية على دوحة الحص' 10 h later is the toll of that strike
        return True
    if a["place"] == b["place"] and min(a.get("prec", 2), b.get("prec", 2)) >= 2 and dt <= 24 and {a["type"], b["type"]} <= {"air", "boom"} and any(NOT_STRIKE.search(norm(x.get("title", ""))) for x in (a, b)): return True   # 28 Dec: the morning account of the night's Dahiyeh explosions ('ناجم عن حريق… لا عن غارات', 6.5 h later) is the same incident
    if dt > 12: return False
    d = km((a["lat"], a["lon"]), (b["lat"], b["lon"]))
    # 27 Dec: 'غارة إسرائيلية تستهدف الضاحية الجنوبية لبيروت' (on the Beirut point), '3 غارات تستهدف الضاحية الجنوبية احداها بمحيط حي ماضي' and
    # 'فيديو آخر من استهداف الضاحية الجنوبية' / 'من مكان الانفجارات في الضاحية الجنوبية' were four markers of one strike
    if dt <= 3 and d < 8 and ({"air", "boom"} & {a["type"], b["type"]}) and {a["type"], b["type"]} <= {"air", "clash", "boom"} and all(DAHIYA.search(norm(x.get("title", "")) + " " + norm(x.get("place", ""))) for x in (a, b)): return True
    area = (a.get("prec", 2) == 1 or b.get("prec", 2) == 1) and a.get("gov") and a.get("gov") == b.get("gov")
    # 'غارة استهدفت قضاء مرجعيون' and 'غارة على بلدة الجرمق' minutes apart: a report placed on the district name itself is the same strike as the village report next to it
    if not area and a["type"] == b["type"] and dt <= 1 and d < 12 and (_on_qada(a) or _on_qada(b)): area = True
    if a["type"] == b["type"] == "air" and dt <= 2 and d < 20 and any(re.search(norm(r"(?:(?:شمال|جنوب|شرق|غرب)ي?|قرب|بالقرب من|محيط)\s+(?:العاصمه\s+)?") + re.escape(norm(x.get("place", ""))) + r"(?![\w])", norm(x.get("title", ""))) for x in (a, b) if x.get("place")):   # 26 Dec: 'سلاح الجو استهدف… في شقة سرية جنوب بيروت' (pinned on Beirut) is the Doha al-Hoss strike 15 km away, 43 min earlier
        return True
    # 30 Dec: 'محاولة استهداف حافلة في طرابلس', 'اندلاع حريق في حافلة إثر انفجار… أوتوستراد البداوي', 'لحظة استهداف الحافلة…' and 'الحافلة المستهدفة بمسيرة…' were four markers of one drone strike on one bus
    if dt <= 6 and (d < 8 or (min(a.get("prec", 2), b.get("prec", 2)) <= 1 and a.get("gov") and a.get("gov") == b.get("gov"))) and {a["type"], b["type"]} <= {"air", "drone", "clash", "boom", "fire", "ord"} and all(VEHICLE_HIT.search(norm(x.get("title", ""))) for x in (a, b)): return True
    if a["place"] == b["place"] and dt <= 3 and {a["type"], b["type"]} <= {"air", "drone"} and any(re.search(norm(r"(?:تتبنى|تبنت|يتبنى|تبنى)\s+(?:ال)?(?:استهداف|غارة|غاره|ضربة|هجوم)"), norm(x.get("title", ""))) for x in (a, b)): return True   # 30 Dec: '"خطوات قبل الغارة".. اسرائيل تتبنى استهداف طرابلس' claims the bus strike already on the map
    # 30 Dec: 'غارة إسرائيلية تستهدف وادي زبقين' and half an hour later 'الجيش الإسرائيلي: استهدفنا فتحة نفق تابعة لحزب الله… في بلدة زبقين' (typed clash): the striker's account of the same strike
    if a["place"] == b["place"] and min(a.get("prec", 2), b.get("prec", 2)) >= 2 and dt <= 3 and {a["type"], b["type"]} <= {"air", "drone", "clash"} and len({a["type"], b["type"]} & {"air", "drone"}) >= 1 and a["type"] != b["type"] and any(re.search(norm(r"الجيش\s+(?:ال)?إسرائيلي[^:\n]{0,20}:\s*(?:\S+\s+){0,3}?(?:استهدفنا|استهدفناه|استهدفناها|هاجمنا|هاجمناه|ضربنا|قصفنا|أغرنا|اغرنا|دمرنا)"), norm(x.get("title", ""))) for x in (a, b)): return True
    if not (a["place"] == b["place"] or d < 3 or area): return False
    # a riot at a named place ('أتباع حزب الله يطلقون قنابل صوتية وأعيرة نارية بمحيط السراي') and the gunfire reported there later
    # ('سماع اطلاق نار مجددا في محيط السراي الحكومي') are one ongoing incident, not a riot marker plus a clash marker on the same spot
    if a["place"] == b["place"] and min(a.get("prec", 2), b.get("prec", 2)) >= 2 and dt < 6 and {a["type"], b["type"]} in ({"unrest", "clash"}, {"unrest", "boom"}): return True
    if {a["type"], b["type"]} == {"unrest", "fire"} and d < 3 and dt < 6 and min(a.get("prec", 2), b.get("prec", 2)) >= 2:   # 'مناصرو حزب الله يحرقون شجرة الميلاد وسط بيروت' and 'مشاهد… اشتعال النيران في شجرة الميلاد بساحة الشهداء': one act, one marker
        from dedupe import tokens
        if len((tokens(a["title"]) & tokens(b["title"])) - tokens(a["place"]) - tokens(b["place"])) >= 3: return True
    if a["type"] == b["type"] and dt < 6 and (a["place"] == b["place"] or (a["type"] == "road" and d < .2) or (a["type"] != "road" and ((d < 3 and dt <= 1) or area))): return True   # 26 Dec: 'طريق المطار' / 'طريق مطار رفيق الحريري' / 'مداخل مطار بيروت': names of one road on one point   # a different named place nearby is the same incident only within the hour
    global _PT
    if not _PT: _PT = load_place_names("geo_lb.tsv", os.path.join(HERE, "seed_places.json"), os.path.join(HERE, "landmarks.json")) or frozenset({"_"})
    return same_story(a["title"], b["title"], _PT)
def _on_qada(x):
    """the event sits on a district name its text gives as 'قضاء X' (the district, not a village)"""
    return bool(x.get("place") and re.search(norm(r"(?:قضاء|قضا)\s+(?:ال)?") + re.escape(norm(x["place"])), norm(x.get("title", ""))))
def consolidate(ev):
    """one event per incident, also across the events kept from earlier runs; the better-located, better-sourced report survives"""
    ev.sort(key=lambda e: e["t"]); n = 0; i = 0
    nostrike = set()
    while i < len(ev):
        a = ev[i]; j = i + 1
        while j < len(ev):
            b = ev[j]
            if same_incident(a, b):
                for sx in b.get("srcs", []):
                    if sx not in a["srcs"]: a["srcs"].append(sx)
                if b.get("tr", 2) < a.get("tr", 2) and (a["type"] == "road" or a.get("prec", 2) < 2 or _names_place(a.get("place"), b["title"])): a.update(title=b["title"], src=b["src"], tr=b["tr"], url=b.get("url"))
                if (not _on_qada(b), b.get("prec", 2), -(b.get("approx") or 99)) > (not _on_qada(a), a.get("prec", 2), -(a.get("approx") or 99)):   # a village beats a report placed on its district's name
                    for k2 in ("lat", "lon", "place", "prec", "approx", "gov"): a[k2] = b[k2]
                    a.update(title=b["title"], src=b.get("src"), tr=b.get("tr", 2), url=b.get("url"))   # the shown text must name the place it now sits on, or sanity() drops the merged event ('place_not_in_text')
                if b["type"] == "air" and a["type"] in ("clash", "boom"): a["type"] = "air"   # the strike report names what the explosions were
                if b["type"] in ("drone", "air") and a["type"] in ("clash", "boom", "fire") and VEHICLE_HIT.search(norm(b.get("title", ""))): a["type"] = b["type"]   # 30 Dec: 'الحافلة المستهدفة بمسيرة' names what hit the bus first reported as 'محاولة استهداف حافلة' / 'حريق في حافلة'
                if a["type"] == "air" and b["type"] == "boom" and NOT_STRIKE.search(norm(b.get("title", ""))): a["type"] = "boom"; nostrike.add(id(a))
                if {a["type"], b["type"]} == {"clash", "boom"} and not any(re.search(norm(r"اشتباك|مواجه|إطلاق نار|اطلاق نار|رصاص|معارك"), norm(x.get("title", ""))) for x in (a, b)): a["type"] = "boom"   # 28 Dec: the Dahiyeh explosions showed as «اشتباكات» once the 'boom' reports merged under a footage headline
                if id(a) in nostrike: a["type"] = "boom"   # a later strike-worded report does not undo it
                del ev[j]; n += 1
            else: j += 1
        i += 1
    return n

def sanity(e):
    """checked on EVERY cycle (seconds), for new and retained events alike: returns the reason an event must not be on the map, or None"""
    t = e.get("title", ""); n = norm(t)
    if foreign_only(t): return "foreign_subject"
    if e["type"] in ("air", "drone", "clash", "unrest", "road", "blast", "mov", "ord") and REPORT_RX.search(n) and not LIVE_RX.search(n): return "report_not_incident"
    if not gov_of(e["lat"], e["lon"]): return "outside_lebanon"
    pl = norm(e.get("place", ""))
    if e.get("prec", 2) >= 2 and e["type"] != "road" and pl and pl not in n and pl.replace(" ", "") not in n.replace(" ", "") and norm(DISP_REV.get(e.get("place"), e.get("place", ""))) not in n and not any(norm(a) in n for a in DISP_ALIASES.get(e.get("place"), [])): return "place_not_in_text"
    return None
DISP_REV = {}
DISP_ALIASES = {}
for _a, _b in DISP.items(): DISP_ALIASES.setdefault(_b, []).append(_a)
DISP_ALIASES.setdefault("الضاحية الجنوبية", []).extend(["ضاحية بيروت الجنوبية", "ضاحية الجنوبية", "الضاحية"])   # 28 Dec: 'انفجارات في حي ماضي في ضاحية بيروت الجنوبية' names the Dahiyeh
def _names_place(place, title):
    pl, n = norm(place or ""), norm(title or "")
    return not pl or pl in n or pl.replace(" ", "") in n.replace(" ", "") or norm(DISP_REV.get(place, place or "")) in n or any(norm(a) in n for a in DISP_ALIASES.get(place, []))

def reverify(e):
    """clear-cut self-correction of a stored event against the current rules (same rules as a fresh ingest):
    -> "drop" | {"what": ..., "before": ..., "after": ...} | None. Roads keep their own fan-out logic."""
    t = e.get("title", "")
    if e.get("type") == "road" and kind(t) and os.path.isfile("geo_lb.tsv") and e.get("place") and norm(e["place"]) in norm(t) and norm(e["place"]) not in loc_clean(t) and not locate(t): return "drop"   # 'احتجاجا على إحالة قضية ضهر البيدر للمجلس العدلي': the name the closure sat on is now read as a case name, and nothing else places it
    if e.get("type") == "road": return "drop" if not kind(t) else None   # a stored 'closure' the current rules no longer read as an incident leaves; places keep their fan-out
    k = kind(t)
    if not k: return "drop"
    out = None
    if k != e.get("type"):
        out = {"what": "icon", "before": e.get("type"), "after": k, "place": e.get("place")}; e["type"] = k
    p = locate(t) if os.path.isfile("geo_lb.tsv") else None   # never re-place without the full place index
    if p is None and os.path.isfile("geo_lb.tsv") and e.get("prec", 2) >= 2 and e.get("place") and not re.search(PL_PFX + re.escape(norm(DISP_REV.get(e["place"], e["place"]))) + r"(?![\w])", loc_clean(t)) and not any(norm(a) in norm(t) for a in DISP_ALIASES.get(e.get("place"), [])):
        return "drop"   # its place came from a reading the current rules reject ('عملية كبيرة' was once read as the village Bireh) and nothing else in the text places it: a fresh ingest would not map it either
    if p and (p["place"] != e.get("place") or km((e["lat"], e["lon"]), (p["lat"], p["lon"])) > 0.5):
        out = {"what": "location", "before": [e.get("place"), e["lat"], e["lon"]], "after": [p["place"], p["lat"], p["lon"]], "place": p["place"]}
        e.update(place=p["place"], lat=p["lat"], lon=p["lon"], prec=p["prec"], approx=p["approx"], gov=p["gov"])
    return out

def main():
    now = datetime.now(timezone.utc)
    try: items = json.load(open("breaking.json", encoding="utf-8")).get("items", [])
    except Exception: items = []
    try: old = json.load(open("events.json", encoding="utf-8")).get("items", [])
    except Exception: old = []
    ev, unplaced, nokind = build(items, now)
    have = {e["id"] for e in ev}; fixes = []
    try:   # one-off recovery file (repo): events to bring back, re-checked below like any stored event; ignored after its 'until'
        rs = json.load(open(os.path.join(HERE, "restore_events.json"), encoding="utf-8"))
        if now.strftime("%Y-%m-%dT%H:%M:%SZ") < rs.get("until", ""):
            ids = {e["id"] for e in old}; old += [e for e in rs.get("items", []) if e.get("id") not in ids]
    except Exception: pass
    for e in old:   # keep what was already placed for 72 h, unless regenerated
        try: age = (now - datetime.fromisoformat(e["t"].replace("Z", "+00:00"))).total_seconds() / 3600
        except Exception: continue
        if e["id"] not in have and age < 24.5:   # inside the 24 h map window: re-checked against the CURRENT rules (a new geocoder version re-checks, never deletes)
            why = None if e.get("rv") == "fix" else reverify(e); e["gv"] = GV   # the second reader already put a 'fix' event on its checked place
            if why == "drop": fixes.append({"id": e["id"], "what": "removed", "why": "no longer an incident under the current rules", "place": e.get("place"), "src": e.get("src")}); continue
            if why: fixes.append(dict(why, id=e["id"], src=e.get("src")))
            ev.append(e)
        elif e["id"] not in have and age < KEEP_H: ev.append(e)   # 26 Dec: older than the 24 h window = not re-checked and not deleted either (a GV bump to 14 had dropped 12 valid events of 23-25 Dec)
    if fixes:
        print("re-verified, corrected", len(fixes))
        try:
            import findings; findings.log_fix(fixes)
        except Exception as ex: print("fix log failed:", ex)
    nm = consolidate(ev)
    if nm: print("merged", nm, "duplicate reports of the same incident")
    _d = {e["id"]: e for e in ev}; nb = absorb_booms(_d, {}, lambda a, b, c, d: km((a, b), (c, d)))
    if nb: ev[:] = [e for e in ev if e["id"] in _d]; print("explosions heard, now explained by a cause report:", nb)
    flagged = []
    for e in list(ev):
        why = sanity(e)
        if why: ev.remove(e); flagged.append({"t": e["t"], "place": e.get("place"), "type": e["type"], "why": why, "h": e.get("title", "")[:120]})
    ev.sort(key=lambda e: e["t"], reverse=True)
    try:
        import review_core; review = review_core.apply(ev)
    except Exception as ex: print("review apply skipped:", ex); review = {"on": False}
    doc = {"updated": now.strftime("%Y-%m-%dT%H:%M:%SZ"), "keep_h": KEEP_H, "review": review, "audit": {"geocoder": GV, "places": len(PL), "unplaced": unplaced, "no_kind": nokind, "input": len(items), "skipped": SKIPPED[-30:][::-1], "flagged": flagged[:20]}, "items": ev[:80]}
    prev = {}
    try: prev = json.load(open("events.json", encoding="utf-8"))
    except Exception: pass
    if prev.get("items") == doc["items"] and prev.get("audit") == doc["audit"] and prev.get("review") == doc["review"]: print("no change"); return
    json.dump(doc, open("events.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("saved", len(ev), "events; unplaced", unplaced)
if __name__ == "__main__": main()
