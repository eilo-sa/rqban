#!/usr/bin/env python3
"""One-time (frozen) download of named places and institutions in Yemen from Overture Maps (open data, ODbL/CDLA) so the event geocoder
can put a facility (coast guard HQ, port, camp, hospital...) at its real position. Needs no key or billing. Writes ov_ye.tsv
(name<TAB>lat<TAB>lon<TAB>category), a private working file that is never published. Built once, rebuilt only when missing or
older than 180 days; on any failure nothing is overwritten and the geocoder keeps using OpenStreetMap/Nominatim."""
import json, os, re, subprocess, sys, time
OUT, RAW = "ov_ye.tsv", "ov_ye.geojsonseq"
BBOX = "41.4,11.5,54.9,19.2"   # west,south,east,north
AR = re.compile(r"[؀-ۿ]{3,}")

def tool():
    """uses the official `overturemaps` command-line package ONLY if it is already installed on the server (this script never installs software)"""
    probe = subprocess.run([sys.executable, "-c", "import overturemaps"], capture_output=True)
    if probe.returncode:
        print("overturemaps package not installed on this server (run once: pip install overturemaps); skipping"); return None
    return dict(os.environ)

def parse(path):
    rows, seen = [], set()
    for line in open(path, encoding="utf-8"):
        line = line.strip().lstrip("\x1e")
        if not line: continue
        try: f = json.loads(line)
        except ValueError: continue
        p = f.get("properties", {}); g = f.get("geometry") or {}
        nm = ""
        n = p.get("names") or {}
        cm = (n.get("common") or {})
        nm = cm.get("ar") or ""
        if not AR.search(nm or ""): nm = n.get("primary") or ""
        if not AR.search(nm) or len(nm) > 70 or "\t" in nm or g.get("type") != "Point": continue
        lo, la = g["coordinates"][:2]
        k = (nm, round(la, 3), round(lo, 3))
        if k in seen: continue
        seen.add(k); cat = ((p.get("categories") or {}).get("primary")) or (p.get("category") or "")
        rows.append((nm, round(la, 5), round(lo, 5), "poi:" + cat))
    return rows

def main():
    if os.path.isfile(OUT) and time.time() - os.path.getmtime(OUT) < 180 * 86400:
        print("frozen Overture file present; nothing to do"); return
    env = tool()
    if not env: return
    r = subprocess.run([sys.executable, "-m", "overturemaps.cli", "download", f"--bbox={BBOX}", "-f", "geojsonseq", "--type=place", "-o", RAW],
                       capture_output=True, text=True, timeout=1500, env=env)
    if r.returncode or not os.path.isfile(RAW):
        print("overture download failed", (r.stderr or r.stdout)[-300:]); return
    rows = parse(RAW)
    if len(rows) < 300: print("too few places (%d); keep previous" % len(rows)); return
    with open(OUT + ".tmp", "w", encoding="utf-8") as f:
        for r_ in rows: f.write("%s\t%s\t%s\t%s\n" % r_)
    os.replace(OUT + ".tmp", OUT); os.remove(RAW)
    print("saved", len(rows), "Overture places")

if __name__ == "__main__":
    main()
