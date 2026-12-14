#!/usr/bin/env python3
"""UKMTO maritime security incidents (official UK Maritime Trade Operations feed that powers
ukmto.org/recent-incidents). Keeps incidents in the Red Sea / Bab el-Mandeb / Gulf of Aden /
Arabian Sea box from the last 45 days and writes ukmto.json."""
import json, os, re, sys, html, urllib.request
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ksa import in_ksa
from datetime import datetime, timezone, timedelta
OUT, DAYS = "ukmto.json", 45
URL = "https://sccd.royalnavy.mod.uk/api/ukmto/all"
BOX = (8.0, 22.5, 37.5, 60.0)  # lat min/max, lon min/max

def txt(s):
    s = re.sub(r"<br\s*/?>|</p>", " ", s or "")
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", s))).strip()

def pick(d, *ks):
    for k in ks:
        v = d.get(k)
        if v not in (None, ""): return v
    return None

def main():
    req = urllib.request.Request(URL, headers={"User-Agent": "Mozilla/5.0 (rqban-feed)", "Referer": "https://www.ukmto.org/"})
    data = json.load(urllib.request.urlopen(req, timeout=30))
    if "-v" in sys.argv and data: print("keys:", sorted(data[0].keys()))
    now = datetime.now(timezone.utc); out = []
    for d in data:
        try:
            lat, lon = float(d.get("locationLatitude")), float(d.get("locationLongitude"))
            t = datetime.fromisoformat(str(pick(d, "utcDateOfIncident", "utcDateCreated")).replace("Z", "+00:00"))
        except Exception:
            continue
        if not (BOX[0] <= lat <= BOX[1] and BOX[2] <= lon <= BOX[3]) or in_ksa(lat, lon): continue
        if now - t > timedelta(days=DAYS): continue
        body = txt(pick(d, "otherDetails", "incidentDescription", "description") or "")
        out.append({"id": d.get("sitecoreId") or f"{d.get('incidentIssuer')}-{d.get('incidentNumber')}",
                    "num": d.get("incidentNumber"), "iss": d.get("incidentIssuer") or "UKMTO",
                    "t": t.strftime("%Y-%m-%dT%H:%M:%SZ"), "type": d.get("incidentTypeName") or "",
                    "lvl": d.get("incidentTypeLevel"), "col": (d.get("pinColour") or "").lower(),
                    "lat": round(lat, 3), "lon": round(lon, 3),
                    "place": txt(d.get("place") or "")[:120], "vessel": txt(d.get("vesselName") or "")[:60], "vtype": txt(d.get("vesselType") or "")[:40],
                    "crew": bool(d.get("crewHeld")), "pirate": bool(d.get("vesselUnderPirateControl")),
                    "gnss": bool(re.search(r"GNSS|GPS|jamming|spoof|interference", body, re.I)),
                    "area": d.get("reportingArea") or d.get("region") or "", "text": body[:700]})
    out.sort(key=lambda x: x["t"], reverse=True)
    try: old = json.load(open(OUT, encoding="utf-8")).get("items", [])
    except Exception: old = []
    if old == out:
        print("no change", len(out)); return
    json.dump({"updated": now.strftime("%Y-%m-%dT%H:%M:%SZ"), "days": DAYS, "source": "UKMTO", "items": out},
              open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("saved", len(out), "of", len(data))

if __name__ == "__main__":
    try: main()
    except Exception as e: print("ukmto fail", type(e).__name__, e)
