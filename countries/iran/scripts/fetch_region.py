#!/usr/bin/env python3
"""Alerts of the countries around the front -> region.json (rules in region_alerts.py). Official channels first (the Saudi civil defence, the Qatari news
agency), then the platform's own closed list of trusted channels, which carry the other countries' defence and interior ministries."""
import json, os, re, sys, hashlib, urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone, timedelta
from ir_common import ir_channels, TG, iso, banned
from fetch_civil import regions, CLEAR as SA_CLEAR
from backfill import walk_back
import region_alerts as R
OUT = "region.json"; ST = "region.state"
OFF = {"SaudiDCD": ("الدفاع المدني السعودي", "SA"), "QatarNewsAgency": ("وكالة الأنباء القطرية", "QA")}
def page(ch, before=None):
    u = "https://t.me/s/" + ch + ("?before=%d" % before if before else "")
    req = urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0 (rqban-feed)", "Accept-Language": "ar"})
    p = TG(); p.feed(urllib.request.urlopen(req, timeout=15).read().decode("utf-8", "replace")); return p.msgs
def text(h):
    h = re.sub(r"https?://\S+", " ", h); h = re.sub(r"#(\w+)", lambda m: m.group(1).replace("_", " "), h)
    h = re.split(r"\s(?=‎?‏?[A-Z][a-z]+ [a-z]+ )", h, maxsplit=1)[0]
    return re.sub(r"\s+", " ", re.sub(r"^\s*عاجل\s*[|:\-–]?\s*", "", h.replace("‏", "").replace("‎", ""))).strip(" |")
def rows(ch, name, off, post, t, raw):
    h = text(raw)
    if not off and banned(h): return []
    if ch == "SaudiDCD":
        if not re.search(r"إطلاق إنذار|الإنذار المبكر|زال الخطر|زوال الخطر", h): return []
        k = "clear" if SA_CLEAR.search(h) else "warn"; A = []
        rg = regions(raw + "\n") or re.findall(r"(?:محافظة|مدينة|منطقة)\s+([^\s،,.]+(?:\s+(?:الباطن|الدواسر|تنورة|مشيط))?)", h)[:1]
        for n in rg or [""]:
            la, lo = R.PL["SA"].get(n, R.C["SA"][1:]); A.append({"c": "SA", "k": k, "place": n, "lat": la, "lon": lo})
        h = "الدفاع المدني السعودي: " + ("زال الخطر" if k == "clear" else "إنذار مبكر") + ((" عن " if k == "clear" else " في ") + " و".join(rg) if rg else "")
    else: A = R.alerts(h, off)
    if ch == 'QatarNewsAgency' and 'القطري' not in h: h = re.sub(r'^(وزارة \S+)', r'\1 القطرية', h)
    return [dict(a, id=hashlib.sha1((post + a["c"] + a["place"]).encode()).hexdigest()[:12], t=t, s=name, h=h[:600], o=1 if off else 0, url="https://t.me/" + post) for a in A]
def merge(L):
    """one alert per country, kind and place within 12 minutes: the official (else the first) wording stays, the other sources are added to it"""
    o = []
    for x in sorted(L, key=lambda x: (x["t"], -x["o"])):
        ts = datetime.fromisoformat(x["t"].replace("Z", "+00:00"))
        hit = False
        for y in reversed(o):
            if (ts - datetime.fromisoformat(y["t"].replace("Z", "+00:00"))).total_seconds() > 720: break
            if y["c"] == x["c"] and y["k"] == x["k"] and (y["place"] == x["place"] or not x["place"]):
                if x["s"] not in y["s"].split("، "): y["s"] += "، " + x["s"]
                hit = True; break
        if not hit: o.append(dict(x))
    return o
if __name__ == "__main__":
    now = datetime.now(timezone.utc); CH = {c["ch"]: (c["name"], None) for c in ir_channels()}; CH.update(OFF)
    try: old = json.load(open(OUT, encoding="utf-8"))
    except Exception: old = {}
    try: state = json.load(open(ST, encoding="utf-8"))
    except Exception: state = {}
    dirty = [0]; by = {x["id"]: x for x in state.get("raw", [])}; ok = 0
    def first(ch):
        try: return page(ch)
        except Exception as e: return e
    with ThreadPoolExecutor(max_workers=9) as ex: pre = dict(zip(CH, ex.map(first, list(CH))))
    fresh = {}
    for ch, (name, off) in CH.items():
        m = pre[ch]
        if isinstance(m, Exception): print("fail", ch, type(m).__name__); continue
        ok += 1
        try: m = walk_back(ch, m, page, state, dirty, now, iso)
        except Exception as e: print("walk", ch, type(e).__name__)
        for x in m:
            t = iso(x["time"])
            if x["text"].strip() and t:
                for r in rows(ch, name, off, x["post"], t, x["text"]): fresh[r["id"]] = r
    if not ok: print("all channels failed; keep old"); sys.exit(0)
    by.update(fresh); lim = (now - timedelta(hours=24)).strftime("%Y-%m-%dT%H:%M:%SZ")
    raw = sorted((x for x in by.values() if x["t"] >= lim), key=lambda x: (x["t"], x["id"]))
    if dirty[0] or raw != state.get("raw"): state["raw"] = raw; json.dump(state, open(ST + ".tmp", "w", encoding="utf-8"), ensure_ascii=False); os.replace(ST + ".tmp", ST)
    items = merge(raw)[::-1][:150]
    if items == old.get("items"): print("no change"); sys.exit(0)
    json.dump({"updated": now.strftime("%Y-%m-%dT%H:%M:%SZ"), "items": items}, open(OUT + ".tmp", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":")); os.replace(OUT + ".tmp", OUT)
    print("saved", len(items))
