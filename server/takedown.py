"""«احذف من الموقع» — instant takedown of a wrong news item / map event (owner, 15 Dec 2026: a wrong item must not stay up).

How to delete (owner only):
  * Telegram, in the owner's chat with the bot:  /del <post link>   or   احذف <post link>   (several links allowed);
    /del sent as a REPLY to a report message deletes every post link in that message at once
    and the «🗑 احذف» button under every «⚠️ عاجل مشكوك فيه» item of the ticker report.
    /undo <link> or تراجع <link> puts it back;  /deleted or المحذوفات lists what is down.
  * Dashboard: /api/admin/action {"action": "takedown" | "untakedown", "arg": <link or id>}
What happens: every item whose link, id or text matches is removed AT ONCE from the published files of every country
(ticker, map, news), and the runner filters it out of every later publish, so the next fetch cannot bring it back.
Entries expire after KEEP_H hours (the feeds forget old posts by then). No AI, no paid calls."""
import json, os, re, threading, time, urllib.parse, urllib.request

KEEP_H = 72
FILES = ("breaking.json", "events.json", "news.json")
_lock = threading.Lock()
_cache = {"m": None, "e": []}

def _path(work): return os.path.join(work, "admin", "takedown.json")
def tkey(h): return re.sub(r"\W", "", h or "")[:50]

def load(work):
    p = _path(work)
    try: m = os.path.getmtime(p)
    except OSError: return []
    if _cache["m"] != (p, m):
        try: e = json.load(open(p, encoding="utf-8"))
        except Exception: e = []
        cut = time.time() - KEEP_H * 3600
        _cache.update(m=(p, m), e=[x for x in e if x.get("at", 0) >= cut])
    return _cache["e"]

def _save(work, e):
    p = _path(work); os.makedirs(os.path.dirname(p), exist_ok=True)
    json.dump(e, open(p + ".tmp", "w", encoding="utf-8"), ensure_ascii=False, indent=1); os.replace(p + ".tmp", p)
    _cache["m"] = None

def _norm_link(s):
    s = (s or "").strip().strip("<>").split("?")[0].rstrip("/")
    m = re.match(r"^(?:https?://)?(?:www\.)?t\.me/(?:s/)?([\w]+)/(\d+)$", s)
    return "https://t.me/%s/%s" % (m.group(1), m.group(2)) if m else s

def match(item, entries):
    """the takedown entry that removes this item, or None"""
    if not entries: return None
    url = _norm_link(item.get("url", "")); iid = item.get("id"); k = tkey(item.get("h") or item.get("title"))
    for e in entries:
        if (e.get("url") and e["url"] == url) or (e.get("id") and e["id"] == iid) or (e.get("k") and len(e["k"]) >= 20 and e["k"] == k): return e
    return None

def filter_data(d, entries):
    """-> (data without the taken-down items, number removed)"""
    if not entries or not isinstance(d, dict) or not isinstance(d.get("items"), list): return d, 0
    keep = [x for x in d["items"] if not (isinstance(x, dict) and match(x, entries))]
    n = len(d["items"]) - len(keep)
    if n: d = dict(d, items=keep)
    return d, n

# ---- the owner's own corrections of an event (type / place), from the dashboard: applied to every copy that is published, kept as long as a takedown
def _ed_path(work): return os.path.join(work, "admin", "event_edits.json")
def edits(work):
    try: E = json.load(open(_ed_path(work), encoding="utf-8"))
    except Exception: return []
    cut = time.time() - KEEP_H * 3600
    return [x for x in E if x.get("at", 0) >= cut]

def apply_edits(d, E):
    """-> (data, number of events changed)"""
    if not E or not isinstance(d, dict) or not isinstance(d.get("items"), list): return d, 0
    n = 0; out = []
    for x in d["items"]:
        e = next((e for e in E if isinstance(x, dict) and ((e.get("id") and e["id"] == x.get("id")) or (e.get("url") and e["url"] == _norm_link(x.get("url", ""))))), None)
        if e: x = dict(x, **{k: v for k, v in e["set"].items()}); n += 1
        out.append(x)
    return (dict(d, items=out) if n else d), n

def _touch(work, slug):
    """the runner publishes a file again when its time changes: the correction shows within a cycle, not with the next news"""
    try: os.utime(os.path.join(work if slug == "yemen" else os.path.join(work, slug), "events.json"))
    except OSError: pass

def edit_event(work, slug, ent, who, drop=False):
    with _lock:
        E = [x for x in edits(work) if x.get("id") != ent["id"]]
        if not drop: E.append(dict(ent, slug=slug, at=int(time.time()), by=who))
        p = _ed_path(work); os.makedirs(os.path.dirname(p), exist_ok=True)
        json.dump(E, open(p + ".tmp", "w", encoding="utf-8"), ensure_ascii=False, indent=1); os.replace(p + ".tmp", p)
    _touch(work, slug)

def copy_filtered(src, dst, work):
    """copy a feed file for publishing, taken-down items removed (a plain copy when nothing is taken down)"""
    import shutil
    e = load(work); name = os.path.basename(dst).lstrip(".").replace(".tmp", "")
    ed = edits(work) if name == "events.json" else []
    if (e or ed) and name in FILES:
        try:
            d, n = filter_data(json.load(open(src, encoding="utf-8")), e)
            d, n2 = apply_edits(d, ed); n += n2
            if n:
                json.dump(d, open(dst, "w", encoding="utf-8"), ensure_ascii=False, indent=1); return n
        except Exception: pass
    shutil.copyfile(src, dst); return 0

def _dirs(work, www, slugs):
    for s in slugs:
        yield s, (work if s == "yemen" else os.path.join(work, s)), os.path.join(www, s, "data")

def _find(work, www, slugs, key):
    """items now published that the key (link / id) names -> [(slug, item)]"""
    url = _norm_link(key); out = []
    for s, wd, dd in _dirs(work, www, slugs):
        for f in FILES:
            try: d = json.load(open(os.path.join(dd, f), encoding="utf-8"))
            except Exception: continue
            for x in d.get("items", []) if isinstance(d, dict) else []:
                if isinstance(x, dict) and (_norm_link(x.get("url", "")) == url or x.get("id") == key.strip()): out.append((s, x))
    return out

def _purge_now(work, www, slugs, entries):
    n = 0
    for s, wd, dd in _dirs(work, www, slugs):
        for d0 in (wd, dd):
            for f in FILES:
                p = os.path.join(d0, f)
                try: d = json.load(open(p, encoding="utf-8"))
                except Exception: continue
                d2, k = filter_data(d, entries)
                if k:
                    json.dump(d2, open(p + ".td.tmp", "w", encoding="utf-8"), ensure_ascii=False, indent=1); os.replace(p + ".td.tmp", p)
                    if d0 == dd: n += k
    return n

def takedown(work, www, slugs, key, who):
    """-> (removed_now, text in Arabic)"""
    key = (key or "").strip()
    if len(key) < 6: return 0, "رابط غير صالح"
    with _lock:
        hits = _find(work, www, slugs, key)
        e = load(work)[:]
        url = _norm_link(key)
        ent = {"url": url if url.startswith("http") else "", "id": "" if url.startswith("http") else key, "at": int(time.time()), "by": who,
               "h": (hits[0][1].get("h") or hits[0][1].get("title") or "")[:200] if hits else "", "slug": hits[0][0] if hits else ""}
        ent["k"] = tkey(ent["h"])
        e = [x for x in e if not (x.get("url") and x["url"] == ent["url"]) and not (x.get("id") and x["id"] == ent["id"])] + [ent]
        _save(work, e)
        n = _purge_now(work, www, slugs, [ent])
    if n: return n, "🗑 حُذف من الموقع (%d عنصر): %s" % (n, ent["h"][:120])
    return 0, "🗑 سُجّل للحذف — لم يكن ظاهراً الآن، ولن يظهر إن جُمع لاحقاً"

def undo(work, key, who):
    key = (key or "").strip(); url = _norm_link(key)
    with _lock:
        e = load(work)[:]
        keep = [x for x in e if not (x.get("url") == url or x.get("id") == key)]
        if len(keep) == len(e): return "لا يوجد حذف بهذا الرابط"
        _save(work, keep)
    return "↩️ أُلغي الحذف — يعود الخبر مع الدورة التالية للجمع إن كان ما زال ضمن النافذة"

def listing(work):
    e = load(work)
    if not e: return "لا توجد عناصر محذوفة حالياً"
    L = ["🗑 المحذوفات (آخر %d ساعة):" % KEEP_H]
    for x in sorted(e, key=lambda x: -x.get("at", 0))[:30]:
        L.append("• %s — %s" % ((x.get("h") or x.get("url") or x.get("id"))[:100], x.get("url") or x.get("id")))
    return "\n".join(L)

# ---- Telegram: the owner's chat only ------------------------------------------------------------------------------
# lenient on purpose (typed on a phone, right-to-left): '/del link', 'del link', '/dellink', 'del/ link', 'احذف link'
_END = r"(?:@\w+)?\s*/?(?=\s|https?:|t\.me|$)"
DEL = re.compile(r"^\s*/?\s*(?:del(?:ete)?|احذف|حذف)" + _END, re.I)
UNDO = re.compile(r"^\s*/?\s*(?:undo|تراجع|استرجع|استرجاع)" + _END, re.I)
DEPLOY = re.compile(r"^\s*/?\s*(?:deploy|force|انشر(?:ه)?|إنشر(?:ه)?|نشر)" + _END, re.I)
DEPLOY_HOOK = None   # set by the runner: fn(sha_prefix) -> Arabic result line (gate.force + post-deploy steps)
SHA = re.compile(r"(?:رمز النشر|الإصدار)[:\s]+([0-9a-f]{7,40})", re.I)
LIST = re.compile(r"^\s*/?\s*(?:deleted|المحذوفات)\s*/?\s*$", re.I)
LINKS = re.compile(r"(?:https?://)?(?:www\.)?t\.me/(?:s/)?\w+/\d+|(?<![\w])[0-9a-f]{10,14}(?![\w])")

def _deploy(ref):
    if not DEPLOY_HOOK: return "النشر القسري غير متاح الآن"
    try: return DEPLOY_HOOK(ref)
    except Exception as e: return "تعذّر النشر القسري: " + type(e).__name__

def handle(update, work, www, slugs, chat):
    """one Telegram update -> list of (method, params) replies. Anything not from the owner's chat is ignored."""
    out = []
    cq = update.get("callback_query")
    if cq:
        if str(((cq.get("message") or {}).get("chat") or {}).get("id")) != str(chat): return out
        data = cq.get("data") or ""
        if data.startswith("dp|"):
            msg = _deploy(data[3:]); out.append(("answerCallbackQuery", {"callback_query_id": cq.get("id"), "text": msg[:190]}))
            out.append(("sendMessage", {"chat_id": chat, "text": "📦 النشر القسري\n" + msg}))
            return out
        if data.startswith("td|"):
            n, msg = takedown(work, www, slugs, data[3:], "telegram:%s" % (cq.get("from") or {}).get("id"))
            out.append(("answerCallbackQuery", {"callback_query_id": cq.get("id"), "text": msg[:190]}))
            out.append(("sendMessage", {"chat_id": chat, "text": msg}))
        return out
    m = update.get("message") or {}
    if str((m.get("chat") or {}).get("id")) != str(chat): return out
    t = m.get("text") or ""; who = "telegram:%s" % (m.get("from") or {}).get("id")
    if DEPLOY.match(t):
        rep = m.get("reply_to_message") or {}
        mm = SHA.search(t) or SHA.search((rep.get("text") or "") + " " + (rep.get("caption") or ""))
        ref = mm.group(1) if mm else re.findall(r"\b[0-9a-f]{7,40}\b", t)[0] if re.findall(r"\b[0-9a-f]{7,40}\b", t) else ""
        if not ref: return [("sendMessage", {"chat_id": chat, "text": "📦 النشر القسري\nردّ بكلمة «انشر» على رسالة «لم يتم ⛔»، أو أرسل: انشر مع رمز النشر (مثل: انشر 592310e)."})]
        return [("sendMessage", {"chat_id": chat, "text": "📦 النشر القسري\n" + _deploy(ref)})]
    if LIST.match(t): return [("sendMessage", {"chat_id": chat, "text": listing(work)})]
    if DEL.match(t) or UNDO.match(t):
        keys = LINKS.findall(t)
        rep = m.get("reply_to_message") or {}
        if rep:   # '/del' as a REPLY to a report message: every post link in that message, in one go
            keys += LINKS.findall((rep.get("text") or "") + " " + (rep.get("caption") or ""))
            keys += [e.get("url", "") for e in (rep.get("entities") or []) if e.get("type") == "text_link" and LINKS.match(e.get("url", ""))]
        seen, uniq = set(), []
        for k in keys:
            nk = _norm_link(k)
            if nk not in seen: seen.add(nk); uniq.append(k)
        if not uniq: return [("sendMessage", {"chat_id": chat, "text": "أرسل الأمر مع رابط المنشور، مثل:\n/del https://t.me/alhadath_brk/144511\nأو ردّ على رسالة التقرير بكلمة /del لحذف كل ما فيها."})]
        if len(uniq) == 1:
            msg = takedown(work, www, slugs, uniq[0], who)[1] if DEL.match(t) else undo(work, uniq[0], who)
            return [("sendMessage", {"chat_id": chat, "text": msg})]
        shown = 0
        for k in uniq[:80]:
            if DEL.match(t): shown += takedown(work, www, slugs, k, who)[0]
            else: undo(work, k, who)
        if DEL.match(t):
            txt = "🗑 سُجّل للحذف %d رابط%s. %s" % (min(len(uniq), 80), "" if len(uniq) <= 80 else " (أول 80)",
                  ("حُذف الآن من الموقع %d عنصر ظاهر؛ والبقية لم تكن ظاهرة ولن تظهر." % shown) if shown else "لم يكن أيٌّ منها ظاهراً في الموقع، ولن يظهر لاحقاً.")
        else: txt = "↩️ أُلغي الحذف لـ %d رابط" % min(len(uniq), 80)
        out.append(("sendMessage", {"chat_id": chat, "text": txt}))
    return out

def _api(tok, method, params, timeout=20):
    body = urllib.parse.urlencode({k: (json.dumps(v, ensure_ascii=False) if isinstance(v, (dict, list)) else v) for k, v in params.items()}).encode()
    r = urllib.request.urlopen(urllib.request.Request("https://api.telegram.org/bot%s/%s" % (tok, method), data=body), timeout=timeout)
    return json.loads(r.read().decode("utf-8"))

def send_buttons(text, buttons):
    """send a message with inline «🗑 احذف» buttons: buttons = [(label, callback_data)]"""
    tok, chat = os.environ.get("TG_BOT_TOKEN", ""), os.environ.get("TG_CHAT_ID", "")
    if not tok or not chat: return False
    try:
        kb = {"inline_keyboard": [[{"text": l[:60], "callback_data": d[:64]}] for l, d in buttons[:40]]}
        _api(tok, "sendMessage", {"chat_id": chat, "text": text[:4000], "reply_markup": kb}); return True
    except Exception as e:
        print("takedown: telegram send failed:", type(e).__name__, flush=True); return False

def poll_loop(work, www, slugs):
    tok, chat = os.environ.get("TG_BOT_TOKEN", ""), os.environ.get("TG_CHAT_ID", "")
    if not tok or not chat: return
    op = os.path.join(work, "admin", "tg_offset")
    try: off = int(open(op).read().strip())
    except Exception: off = 0
    while True:
        try:
            r = _api(tok, "getUpdates", {"offset": off, "timeout": 50, "allowed_updates": ["message", "callback_query"]}, timeout=65)
            for u in r.get("result", []):
                off = max(off, u["update_id"] + 1)
                try:
                    for meth, p in handle(u, work, www, slugs(), chat): _api(tok, meth, p)
                except Exception as e: print("takedown: update failed:", type(e).__name__, flush=True)
            try: open(op, "w").write(str(off))
            except OSError: pass
        except Exception as e:
            print("takedown: poll failed:", type(e).__name__, flush=True); time.sleep(15)

def start(work, www, slugs):
    threading.Thread(target=poll_loop, args=(work, www, slugs), daemon=True, name="takedown").start()
