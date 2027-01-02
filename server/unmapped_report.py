"""«أخبار لم تُضف على الخريطة» — Telegram list of every incident from an approved source that the platform did not show.
Owner's policy (15 Dec 2026): every incident is reported; a post that is in the sources but not on the map is a defect to see and fix.
Every RQ_UNMAPPED_EVERY minutes (default 10) it runs scripts/recall_audit.py for each live country (approved channels read directly,
compared with the published breaking.json / events.json), and sends ONE organized message per country listing only what was not
sent before (each post once). Nothing new -> no message. No AI, no paid calls."""
import os, sys, json, time, threading, subprocess
from datetime import datetime, timezone, timedelta

EVERY = int(os.environ.get("RQ_UNMAPPED_EVERY", "10")) * 60   # owner, 15 Dec: an hour is too long for a missed incident
HOURS = os.environ.get("RQ_UNMAPPED_HOURS", "2")              # each post is reported once: a short window read often (overlap covers a missed run)
COUNTRY_AR = {"yemen": "اليمن", "lebanon": "لبنان", "iran": "إيران", "sudan": "السودان", "palestine": "الاحتلال الإسرائيلي", "iraq": "العراق"}
KIND_AR = {"other": "غير حدث", "siren": "صفارات إنذار", "gun": "إطلاق نار", "hit": "قصف لم يُذكر سلاحه", "raid": "اقتحام أو اعتقال", "settler": "اعتداء مستوطنين", "demol": "هدم أو نسف أو تجريف", "atk": "طعن أو دهس أو عبوة", "disp": "نزوح", "xing": "معبر", "evac": "إنذار إخلاء", "air": "غارة", "drn": "مسيّرة", "mis": "صاروخ", "shl": "قصف مدفعي", "int": "اعتراض", "cas": "ضحايا", "strike": "ضربة جوية/صاروخية", "intercept": "اعتراض", "security": "إجراء أمني", "outage": "انقطاع", "naval": "حادث بحري", "protest": "احتجاج", "sea": "بحري", "air": "غارة", "drone": "مسيّرة/صاروخ", "clash": "اشتباك/قصف", "sea": "بحري", "hum": "إنساني", "boom": "دوي انفجارات",
           "blast": "نسف وتفجير", "mov": "تحرك قوات", "road": "قطع طرق", "unrest": "احتجاج", "fire": "حريق", "ord": "ذخائر",
           "doc": "تقرير/تحقيق", "smg": "تهريب", "mine": "ألغام", "arr": "اعتقال", "apl": "نداء"}

def why_ar(w, r=None):
    """the exact reason, in plain Arabic, with the evidence the audit found (owner, 17 Dec: every notice must say WHY)"""
    w = w or ""; r = r or {}; parts = []; kw = r.get("kw") or ""
    if "summary_of_past_day" in w: parts.append("النص ملخص لأحداث يوم سابق (قاعدة الملخصات)، فلم يُرسم كحدث جديد — هذا استثناء مقصود")
    if "no_place" in w:
        k = KIND_AR.get(r.get("kind") or "", r.get("kind") or "")
        parts.append("عُرف نوعه%s لكن لم يجد دليل الأماكن مكاناً واحداً واضحاً في النص (مكان غير مذكور، أو غير معروف عندنا، أو أكثر من مكان) فلم يُرسم بدل أن يُخمَّن" % ((" «%s»" % k) if k else ""))
    if "no_kind" in w: parts.append("ورد فيه «%s» لكن النص لا يطابق أي قاعدة نوع حدث (غارة/اشتباك/مسيّرة…) فلم يُعامل كحدث" % (kw or "كلمة حدث"))
    if "Kingdom" in w: parts.append("الهدف داخل المملكة (قاعدة: لا نقاط داخل الأراضي السعودية)")
    if "kind=" in w and "no_place" not in w and "no_kind" not in w:
        k = w.split("kind=")[1].split()[0]
        parts.append("صُنّف «%s» ولم يُعثر له على حدث مطابق على الخريطة (لا حدث من نفس النوع خلال 3 ساعات يذكر مكانه)" % KIND_AR.get(k, k))
    return " · ".join(parts) or "غير مرسوم (لم تُسجَّل قاعدة محددة)"

def feed_why(r):
    """a post the filters did not block but that is not on the ticker: say what passed and what the cause must be"""
    L = []
    if r.get("kw"): L.append("مرّ من فلتر الصلة بكلمة «%s»" % r["kw"])
    L.append("ولا يطابق قائمة التجاهل ولا مصدراً محظوراً ولا قاعدة المقالات")
    cause = "إذن الحجب ليس من القواعد: السبب في الجلب (تأخر دورة الجلب أو تعذّر قراءة القناة) أو دمجه مع خبر آخر"
    if r.get("feed_age_min") is not None: cause += " — آخر تحديث للشريط قبل %d دقيقة" % r["feed_age_min"]
    if r.get("post_age_min") is not None: cause += "، والمنشور عمره %d دقيقة" % r["post_age_min"]
    return "؛ ".join(L) + ". " + cause

def hours_ar(h):
    try: h = float(h)
    except Exception: return "آخر ساعتين"
    if h < 1: return "آخر %d دقيقة" % round(h * 60)
    h = int(round(h))
    return "آخر ساعة" if h == 1 else "آخر ساعتين" if h == 2 else ("آخر %d ساعات" % h if h <= 10 else "آخر %d ساعة" % h)

def riyadh(t):
    try: return (datetime.fromisoformat(t.replace("Z", "+00:00")) + timedelta(hours=3)).strftime("%H:%M")
    except Exception: return ""

def message(slug, audit, sent):
    """-> (text or None, keys of the posts listed)"""
    feed = [r for r in audit.get("missing_feed", []) if r.get("url") not in sent]
    mp = [r for r in audit.get("missing_map", []) if r.get("url") not in sent]
    if not feed and not mp: return None, []
    now = riyadh(audit.get("checked_at", "")) or riyadh(datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"))
    L = ["🟡 أخبار لم تُضف على الخريطة — %s" % COUNTRY_AR.get(slug, slug),
         "فحص %s بتوقيت الرياض · %s · %d خبر" % (now, hours_ar(audit.get("hours", HOURS)), len(feed) + len(mp)),
         "━━━━━━━━━━━━"]
    n = 0
    for r in mp:
        n += 1
        L += ["", "%d) %s · %s" % (n, r.get("s", ""), riyadh(r.get("t", ""))), r.get("h", "")[:220], "❓ " + why_ar(r.get("why"), r), r.get("url", "")]
    if feed:
        L += ["", "⛔ لم تصل إلى شريط الأخبار أصلاً:"]
        for r in feed:
            n += 1
            L += ["", "%d) %s · %s" % (n, r.get("s", ""), riyadh(r.get("t", ""))), r.get("h", "")[:220], "🔎 " + feed_why(r), r.get("url", "")]
    L += ["", "كل خبر هنا خلل يُعالَج من جذره، ويُرسَل مرة واحدة فقط."]
    return "\n".join(L), [r.get("url") for r in mp + feed]

def run_audit(src, www, slug, hours=HOURS, timeout=420):
    env = dict(os.environ, RQ_LIVE_DIR=www, RQ_OFFLINE="1")
    p = subprocess.run([sys.executable, os.path.join(src, "scripts", "recall_audit.py"), slug, str(hours)], capture_output=True, text=True, timeout=timeout, env=env, cwd="/tmp")
    return json.loads(p.stdout)

def remember(work, slug, a):
    """the last audit of this country, for the dashboard's «أخبار لم تُضف» page (private file, read-only view)"""
    try:
        rows = [dict(r, why=feed_why(r), tag="جلب") for r in (a.get("missing_feed") or [])[:40]]
        for r in (a.get("missing_map") or [])[:40]:
            w = r.get("why") or ""
            rows.append(dict(r, why=why_ar(w, r), tag="سياسة" if "Kingdom" in w else "ملخص" if "summary_of_past_day" in w else "خريطة"))
        p = os.path.join(work, "unmapped_last.json")
        try: d = json.load(open(p, encoding="utf-8"))
        except Exception: d = {}
        d[slug] = {"at": a.get("checked_at"), "hours": a.get("hours"), "read": a.get("posts_read"), "rows": rows}
        json.dump(d, open(p + ".tmp", "w", encoding="utf-8"), ensure_ascii=False); os.replace(p + ".tmp", p)
    except Exception as e:
        print("unmapped remember failed:", type(e).__name__, flush=True)

def tick(src, www, work, countries, send, audit=run_audit):
    sp = os.path.join(work, "unmapped_sent.json")
    try: sent = json.load(open(sp, encoding="utf-8"))
    except Exception: sent = []
    have = set(sent); out = 0
    for slug in countries():
        try: a = audit(src, www, slug)
        except Exception as e: print("unmapped report:", slug, type(e).__name__, str(e)[:120], flush=True); continue
        remember(work, slug, a)
        text, keys = message(slug, a, have)
        if not text: continue
        if all(send(c) for c in _chunks(text)):
            sent += [k for k in keys if k and k not in have]; have.update(keys); out += 1
    sent = sent[-3000:]
    try:
        json.dump(sent, open(sp + ".tmp", "w", encoding="utf-8")); os.replace(sp + ".tmp", sp)
    except OSError: pass
    return out

# ---- «شريط الأخبار»: what the ticker withheld as article / opinion, and «عاجل» it is not sure of (every TICKER_EVERY min)
TICKER_EVERY = int(os.environ.get("RQ_TICKER_EVERY", "10")) * 60
CLS_AR = {"teaser": "تشويقي", "opinion": "رأي/تحليل", "feature": "تقرير منوّع", "listicle": "قائمة", "talkshow": "برنامج حواري",
          "ai:opinion": "رأي", "ai:analysis": "تحليل", "ai:teaser": "تشويقي", "ai:feature": "تقرير منوّع", "ai:talkshow": "برنامج حواري", "ai:promo": "ترويج"}

def ticker_message(slug, data, sent):
    """-> (text or None, keys). held = withheld from the ticker; q = urgent with no place found on the map"""
    held = [r for r in data.get("held", []) if (r.get("url") or r.get("h")) and "held|" + (r.get("url") or r.get("h")) not in sent]
    sus = [r for r in data.get("items", []) if r.get("u") and r.get("q") and "q|" + (r.get("url") or r.get("h", "")) not in sent]
    if not held and not sus: return None, []
    held.sort(key=lambda r: r.get("t", "")); sus.sort(key=lambda r: r.get("t", ""))
    L = ["🧹 شريط الأخبار — %s" % COUNTRY_AR.get(slug, slug),
         "فحص %s بتوقيت الرياض" % riyadh(datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")), "━━━━━━━━━━━━"]
    n = 0
    if held:
        ai = sum(1 for r in held if str(r.get("c", "")).startswith("ai:"))
        L += ["", "🚫 حُجب كمقال/تقرير (%d%s) — لم يظهر في الشريط:" % (len(held), (" · منها %d بقرار القارئ الآلي 🤖" % ai) if ai else "")]
        for r in held:
            n += 1
            tag = ("🤖 " if str(r.get("c", "")).startswith("ai:") else "📏 ") + CLS_AR.get(r.get("c"), r.get("c", ""))
            L += ["", "%d) %s · %s" % (n, r.get("s", ""), riyadh(r.get("t", ""))), r.get("h", "")[:220], "🔎 %s — %s" % (tag, r.get("why", "")), r.get("url", "")]
    if sus:
        L += ["", "⚠️ عاجل مشكوك فيه (%d) — ظهر عاجلاً ولم يُعثر على مكانه:" % len(sus)]
        for r in sus:
            n += 1
            L += ["", "%d) %s · %s" % (n, r.get("s", ""), riyadh(r.get("t", ""))), r.get("h", "")[:220],
                  "🔎 السبب: عُدّ عاجلاً لأن مصدره موثوق (فئة %s) ونصه يطابق كلمات العاجل، لكن قواعد الأحداث الدقيقة لم تتعرف عليه كحدث ميداني ولم يُعثر على مكانه — فقد يكون تصريحاً أو تحليلاً لا حدثاً" % r.get("tr", "؟"), r.get("url", "")]
    L += ["", "📏 = قواعد ثابتة · 🤖 = القارئ الآلي. أي خبر صحيح حُجب أو عاجل خاطئ: أرسله ويُصحَّح من جذره.",
          "🗑 لحذف أي خبر من الموقع فوراً: /del ثم رابط المنشور."]
    keys = ["held|" + (r.get("url") or r.get("h")) for r in held] + ["q|" + (r.get("url") or r.get("h", "")) for r in sus]
    return "\n".join(L), keys

def _chunks(text):
    chunks, cur = [], ""
    for block in text.split("\n\n"):   # Telegram limit: split between items, never inside one
        if len(cur) + len(block) + 2 > 3800: chunks.append(cur); cur = block
        else: cur = (cur + "\n\n" + block) if cur else block
    if cur: chunks.append(cur)
    return chunks

def ticker_tick(www, work, countries, send, send_btn=None):
    sp = os.path.join(work, "ticker_sent.json")
    try: sent = json.load(open(sp, encoding="utf-8"))
    except Exception: sent = []
    have = set(sent); out = 0
    for slug in countries():
        try: data = json.load(open(os.path.join(www, slug, "data", "breaking.json"), encoding="utf-8"))
        except Exception: continue
        text, keys = ticker_message(slug, data, have)
        if not text: continue
        sus = [r for r in data.get("items", []) if r.get("u") and r.get("q") and r.get("url") and "q|" + r["url"] not in have]
        if all(send(c) for c in _chunks(text)):
            sent += [k for k in keys if k not in have]; have.update(keys); out += 1
            if sus and send_btn:   # «احذف من الموقع» in one tap (server/takedown.py handles the button)
                send_btn("🗑 حذف فوري من الموقع — %s (عاجل مشكوك فيه):" % COUNTRY_AR.get(slug, slug),
                         [("🗑 احذف: " + r.get("h", "")[:45], "td|" + r["url"]) for r in sorted(sus, key=lambda r: r.get("t", ""))])
    sent = sent[-4000:]
    try:
        json.dump(sent, open(sp + ".tmp", "w", encoding="utf-8")); os.replace(sp + ".tmp", sp)
    except OSError: pass
    return out

def ticker_loop(www, work, countries, send, send_btn=None):
    time.sleep(120)
    while True:
        try: ticker_tick(www, work, countries, send, send_btn)
        except Exception as e: print("ticker report failed:", type(e).__name__, flush=True)
        time.sleep(TICKER_EVERY)

def loop(src, www, work, countries, send):
    time.sleep(300)   # let the feeds settle after a (re)start
    while True:
        try: tick(src, www, work, countries, send)
        except Exception as e: print("unmapped report failed:", type(e).__name__, flush=True)
        time.sleep(EVERY)

# ---- «القارئ الآلي»: what the second reader (Claude Haiku) decided about an event and WHY (owner, 17 Dec)
REVIEW_EVERY = int(os.environ.get("RQ_REVIEW_REPORT_EVERY", "10")) * 60
REVIEW_WHY = {"model: not an incident (logged only)": "رأى القارئ أن النص ليس حدثاً ميدانياً محدداً (تصريح أو تحليل أو حصيلة…). لم يُحذف الحدث، فالحذف ليس من صلاحيته؛ يُسجَّل للمراجعة فقط",
              "reviewer point inside the Kingdom: refused": "رُفض نقل الدبوس: المكان الذي اقترحه داخل المملكة (قاعدة: لا نقاط داخل الأراضي السعودية)",
              "gazetteer place outside the governorate the text names": "رُفض نقل الدبوس: المكان الذي اقترحه خارج المحافظة التي يذكرها النص"}
CONF_AR = {"high": "عالية", "medium": "متوسطة", "low": "منخفضة"}
def _km(a, b, c, d):
    import math
    return math.hypot((a - c) * 111.32, (b - d) * 111.32 * math.cos(math.radians(a)))
def review_message(slug, R, titles, sent, now=None):
    """-> (text or None, keys). Reports only the decisions that matter: a correction (or one it would make in shadow mode), a text it judged not an
    incident, or a correction the guards refused. Every line carries the evidence; each decision is sent once."""
    now = now or datetime.now(timezone.utc); rows = []
    apply_ = bool(R.get("apply")); apply_kind = bool(R.get("apply_kind"))
    total = agree = 0
    for d in R.get("decisions") or []:
        try: age = (now - datetime.fromisoformat(str(d.get("at", "")).replace("Z", "+00:00"))).total_seconds()
        except Exception: continue
        if age > 6 * 3600: continue
        total += 1
        act = d.get("act") or "keep"; why = d.get("why") or ""
        key = "rv|%s|%s|%s" % (d.get("id"), act, why[:24])
        important = ("move" in act) or ("type" in act) or why in REVIEW_WHY
        if not important: agree += 1; continue
        if key in sent: continue
        rows.append((d, act, why, key))
    if not rows: return None, []
    L = ["🤖 القارئ الآلي (Claude Haiku) — %s" % COUNTRY_AR.get(slug, slug),
         "الوضع: " + ("فعلي (يعدّل الخريطة)" if apply_ else "تجريبي — يسجّل قراراته ولا يعدّل الخريطة"),
         "قرأ %d حدثاً في آخر 6 ساعات؛ تطابق رأيه مع الخريطة في %d، والباقي أدناه:" % (total, agree), "━━━━━━━━━━━━"]
    keys = []
    for n, (d, act, why, key) in enumerate(rows[:12], 1):
        t = titles.get(d.get("id")) or {}; ai = d.get("ai") or {}; was = d.get("was") or []
        L += ["", "%d) %s" % (n, (t.get("title") or "(نص غير متاح)")[:200])]
        if ai: L.append("📖 ما استخرجه من النص: النوع «%s» · المكان «%s»%s%s · الثقة %s" % (
            KIND_AR.get(ai.get("kind"), ai.get("kind") or "—"), ai.get("place") or "—", (" · المنشأة «%s»" % ai["facility"]) if ai.get("facility") else "",
            (" · المحافظة «%s»" % ai["governorate"]) if ai.get("governorate") else "", CONF_AR.get(ai.get("confidence"), ai.get("confidence") or "—")))
        if was: L.append("📍 على الخريطة الآن: النوع «%s» · المكان «%s»" % (KIND_AR.get(was[0], was[0] or "—"), was[1] or "—"))
        if "move" in act and d.get("loc"):
            loc = d["loc"]; dist = ""
            try: dist = " (يبعد %.0f كم)" % _km(loc[1], loc[2], was[2], was[3])
            except Exception: pass
            L.append("➡️ %s نقل الدبوس إلى «%s»%s لأن المكان الذي استخرجه من النص أدقّ من المكان الحالي، والإحداثيات من دليل أماكننا لا من الذكاء الاصطناعي" % ("طُبّق:" if apply_ else "سيُنقل لو فُعّل التعديل:", loc[0], dist))
        if "type" in act:
            L.append("🔁 %s تغيير النوع إلى «%s» لأن النص يصف ذلك" % ("طُبّق:" if (apply_ and apply_kind) else "لن يُطبَّق الآن (تعديل النوع مغلق):", KIND_AR.get(ai.get("kind"), ai.get("kind"))))
        if why in REVIEW_WHY: L.append("⚖️ " + REVIEW_WHY[why])
        keys.append(key)
    if len(rows) > 12: L += ["", "…و%d قراراً آخر (تظهر في الدورة التالية)" % (len(rows) - 12)]
    L += ["", "لو رأيت أن قراره خاطئ أرسل لي الخبر ويُصحَّح من جذره."]
    return "\n".join(L), keys

def review_tick(work, countries, send):
    sp = os.path.join(work, "review_sent.json")
    try: sent = json.load(open(sp, encoding="utf-8"))
    except Exception: sent = []
    have = set(sent); out = 0
    for slug in countries():
        wd = work if slug == "yemen" else os.path.join(work, slug)
        try: R = json.load(open(os.path.join(wd, "review.json"), encoding="utf-8"))
        except Exception: continue
        try: titles = {e["id"]: e for e in json.load(open(os.path.join(wd, "events.json"), encoding="utf-8")).get("items", []) if e.get("id")}
        except Exception: titles = {}
        text, keys = review_message(slug, R, titles, have)
        if not text: continue
        if all(send(c) for c in _chunks(text)): sent += [k for k in keys if k not in have]; have.update(keys); out += 1
    sent = sent[-3000:]
    try: json.dump(sent, open(sp + ".tmp", "w", encoding="utf-8")); os.replace(sp + ".tmp", sp)
    except OSError: pass
    return out

def review_loop(work, countries, send):
    time.sleep(360)
    while True:
        try: review_tick(work, countries, send)
        except Exception as e: print("review report failed:", type(e).__name__, flush=True)
        time.sleep(REVIEW_EVERY)

def start(src, www, work, countries, send, send_btn=None):
    threading.Thread(target=review_loop, args=(work, countries, send), daemon=True, name="review_report").start()
    threading.Thread(target=loop, args=(src, www, work, countries, send), daemon=True, name="unmapped_report").start()
    threading.Thread(target=ticker_loop, args=(www, work, countries, send, send_btn), daemon=True, name="ticker_report").start()
