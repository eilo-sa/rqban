#!/usr/bin/env python3
"""Yemen place-name gazetteer (villages, towns, districts, valleys, peaks) from OpenStreetMap via Overpass,
so the event geocoder can place news that names small places. Writes geo_ye.tsv (name<TAB>lat<TAB>lon<TAB>kind),
a private working file that is never published. Refreshed daily; on failure the previous file is kept."""
import json, re, sys, time, urllib.request, urllib.parse
OUT = "geo_ye.tsv"
MIRRORS = ["https://overpass-api.de/api/interpreter", "https://overpass.kumi.systems/api/interpreter"]
BANDS = [(11.5, 13.2), (13.2, 14.4), (14.4, 15.6), (15.6, 17.2), (17.2, 19.2)]   # south, north: keeps every reply small
AR = re.compile(r"[؀-ۿ]{3,}")

def query(s, n):
    return f"""[out:json][timeout:90];
(node["place"~"^(city|town|village|hamlet|suburb|locality|neighbourhood|isolated_dwelling)$"]({s},41.4,{n},54.9);
 node["natural"~"^(peak|valley|wadi|bay|cape)$"]["name:ar"]({s},41.4,{n},54.9););
out body;"""

def fetch(q):
    for attempt in range(2):
        for m in MIRRORS:
            try:
                req = urllib.request.Request(m, data=urllib.parse.urlencode({"data": q}).encode(), headers={"User-Agent": "rqban-feed/1.0"})
                return json.loads(urllib.request.urlopen(req, timeout=120).read().decode())
            except Exception as e:
                print("overpass fail", m.split("/")[2], str(e)[:80]); time.sleep(5)
    return None

def main():
    rows, seen, ok = [], set(), 0
    for s, n in BANDS:
        j = fetch(query(s, n))
        if not j: continue
        ok += 1
        for e in j.get("elements", []):
            t = e.get("tags", {}); nm = (t.get("name:ar") or t.get("name") or "").strip()
            if not AR.search(nm) or len(nm) > 40 or "\t" in nm: continue
            k = (nm, round(e["lat"], 2), round(e["lon"], 2))
            if k in seen: continue
            seen.add(k); rows.append((nm, round(e["lat"], 5), round(e["lon"], 5), t.get("place") or t.get("natural") or ""))
        time.sleep(3)
    if ok < len(BANDS) or len(rows) < 500:
        print("incomplete (%d/%d bands, %d names); keep previous file" % (ok, len(BANDS), len(rows))); return
    with open(OUT, "w", encoding="utf-8") as f:
        for r in rows: f.write("%s\t%s\t%s\t%s\n" % r)
    print("saved", len(rows), "place names")

if __name__ == "__main__":
    main()
