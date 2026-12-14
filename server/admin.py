"""RQBAN admin API: runs inside the runner process on 127.0.0.1:8081 (Caddy proxies /api/admin/* to it).

Login is Google-only: the browser gets a Google ID token (Google Identity Services), this module verifies
it with Google, and accepts ONLY the single e-mail in ADMIN_EMAIL (server env, never in the repo).
A verified login gets a signed, HttpOnly, SameSite=Strict session cookie.

All admin state lives OUTSIDE the repo, in WORK/admin/ (never published):
  overrides.json   – what the dashboard changed (layered on top of server/control.json)
  history/         – last versions of overrides.json (restore from the dashboard)
  audit.log        – every admin action
  secret           – HMAC key for session cookies
"""
import shutil, os, re, json, time, hmac, hashlib, base64, secrets, threading, urllib.request, urllib.parse
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler

SESSION_TTL = 12 * 3600
PORT = int(os.environ.get("RQ_ADMIN_PORT", "8081"))
CH_RE = re.compile(r"^[A-Za-z0-9_]{4,64}$")
SCRIPT_RE = re.compile(r"^[a-z0-9_]+\.py$")

_ctx = {}
_lock = threading.RLock()
_revoked = set()
_fails = {}          # ip -> [timestamps] of failed logins


# ---------------------------------------------------------------- storage
def adir():
    d = os.path.join(_ctx["work"], "admin"); os.makedirs(os.path.join(d, "history"), exist_ok=True); return d

def _read(path, default):
    try: return json.load(open(path, encoding="utf-8"))
    except Exception: return default

def load_overrides(): return _read(os.path.join(adir(), "overrides.json"), {}) or {}

def _secret():
    p = os.path.join(adir(), "secret")
    if not os.path.isfile(p):
        fd = os.open(p, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "w") as f: f.write(secrets.token_hex(32))
    return open(p).read().strip().encode()

def audit(who, action, detail=""):
    line = json.dumps({"t": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "who": who, "a": action, "d": str(detail)[:300]}, ensure_ascii=False)
    p = os.path.join(adir(), "audit.log")
    with _lock:
        try: lines = open(p, encoding="utf-8").read().splitlines()[-499:]
        except Exception: lines = []
        lines.append(line); open(p, "w", encoding="utf-8").write("\n".join(lines) + "\n")

def audit_tail(n=60):
    try: return [json.loads(x) for x in open(os.path.join(adir(), "audit.log"), encoding="utf-8").read().splitlines()[-n:]][::-1]
    except Exception: return []

def save_overrides(ov, who):
    with _lock:
        cur = os.path.join(adir(), "overrides.json")
        if os.path.isfile(cur):
            h = os.path.join(adir(), "history", time.strftime("%Y%m%d-%H%M%S") + "%03d" % (int(time.time() * 1000) % 1000) + ".json")
            open(h, "w", encoding="utf-8").write(open(cur, encoding="utf-8").read())
            hs = sorted(os.listdir(os.path.join(adir(), "history")))
            for old in hs[:-30]: os.remove(os.path.join(adir(), "history", old))
        tmp = cur + ".tmp"; json.dump(ov, open(tmp, "w", encoding="utf-8"), ensure_ascii=False, indent=1); os.replace(tmp, cur)
    _ctx["apply"]()

# ---------------------------------------------------------------- validation (the only way data gets in)
def _s(v, n): return str(v if v is not None else "").strip()[:n]

def _regex_list(v):
    out = []
    for x in (v if isinstance(v, list) else [])[:100]:
        x = _s(x, 160)
        if not x: continue
        try: re.compile(x)
        except re.error: raise ValueError("تعبير غير صالح: " + x)
        out.append(x)
    return out

def _channels(v):
    seen, out = set(), []
    for e in (v or [])[:60]:
        ch = _s(e.get("ch"), 64).lstrip("@")
        if not CH_RE.match(ch): raise ValueError("معرّف قناة غير صالح: " + ch)
        if ch.lower() in seen: continue
        seen.add(ch.lower()); nm = _s(e.get("name"), 40)
        if not nm: raise ValueError("اسم المصدر مطلوب للقناة " + ch)
        tier = int(e.get("tier", 2)); tier = tier if tier in (1, 2, 3) else 2
        out.append({"ch": ch, "name": nm, "tier": tier, "breaking_only": bool(e.get("breaking_only")), "enabled": bool(e.get("enabled", True))})
    return out

def validate(body):
    """Return a clean overrides dict from untrusted input, or raise ValueError(message in Arabic)."""
    if not isinstance(body, dict): raise ValueError("بيانات غير صالحة")
    ov = {}
    known = list(_ctx["feeds"]()) + _country_keys()
    if "feeds" in body:
        f = body["feeds"]
        if not isinstance(f, dict): raise ValueError("feeds")
        ov["feeds"] = {k: bool(v) for k, v in f.items() if k in known}
    if "intervals" in body:
        iv = {}
        for k, v in (body["intervals"] or {}).items():
            if (k in _ctx["scripts"]() and SCRIPT_RE.match(k)) or k in _country_scripts():
                n = int(v)
                if not 1 <= n <= 86400: raise ValueError("الفاصل الزمني بين ثانية و24 ساعة")
                iv[k] = n
        ov["intervals"] = iv
    if "paused" in body: ov["paused"] = bool(body["paused"])
    if "country_cfg" in body:
        cc = body["country_cfg"] or {}; slug = _s(cc.get("slug"), 20)
        if slug not in _countries(): raise ValueError("دولة غير معروفة")
        d = {}
        if "channels" in cc: d["channels"] = _channels(cc["channels"])
        if "ban_phrases_extra" in cc: d["ban_phrases_extra"] = _regex_list(cc["ban_phrases_extra"])
        if "reject_sources_extra" in cc: d["reject_sources_extra"] = _regex_list(cc["reject_sources_extra"])
        ov["countries"] = {slug: d}
    if "lebanon_occ" in body:
        out = []
        for e in (body["lebanon_occ"] or [])[:60]:
            n, src, d = _s(e.get("n"), 60), _s(e.get("s"), 120), _s(e.get("d"), 10)
            if not n or not src: raise ValueError("كل موقع يحتاج اسماً ومصدراً مسمّى: لا يُرسم موقع بلا مصدر")
            if not re.match(r"^\d{4}-\d{2}-\d{2}$", d): raise ValueError("تاريخ غير صالح لموقع: " + n)
            try: la, lo = float(e.get("lat")), float(e.get("lon"))
            except Exception: raise ValueError("إحداثيات غير صالحة لموقع: " + n)
            if not (33.0 <= la <= 34.7 and 35.0 <= lo <= 36.7): raise ValueError("الموقع خارج لبنان: " + n)
            u = _s(e.get("u"), 300)
            if u and not re.match(r"^https?://", u): raise ValueError("رابط غير صالح لموقع: " + n)
            until = _s(e.get("until"), 10)
            if until and not re.match(r"^\d{4}-\d{2}-\d{2}$", until): raise ValueError("تاريخ انتهاء غير صالح: " + n)
            out.append({"n": n, "lat": round(la, 4), "lon": round(lo, 4), "d": d, "s": src, "u": u, "until": until})
        ov["lebanon_occ"] = out
    if "lebanon_roads" in body:
        out = []
        for e in (body["lebanon_roads"] or [])[:200]:
            n, src, d = _s(e.get("n"), 80), _s(e.get("s"), 120), _s(e.get("d"), 10)
            st = _s(e.get("st"), 6)
            if st not in ("closed", "slow", "open"): raise ValueError("حالة طريق غير صالحة: " + n)
            if not n or not src: raise ValueError("كل طريق يحتاج اسماً ومصدراً مسمّى: " + n)
            if not re.match(r"^\d{4}-\d{2}-\d{2}$", d): raise ValueError("تاريخ غير صالح لطريق: " + n)
            try: la, lo = float(e.get("lat")), float(e.get("lon"))
            except Exception: raise ValueError("إحداثيات غير صالحة لطريق: " + n)
            if not (33.0 <= la <= 34.7 and 35.0 <= lo <= 36.7): raise ValueError("الموقع خارج لبنان: " + n)
            u = _s(e.get("u"), 300)
            if u and not re.match(r"^https?://", u): raise ValueError("رابط غير صالح: " + n)
            until = _s(e.get("until"), 10)
            if until and not re.match(r"^\d{4}-\d{2}-\d{2}$", until): raise ValueError("تاريخ انتهاء غير صالح: " + n)
            out.append({"n": n, "st": st, "lat": round(la, 4), "lon": round(lo, 4), "d": d, "s": src, "u": u, "until": until})
        ov["lebanon_roads"] = out
    if "channels" in body: ov["channels"] = _channels(body["channels"])
    if "ban_phrases_extra" in body: ov["ban_phrases_extra"] = _regex_list(body["ban_phrases_extra"])
    if "reject_sources_extra" in body: ov["reject_sources_extra"] = _regex_list(body["reject_sources_extra"])
    if "budget" in body:
        n = int((body["budget"] or {}).get("fr24_monthly_credits", 0))
        if not 0 <= n <= 5_000_000: raise ValueError("رصيد غير منطقي")
        ov["budget"] = {"fr24_monthly_credits": n} if n else {}
    if "maintenance" in body:
        m = body["maintenance"] or {}
        ov["maintenance"] = {"on": bool(m.get("on")), "title": _s(m.get("title"), 80), "message": _s(m.get("message"), 400), "eta": _s(m.get("eta"), 80)}
    if "site" in body:
        s = body["site"] or {}; site = {}
        site["pin_on"] = bool(s.get("pin_on", True))
        pin = _s(s.get("pin_new"), 32)
        if pin:
            if len(pin) < 4: raise ValueError("الرمز لا يقل عن 4 خانات")
            site["pin_hash"] = hashlib.sha256(pin.encode("utf-8")).hexdigest()
        elif s.get("pin_hash_keep"): site["pin_hash"] = _s(s.get("pin_hash_keep"), 64)
        site["show_on"] = bool(s.get("show_on", True))
        b = s.get("banner") or {}
        lv = _s(b.get("level"), 8); lv = lv if lv in ("info", "warn", "alert") else "info"
        site["banner"] = {"on": bool(b.get("on")), "text": _s(b.get("text"), 240), "level": lv}
        ov["site"] = site
    return ov

def merge_save(patch, who):
    """Patch sections are replaced as whole sections; untouched sections stay."""
    ov = load_overrides(); clean = validate(patch)
    if "site" in clean and "pin_hash" not in clean["site"] and (ov.get("site") or {}).get("pin_hash"):
        clean["site"]["pin_hash"] = ov["site"]["pin_hash"]
    cc = clean.pop("countries", None)
    if cc: ov.setdefault("countries", {}).update(cc)
    ov.update(clean); save_overrides(ov, who)
    audit(who, "save", ",".join(sorted(clean)))
    return ov

# ---------------------------------------------------------------- effective control (repo + dashboard)
def effective_control(base):
    c = json.loads(json.dumps(base or {})); ov = load_overrides()
    c.setdefault("feeds", {}); c.setdefault("news_policy", {})
    for k, v in (ov.get("feeds") or {}).items(): c["feeds"][k] = bool(v)
    if "paused" in ov: c["paused"] = bool(ov["paused"])
    np = c["news_policy"]
    if "channels" in ov:
        np["telegram_channels"] = [{k: v for k, v in e.items() if k != "enabled"} for e in ov["channels"] if e.get("enabled", True)]
    for key in ("ban_phrases_extra", "reject_sources_extra"):
        if key in ov: np[key] = list(dict.fromkeys(list(np.get(key) or []) + ov[key]))
    if (ov.get("budget") or {}).get("fr24_monthly_credits"):
        c.setdefault("budget", {})["fr24_monthly_credits"] = ov["budget"]["fr24_monthly_credits"]
    c["_intervals"] = ov.get("intervals") or {}
    return c

def site_public(ov=None):
    ov = ov if ov is not None else load_overrides(); s = ov.get("site") or {}; m = ov.get("maintenance") or {}
    return {"pin_on": s.get("pin_on", True),   # the PIN hash is NEVER published: it is verified on the server only (see gate_login)
            "show_on": s.get("show_on", True), "banner": s.get("banner") or {"on": False},
            "maint": {"on": bool(m.get("on")), "title": m.get("title", ""), "message": m.get("message", ""), "eta": m.get("eta", "")}}

def maint_html(m):
    esc = lambda x: (x or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    t = esc(m.get("title")) or "المنصة تحت الصيانة"; msg = esc(m.get("message")) or "نعمل على تحسينات وسنعود قريباً."
    eta = ('<p class="e">العودة المتوقعة: ' + esc(m["eta"]) + "</p>") if m.get("eta") else ""
    return ('<!DOCTYPE html><html lang="ar" dir="rtl"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            '<meta name="robots" content="noindex"><title>رقبان — صيانة</title><style>'
            'html,body{height:100%;margin:0;background:#020604;color:#d7ffe8;font-family:system-ui,Tahoma,sans-serif}'
            'body{display:grid;place-items:center;background:radial-gradient(900px 500px at 50% 30%,#06201a,#020604)}'
            '.c{text-align:center;padding:28px;max-width:520px}.l{font:700 34px/1 monospace;letter-spacing:6px;color:#3dff9a;text-shadow:0 0 22px rgba(61,255,154,.5)}'
            'h1{font-size:22px;margin:22px 0 10px}p{color:#9fd8bb;line-height:1.9;margin:6px 0}.e{color:#ffd24a}'
            '.b{margin:26px auto 0;width:46px;height:46px;border:3px solid #123;border-top-color:#3dff9a;border-radius:50%;animation:s 1.1s linear infinite}'
            '@keyframes s{to{transform:rotate(360deg)}}</style></head><body><div class="c"><div class="l">RQBAN</div><h1>' + t + '</h1><p>' + msg + '</p>' + eta +
            '<div class="b"></div></div></body></html>')

# ---------------------------------------------------------------- site gate (entry PIN, verified server-side)
_DEF_PIN_HASH = "86be9aea253bb2e37bb965031ce8b18f870ebdf05f071cee6a8f54c9f789a859"   # the pre-dashboard default; used only while no PIN was set in the dashboard
_GATE_TTL = 6 * 3600; _gate_fail = {}
def _gate_hash():
    s = (load_overrides().get("site") or {}); return (s.get("pin_hash") or _DEF_PIN_HASH), bool(s.get("pin_on", True))
def gate_login(pin, ip):
    now = time.time(); f = [t for t in _gate_fail.get(ip, []) if now - t < 900]
    if len(f) >= 6: raise ValueError("محاولات كثيرة. حاول بعد 15 دقيقة")
    h, on = _gate_hash()
    if on and not hmac.compare_digest(hashlib.sha256(_s(pin, 64).encode("utf-8")).hexdigest(), h):
        f.append(now); _gate_fail[ip] = f; time.sleep(0.6); raise ValueError("رمز غير صحيح")
    return _sign({"k": "gate", "h": h[:12], "exp": int(now + _GATE_TTL)})
def gate_check(tok):
    h, on = _gate_hash()
    if not on: return True
    p = _unsign(_s(tok, 400))
    return bool(p and p.get("k") == "gate" and p.get("h") == h[:12])   # changing the PIN in the dashboard invalidates every issued token

# ---------------------------------------------------------------- auth
def _sign(payload):
    b = base64.urlsafe_b64encode(json.dumps(payload, separators=(",", ":")).encode()).decode().rstrip("=")
    return b + "." + hmac.new(_secret(), b.encode(), hashlib.sha256).hexdigest()

def _unsign(tok):
    try:
        b, sig = tok.rsplit(".", 1)
        if not hmac.compare_digest(sig, hmac.new(_secret(), b.encode(), hashlib.sha256).hexdigest()): return None
        p = json.loads(base64.urlsafe_b64decode(b + "=" * (-len(b) % 4)))
        return p if p.get("exp", 0) > time.time() and p.get("sid") not in _revoked else None
    except Exception: return None

def verify_google(credential):
    """Ask Google to validate the ID token; accept only the configured admin e-mail. Returns email or raises."""
    cid, admin = os.environ.get("GOOGLE_CLIENT_ID", "").strip(), os.environ.get("ADMIN_EMAIL", "").strip().lower()
    if not cid or not admin: raise PermissionError("not configured")
    if not isinstance(credential, str) or len(credential) > 4096: raise PermissionError("bad token")
    url = "https://oauth2.googleapis.com/tokeninfo?" + urllib.parse.urlencode({"id_token": credential})
    d = json.load(urllib.request.urlopen(url, timeout=10))
    ok = (d.get("aud") == cid and d.get("iss") in ("accounts.google.com", "https://accounts.google.com")
          and str(d.get("email_verified")).lower() == "true" and int(d.get("exp", 0)) > time.time()
          and (not d.get("iat") or time.time() - int(d["iat"]) < 900))
    if not ok or str(d.get("email", "")).lower() != admin: raise PermissionError("denied")
    return admin

# ---------------------------------------------------------------- state for the dashboard
def _extra_state(work):
    """read-only data for the accuracy / map / early-warning / AI-review tabs (everything comes from files the runner already keeps)"""
    out = {}
    au = _read(os.path.join(work, "audit.json"), None) or {}
    out["accuracy"] = {k: au.get(k) for k in ("updated", "ok", "counts", "checked", "history", "issues")}
    ev = _read(os.path.join(work, "events.json"), {}) or {}
    out["events"] = [{k: e.get(k) for k in ("id", "t", "type", "place", "title", "lat", "lon", "approx", "side", "src", "srcs", "gv", "url")} for e in (ev.get("items") or [])[:120]]
    out["events_meta"] = {"updated": ev.get("updated"), "geocoder": (ev.get("audit") or {}).get("geocoder"), "merged": len(ev.get("merged") or {})}
    cv = _read(os.path.join(work, "civil.json"), {}) or {}
    out["civil"] = (cv.get("items") or [])[:25]
    rd = os.path.join(os.environ.get("RQ_SRC", "/opt/rqban"), "reports"); reps = []
    try:
        for f in sorted(os.listdir(rd))[::-1][:20]:
            if f.endswith(".json"):
                r = _read(os.path.join(rd, f), None)
                if isinstance(r, dict): reps.append(dict(r, file=f))
    except Exception: pass
    fl = _read(os.path.join(work, "flights.json"), {}) or {}
    out["flights"] = {"updated": fl.get("updated"), "source": fl.get("source"), "n": fl.get("n"), "dbg": fl.get("dbg")}
    out["reviews"] = reps
    return out

# ---------------------------------------------------------------- coalition show manager (videos + schedule), managed from the dashboard
SHOW_MAX = 80 * 1024 * 1024
VID = (".mp4", ".webm"); AUD = (".mp3", ".m4a")
SHOW_DEF = {"enabled": True, "delay_min": 35, "delay_max": 155, "cooldown_h": 6, "mode": "all", "max_items": 0,
            "music": True, "window_on": False, "from": "00:00", "to": "23:59", "tz": "Asia/Riyadh", "days": [0, 1, 2, 3, 4, 5, 6]}

def sdir():
    d = os.path.join(adir(), "show", "media"); os.makedirs(d, exist_ok=True); return os.path.dirname(d)

def _mdir(): return os.path.join(sdir(), "media")

def show_load():
    """managed show (dashboard owns it). First call adopts the repo's show/ folder so nothing is lost."""
    p = os.path.join(sdir(), "show.json"); d = _read(p, None)
    if d is None:
        src = os.path.join(os.environ.get("RQ_SRC", "/opt/rqban"), "show"); old = _read(os.path.join(src, "show.json"), {}) or {}
        items = []
        for i, it in enumerate(old.get("items") or []):
            f = os.path.basename(str(it.get("video") or ""))
            if f and os.path.isfile(os.path.join(src, f)):
                shutil.copyfile(os.path.join(src, f), os.path.join(_mdir(), f))
                items.append(dict(it, id="s%d" % i, enabled=True, video="show/" + f, **{"from": "", "until": ""}))
        if os.path.isfile(os.path.join(src, "music.mp3")): shutil.copyfile(os.path.join(src, "music.mp3"), os.path.join(_mdir(), "music.mp3"))
        d = {"settings": dict(SHOW_DEF), "items": items}
    d["settings"] = dict(SHOW_DEF, **(d.get("settings") or {}))
    return d

def _num(v, lo, hi, dflt):
    try: return max(lo, min(hi, float(v)))
    except Exception: return dflt

def show_validate(b):
    st = b.get("settings") or {}; hm = lambda v, d: v if re.match(r"^([01]\d|2[0-3]):[0-5]\d$", str(v)) else d
    S = {"enabled": bool(st.get("enabled", True)), "delay_min": int(_num(st.get("delay_min"), 0, 3600, 35)), "delay_max": int(_num(st.get("delay_max"), 0, 7200, 155)),
         "cooldown_h": _num(st.get("cooldown_h"), 0, 720, 6), "mode": st.get("mode") if st.get("mode") in ("all", "random", "latest") else "all",
         "max_items": int(_num(st.get("max_items"), 0, 50, 0)), "music": bool(st.get("music", True)), "window_on": bool(st.get("window_on")),
         "from": hm(st.get("from"), "00:00"), "to": hm(st.get("to"), "23:59"), "tz": "Asia/Riyadh",
         "days": sorted({int(x) for x in (st.get("days") or []) if str(x).isdigit() and 0 <= int(x) <= 6}) or list(range(7))}
    if S["delay_max"] < S["delay_min"]: S["delay_max"] = S["delay_min"]
    media = set(os.listdir(_mdir())); items = []
    for i, it in enumerate((b.get("items") or [])[:60]):
        f = os.path.basename(str(it.get("video") or "")); vf = f if f in media and f.lower().endswith(VID) else ""
        if not vf: raise ValueError("ملف الفيديو غير موجود لأحد العناصر: " + _s(it.get("title"), 40))
        if _s(it.get("place"), 60):
            la, lo = _num(it.get("lat"), -90, 90, None), _num(it.get("lon"), -180, 180, None)
            if la is None or lo is None: raise ValueError("إحداثيات غير صحيحة: " + _s(it.get("place"), 40))
        else:
            la = lo = None  # location not specified: the show frames all of Yemen, no target marker
        dt = lambda v: v if re.match(r"^\d{4}-\d{2}-\d{2}$", str(v or "")) else ""
        items.append({"id": _s(it.get("id"), 20) or "i%d" % i, "enabled": bool(it.get("enabled", True)), "place": _s(it.get("place"), 60), "lat": la, "lon": lo,
                      "date": _s(it.get("date"), 40), "src": _s(it.get("src"), 80), "title": _s(it.get("title"), 140), "video": "show/" + vf,
                      "dur": round(_num(it.get("dur"), 0, 3600, 0), 1), "from": dt(it.get("from")), "until": dt(it.get("until"))})
    return {"settings": S, "items": items}

def show_publish(www, dests):
    """copy the managed media + a public show.json to every country's show folder; remove files that were deleted in the dashboard"""
    d = show_load(); keep = {os.path.basename(i["video"]) for i in d["items"]} | ({"music.mp3"} if os.path.isfile(os.path.join(_mdir(), "music.mp3")) else set())
    pub = {"updated": time.strftime("%Y-%m-%d", time.gmtime()), "settings": d["settings"], "items": [i for i in d["items"] if i.get("enabled", True)]}
    data = json.dumps(pub, ensure_ascii=False, indent=1).encode()
    for dest in dests:
        dd = os.path.join(www, dest); os.makedirs(dd, exist_ok=True)
        for f in keep:
            sp, dp = os.path.join(_mdir(), f), os.path.join(dd, f)
            if os.path.isfile(sp) and not (os.path.isfile(dp) and os.path.getsize(dp) == os.path.getsize(sp)):
                tmp = os.path.join(dd, "." + f + ".tmp"); shutil.copyfile(sp, tmp); os.replace(tmp, dp)
        for f in os.listdir(dd):
            if f.lower().endswith(VID + AUD) and f not in keep and not f.startswith("."):
                try: os.remove(os.path.join(dd, f))
                except OSError: pass
        jp = os.path.join(dd, "show.json")
        try: same = open(jp, "rb").read() == data
        except OSError: same = False
        if not same:
            tmp = jp + ".tmp"; open(tmp, "wb").write(data); os.replace(tmp, jp)

def show_save(body, who):
    with _lock:
        d = show_validate(body); p = os.path.join(sdir(), "show.json")
        if os.path.isfile(p):
            shutil.copyfile(p, os.path.join(sdir(), "show.prev.json"))
        open(p + ".tmp", "w", encoding="utf-8").write(json.dumps(d, ensure_ascii=False, indent=1)); os.replace(p + ".tmp", p)
        used = {os.path.basename(i["video"]) for i in d["items"]}
        for f in os.listdir(_mdir()):   # files no longer used by any item are deleted (music.mp3 is kept)
            if f.lower().endswith(VID) and f not in used:
                try: os.remove(os.path.join(_mdir(), f))
                except OSError: pass
    audit(who, "show_save", "%d items" % len(d["items"]))
    _ctx["apply"]()

def _magic_ok(head, ext):
    if ext in (".mp4", ".m4a"): return head[4:8] == b"ftyp"
    if ext == ".webm": return head[:4] == b"\x1a\x45\xdf\xa3"
    if ext == ".mp3": return head[:3] == b"ID3" or (len(head) > 1 and head[0] == 0xFF and head[1] & 0xE0 == 0xE0)
    return False

def show_upload(handler, who, kind, orig):
    n = int(handler.headers.get("Content-Length") or 0); ext = os.path.splitext(orig)[1].lower()
    if kind == "music": ext_ok = ext in (".mp3",)
    else: ext_ok = ext in VID
    if not ext_ok: raise ValueError("نوع الملف غير مدعوم (الفيديو mp4 أو webm، والموسيقى mp3)")
    if n <= 0 or n > SHOW_MAX: raise ValueError("حجم الملف غير مقبول (الحد 80 ميجابايت)")
    name = "music.mp3" if kind == "music" else "v%d%s" % (int(time.time()), ext)
    tmp = os.path.join(_mdir(), ".up.tmp"); left = n; first = b""
    with open(tmp, "wb") as f:
        while left > 0:
            ch = handler.rfile.read(min(1 << 20, left))
            if not ch: break
            if not first: first = ch[:16]
            f.write(ch); left -= len(ch)
    if left > 0 or not _magic_ok(first, ext):
        try: os.remove(tmp)
        except OSError: pass
        raise ValueError("الملف تالف أو ليس بالصيغة المعلنة")
    os.replace(tmp, os.path.join(_mdir(), name)); audit(who, "show_upload", "%s %d KB" % (name, n // 1024))
    if kind == "music": _ctx["apply"]()
    return name

# ---------------------------------------------------------------- event kinds (icon + rule), managed from the dashboard
SHAPES = ("oc", "tr", "hx", "sq", "dm", "sh", "ci")
def kinds_path(slug=None): return os.path.join(adir(), "kinds.json") if not slug else kinds_path_c(slug)
def kinds_load():
    d = _read(kinds_path(), None)
    if d is None: d = _read(os.path.join(os.environ.get("RQ_SRC", "/opt/rqban"), "scripts", "eventkinds.json"), {"kinds": []})
    return d
_TAG = re.compile(r"<(/?)(g|path|circle|rect|line|polyline|polygon|ellipse)\b([^>]*)>", re.I)
def _clean_glyph(g):
    g = _s(g, 1500); out = []
    for m in re.finditer(r"<[^>]*>", g):
        t = _TAG.fullmatch(m.group(0))
        if not t or re.search(r"on\w+\s*=|javascript:|href|style", t.group(3), re.I): raise ValueError("الرمز يحتوي عناصر غير مسموحة")
        out.append(m.group(0))
    if not out: raise ValueError("الرمز فارغ")
    return "".join(out)
def kinds_validate(body):
    out, seen = [], set()
    for k in (body.get("kinds") or [])[:40]:
        key = _s(k.get("key"), 12).lower()
        if not re.match(r"^[a-z0-9_]{2,12}$", key) or key in seen or key in ("air", "mis", "drn", "shl", "clash", "cas", "int", "sea", "hum", "wat", "gen", "drone"): raise ValueError("مفتاح غير صالح أو مكرر: " + key)
        seen.add(key)
        rx, need, no = _s(k.get("rx"), 500), _s(k.get("need"), 300), _s(k.get("not"), 300)
        for r in (rx, need, no):
            if r:
                try: re.compile(r)
                except re.error: raise ValueError("تعبير غير صالح في «%s»" % _s(k.get("name"), 30))
        if not rx: raise ValueError("اكتب كلمات التصنيف لـ «%s»" % _s(k.get("name"), 30))
        col = _s(k.get("color"), 7)
        out.append({"key": key, "name": _s(k.get("name"), 40) or key, "desc": _s(k.get("desc"), 120), "color": col if re.match(r"^#[0-9a-fA-F]{6}$", col) else "#94a3b8",
                    "shape": k.get("shape") if k.get("shape") in SHAPES else "ci", "glyph": _clean_glyph(k.get("glyph")), "rx": rx, "need": need, "not": no, "on": bool(k.get("on", True))})
    return {"version": 1, "kinds": out}
def kinds_save(body, who):
    d = kinds_validate(body); slug = _s(body.get("country"), 20) or None
    if slug and slug not in _countries(): raise ValueError("دولة غير معروفة")
    kp = kinds_path(slug)
    with _lock:
        open(kp + ".tmp", "w", encoding="utf-8").write(json.dumps(d, ensure_ascii=False, indent=1)); os.replace(kp + ".tmp", kp)
    audit(who, "kinds_save", "%s%d kinds" % (slug + " " if slug else "", len(d["kinds"]))); _ctx["apply"]()
    try: _ctx["runnow"]((slug + "/" if slug else "") + "fetch_events.py")
    except Exception: pass

# ---------------------------------------------------------------- visitor statistics (anonymous, first-party, aggregated)
import collections
_ONLINE = {}; _DAYS = {}; _DIRTY = set(); _SUM = {}; _rate = {}
BOTRX = re.compile(r"bot|crawl|spider|slurp|headless|lighthouse|preview|facebookexternalhit|curl|python|wget|monitor", re.I)
def _sdir():
    d = os.path.join(adir(), "stats"); os.makedirs(d, exist_ok=True); return d
def _day(): return time.strftime("%Y-%m-%d", time.gmtime(time.time() + 3 * 3600))   # Riyadh day
def _dayload(day):
    if day not in _DAYS: _DAYS[day] = _read(os.path.join(_sdir(), day + ".json"), None) or {"v": {}, "ev": {}, "hr": [0] * 24, "ref": {}}
    return _DAYS[day]
def record_hit(handler, body):
    ua = handler.headers.get("User-Agent") or ""
    if BOTRX.search(ua): return
    ip = handler._ip(); now = time.time(); r = [t for t in _rate.get(ip, []) if now - t < 60]
    if len(r) >= 40: return
    r.append(now); _rate[ip] = r
    vid, sid, pg, e = _s(body.get("v"), 32), _s(body.get("s"), 16), body.get("p"), _s(body.get("e"), 30)
    if not re.match(r"^[a-z0-9]{8,32}$", vid) or pg not in (("home", "yemen") + tuple(_countries())) or not re.match(r"^[A-Za-z0-9_:\-\u0600-\u06FF ]{1,30}$", e): return
    cc = (handler.headers.get("CF-IPCountry") or "")[:2].upper(); cc = cc if re.match(r"^[A-Z]{2}$", cc) else "??"
    dev = "mobile" if ("Mobi" in ua or int(_num(body.get("w"), 0, 10000, 1000)) < 820) else "desktop"
    day = _day(); hour = int(time.strftime("%H", time.gmtime(now + 3 * 3600)))
    with _lock:
        d = _dayload(day); v = d["v"].setdefault(vid, {"f": now, "l": now, "pv": 0, "s": 0, "cc": cc, "dev": dev, "ss": [], "new": 1 if body.get("n") else 0, "first": pg})
        pp = v.setdefault("pg", {}).setdefault(pg, {"pv": 0, "s": 0, "ss": []})   # the same numbers per page (home / yemen / lebanon)
        dp = d.setdefault("pp", {}).setdefault(pg, {"hr": [0] * 24, "ev": {}, "ref": {}})
        prev = _ONLINE.get(vid)
        if prev and 0 < now - prev[0] <= 75 and e in ("hb", "pv"):
            v["s"] += now - prev[0]   # seen continuously: counts as time spent
            if prev[1] == pg: pp["s"] += now - prev[0]
        v["l"] = now
        if sid and sid not in v["ss"] and len(v["ss"]) < 30: v["ss"].append(sid)
        if sid and sid not in pp["ss"] and len(pp["ss"]) < 30: pp["ss"].append(sid)
        if e == "pv":
            v["pv"] += 1; d["hr"][hour] += 1; pp["pv"] += 1; dp["hr"][hour] += 1
            ref = _s(body.get("r"), 60).lower()
            if ref and "rqban" not in ref:
                d["ref"][ref] = d["ref"].get(ref, 0) + 1; dp["ref"][ref] = dp["ref"].get(ref, 0) + 1
        elif e != "hb": d["ev"][e] = d["ev"].get(e, 0) + 1; dp["ev"][e] = dp["ev"].get(e, 0) + 1
        _ONLINE[vid] = (now, pg); _DIRTY.add(day)

def _agg(d, pg=None):
    """pg=None: the whole platform; pg='lebanon' etc.: only that page's visitors (recorded per page since this was added)"""
    if pg:
        V = [{"s": x["s"], "pv": x["pv"], "ss": x["ss"], "cc": v["cc"], "dev": v["dev"], "new": 1 if (v.get("first") == pg and v["new"]) else 0}
             for v in d["v"].values() for x in [(v.get("pg") or {}).get(pg)] if x]
        dp = (d.get("pp") or {}).get(pg) or {"hr": [0] * 24, "ev": {}, "ref": {}}
        d = {"hr": dp["hr"], "ev": dp["ev"], "ref": dp["ref"]}; n = len(V)
    else: V = list(d["v"].values()); n = len(V)
    cc = collections.Counter(v["cc"] for v in V); dev = collections.Counter(v["dev"] for v in V)
    secs = sum(v["s"] for v in V); sess = sum(max(1, len(v["ss"])) for v in V)
    return {"visitors": n, "sessions": sess, "pv": sum(v["pv"] for v in V), "secs": int(secs), "avg": int(secs / sess) if sess else 0,
            "engaged": sum(1 for v in V if v["s"] >= 60), "new": sum(v["new"] for v in V), "countries": cc.most_common(8), "devices": dict(dev),
            "hours": d["hr"], "events": sorted(d["ev"].items(), key=lambda x: -x[1])[:20], "refs": sorted(d["ref"].items(), key=lambda x: -x[1])[:8]}

def stats_refresh():
    with _lock:
        now = time.time()
        for k in [k for k, (t, _) in _ONLINE.items() if now - t > 120]: del _ONLINE[k]
        for day in list(_DIRTY):
            p = os.path.join(_sdir(), day + ".json"); open(p + ".tmp", "w").write(json.dumps(_DAYS[day], ensure_ascii=False)); os.replace(p + ".tmp", p)
        _DIRTY.clear()
        files = sorted(f for f in os.listdir(_sdir()) if re.match(r"^\d{4}-\d{2}-\d{2}\.json$", f))
        for f in files[:-120]:
            try: os.remove(os.path.join(_sdir(), f))
            except OSError: pass
        today = _day(); series = []
        for f in files[-14:]:
            day = f[:-5]; a = _agg(_dayload(day)); series.append({"day": day, "visitors": a["visitors"], "sessions": a["sessions"], "avg": a["avg"], "pv": a["pv"]})
        on = [pg for t, pg in _ONLINE.values() if now - t <= 75]
        pages = {}
        for slug in ("home", "yemen") + tuple(_countries()):
            ser = []
            for f in files[-14:]:
                a = _agg(_dayload(f[:-5]), slug); ser.append({"day": f[:-5], "visitors": a["visitors"], "sessions": a["sessions"], "avg": a["avg"], "pv": a["pv"]})
            pages[slug] = {"today": _agg(_dayload(today), slug), "series": ser, "now": on.count(slug)}
        _SUM.clear(); _SUM.update({"now": {"all": len(on), "home": on.count("home"), "yemen": on.count("yemen"), **{k: on.count(k) for k in _countries()}}, "today": _agg(_dayload(today)), "series": series, "day": today, "pages": pages})

def _stats_loop():
    while True:
        time.sleep(20)
        try: stats_refresh()
        except Exception: pass

def _countries():
    try: return _ctx["countries"]() or {}
    except Exception: return {}

def _country_keys():
    """feed keys of the other countries: country.<slug> (master switch) and <slug>.<feed>"""
    out = []
    for slug, c in _countries().items():
        out.append("country." + slug)
        out += [slug + "." + f for f in sorted(set((c.get("feeds") or {}).values()))]
    return out

def _country_scripts():
    """{ 'lebanon/fetch_events.py': {...} } for every lane script of the other countries (key = slug/script)"""
    out = {}
    for slug, c in _countries().items():
        for lane, its in (c.get("lanes") or {}).items():
            for it in its: out[slug + "/" + it[0]] = {"lane": lane, "every": it[1], "feed": (c.get("feeds") or {}).get(it[0]), "slug": slug}
    return out

def _feed_info(wd, fname):
    p = os.path.join(wd, fname)
    try: m = os.path.getmtime(p)
    except OSError: return {"items": None, "age_min": None}
    d = _read(p, {}) or {}
    n = None
    for k in ("items", "roads", "pts", "sats"):
        if isinstance(d.get(k), list): n = len(d[k]); break
    if n is None and "now" in d: n = 1
    return {"items": n, "age_min": int((time.time() - m) / 60), "updated": d.get("updated")}

def occ_public():
    """occupation positions entered in the dashboard (each has a named source); expired ones are dropped"""
    today = time.strftime("%Y-%m-%d", time.gmtime())
    return {"items": [{"n": e["n"], "p": [e["lon"], e["lat"]], "d": e["d"], "s": e["s"], "u": e.get("u", "")}
                      for e in (load_overrides().get("lebanon_occ") or []) if not e.get("until") or e["until"] >= today]}

def roads_public():
    """road status entered in the dashboard (closed / slow / reopened), each with a named source; expired ones dropped"""
    today = time.strftime("%Y-%m-%d", time.gmtime())
    return {"items": [{"n": e["n"], "st": e["st"], "p": [e["lon"], e["lat"]], "d": e["d"], "s": e["s"], "u": e.get("u", "")}
                      for e in (load_overrides().get("lebanon_roads") or []) if not e.get("until") or e["until"] >= today]}

def kinds_path_c(slug): return os.path.join(adir(), "kinds_%s.json" % slug)

def _country_state(work, eff, chans):
    out = {}; ov = load_overrides()
    for slug, c in _countries().items():
        wd = os.path.join(work, slug); ev = _read(os.path.join(wd, "events.json"), {}) or {}
        files = c.get("files") or {}
        fk = sorted(set((c.get("feeds") or {}).values()))
        cfg = (ov.get("countries") or {}).get(slug) or {}
        seed = _read(os.path.join(os.environ.get("RQ_SRC", "/opt/rqban"), "countries", slug, "scripts", "eventkinds.json"), {"kinds": []})
        out[slug] = {"name": c.get("name") or slug, "on": bool((eff.get("feeds") or {}).get("country." + slug, False)),
                     "feeds": fk, "updated": ev.get("updated"), "files": {f: _feed_info(wd, files.get(f) or (f + ".json")) for f in fk},
                     "scripts": {k: v for k, v in _country_scripts().items() if v["slug"] == slug},
                     "audit": ev.get("audit") or {},
                     "cfg": {"channels": cfg.get("channels") if "channels" in cfg else [dict(x) for x in chans if x.get("ch") not in (c.get("exclude_channels") or [])] + [dict(e, enabled=True) for e in (c.get("extra_channels") or []) if e.get("ch") not in {x.get("ch") for x in chans}],
                             "ban_phrases_extra": cfg.get("ban_phrases_extra", []), "reject_sources_extra": cfg.get("reject_sources_extra", [])},
                     "kinds": _read(kinds_path_c(slug), None) or seed,
                     "events": [{k: e.get(k) for k in ("id", "t", "type", "place", "title", "approx", "src", "srcs", "gv", "url")} for e in (ev.get("items") or [])[:120]]}
    return out

def write_country_controls(base):
    """each country's scripts get their own effective control file: global policy + that country's sources and extra filters (never weaker)"""
    ov = load_overrides()
    for slug in _countries():
        c = effective_control(base); np = c.setdefault("news_policy", {}); cfg = (ov.get("countries") or {}).get(slug) or {}
        if "channels" in cfg: np["telegram_channels"] = [{k: v for k, v in e.items() if k != "enabled"} for e in cfg["channels"] if e.get("enabled", True)]
        else:   # no explicit list saved from the dashboard: the shared list plus this country's own extra sources (country.json: extra_channels)
            cur = list(np.get("telegram_channels") or []); have = {e.get("ch") for e in cur}
            for e in (_countries().get(slug) or {}).get("extra_channels") or []:
                if e.get("ch") not in have: cur.append(dict(e))
            if cur: np["telegram_channels"] = cur
        for key in ("ban_phrases_extra", "reject_sources_extra"):
            if key in cfg: np[key] = list(dict.fromkeys(list(np.get(key) or []) + cfg[key]))
        tmp = os.path.join(adir(), "control_eff_%s.json.tmp" % slug)
        json.dump(c, open(tmp, "w", encoding="utf-8"), ensure_ascii=False); os.replace(tmp, os.path.join(adir(), "control_eff_%s.json" % slug))

def build_state():
    ov = load_overrides(); ctx = _ctx; ctx["write_status"]()
    st = _read(os.path.join(ctx["work"], "status.json"), {}) or {}
    base = ctx["base_control"](); eff = effective_control(base)
    chans = ov.get("channels")
    if chans is None:
        chans = [dict(e, enabled=True) for e in (base.get("news_policy") or {}).get("telegram_channels", [])]
    site = ov.get("site") or {}
    return {
        "overrides": ov, "status": st, "feeds": ctx["feeds"](), "scripts": ctx["scripts"](),
        "effective_feeds": eff.get("feeds", {}), "paused": eff.get("paused", False),
        "channels": chans, "ban_phrases_extra": ov.get("ban_phrases_extra", []), "reject_sources_extra": ov.get("reject_sources_extra", []),
        "ban_phrases_repo": (base.get("news_policy") or {}).get("ban_phrases_extra", []),
        "budget": {"fr24_monthly_credits": (eff.get("budget") or {}).get("fr24_monthly_credits") or int(os.environ.get("FR24_MONTHLY_CREDITS") or 0)},
        "maintenance": ov.get("maintenance") or {"on": False, "title": "", "message": "", "eta": ""},
        "site": {"pin_on": site.get("pin_on", True), "pin_set": bool(site.get("pin_hash")), "show_on": site.get("show_on", True),
                 "banner": site.get("banner") or {"on": False, "text": "", "level": "info"}},
        "version": ctx["version"](), "uptime": int(time.time() - ctx["started"]), "now": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "audit": audit_tail(), "log": list(ctx["logs"]())[-120:],
        "history": sorted(os.listdir(os.path.join(adir(), "history")))[::-1][:30],
        "countries": _country_state(ctx["work"], eff, chans), "extra": _extra_state(ctx["work"]), "show": show_load(), "kinds": kinds_load(), "visits": dict(_SUM), "push": push_state_view(), "tg": tg_state_view(),
    }

# ---------------------------------------------------------------- mobile push (web app notifications)
try:
    import webpush as _wp
except Exception:  # keeps the dashboard alive even if the module is missing
    _wp = None
PUSH_DEF = {"on": True, "events": True, "breaking": True, "kinds": [], "per_hour": 150, "country": "yemen"}
_CNAME = {"yemen": "اليمن", "lebanon": "لبنان"}
_FLAG = {"yemen": "\U0001F1FE\U0001F1EA", "lebanon": "\U0001F1F1\U0001F1E7"}
_KIND_AR = {"air": "غارة جوية", "mis": "صاروخ", "drn": "مسيّرة", "drone": "مسيّرة", "shl": "قصف مدفعي", "clash": "اشتباكات", "cas": "ضحايا مدنيون",
            "int": "اعتراض / إسقاط", "sea": "حادث بحري", "hum": "مساعدات وإغاثة", "wat": "مياه وخدمات", "gen": "حدث"}
_SA_RX = re.compile(r"(السعودي|سعودي|المملكة|مملكة|الرياض|جدة|مكة|المدينة المنورة|الدمام|الطائف|ينبع|تبوك|نجران|جازان|عسير)")
_pair = {}; _pair_rl = {}; _plock = threading.Lock()
def _pf(n): return os.path.join(adir(), n)
def push_cfg():
    c = dict(PUSH_DEF); c.update(_read(_pf("push_cfg.json"), {}) or {}); return c
def push_cfg_save(b, who):
    old = push_cfg(); n = dict(old)
    n["on"] = bool(b.get("on", old["on"])); n["events"] = bool(b.get("events", old["events"])); n["breaking"] = bool(b.get("breaking", old["breaking"]))
    n["per_hour"] = int(_num(b.get("per_hour"), 1, 300, old["per_hour"]))
    n["kinds"] = [k for k in (b.get("kinds") or []) if isinstance(k, str) and re.match(r"^[a-z0-9_]{1,12}$", k)][:40]
    n["country"] = old.get("country", "yemen")
    json.dump(n, open(_pf("push_cfg.json"), "w", encoding="utf-8"), ensure_ascii=False); audit(who, "push_cfg", json.dumps(n, ensure_ascii=False)[:200])
def push_subs(): return _read(_pf("push_subs.json"), []) or []
def _subs_save(L): json.dump(L, open(_pf("push_subs.json"), "w", encoding="utf-8"), ensure_ascii=False)
def push_key():
    if not _wp: return ""
    return _wp.b64u(_wp.public_bytes(_wp.load_private(_pf("vapid_private"))))
def push_pair_new(who):
    """one-time code (10 min) typed in the installed app: only an admin can create it, so only the admin's own devices can subscribe"""
    code = "".join(secrets.choice("ABCDEFGHJKLMNPQRSTUVWXYZ23456789") for _ in range(8)); code = code[:4] + "-" + code[4:]
    with _plock:
        now = time.time()
        for k in [k for k, v in _pair.items() if v < now]: _pair.pop(k, None)
        _pair[code] = now + 600
    audit(who, "push_pair"); return code
def push_subscribe(b, ip):
    if not _wp: raise ValueError("الإشعارات غير متاحة على السيرفر")
    now = time.time(); r = [t for t in _pair_rl.get(ip, []) if now - t < 3600]
    if len(r) >= 8: raise ValueError("كثرة محاولات. حاول لاحقاً")
    r.append(now); _pair_rl[ip] = r
    # الاشتراك مفتوح لأي جهاز (الأخبار عامة أصلاً)؛ الحماية: CSRF + حد محاولات + قائمة مسموحة للعناوين + سقف للأجهزة
    sub = b.get("sub") or {}; ep = _s(sub.get("endpoint"), 1200)
    if not _wp.endpoint_ok(ep): raise ValueError("عنوان الإشعارات غير مقبول")
    L = [x for x in push_subs() if x.get("endpoint") != ep]
    ua = (b.get("ua") or "")[:80]
    L.append({"id": hashlib.sha1(ep.encode()).hexdigest()[:10], "endpoint": ep, "label": _s(b.get("label"), 40) or ("iPhone" if "iPhone" in ua else "جهاز"), "added": time.strftime("%Y-%m-%d %H:%M", time.gmtime())})
    _subs_save(L[-300:]); audit("device", "push_subscribe", L[-1]["id"])
    # إشعار ترحيبي فوري لهذا الجهاز وحده: يثبت أن الطريق يعمل ويسجّل رمز ردّ خدمة الدفع
    _push_alert(_room(), "تم تفعيل الإشعارات على هذا الجهاز ✓", "welcome")
    st = _wp.send(_wp.load_private(_pf("vapid_private")), ep)
    L = push_subs()
    for x in L:
        if x.get("endpoint") == ep: x["last_st"] = st; x["last_at"] = time.strftime("%Y-%m-%d %H:%M", time.gmtime())
    _subs_save(L); return st
def push_selftest(b, ip):
    """تجربة لجهاز المستخدم نفسه فقط، بنفس صيغة الإشعارات الحقيقية (3 مرات/ساعة لكل عنوان)"""
    if not _wp: raise ValueError("الإشعارات غير متاحة")
    now = time.time(); r = [t for t in _pair_rl.get("t" + ip, []) if now - t < 3600]
    if len(r) >= 3: raise ValueError("كثرة التجارب. حاول بعد قليل")
    r.append(now); _pair_rl["t" + ip] = r
    ep = _s((b.get("endpoint")), 1200)
    if not any(x.get("endpoint") == ep for x in push_subs()): raise ValueError("هذا الجهاز غير مسجّل. فعّل الإشعارات أولاً")
    _push_alert(_room(), "تجربة · صاروخ · مأرب\nهكذا سيصلك الحدث عند وقوعه", "selftest")
    return _wp.send(_wp.load_private(_pf("vapid_private")), ep)
def push_remove(sid, who):
    _subs_save([x for x in push_subs() if x.get("id") != sid]); audit(who, "push_remove", sid)
def _feed(): return _read(_pf("push_feed.json"), {"seq": 0, "items": []}) or {"seq": 0, "items": []}
def push_feed_public(): return {"items": _feed()["items"][-20:]}
def _room():
    c = push_cfg().get("country", "yemen")
    return _FLAG.get(c, "") + " غرفة عمليات " + _CNAME.get(c, "اليمن")
def _push_alert(title, body, tag, url="/yemen/"):
    with _plock:
        f = _feed(); f["seq"] = f.get("seq", 0) + 1
        f["items"] = (f.get("items") or [])[-39:] + [{"seq": f["seq"], "at": int(time.time()), "title": title, "body": body, "tag": tag, "url": url}]
        json.dump(f, open(_pf("push_feed.json"), "w", encoding="utf-8"), ensure_ascii=False)
    return f["seq"]
def push_deliver():
    """wake every registered device in parallel; dead subscriptions (404/410) are removed"""
    if not _wp: return 0
    from concurrent.futures import ThreadPoolExecutor
    d = _wp.load_private(_pf("vapid_private")); subs = push_subs()
    with ThreadPoolExecutor(max_workers=16) as ex: sts = list(ex.map(lambda x: _wp.send(d, x["endpoint"]), subs))
    ok = 0; keep = []; stamp = time.strftime("%Y-%m-%d %H:%M", time.gmtime())
    for x, st in zip(subs, sts):
        x["last_st"] = st; x["last_at"] = stamp
        if st in (404, 410): continue
        if 200 <= st < 300: ok += 1; x["last_ok"] = stamp
        keep.append(x)
    _subs_save(keep)
    return ok
def push_test(who):
    audit(who, "push_test")
    if not push_subs(): raise ValueError("لا توجد أجهزة مربوطة بعد")
    _push_alert(_room(), "اختبار الإشعارات ✓ — إذا وصلتك هذه الرسالة فكل شيء يعمل", "test" + str(int(time.time())))
    return push_deliver()
def _kname(k):
    if k in _KIND_AR: return _KIND_AR[k]
    try:
        for e in (kinds_load().get("kinds") or []):
            if e.get("key") == k: return e.get("name") or "حدث"
    except Exception: pass
    return "حدث"
def _lb_kinds():
    try:
        d = _read(os.path.join(_ctx["src"], "countries", "lebanon", "scripts", "eventkinds.json"), {}) or {}
        L = d.get("kinds") if isinstance(d, dict) else d
        return {e.get("key"): e.get("name") for e in (L or []) if isinstance(e, dict) and e.get("key")}
    except Exception: return {}
def _room_of(slug):
    return _FLAG.get(slug, "") + " غرفة عمليات " + _CNAME.get(slug, slug)
def push_scan():
    """every few seconds: compose alerts for ALL events / urgent news (every room) that appeared since the last scan"""
    cfg = push_cfg()
    work = _ctx["work"]; now = time.time()
    st = _read(_pf("push_state.json"), None) or {}
    import calendar
    def age(t):
        try: return now - calendar.timegm(time.strptime(t, "%Y-%m-%dT%H:%M:%SZ"))
        except Exception: return 1e9
    fresh = []   # (room, body, tag)
    for slug in ("yemen", "lebanon"):
        wd = work if slug == "yemen" else os.path.join(work, slug)
        ke, kb = ("ev", "br") if slug == "yemen" else ("ev_" + slug, "br_" + slug)
        evs = (_read(os.path.join(wd, "events.json"), {}) or {}).get("items") or []
        brs = (_read(os.path.join(wd, "breaking.json"), {}) or {}).get("items") or []
        if not evs and not brs and ke not in st: continue
        first = ke not in st            # first sight of this room: remember what exists, alert nothing old
        seen_e, seen_b = set(st.get(ke, [])), set(st.get(kb, []))
        lk = _lb_kinds() if slug == "lebanon" else None
        room = _room_of(slug)
        for e in sorted(evs, key=lambda x: x.get("t", "")):
            if not e.get("id") or e["id"] in seen_e: continue
            seen_e.add(e["id"])
            if first or not cfg["events"] or age(e.get("t", "")) > 3 * 3600: continue
            if cfg["kinds"] and e.get("type") not in cfg["kinds"]: continue
            kn = (lk.get(e.get("type")) if lk else None) or _kname(e.get("type"))
            fresh.append((room, kn + " · " + (e.get("place") or "") + "\n" + (e.get("title") or "")[:170], "ev" + e["id"]))
        for n in sorted(brs, key=lambda x: x.get("t", "")):
            if not n.get("id") or n["id"] in seen_b: continue
            seen_b.add(n["id"])
            if first or not cfg["breaking"] or not n.get("u") or age(n.get("t", "")) > 30 * 60: continue
            if slug == "yemen" and _SA_RX.search(n.get("h", "")): continue   # same rule as the site's breaking strip
            fresh.append((room, "عاجل · " + (n.get("s") or "") + "\n" + (n.get("h") or "")[:190], "br" + n["id"]))
        st[ke] = list(seen_e)[-800:]; st[kb] = list(seen_b)[-400:]
    sent = 0
    if cfg["on"] and fresh and push_subs():
        hour = sum(1 for x in _feed()["items"] if now - x.get("at", 0) < 3600 and not str(x.get("tag", "")).startswith(("test", "welcome", "selftest", "optest")))
        for room, body, tag in fresh:
            if hour >= cfg["per_hour"]: st["suppressed"] = st.get("suppressed", 0) + 1; continue
            _push_alert(room, body, tag); hour += 1; sent += 1
        if sent: push_deliver(); st["sent"] = st.get("sent", 0) + sent
    json.dump(st, open(_pf("push_state.json"), "w"))
    return sent
# ---------------------------------------------------------------- Telegram reports (audit / digest / AI reviews → the owner's own chat)
TG_DEF = {"on": False, "chat_id": "", "problems": True, "digest": True, "reviews": True}
def tg_cfg():
    c = dict(TG_DEF); c.update(_read(_pf("tg_cfg.json"), {}) or {}); return c
def _tg_token():
    try: return open(_pf("tg_token"), encoding="utf-8").read().strip()
    except Exception: return ""
def _tg_call(method, data):
    t = _tg_token()
    if not t: raise ValueError("لم يُحفظ رمز البوت بعد")
    rq = urllib.request.Request("https://api.telegram.org/bot%s/%s" % (t, method), data=json.dumps(data).encode(), headers={"Content-Type": "application/json"})
    try: return json.load(urllib.request.urlopen(rq, timeout=15))
    except urllib.error.HTTPError as e:
        try: msg = json.load(e).get("description", "")
        except Exception: msg = ""
        raise ValueError("تليجرام رفض الطلب: " + (msg or str(e.code)))
    except Exception as e: raise ValueError("تعذر الوصول لتليجرام: " + type(e).__name__)
def tg_send(text, chat=None):
    cid = chat or tg_cfg().get("chat_id")
    if not cid: raise ValueError("لم يُحدَّد معرّف المحادثة بعد")
    return _tg_call("sendMessage", {"chat_id": cid, "text": text[:3900], "disable_web_page_preview": True})
def tg_save(b, who):
    c = tg_cfg(); tok = _s(b.get("token"), 120)
    if tok:
        if not re.fullmatch(r"\d{6,12}:[A-Za-z0-9_-]{30,50}", tok): raise ValueError("صيغة رمز البوت غير صحيحة")
        fd = os.open(_pf("tg_token"), os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w") as fh: fh.write(tok)
    for k in ("on", "problems", "digest", "reviews"):
        if k in b: c[k] = bool(b[k])
    if "chat_id" in b: c["chat_id"] = _s(b.get("chat_id"), 40)
    json.dump(c, open(_pf("tg_cfg.json"), "w", encoding="utf-8")); audit(who, "tg_save", "token" if tok else "cfg")
def tg_find_chat(who):
    """after the owner sends any message to the bot, the chat id is read from Telegram itself (never typed)"""
    r = _tg_call("getUpdates", {"limit": 20, "timeout": 0}); best = None
    for u in r.get("result") or []:
        m = u.get("message") or u.get("channel_post") or {}
        ch = m.get("chat") or {}
        if ch.get("id") is not None and ch.get("type") == "private": best = ch
    if not best: raise ValueError("لم أجد رسالة للبوت. افتح البوت في تليجرام واضغط Start ثم اكتب له أي كلمة، ثم أعد المحاولة")
    c = tg_cfg(); c["chat_id"] = str(best["id"]); json.dump(c, open(_pf("tg_cfg.json"), "w", encoding="utf-8")); audit(who, "tg_find_chat")
    return (best.get("first_name") or "") + (" @" + best["username"] if best.get("username") else "")
def tg_test(who):
    tg_send("✅ رقبان: اختبار تقارير تليجرام. إن وصلتك هذه الرسالة فكل شيء يعمل."); audit(who, "tg_test")
def tg_state_view():
    c = tg_cfg(); return {"cfg": c, "token_set": bool(_tg_token()), "chat_set": bool(c.get("chat_id")), "rkey": os.path.exists(_pf("report_key_hash"))}
def tg_scan():
    c = tg_cfg()
    if not (c["on"] and c["chat_id"] and _tg_token()): return
    work = _ctx["work"]; st = _read(_pf("tg_state.json"), {}) or {}; now = time.time()
    au = _read(os.path.join(work, "audit.json"), {}) or {}
    if c["problems"] and au:
        cur = {}
        for i in (au.get("issues") or au.get("top") or []):
            if i.get("sev") in ("high", "med"): cur[(i.get("sev", "") + "|" + i.get("area", "") + "|" + (i.get("msg") or "")[:70] + "|" + str(i.get("ref", "")))] = i
        seen = set(st.get("seen", [])); new = [(k, v) for k, v in cur.items() if k not in seen]
        if new and "seen" in st:
            ic = {"high": "🔴", "med": "🟠"}
            lines = ["⚠️ رقبان — مشاكل جديدة في التدقيق (%d):" % len(new)] + ["%s [%s] %s %s" % (ic[v["sev"]], v.get("area", ""), (v.get("msg") or "")[:150], ("· " + str(v["ref"])) if v.get("ref") else "") for k, v in new[:8]]
            if len(new) > 8: lines.append("… و%d أخرى" % (len(new) - 8))
            tg_send("\n".join(lines))
        st["seen"] = list(cur.keys())[:400]
    if c["digest"]:
        d = time.strftime("%Y-%m-%d", time.gmtime())
        if time.gmtime().tm_hour >= 5 and st.get("digest") != d:     # 08:00 Riyadh
            ct = au.get("counts") or {}
            tg_send("📋 رقبان — ملخص يومي\nالتدقيق: %s · عالية %s · متوسطة %s · منخفضة %s\nأحداث اليمن: %s · الأجهزة المربوطة بالإشعارات: %s" % ("سليم ✅" if au.get("ok") else "فيه مشاكل ⚠️", ct.get("high", 0), ct.get("med", 0), ct.get("low", 0), len((_read(os.path.join(work, "events.json"), {}) or {}).get("items") or []), len(push_subs())))
            st["digest"] = d
    if c["reviews"]:
        rd = os.path.join(os.environ.get("RQ_SRC", "/opt/rqban"), "reports"); done = set(st.get("rev", []))
        try: names = sorted(n for n in os.listdir(rd) if n.startswith("review_") and n.endswith(".json"))
        except Exception: names = []
        for n in names:
            if n in done: continue
            r = _read(os.path.join(rd, n), {}) or {}; fnd = r.get("findings") or []
            if "rev" in st: tg_send("🔎 مراجعة ذكية: %s\nالملاحظات: %d%s" % (r.get("summary", n), len(fnd), "".join("\n• %s — %s" % (x.get("event", ""), (x.get("reason") or "")[:110]) for x in fnd[:5])))
            done.add(n)
        st["rev"] = sorted(done)[-100:]
    json.dump(st, open(_pf("tg_state.json"), "w"))
# --- reports written by Claude (analysis, reviews) reach the owner's Telegram privately: nothing is published anywhere
_rep_rl = []
def tg_report_key_new(who):
    k = secrets.token_urlsafe(32); fd = os.open(_pf("report_key_hash"), os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as fh: fh.write(hashlib.sha256(k.encode()).hexdigest())
    audit(who, "tg_report_key"); return k
def tg_report_in(key, b):
    try: want = open(_pf("report_key_hash"), encoding="utf-8").read().strip()
    except Exception: raise PermissionError("no key")
    if not key or not hmac.compare_digest(hashlib.sha256(key.encode()).hexdigest(), want): raise PermissionError("bad key")
    now = time.time(); _rep_rl[:] = [t for t in _rep_rl if now - t < 3600]
    if len(_rep_rl) >= 40: raise ValueError("كثرة التقارير في الساعة")
    _rep_rl.append(now)
    title = _s(b.get("title"), 120) or "تقرير"; text = _s(b.get("text"), 3400)
    if not text: raise ValueError("نص التقرير فارغ")
    tg_send("📝 " + title + "\n\n" + text)

def _tg_loop():
    time.sleep(40)
    while True:
        try: tg_scan()
        except Exception as e: print("tg scan:", type(e).__name__, str(e)[:100])
        time.sleep(60)

def _push_loop():
    time.sleep(20)
    while True:
        try: push_scan()
        except Exception as e: print("push scan:", type(e).__name__, str(e)[:100])
        time.sleep(8)
def push_state_view():
    st = _read(_pf("push_state.json"), {}) or {}
    kinds = [[k, v] for k, v in _KIND_AR.items() if k != "drone"]
    try: kinds += [[e["key"], e.get("name") or e["key"]] for e in (kinds_load().get("kinds") or []) if e.get("key")]
    except Exception: pass
    return {"cfg": push_cfg(), "key_ok": bool(_wp), "room": _room(), "sent": st.get("sent", 0), "suppressed": st.get("suppressed", 0), "kinds": kinds,
            "devices": [{"id": x["id"], "label": x.get("label"), "added": x.get("added"), "last_ok": x.get("last_ok", "")} for x in push_subs()]}

# ---------------------------------------------------------------- backup (downloadable snapshot)
_BK_SKIP_DIR = {".git", "__pycache__", "node_modules", "show"}
_BK_SKIP_FILE = {"secret", "usage.json", "audit.json", ".env"}
def backup_zip(who):
    """one zip with everything needed to restore the platform: the site's source (code, pages, scripts, server), the dashboard-managed settings,
    kinds and show (videos + music). Never contains the admin secret, usage/audit files or any key."""
    import zipfile, tempfile, subprocess
    src = os.environ.get("RQ_SRC", "/opt/rqban"); now = time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime())
    try: ver = subprocess.run(["git", "-C", src, "rev-parse", "--short", "HEAD"], capture_output=True, text=True, timeout=10).stdout.strip() or "?"
    except Exception: ver = "?"
    fd, tmp = tempfile.mkstemp(prefix="rqbk", suffix=".zip"); os.close(fd)
    n = 0
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("MANIFEST.txt", "RQBAN backup\ncreated: %s\nsite version (git): %s\nreference branch: approved-v1 (النسخة المعتمدة)\nfolders: site/ = source of the site · managed/ = dashboard settings, kinds, show videos\n" % (now, ver))
        if os.path.isdir(src):
            for root, dirs, files in os.walk(src):
                dirs[:] = [d for d in dirs if d not in _BK_SKIP_DIR]
                for f in files:
                    if f in _BK_SKIP_FILE or f.endswith((".tmp", ".cache", ".pyc")): continue
                    fp = os.path.join(root, f)
                    try: z.write(fp, "site/" + os.path.relpath(fp, src)); n += 1
                    except OSError: pass
        ad = adir()
        for f in ("overrides.json", "kinds.json"):
            fp = os.path.join(ad, f)
            if os.path.isfile(fp): z.write(fp, "managed/" + f); n += 1
        sd = os.path.join(ad, "show")
        for root, dirs, files in os.walk(sd):
            for f in files:
                if f.endswith(".tmp") or f.startswith("."): continue
                fp = os.path.join(root, f); z.write(fp, "managed/show/" + os.path.relpath(fp, sd)); n += 1
    audit(who, "backup", "%d files, %d KB" % (n, os.path.getsize(tmp) // 1024))
    return tmp, ver

# ---------------------------------------------------------------- HTTP
class H(BaseHTTPRequestHandler):
    server_version = "rq"; sys_version = ""
    def log_message(self, *a): pass

    def _ip(self): return self.headers.get("CF-Connecting-IP") or self.client_address[0]
    def _send(self, code, obj, cookie=None):
        b = json.dumps(obj, ensure_ascii=False).encode()
        self.send_response(code); self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store"); self.send_header("Content-Length", str(len(b)))
        if cookie: self.send_header("Set-Cookie", cookie)
        self.end_headers(); self.wfile.write(b)

    def _session(self):
        for part in (self.headers.get("Cookie") or "").split(";"):
            k, _, v = part.strip().partition("=")
            if k == "rq_adm": return _unsign(v)
        return None

    def _same_origin(self):
        o = self.headers.get("Origin")
        return (not o or urllib.parse.urlparse(o).netloc == (self.headers.get("X-Forwarded-Host") or self.headers.get("Host")))

    def do_GET(self):
        p = urllib.parse.urlparse(self.path).path
        if p == "/api/admin/config":
            return self._send(200, {"configured": bool(os.environ.get("GOOGLE_CLIENT_ID") and os.environ.get("ADMIN_EMAIL")),
                                    "client_id": os.environ.get("GOOGLE_CLIENT_ID", "")})
        if p == "/api/admin/push/key": return self._send(200, {"key": push_key()})
        if p == "/api/admin/push/status":
            S = push_subs(); c = {}
            for x in S: c[str(x.get("last_st", "none"))] = c.get(str(x.get("last_st", "none")), 0) + 1
            return self._send(200, {"devices": len(S), "last_status": c, "feed_seq": _feed().get("seq", 0)})
        if p == "/api/admin/push/feed": return self._send(200, push_feed_public())
        s = self._session()
        if not s: return self._send(401, {"error": "login"})
        if p == "/api/admin/state": return self._send(200, dict(build_state(), me=s["email"]))
        if p == "/api/admin/me": return self._send(200, {"me": s["email"]})
        if p == "/api/admin/backup":
            if not self._same_origin(): return self._send(403, {"error": "origin"})
            try: tmp, ver = backup_zip(s["email"])
            except Exception as e: return self._send(500, {"error": "backup failed: " + str(e)[:120]})
            try:
                size = os.path.getsize(tmp)
                self.send_response(200); self.send_header("Content-Type", "application/zip"); self.send_header("Cache-Control", "no-store")
                self.send_header("Content-Disposition", 'attachment; filename="rqban-backup-%s-%s.zip"' % (time.strftime("%Y%m%d-%H%M", time.gmtime()), ver))
                self.send_header("Content-Length", str(size)); self.end_headers()
                with open(tmp, "rb") as fh: shutil.copyfileobj(fh, self.wfile)
            finally:
                try: os.remove(tmp)
                except OSError: pass
            return
        self._send(404, {"error": "nf"})

    def do_POST(self):
        p = urllib.parse.urlparse(self.path).path
        if p == "/api/admin/hit":   # public, anonymous visit counter (no cookie, no auth): never fails loudly
            try:
                n = int(self.headers.get("Content-Length") or 0)
                if 0 < n <= 600: record_hit(self, json.loads(self.rfile.read(n)))
            except Exception: pass
            self.send_response(204); self.end_headers(); return
        if self.headers.get("X-RQ-Admin") != "1" or not self._same_origin(): return self._send(403, {"error": "csrf"})
        if p == "/api/admin/upload":
            s0 = self._session()
            if not s0: return self._send(401, {"error": "login"})
            q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            try: return self._send(200, {"ok": True, "file": show_upload(self, s0["email"], (q.get("kind") or ["video"])[0], (q.get("name") or [""])[0])})
            except ValueError as e: return self._send(400, {"error": str(e)})
            except Exception as e: return self._send(500, {"error": "خطأ داخلي: " + type(e).__name__})
        try:
            n = int(self.headers.get("Content-Length") or 0)
            if n > 400_000: return self._send(413, {"error": "big"})
            body = json.loads(self.rfile.read(n) or b"{}")
        except Exception: return self._send(400, {"error": "json"})
        if p == "/api/admin/report":
            try: tg_report_in(self.headers.get("X-RQ-Report-Key", ""), body); return self._send(200, {"ok": True})
            except PermissionError: return self._send(403, {"error": "forbidden"})
            except ValueError as e: return self._send(400, {"error": str(e)})
        if p == "/api/admin/gate/login":
            try: return self._send(200, {"ok": True, "tok": gate_login(body.get("pin"), self._ip()), "ttl": _GATE_TTL})
            except ValueError as e: return self._send(403, {"error": str(e)})
        if p == "/api/admin/gate/check": return self._send(200, {"ok": gate_check(body.get("tok"))})
        if p == "/api/admin/push/selftest":
            try: return self._send(200, {"ok": True, "st": push_selftest(body, self._ip())})
            except ValueError as e: return self._send(400, {"error": str(e)})
            except Exception as e: return self._send(500, {"error": "خطأ داخلي: " + type(e).__name__})
        if p == "/api/admin/push/subscribe":
            try: return self._send(200, {"ok": True, "st": push_subscribe(body, self._ip())})
            except ValueError as e: return self._send(400, {"error": str(e)})
            except Exception as e: return self._send(500, {"error": "خطأ داخلي: " + type(e).__name__})
        if p == "/api/admin/login":
            ip = self._ip(); now = time.time(); f = [t for t in _fails.get(ip, []) if now - t < 900]
            if len(f) >= 8: return self._send(429, {"error": "كثرة محاولات. حاول لاحقاً"})
            try: email = verify_google(body.get("credential"))
            except PermissionError as e:
                f.append(now); _fails[ip] = f; audit("-", "login_denied", ip + " " + str(e))
                return self._send(403, {"error": "هذا الحساب غير مصرّح له" if str(e) == "denied" else "الدخول غير مُعدّ بعد"})
            except Exception as e:
                return self._send(502, {"error": "تعذّر التحقق من جوجل"})
            sid = secrets.token_hex(8)
            tok = _sign({"email": email, "exp": int(now + SESSION_TTL), "sid": sid})
            audit(email, "login", self._ip())
            return self._send(200, {"ok": True}, "rq_adm=%s; Path=/api/admin; Max-Age=%d; HttpOnly; Secure; SameSite=Strict" % (tok, SESSION_TTL))
        s = self._session()
        if not s: return self._send(401, {"error": "login"})
        who = s["email"]
        try:
            if p == "/api/admin/logout":
                _revoked.add(s["sid"]); audit(who, "logout")
                return self._send(200, {"ok": True}, "rq_adm=; Path=/api/admin; Max-Age=0; HttpOnly; Secure; SameSite=Strict")
            if p == "/api/admin/save":
                merge_save(body, who); return self._send(200, {"ok": True})
            if p == "/api/admin/kinds": kinds_save(body, who); return self._send(200, {"ok": True})
            if p == "/api/admin/show": show_save(body, who); return self._send(200, {"ok": True})
            if p == "/api/admin/action": return self._send(200, _action(body, who))
        except ValueError as e: return self._send(400, {"error": str(e)})
        except Exception as e: return self._send(500, {"error": "خطأ داخلي: " + type(e).__name__})
        self._send(404, {"error": "nf"})

def _action(b, who):
    a, arg = _s(b.get("action"), 30), _s(b.get("arg"), 80)
    c = _ctx
    if a == "restart": audit(who, "restart"); threading.Timer(1.0, c["restart"]).start(); return {"ok": True, "msg": "سيعاد تشغيل الخدمة خلال ثوانٍ"}
    if a == "pull": audit(who, "pull"); return {"ok": True, "msg": c["pull"]()}
    if a == "runnow":
        if arg not in c["scripts"]() and arg not in _country_scripts(): raise ValueError("سكربت غير معروف")
        c["runnow"](arg); audit(who, "runnow", arg); return {"ok": True, "msg": "تم طلب التشغيل الآن: " + arg}
    if a == "clear":
        if arg not in c["feeds"]() and arg not in ("news", "breaking", "events") and arg not in _country_keys(): raise ValueError("مصدر غير معروف")
        c["clear"](arg); audit(who, "clear", arg); return {"ok": True, "msg": "تم تفريغ " + arg}
    if a == "reset":
        save_overrides({}, who); audit(who, "reset_overrides"); return {"ok": True, "msg": "أُعيدت كل الإعدادات للأصل"}
    if a == "restore":
        if not re.match(r"^\d{8}-\d{9}\.json$", arg): raise ValueError("نسخة غير صالحة")
        p = os.path.join(adir(), "history", arg)
        if not os.path.isfile(p): raise ValueError("النسخة غير موجودة")
        save_overrides(_read(p, {}), who); audit(who, "restore", arg); return {"ok": True, "msg": "تمت الاستعادة"}
    if a == "tg_save": tg_save(b, who); return {"ok": True, "msg": "حُفظت إعدادات تليجرام"}
    if a == "tg_find_chat": return {"ok": True, "msg": "ربطتُ المحادثة مع: " + tg_find_chat(who)}
    if a == "tg_report_key": return {"ok": True, "key": tg_report_key_new(who), "msg": "تم توليد مفتاح جديد (الأقدم أُبطل)"}
    if a == "tg_test": tg_test(who); return {"ok": True, "msg": "أُرسلت رسالة تجريبية إلى تليجرام"}
    if a == "push_pair": return {"ok": True, "code": push_pair_new(who), "ttl": 600}
    if a == "push_test": n = push_test(who); return {"ok": True, "msg": "أُرسل الإشعار التجريبي إلى %d جهاز" % n}
    if a == "push_remove": push_remove(arg, who); return {"ok": True, "msg": "أُزيل الجهاز"}
    if a == "push_cfg": push_cfg_save(b.get("cfg") or {}, who); return {"ok": True, "msg": "حُفظت إعدادات الإشعارات"}
    raise ValueError("إجراء غير معروف")

def start(ctx):
    """ctx: work, started, feeds(), scripts(), base_control(), apply(), write_status(), version(), logs(), restart(), pull(), runnow(s), clear(f)"""
    _ctx.update(ctx); adir(); _secret()
    srv = ThreadingHTTPServer(("127.0.0.1", PORT), H); srv.daemon_threads = True
    threading.Thread(target=srv.serve_forever, daemon=True, name="admin").start()
    threading.Thread(target=_stats_loop, daemon=True, name="stats").start()
    threading.Thread(target=_push_loop, daemon=True, name="push").start()
    threading.Thread(target=_tg_loop, daemon=True, name="tg").start()
    return srv
