#!/usr/bin/env python3
"""One-time (frozen) Lebanon place-name gazetteer (towns, villages, districts) from OpenStreetMap via Overpass.
Writes geo_lb.tsv (name<TAB>lat<TAB>lon<TAB>kind) in this country's work folder: a private file, never published.
Rebuilt only when missing or older than 180 days. On failure nothing is overwritten."""
import json, os, re, sys, time, urllib.request, urllib.parse
OUT = "geo_lb.tsv"
MIRRORS = ["https://overpass-api.de/api/interpreter", "https://overpass.kumi.systems/api/interpreter"]
BANDS = [(33.0, 33.5), (33.5, 33.95), (33.95, 34.4), (34.4, 34.75)]
AR = re.compile(r"[؀-ۿ]{3,}")
def query(s, n):
    return f"""[out:json][timeout:90];
(node["place"~"^(city|town|village|hamlet|suburb|locality|neighbourhood)$"]["name:ar"]({s},35.0,{n},36.7);
 rel["boundary"="administrative"]["admin_level"~"^(4|5|6)$"]["name:ar"]({s},35.0,{n},36.7););
out center;"""
def fetch(q):
    for _ in range(2):
        for m in MIRRORS:
            try:
                req = urllib.request.Request(m, data=urllib.parse.urlencode({"data": q}).encode(), headers={"User-Agent": "rqban-feed/1.0"})
                return json.loads(urllib.request.urlopen(req, timeout=120).read().decode())
            except Exception as e:
                print("overpass fail", m.split("/")[2], str(e)[:80]); time.sleep(5)
    return None
def main():
    if os.path.isfile(OUT) and time.time() - os.path.getmtime(OUT) < 180 * 86400:
        print("frozen gazetteer present; nothing to do"); return
    rows, seen, ok = [], set(), 0
    for s, n in BANDS:
        j = fetch(query(s, n))
        if not j: continue
        ok += 1
        for e in j.get("elements", []):
            t = e.get("tags", {}); nm = (t.get("name:ar") or "").strip()
            la = e.get("lat") if "lat" in e else (e.get("center") or {}).get("lat"); lo = e.get("lon") if "lon" in e else (e.get("center") or {}).get("lon")
            if la is None or lo is None or not AR.search(nm) or len(nm) > 50 or "\t" in nm: continue
            k = (nm, round(la, 2), round(lo, 2))
            if k in seen: continue
            seen.add(k); rows.append((nm, round(la, 5), round(lo, 5), t.get("place") or "district"))
        time.sleep(3)
    if ok < len(BANDS) or len(rows) < 300:
        print("incomplete (%d/%d bands, %d names); keep previous file" % (ok, len(BANDS), len(rows))); return
    with open(OUT, "w", encoding="utf-8") as f:
        for r in rows: f.write("%s\t%s\t%s\t%s\n" % r)
    print("saved", len(rows), "place names")
main()
