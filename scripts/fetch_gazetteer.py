#!/usr/bin/env python3
"""One-time (frozen) Yemen place-name gazetteer (villages, towns, districts, valleys, peaks) from OpenStreetMap via Overpass,
so the event geocoder can place news that names small places. Writes geo_ye.tsv (name<TAB>lat<TAB>lon<TAB>kind),
a private working file that is never published. Place names hardly ever change, so it is built ONCE and then frozen: the file
is only rebuilt when missing or older than 180 days (delete geo_ye.tsv to force a rebuild). On failure nothing is overwritten."""
import json, os, re, sys, time, urllib.request, urllib.parse
OUT = "geo_ye.tsv"
MIRRORS = ["https://overpass-api.de/api/interpreter", "https://overpass.kumi.systems/api/interpreter",
           "https://overpass.private.coffee/api/interpreter", "https://maps.mail.ru/osm/tools/overpass/api/interpreter"]
PART = "geo_ye.partial.json"; STATUS = "gazetteer_status.json"   # resume state + a status the runner publishes (numbers only)
BANDS = [(11.5, 12.6), (12.6, 13.2), (13.2, 13.8), (13.8, 14.4), (14.4, 15.0), (15.0, 15.6), (15.6, 16.4), (16.4, 17.2), (17.2, 19.2)]   # small chunks: a busy public server answers small queries
LONS = [(41.4, 46.0), (46.0, 54.9)]   # west (dense) / east
AR = re.compile(r"[؀-ۿ]{3,}")

def query(s, n, w=41.4, e=54.9):
    return f"""[out:json][timeout:90];
(node["place"~"^(city|town|village|hamlet|suburb|locality|neighbourhood|isolated_dwelling)$"]({s},{w},{n},{e});
 node["natural"~"^(peak|valley|wadi|bay|cape)$"]["name:ar"]({s},{w},{n},{e});
 rel["boundary"="administrative"]["admin_level"~"^(4|5|6|7)$"]["name:ar"]({s},{w},{n},{e}););
out center;"""

def query_poi(s, n, w=41.4, e=54.9):
    """named institutions and facilities (coast guard, ports, airports, hospitals, police, camps, ministries...) for landmark matching"""
    return f"""[out:json][timeout:90];
(nwr["name:ar"]["amenity"~"^(police|hospital|clinic|courthouse|townhall|prison|university|college|fire_station|fuel|bank|school)$"]({s},{w},{n},{e});
 nwr["name:ar"]["military"]({s},{w},{n},{e});
 nwr["name:ar"]["landuse"="military"]({s},{w},{n},{e});
 nwr["name:ar"]["aeroway"~"^(aerodrome|airport|heliport)$"]({s},{w},{n},{e});
 nwr["name:ar"]["harbour"]({s},{w},{n},{e});
 nwr["name:ar"]["man_made"~"^(pier|lighthouse|port)$"]({s},{w},{n},{e});
 nwr["name:ar"]["office"~"^(government|coast_guard)$"]({s},{w},{n},{e});
 nwr["name:ar"]["building"~"^(government|civic|military)$"]({s},{w},{n},{e}););
out center;"""

ERR = []
def fetch(q):
    for attempt in range(2):
        for m in MIRRORS:
            try:
                req = urllib.request.Request(m, data=urllib.parse.urlencode({"data": q}).encode(), headers={"User-Agent": "rqban-feed/1.0"})
                return json.loads(urllib.request.urlopen(req, timeout=150).read().decode())
            except Exception as e:
                ERR.append("%s: %s" % (m.split("/")[2], str(e)[:80])); print("overpass fail", ERR[-1]); time.sleep(5)
    return None

def status(**kw):
    kw["at"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    try: json.dump(kw, open(STATUS, "w", encoding="utf-8"), ensure_ascii=False)
    except OSError: pass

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
        n = sum(1 for _ in open(OUT, encoding="utf-8"))
        status(state="ready", names=n, built=time.strftime("%Y-%m-%d", time.gmtime(os.path.getmtime(OUT)))); print("frozen gazetteer present; nothing to do"); return
    # resumable: every chunk that answered is kept, so a busy Overpass server only delays the build, it never restarts it
    try: part = json.load(open(PART, encoding="utf-8"))
    except Exception: part = {"done": [], "rows": []}
    rows = [tuple(r) for r in part["rows"]]; seen = {(r[0], round(r[1], 2), round(r[2], 2)) for r in rows}
    chunks = [(s, n, w, e) for s, n in BANDS for w, e in LONS]
    todo = [c for c in chunks if "%s,%s,%s,%s" % c not in part["done"]]
    t0 = time.time()
    for c in todo:
        if time.time() - t0 > 700: break   # one lane run stays short; the next run continues
        j = fetch(query(*c))
        if not j: continue
        jp = fetch(query_poi(*c))
        if jp is None: continue
        take(j, rows, seen, ""); take(jp, rows, seen, "poi:")
        part["done"].append("%s,%s,%s,%s" % c); part["rows"] = rows
        json.dump(part, open(PART, "w", encoding="utf-8"), ensure_ascii=False)
        time.sleep(3)
    left = len(chunks) - len(part["done"])
    if left or len(rows) < 500:
        status(state="building" if not ERR or len(part["done"]) else "failing", chunks_done=len(part["done"]), chunks=len(chunks), names=len(rows), last_error=(ERR[-1] if ERR else None))
        print("incomplete (%d/%d chunks, %d names); continuing next run" % (len(part["done"]), len(chunks), len(rows))); return
    with open(OUT, "w", encoding="utf-8") as f:
        for r in rows: f.write("%s\t%s\t%s\t%s\n" % tuple(r))
    try: os.remove(PART)
    except OSError: pass
    status(state="ready", names=len(rows), built=time.strftime("%Y-%m-%d", time.gmtime()))
    print("saved", len(rows), "place names")

if __name__ == "__main__":
    main()
