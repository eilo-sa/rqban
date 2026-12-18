#!/usr/bin/env python3
"""Sudan map events: turns the trusted breaking news (breaking.json) into map events using sd_events.py.
An event is placed ONLY when the text names exactly one known place; the position is that place's centre with an
uncertainty radius (km) from its accuracy class, never a precise strike point. Unplaced items are only counted.
side = whose area the point lies in (hou = Rapid Support militia, gov = Sudanese army), from the reference zones."""
import json, os, re, sys
from datetime import datetime, timezone, timedelta
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import sd_events as E
KEEP_H = 72
RADIUS = {1: 2, 2: 6, 3: 25, 4: 80}   # 4 = only the state is named: its centre, a wide ring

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
        p = ev["place"]
        e = {"id": x["id"], "t": x["t"], "type": ev["kind"], "lat": p["lat"], "lon": p["lon"], "place": p["ar"], "prec": 1 if p["acc"] == 1 else 2 if p["acc"] < 4 else 3,
             "role": None, "side": E.side_at(p["lon"], p["lat"]), "gv": 1, "title": h, "src": x.get("s"), "tr": x.get("tr", 2), "srcs": [x.get("s")], "url": x.get("url"),
             "approx": RADIUS.get(p["acc"], 25), "gov": None, "actors": ev["actors"]}
        for o in out:   # the same incident from several outlets = ONE event (same kind, same place, within 6 h)
            dt = abs((datetime.fromisoformat(e["t"].replace("Z", "+00:00")) - datetime.fromisoformat(o["t"].replace("Z", "+00:00"))).total_seconds()) / 3600
            if o["type"] == e["type"] and o["place"] == e["place"] and dt < 6:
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
    try: items = json.load(open("breaking.json", encoding="utf-8")).get("items", [])
    except Exception: items = []
    try: old = json.load(open("events.json", encoding="utf-8")).get("items", [])
    except Exception: old = []
    ev, unplaced, nokind, skipped = build(items, now)
    have = {e["id"] for e in ev}
    for e in old:   # keep what was already placed for 72 h, re-checked against the current rules
        try: age = (now - datetime.fromisoformat(e["t"].replace("Z", "+00:00"))).total_seconds() / 3600
        except Exception: continue
        if e["id"] in have or age >= KEEP_H: continue
        if E.kind(e.get("title", "")): ev.append(e)
    ev.sort(key=lambda e: e["t"], reverse=True)
    try:
        sys.path.insert(0, os.path.join(HERE, "..", "..", "..", "scripts")); import review_core; review = review_core.apply(ev[:80], country="sudan")
    except Exception as ex: print("review apply skipped:", ex); review = {"on": False}
    doc = {"updated": now.strftime("%Y-%m-%dT%H:%M:%SZ"), "keep_h": KEEP_H, "review": review, "audit": {"unplaced": unplaced, "no_kind": nokind, "input": len(items), "skipped": skipped[-30:][::-1]}, "items": ev[:80]}
    try: prev = json.load(open("events.json", encoding="utf-8"))
    except Exception: prev = {}
    if prev.get("items") == doc["items"] and prev.get("audit") == doc["audit"]: print("no change"); return
    json.dump(doc, open("events.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("saved", len(ev), "events; unplaced", unplaced)
if __name__ == "__main__": main()
