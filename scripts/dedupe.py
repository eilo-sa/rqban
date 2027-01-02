#!/usr/bin/env python3
"""One story = one item. Shared by the Yemen and Lebanon feeds.

The old duplicate check compared the first 40-50 characters of a headline, so the same news worded differently
by two outlets ('القوات الحكومية اليمنية: …' / 'القوات المسلحة اليمنية: …', 'مراسل الجديد: …' / 'الرئيس سلام يتفقد …') was shown twice.

same_story(a, b) compares what a headline SAYS: its content words, after removing outlet names, attribution phrases, hashtags,
tails and function words. Two guards keep different incidents apart: numbers must agree ('3 صواريخ' is not '4 صواريخ') and a
different place name on each side means a different incident ('غارة على الخيام' is not 'غارة على كفركلا').
"""
import re

_DIA = re.compile(r"[ً-ٰٟـ]")
_CHARS = str.maketrans({"أ": "ا", "إ": "ا", "آ": "ا", "ٱ": "ا", "ى": "ي", "ة": "ه", "ؤ": "و", "ئ": "ي"})
_AR_NUM = {"واحد": "1", "واحده": "1", "اثنين": "2", "اثنان": "2", "ثلاث": "3", "ثلاثه": "3", "اربع": "4", "اربعه": "4", "خمس": "5", "خمسه": "5",
           "صاروخين": "2", "صاروخان": "2", "غارتين": "2", "غارتان": "2", "ضربتين": "2", "ضربتان": "2", "قذيفتين": "2", "مسيرتين": "2", "طائرتين": "2", "هجومين": "2", "هجومان": "2", "انفجارين": "2", "انفجاران": "2",
           "ست": "6", "سته": "6", "سبع": "7", "سبعه": "7", "ثماني": "8", "ثمانيه": "8", "تسع": "9", "تسعه": "9", "عشر": "10", "عشره": "10"}
# words that carry no information about WHICH incident it is: function words, attribution, outlet names, reporting verbs
_STOP = set("""
في من على الى عن مع هذا هذه ذلك تلك التي الذي الذين التى ان انه انها كان كانت يكون قد بعد قبل خلال ضد حول عند بين لدى هو هي هم
ما لا لم لن ثم او كما حتى اذا لكن بل كل بعض اي ايضا فقط جدا اكثر اقل نحو داخل خارج امام وراء عبر ضمن
مراسل مراسله مراسلو مصادر مصدر معلومات الوكاله الوطنيه للاعلام الاعلام وكاله الحدث الجزيره الجديد العربيه الشرق عاجل خبر اخبار
قال قالت يقول تقول اعلن اعلنت يعلن تعلن افاد افادت يفيد تفيد نقل نقلت ذكر ذكرت تذكر وسائل اعلام نشرت نشر اكد اكدت يؤكد
كشف كشفت اوضح اوضحت صرح صرحت اشار اشارت بحسب وفق حسب
""".split())
_MAXTOK_LEN = 14
_STOP = {w.translate(_CHARS) for w in _STOP}
_STOP_STEMS = None


def _stem(w):
    if len(w) > 4 and w[0] in "وف": w = w[1:]
    if w.startswith("لل") and len(w) > 4: w = w[2:]
    elif w.startswith("ال") and len(w) > 3: w = w[2:]
    if len(w) > 4 and w[0] in "بلك": w = w[1:]
    return w


_STOP_STEMS = {_stem(w) for w in _STOP}


def clean_text(h):
    t = h or ""
    t = re.sub(r"%0[AaDd]|%20", " ", t)
    t = re.sub(r"https?://\S+|www\.\S+", " ", t)
    t = re.sub(r"[@#]\S+", " ", t)
    t = re.sub(r"[A-Za-z]+\S*", " ", t)          # channel tails ('LBCI LBCILebanonNews …'), outlet latin names: never part of the story
    return t


def tokens(h):
    t = _DIA.sub("", clean_text(h)).translate(_CHARS).replace("ميليشيا", "مليشيا")
    out = set()
    for w in re.findall(r"[ء-ي]+|\d+", t):
        if w.isdigit(): out.add(w); continue
        if w in _AR_NUM: out.add(_AR_NUM[w]); continue
        w = _stem(w)
        if w in _AR_NUM: out.add(_AR_NUM[w]); continue
        if len(w) < 3 or w in _STOP or w in _STOP_STEMS or len(w) > _MAXTOK_LEN: continue
        out.add(w)
    return out


def place_tokens(names):
    """stemmed words of every known place name (a set built once by the caller)"""
    out = set()
    for n in names or ():
        for w in re.findall(r"[ء-ي]+", _DIA.sub("", n).translate(_CHARS)):
            w = _stem(w)
            if len(w) >= 3 and w not in _STOP: out.add(w)
    return out


def same_story(a, b, places=frozenset()):
    A, B = tokens(a), tokens(b)
    NA, NB = {x for x in A if x.isdigit()}, {x for x in B if x.isdigit()}
    if not (A - NA) or not (B - NB): return False
    inter = len(A & B); union = len(A | B)
    if not inter: return False
    j, c = inter / union, inter / min(len(A), len(B))
    if NA and NB and NA != NB: return False                      # '3 صواريخ' vs '4 صواريخ': different counts = different reports
    da, db = A - B, B - A
    if places and (da & places) and (db & places): return False   # a different named place on each side
    return (inter >= 4 and (j >= .6 or c >= .85)) or (inter >= 3 and j >= .8)


def cluster(items, key=lambda x: x["h"], places=frozenset(), hours=12, when=lambda x: x["t"]):
    """group items (newest or oldest first, any order) into stories; returns list of lists, the earliest item first in each"""
    from datetime import datetime
    def ts(x):
        try: return datetime.fromisoformat(when(x).replace("Z", "+00:00")).timestamp()
        except Exception: return 0.0
    groups = []
    for x in sorted(items, key=ts):
        for g in groups:
            if any(abs(ts(x) - ts(y)) <= hours * 3600 and same_story(key(x), key(y), places) for y in g):
                g.append(x); break
        else: groups.append([x])
    return groups


if __name__ == "__main__":
    import sys
    print(sorted(tokens(" ".join(sys.argv[1:]))))


def load_place_names(*files):
    """first column of the gazetteer tsv files / first item of each row of seed json files that exist in the work dir.
    The gazetteer is large on the server: parsing it took 20-70 s in EVERY run that compares headlines (the audit was killed by
    its time limit for hours, 24 Dec). The result is kept in .place_tokens.cache next to it and rebuilt only when a file changes."""
    import json, os, hashlib
    try: key = hashlib.sha1(repr([(f, os.path.getsize(f), int(os.path.getmtime(f))) if os.path.isfile(f) else (f,) for f in files]).encode()).hexdigest()[:16]
    except OSError: key = None
    cf = ".place_tokens.%s.cache" % hashlib.sha1(repr(files).encode()).hexdigest()[:8]
    if key:
        try:
            c = json.load(open(cf, encoding="utf-8"))
            if c.get("key") == key: return set(c["tokens"])
        except Exception: pass
    out = _load_place_names(files)
    if key and out:
        try: json.dump({"key": key, "tokens": sorted(out)}, open(cf + ".tmp", "w", encoding="utf-8"), ensure_ascii=False); os.replace(cf + ".tmp", cf)
        except Exception: pass
    return out
def _load_place_names(files):
    import json, os
    names = set()
    for f in files:
        try:
            if not os.path.isfile(f): continue
            if f.endswith(".json"):
                for r in json.load(open(f, encoding="utf-8")):
                    if r and isinstance(r[0], str): names.add(r[0])
            else:
                for ln in open(f, encoding="utf-8"):
                    n = ln.split("\t", 1)[0].strip()
                    if n: names.add(n)
        except Exception: pass
    return place_tokens(names)


def merge_stories(items, places=frozenset(), hours=12):
    """one item per story. The survivor is the report from the best-ranked source (lowest 'tr'), earliest first on a tie;
    the other outlets that carried the story are listed in survivor['also']."""
    out = []
    for g in cluster(items, places=places, hours=hours):
        best = min(g, key=lambda x: (bool(x.get("st")), x.get("tr", 2), x["t"]))   # an incident is never hidden behind a statement about it
        also = [x["s"] for x in g if x is not best and x.get("s") and x["s"] != best.get("s")]
        if best.get("also") or also:
            best = dict(best); best["also"] = sorted(set(also + list(best.get("also") or [])) - {best.get("s")})
            if not best["also"]: best.pop("also")
        out.append(best)
    return out


def numbers_conflict(a, b):
    """both headlines state a count and the counts differ ('بصاروخين' vs '4 صواريخ'): two different reports, never one story"""
    if UPDATE_RX.search(a) or UPDATE_RX.search(b): return False   # 'ارتفاع عدد الغارات ... إلى 8': an updated count of the same incident
    A = {x for x in tokens(a) if x.isdigit()}; B = {x for x in tokens(b) if x.isdigit()}
    return bool(A and B and A != B)
UPDATE_RX = __import__("re").compile(r"ارتفاع\s+(?:عدد|حصيلة)|ترتفع|يرتفع|ارتفعت|ارتفع\s+(?:عدد|حصيلة)|حصيلة\s+(?:جديدة|محدثة)")
