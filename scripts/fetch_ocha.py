#!/usr/bin/env python3
"""Yemen settlements (villages / hamlets / towns) from the official common operational datasets published on HDX (OCHA),
with their Arabic names, governorate and district. Writes ocha_ye.tsv (name<TAB>lat<TAB>lon<TAB>ocha:<kind><TAB>governorate<TAB>district):
a private working file, never published. Built once and frozen for 180 days; on failure nothing is overwritten and the reason is
kept in ocha_status.json (published by the runner as numbers / short text only). Free, no key; finds the dataset through the HDX API
instead of a hard-coded file link, and recognises the name / coordinate / admin columns by their content."""
import csv, io, json, os, re, sys, time, urllib.request, urllib.parse, zipfile
OUT = "ocha_ye.tsv"; STATUS = "ocha_status.json"
API = "https://data.humdata.org/api/3/action/package_search?"
QUERIES = ["yemen settlements", "yemen populated places", "cod-ab-yem", "yemen villages"]
AR = re.compile(r"[ء-ي]")
UA = {"User-Agent": "rqban-feed/1.0"}

def status(**kw):
    kw["at"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    try: json.dump(kw, open(STATUS, "w", encoding="utf-8"), ensure_ascii=False)
    except OSError: pass

def get(u, timeout=90):
    return urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=timeout).read()

def candidates():
    """(package title, resource name, url, format) of tabular / geojson resources that look like settlement points"""
    out, seen = [], set()
    for q in QUERIES:
        try: d = json.loads(get(API + urllib.parse.urlencode({"q": q, "rows": 20}), 60))
        except Exception as e: print("hdx search fail", q, str(e)[:80]); continue
        for p in d.get("result", {}).get("results", []):
            if "yem" not in (p.get("name", "") + " ".join(g.get("name", "") for g in p.get("groups", []))).lower(): continue
            for r in p.get("resources", []):
                fmt = (r.get("format") or "").lower(); u = r.get("url") or ""
                txt = (p.get("title", "") + " " + (r.get("name") or "")).lower()
                if u in seen or fmt not in ("csv", "geojson", "zipped csv", "json", "xlsx"): continue
                if not re.search(r"settlement|populated|village|ppl|place", txt) or re.search(r"slum|cultural|stac", txt): continue
                seen.add(u); out.append((p.get("title"), r.get("name"), u, fmt))
    return out

def rows_of(raw, fmt):
    """-> list of dicts (a zip is opened whatever the listed format: HDX lists zipped GeoJSON as 'GeoJSON')"""
    if raw[:2] == b"PK":
        z = zipfile.ZipFile(io.BytesIO(raw))
        nm = next((n for n in z.namelist() if n.lower().endswith((".geojson", ".json"))), None)
        if nm: return rows_of(z.read(nm), "geojson")
        nm = next((n for n in z.namelist() if n.lower().endswith(".csv")), None)
        return rows_of(z.read(nm), "csv") if nm else []
    if fmt in ("geojson", "json"):
        j = json.loads(raw.decode("utf-8", "replace"))
        out = []
        for f in j.get("features", []):
            g = f.get("geometry") or {}
            if g.get("type") == "Point" and len(g.get("coordinates") or []) >= 2:
                r = dict(f.get("properties") or {}); r["__lon"], r["__lat"] = g["coordinates"][0], g["coordinates"][1]; out.append(r)
        return out
    if fmt == "xlsx":
        try: import openpyxl
        except ImportError: return []
        wb = openpyxl.load_workbook(io.BytesIO(raw), read_only=True); ws = wb.worksheets[0]
        it = ws.iter_rows(values_only=True); hdr = [str(h or "") for h in next(it)]
        return [dict(zip(hdr, r)) for r in it]
    t = raw.decode("utf-8-sig", "replace")
    rd = csv.DictReader(io.StringIO(t))
    rows = list(rd)
    if rows and str(rows[0].get(next(iter(rows[0])), "")).startswith("#"): rows = rows[1:]   # HXL hashtag row
    return rows

def columns(rows):
    """find lat / lon / Arabic name / Arabic governorate / Arabic district columns by header and content"""
    if not rows: return None
    keys = list(rows[0].keys()); sample = rows[:300]
    def num_col(names, lo, hi):
        for k in keys:
            if k in ("__lat", "__lon") or re.search(names, k, re.I):
                v = [x.get(k) for x in sample]
                try:
                    f = [float(x) for x in v if x not in (None, "")]
                    if f and all(lo <= y <= hi for y in f[:100]): return k
                except (TypeError, ValueError): pass
        return None
    lat = "__lat" if "__lat" in keys else num_col(r"^(lat|latitude|y|y_coord|ycoord|lat_y)$|lat", 11, 19.5)
    lon = "__lon" if "__lon" in keys else num_col(r"^(lon|long|longitude|x|x_coord|xcoord|lon_x)$|lon", 41, 55)
    ar = [k for k in keys if sum(1 for x in sample if x.get(k) and AR.search(str(x.get(k)))) > len(sample) * .5]
    def pick(pat):
        c = [k for k in ar if re.search(pat, k, re.I)]
        return c[0] if c else None
    name = pick(r"(ppl|loc|vil|set|name).*(ar)|ar.*(name)|^name_ar|arabic") or pick(r"adm4|adm3_ar|ppl") or (ar[-1] if ar else None)
    gov = pick(r"adm1")
    dist = pick(r"adm2")
    if name in (gov, dist): name = next((k for k in ar if k not in (gov, dist)), None)
    return (lat, lon, name, gov, dist) if lat and lon and name else None

def main():
    if os.path.isfile(OUT) and time.time() - os.path.getmtime(OUT) < 180 * 86400:
        status(state="ready", names=sum(1 for _ in open(OUT, encoding="utf-8"))); print("frozen OCHA settlements present"); return
    tried = []
    for title, rname, u, fmt in candidates():
        try: raw = get(u, 180)
        except Exception as e: tried.append("%s: %s" % (rname, str(e)[:60])); continue
        try: rows = rows_of(raw, "geojson" if u.lower().endswith(("geojson", ".json")) else fmt)
        except Exception as e: tried.append("%s: parse %s" % (rname, str(e)[:60])); continue
        col = columns(rows)
        if not col: tried.append("%s: no lat/lon/arabic-name columns" % rname); continue
        lat, lon, name, gov, dist = col
        out = []
        for r in rows:
            try: la, lo = float(r[lat]), float(r[lon])
            except (TypeError, ValueError, KeyError): continue
            nm = str(r.get(name) or "").strip()
            if not (11 <= la <= 19.5 and 41 <= lo <= 55) or not AR.search(nm) or "\t" in nm or len(nm) > 60: continue
            out.append((nm, round(la, 5), round(lo, 5), "ocha:settlement", str(r.get(gov) or "").strip() if gov else "", str(r.get(dist) or "").strip() if dist else ""))
        if len(out) < 1000: tried.append("%s: only %d usable rows" % (rname, len(out))); continue
        with open(OUT + ".tmp", "w", encoding="utf-8") as f:
            for x in out: f.write("\t".join(str(v) for v in x) + "\n")
        os.replace(OUT + ".tmp", OUT)
        status(state="ready", names=len(out), dataset=title, resource=rname, columns=[name, gov, dist])
        print("saved", len(out), "settlements from", title, "/", rname); return
    status(state="failing", tried=tried[-6:] or ["no settlement dataset found on HDX"])
    print("no usable dataset:", tried[-6:])

if __name__ == "__main__":
    main()
