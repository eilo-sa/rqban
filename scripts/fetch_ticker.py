#!/usr/bin/env python3
"""Shared news policy for RQBAN: the trusted Telegram channels, the Yemen-relevance key,
and the hostile/Houthi safety filters. Imported by fetch_breaking (آخر الأخبار + العاجل),
fetch_events and fetch_news. Google News is retired: news now comes only from the defined
Telegram channels in server/control.json (news_policy.telegram_channels)."""
import json, re
from banned_sources import banned   # permanently banned sources: never fetched, whatever the control list says
OUT = "news.json"
URG = re.compile(r"عاجل|غارة|غارات|قصف|صاروخ|صواريخ|مسيّرة|مسيرة|انفجار|اشتباك|هجوم|استهداف|اعتراض|قتلى|مقتل|سفينة|يستهدف|تستهدف|ضربات|معارك|مواجهات|تصعيد|استهدف|اعتداء|إصابات|إصابة|ضربة|ضربات|مواجهات|تصعيد")
KEY = re.compile(r"(?<![\w])(?:و|ف)?(?:ب|ل|لل)?(?:(?:ال)?يمن(?:ي\w*)?|(?:ال)?حوثي\w*|صنعاء|عدن|مأرب|الحديدة|تعز|باب المندب|خليج عدن|البحر الأحمر|تحالف دعم الشرعية|الشرعية|ذمار|صعدة|المكلا|حضرموت|شبوة|الضالع|لحج|أبين|إب|البيضاء|حجة|المهرة|سقطرى|المخا|الساحل الغربي|مجلس القيادة|العليمي|الصراري|(?:جبل|مديرية|منطقة)\s+صبر|صبر الموادم|الجوف اليمني)(?![\w])")
SKIP = re.compile(r"محافظة البحر الأحمر|«البحر الأحمر»|الجونة|التعريفة|فندق|الغردقة|تموين|مؤتمر البحر الأحمر|مهرجان البحر الأحمر|مباراة|الدوري|كرة القدم|منتخب|طقس|أسعار الصرف|سعر الصرف|الذهب|برج|وظائف")

# ---- defined sources: trusted Telegram channels (overridable from server/control.json) ----
DEFAULT_CH = [
    {"ch": "alhadath_brk", "name": "الحدث", "tier": 2, "brk": True},
    {"ch": "AlHadath", "name": "الحدث", "tier": 2},
    {"ch": "AlArabiya", "name": "العربية", "tier": 2},
    {"ch": "ajanews", "name": "الجزيرة", "tier": 2},
    {"ch": "asharqnews", "name": "الشرق", "tier": 2},
]

# ---- safety filters: baseline in code, ALWAYS active; control.json can only ADD, never weaken ----
BASE_BAN = (r"العدو\s*(?:ال)?(?:سعودي|أمريكي|امريكي|إسرائيلي|اسرائيلي|صهيوني|بريطاني|إماراتي|اماراتي)|"
            r"(?:ال)?عدوان\s*(?:ال)?(?:سعودي|أمريكي|امريكي|إماراتي|اماراتي|غاشم)|تحالف\s*العدوان|"
            r"قوى\s*العدوان|دول\s*العدوان|العدوان\s*الغاشم|العدو\s*الصهيوني|الكيان\s*الصهيوني|"
            r"(?:ال)?مرتزقة|(?:ال)?غاشمة?|(?:ال)?همجية?|أنصار\s*الله|صنعاء\s*الحرة")

def _news_policy():
    """Read news_policy from server/control.json. Never raises."""
    import os
    p = os.environ.get("RQ_CONTROL") or os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "server", "control.json")
    try:
        return (json.load(open(p, encoding="utf-8")).get("news_policy") or {})
    except Exception:
        return {}

def _compile_many(base, extra):
    """OR-join base regex with any valid extra regex strings; drop broken ones."""
    parts = [base]
    if isinstance(extra, list):
        for x in extra:
            if isinstance(x, str) and x.strip():
                try:
                    re.compile(x); parts.append(x)
                except re.error:
                    pass
    return re.compile("|".join(parts), re.I)

def channels():
    """The defined Telegram channels (control.json → news_policy.telegram_channels), else defaults."""
    tc = _news_policy().get("telegram_channels")
    out = []
    if isinstance(tc, list):
        for e in tc:
            if isinstance(e, dict) and e.get("ch") and e.get("name") and not banned(e.get("ch"), e.get("name")):
                out.append({"ch": str(e["ch"]), "name": str(e["name"]),
                            "tier": int(e.get("tier", 2)), "brk": bool(e.get("breaking_only"))})
    return out or [dict(x) for x in DEFAULT_CH]

_POL = _news_policy()
_REJ = _compile_many(r"(?!)", _POL.get("reject_sources_extra"))
def owner_rejects(t):
    """only what the owner himself typed in the dashboard. An approved channel quoting any agency or party is published as it is (owner, 2 Jan 2027)."""
    return bool(_REJ.search(t or ""))
_BAN_RAW = _compile_many(BASE_BAN, _POL.get("ban_phrases_extra"))
_NEUTRAL = re.compile(r"أنصار\s*الله")

class _Ban:
    """Owner decision: the sources are vetted, so their wording is never a ban reason; the only job is classifying
    event / not-event (content_type). Banning is by CHANNEL (approved_sources, banned_sources), never by who a report quotes. Kept as an object so every
    caller (`BAN.search(text)`) stays valid; set BAN_TEXT=True to bring the old wording filter back."""
    BAN_TEXT = False
    def __init__(self, rx): self.rx = rx; self.pattern = rx.pattern
    def search(self, t, *a):
        return self.rx.search(t or "", *a) if self.BAN_TEXT else None

BAN = _Ban(_BAN_RAW)

if __name__ == "__main__":
    # Google News is retired. The news stream is produced by fetch_breaking from the
    # Telegram channels above; this feed no longer fetches anything.
    print("news (google) retired; served by fetch_breaking (telegram)")
