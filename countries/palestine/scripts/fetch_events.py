#!/usr/bin/env python3
"""Occupied-Palestine map events: turns the trusted breaking news (breaking.json) into map events using ps_events.py.
An event is placed ONLY when the text names exactly one known place; the position is that place's centre with an
uncertainty radius (km) from its accuracy class, never a precise strike point. Unplaced items are only counted.
side (Gaza only) = hou where the occupation army is deployed, gov the rest of the Strip."""
import json, os, re, sys
from datetime import datetime, timezone, timedelta
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import ps_events as E
KEEP_H = 72
RADIUS = {1: 2, 2: 6, 3: 25, 4: 80}   # 4 = only the state is named: its centre, a wide ring
DUP_H = 1.5   # the same kind at the same place within 1.5 h = one incident, across every fetch (owner, 22 Dec)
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
    return out

def kind(h): return E.kind(h)
def place(h):
    p = E.place(h)
    return (p["ar"], p["lat"], p["lon"]) if p else None
def locate(h, k=None): return None

def build(items, now):
    out, unplaced, nokind, skipped = [], 0, 0, []
    for x in sorted(items, key=lambda i: i["t"]):
        h = x.get("h", ""); ev = E.event(h)
        if not ev: nokind += 1; skipped.append({"t": x["t"], "s": x.get("s"), "h": h[:140], "why": "no_kind"}); continue
        if not ev["place"]: unplaced += 1; skipped.append({"t": x["t"], "s": x.get("s"), "h": h[:140], "why": "no_place", "kind": ev["kind"]}); continue
        for n, p in enumerate(ev["places"]):   # one pin per town listed
            e = {"id": x["id"] + ("~%d" % n if n else ""), "multi": len(ev["places"]) if len(ev["places"]) > 1 else 0, "t": x["t"], "type": ev["kind"], "lat": p["lat"], "lon": p["lon"], "place": p["ar"], "prec": 1 if p["acc"] == 1 else 2 if p["acc"] < 4 else 3,
                 "role": None, "side": E.side_at(p["lon"], p["lat"]), "gv": 1, "title": h, "src": x.get("s"), "tr": x.get("tr", 2), "srcs": [x.get("s")], "url": x.get("url"),
                 "approx": (p.get("r") or RADIUS.get(p["acc"], 25)), "gov": None, "actors": ev["actors"]}
            for o in out:   # the same incident from several outlets = ONE event (same kind, same place, within 6 h)
                dt = abs((datetime.fromisoformat(e["t"].replace("Z", "+00:00")) - datetime.fromisoformat(o["t"].replace("Z", "+00:00"))).total_seconds()) / 3600
                if o["type"] == e["type"] and o["place"] == e["place"] and dt < DUP_H:
                    if e["src"] not in o["srcs"]: o["srcs"].append(e["src"])
                    break
            else: out.append(e)
    # «explosions heard» with no cause: absorbed by a cause report at the same place within 2 h (kept inside it, never lost)
    for b in [e for e in out if e["type"] == "boom"]:
        tb = datetime.fromisoformat(b["t"].replace("Z", "+00:00"))
        for o in out:
            if o is b or o["type"] == "boom" or o["place"] != b["place"]: continue
            if abs((datetime.fromisoformat(o["t"].replace("Z", "+00:00")) - tb).total_seconds()) <= 7200:
                o["heard"] = (o.get("heard") or []) + [b["title"][:160]]; out.remove(b); break
    return out, unplaced, nokind, skipped

def main():
    now = datetime.now(timezone.utc)
    try: items = [x for x in json.load(open("breaking.json", encoding="utf-8")).get("items", []) if not x.get("st")]
    except Exception: items = []
    try: old = json.load(open("events.json", encoding="utf-8")).get("items", [])
    except Exception: old = []
    from approved_sources import keep_events; from ps_common import ps_channels
    old = keep_events(old, {c["name"] for c in ps_channels()})   # what a removed source had reported leaves the map
    ev, unplaced, nokind, skipped = build(items, now)
    have = {e["id"] for e in ev}
    for e in old:   # keep what was already placed for 72 h, re-checked against the current rules
        try: age = (now - datetime.fromisoformat(e["t"].replace("Z", "+00:00"))).total_seconds() / 3600
        except Exception: continue
        if e["id"] in have or age >= KEEP_H: continue
        n = E.event(e.get("title", ""))
        if not n: continue
        if "~" in e["id"] or len(n["places"]) > 1:   # one town of a list keeps its own place while the text still names it
            n["place"] = next((q for q in n["places"] if q["ar"] == e.get("place")), None)
            if not n["place"]: continue
        if not n["place"]: continue   # 2 Jan 2027: today's rules no longer place it («ناحل عوز بغلاف غزة» was on the Strip): never kept on its old, wrong point
        if n["place"]:   # re-read with today's rules: a better kind or a more exact place replaces the old one
            p = n["place"]; e.update({"type": n["kind"], "place": p["ar"], "lat": p["lat"], "lon": p["lon"], "prec": 1 if p["acc"] == 1 else 2 if p["acc"] < 4 else 3, "approx": (p.get("r") or RADIUS.get(p["acc"], 25)), "side": E.side_at(p["lon"], p["lat"])})
        ev.append(e)
    ev = merge_runs(ev)
    ev.sort(key=lambda e: e["t"], reverse=True)
    try:
        sys.path.insert(0, os.path.join(HERE, "..", "..", "..", "scripts")); import review_core; review = review_core.apply(ev[:80], country="palestine")
    except Exception as ex: print("review apply skipped:", ex); review = {"on": False}
    import icon_check; icon_check.apply(ev)   # the icon must be proven by the text, every event, every run (each second)
    doc = {"updated": now.strftime("%Y-%m-%dT%H:%M:%SZ"), "keep_h": KEEP_H, "review": review, "audit": {"unplaced": unplaced, "no_kind": nokind, "input": len(items), "skipped": skipped[-30:][::-1]}, "items": ev[:80]}
    try: prev = json.load(open("events.json", encoding="utf-8"))
    except Exception: prev = {}
    if prev.get("items") == doc["items"] and prev.get("audit") == doc["audit"]: print("no change"); return
    json.dump(doc, open("events.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("saved", len(ev), "events; unplaced", unplaced)
if __name__ == "__main__": main()
