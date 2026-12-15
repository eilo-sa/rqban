"""What a ticker post IS, before it is published: news, or an article / opinion / feature / teaser.

The ticker («آخر الأخبار» / «عاجل») carries news only. Local TV channels and the outlets' article feeds also post
opinion pieces, features, listicles, interview plugs and 'read more' teasers; those are kept OUT of the ticker
(they are stored in the file's 'held' list and reported, never deleted).

Safety valve (owner, 15 Dec): a post that reports a field incident at a named place is ALWAYS news, whatever its
style ('"فجر اليمن".. غارات عنيفة ضد مواقع حوثية في تعز'). The caller passes that check in as `incident(h)`
(the country's own map rules: kind() + a place). The rules below only ever withhold, so when in doubt: news.

classify(h, incident=None) -> (cls, reason_ar)   cls: news | teaser | opinion | feature | listicle | talkshow
"""
import re

AR = r"ء-ي"
# decoration that is not part of the headline: arrows / pointing hands / pins / tv / emoji and variation selectors
DECOR = re.compile(r"[←-⇿⬀-⯿⏩-⏺■-◿☀-➿\U0001F000-\U0001FAFF️‍⁦-⁩]")
ARROW = re.compile(r"[⬇⏬👇⤵↓🔽⬅👈]")

def strip_decor(h):
    """headline without arrows / emoji (kept: letters, digits, punctuation)"""
    h = DECOR.sub(" ", h or "")
    return re.sub(r"\s{2,}", " ", h).strip(" -–|")

# quoted text is the speaker's, not the outlet's framing: a question inside quotes is not a teaser question
QUOTED = re.compile(r"\"[^\"]{1,80}\"|«[^»]{1,80}»|“[^”]{1,80}”")
# 'X: ...' / 'مراسل الحدث: ...' / 'مصادر للجديد: ...' — an attributed report or statement
ATTRIB = re.compile(r"^[^:.!؟?]{2,70}:\s*\S")
DOTS = re.compile(r"\s*(?:\.{2,}|…)\s*")
# TV talk shows: a guest's opinion on a programme is not news ('فارس سعيد ل"عشرين 30": ...')
SHOWS = re.compile(r"(?:ل|لـ|ل\s+|لـ\s*)[\"«“]?\s*(?:عشرين\s*(?:30|٣٠)|وهلق\s+شو|هنا\s+بيروت|عرب\s+فيوز|صار\s+الوقت|بموضوعية|الحدث\s+اليوم|نهاركم\s+سعيد|المشهد)[\"»”]?\s*:")
# teaser / clickbait phrases: the post exists to send readers to an article
BAIT = re.compile(r"خبر\s+مهم|هذا\s+ما\s+كشف|هذا\s+ما\s+(?:حصل|حدث|جرى)|إليكم|اليكم|تعرف(?:وا)?\s+على|هذه\s+آخر\s+(?:مستجدات|التطورات)|ماذا\s+في\s+التفاصيل|التفاصيل\s+الكاملة|اقرأ(?:وا)?\s+(?:المزيد|التفاصيل)|تابعوا\s+(?:نشرة|التفاصيل)|(?:نشرة|النشرة)\s+(?:الأخبار\s+)?المسائية")
LIST = re.compile(r"^\s*(?:\d+|[٠-٩]+)\s+(?:أرقام|ارقام|أسباب|اسباب|نقاط|أمور|امور|حقائق|أشياء|اشياء|خطوات|نصائح|مشاهد|محطات|أسئلة|اسئلة|سيناريوهات)(?![" + AR + "])")
# feature / opinion openers
OPENER = re.compile(r"^\s*(?:بين\s+[^.:]{2,40}\s+و|من\s+[^.:]{2,40}\s+(?:إلى|الى)\s|ما\s+(?:بعد|وراء|قبل)\s|لهذه\s+الأسباب|لهذا\s+السبب|هكذا\s|قراءة\s+في|في\s+قراءة|رأي\s*:|مقال\s*:|تحليل\s*:|خفايا\s|كواليس\s)")
TOPICAL = re.compile(r"قراءة\s+(?:في|ل)|في\s+قراءة|تحليل\s+ل|نقاش\s+في|يكشف\s+(?:أبرز|ابرز|تفاصيل|كواليس|خفايا|مسار)|تكشف\s+(?:أبرز|تفاصيل)|ترسم\s+ملامح|(?:ال)?مرحلة\s+المقبلة|سجل\s+حافل|في\s+الكواليس|تنقل\s+المشهد|ترصد\s+المشهد\s*$")
PROFILE = re.compile(r"سجل\s+حافل|ملف\s+أسود|تاريخ\s+(?:من|حافل)|حكاية|قصة\s+(?:ال|حزب|ميليشيا)")   # a profile / retrospective, whatever events it names
LIFE = re.compile(r"موسم\s+الأعياد|مطاعم|وصفات\s+(?:طبخ|الطبخ)|أزياء|موضة|الطقس\s+في\s+عطلة|أجواء\s+الميلاد|يضيئون\s+الميلاد|شجرة\s+الميلاد")
# a press review: '(الشرق الأوسط)' / '(اللواء)' at the end = another paper's article
PRESS = re.compile(r"\((?:الشرق\s+الأوسط|اللواء|المدن|النهار|الأخبار|نداء\s+الوطن|الجمهورية|الديار|البناء|اللواء|الشرق)\)\s*$")
# what makes a two-part '..' headline a NEWS report: an action / event word in it
NEWSW = re.compile(
    r"توقيف|موقوف|يوقف|أوقف|اوقف|اعتقال|يعتقل|اعتقل|استدعاء|يستدعي|استدعى|مقتل|قتل|قتيل|قتلى|إصابة|اصابة|إصابات|جرحى|جريح|"
    r"غارة|غارات|قصف|يقصف|استهداف|يستهدف|تستهدف|استهدف|هجوم|يهاجم|هاجم|اشتباك|مواجهات|معارك|اعتداء|يعتدي|رصاص|إطلاق|اطلاق|يطلق|تطلق|"
    r"انفجار|تفجير|حريق|سقوط|إسقاط|اعتراض|إحباط|احباط|تحييد|تدمير|احتجاز|يحتجز|ضبط|تهريب|"
    r"يعلن|تعلن|أعلن|اعلن|إعلان|اعلان|يدعو|تدعو|دعوة|نداء|يطالب|تطالب|مطالبة|يحذر|تحذر|تحذير|يرفض|ترفض|رفض|يؤكد|تؤكد|تأكيد|يدين|تدين|"
    r"يتسلم|تسلم|يصدر|أصدر|اصدر|أحكام|احكام|حكم|يقضي|قرار|يقرر|تقرر|يغلق|إغلاق|اغلاق|إقفال|اقفال|يقطع|يقطعون|قطع|يفتح|فتح|"
    r"احتجاج|احتجاجات|تظاهر|مظاهرة|اعتصام|مسيرة|انتشار|ينتشر|يحشد|حشد|"
    r"اتصال|لقاء|يلتقي|زيارة|يزور|يتفقد|اجتماع|توقيع|يوقع|اتفاق|مفاوضات|يعرض|تعرض|يلوح|يهدد|تهدد|يتوعد|يكرر|تتواصل|يواصل|تواصل|توسع|"
    r"خلية|متفجرات|أسلحة|اسلحة|يستعد|تستعد|ينسحب|انسحاب|يعيد|إعادة|يمنع|منع|ينفذ|تنفيذ|تكليف|استقالة|تعيين|وفاة|حادث|يفكك|تفكيك|يكشف\s+عن|عثور|العثور")

def classify(h, incident=None):
    raw = h or ""
    arrow = bool(ARROW.search(raw))
    t = strip_decor(raw)
    if not t: return "news", ""
    unq = QUOTED.sub(" ", t)
    # a question asked by the outlet (outside quotes) is a teaser / analysis title, never a report — even about an incident
    if re.search(r"[؟?]", unq): return "teaser", "عنوان بصيغة سؤال"
    cls, why = _style(t, arrow)
    if cls != "news" and incident:   # the valve is asked only when a rule would withhold (keeps a cycle fast)
        try:
            if incident(t): return "news", ""
        except Exception: pass
    return cls, why

def _style(t, arrow):
    if SHOWS.search(t): return "talkshow", "رأي ضيف في برنامج حواري"
    if BAIT.search(t): return "teaser", "عنوان تشويقي يحيل لمقال"
    if LIST.search(t): return "listicle", "قائمة/أرقام (تقرير منوّع)"
    if LIFE.search(t): return "feature", "موضوع منوّعات"
    if PROFILE.search(t): return "feature", "تقرير/قراءة تحليلية"
    parts = [p for p in DOTS.split(t) if p.strip()]
    # 'X: ...' — also after a dateline ('من بعبدا... الخير ل"الحزب": أخرجوا من الشارع')
    attributed = any(ATTRIB.match(p.strip()) and not re.match(r"^\s*[\"«“]", p) for p in parts)
    if not attributed and OPENER.search(t): return "opinion", "عنوان مقال رأي/تحليل"
    if not attributed and TOPICAL.search(t) and not NEWSW.search(t): return "feature", "تقرير/قراءة تحليلية"
    if not attributed and len(parts) >= 2 and not NEWSW.search(t):
        return "opinion", "عنوان تحليلي من شطرين بلا حدث"
    if arrow and not attributed and not NEWSW.search(t): return "teaser", "منشور يحيل لمقال (⬇️)"
    if PRESS.search(t) and not attributed and not NEWSW.search(t): return "feature", "مراجعة صحف"
    return "news", ""

LABEL = {"teaser": "تشويقي", "opinion": "رأي/تحليل", "feature": "تقرير منوّع", "listicle": "قائمة", "talkshow": "برنامج حواري"}

# ---- urgent by meaning, not by keyword -----------------------------------------------------------------------
# «عاجل» = a field incident happening now (the map's own kind() rules), never a statement, an analysis, a court file,
# a tally of past days or a commemoration — even when the outlet itself prefixes it «عاجل».
URG_KINDS = {"yemen": {"air", "drone", "clash", "sea", "boom", "mine"},
             "lebanon": {"air", "drone", "clash", "blast", "boom", "mov"}}
NOT_URG = re.compile(r"(?<![" + AR + r"])(?:و|ف)?(?:ينبغي|يجب|علينا|عليهم|(?<![" + AR + r"])على\s+(?:ال)?\S+\s+أن\s|لن\s+نسمح|سنواصل|سوف|نطالب|ندعو|يدعو|تدعو|وثقت|انتهاك|"
                     r"خلال\s+(?:ال)?(?:ساعات|يوم|أسبوع|اسبوع|24|ال24)|الساعات\s+الماضية|معزي|يعزي|تعزية|برقية|ذكرى|يهدد|تهدد|مخاوف|يحذر|تحذر|تهدف|يهدف|"
                     r"المؤسسات|سياسي|سياسية)")
NOT_FIELD = {None, "hum", "apl", "doc", "gen"}

# A statement / report whose SUBJECT is another country's actor (Hezbollah, Lebanese officials, Iraqi factions ...) is not Yemen news,
# even if it names Yemen in passing (owner, 15 Dec: a Hezbollah MP's remark showed up on the Yemen ticker). The subject is the speaker
# before the first ':' or, without one, the first five words. A real field incident at a Yemeni place is still news (valve, as above).
FOREIGN_SUBJ = re.compile(r"حزب\s*(?:ال)?لـ?ه|حزب\s+اللّ?ه|(?:ال)?لبنان\w*|نواف\s+سلام|نعيم\s+قاسم|الكتائب|القوات\s+اللبنانية|التيار\s+الوطني|(?:ال)?عراق\w*|الحشد\s+الشعبي|كتائب\s+حزب|(?:ال)?إيران\w*|(?:ال)?ايران\w*|الحرس\s+الثوري|حماس|الجهاد\s+الإسلامي|فلسطين\w*|(?:ال)?سور[يّ]\w*|(?:ال)?سودان\w*")
def foreign_subject(h, incident=None):
    """True when the post's speaker / subject is a non-Yemeni actor and it reports no incident at a Yemeni place"""
    t = strip_decor(h or "")
    m = re.match(r"^([^:]{2,90}?):\s*\S", t)
    head = m.group(1) if m else " ".join(t.split()[:5])
    if not FOREIGN_SUBJ.search(head): return False
    if re.match(r"\s*(?:ال)?(?:حوثي|يمن|حكومة|قوات|جيش|مليشيا|ميليشيا|مجلس القيادة)", head): return False   # a Yemeni / Houthi speaker naming a foreign place
    try:
        if incident and incident(t): return False
    except Exception: pass
    return True

def ticker_rules(country):
    """(incident(h) -> bool, urgent(h) -> bool) from the country's map rules. If those cannot be loaded the ticker keeps
    running: the valve is off and urgent is None (the caller falls back to the outlet's own «عاجل» mark."""
    try:
        import fetch_events as F
        kinds = URG_KINDS[country]
        where = (lambda h: F.locate(h)) if country == "lebanon" else (lambda h: F.place(h))
        def incident(h):
            k = F.kind(h)
            return k not in NOT_FIELD and bool(where(h))
        def urgent(h):
            return F.kind(h) in kinds and not NOT_URG.search(h)
        return incident, urgent
    except Exception as e:
        print("ticker rules unavailable:", e)
        return None, None

TASH = re.compile(r"[\u064B-\u065F\u0670\u0640]")
def untash(t):
    """drop Arabic diacritics and tatweel: «تَعِز» is تعز for every rule and every place name"""
    return TASH.sub("", t or "")

def ticker_place(country):
    """h -> [lat, lon, name] of the incident's place (the map's own gazetteer), or None. The page flies the map there when the
    urgent item is shown; an item with no place still moves the map (to the country) on the page."""
    try:
        import fetch_events as F
    except Exception as e:
        print("ticker place unavailable:", e); return None
    # the ticker never waits on the network: offline gazetteer only (this process builds no map events)
    for _f in ("nominatim_refine", "google_refine", "feature_refine"):
        if hasattr(F, _f): setattr(F, _f, lambda *a, **k: None)
    def where(h):
        try:
            if country == "lebanon":
                r = F.locate(h)
                return [round(r["lat"], 4), round(r["lon"], 4), r.get("place") or ""] if r else None
            r = F.locate(h, F.kind(h)) or F.place(h)
            return [round(r[1], 4), round(r[2], 4), r[0]] if r else None
        except Exception:
            return None
    return where

def hold(lst, h, src, t, url, cls, why, keep=80):
    """remember a withheld post (newest first, no duplicates) for the report — never deleted silently"""
    k = re.sub(r"\W", "", h or "")[:50]
    if any(re.sub(r"\W", "", x.get("h", ""))[:50] == k for x in lst): return lst
    lst.insert(0, {"h": (h or "")[:2000], "s": src, "t": t, "url": url, "c": cls, "why": why})
    del lst[keep:]
    return lst
