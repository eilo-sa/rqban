"""Sirens in the occupied territories -> sirens.json (the Iran–Israel front screen reads it).

Source 1: the Home Front Command's own official Telegram channel (t.me/s/PikudHaOref_all): every alert with its kind, the early warnings
("approach a protected space: alerts expected in the coming minutes" = a launch detected), and the all-clear. The production server reaches
Telegram; tzevaadom answered it 403 (owner, 2 Jan). Source 2 (only when Telegram fails): tzevaadom's alert history.
Cities are translated to Arabic with a city list kept in the repo (countries/palestine/build/il_cities.json: Hebrew name -> Arabic, lat, lng,
seconds to shelter), refreshed from tzevaadom when reachable.
Only facts are written: time, threat kind, the places and their coordinates. Drills are dropped. Kept 48 h.
"""
import html, json, os, re, time, urllib.request

HIST = "https://api.tzevaadom.co.il/alerts-history"
CITIES = "https://www.tzevaadom.co.il/static/cities.json"
CACHE = ".tz_cities.json"     # dot file: never published
TG = "https://t.me/s/PikudHaOref_all"
CITY_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "build", "il_cities.json")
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
    for f in (CACHE, CITY_FILE):
        try:
            m = json.load(open(f, encoding="utf-8"))
            if m: return m
        except Exception: pass
    return {}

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

# ---------------------------------------------------------------- the Home Front Command's Telegram channel
TG_KIND = [("תרגיל", None), ("האירוע הסתיים", ("end", "انتهاء الحدث")), ("ניתן לצאת", ("end", "انتهاء الحدث")),
           ("ירי רקטות וטילים", ("mis", "صواريخ وقذائف")), ("חדירת כלי טיס עוין", ("uav", "تسلل طائرة مسيّرة")), ("חדירת מחבלים", ("inf", "تسلل")),
           ("רעידת אדמה", ("eq", "زلزال")), ("חומרים מסוכנים", ("haz", "تسرب مواد خطرة")), ("צונאמי", ("tsu", "تسونامي"))]
PRE = re.compile(r"בדקות הקרובות צפויות|התקרבו למרחב מוגן|לשפר את מיקומך")

def get_text(url, timeout=20):
    rq = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0", "Accept": "text/html"})
    with urllib.request.urlopen(rq, timeout=timeout) as r: return r.read().decode("utf-8", "replace")

def tg_parse(page):
    """-> [(post_id, ts, text)] from a t.me/s page"""
    out = []
    for blk in re.split(r'(?=<div class="tgme_widget_message_wrap)', page):
        pid = re.search(r'data-post="[^"/]+/(\d+)"', blk); tm = re.search(r'<time[^>]*datetime="([^"]+)"', blk)
        tx = re.search(r'<div class="tgme_widget_message_text[^"]*"[^>]*>(.*?)</div>', blk, re.S)
        if not (pid and tm and tx): continue
        t = re.sub(r"<br\s*/?>", "\n", tx.group(1)); t = html.unescape(re.sub(r"<[^>]+>", "", t))
        try: ts = int(time.mktime(time.strptime(tm.group(1)[:19], "%Y-%m-%dT%H:%M:%S")) - time.timezone)
        except Exception: continue
        out.append((int(pid.group(1)), ts, t))
    return out

def split_names(names, cm):
    """a comma-separated list of towns, where some town names themselves hold commas ("אשדוד - א,ב,ד,ה", "יעבץ, יעף"): the longest run of
    pieces that is a known name wins; a known name the city list stores cut short ("…מרינה,סיט") matches its full form"""
    P = [x for x in re.split(r"(,\s*)", names)]
    tok = P[0::2]; sep = P[1::2] + [""]
    longk = getattr(split_names, "_lk", None)
    if longk is None or split_names._cm is not cm: split_names._lk = longk = [k for k in cm if len(k) >= 15]; split_names._cm = cm
    out, i = [], 0
    while i < len(tok):
        hit = None
        for j in range(min(len(tok), i + 14), i, -1):
            s = "".join(tok[q] + (sep[q] if q < j - 1 else "") for q in range(i, j)).strip()
            if s in cm: hit = (j, s, cm[s]); break
            if j - i > 1:
                k = next((k for k in longk if s.startswith(k) and len(s) - len(k) <= 3), None)
                if k: hit = (j, s, cm[k]); break
        if hit: out.append((hit[1], hit[2])); i = hit[0]
        else:
            t = tok[i].strip()
            if t: out.append((t, cm.get(t)))
            i += 1
    return out

def tg_alert(pid, ts, text, cm):
    """one channel message -> an alert dict, or None (drills, unrelated posts)"""
    head = text.strip().split("\n", 1)[0]
    kind = None
    for key, k in TG_KIND:
        if key in head:
            if k is None: return None   # a drill
            kind = k; break
    if kind is None and "מבזק" in head and PRE.search(text): kind = ("pre", "إنذار مبكر: رصد إطلاق")
    if kind is None: return None
    pl, lines = [], [l.strip() for l in text.split("\n")]
    for i, l in enumerate(lines):
        if not l.startswith("אזור ") or i + 1 >= len(lines): continue
        names = re.sub(r"\s*\([^)]*\)\s*$", "", lines[i + 1])
        for he, c in split_names(names, cm):
            pl.append([c[0], round(c[1], 4), round(c[2], 4), c[3]] if c else [he, None, None, None])
    if not pl and kind[0] not in ("end",): return None
    return {"k": "tg-%d" % pid, "ts": ts, "t": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(ts)), "kind": kind[0], "kname": kind[1], "places": pl, "src": "tg"}

def tg_fetch(cm, known_max, now, pages=25):
    """the newest page, and older pages back to what is already known (a barrage can post dozens of messages between two runs)"""
    got, url = [], TG
    for n in range(pages):
        P = tg_parse(get_text(url))
        if not P: break
        got += P; low = min(p[0] for p in P)
        if low <= known_max + 1 or min(p[1] for p in P) < now - KEEP_H * 3600: break
        url = TG + "?before=%d" % low
    return [a for a in (tg_alert(pid, ts, t, cm) for pid, ts, t in got) if a]

def salvos(L):
    """alerts of one kind less than 3 minutes apart are one launch (the channel splits a long list of towns over several messages)"""
    last = {}
    for a in sorted(L, key=lambda a: a["ts"]):
        if a["kind"] in ("pre", "end"): continue
        g = last.get(a["kind"])
        if g and a["ts"] - g[1] <= 180: a["salvo"] = g[0]; last[a["kind"]] = (g[0], a["ts"])
        else: a["salvo"] = "%s-%d" % (a["kind"], a["ts"]); last[a["kind"]] = (a["salvo"], a["ts"])
    return L

def build_tg(new, now=None):
    now = now or time.time(); out = {}
    try: old = [a for a in (json.load(open(OUT, encoding="utf-8")).get("alerts") or []) if a.get("src") == "tg"]
    except Exception: old = []
    for a in old + new:
        if now - a.get("ts", 0) < KEEP_H * 3600: out[a["k"]] = a
    L = salvos(sorted(out.values(), key=lambda a: a["ts"]))
    return {"updated": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(now)), "source": "قناة الجبهة الداخلية الإسرائيلية الرسمية (تيليغرام)",
            "alerts": sorted(L, key=lambda a: a["ts"], reverse=True)}

def main():
    cm = cities(); err = None; doc = None
    try:
        try: prev = json.load(open(OUT, encoding="utf-8"))
        except Exception: prev = {}
        km = max([int(a["k"][3:]) for a in (prev.get("alerts") or []) if str(a.get("k", "")).startswith("tg-")] or [0])
        doc = build_tg(tg_fetch(cm, km, time.time()))
    except Exception as e:
        err = "Telegram %s: %s" % (type(e).__name__, str(e)[:120])
        try: doc = build(get(HIST), cm); doc["source"] = "tzevaadom (Home Front Command alerts)"; err = None
        except Exception as e2:
            err += " | tzevaadom %s: %s" % (type(e2).__name__, str(e2)[:80])
            doc = build_tg([])   # a failed call keeps every alert already known, and says so in the file
    print("sirens:", "ok" if not err else err)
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
