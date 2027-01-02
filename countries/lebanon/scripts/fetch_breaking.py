#!/usr/bin/env python3
"""Real-time breaking news about Lebanon from the public Telegram channels of the trusted outlets
(same closed whitelist as Yemen minus the Yemeni outlet). Writes breaking.json in this country's work folder."""
import json, os, re, sys, hashlib, urllib.request
from datetime import datetime, timezone, timedelta
from lb_common import lb_channels, TG, iso, banned, KEY, SKIP, foreign_only
from promo import is_promo, untag, note
from content_type import classify, foreign_subject, strip_decor, ticker_rules, hold, untash, ticker_place
OUT = "breaking.json"
CH = {c["ch"]: (c["name"], c["tier"], c["brk"]) for c in lb_channels()}
# what a post IS (news / opinion / teaser …) and whether it is urgent come from scripts/content_type.py and the map's own
# incident rules: «عاجل» means a field incident now, never a statement or an analysis (owner, 15 Dec)
INC, URGF = ticker_rules("lebanon")
def urgent(h, brk): return bool(URGF(h)) if URGF else bool(brk)
def tidy(x):
    x = re.sub(r"\s*%0[AaDd]|%20", " ", x)                                           # a raw url-encoded newline that some posts carry
    x = re.sub(r"\s*[—–-]\s*[A-Z][a-z]+ \d{1,2}, \d{4} at \d{1,2}:\d{2}\s?[AP]M", "", x)   # LBCI appends an English timestamp line
    x = re.sub(r"\s*(?:LBCINews|LBCI News)\s*$", "", x)
    x = re.sub(r"[ً-ْٰـ]", "", x)                                  # MTV writes with full vowel marks: they break keyword matching
    x = re.sub(r"\s*(?:للتفاصيل|[أا]خبار\s*الجديد|بالفيديو\s*:?\s*$).*$", "", x)            # Al Jadeed / MTV link teasers and trailing tags
    x = re.sub(r"\s*@\w+", "", x)                                                          # arrows / emoji are cut after the post is judged (content_type)
    x = re.sub(r"\s*LBCI\w*(?:\s+[A-Za-z]\w*)*(?:\s+لبنان)?\s*$", "", x)                    # LBCI hashtag tail: 'LBCI LBCILebanon LBCINews BreakingNews Lebanon لبنان'
    x = untag(x)                                                                             # 'الجديد نشرة الأخبار لبنان …' programme tag
    x = re.sub(r"\s*(?:الجديد\s+)?وهلق شو\s*$|\s*الجديد\s*$", "", x)                         # programme / outlet name glued to the end
    return x.strip()
def clean(t):
    t = re.sub(r"https?://\S+", " ", t)
    t = re.sub(r"#(\w+)", lambda m: m.group(1).replace("_", " "), t)
    t = untash(t.replace("‏", "").replace("‎", ""))
    paras = [re.sub(r"\s+", " ", p).strip(" |:-") for p in re.split(r"\n\s*\n", t.strip())]
    paras = [p for p in paras if p]
    out = paras[0] if paras else ""
    for p in paras[1:3]:
        if len(out.split()) >= 8: break
        out += " — " + p
    return tidy(out)
def good(h): return len(h.split()) >= 6 and KEY.search(h) and not SKIP.search(h) and not banned(h) and not foreign_only(h) and not is_promo(h)
now = datetime.now(timezone.utc)
try: _OLD = json.load(open(OUT, encoding="utf-8"))
except Exception: _OLD = {}
old = _OLD.get("items", []); PROMO = _OLD.get("promo", []); HELD = _OLD.get("held", [])
for _o in old: _o["h"] = untash(_o.get("h", ""))
for _x in old:
    if is_promo(_x.get("h", "")): note(PROMO, _x["h"], _x.get("s"), _x.get("t"))
for _x in old: _x["h"] = strip_decor(tidy(_x.get("h", "")))
names = {v[0] for v in CH.values()}
by = {x["id"]: x for x in old if x.get("s") in names and good(x["h"]) and classify(x["h"], INC)[0] == "news" and not foreign_subject(x["h"], INC, "lebanon") and now - datetime.fromisoformat(x["t"].replace("Z", "+00:00")) < timedelta(hours=24)}
for _x in old:   # an item published under older rules that is now an article / teaser leaves the ticker and is reported
    if _x.get("id") not in by and _x.get("h") and classify(_x["h"], INC)[0] != "news": hold(HELD, _x["h"], _x.get("s"), _x.get("t"), _x.get("url"), *classify(_x["h"], INC))
for _x in by.values(): _x["u"] = 1 if _x.get("tr", 9) <= 2 and urgent(_x["h"], _x.get("u")) else 0   # re-judged every cycle with the current rules
seen = {re.sub(r"\W", "", x["h"])[:50] for x in by.values()}
def page(ch, before=None):
    u = "https://t.me/s/" + ch + ("?before=%d" % before if before else "")
    req = urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0 (rqban-feed)", "Accept-Language": "ar"})
    p = TG(); p.feed(urllib.request.urlopen(req, timeout=15).read().decode("utf-8", "replace")); return p.msgs
try: STATE = json.load(open("backfill.state", encoding="utf-8"))
except Exception: STATE = {}
STATE_DIRTY = [0]
from backfill import walk_back
ok = 0
def _first(ch):   # newest page of every channel fetched at the same time (a cycle = the slowest channel, not the sum)
    try: return page(ch)
    except Exception as e: return e
from concurrent.futures import ThreadPoolExecutor
with ThreadPoolExecutor(max_workers=8) as _ex: PRE = dict(zip(CH, _ex.map(_first, list(CH))))
had = {x["id"] for x in by.values()}; NEWD = []   # ids already known before this cycle
for ch, (name, tier, brk) in CH.items():
    msgs = []
    try:
        msgs = PRE.get(ch)
        if isinstance(msgs, Exception) or msgs is None: raise msgs or RuntimeError("no page")
        ok += 1
        msgs = walk_back(ch, msgs, page, STATE, STATE_DIRTY, now, iso)
    except Exception as e:
        print("fail", ch, e); continue
    for m in msgs:
        raw = m["text"].strip(); t = iso(m["time"])
        if not raw or not t or now - datetime.fromisoformat(t.replace("Z", "+00:00")) > timedelta(hours=24): continue
        h = clean(raw)
        if is_promo(h): note(PROMO, h, name, t); continue                                   # bulletin / programme plug: not news
        if len(h) < 20 or not good(h): continue
        h = re.sub(r"^عاجل\s*[|:\-–]?\s*", "", h)
        cls, why = classify(h, INC)   # judged before the decoration goes: a trailing ⬇️ says 'read the article'
        if cls == "news" and foreign_subject(h, INC, "lebanon"): cls, why = "foreign", "الموضوع شأن طرف غير لبناني (الحوثي / اليمن / العراق …) وليس حدثاً في لبنان"
        h = strip_decor(h)[:2000]
        if cls != "news": hold(HELD, h, name, t, "https://t.me/" + m["post"], cls, why); continue   # article / opinion / teaser: kept for the report, not in the ticker
        u = urgent(h, brk)
        k = re.sub(r"\W", "", h)[:50]
        pid = ch + "/" + m["post"].split("/")[-1]
        if k in seen and pid not in by: continue
        seen.add(k)
        by[pid] = {"id": hashlib.sha1(pid.encode()).hexdigest()[:12], "t": t, "s": name, "h": h, "url": "https://t.me/" + m["post"],
                   "tr": tier, "u": 1 if u and tier <= 2 else 0, "tg": 1}
        if by[pid]["id"] not in had and had: NEWD.append(now.timestamp() - datetime.fromisoformat(t.replace("Z", "+00:00")).timestamp())
if STATE_DIRTY[0]: json.dump(STATE, open("backfill.state", "w", encoding="utf-8"))
try:
    import latency; latency.record(NEWD)
except Exception as _e: print("latency log failed:", _e)
# AI reader (scripts/ticker_ai.py): what the rules let through but could not settle is read before it is shown;
# a field incident never waits. An urgent post with no place found is flagged q=1 for the «عاجل مشكوك فيه» report.
# where an urgent item happened, so the page can fly the map to it the moment it is shown (kept once found)
WHERE = ticker_place("lebanon")
for _x in by.values():
    if _x.get("u") and not _x.get("g") and WHERE:
        _g = WHERE(_x["h"])
        if _g: _x["g"] = _g
import ticker_ai
AIC = ticker_ai.load()
try:
    _ask = sorted((x for x in by.values() if ticker_ai.needs(x["h"], x.get("u")) and not ticker_ai.verdict(AIC, x["h"])), key=lambda x: x["t"], reverse=True)
    _pub = {x.get("id") for x in old}
    if _ask and ok and ticker_ai.on() and any(x.get("u") and x["id"] not in _pub for x in by.values()):
        # a new urgent post is published NOW; only the new posts that wait for the reader are left out of this first write
        _wait = {x["id"] for x in _ask if x["id"] not in _pub}
        _early = sorted([x for x in by.values() if x["id"] not in _wait], key=lambda x: x["t"], reverse=True)[:80]
        json.dump({"updated": now.strftime("%Y-%m-%dT%H:%M:%SZ"), "items": _early, "promo": PROMO, "held": HELD}, open(OUT + ".tmp", "w", encoding="utf-8"), ensure_ascii=False, indent=1); os.replace(OUT + ".tmp", OUT)
    if ticker_ai.judge("lebanon", [(x["h"], x.get("s", "")) for x in _ask], AIC): ticker_ai.save(AIC)
except Exception as _e: print("ticker AI failed:", type(_e).__name__)
if ok: ticker_ai.release(HELD, by, {c[0] for c in CH.values()})
for _pid, _x in list(by.items()):
    _v = ticker_ai.verdict(AIC, _x["h"])
    if ticker_ai.statement(_v, _x["h"]): _x["st"] = 1; _x["u"] = 0; _x.pop("q", None); continue   # a top official's words: ordinary news, never urgent, never on the map
    if _v: _x.pop("st", None)
    if _v and _v.get("c") != "news":
        hold(HELD, _x["h"], _x.get("s"), _x.get("t"), _x.get("url"), "ai:" + _v["c"], "القارئ الآلي: " + (_v.get("why") or ticker_ai.LABEL_AR.get(_v["c"], ""))); del by[_pid]; continue
    if _v and _v.get("u") and _x.get("tr", 9) <= 2: _x["u"] = 1
    _x.pop("q", None)
    if _x.get("u") and INC:
        try:
            if not INC(_x["h"]): _x["q"] = 1
        except Exception: pass
from dedupe import load_place_names, merge_stories
_PLACES = load_place_names("geo_lb.tsv", os.path.join(os.path.dirname(os.path.abspath(__file__)), "seed_places.json"), os.path.join(os.path.dirname(os.path.abspath(__file__)), "landmarks.json"))
before = len(by)
items = sorted(merge_stories(list(by.values()), _PLACES), key=lambda x: x["t"], reverse=True)[:80]   # one item per story, however many outlets carried it
if before != len(items): print("merged", before - len(items), "duplicate stories")
if not ok: print("all channels failed; keep old"); sys.exit(0)
PROMO = [x for x in PROMO if x.get("t") and now - datetime.fromisoformat(x["t"].replace("Z", "+00:00")) < timedelta(hours=24)]
HELD = [x for x in HELD if x.get("t") and now - datetime.fromisoformat(x["t"].replace("Z", "+00:00")) < timedelta(hours=24)]
if items == sorted(old, key=lambda x: x["t"], reverse=True)[:80] and PROMO == _OLD.get("promo", []) and HELD == _OLD.get("held", []): print("no change"); sys.exit(0)
json.dump({"updated": now.strftime("%Y-%m-%dT%H:%M:%SZ"), "items": items, "promo": PROMO, "held": HELD}, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("saved", len(items), "urgent", sum(x["u"] for x in items), "held", len(HELD))
