"""Daily quality summary of the map, sent to Telegram once a day (06:05 Riyadh) from the findings ledgers the audits keep.
No AI, no paid calls. Reads WORK/findings.json (Yemen) and WORK/<country>/findings.json. Remembers the last day it sent
in WORK/.daily_report so a restart never sends twice."""
import os, json, time, threading
from datetime import datetime, timezone, timedelta

SEND_AT_UTC = (3, 5)            # 06:05 Riyadh
NAMES = {"yemen": "اليمن", "lebanon": "لبنان"}
AREAS = {"location": "مواقع", "icons": "أيقونات", "dupes": "تكرار", "events": "أحداث", "safety": "صياغة معادية", "feeds": "مصادر",
         "unresolved": "أماكن غير معروفة", "civil": "إنذارات", "flights": "طيران", "show": "العرض", "audit": "المدقق"}

TR = [("pin is outside the governorate the text names", "الدبوس خارج المحافظة المذكورة في الخبر"),
      ("pin is on the wrong side of the front line", "الدبوس في الجهة الخطأ من خط التماس"),
      ("stored position differs from what the current geocoder gives", "الموقع المخزّن يختلف عما يعطيه المحدد الحالي"),
      ("area-level position shown as a precise pin", "موقع تقريبي معروض كنقطة دقيقة"),
      ("two icons look like the same incident", "أيقونتان لنفس الحدث"),
      ("two different places pinned at the same spot", "مكانان مختلفان على نفس النقطة"),
      ("geocoder version outdated, awaiting re-verification", "بانتظار إعادة التحقق بعد تحديث المحدد"),
      ("the current rules no longer treat this text as an incident", "القواعد الحالية لا تعتبر الخبر حدثا ميدانيا"),
      ("the place can no longer be resolved from the text", "تعذر تحديد المكان من نص الخبر"),
      ("fails the live sanity rule", "يخالف قاعدة السلامة"), ("coordinates outside", "إحداثيات خارج"),
      ("hostile-framed text", "صياغة معادية"), ("named place not found on any map", "مكان غير موجود في الخرائط"),
      ("text names a mountain but the pin is on low ground", "الخبر يذكر جبلا والدبوس في منخفض"),
      ("has not changed for", "لم يتغير منذ"), ("governorate differs from the text's place", "المحافظة تخالف مكان الخبر")]
def ar(msg):
    m = str(msg)
    m2 = __import__("re").sub(r"pin is (\d+) km from where the current geocoder puts", r"الدبوس يبعد \1 كم عن موقع", m)
    m2 = __import__("re").sub(r"icon type (\w+) differs from the current rules \((\w+)\)", r"نوع الأيقونة \1 يخالف القواعد (\2)", m2)
    for a, b in TR: m2 = m2.replace(a, b)
    return m2

def load(p):
    try: return json.load(open(p, encoding="utf-8"))
    except Exception: return None

def ledgers(work, countries):
    out = {}
    y = load(os.path.join(work, "findings.json"))
    if y: out["yemen"] = y
    for c in countries:
        d = load(os.path.join(work, c, "findings.json"))
        if d: out[c] = d
    return out

def pct(c):
    ch, fl = c.get("checked", 0), c.get("flagged", 0)
    return None if not ch else round(100.0 * (ch - fl) / ch, 1)

def build(leds, day, prev=None):
    """-> text for one day (UTC date string), comparing with the day before"""
    lines = ["📋 ملخص جودة خريطة رقبان · " + day]
    any_c = False
    for c, led in leds.items():
        days = led.get("days") or {}
        cur = (days.get(day) or {}).get(c)
        if not cur: continue
        any_c = True
        old = (days.get(prev) or {}).get(c) if prev else None
        items = [r for r in (led.get("items") or {}).values() if r.get("country") == c]
        op = [r for r in items if not r.get("resolved_at")]
        hi = [r for r in op if r.get("sev") == "high"]
        rec = [r for r in op if r.get("reopened")]
        p, po = pct(cur), (pct(old) if old else None)
        trend = "" if p is None or po is None else (" ↑" if p > po else " ↓" if p < po else " =")
        lines.append("")
        lines.append("■ %s" % NAMES.get(c, c))
        if p is not None: lines.append("دقة الخريطة (عينة الفحوص): %s%%%s" % (p, trend + (" (أمس %s%%)" % po if po is not None else "")))
        lines.append("فحوصات: %d · أخطاء جديدة: %d · أُغلقت: %d" % (cur.get("runs", 0), cur.get("opened", 0), cur.get("closed", 0)))
        if cur.get("closed"): lines.append("متوسط زمن الإصلاح: %d دقيقة" % (cur.get("fix_min", 0) // max(1, cur["closed"])))
        by = {}
        for r in op: by[r.get("area")] = by.get(r.get("area"), 0) + 1
        lines.append("مفتوح الآن: %d (جسيم %d، متكرر %d)" % (len(op), len(hi), len(rec)) + ("" if not by else " · " + "، ".join("%s %d" % (AREAS.get(a, a), n) for a, n in sorted(by.items(), key=lambda x: -x[1]))))
        top = sorted(op, key=lambda r: ({"high": 0, "med": 1}.get(r.get("sev"), 2), -r.get("times", 0)))[:3]
        for r in top:
            if r.get("sev") == "low": break
            lines.append("• [%s] %s" % (AREAS.get(r.get("area"), r.get("area")), ar(r.get("msg", ""))[:110] + (" · " + str(r.get("ref"))[:30] if r.get("ref") else "")))
    if not any_c: lines.append("لا توجد فحوصات مسجلة لهذا اليوم (المدقق لم يعمل؟)")
    return "\n".join(lines)

def due(now, last_sent):
    """the day to report (yesterday, UTC) if it is time and it was not sent yet, else None"""
    if (now.hour, now.minute) < SEND_AT_UTC: return None
    day = (now - timedelta(days=1)).strftime("%Y-%m-%d")
    return None if last_sent == day else day

def loop(work, countries, send):
    mark = os.path.join(work, ".daily_report")
    while True:
        try:
            now = datetime.now(timezone.utc)
            last = open(mark).read().strip() if os.path.isfile(mark) else ""
            day = due(now, last)
            if day:
                prev = (now - timedelta(days=2)).strftime("%Y-%m-%d")
                if send(build(ledgers(work, countries()), day, prev)) is not False:
                    open(mark, "w").write(day)
        except Exception as e: print("daily_report error:", type(e).__name__, e, flush=True)
        time.sleep(120)

def start(work, countries, send):
    threading.Thread(target=loop, args=(work, countries, send), daemon=True, name="daily_report").start()
