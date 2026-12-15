"""«أخبار لم تُضف على الخريطة» — Telegram list of every incident from an approved source that the platform did not show.
Owner's policy (15 Dec 2026): every incident is reported; a post that is in the sources but not on the map is a defect to see and fix.
Every RQ_UNMAPPED_EVERY minutes (default 10) it runs scripts/recall_audit.py for each live country (approved channels read directly,
compared with the published breaking.json / events.json), and sends ONE organized message per country listing only what was not
sent before (each post once). Nothing new -> no message. No AI, no paid calls."""
import os, sys, json, time, threading, subprocess
from datetime import datetime, timezone, timedelta

EVERY = int(os.environ.get("RQ_UNMAPPED_EVERY", "10")) * 60   # owner, 15 Dec: an hour is too long for a missed incident
HOURS = os.environ.get("RQ_UNMAPPED_HOURS", "2")              # each post is reported once: a short window read often (overlap covers a missed run)
COUNTRY_AR = {"yemen": "اليمن", "lebanon": "لبنان"}
KIND_AR = {"air": "غارة", "drone": "مسيّرة/صاروخ", "clash": "اشتباك/قصف", "sea": "بحري", "hum": "إنساني", "boom": "دوي انفجارات",
           "blast": "نسف وتفجير", "mov": "تحرك قوات", "road": "قطع طرق", "unrest": "احتجاج", "fire": "حريق", "ord": "ذخائر",
           "doc": "تقرير/تحقيق", "smg": "تهريب", "mine": "ألغام", "arr": "اعتقال", "apl": "نداء"}

def why_ar(w):
    w = w or ""; parts = []
    if "summary_of_past_day" in w: parts.append("ملخص لأحداث يوم سابق، فلم يُرسم حدثاً جديداً")
    if "no_place" in w: parts.append("لم يُحدَّد مكانه على الخريطة")
    if "no_kind" in w: parts.append("لم تتعرّف القواعد على نوع الحدث")
    if "Kingdom" in w: parts.append("الهدف داخل المملكة (لا نقاط داخل الأراضي السعودية)")
    if "kind=" in w and "no_place" not in w:
        k = w.split("kind=")[1].split()[0]
        parts.append("صُنّف «%s» لكنه لم يظهر على الخريطة" % KIND_AR.get(k, k))
    return " · ".join(parts) or "غير مرسوم"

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
        L += ["", "%d) %s · %s" % (n, r.get("s", ""), riyadh(r.get("t", ""))), r.get("h", "")[:220], "❓ " + why_ar(r.get("why")), r.get("url", "")]
    if feed:
        L += ["", "⛔ لم تصل إلى شريط الأخبار أصلاً:"]
        for r in feed:
            n += 1
            L += ["", "%d) %s · %s" % (n, r.get("s", ""), riyadh(r.get("t", ""))), r.get("h", "")[:220], r.get("url", "")]
    L += ["", "كل خبر هنا خلل يُعالَج من جذره، ويُرسَل مرة واحدة فقط."]
    return "\n".join(L), [r.get("url") for r in mp + feed]

def run_audit(src, www, slug, hours=HOURS, timeout=420):
    env = dict(os.environ, RQ_LIVE_DIR=www, RQ_OFFLINE="1")
    p = subprocess.run([sys.executable, os.path.join(src, "scripts", "recall_audit.py"), slug, str(hours)], capture_output=True, text=True, timeout=timeout, env=env, cwd="/tmp")
    return json.loads(p.stdout)

def remember(work, slug, a):
    """the last audit of this country, for the dashboard's «أخبار لم تُضف» page (private file, read-only view)"""
    try:
        rows = [dict(r, why="لم يصل إلى شريط الأخبار (جلب أو مصدر)", tag="جلب") for r in (a.get("missing_feed") or [])[:40]]
        for r in (a.get("missing_map") or [])[:40]:
            w = r.get("why") or ""
            rows.append(dict(r, why=why_ar(w), tag="سياسة" if "Kingdom" in w else "ملخص" if "summary_of_past_day" in w else "خريطة"))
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
            L += ["", "%d) %s · %s" % (n, r.get("s", ""), riyadh(r.get("t", ""))), r.get("h", "")[:220], r.get("url", "")]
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

def start(src, www, work, countries, send, send_btn=None):
    threading.Thread(target=loop, args=(src, www, work, countries, send), daemon=True, name="unmapped_report").start()
    threading.Thread(target=ticker_loop, args=(www, work, countries, send, send_btn), daemon=True, name="ticker_report").start()
