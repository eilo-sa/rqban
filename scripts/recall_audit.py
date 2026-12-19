#!/usr/bin/env python3
"""Coverage audit: does the platform show everything its approved sources said?
Reads every approved Telegram channel directly for the last N hours (all pages), keeps the posts about the country
(the same relevance and safety filters as the feed), and compares with the live site:
  - missing_feed: a post that never reached the news feed (fetch / source problem)
  - missing_map:  an incident-like post (strike, clash, shelling, casualties...) that is in the feed but not on the map,
                  with the reason the rules give (no kind / no place / heard only / summary)
Usage: python3 scripts/recall_audit.py [yemen|lebanon] [hours=24]   (network; read-only; prints JSON)
Imports only rule modules (nothing that fetches or writes on load) and never geocodes over the network.
Run by the hourly accuracy check; anything in missing_* is a defect to fix at its root, not by hand."""
import sys, os, re, json, urllib.request
from datetime import datetime, timezone, timedelta
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
C = (sys.argv[1] if len(sys.argv) > 1 else "yemen"); H = float(sys.argv[2]) if len(sys.argv) > 2 else 24
sys.path.insert(0, HERE)
if C == "lebanon": sys.path.insert(0, os.path.join(ROOT, "countries", "lebanon", "scripts"))   # first: Lebanon's own fetch_events / rules, never Yemen's
import tempfile; os.chdir(os.environ.get("RQ_AUDIT_WORK") or tempfile.mkdtemp(prefix="rq_audit_"))   # rule modules write small caches in the cwd: never inside the repo checkout
os.environ.setdefault("RQ_OFFLINE", "1")   # never geocode over the network from here
from fetch_civil import TG, iso
if C == "lebanon":
    import lb_common as L, fetch_events as F
    CHS = [{"ch": c["ch"], "name": c["name"]} for c in L.lb_channels()]
    from promo import is_promo
    KEY, SKIP = L.KEY, L.SKIP
    rel = lambda h: len(h.split()) >= 6 and L.KEY.search(h) and not L.SKIP.search(h) and not L.banned(h) and not L.foreign_only(h) and not is_promo(h)   # the Lebanon feed's own filter
elif C == "iran":   # Iran's own rules (closed channel list, non-Iranian-official outlets), never Yemen's
    sys.path.insert(0, os.path.join(ROOT, "countries", "iran", "scripts"))
    import ir_common as IC, fetch_events as F
    from promo import is_promo
    CHS = [{"ch": c["ch"], "name": c["name"]} for c in IC.ir_channels()]; KEY, SKIP = IC.KEY, IC.SKIP
    rel = lambda h: len(h.split()) >= 6 and IC.KEY.search(h) and not IC.SKIP.search(h) and not IC.banned(h) and not is_promo(h)
elif C == "iraq":   # Iraq's own rules (neutral room, closed channel list)
    sys.path.insert(0, os.path.join(ROOT, "countries", "iraq", "scripts"))
    import iq_common as QC, fetch_events as F
    from promo import is_promo
    CHS = [{"ch": c["ch"], "name": c["name"]} for c in QC.iq_channels()]; KEY, SKIP = QC.KEY, QC.SKIP
    rel = lambda h: len(h.split()) >= 6 and QC.KEY.search(h) and not QC.SKIP.search(h) and not QC.banned(h) and not is_promo(h)
elif C == "palestine":   # occupied Palestine's own rules
    sys.path.insert(0, os.path.join(ROOT, "countries", "palestine", "scripts"))
    import ps_common as PC, fetch_events as F
    from promo import is_promo
    CHS = [{"ch": c["ch"], "name": c["name"]} for c in PC.ps_channels()]; KEY, SKIP = PC.KEY, PC.SKIP
    rel = lambda h: len(h.split()) >= 6 and PC.KEY.search(h) and not PC.SKIP.search(h) and not PC.banned(h) and not is_promo(h) and not PC.foreign_only(h)
elif C == "sudan":   # Sudan's own rules and closed channel list
    sys.path.insert(0, os.path.join(ROOT, "countries", "sudan", "scripts"))
    import sd_common as SC, fetch_events as F
    from promo import is_promo
    CHS = [{"ch": c["ch"], "name": c["name"]} for c in SC.sd_channels()]; KEY, SKIP = SC.KEY, SC.SKIP
    rel = lambda h: len(h.split()) >= 6 and SC.KEY.search(h) and not SC.SKIP.search(h) and not SC.banned(h) and not is_promo(h)
else:
    import fetch_ticker as T, fetch_events as F
    CHS = T.channels(); KEY, SKIP = T.KEY, T.SKIP
    rel = lambda h: len(h.split()) >= 6 and KEY.search(h) and not SKIP.search(h) and not T.BAN.search(h)
def clean(t):   # as the feed does it: first paragraph (plus the next when it is only a caption), no links or hashtags
    t = re.sub(r"https?://\S+", " ", t); t = re.sub(r"#(\w+)", lambda m: m.group(1).replace("_", " "), t).replace("\u200f", "").replace("\u200e", "")
    ps = [re.sub(r"\s+", " ", p).strip(" |:-") for p in re.split(r"\n\s*\n", t.strip())]; ps = [p for p in ps if p]
    out = ps[0] if ps else ""
    for p in ps[1:3]:
        if len(out.split()) >= 8: break
        out += " — " + p
    return out
INCIDENT = re.compile(r"غارة|غارات|قصف|اشتباك|مواجهات|معارك|هجوم|استهدف|مقتل|قتلى|قتيل|جرحى|إصابة|إصابات|انفجار|انفجارات|صاروخ|مسيّرة|مسيرة|قذائف|قذيفة|مدفعي|كمين|عبوة|لغم|توغل|اغتيال|اختطاف|إطلاق نار|دمّر|دمر|تدمير|إغلاق طريق|قطع طريق")
now = datetime.now(timezone.utc)
def page(ch, before=None):
    u = "https://t.me/s/" + ch + ("?before=%d" % before if before else "")
    p = TG(); p.feed(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0 (rqban-audit)", "Accept-Language": "ar"}), timeout=20).read().decode("utf-8", "replace")); return p.msgs
posts = []
for c in CHS:
    before = None
    for _ in range(40):
        try: ms = page(c["ch"], before)
        except Exception as e: print("fail", c["ch"], e, file=sys.stderr); break
        if not ms: break
        old = False
        for m in ms:
            t = iso(m["time"]) if m.get("time") else None
            if not t: continue
            if now - datetime.fromisoformat(t.replace("Z", "+00:00")) > timedelta(hours=H): old = True; continue
            posts.append({"s": c["name"], "t": t, "raw": m["text"].strip(), "url": "https://t.me/" + m["post"]})
        ids = [int(m["post"].split("/")[-1]) for m in ms if m["post"].split("/")[-1].isdigit()]
        if old or not ids: break
        before = min(ids)
def live(f, key="items"):
    if os.environ.get("RQ_LIVE_DIR"):   # on the server: the published files themselves
        return json.load(open(os.path.join(os.environ["RQ_LIVE_DIR"], C, "data", f + ".json"), encoding="utf-8")).get(key, [])
    req = urllib.request.Request("https://rqban.app/%s/data/%s.json" % (C, f), headers={"User-Agent": "Mozilla/5.0 (rqban-audit)"})
    return json.load(urllib.request.urlopen(req, timeout=20)).get(key, [])
feed = [re.sub(r"\W", "", x.get("h", "")) for x in live("breaking")]
evs = live("events")
# an event's own report plus the «explosions heard» reports it absorbed (scripts/boom.py): those are on the map, inside the event they explain
ALLT = [x for e in evs for x in [e.get("title", "")] + list(e.get("heard") or [])]
mapt = [re.sub(r"\W", "", x) for x in ALLT]
from dedupe import same_story
FEED = live("breaking"); FEED_UPDATED = ""
try:
    _doc = (json.load(open(os.path.join(os.environ["RQ_LIVE_DIR"], C, "data", "breaking.json"), encoding="utf-8")) if os.environ.get("RQ_LIVE_DIR")
            else json.load(urllib.request.urlopen(urllib.request.Request("https://rqban.app/%s/data/breaking.json" % C, headers={"User-Agent": "Mozilla/5.0 (rqban-audit)"}), timeout=20)))
    FEED_UPDATED = _doc.get("updated", "")
except Exception: pass
FEEDH = [x.get("h", "") for x in FEED]
try: HELDH = [x.get("h", "") for x in live("breaking", "held")]   # withheld on purpose as article / opinion: reported in the ticker report, not here
except Exception: HELDH = []
heldk = [re.sub(r"\W", "", x) for x in HELDH]
MAPH = ALLT
# the feed keeps a limited window: compare only what is newer than its oldest item (older posts have aged out, not been missed)
FROM = min([x["t"] for x in FEED if x.get("t")] or [now.strftime("%Y-%m-%dT%H:%M:%SZ")])
def covered(h, t):   # an event of the same kind, within 3 h, whose place or governorate the post names: the same incident told differently
    kd = F.kind(h)
    if not kd: return False
    T0 = datetime.fromisoformat(t.replace("Z", "+00:00"))
    for e in evs:
        try: dt = abs((datetime.fromisoformat(e["t"].replace("Z", "+00:00")) - T0).total_seconds())
        except Exception: continue
        if dt <= 3 * 3600 and e.get("type") == kd and any(n and n in h for n in (e.get("place"), e.get("gov"))): return True
    return False
def inlist(h, L, raw):   # the same post, or the same story told by another outlet (merged into one item on purpose)
    k = re.sub(r"\W", "", h)
    return any(k[:40] in x or x[:40] in k for x in L if x) or any(same_story(h, r) for r in raw if r)
# a post younger than the grace period may still be on its way to the map (the feeds run every few seconds): judged next run
GRACE_T = (now - timedelta(minutes=float(os.environ.get("RQ_AUDIT_GRACE_MIN", "5")))).strftime("%Y-%m-%dT%H:%M:%SZ")
seen = set(); out = {"country": C, "hours": H, "checked_at": now.strftime("%Y-%m-%dT%H:%M:%SZ"), "posts_read": len(posts), "relevant": 0, "missing_feed": [], "missing_map": []}
for p in sorted(posts, key=lambda x: x["t"]):
    h = clean(p["raw"])
    h = re.sub(r"^عاجل\s*[|:\-–]?\s*", "", h)
    k = re.sub(r"\W", "", h)[:50]
    if not h or k in seen or not rel(h) or p["t"] < FROM or p["t"] > GRACE_T: continue
    seen.add(k); out["relevant"] += 1
    row = {"t": p["t"], "s": p["s"], "h": h[:200], "url": p["url"]}
    if not inlist(h, feed, FEEDH):
        if not inlist(h, heldk, HELDH): out["missing_feed"].append(row)
        continue
    if INCIDENT.search(h) and not inlist(h, mapt, MAPH) and not covered(h, p["t"]):
        kd = F.kind(h)
        why = "no_kind" if not kd else "kind=" + kd
        if C == "yemen":
            if F.SUMMARY.search(h): why = "summary_of_past_day"
            elif kd:
                try:
                    if not F.locate(h, kd): why = "no_place | kind=" + kd
                except Exception: pass
        elif C == "lebanon":
            if kd and not F.locate(h): why = "no_place | kind=" + kd
        elif kd and not F.place(h): why = "no_place | kind=" + kd
        if C == "yemen" and re.search(r"الرياض|جازان|جيزان|نجران|أبها|خميس مشيط|ظهران الجنوب|السعودية|المملكة", h) and kd in ("drone", None):
            why += " | target in the Kingdom: no point inside Saudi territory (rule)"
        row["why"] = why; out["missing_map"].append(row)
def _kw(rx, h):
    m = rx.search(h) if rx else None
    return (m.group(0) if m else "").strip()
for r in out["missing_feed"]:   # the filters did NOT block it (it passed relevance, skip, ban): the cause is in fetching / merging, say so with the evidence
    h = r["h"]
    r["kw"] = _kw(KEY, h)
    try: r["post_age_min"] = int((now - datetime.fromisoformat(r["t"].replace("Z", "+00:00"))).total_seconds() / 60)
    except Exception: pass
    try: r["feed_age_min"] = int((now - datetime.strptime(FEED_UPDATED, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)).total_seconds() / 60)
    except Exception: pass
for r in out["missing_map"]:
    h = r["h"]; r["kw"] = _kw(INCIDENT, h); r["kind"] = F.kind(h)
print(json.dumps(out, ensure_ascii=False, indent=1))
