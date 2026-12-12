#!/usr/bin/env python3
"""Yemen's main road network (motorway / trunk / primary) from OpenStreetMap via Overpass -> roads.json.
Roads hardly change, so it is built once and refreshed only when missing or older than 90 days; on failure the previous file is kept.
Geometry is simplified (~400 m) so the whole country stays small. Road STATUS (open / restricted / cut) is not guessed here:
it is entered from the dashboard with a date and a source."""
import json, os, re, sys, time, urllib.request, urllib.parse
OUT = "roads.json"
MIRRORS = ["https://overpass-api.de/api/interpreter", "https://overpass.kumi.systems/api/interpreter",
           "https://overpass.private.coffee/api/interpreter", "https://maps.mail.ru/osm/tools/overpass/api/interpreter"]
STATUS = "roads_status.json"
PART = "roads_part.tmp"  # bands already downloaded (not .json -> never published)
BANDS = [(11.5, 13.4), (13.4, 15.0), (15.0, 16.8), (16.8, 19.2)]
TIER = {"motorway": "t", "trunk": "t", "primary": "p"}
AR = re.compile(r"[؀-ۿ]")

def query(s, n):
    return f'[out:json][timeout:120];way["highway"~"^(motorway|trunk|primary)$"]({s},41.4,{n},54.9);out geom tags;'

def fetch(q):
    for attempt in range(2):
        for m in MIRRORS:
            try:
                req = urllib.request.Request(m, data=urllib.parse.urlencode({"data": q}).encode(), headers={"User-Agent": "rqban-feed/1.0"})
                return json.loads(urllib.request.urlopen(req, timeout=150).read().decode())
            except Exception as e:
                print("overpass fail", m.split("/")[2], str(e)[:80]); time.sleep(5)
    return None

def dp(pts, tol):
    """Douglas-Peucker simplification (iterative)"""
    if len(pts) < 3: return pts
    keep = [False] * len(pts); keep[0] = keep[-1] = True; st = [(0, len(pts) - 1)]
    while st:
        a, b = st.pop(); (ax, ay), (bx, by) = pts[a], pts[b]; dx, dy = bx - ax, by - ay; L = dx * dx + dy * dy; md, mi = 0, -1
        for i in range(a + 1, b):
            px, py = pts[i]
            d = ((px - ax) ** 2 + (py - ay) ** 2) ** .5 if not L else abs(dy * (px - ax) - dx * (py - ay)) / L ** .5
            if d > md: md, mi = d, i
        if md > tol: keep[mi] = True; st += [(a, mi), (mi, b)]
    return [p for p, k in zip(pts, keep) if k]

def main():
    if os.path.isfile(OUT) and time.time() - os.path.getmtime(OUT) < 90 * 86400:
        print("roads present; nothing to do"); return
    roads, seen, ok = [], set(), 0
    part = {}
    try: part = json.load(open(PART)) if time.time() - os.path.getmtime(PART) < 86400 else {}
    except Exception: part = {}
    for s, n in BANDS:
        k = "%s-%s" % (s, n)
        j = part.get(k) or fetch(query(s, n))
        if not j:
            continue
        part[k] = j; json.dump(part, open(PART, "w"))
        ok += 1
        for e in j.get("elements", []):
            if e.get("type") != "way" or e["id"] in seen: continue
            seen.add(e["id"]); t = e.get("tags", {}); g = [(round(p["lon"], 3), round(p["lat"], 3)) for p in e.get("geometry", []) if "lon" in p]
            g = dp(g, .004)
            if len(g) < 2: continue
            nm = (t.get("name:ar") or t.get("name") or "").strip(); nm = nm if AR.search(nm) else ""
            roads.append({"id": e["id"], "c": TIER.get(t.get("highway"), "p"), "n": nm[:50], "ref": (t.get("ref") or "")[:12], "p": [[x, y] for x, y in g]})
        time.sleep(4)
    if ok < len(BANDS) or len(roads) < 50:
        json.dump({"ok": False, "bands": ok, "of": len(BANDS), "roads": len(roads), "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}, open(STATUS, "w"))
        print("incomplete (%d/%d bands, %d roads); keep previous file" % (ok, len(BANDS), len(roads))); return
    json.dump({"updated": time.strftime("%Y-%m-%d", time.gmtime()), "source": "OpenStreetMap", "roads": roads}, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    json.dump({"ok": True, "roads": len(roads), "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}, open(STATUS, "w"))
    try: os.remove(PART)
    except Exception: pass
    print("saved", len(roads), "roads", os.path.getsize(OUT) // 1024, "KB")

if __name__ == "__main__":
    main()
