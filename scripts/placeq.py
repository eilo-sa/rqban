"""Places research queue (private places_queue.json in the room's work folder, never published).
Every place name the geocoder could not pin down is noted with the clues the news gives (governorate, district, bearing, front,
how often it is named) so it can be researched: unresolved = found nowhere; ambiguous = the same name exists in several places
and the text does not say which; approx = placed only by inference (district / bearing) and still needs a surveyed position.
A name that is later resolved is closed automatically (status 'resolved' with the source that resolved it)."""
import json, os, re, time, atexit
FILE = "places_queue.json"
_BUF = {}
QNAME = re.compile(r"(?<![\w])((?:جبل|جبال|وادي|عقبة|عزلة|قرية|منطقة|حي|سد|تلال|جبهة|جبهات|تبة|بلدة|بلدتي|مخيط|سوق|مفرق|محلة|خراج|مثلث)\s+(?:ال)?[ء-ي]{3,}(?:\s+(?:ال)?[ء-ي]{3,})?)")
GENERIC = {"الحوثي", "الحوثيين", "الحوثية", "المدينة", "المحافظة", "المديرية", "الجيش", "القتال", "المواجهات", "عدة", "مختلفة", "متفرقة", "الشرقية", "الغربية", "الشمالية", "الجنوبية", "شرقي", "غربي", "شمالي", "جنوبي", "شرق", "غرب", "شمال", "جنوب"}

def names_in(text):
    out = []
    for m in QNAME.finditer(text or ""):
        w = m.group(1).split()
        while len(w) > 1 and re.sub(r"^ال", "", w[-1]) in {re.sub(r"^ال", "", g) for g in GENERIC}: w = w[:-1]
        if len(w) >= 2 and re.sub(r"^ال", "", w[1]) not in {re.sub(r"^ال", "", g) for g in GENERIC}: out.append(" ".join(w))
    return out

def note(name, reason, text="", govs=(), extra=None):
    """reason: unresolved | ambiguous | approx"""
    name = (name or "").strip()
    if len(name) < 3: return
    b = _BUF.setdefault(name, {"reason": reason, "texts": [], "govs": set(), "extra": {}})
    if reason == "ambiguous": b["reason"] = "ambiguous"
    if text and text not in b["texts"]: b["texts"].append(text[:220])
    b["govs"].update(g for g in govs if g)
    if extra: b["extra"].update(extra)

def resolved(name, how):
    _BUF.setdefault(name.strip(), {"reason": None, "texts": [], "govs": set(), "extra": {}})["resolved"] = how

def _h(t):
    import hashlib; return hashlib.sha1(t.encode()).hexdigest()[:8]

def flush(path=FILE, now=None):
    if not _BUF: return
    now = int(now or time.time())
    try: q = json.load(open(path, encoding="utf-8"))
    except Exception: q = {}
    for n, b in _BUF.items():
        r = q.get(n)
        if b.get("resolved"):
            if r and r.get("status") != "resolved": r.update(status="resolved", resolved_by=b["resolved"], resolved_at=now)
            continue
        if r is None: r = q[n] = {"status": "pending", "reason": b["reason"], "first": now, "count": 0, "texts": [], "govs": []}
        if r.get("status") == "resolved": r.update(status="pending", reopened=True)
        r["last"] = now
        seen = r.setdefault("seen", [])
        new = [t for t in b["texts"] if _h(t) not in seen]
        r["count"] += len(new) or (0 if b["texts"] else 1)   # one count per distinct report, not per run
        r["seen"] = (seen + [_h(t) for t in new])[-200:]
        if b["reason"] == "ambiguous": r["reason"] = "ambiguous"
        r["texts"] = (r["texts"] + [t for t in b["texts"] if t not in r["texts"]])[-5:]
        r["govs"] = sorted(set(r["govs"]) | b["govs"])
        if b["extra"]: r.setdefault("clues", {}).update(b["extra"])
    keep = sorted(q.items(), key=lambda kv: (kv[1].get("status") == "resolved", -kv[1].get("last", 0)))[:1500]
    tmp = path + ".tmp"; json.dump(dict(keep), open(tmp, "w", encoding="utf-8"), ensure_ascii=False, indent=0); os.replace(tmp, path)
    _BUF.clear()

def summary(path=FILE):
    try: q = json.load(open(path, encoding="utf-8"))
    except Exception: return {}
    out = {"pending": 0, "ambiguous": 0, "approx": 0, "resolved": 0}
    for r in q.values():
        if r.get("status") == "resolved": out["resolved"] += 1
        elif r.get("reason") == "ambiguous": out["ambiguous"] += 1
        elif r.get("reason") == "approx": out["approx"] += 1
        else: out["pending"] += 1
    return out

atexit.register(lambda: flush())
