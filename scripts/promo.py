"""Outlet self-promotion in the news ticker: bulletin teasers, live-stream notices and programme / interview plugs.
They are not news, so they never reach the ticker. A real headline that only carries the outlet's programme tag
at its end ('... الجديد نشرة الأخبار لبنان المرفأ') keeps its headline: only the tag is cut.
Every dropped post is kept (text, outlet, time) in the file's 'promo' list so it can be reviewed."""
import re

# whole-post promotions: the post exists to send viewers to the bulletin, the stream or a programme
PROMO = re.compile(
    r"التفاصيل\s+(?:في|ضمن)\s+(?:ال)?نشرة|في\s+(?:ال)?نشرة\s+(?:بعد\s+قليل|المسائية|الرئيسية)|(?:ال)?نشرة\s+(?:الأخبار\s+)?بعد\s+قليل"
    r"|بث\s+مباشر\s+ل|البث\s+المباشر\s+ل|شاهد(?:وا)?\s+(?:البث|الحلقة|النشرة|المقابلة|البرنامج)|تابع(?:وا)?\s+(?:البث|الحلقة|النشرة|البرنامج|المقابلة)"
    r"|تابعونا|ضيف(?:ة)?\s+(?:ال)?حلقة|في\s+حلقة\s+(?:اليوم|الليلة)|الحلقة\s+(?:الكاملة|كاملة)|المقابلة\s+(?:الكاملة|كاملة)|لمشاهدة\s+(?:الحلقة|المقابلة|البرنامج)"
    r"|اشترك(?:وا)?\s+(?:في|ب)\s*(?:ال)?قناة|حمّ?ل(?:وا)?\s+تطبيق")
# the outlet's programme tag glued to the end of a headline (Al Jadeed's YouTube titles)
TAG = re.compile(r"\s*الجديد\s*نشرة\s+الأخبار.*$|\s*-?\s*نشرة\s+أخبار\s+الجديد.*$")
# a programme name in front of the headline: 'المشهد السياسي | ...'
PROG = re.compile(r"^(?:المشهد\s+السياسي|الحدث\s+اليوم|عين\s+على\s+الحدث)\s*[|:–-]\s*")

def untag(h):
    return PROG.sub("", TAG.sub("", h or "")).strip(" |-–")

def is_promo(h):
    return bool(PROMO.search(h or ""))

def note(lst, h, src, t, keep=30):
    """remember a dropped promotion (newest first, no duplicates)"""
    k = re.sub(r"\W", "", h or "")[:50]
    if any(re.sub(r"\W", "", x.get("h", ""))[:50] == k for x in lst): return lst
    lst.insert(0, {"h": (h or "")[:220], "s": src, "t": t})
    del lst[keep:]
    return lst
