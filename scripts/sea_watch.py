#!/usr/bin/env python3
"""Shared shipping watch for a room's sea area (owner, 25 Dec 2026: «نراقب السفن في مضيق هرمز»). Stdlib only.
  ukmto(box)        -> ukmto.json   official UKMTO incidents inside the room's box (same format as Yemen's, so the page reuses its layer)
  transits(...)     -> transits.json daily transits of a chokepoint from IMF PortWatch (same format as Yemen's Bab el-Mandeb file)
  jmic()            -> jmic.json    the official JMIC threat level of the Strait of Hormuz / Gulf of Oman (best effort, every 6 h)
Every part fails on its own: a dead source never stops the others, and a file is only rewritten when its content changes."""
import json, os, re, sys, time, zlib, statistics, urllib.request, urllib.parse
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

# ---- JMIC threat level: the advisory is a PDF on ukmto.org; its text is read without any PDF library (Flate streams + text operators)
JMIC_PAGES = ["https://www.ukmto.org/partner-products/jmic-products", "https://www.ukmto.org/indian-ocean/jmic-products", "https://www.ukmto.org/"]
LEVELS = ["CRITICAL", "SEVERE", "SUBSTANTIAL", "MODERATE", "LOW"]
LEVEL_AR = {"CRITICAL": "حرج", "SEVERE": "شديد", "SUBSTANTIAL": "كبير", "MODERATE": "متوسط", "LOW": "منخفض"}
def pdf_text(raw):
    out = []
    for m in re.finditer(rb"stream\r?\n(.*?)\r?\nendstream", raw, re.S):
        b = m.group(1)
        try: b = zlib.decompress(b)
        except Exception:
            try: b = zlib.decompressobj().decompress(b)
            except Exception: continue
        for t in re.findall(rb"\[(.*?)\]\s*TJ|\((.*?)\)\s*Tj", b, re.S):
            seg = t[0] or t[1]
            parts = re.findall(rb"\(((?:\\.|[^\\)])*)\)", seg) if t[0] else [seg]
            out.append(b"".join(parts).replace(rb"\(", b"(").replace(rb"\)", b")").decode("latin-1", "ignore"))
        out.append("\n")
    return re.sub(r"[ \t]+", " ", "".join(out))
def jmic_levels(text):
    """-> {'hormuz': 'SEVERE', 'gulf_of_oman': 'SUBSTANTIAL', 'gulf': ...} from the advisory text (the level named nearest after the area)"""
    t = re.sub(r"\s+", " ", text); lv = "|".join(LEVELS); res = {}
    for key, rx in (("hormuz", r"Strait of Hormuz"), ("gulf_of_oman", r"Gulf of Oman"), ("gulf", r"(?:Arabian|Persian) Gulf")):
        m = re.search(rx + r"[^.]{0,160}?\b(" + lv + r")\b", t, re.I)
        if m: res[key] = m.group(1).upper()
    return res
def jmic(out="jmic.json", every=6 * 3600):
    st = ".jmic_t"
    try:
        if time.time() - float(open(st).read()) < every: return None
    except Exception: pass
    try: open(st, "w").write(str(time.time()))
    except OSError: pass
    links = []
    for pg in JMIC_PAGES:
        try: h = urllib.request.urlopen(urllib.request.Request(pg, headers=UA), timeout=25).read().decode("utf-8", "ignore")
        except Exception: continue
        for href in re.findall(r"""href=["']([^"']*jmic[^"']*\.pdf[^"']*)["']""", h, re.I):
            n = re.search(r"(?:update|note)[_\- ]*(\d{2,4})", href, re.I)
            links.append((int(n.group(1)) if n else 0, urllib.parse.urljoin(pg, href.replace("&amp;", "&"))))
        if links: break
    if not links: raise RuntimeError("jmic: no advisory link found")
    num, url = max(links)
    raw = urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=40).read()
    lv = jmic_levels(pdf_text(raw))
    if not lv.get("hormuz"): raise RuntimeError("jmic: no Hormuz level in update %s" % num)
    _save(out, {"source": "JMIC", "update": num, "url": url, "levels": lv, "levels_ar": {k: LEVEL_AR[v] for k, v in lv.items()}})
    return lv

def run(parts):
    """parts: [(name, callable)] -> each runs alone; one line per part in the log"""
    for name, fn in parts:
        try: r = fn(); print(name, "ok", (len(r) if isinstance(r, list) else ""))
        except Exception as e: print(name, "fail", type(e).__name__, str(e)[:120])
