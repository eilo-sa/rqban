#!/usr/bin/env python3
"""Lebanon's road network (motorway / trunk / primary / secondary) from OpenStreetMap via Overpass -> roads.json.
Roads hardly change, so it is built once and refreshed only when missing or older than 90 days; on failure the previous file is kept.
Geometry is simplified (~400 m) so the whole country stays small. Road STATUS (open / restricted / cut) is not guessed here:
it is entered from the dashboard with a date and a source."""
import json, os, re, sys, time, urllib.request, urllib.parse
OUT = "roads.json"
MIRRORS = ["https://overpass-api.de/api/interpreter", "https://overpass.kumi.systems/api/interpreter",
           "https://overpass.private.coffee/api/interpreter", "https://maps.mail.ru/osm/tools/overpass/api/interpreter"]
STATUS = "roads_status.json"
PART = "roads_part.tmp"  # bands already downloaded (not .json -> never published)
BANDS = [(33.0, 33.45), (33.45, 33.9), (33.9, 34.3), (34.3, 34.75)]
TIER = {"motorway": "t", "trunk": "t", "primary": "p", "secondary": "s"}
AR = re.compile(r"[؀-ۿ]")

def query(s, n):
    return f'[out:json][timeout:120];way["highway"~"^(motorway|trunk|primary|secondary)$"]({s},35.0,{n},36.7);out geom tags;'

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

_G = None
def _geo():
    global _G
    if _G is None:
        raw = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "gov.json")))
        _G = []
        for gj in raw.values():
            polys = [gj["c"]] if gj.get("t") == "Polygon" else (gj.get("c") or [])
            for poly in polys:
                if not poly: continue
                o = poly[0]; xs = [q[0] for q in o]; ys = [q[1] for q in o]
                _G.append((min(xs), max(xs), min(ys), max(ys), poly))
    return _G

def _ring(x, y, r):
    ins = False; j = len(r) - 1
    for i in range(len(r)):
        xi, yi = r[i]; xj, yj = r[j]
        if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi + 1e-12) + xi: ins = not ins
        j = i
    return ins

def _in1(x, y):
    for x0, x1, y0, y1, poly in _geo():
        if x0 <= x <= x1 and y0 <= y <= y1 and _ring(x, y, poly[0]) and not any(_ring(x, y, h) for h in poly[1:]): return True
    return False

def inside(x, y, tol=0.012):
    """inside Lebanon's borders; a ~1 km tolerance keeps coastal roads whose simplified line grazes the coastline"""
    return _in1(x, y) or any(_in1(x + dx, y + dy) for dx, dy in ((tol, 0), (-tol, 0), (0, tol), (0, -tol)))

def clip(roads):
    """keep only the parts of each road that lie inside Lebanon (a road crossing the border is cut at the border)"""
    out = []
    for r in roads:
        cur = []
        for pt in r["p"] + [None]:
            if pt is not None and inside(pt[0], pt[1]): cur.append(pt)
            else:
                if len(cur) >= 2: out.append(dict(r, p=cur))
                cur = []
    return out

def main():
    if os.path.isfile(OUT) and time.time() - os.path.getmtime(OUT) < 90 * 86400:
        try: d = json.load(open(OUT, encoding="utf-8"))
        except Exception: d = None
        if d and not d.get("clipped"):  # file built before border clipping existed: clip it in place, no re-download
            n0 = len(d.get("roads", [])); d["roads"] = clip(d["roads"]); d["clipped"] = "Lebanon"
            json.dump(d, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
            print("clipped to Lebanon: %d -> %d roads" % (n0, len(d["roads"]))); return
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
            roads.append({"id": e["id"], "c": TIER.get(t.get("highway"), "s"), "n": nm[:50], "ref": (t.get("ref") or "")[:12], "p": [[x, y] for x, y in g]})
        time.sleep(4)
    if ok < len(BANDS) or len(roads) < 50:
        json.dump({"ok": False, "bands": ok, "of": len(BANDS), "roads": len(roads), "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}, open(STATUS, "w"))
        print("incomplete (%d/%d bands, %d roads); keep previous file" % (ok, len(BANDS), len(roads))); return
    roads = clip(roads)
    json.dump({"updated": time.strftime("%Y-%m-%d", time.gmtime()), "source": "OpenStreetMap", "clipped": "Lebanon", "roads": roads}, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    json.dump({"ok": True, "roads": len(roads), "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}, open(STATUS, "w"))
    try: os.remove(PART)
    except Exception: pass
    print("saved", len(roads), "roads", os.path.getsize(OUT) // 1024, "KB")

if __name__ == "__main__":
    main()
