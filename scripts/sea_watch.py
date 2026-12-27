#!/usr/bin/env python3
"""Shared shipping watch for a room's sea area (owner, 25 Dec 2026: «نراقب السفن في مضيق هرمز»). Stdlib only.
  ukmto(box)        -> ukmto.json   official UKMTO incidents inside the room's box (same format as Yemen's, so the page reuses its layer)
  transits(...)     -> transits.json daily transits of a chokepoint from IMF PortWatch (same format as Yemen's Bab el-Mandeb file)
  weekly()          -> weekly.json  the latest official UKMTO weekly report (name, date, link)
Every part fails on its own: a dead source never stops the others, and a file is only rewritten when its content changes."""
import json, os, re, sys, time, statistics, urllib.request, urllib.parse
from datetime import datetime, timezone, timedelta
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fetch_ukmto import txt, pick, URL as UKMTO_URL

UA = {"User-Agent": "Mozilla/5.0 (rqban-feed)"}
def _now(): return datetime.now(timezone.utc)
def _save(fn, body, key_skip=("updated",)):
    try: old = json.load(open(fn, encoding="utf-8"))
    except Exception: old = None
    if isinstance(old, dict):
        for k in key_skip: old.pop(k, None)
    if old == body: return False
    tmp = fn + ".tmp"; json.dump({"updated": _now().strftime("%Y-%m-%dT%H:%M:%SZ"), **body}, open(tmp, "w", encoding="utf-8"), ensure_ascii=False, indent=1); os.replace(tmp, fn)
    return True

def ukmto(box, days=45, out="ukmto.json", data=None):
    """box = (lat0, lat1, lon0, lon1). data: a pre-fetched UKMTO list (tests)."""
    if data is None:
        data = json.load(urllib.request.urlopen(urllib.request.Request(UKMTO_URL, headers={**UA, "Referer": "https://www.ukmto.org/"}), timeout=30))
    now = _now(); items = []
    for d in data:
        try:
            lat, lon = float(d.get("locationLatitude")), float(d.get("locationLongitude"))
            t = datetime.fromisoformat(str(pick(d, "utcDateOfIncident", "utcDateCreated")).replace("Z", "+00:00"))
            if t.tzinfo is None: t = t.replace(tzinfo=timezone.utc)
        except Exception: continue
        if not (box[0] <= lat <= box[1] and box[2] <= lon <= box[3]) or now - t > timedelta(days=days): continue
        body = txt(pick(d, "otherDetails", "incidentDescription", "description") or "")
        items.append({"id": d.get("sitecoreId") or "%s-%s" % (d.get("incidentIssuer"), d.get("incidentNumber")),
                      "num": d.get("incidentNumber"), "iss": d.get("incidentIssuer") or "UKMTO",
                      "t": t.strftime("%Y-%m-%dT%H:%M:%SZ"), "type": d.get("incidentTypeName") or "",
                      "lvl": d.get("incidentTypeLevel"), "col": (d.get("pinColour") or "").lower(),
                      "lat": round(lat, 3), "lon": round(lon, 3),
                      "place": txt(d.get("place") or "")[:120], "vessel": txt(d.get("vesselName") or "")[:60], "vtype": txt(d.get("vesselType") or "")[:40],
                      "crew": bool(d.get("crewHeld")), "pirate": bool(d.get("vesselUnderPirateControl")),
                      "gnss": bool(re.search(r"GNSS|GPS|jamming|spoof|interference", body, re.I)),
                      "mine": bool(re.search(r"\bmine\b|\bmines\b|limpet", body, re.I)),
                      "seized": bool(re.search(r"seiz|board(ed|ing)|hijack|diverted to Iran", body, re.I)),
                      "area": d.get("reportingArea") or d.get("region") or "", "text": body[:700]})
    items.sort(key=lambda x: x["t"], reverse=True)
    _save(out, {"days": days, "source": "UKMTO", "box": list(box), "items": items})
    return items

PW = "https://services9.arcgis.com/weJ1QsnbMYJlCHdG/arcgis/rest/services/Daily_Chokepoints_Data/FeatureServer/0/query"
F = ["date", "n_total", "n_tanker", "n_container", "n_dry_bulk", "n_general_cargo", "n_roro", "capacity"]
def transits(name, where, base_from, base_to, base_label, out="transits.json", rows=None):
    """daily transits of one chokepoint, compared with its normal before the crisis (base_from..base_to, ISO dates)."""
    if rows is None:
        rows, off = [], 0
        while True:
            q = urllib.parse.urlencode({"where": "%s AND date>='%s'" % (where, base_from), "outFields": ",".join(F), "orderByFields": "date ASC",
                                        "resultOffset": off, "resultRecordCount": 1000, "f": "json"})
            d = json.load(urllib.request.urlopen(urllib.request.Request(PW + "?" + q, headers=UA), timeout=60))
            if d.get("error"): raise RuntimeError("portwatch: %s" % d["error"])
            fs = [f["attributes"] for f in d.get("features", [])]; rows += fs
            if len(fs) < 1000 and not d.get("exceededTransferLimit"): break
            off += len(fs); time.sleep(1)
    rows = [r for r in rows if r.get("date") and r.get("n_total") is not None]
    for r in rows:   # PortWatch dates come as epoch ms or ISO text
        if isinstance(r["date"], (int, float)): r["date"] = datetime.fromtimestamp(r["date"] / 1000, timezone.utc).strftime("%Y-%m-%d")
        else: r["date"] = str(r["date"])[:10]
    rows.sort(key=lambda r: r["date"])
    if len(rows) < 30: raise RuntimeError("portwatch: too few rows (%d)" % len(rows))
    pre = [r for r in rows if base_from <= r["date"] <= base_to]
    base = statistics.mean(r["n_total"] for r in pre) if pre else None
    last7 = rows[-7:]; avg7 = statistics.mean(r["n_total"] for r in last7)
    keys = ["n_tanker", "n_container", "n_dry_bulk", "n_general_cargo", "n_roro"]
    typ = {k: round(statistics.mean(r.get(k) or 0 for r in last7), 1) for k in keys}
    pre_typ = {k: round(statistics.mean(r.get(k) or 0 for r in pre), 1) for k in keys} if pre else {}
    ser = []
    for i in range(max(0, len(rows) - 120), len(rows)):
        w = rows[max(0, i - 6): i + 1]; ser.append([rows[i]["date"], round(statistics.mean(x["n_total"] for x in w), 1)])
    body = {"source": "IMF PortWatch", "point": name, "base_label": base_label, "last_date": rows[-1]["date"], "last_day": rows[-1]["n_total"],
            "avg7": round(avg7, 1), "base": round(base, 1) if base else None, "pct": round(100 * avg7 / base) if base else None,
            "types": typ, "base_types": pre_typ, "ser": ser}
    _save(out, body)
    return body

# ---- the latest official UKMTO weekly report (owner, 27 Dec 2026). The JMIC advisories sit behind a Cloudflare challenge that no script can pass
# (the root cause of the empty threat level), so the page computes its own indicator from the official incidents and links this report.
LATEST = "https://sccd.royalnavy.mod.uk/api/ukmto/products/626c8b4d-f3c7-41dd-b22a-b773621fdd71/latest"   # GET, as ukmto.org calls it
PRODUCTS = "https://sccd.royalnavy.mod.uk/api/ukmto/products/filtered"   # POST {productFolder, DateFrom, Dateto}: the fallback
FOLDER = "559b5635-9914-4bbb-970b-afc6a84040fc"
def _get(url, body=None):
    h = {**UA, "Referer": "https://www.ukmto.org/", "Accept": "application/json"}
    if body is not None: h["Content-Type"] = "application/json"
    return json.load(urllib.request.urlopen(urllib.request.Request(url, data=None if body is None else json.dumps(body).encode(), headers=h), timeout=30))
def _date(name):
    m = re.match(r"(\d{4})(\d{2})(\d{2})", name or "")
    return "%s-%s-%s" % m.groups() if m else ""
def weekly(out="weekly.json", data=None):
    """data: a pre-fetched product (dict, the 'latest' form) or list (the 'filtered' form) for tests"""
    if data is None:
        try: data = _get(LATEST)
        except Exception:
            now = _now(); data = _get(PRODUCTS, {"productFolder": FOLDER, "DateFrom": (now - timedelta(days=60)).strftime("%Y-%m-%dT%H:%M:%S.000Z"), "Dateto": now.strftime("%Y-%m-%dT%H:%M:%S.000Z")})
    if isinstance(data, dict) and data.get("pdfUrl"):
        nm = data.get("productName") or data.get("name") or ""; d = {"name": nm, "issueDate": data.get("issueDate") or _date(nm), "pdfUrl": data["pdfUrl"]}
    else:
        L = [d for d in (data if isinstance(data, list) else (data or {}).get("items") or []) if d.get("pdfUrl") and d.get("issueDate")]
        if not L: raise RuntimeError("weekly: no report listed")
        d = max(L, key=lambda d: d["issueDate"])
    if not d.get("issueDate"): raise RuntimeError("weekly: no date")
    body = {"source": "UKMTO", "name": d.get("name") or d.get("reference") or "", "date": d["issueDate"][:10], "url": d["pdfUrl"]}
    _save(out, body)
    return body

def run(parts):
    """parts: [(name, callable)] -> each runs alone; one line per part in the log"""
    for name, fn in parts:
        try: r = fn(); print(name, "ok", (len(r) if isinstance(r, list) else ""))
        except Exception as e: print(name, "fail", type(e).__name__, str(e)[:120])
