#!/usr/bin/env python3
"""Iran map events (phase 5 trial): turns the trusted breaking news (breaking.json) into map events using ir_events.py.
Honest by construction: an event is placed ONLY when the text names exactly one known place; the position is that place's
centre with an uncertainty radius (km) from its accuracy class, never a precise strike point. Unplaced items are only counted."""
import json, os, re, hashlib
from datetime import datetime, timezone, timedelta
HERE = os.path.dirname(os.path.abspath(__file__))
import sys; sys.path.insert(0, HERE)
import ir_events as E
KEEP_H = 72
RADIUS = {1: 2, 2: 6, 3: 25}   # km by the place's accuracy class
DUP_H = 3   # the same kind at the same place within 3 h = one incident (owner, 22 Dec: one Tehran car bomb showed as 11 pins)
def _ts(e): return datetime.fromisoformat(e["t"].replace("Z", "+00:00"))
def merge_runs(ev):
    """ONE event per incident across every fetch, not only inside one batch: a later report of the same incident (same kind,
    same place, within DUP_H of the first report) adds its outlet to the first report instead of adding a new pin."""
    out = []
    for e in sorted(ev, key=lambda e: e["t"]):
        for o in out:
            if o["type"] == e["type"] and o["place"] == e["place"] and abs((_ts(e) - _ts(o)).total_seconds()) < DUP_H * 3600:
                for s_ in (e.get("srcs") or [e.get("src")]):
                    if s_ and s_ not in o["srcs"]: o["srcs"].append(s_)
                break
        else: out.append(e)
    # 2 Jan: «مقتل 4 في الهجمات على بندر عباس», «ارتفاع القتلى…»: the toll of a strike already on the map (24 h) joins it; explosions heard there earlier that
    # night (12 h) were that strike. With nothing before it the toll report is the strike's own pin.
    for b in [e for e in out if e["type"] == "strike" and E.toll(e.get("title", ""))]:
        P = [o for o in out if o is not b and o["place"] == b["place"] and _ts(o) <= _ts(b)]
        S = [o for o in P if o["type"] == "strike" and (_ts(b) - _ts(o)).total_seconds() <= 24 * 3600]
        B = [o for o in P if o["type"] in ("boom", "blast") and (_ts(b) - _ts(o)).total_seconds() <= 12 * 3600]
        if S:
            o = S[-1]; o["srcs"] += [s_ for s_ in b["srcs"] if s_ not in o["srcs"]]; out.remove(b)
        elif B:
            b["t"] = B[0]["t"]; b["srcs"] += [s_ for o in B for s_ in o["srcs"] if s_ not in b["srcs"]]
            out = [e for e in out if not any(e is o for o in B)]
    # «دوي انفجار في بندر عباس» then «مشاهد للحظة الانفجار في بندر عباس» 19 min later: the sound is explained by the blast / strike / sea report at the same place (1 Jan)
    for b in [e for e in out if e["type"] == "boom"]:
        for o in out:
            if o is not b and o["type"] in ("blast", "strike", "naval", "fire", "intercept") and o["place"] == b["place"] and abs((_ts(o) - _ts(b)).total_seconds()) <= 7200:
                for s_ in b.get("srcs") or []:
                    if s_ and s_ not in o["srcs"]: o["srcs"].append(s_)
                if _ts(b) < _ts(o): o["t"] = b["t"]
                out.remove(b); break
    # 1 Jan: «صورة متداولة للانفجارات في مدينة مشهد» then «مقاتلة استهدفت مبنى… في مشهد»: the explosions seen are the strike at the same place
    # 1 Jan: «أكسيوس: إسرائيل حاولت اغتيال المرشد… في مشهد» is the Mashhad strike already on the map, told as its target
    for b in [e for e in out if e["type"] == "security" and re.search(r"اغتيال", e.get("title", ""))]:
        for o in out:
            if o is not b and o["type"] == "strike" and o["place"] == b["place"] and abs((_ts(o) - _ts(b)).total_seconds()) <= 3 * 3600:
                for s_ in b.get("srcs") or []:
                    if s_ and s_ not in o["srcs"]: o["srcs"].append(s_)
                out.remove(b); break
    for b in [e for e in out if e["type"] == "blast"]:
        for o in out:
            if o is not b and o["type"] == "strike" and o["place"] == b["place"] and abs((_ts(o) - _ts(b)).total_seconds()) <= 7200:
                for s_ in b.get("srcs") or []:
                    if s_ and s_ not in o["srcs"]: o["srcs"].append(s_)
                if _ts(b) < _ts(o): o["t"] = b["t"]
                out.remove(b); break
    # 1 Jan: the navy's «حرائق في ناقلتي نفط… إثر اصطدامهما بألغام… شرقي مضيق هرمز» and two hours later the IRGC's «حرائق بناقلتي نفط إثر اصطدامهما بألغام
    # شرقي مضيق هرمز وشمال جزيرة أم الغنم» were one mine incident on two pins 25 km apart
    i = 0
    while i < len(out):
        a = out[i]; j = i + 1
        while j < len(out):
            b = out[j]
            if a["type"] == b["type"] == "naval" and abs((_ts(a) - _ts(b)).total_seconds()) < DUP_H * 3600 and abs(a["lat"] - b["lat"]) < .5 and abs(a["lon"] - b["lon"]) < .5 and all(re.search(r"لغم|ألغام|الغام|بلغم|بألغام|بالغام", x.get("title", "")) for x in (a, b)):
                for s_ in b.get("srcs") or []:
                    if s_ and s_ not in a["srcs"]: a["srcs"].append(s_)
                del out[j]
            else: j += 1
        i += 1
    return out
# page icon types (the page's TYP): the rules' neutral kinds
TYPE = {"strike": "strike", "intercept": "intercept", "blast": "blast", "fire": "fire", "protest": "protest", "security": "security", "outage": "outage", "naval": "naval", "seize": "seize", "gnss": "gnss", "mov": "mov", "boom": "boom"}

# ---- the hooks scripts/content_type.ticker_rules / ticker_place expect from a country's fetch_events
def kind(h): return E.kind(h)
def place(h):
    p = (E.places(h, E.kind(h)) or [None])[0]
    return (p["ar"], p["lat"], p["lon"]) if p else None
def locate(h, k=None): return None

def pos(p): return {"place": p["ar"], "lat": p["lat"], "lon": p["lon"], "prec": 1 if p["acc"] == 1 else 3 if p["acc"] > 3 else 2, "approx": p.get("r") or RADIUS.get(p["acc"], 25)}
def build(items, now):
    out, unplaced, nokind, skipped = [], 0, 0, []
    for x in sorted(items, key=lambda i: i["t"]):
        h = x.get("h", ""); ev = E.event(h)
        if not ev: nokind += 1; skipped.append({"t": x["t"], "s": x.get("s"), "h": h[:140], "why": "no_kind"}); continue
        if not ev["place"]: unplaced += 1; skipped.append({"t": x["t"], "s": x.get("s"), "h": h[:140], "why": "no_place", "kind": ev["kind"]}); continue
        for n, p in enumerate(ev["places"]):   # one pin per town named
            e = {"id": x["id"] + ("~%d" % n if n else ""), "t": x["t"], "type": TYPE[ev["kind"]], "role": None, "side": None, "gv": 1, "title": h, "src": x.get("s"), "tr": x.get("tr", 2),
                 "srcs": [x.get("s")], "url": x.get("url"), "gov": None, "actors": ev["actors"], "claim": ev.get("claim"), **pos(p)}
            if len(ev["places"]) > 1: e["multi"] = len(ev["places"])
            for o in out:   # the same incident from several outlets = ONE event (same kind, same place, within DUP_H)
                if o["type"] == e["type"] and o["place"] == e["place"] and abs((_ts(e) - _ts(o)).total_seconds()) < DUP_H * 3600:
                    if e["src"] not in o["srcs"]: o["srcs"].append(e["src"])
                    break
            else: out.append(e)
    return out, unplaced, nokind, skipped

def main():
    now = datetime.now(timezone.utc)
    try: items = [x for x in json.load(open("breaking.json", encoding="utf-8")).get("items", []) if not x.get("st")]
    except Exception: items = []
    try: old = json.load(open("events.json", encoding="utf-8")).get("items", [])
    except Exception: old = []
    from approved_sources import keep_events; from ir_common import ir_channels
    old = keep_events(old, {c["name"] for c in ir_channels()})   # what a removed source had reported leaves the map
    ev, unplaced, nokind, skipped = build(items, now)
    have = {e["id"] for e in ev}
    for e in old:   # keep what was already placed for 72 h, re-checked against the current rules (a rule that no longer reads it as an event drops it)
        try: age = (now - datetime.fromisoformat(e["t"].replace("Z", "+00:00"))).total_seconds() / 3600
        except Exception: continue
        if e["id"] in have or age >= KEEP_H: continue
        n = E.event(e.get("title", ""))
        if not n: continue
        L = n["places"]   # re-read with today's rules: a better kind or a more exact place replaces the old one
        if L:
            i = int(e["id"].split("~")[1]) if "~" in e["id"] else 0
            p = next((q for q in L if q["ar"] == e["place"]), L[i] if i < len(L) else None)
            if not p: continue
            e.update({"type": TYPE[n["kind"]], **pos(p)}); e.pop("multi", None)
            if len(L) > 1: e["multi"] = len(L)
        e["claim"] = n.get("claim")
        ev.append(e)
    ev = merge_runs(ev)
    ev.sort(key=lambda e: e["t"], reverse=True)
    try:
        sys.path.insert(0, os.path.join(HERE, "..", "..", "..", "scripts")); import review_core; review = review_core.apply(ev[:160], country="iran")
    except Exception as ex: print("review apply skipped:", ex); review = {"on": False}
    import icon_check; icon_check.apply(ev)   # the icon must be proven by the text, every event, every run (each second)
    doc = {"updated": now.strftime("%Y-%m-%dT%H:%M:%SZ"), "keep_h": KEEP_H, "review": review, "audit": {"unplaced": unplaced, "no_kind": nokind, "input": len(items), "skipped": skipped[-30:][::-1]}, "items": ev[:160]}
    try: prev = json.load(open("events.json", encoding="utf-8"))
    except Exception: prev = {}
    if prev.get("items") == doc["items"] and prev.get("audit") == doc["audit"]: print("no change"); return
    json.dump(doc, open("events.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("saved", len(ev), "events; unplaced", unplaced)
if __name__ == "__main__": main()
