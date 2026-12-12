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
import os, re, json, time, hmac, hashlib, base64, secrets, threading, urllib.request, urllib.parse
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

def validate(body):
    """Return a clean overrides dict from untrusted input, or raise ValueError(message in Arabic)."""
    if not isinstance(body, dict): raise ValueError("بيانات غير صالحة")
    ov = {}
    known = _ctx["feeds"]()
    if "feeds" in body:
        f = body["feeds"]
        if not isinstance(f, dict): raise ValueError("feeds")
        ov["feeds"] = {k: bool(v) for k, v in f.items() if k in known}
    if "intervals" in body:
        iv = {}
        for k, v in (body["intervals"] or {}).items():
            if k in _ctx["scripts"]() and SCRIPT_RE.match(k):
                n = int(v)
                if not 10 <= n <= 86400: raise ValueError("الفاصل الزمني بين 10 ثوانٍ و24 ساعة")
                iv[k] = n
        ov["intervals"] = iv
    if "paused" in body: ov["paused"] = bool(body["paused"])
    if "channels" in body:
        seen, out = set(), []
        for e in (body["channels"] or [])[:60]:
            ch = _s(e.get("ch"), 64).lstrip("@")
            if not CH_RE.match(ch): raise ValueError("معرّف قناة غير صالح: " + ch)
            if ch.lower() in seen: continue
            seen.add(ch.lower()); nm = _s(e.get("name"), 40)
            if not nm: raise ValueError("اسم المصدر مطلوب للقناة " + ch)
            tier = int(e.get("tier", 2)); tier = tier if tier in (1, 2, 3) else 2
            out.append({"ch": ch, "name": nm, "tier": tier, "breaking_only": bool(e.get("breaking_only")), "enabled": bool(e.get("enabled", True))})
        ov["channels"] = out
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
    return {"pin_on": s.get("pin_on", True), "pin_hash": s.get("pin_hash") or "",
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
    out["reviews"] = reps
    return out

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
        "extra": _extra_state(ctx["work"]),
    }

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
        s = self._session()
        if not s: return self._send(401, {"error": "login"})
        if p == "/api/admin/state": return self._send(200, dict(build_state(), me=s["email"]))
        if p == "/api/admin/me": return self._send(200, {"me": s["email"]})
        self._send(404, {"error": "nf"})

    def do_POST(self):
        p = urllib.parse.urlparse(self.path).path
        if self.headers.get("X-RQ-Admin") != "1" or not self._same_origin(): return self._send(403, {"error": "csrf"})
        try:
            n = int(self.headers.get("Content-Length") or 0)
            if n > 200_000: return self._send(413, {"error": "big"})
            body = json.loads(self.rfile.read(n) or b"{}")
        except Exception: return self._send(400, {"error": "json"})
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
        if arg not in c["scripts"](): raise ValueError("سكربت غير معروف")
        c["runnow"](arg); audit(who, "runnow", arg); return {"ok": True, "msg": "تم طلب التشغيل الآن: " + arg}
    if a == "clear":
        if arg not in c["feeds"]() and arg not in ("news", "breaking", "events"): raise ValueError("مصدر غير معروف")
        c["clear"](arg); audit(who, "clear", arg); return {"ok": True, "msg": "تم تفريغ " + arg}
    if a == "reset":
        save_overrides({}, who); audit(who, "reset_overrides"); return {"ok": True, "msg": "أُعيدت كل الإعدادات للأصل"}
    if a == "restore":
        if not re.match(r"^\d{8}-\d{9}\.json$", arg): raise ValueError("نسخة غير صالحة")
        p = os.path.join(adir(), "history", arg)
        if not os.path.isfile(p): raise ValueError("النسخة غير موجودة")
        save_overrides(_read(p, {}), who); audit(who, "restore", arg); return {"ok": True, "msg": "تمت الاستعادة"}
    raise ValueError("إجراء غير معروف")

def start(ctx):
    """ctx: work, started, feeds(), scripts(), base_control(), apply(), write_status(), version(), logs(), restart(), pull(), runnow(s), clear(f)"""
    _ctx.update(ctx); adir(); _secret()
    srv = ThreadingHTTPServer(("127.0.0.1", PORT), H); srv.daemon_threads = True
    threading.Thread(target=srv.serve_forever, daemon=True, name="admin").start()
    return srv
