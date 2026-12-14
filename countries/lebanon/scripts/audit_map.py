"""Continuous accuracy audit of the Lebanon map (free, no AI). Writes audit.json (private, never published)."""
import json, os, time
from datetime import datetime, timezone, timedelta
from dedupe import same_story

def load(f):
    try: return json.load(open(f, encoding="utf-8"))
    except Exception: return {}

now = datetime.now(timezone.utc); probs = []
ev = load("events.json"); items = []
for e in ev.get("items", []):
    try: t = datetime.strptime(e["t"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    except Exception: continue
    if now - t <= timedelta(hours=24): items.append(e)
for e in items:
    la, lo = e.get("lat"), e.get("lon")
    if la is None or lo is None or not (33.0 <= la <= 34.7 and 35.05 <= lo <= 36.7):
        probs.append({"id": e.get("id"), "why": "outside_lebanon", "title": (e.get("title") or "")[:80]})
for i, a in enumerate(items):
    for b in items[i + 1:]:
        if a.get("type") == b.get("type") and same_story(a.get("title", ""), b.get("title", ""), set()):
            probs.append({"id": a.get("id"), "why": "possible_duplicate", "with": b.get("id")})
fresh = {}
for f in ("breaking", "events", "net", "fires"):
    p = f + ".json"
    fresh[f] = int((time.time() - os.path.getmtime(p)) / 60) if os.path.isfile(p) else None
if fresh.get("breaking") is not None and fresh["breaking"] > 180: probs.append({"why": "breaking_stale", "min": fresh["breaking"]})
json.dump({"updated": now.strftime("%Y-%m-%dT%H:%M:%SZ"), "checked": len(items), "ok": not probs, "problems": probs[:40], "feed_age_min": fresh},
          open("audit.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("audit", len(items), "problems", len(probs))
