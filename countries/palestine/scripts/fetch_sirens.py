"""Sirens in the occupied territories -> sirens.json (the Iran–occupation front screen reads it).

Source: the public alert history of tzevaadom (it relays the Home Front Command alerts, whose own site answers only inside its area).
Cities are translated to Arabic with the same service's city list (Arabic name + coordinates), cached for a day.
Only facts are written: time, threat kind, the places and their coordinates. Drills are dropped. Kept 48 h.
"""
import json, os, time, urllib.request

HIST = "https://api.tzevaadom.co.il/alerts-history"
CITIES = "https://www.tzevaadom.co.il/static/cities.json"
CACHE = ".tz_cities.json"     # dot file: never published
OUT = "sirens.json"
KEEP_H = 48
# threat codes of the service
THREAT = {0: ("mis", "صواريخ وقذائف"), 1: ("haz", "تسرب مواد خطرة"), 2: ("inf", "تسلل"), 3: ("eq", "زلزال"), 4: ("tsu", "تسونامي"),
          5: ("uav", "تسلل طائرة مسيّرة"), 6: ("rad", "حدث إشعاعي"), 7: ("nc", "حدث غير تقليدي"), 8: ("gen", "تحذير")}

def get(url, timeout=20):
    rq = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0", "Accept": "application/json"})
    with urllib.request.urlopen(rq, timeout=timeout) as r: return json.loads(r.read().decode("utf-8"))

def cities():
    try:
        if time.time() - os.path.getmtime(CACHE) < 86400: return json.load(open(CACHE, encoding="utf-8"))
    except Exception: pass
    try:
        d = get(CITIES, 40).get("cities") or {}
        m = {he: [c.get("ar") or c.get("en") or he, c.get("lat"), c.get("lng"), c.get("countdown")] for he, c in d.items() if c.get("lat") and c.get("lng")}
        if len(m) > 500:
            json.dump(m, open(CACHE + ".tmp", "w", encoding="utf-8"), ensure_ascii=False); os.replace(CACHE + ".tmp", CACHE); return m
    except Exception: pass
    try: return json.load(open(CACHE, encoding="utf-8"))
    except Exception: return {}

def build(hist, cm, now=None):
    now = now or time.time(); out = {}
    try: old = json.load(open(OUT, encoding="utf-8")).get("alerts") or []
    except Exception: old = []
    for a in old:
        if now - a.get("ts", 0) < KEEP_H * 3600: out[a["k"]] = a
    for g in hist or []:
        for a in g.get("alerts") or []:
            if a.get("isDrill"): continue
            ts = int(a.get("time") or 0)
            if not ts or now - ts > KEEP_H * 3600: continue
            th = int(a.get("threat") or 0); kind, name = THREAT.get(th, ("gen", "تحذير"))
            pl = []
            for he in a.get("cities") or []:
                c = cm.get(he)
                if c: pl.append([c[0], round(c[1], 4), round(c[2], 4), c[3]])
                else: pl.append([he, None, None, None])
            k = "%d-%d-%d" % (g.get("id") or 0, ts, th)
            out[k] = {"k": k, "salvo": g.get("id"), "ts": ts, "t": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(ts)), "kind": kind, "kname": name, "places": pl}
    L = sorted(out.values(), key=lambda a: a["ts"], reverse=True)
    return {"updated": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(now)), "source": "tzevaadom (Home Front Command alerts)", "alerts": L}

def main():
    cm = cities()
    try: hist = get(HIST); err = None
    except Exception as e:
        hist, err = [], "%s: %s" % (type(e).__name__, str(e)[:160])
        print("sirens: source unreachable:", err)
    # a failed call keeps every alert already known (build() carries them over) and says so in the file, so the site shows whether the
    # server reaches the source; before, a first failure wrote nothing and the page got a 404 with no reason
    doc = build(hist, cm)
    doc["ok"] = err is None; doc["cities"] = len(cm)
    if err: doc["error"] = err
    else: doc["last_ok"] = doc["updated"]
    try:
        prev = json.load(open(OUT, encoding="utf-8"))
        if err and prev.get("last_ok"): doc["last_ok"] = prev["last_ok"]
    except Exception: pass
    json.dump(doc, open(OUT + ".tmp", "w", encoding="utf-8"), ensure_ascii=False); os.replace(OUT + ".tmp", OUT)
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
