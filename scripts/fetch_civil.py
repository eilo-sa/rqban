#!/usr/bin/env python3
"""Read the Saudi Civil Defense public Telegram channel (free web preview at t.me/s/<channel>)
and write early-warning / all-clear messages to civil.json. Channel name: env CIVIL_CHANNEL."""
import json, os, re, sys, urllib.request
from html.parser import HTMLParser
CH = os.environ.get("CIVIL_CHANNEL", "").strip().lstrip("@")
OUT = "civil.json"
REG = ["فرسان", "القنفذة", "الليث", "العارضة", "الدرب", "رابغ", "حفر الباطن", "القريات", "الوجه", "أملج", "ضباء", "نيوم", "المنطقة الشرقية", "الحدود الشمالية", "مكة المكرمة", "المدينة المنورة", "ظهران الجنوب", "محايل عسير", "أحد المسارحة",
       "خميس مشيط", "الرياض", "جدة", "الطائف", "ينبع", "العلا", "تبوك", "الدمام", "الظهران", "الجبيل", "الأحساء", "القصيم",
       "بريدة", "حائل", "الجوف", "سكاكا", "عرعر", "عسير", "أبها", "بيشة", "جازان", "صبيا", "صامطة", "الحرث", "نجران", "شرورة",
       "الباحة", "الخرج"]
ALIAS = {"مكة": "مكة المكرمة", "المدينة": "المدينة المنورة", "الشرقية": "المنطقة الشرقية", "جيزان": "جازان", "الاحساء": "الأحساء",
         "ابها": "أبها", "الدمّام": "الدمام"}
CLEAR = re.compile(r"زال\s*الخطر|زوال\s*الخطر|انتهاء\s*(حالة\s*)?(الخطر|الإنذار|الانذار)|انتهى\s*الخطر|عودة\s*الوضع")
WARN = re.compile(r"إنذار|انذار|تحذير|صافرات|اتجه.{0,12}(أقرب|اقرب)\s*مكان\s*آمن")
class TG(HTMLParser):
    def __init__(s):
        super().__init__(); s.msgs = []; s.cur = None; s.depth = 0; s.tdepth = None
    def handle_starttag(s, tag, a):
        a = dict(a); cls = a.get("class") or ""
        if tag == "div":
            s.depth += 1
            if "tgme_widget_message " in cls + " " and a.get("data-post"):
                s.cur = {"post": a["data-post"], "text": "", "time": ""}; s.msgs.append(s.cur)
            elif "tgme_widget_message_text" in cls and s.cur is not None and s.tdepth is None:
                s.tdepth = s.depth
        elif tag == "br" and s.tdepth is not None:
            s.cur["text"] += "\n"
        elif tag == "time" and s.cur is not None and a.get("datetime"):
            s.cur["time"] = a["datetime"]
    def handle_endtag(s, tag):
        if tag == "div":
            if s.tdepth == s.depth: s.tdepth = None
            s.depth -= 1
    def handle_data(s, d):
        if s.tdepth is not None: s.cur["text"] += d
PLACE = re.compile(r"(?:في|عن)\s+(?:منطقة|محافظة|مدينة|مركز|مدن|منطقتي|محافظتي)\s+([^،,.:\n]+?)(?=\s+(?:للتحذير|لتحذير|بسبب|،|,)|[،,.:\n])")
def regions(text):
    t, found = text, []
    for m in PLACE.finditer(text):
        for nm in re.split(r"\s+و(?=\S)|،|,", m.group(1)):
            nm = re.sub(r"^(?:منطقة|محافظة|مدينة)\s+", "", nm.strip())
            if nm and len(nm) < 25:
                nm = ALIAS.get(nm, nm)
                nm = {"الشرقية": "المنطقة الشرقية"}.get(nm, nm)
                if nm not in found: found.append(nm)
    for k, v in ALIAS.items():
        t = re.sub(r"(?<![\w])((?:و|ف)?(?:ب|ل)?)" + k + r"(?![\w])", lambda m: m.group(1) + v, t)
    for r in sorted(REG, key=len, reverse=True):
        if re.search(r"(?<![\w])(?:و|ف)?(?:ب|ل)?" + r + r"(?![\w])", t):
            if r not in found: found.append(r)
            t = t.replace(r, " ")
    return found
def iso(s):
    m = re.match(r"(\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d)([+-]\d\d:\d\d|Z)?", s)
    if not m: return ""
    from datetime import datetime, timezone
    d = datetime.fromisoformat(m.group(1) + (m.group(2) or "+00:00").replace("Z", "+00:00"))
    return d.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
def short_text(typ, rg, txt):
    """Fixed short form: official source name + early warning / all-clear + region(s) only (no extra safety boilerplate)."""
    what = "زال الخطر" if typ == "clear" else "إنذار مبكر"
    if not rg: return "الدفاع المدني السعودي: " + what
    names = " و".join(rg) if len(rg) < 3 else "، ".join(rg[:-1]) + " و" + rg[-1]
    return "الدفاع المدني السعودي: %s في %s %s" % (what, "مناطق" if len(rg) > 1 else "منطقة", names)
def parse(html):
    p = TG(); p.feed(html); out = []
    for m in p.msgs:
        txt = re.sub(r"[ \t]+", " ", m["text"]).strip()
        if not txt: continue
        typ = "clear" if CLEAR.search(txt) else "warn" if WARN.search(txt) else None
        if not typ:
            print("unclassified", m["post"], re.sub(r"\s+", " ", txt)[:140]); continue
        ar = re.split(r"\s(?=[A-Za-z])", txt, 1)[0].rstrip(" :،,")
        txt = ar if len(ar) > 20 else txt
        rg = regions(txt)
        out.append({"id": m["post"].split("/")[-1], "created_at": iso(m["time"]), "type": typ, "regions": rg,
                    "text": short_text(typ, rg, txt), "url": "https://t.me/" + m["post"]})
    return out
if __name__ == "__main__":
    if not CH:
        print("CIVIL_CHANNEL not set; skipping."); sys.exit(0)
    import time
    req = urllib.request.Request("https://t.me/s/" + CH + "?_=" + str(int(time.time())), headers={"User-Agent": "Mozilla/5.0 (rqban-feed)", "Accept-Language": "ar", "Cache-Control": "no-cache", "Pragma": "no-cache"})
    try:
        html = urllib.request.urlopen(req, timeout=20).read().decode("utf-8", "replace")
    except Exception as e:
        print("fetch failed", e); sys.exit(0)
    new = parse(html)
    try: old = json.load(open(OUT, encoding="utf-8")).get("items", [])
    except Exception: old = []
    from datetime import datetime, timezone
    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    by = {x["id"]: x for x in old}
    for x in new:   # seen_at = when this server first saw the message (diagnoses delivery delay; created_at stays the official Telegram time)
        o = by.get(x["id"])
        if o is None: x["seen_at"] = now            # genuinely new message
        elif o.get("seen_at"): x["seen_at"] = o["seen_at"]
        by[x["id"]] = x
    items = sorted(by.values(), key=lambda x: int(x["id"]) if x["id"].isdigit() else 0, reverse=True)[:30]
    if items == old:
        print("no change"); sys.exit(0)
    json.dump({"channel": CH, "items": items}, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("saved", len(items), "latest:", items[0]["type"] if items else None, items[0]["regions"] if items else None)
