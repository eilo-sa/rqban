#!/usr/bin/env python3
"""Second reader: every new event is shown at once by the rule-based reader, then read again by Claude Haiku within about
a minute. Haiku only EXTRACTS (incident or not, kind, the incident's place / facility / governorate as written); the
coordinates always come from our own gazetteer (the country's locate()), never from the model, and every hard guard still
applies (no point inside the Kingdom, the governorate the text names, events older than 24 h are never touched).

Files (in the lane's work directory, private, never published):
  reviews.json   id -> {h, at, ai, loc, act, why}   the reviewer's decisions (fetch_events applies them on every run)
Control (server/control.json, "review"): {"on": true, "apply": false}  apply=false is shadow mode: decisions are logged only.
Needs ANTHROPIC_API_KEY in the server environment; without it the lane does nothing."""
import hashlib, json, os, re, subprocess, sys, time
from datetime import datetime, timezone, timedelta

MODEL = "claude-haiku-5-5"
REV_F = "reviews.json"
PER_RUN = 12            # events read per run (runs every 30 s)
KEEP_H = 48
WINDOW_H = 24           # older events are never edited (owner rule)
MOVE_KM = 3.0           # smaller differences are not worth a move
SKIP_TYPES = {"doc", "road"}   # documents are not field incidents; road closures keep their own fan-out logic

KINDS = {
    "yemen": {
        "air": "غارة جوية / ضربة جوية من طائرات حربية فقط (كلمة «قصف» وحدها، أو «قصف حوثي»، أو قصف مدفعي ليست air)",
        "drone": "هجوم أو تحليق بطائرة مسيّرة، أو صاروخ (إطلاق/اعتراض)",
        "clash": "اشتباك بري، قصف مدفعي أو صاروخي أرضي، قصف حوثي على أحياء أو منازل، هجوم بري، استهداف بالأسلحة على الأرض",
        "sea": "حادث بحري (سفينة، زورق، هجوم في البحر)",
        "hum": "حدث إنساني (مساعدات، نزوح، إغاثة)",
        "smg": "تهريب أو ضبط شحنة أسلحة/مخدرات",
        "mine": "لغم أو عبوة ناسفة أو مخلفات حرب",
        "arr": "اعتقال أو القبض على خلية",
        "apl": "نداء أو تحذير من جهة أممية/دولية",
        "boom": "سماع دوي انفجارات فقط دون ذكر سببها",
    },
    "lebanon": {
        "air": "غارة جوية إسرائيلية",
        "drone": "مسيّرة أو صاروخ (إطلاق/اعتراض/استهداف بمسيّرة)",
        "clash": "اشتباك، قصف مدفعي، إطلاق نار، استهداف بري",
        "blast": "تفجير/نسف منازل أو مبانٍ",
        "mov": "تحرك أو توغل قوات/آليات إسرائيلية على الأرض",
        "road": "قطع أو إغلاق طريق",
        "unrest": "احتجاج، تظاهر، شغب، تجمعات",
        "fire": "حريق أو إحراق ممتلكات",
        "ord": "العثور على ذخائر أو متفجرات أو تفكيكها",
        "evac": "إنذار أو أمر إخلاء لسكان مبنى أو بلدة (تحذير قبل ضربة)",
        "hum": "حدث إنساني (مساعدات، نزوح، إجلاء)",
        "boom": "سماع دوي انفجارات فقط دون ذكر سببها",
    },
    # Iran (trial, neutral monitoring): the rules' own kinds, described without colouring
    "iran": {
        "strike": "ضربة جوية أو صاروخية أو غارة",
        "intercept": "اعتراض صاروخ أو مسيّرة / تصدٍّ للدفاع الجوي",
        "blast": "انفجار أو تفجير",
        "fire": "حريق أو حادث صناعي",
        "protest": "احتجاج أو تظاهر أو إضراب",
        "security": "إجراء أمني: اعتقال، إعدام، اغتيال، إطلاق نار، مداهمة",
        "outage": "انقطاع كهرباء أو إنترنت أو مياه أو اتصالات",
        "naval": "حادث بحري: ناقلة أو سفينة (استهداف، إصابة، لغم، زورق مسيّر، تراجع عن العبور)",
        "seize": "احتجاز سفينة أو الصعود عليها أو الاستيلاء عليها",
        "gnss": "تشويش أو تزييف لإشارات الملاحة وتحديد المواقع (GPS)",
        "mov": "تحرك أو حشد عسكري",
        "boom": "سماع دوي انفجارات فقط دون ذكر سببها",
    },
    # Iraq: neutral like Iran, the rules' own kinds (iq_events.py) (owner, 19 Dec 2026)
    "iraq": {
        "strike": "ضربة جوية أو صاروخية أو بمسيّرة، قصف (تركي أو غيره)، سقوط صواريخ كاتيوشا",
        "intercept": "اعتراض صاروخ أو مسيّرة / تصدٍّ للدفاع الجوي",
        "blast": "انفجار، عبوة ناسفة، سيارة مفخخة",
        "fire": "حريق أو حادث صناعي",
        "protest": "احتجاج أو تظاهر أو اعتصام",
        "security": "إجراء أمني: اعتقال، اغتيال، هجوم لداعش، كمين، اختطاف، عملية أمنية",
        "outage": "انقطاع كهرباء أو إنترنت أو مياه",
        "naval": "حادث بحري (ناقلة أو سفينة)",
        "mov": "تحرك أو حشد عسكري",
        "boom": "سماع دوي انفجارات فقط دون ذكر سببها",
    },
    # Sudan: the rules' own kinds (sd_events.py); the army = legitimate government, the RSF = militia (owner, 18 Dec 2026)
    "sudan": {
        "air": "غارة جوية (طيران حربي)",
        "drn": "هجوم بطائرة مسيّرة",
        "mis": "صاروخ",
        "hit": "قصف لم يذكر الخبر سلاحه",
        "disp": "حركة نزوح",
        "shl": "قصف مدفعي أو بالقذائف أو الراجمات",
        "clash": "اشتباكات، هجوم بري، سيطرة على منطقة أو انسحاب منها، حصار",
        "cas": "استهداف مدنيين: مجزرة، قصف مستشفى أو سوق أو مخيم نازحين",
        "int": "اعتراض مسيّرة أو صاروخ / تصدٍّ للدفاع الجوي",
        "hum": "حدث إنساني (نزوح، مجاعة، مساعدات)",
        "boom": "سماع دوي انفجارات فقط دون ذكر سببها",
    },
    # occupied Palestine: the rules' own kinds (ps_events.py), the occupation army named as such (owner, 19 Dec 2026)
    "palestine": {
        "siren": "صفارات إنذار أو إنذار مبكر (بلا ذكر اعتراض أو سقوط)",
        "int": "اعتراض صاروخ أو مسيّرة",
        "mis": "إطلاق صواريخ أو سقوط صاروخ أو شظايا",
        "air": "غارة جوية (طيران حربي)",
        "drn": "هجوم بطائرة مسيّرة (بما فيها كواد كابتر)",
        "shl": "قصف مدفعي أو بالقذائف أو الدبابات، والخبر يذكر المدفعية",
        "gun": "إطلاق نار أو رصاص أو نيران جنود",
        "hit": "قصف أو استهداف لم يذكر الخبر سلاحه",
        "raid": "اقتحام أو توغل أو اعتقال أو اعتداء قوات",
        "clash": "اشتباكات مسلحة",
        "atk": "طعن أو دهس أو عبوة ناسفة أو كمين",
        "settler": "هجوم أو اعتداء مستوطنين",
        "demol": "هدم أو نسف أو تجريف",
        "cas": "إصابات أو قتلى لم يذكر الخبر سلاحها",
        "evac": "إنذار بالإخلاء",
        "disp": "حركة نزوح",
        "xing": "فتح معبر أو إغلاقه",
        "hum": "وصول مساعدات أو توزيعها، أو غرق خيام أو وفيات جوع وبرد. ليس قصف نازحين",
        "fire": "حريق",
        "boom": "سماع دوي انفجارات فقط دون ذكر سببها",
    },
}
COUNTRY_AR = {"yemen": "اليمن", "lebanon": "لبنان", "iran": "إيران", "sudan": "السودان", "palestine": "فلسطين المحتلة", "iraq": "العراق"}


def now(): return datetime.now(timezone.utc)
def ts(s):
    try: return datetime.fromisoformat(str(s).replace("Z", "+00:00"))
    except Exception: return None
PV = "3"                # prompt version: a new version re-reads every event in the window
def th(t): return hashlib.sha1((PV + "|" + (t or "")).encode()).hexdigest()[:12]
def km(a, b, c, d):
    import math
    return math.hypot((a - c) * 111.32, (b - d) * 111.32 * math.cos(math.radians(a)))


def control():
    try: c = json.load(open(os.environ.get("RQ_CONTROL") or os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "server", "control.json"), encoding="utf-8"))
    except Exception: c = {}
    r = c.get("review") or {}
    return bool(r.get("on", True)), bool(r.get("apply", False))


def control_kind():
    try: c = json.load(open(os.environ.get("RQ_CONTROL") or os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "server", "control.json"), encoding="utf-8"))
    except Exception: c = {}
    return bool((c.get("review") or {}).get("apply_kind", False))


def load_reviews(path=REV_F):
    try: return json.load(open(path, encoding="utf-8"))
    except Exception: return {"items": {}}


def save_reviews(R, path=REV_F):
    cut = now() - timedelta(hours=KEEP_H)
    R["items"] = {k: v for k, v in R.get("items", {}).items() if (ts(v.get("at")) or now()) > cut}
    tmp = path + ".tmp"; json.dump(R, open(tmp, "w", encoding="utf-8"), ensure_ascii=False, indent=1); os.replace(tmp, path)


# ---------------------------------------------------------------- the model call (extraction only)
def schema(country):
    return {"type": "object", "additionalProperties": False,
            "required": ["incident", "kind", "place", "facility", "governorate", "confidence"],
            "properties": {
                "incident": {"type": "boolean"},
                "kind": {"type": "string", "enum": sorted(KINDS[country]) + ["other"]},
                "place": {"type": "string"},
                "facility": {"type": "string"},
                "governorate": {"type": "string"},
                "confidence": {"type": "string", "enum": ["high", "medium", "low"]}}}


def prompt(country, title):
    kinds = "\n".join(f"- {k}: {v}" for k, v in KINDS[country].items())
    return f"""أنت مدقق خرائط لمنصة رصد أحداث في {COUNTRY_AR[country]}. اقرأ الخبر العاجل التالي واستخرج منه فقط ما يقوله النص، دون أي تخمين أو معرفة خارجية.

الخبر:
«{title}»

المطلوب:
- incident: هل يصف الخبر حدثاً ميدانياً محدداً وقع في مكان محدد (وليس تصريحاً عاماً أو تحليلاً أو حصيلة أو خبراً مالياً/سياسياً)؟
- kind: نوع الحدث من القائمة:
{kinds}
- other: أي شيء آخر
- place: أدق مكان وقع فيه الحدث نفسه، منسوخاً حرفياً من النص (قرية، بلدة، حي، مديرية، مدينة). انتبه: «مصادر من الحديدة» أو «مراسلنا في صنعاء» تعني مكان المصدر وليس مكان الحدث. إن لم يذكر النص مكان الحدث فاتركه فارغاً.
- facility: إن ذكر النص منشأة محددة هي مكان الحدث (مطار، ميناء، معسكر، قاعدة، مستشفى، جسر...) فانسخ اسمها حرفياً مع اسم المدينة إن ذُكر، مثل «مطار الحديدة»، وإلا اتركه فارغاً.
- governorate: المحافظة التي وقع فيها الحدث بالعربية إن ذكرها النص أو كانت واضحة من المكان المذكور، وإلا فارغ.
- confidence: high إذا كان النص يذكر صراحةً مكان الحدث ونوعه (حتى لو كان المكان مدينة أو منطقة فقط)، medium إذا احتاج المكان أو النوع إلى استنتاج، low إذا كان غامضاً."""


_CLIENT = None
def client():
    global _CLIENT
    if _CLIENT is None:
        ensure_sdk()
        import anthropic
        _CLIENT = anthropic.Anthropic(max_retries=2, timeout=30.0)
    return _CLIENT


def ensure_sdk():
    """the Anthropic SDK is installed once into the work directory (no system change); later runs just import it"""
    lib = os.path.abspath(os.environ.get("RQ_PYLIB") or os.path.join(os.path.expanduser("~"), ".rqban-pylib"))
    if lib not in sys.path: sys.path.insert(0, lib)
    try:
        import anthropic  # noqa: F401
        return
    except ImportError: pass
    mark = lib + ".tried"
    if os.path.isfile(mark) and time.time() - os.path.getmtime(mark) < 3600: raise RuntimeError("anthropic SDK missing (install retried hourly)")
    os.makedirs(os.path.dirname(mark), exist_ok=True); open(mark, "w").close()
    subprocess.run([sys.executable, "-m", "pip", "install", "-q", "--target", lib, "--break-system-packages", "anthropic"], capture_output=True, timeout=240)
    import importlib; importlib.invalidate_caches()
    import anthropic  # noqa: F401


def ask(country, title):
    r = client().messages.create(
        model=MODEL, max_tokens=1024,
        output_config={"effort": "low", "format": {"type": "json_schema", "schema": schema(country)}},
        messages=[{"role": "user", "content": prompt(country, title)}])
    if r.stop_reason == "refusal": return None, r.usage
    txt = "".join(b.text for b in r.content if getattr(b, "type", "") == "text")
    try: return json.loads(txt), r.usage
    except ValueError: return None, r.usage


# ---------------------------------------------------------------- our own gazetteer gives the coordinates
def locate_with(country, F, q, kind_hint):
    """-> (place, lat, lon, prec, gov) from the country's own locator, or None"""
    try:
        if country == "yemen":
            p = F.locate(q, kind_hint or "air")
            if not p: return None
            fin = F.finalize("rv:" + q, p)
            return p[0], fin[0], fin[1], p[3], (p[6][0] if p[6] else F.gov_of(fin[0], fin[1]))
        if country in ("iran", "sudan", "palestine", "iraq"):   # only a place the rules' own gazetteer names exactly once; the model never gives coordinates
            IE = __import__({"iran": "ir_events", "sudan": "sd_events", "palestine": "ps_events", "iraq": "iq_events"}[country])
            p = IE.place(q)
            return (p["ar"], p["lat"], p["lon"], 1 if p.get("acc") == 1 else 2, None) if p else None
        p = F.locate(q)
        if not p: return None
        return p["place"], p["lat"], p["lon"], p.get("prec", 1), p.get("gov")
    except Exception as ex:
        print("locate failed:", str(ex)[:80]); return None


def decide(country, F, e, ai, in_ksa):
    """-> (act, loc, why). act: move | type | move+type | keep | skip"""
    if not ai: return "skip", None, "no answer"
    if not ai.get("incident"): return "keep", None, "model: not an incident (logged only)"
    if ai.get("confidence") != "high": return "keep", None, "model not confident"
    new_type = ai["kind"] if ai.get("kind") in KINDS[country] and ai["kind"] != e.get("type") else None
    where = (ai.get("facility") or ai.get("place") or "").strip()
    loc = None; act = []
    if where:
        q = where + ((" في " + ai["governorate"]) if ai.get("governorate") and ai["governorate"] not in where else "")
        loc = locate_with(country, F, q, ai.get("kind"))
    if loc:
        pl, la, lo, prec, gov = loc
        d = km(la, lo, e["lat"], e["lon"])
        if country not in ("iran", "sudan", "palestine", "iraq") and in_ksa(la, lo): return "keep", loc, "reviewer point inside the Kingdom: refused"   # (Iran's Gulf coast falls inside the coarse Kingdom outline)
        if ai.get("governorate") and gov and norm_g(gov) != norm_g(ai["governorate"]): return "keep", loc, "gazetteer place outside the governorate the text names"
        # move only to a strictly more precise place: an equal-level answer (a city or district name the
        # rule reader already used) only swaps one rough point for another and can undo the rule that puts
        # strikes on Houthi positions on Houthi-held ground
        # Iran counts precision the other way round (1 = exact site, 2 = a few km): lower is better there
        if ((prec or 9) >= (e.get("prec") or 9)) if country in ("iran", "sudan", "palestine", "iraq") else ((prec or 0) <= (e.get("prec") or 0)): pass
        elif d >= MOVE_KM: act.append("move")
    if new_type: act.append("type")
    return ("+".join(act) or "keep"), loc, ""


def norm_g(g): return re.sub(r"^محافظة\s+", "", (g or "").strip()).replace("أ", "ا").replace("إ", "ا")


# ---------------------------------------------------------------- the lane
def run(country):
    on, apply_ = control()
    apply_kind = control_kind()
    if not on: print("review off"); return 0
    if not os.environ.get("ANTHROPIC_API_KEY", "").strip(): return 0   # quiet until the key is added
    try: ev = json.load(open("events.json", encoding="utf-8"))
    except Exception: return 0
    import fetch_events as F
    from ksa import in_ksa
    R = load_reviews(); items = R.setdefault("items", {}); st = R.setdefault("stats", {})
    cut = now() - timedelta(hours=WINDOW_H)
    todo = [e for e in ev.get("items", []) if (ts(e.get("t")) or now()) > cut and e.get("type") not in SKIP_TYPES and not e.get("multi") and items.get(e["id"], {}).get("h") != th(e.get("title"))]
    todo.sort(key=lambda e: e.get("t", ""), reverse=True)   # newest first: a new event is corrected within the next run
    n = 0
    for e in todo[:PER_RUN]:
        try: ai, usage = ask(country, e["title"])
        except Exception as ex:
            R["err"] = err_code(ex); R["err_at"] = now().strftime("%Y-%m-%dT%H:%M:%SZ")
            print("review call failed:", type(ex).__name__, str(ex)[:120]); break
        R.pop("err", None); R.pop("err_at", None)
        act, loc, why = decide(country, F, e, ai, in_ksa)
        items[e["id"]] = {"h": th(e.get("title")), "at": now().strftime("%Y-%m-%dT%H:%M:%SZ"), "ai": ai, "act": act, "why": why,
                          "loc": list(loc) if loc else None, "was": [e.get("type"), e.get("place"), e.get("lat"), e.get("lon"), e.get("prec")]}
        day = now().strftime("%Y-%m-%d"); s = st.setdefault(day, {"n": 0, "in": 0, "out": 0, "move": 0, "type": 0})
        s["n"] += 1; s["in"] += getattr(usage, "input_tokens", 0) or 0; s["out"] += getattr(usage, "output_tokens", 0) or 0
        s["move"] += "move" in act; s["type"] += "type" in act
        n += 1
    R["apply"] = apply_; R["apply_kind"] = apply_kind; R["updated"] = now().strftime("%Y-%m-%dT%H:%M:%SZ")
    for k in sorted(st)[:-14]: st.pop(k, None)
    save_reviews(R)
    publish_summary(R)
    if n: print("reviewed", n, "apply" if apply_ else "shadow")
    return n


def err_code(ex):
    """a short, text-free reason for the watchdog: auth (key invalid/expired), credit (balance used up), permission, rate, net, sdk, other"""
    n = type(ex).__name__; m = str(ex).lower()
    if n == "AuthenticationError": return "auth"
    if "credit balance" in m or "billing" in m: return "credit"
    if n == "PermissionDeniedError": return "permission"
    if n == "RateLimitError": return "rate"
    if n in ("APIConnectionError", "APITimeoutError"): return "net"
    if isinstance(ex, (ImportError, RuntimeError)): return "sdk"
    return "other"


def publish_summary(R, path="review.json"):
    """public, text-free summary (decisions keyed by event id: the map already shows each event's text): lets the hourly
    check and the owner see what the second reader decided, and the watchdog see that it runs"""
    rows = sorted(R.get("items", {}).items(), key=lambda kv: kv[1].get("at", ""), reverse=True)[:80]
    out = {"updated": R.get("updated"), "apply": R.get("apply", False), "apply_kind": R.get("apply_kind", False), "model": MODEL, "err": R.get("err"), "err_at": R.get("err_at"),
           "days": R.get("stats", {}),
           "decisions": [{"id": k, "at": v.get("at"), "act": v.get("act"), "why": v.get("why"), "was": v.get("was"), "loc": v.get("loc"),
                          "ai": {x: (v.get("ai") or {}).get(x) for x in ("incident", "kind", "place", "facility", "governorate", "confidence")} if v.get("ai") else None}
                         for k, v in rows]}
    tmp = path + ".tmp"; json.dump(out, open(tmp, "w", encoding="utf-8"), ensure_ascii=False, indent=1); os.replace(tmp, path)


def apply(items, now_=None, path=REV_F, country=None):
    """called by fetch_events on every run, just before it writes events.json: puts each reviewed event on the
    reviewer's place / kind (apply mode only) and marks it rv=ok|fix. Returns {"on": bool} for the page."""
    R = load_reviews(path)
    if not R.get("items"): return {"on": False}
    fresh = (ts(R.get("updated")) or datetime(2000, 1, 1, tzinfo=timezone.utc)) > (now_ or now()) - timedelta(minutes=10)
    try: from ksa import in_ksa
    except Exception: in_ksa = lambda a, b: False
    if country in ("iran", "sudan", "palestine", "iraq"): in_ksa = lambda a, b: False
    cut = (now_ or now()) - timedelta(hours=WINDOW_H)
    for e in items:
        r = R["items"].get(e["id"])
        if not r or r.get("h") != th(e.get("title")): e.pop("rv", None); continue
        if not R.get("apply"): continue
        if (ts(e.get("t")) or cut) < cut: continue
        act = r.get("act", "keep"); loc = r.get("loc"); fixed = False
        if "move" in act and loc and not in_ksa(loc[1], loc[2]):
            e.update(place=loc[0], lat=round(loc[1], 5), lon=round(loc[2], 5), prec=loc[3]); e.pop("approx", None); fixed = True
        if "type" in act and R.get("apply_kind") and (r.get("ai") or {}).get("kind"):
            e["type"] = r["ai"]["kind"]; fixed = True
        e["rv"] = "fix" if fixed else "ok"
    return {"on": bool(fresh and R.get("apply"))}


if __name__ == "__main__":
    sys.exit(0 if run(os.environ.get("RQ_COUNTRY") or "yemen") >= 0 else 1)
