"""ROOM GUARD — one authority for «does this post belong to THIS operations room?» (owner, 15 Dec 2026).

Every room (Yemen, Lebanon, later others) shows only what happens in it. A post whose SPEAKER / SUBJECT is an actor of another
room (a Hezbollah MP on the Yemen ticker, a Houthi leader on the Lebanon ticker) is not that room's news even when it names the
room in passing. The only exception is the valve every rule in this project has: a field incident at a named place of THIS room
(`incident(h)` = the room's own kind() + place rules) is always news.

The subject is the speaker before the first ':' or, without one, the first five words. Withheld posts are reported by the caller
(hold(...)), never deleted silently.

foreign_subject(room, h, incident=None) -> bool
"""
import re

_N = str.maketrans({"أ": "ا", "إ": "ا", "آ": "ا", "ى": "ي", "ة": "ه"})
def nz(x): return re.sub(r"[\u064B-\u0670\u0640]", "", x or "").translate(_N)

# actors / places that belong to OTHER rooms, per room. Words are normalised (nz) before matching.
OTHERS = {
    "yemen": r"حزب\s*(?:ال)?لـ?ه|(?:ال)?لبنان\w*|نواف\s+سلام|نعيم\s+قاسم|الكتائب|القوات\s+اللبنانية|التيار\s+الوطني|(?:ال)?عراق\w*|الحشد\s+الشعبي|كتائب\s+حزب|(?:ال)?ايران\w*|الحرس\s+الثوري|حماس|الجهاد\s+الاسلامي|فلسطين\w*|(?:ال)?سور[يّ]\w*|(?:ال)?سودان\w*|(?:ال)?ليبي\w*|غزه|(?:ال)?ضفه",
    "lebanon": r"(?:ال)?حوثي\w*|انصار\s+الله|(?:ال)?يمن\w*|صنعاء|عدن|مارب|الحديده|تعز|(?:ال)?مجلس\s+الرئاسي|(?:ال)?عليمي|(?:ال)?عراق\w*|الحشد\s+الشعبي|(?:ال)?سودان\w*|(?:ال)?ليبي\w*",
    "sudan": r"(?:ال)?حوثي\w*|انصار\s+الله|(?:ال)?يمن\w*|صنعاء|عدن|حزب\s*(?:ال)?لـ?ه|(?:ال)?لبنان\w*|نعيم\s+قاسم|(?:ال)?عراق\w*|الحشد\s+الشعبي|(?:ال)?ايران\w*|الحرس\s+الثوري|حماس|غزه|فلسطين\w*|جنوب\s+السودان|جوبا|(?:ال)?ليبي\w*",
    "palestine": r"(?:ال)?حوثي\w*|انصار\s+الله|(?:ال)?يمن\w*|صنعاء|حزب\s*(?:ال)?لـ?ه|(?:ال)?لبنان\w*|نعيم\s+قاسم|(?:ال)?عراق\w*|الحشد\s+الشعبي|(?:ال)?ايران\w*|الحرس\s+الثوري|(?:ال)?سودان\w*|(?:ال)?ليبي\w*",
    "iraq": r"(?:ال)?حوثي\w*|انصار\s+الله|(?:ال)?يمن\w*|صنعاء|عدن|حزب\s*(?:ال)?لـ?ه\s+(?:ال)?لبناني|(?:ال)?لبنان\w*|نعيم\s+قاسم|حماس|غزه|فلسطين\w*|(?:ال)?ايران\w*|طهران|(?:ال)?سودان\w*|(?:ال)?ليبي\w*",
    "iran": r"(?:ال)?حوثي\w*|انصار\s+الله|(?:ال)?يمن\w*|صنعاء|عدن|حزب\s*(?:ال)?لـ?ه|(?:ال)?لبنان\w*|نعيم\s+قاسم|(?:ال)?عراق\w*|الحشد\s+الشعبي|حماس|الجهاد\s+الاسلامي|غزه|فلسطين\w*|(?:ال)?سودان\w*|(?:ال)?ليبي\w*",
}
# a speaker that is clearly of THIS room, naming a foreign thing, stays (a Yemeni minister on Lebanon, an official Lebanese body on Iran)
OWN_HEAD = {
    "yemen": r"^\s*(?:ال)?(?:حوثي|يمن|حكومه|قوات|جيش|مليشيا|ميليشيا|مجلس القياده|المقاومه|الشرعيه|التحالف|وزير\s+الخارجيه\s+اليمني|المركز\s+الاعلامي)",
    "lebanon": r"^\s*(?:ال)?(?:لبنان|الجيش\s+اللبناني|الحكومه\s+اللبنانيه|وزير|رئيس|مصدر|مراسل|الوكاله\s+الوطنيه|وزاره|قوى\s+الامن|الدفاع\s+المدني|اليونيفيل)",
    "sudan": r"^\s*(?:ال)?(?:سودان|الجيش\s+السوداني|القوات\s+المسلحه|الحكومه\s+السودانيه|مجلس\s+السياده|البرهان|الخارجيه\s+السودانيه|وزير\s+\S+\s+السوداني|مراسل|مصادر)",
    "palestine": r"^\s*(?:ال)?(?:جيش\s+الاحتلال|الجيش\s+الاسرائيلي|اسرائيل|الاحتلال|حماس|القسام|سرايا\s+القدس|السلطه\s+الفلسطينيه|الرئاسه\s+الفلسطينيه|وزاره\s+الصحه|الدفاع\s+المدني|مراسل|مصادر|نتنياهو|كاتس)",
    "iraq": r"^\s*(?:ال)?(?:عراق|الحكومه\s+العراقيه|الجيش\s+العراقي|القوات\s+العراقيه|قياده\s+العمليات|خليه\s+الاعلام\s+الامني|السوداني|وزاره\s+\S+\s+العراقيه|وزير\s+\S+\s+العراقي|اقليم\s+كردستان|حكومه\s+الاقليم|البيشمركه|الحشد\s+الشعبي|مراسل|مصادر|مصدر)",
    "iran": r"^\s*(?:ال)?(?:ايران|الحرس\s+الثوري|الجيش\s+الايراني|الخارجيه\s+الايرانيه|وزير\s+\S+\s+الايراني|السلطات\s+الايرانيه|الحكومه\s+الايرانيه|الشرطه\s+الايرانيه|القضاء\s+الايراني|طهران)",
}
HEAD = re.compile(r"^([^:]{2,90}?):\s*\S")

def head_of(t):
    m = HEAD.match(t)
    return m.group(1) if m else " ".join(t.split()[:5])

def foreign_subject(room, h, incident=None):
    t = (h or "").strip()
    if not t or room not in OTHERS: return False
    head = nz(head_of(t))
    if not re.search(nz(OTHERS[room]), head): return False
    if re.match(nz(OWN_HEAD[room]), head) and not re.search(nz(OTHERS[room]), re.sub(OWN_HEAD[room], "", head, 1)): return False
    try:
        if incident and incident(t): return False
    except Exception: pass
    return True
