"""Pipeline tracer: how long every post takes on its way from the source channel to the visitor's screen, stage by stage.

The runner calls begin()/end() around every script run and published() after each copy to the web folder. The tracer
never touches the scripts: it compares the items of the files a script writes (breaking.json, news.json, events.json)
before and after the run, so a post's stages are stamped with the real clock of the run that produced them.

Stages of one post (prefix tk = urgent ticker, nw = news tab, ev = map event):
  t        the post's own time at the source
  <p>0     the run that first emitted it started        (<p>0 - t   = waiting for our next cycle / source delay)
  <p>_out  that run finished: the file holds the item   (<p>_out - <p>0 = fetch + rules + AI reader + merge)
  rv       the second reader (Haiku) marked the event   (rv - ev_out   = review)
  <p>_pub  the file was copied to the web folder        (<p>_pub - <p>_out = publishing)
Private: pipeline.json is never published (runner.PRIVATE). Nothing here can break the runner: every entry point is guarded."""
import json, os, threading, time
from datetime import datetime

FILE = "pipeline.json"
KEEP_S = 48 * 3600
MAX_ITEMS = 1500
PFX = {"breaking.json": "tk", "news.json": "nw", "events.json": "ev"}
# script -> files whose new items it emits
EMITS = {"fetch_breaking.py": ["breaking.json"], "fetch_ticker.py": ["news.json"], "fetch_events.py": ["events.json"]}
REVIEWS = {"review_events.py": "events.json"}
WATCHED = {"fetch_breaking.py", "fetch_ticker.py", "fetch_events.py", "review_events.py"}
LATE_S = 1800   # first seen later than this after the post = history backfill, kept out of the latency numbers


def _epoch(iso):
    try: return datetime.fromisoformat(str(iso).replace("Z", "+00:00")).timestamp()
    except Exception: return None

def _read(path):
    try: return json.load(open(path, encoding="utf-8"))
    except Exception: return None

def _keys(path):
    """{key: (headline, source, post_epoch, reviewed)} for the items of one feed file; {} when unreadable"""
    d = _read(path); out = {}
    for x in (d.get("items") if isinstance(d, dict) else None) or []:
        if not isinstance(x, dict): continue
        k = x.get("url") or x.get("id")
        if not k: continue
        out[str(k)] = ((x.get("title") or x.get("h") or "")[:140], x.get("s") or x.get("src") or "", _epoch(x.get("t")), bool(x.get("rv")), x.get("type"), bool(x.get("u")))
    return out

def pct(v, p):
    v = sorted(v)
    return v[min(len(v) - 1, int(p * (len(v) - 1) + .5))] if v else None

def stat(v):
    v = [x for x in v if x is not None and x >= 0]
    return {"n": len(v), "p50": pct(v, .5), "p90": pct(v, .9), "max": max(v)} if v else {"n": 0, "p50": None, "p90": None, "max": None}


class Tracer:
    def __init__(self, work):
        self.work = work; self.path = os.path.join(work, FILE); self.lock = threading.Lock(); self.dirty = 0; self.saved = 0
        d = _read(self.path) or {}
        self.items = d.get("items") or {}; self.runs = d.get("runs") or {}; self.pubs = d.get("pubs") or {}

    # -- paths -------------------------------------------------------------------------------------------------------
    def wd(self, country): return self.work if country == "yemen" else os.path.join(self.work, country)

    # -- run hooks ---------------------------------------------------------------------------------------------------
    def begin(self, country, script):
        try:
            if script not in WATCHED: return None
            files = list(EMITS.get(script, [])) + ([REVIEWS[script]] if script in REVIEWS else [])
            return {"country": country, "script": script, "snap": {f: _keys(os.path.join(self.wd(country), f)) for f in files}}
        except Exception: return None

    def end(self, tok, start, end, rc, script=None, country=None):
        try:
            country = country or (tok or {}).get("country"); script = script or (tok or {}).get("script")
            if not country or not script: return
            with self.lock:
                r = self.runs.setdefault(country + "/" + script, {"n": 0, "fail": 0, "durs": [], "gaps": []})
                if r.get("last0"): r["gaps"] = (r["gaps"] + [round(start - r["last0"], 1)])[-60:]
                r["n"] += 1; r["fail"] += 1 if rc else 0; r["last0"] = start; r["last1"] = end; r["rc"] = rc
                r["durs"] = (r["durs"] + [round(end - start, 2)])[-60:]; self.dirty = 1
            if not tok or rc: self.flush(); return
            for f, before in tok["snap"].items():
                after = _keys(os.path.join(self.wd(country), f)); p = PFX[f]
                with self.lock:
                    if script in EMITS and f in EMITS[script]:
                        for k, (h, s, t, rv, ty, u) in after.items():
                            if k in before: continue
                            new = (country + "|" + k) not in self.items
                            it = self.items.setdefault(country + "|" + k, {"c": country, "k": k, "h": h, "s": s, "t": t, "st": {}})
                            it.setdefault("h", h); it["t"] = it.get("t") or t
                            if new and t and start - t > LATE_S: it["bf"] = 1   # first sighting of an old post: history, not a live arrival
                            if ty: it["ty"] = ty
                            if u: it["u"] = 1
                            if p + "_out" not in it["st"]: it["st"][p + "0"] = round(start, 2); it["st"][p + "_out"] = round(end, 2)
                    if script in REVIEWS and REVIEWS[script] == f:
                        for k, (h, s, t, rv, ty, u) in after.items():
                            if rv and not before.get(k, (0, 0, 0, 0))[3]:
                                it = self.items.get(country + "|" + k)
                                if it and "rv" not in it["st"]: it["st"]["rv"] = round(end, 2)
                    self.dirty = 1
            self.flush()
        except Exception as e:
            print("pipeline trace failed:", type(e).__name__, e, flush=True)

    def published(self, country, fname, ts=None):
        """a feed file was just copied to the web folder: every item of it that was emitted but not yet published is now live"""
        try:
            if fname not in PFX: return
            ts = ts or time.time(); p = PFX[fname]; cur = _keys(os.path.join(self.wd(country), fname))
            with self.lock:
                pb = self.pubs.setdefault(country + "/" + fname, {"n": 0}); pb["n"] += 1; pb["last"] = round(ts, 2)
                for k in cur:
                    it = self.items.get(country + "|" + k)
                    if it and p + "_out" in it["st"] and p + "_pub" not in it["st"]: it["st"][p + "_pub"] = round(ts, 2)
                self.dirty = 1
            self.flush()
        except Exception as e:
            print("pipeline publish trace failed:", type(e).__name__, e, flush=True)

    # -- persistence -------------------------------------------------------------------------------------------------
    def flush(self, force=False):
        try:
            now = time.time()
            with self.lock:
                if not self.dirty or (not force and now - self.saved < 4): return
                cut = now - KEEP_S
                for k in [k for k, v in self.items.items() if (v.get("t") or max(v["st"].values() or [0])) < cut and max(v["st"].values() or [0]) < cut]: del self.items[k]
                if len(self.items) > MAX_ITEMS * 2:
                    for k in sorted(self.items, key=lambda k: max(self.items[k]["st"].values() or [0]))[:len(self.items) - MAX_ITEMS * 2]: del self.items[k]
                data = {"v": 1, "items": self.items, "runs": self.runs, "pubs": self.pubs}
                tmp = self.path + ".tmp"; json.dump(data, open(tmp, "w", encoding="utf-8"), ensure_ascii=False); os.replace(tmp, self.path)
                self.saved = now; self.dirty = 0
        except Exception as e:
            print("pipeline save failed:", type(e).__name__, e, flush=True)

    # -- read side ---------------------------------------------------------------------------------------------------
    @staticmethod
    def stages(it):
        """seconds of each stage for one record (None where the stage was not seen)"""
        st = it["st"]; t = it.get("t"); g = st.get; d = lambda a, b: round(b - a, 1) if a is not None and b is not None else None
        return {
            "tk_wait": d(t, g("tk0")), "tk_proc": d(g("tk0"), g("tk_out")), "tk_pub": d(g("tk_out"), g("tk_pub")), "tk_total": d(t, g("tk_pub")),
            "ev_wait": d(t, g("ev0")), "ev_proc": d(g("ev0"), g("ev_out")), "ev_rv": d(g("ev_out"), g("rv")), "ev_pub": d(g("ev_out"), g("ev_pub")), "ev_total": d(t, g("ev_pub")),
            "nw_total": d(t, g("nw_pub")),
            "tk_to_ev": d(g("tk_pub"), g("ev_pub")),
        }

    def summary(self, country, hours=6, recent=40, now=None):
        now = now or time.time(); cut = now - hours * 3600
        with self.lock:
            recs = [dict(v, st=dict(v["st"])) for v in self.items.values() if v["c"] == country and max(v["st"].values() or [0]) >= cut]
            runs = {k.split("/", 1)[1]: dict(v) for k, v in self.runs.items() if k.startswith(country + "/")}
            pubs = {k.split("/", 1)[1]: dict(v) for k, v in self.pubs.items() if k.startswith(country + "/")}
        live = [r for r in recs if not r.get("bf")]
        S = [(r, self.stages(r)) for r in live]
        col = lambda key: [s[key] for _, s in S]
        stats = {k: stat(col(k)) for k in ("tk_wait", "tk_proc", "tk_pub", "tk_total", "ev_wait", "ev_proc", "ev_rv", "ev_pub", "ev_total", "nw_total", "tk_to_ev")}
        rows = []
        for r, s in sorted(S, key=lambda x: max(x[0]["st"].values() or [0]), reverse=True)[:recent]:
            rows.append({"k": r["k"], "h": r.get("h"), "s": r.get("s"), "ty": r.get("ty"), "u": r.get("u", 0), "t": r.get("t"), "st": r["st"], "d": s})
        slow = sorted([x for x in rows if x["d"].get("tk_total") is not None or x["d"].get("ev_total") is not None],
                      key=lambda x: -(max(x["d"].get("tk_total") or 0, x["d"].get("ev_total") or 0)))[:6]
        rs = {}
        for k, v in runs.items():
            ds = v.get("durs") or []; gs = v.get("gaps") or []
            rs[k] = {"n": v.get("n", 0), "fail": v.get("fail", 0), "last0": v.get("last0"), "last1": v.get("last1"), "rc": v.get("rc"),
                     "dur": stat(ds), "gap": stat(gs)}
        return {"now": round(now, 1), "hours": hours, "n": len(live), "backfill": len(recs) - len(live), "stats": stats, "rows": rows, "slow": slow, "runs": rs, "pubs": pubs}
