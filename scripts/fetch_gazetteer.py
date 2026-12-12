#!/usr/bin/env python3
"""One-time (frozen) Yemen place-name gazetteer (villages, towns, districts, valleys, peaks) from OpenStreetMap via Overpass,
so the event geocoder can place news that names small places. Writes geo_ye.tsv (name<TAB>lat<TAB>lon<TAB>kind),
a private working file that is never published. Place names hardly ever change, so it is built ONCE and then frozen: the file
is only rebuilt when missing or older than 180 days (delete geo_ye.tsv to force a rebuild). On failure nothing is overwritten."""
import json, os, re, sys, time, urllib.request, urllib.parse
OUT = "geo_ye.tsv"
MIRRORS = ["https://overpass-api.de/api/interpreter", "https://overpass.kumi.systems/api/interpreter"]
BANDS = [(11.5, 13.2), (13.2, 14.4), (14.4, 15.6), (15.6, 17.2), (17.2, 19.2)]   # south, north: keeps every reply small
AR = re.compile(r"[؀-ۿ]{3,}")

def query(s, n):
    return f"""[out:json][timeout:90];
(node["place"~"^(city|town|village|hamlet|suburb|locality|neighbourhood|isolated_dwelling)$"]({s},41.4,{n},54.9);
 node["natural"~"^(peak|valley|wadi|bay|cape)$"]["name:ar"]({s},41.4,{n},54.9);
 rel["boundary"="administrative"]["admin_level"~"^(4|5|6|7)$"]["name:ar"]({s},41.4,{n},54.9););
out center;"""

def query_poi(s, n):
    """named institutions and facilities (coast guard, ports, airports, hospitals, police, camps, ministries...) for landmark matching"""
    return f"""[out:json][timeout:90];
(nwr["name:ar"]["amenity"~"^(police|hospital|clinic|courthouse|townhall|prison|university|college|fire_station|fuel|bank|school)$"]({s},41.4,{n},54.9);
 nwr["name:ar"]["military"]({s},41.4,{n},54.9);
 nwr["name:ar"]["landuse"="military"]({s},41.4,{n},54.9);
 nwr["name:ar"]["aeroway"~"^(aerodrome|airport|heliport)$"]({s},41.4,{n},54.9);
 nwr["name:ar"]["harbour"]({s},41.4,{n},54.9);
 nwr["name:ar"]["man_made"~"^(pier|lighthouse|port)$"]({s},41.4,{n},54.9);
 nwr["name:ar"]["office"~"^(government|coast_guard)$"]({s},41.4,{n},54.9);
 nwr["name:ar"]["building"~"^(government|civic|military)$"]({s},41.4,{n},54.9););
out center;"""

def fetch(q):
    for attempt in range(2):
        for m in MIRRORS:
            try:
                req = urllib.request.Request(m, data=urllib.parse.urlencode({"data": q}).encode(), headers={"User-Agent": "rqban-feed/1.0"})
                return json.loads(urllib.request.urlopen(req, timeout=120).read().decode())
            except Exception as e:
                print("overpass fail", m.split("/")[2], str(e)[:80]); time.sleep(5)
    return None

def take(j, rows, seen, pre):
    for e in j.get("elements", []):
        t = e.get("tags", {}); nm = (t.get("name:ar") or t.get("name") or "").strip()
        la = e.get("lat") if "lat" in e else (e.get("center") or {}).get("lat"); lo = e.get("lon") if "lon" in e else (e.get("center") or {}).get("lon")
        if la is None or lo is None or not AR.search(nm) or len(nm) > 60 or "\t" in nm: continue
        k = (nm, round(la, 2), round(lo, 2))
        if k in seen: continue
        kind = t.get("place") or t.get("natural") or ("district" if t.get("boundary") == "administrative" else "")
        kind = kind or t.get("natural") or t.get("amenity") or t.get("military") or t.get("aeroway") or t.get("harbour") or t.get("man_made") or t.get("office") or t.get("building") or ""
        seen.add(k); rows.append((nm, round(la, 5), round(lo, 5), pre + kind))

def main():
    if os.path.isfile(OUT) and time.time() - os.path.getmtime(OUT) < 180 * 86400:
        print("frozen gazetteer present; nothing to do"); return
    rows, seen, ok = [], set(), 0
    for s, n in BANDS:
        j = fetch(query(s, n))
        if not j: continue
        ok += 1
        take(j, rows, seen, "")
        time.sleep(3)
        take(fetch(query_poi(s, n)) or {}, rows, seen, "poi:")
        time.sleep(3)
    if ok < len(BANDS) or len(rows) < 500:
        print("incomplete (%d/%d bands, %d names); keep previous file" % (ok, len(BANDS), len(rows))); return
    with open(OUT, "w", encoding="utf-8") as f:
        for r in rows: f.write("%s\t%s\t%s\t%s\n" % r)
    print("saved", len(rows), "place names")

if __name__ == "__main__":
    main()
