"""Daily quality summary of the map, sent to Telegram once a day (06:05 Riyadh) from the findings ledgers the audits keep.
No AI, no paid calls. Reads WORK/findings.json (Yemen) and WORK/<country>/findings.json. Remembers the last day it sent
in WORK/.daily_report so a restart never sends twice."""
import os, json, time, threading
from datetime import datetime, timezone, timedelta

SEND_AT_UTC = (3, 5)            # 06:05 Riyadh
FIXN = {"location": "مواقع", "icon": "أيقونات", "removed": "حذف خبر ليس حدثا"}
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

def fixlogs(work, countries):
    out = {}
    for c, p in [("yemen", os.path.join(work, "autofix.json"))] + [(c, os.path.join(work, c, "autofix.json")) for c in countries]:
        d = load(p)
        if d: out[c] = d.get("items") or []
    return out

def _day(ts): return time.strftime("%Y-%m-%d", time.gmtime(ts))

def latlogs(work, countries):
    out = {}
    for c, p in [("yemen", os.path.join(work, "latency.json"))] + [(c, os.path.join(work, c, "latency.json")) for c in countries]:
        d = load(p)
        if d: out[c] = d
    return out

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

def build(leds, day, prev=None, fixes=None, lat=None):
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
        fx = [f for f in (fixes or {}).get(c, []) if _day(f.get("at", 0)) == day]
        if fx:
            kinds = {}
            for f in fx: kinds[f.get("what")] = kinds.get(f.get("what"), 0) + 1
            lines.append("تصحيحات تلقائية: %d (%s)" % (len(fx), "، ".join("%s %d" % (FIXN.get(k, k), n) for k, n in kinds.items())))
        try:
            import latency as _lt
            st_ = _lt.stats((lat or {}).get(c, {}).get(day, []))
        except Exception: st_ = None
        if st_: lines.append("زمن وصول الخبر إلى السيرفر: الوسيط %d ث · 90%% خلال %d ث · الأقصى %d ث (%d خبر)" % (st_["median"], st_["p90"], st_["max"], st_["n"]))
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

# ---- weekly pattern analysis (Sunday 06:10 Riyadh, covering the 7 days that ended yesterday)
def week_due(now, last_sent):
    if now.weekday() != 6 or (now.hour, now.minute) < (3, 10): return None
    end = (now - timedelta(days=1)).strftime("%Y-%m-%d")
    return None if last_sent == end else end

MAP_AREAS = ("location", "icons", "dupes", "events", "unresolved", "safety")

def queues(work, countries):
    out = {}
    y = load(os.path.join(work, "places_queue.json"))
    if y: out["yemen"] = y
    for c in countries:
        d = load(os.path.join(work, c, "places_queue.json"))
        if d: out[c] = d
    return out

def places_section(qs, t0, t1):
    """places unit: names the map could not pin this week (most-reported first), names shared by several places, names resolved"""
    L = []
    for c, q in (qs or {}).items():
        act = [(n, r) for n, r in q.items() if t0 <= (r.get("last") or 0) < t1 and r.get("status") != "resolved"]
        res = [n for n, r in q.items() if r.get("status") == "resolved" and t0 <= (r.get("resolved_at") or 0) < t1]
        if not act and not res: continue
        L += ["", "🧭 الأماكن · %s" % NAMES.get(c, c)]
        top = sorted((x for x in act if x[1].get("reason") != "ambiguous"), key=lambda x: -x[1].get("count", 0))[:8]
        amb = sorted((x for x in act if x[1].get("reason") == "ambiguous"), key=lambda x: -x[1].get("count", 0))[:5]
        if top: L.append("أسماء تنتظر البحث: " + "، ".join("%s (%d%s)" % (n, r.get("count", 0), "، تقريبي" if r.get("reason") == "approx" else "") for n, r in top))
        if amb: L.append("أسماء مشتركة بين أكثر من مكان ولم يحسمها النص: " + "، ".join("%s (%s)" % (n, "/".join(r.get("govs", [])[:3]) or "؟") for n, r in amb))
        if res: L.append("حُسمت هذا الأسبوع: %d (%s)" % (len(res), "، ".join(res[:6])))
    return L

def build_week(leds, end, fixes=None, qs=None):
    e = datetime.strptime(end, "%Y-%m-%d")
    days = [(e - timedelta(days=i)).strftime("%Y-%m-%d") for i in range(6, -1, -1)]
    pdays = [(e - timedelta(days=i)).strftime("%Y-%m-%d") for i in range(13, 6, -1)]
    t0 = datetime.strptime(days[0], "%Y-%m-%d").replace(tzinfo=timezone.utc).timestamp(); t1 = t0 + 7 * 86400
    L = ["📊 التحليل الأسبوعي لجودة خريطة رقبان · %s → %s" % (days[0], end)]
    for c, led in leds.items():
        D = led.get("days") or {}
        def tot(ds):
            ch = sum(((D.get(d) or {}).get(c) or {}).get("checked", 0) for d in ds)
            fl = sum(((D.get(d) or {}).get(c) or {}).get("flagged", 0) for d in ds)
            return None if not ch else round(100.0 * (ch - fl) / ch, 1)
        acc, pacc = tot(days), tot(pdays)
        recs = [r for r in (led.get("items") or {}).values() if r.get("country") == c and t0 <= r.get("first_seen", 0) < t1]
        fx = [f for f in (fixes or {}).get(c, []) if t0 <= f.get("at", 0) < t1]
        L += ["", "■ %s" % NAMES.get(c, c)]
        if acc is not None: L.append("دقة الأسبوع: %s%%" % acc + ("" if pacc is None else " (الأسبوع السابق %s%%%s)" % (pacc, " ↑" if acc > pacc else " ↓" if acc < pacc else "")))
        daily = [pct(((D.get(d) or {}).get(c) or {})) for d in days]
        if any(x is not None for x in daily): L.append("يوميا: " + " · ".join("—" if x is None else "%g" % x for x in daily))
        closed = [r for r in recs if r.get("resolved_at")]
        L.append("أخطاء جديدة %d · أُغلقت %d · تصحيحات تلقائية %d" % (len(recs), len(closed), len(fx)))
        if closed: L.append("متوسط زمن الإصلاح: %d دقيقة" % (sum(r["resolved_at"] - r["first_seen"] for r in closed) // 60 // len(closed)))
        by_area = {}
        for r in recs: by_area[r.get("area")] = by_area.get(r.get("area"), 0) + 1
        if by_area: L.append("التوزيع: " + "، ".join("%s %d" % (AREAS.get(a, a), n) for a, n in sorted(by_area.items(), key=lambda x: -x[1])))
        # patterns: where and from which source the map goes wrong (findings + things the pipeline had to correct)
        places, srcs = {}, {}
        for r in recs:
            if r.get("area") in MAP_AREAS and r.get("sev") in ("high", "med"):
                if r.get("place"): places[r["place"]] = places.get(r["place"], 0) + 1
                if r.get("src"): srcs[r["src"]] = srcs.get(r["src"], 0) + 1
        for f in fx:
            if f.get("place"): places[f["place"]] = places.get(f["place"], 0) + 1
            if f.get("src"): srcs[f["src"]] = srcs.get(f["src"], 0) + 1
        tp = sorted(places.items(), key=lambda x: -x[1])[:5]; ts_ = sorted(srcs.items(), key=lambda x: -x[1])[:3]
        if tp: L.append("أكثر الأماكن خطأً: " + "، ".join("%s (%d)" % x for x in tp))
        if ts_: L.append("أكثر المصادر احتياجا للتصحيح: " + "، ".join("%s (%d)" % x for x in ts_))
        # root-cause recommendations (rules, no guessing)
        rec = []
        for pl, n in tp:
            if n >= 2: rec.append("راجع إحداثية «%s» في المعجم أو أضف اسمها البديل (تكرر خطؤها %d مرات)" % (pl, n))
        icon_src = {}
        for r in recs:
            if r.get("area") == "icons" and r.get("src"): icon_src[r["src"]] = icon_src.get(r["src"], 0) + 1
        for f in fx:
            if f.get("what") in ("icon", "removed") and f.get("src"): icon_src[f["src"]] = icon_src.get(f["src"], 0) + 1
        for sname, n in sorted(icon_src.items(), key=lambda x: -x[1]):
            if n >= 3: rec.append("راجع قواعد تصنيف أخبار «%s» (%d أيقونة احتاجت تصحيحا)" % (sname, n))
        back = [r for r in recs if r.get("reopened")]
        if back: rec.append("%d خطأ عاد بعد إغلاقه: السبب الجذري لم يُعالج بعد" % len(back))
        dupes = by_area.get("dupes", 0)
        if dupes >= 3: rec.append("تكرار الأيقونات تكرر %d مرات: نحتاج توسيع قاعدة دمج الحدث الواحد" % dupes)
        if acc is not None and pacc is not None and acc < pacc - 2: rec.append("الدقة انخفضت عن الأسبوع السابق: راجع آخر التعديلات على القواعد")
        if rec: L += ["توصيات:"] + ["• " + x for x in rec[:6]]
        else: L.append("لا توجد أنماط تستدعي تدخلا هذا الأسبوع")
    L += places_section(qs, t0, t1)
    return "\n".join(L)

def loop(work, countries, send):
    mark = os.path.join(work, ".daily_report"); wmark = os.path.join(work, ".weekly_report")
    while True:
        try:
            now = datetime.now(timezone.utc)
            last = open(mark).read().strip() if os.path.isfile(mark) else ""
            day = due(now, last)
            if day:
                prev = (now - timedelta(days=2)).strftime("%Y-%m-%d")
                if send(build(ledgers(work, countries()), day, prev, fixlogs(work, countries()), latlogs(work, countries()))) is not False:
                    open(mark, "w").write(day)
            wk = week_due(now, open(wmark).read().strip() if os.path.isfile(wmark) else "")
            if wk:
                if send(build_week(ledgers(work, countries()), wk, fixlogs(work, countries()), queues(work, countries()))) is not False:
                    open(wmark, "w").write(wk)
        except Exception as e: print("daily_report error:", type(e).__name__, e, flush=True)
        time.sleep(120)

def start(work, countries, send):
    threading.Thread(target=loop, args=(work, countries, send), daemon=True, name="daily_report").start()
