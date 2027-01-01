"""RQBAN health watchdog: checks every 60 s that the platform is alive and sends a Telegram alert when something breaks.
No AI, no paid calls. Needs TG_BOT_TOKEN and TG_CHAT_ID in the server's environment (/etc/rqban.env); without them it only logs.
An alert is sent after two consecutive failed checks of the same thing, once, and a recovery message when it is healthy again.
A dead runner process cannot report itself: pair this with one external uptime ping on https://rqban.app/status.json."""
import os, time, json, threading, urllib.request, urllib.parse

INTERVAL = int(os.environ.get("RQ_WATCHDOG_EVERY", "60"))
CONFIRM = 2            # consecutive failures before alerting
PUBLIC_URL = os.environ.get("RQ_PUBLIC_URL", "https://rqban.app/status.json")
# feed -> max minutes since the fetcher last finished without error (a quiet source is fine: this is about the fetcher, not the news)
YEMEN_MAX = {"breaking": 10, "events": 20, "civil": 90}
COUNTRY_MAX = {"breaking": 10, "events": 20}
MIN_PAGE_BYTES = 5000
HEAL_KINDS = ("lane:", "feed:", "audit:")   # a restart fixes dead threads / stuck fetchers; it cannot fix a missing page, bad data or a down public site
GATE_GRACE = 130 * 60   # longest a deploy check may hold off an automatic restart (gate.CHECK_MAX + margin)
POSTPONE_MAX = 20 * 60  # owner, 16 Dec: fresh data comes before a deploy — a fault older than this is healed even during a deploy check
HEAL_MAX = 3           # automatic restarts allowed per HEAL_WINDOW (stops a restart loop)
HEAL_WINDOW = 3600
ESCALATE = 600         # seconds: re-alert every 10 min while a fault persists
AUDIT_MAX = 10         # minutes: the map audit runs every minute
ROOM_AUDIT_MAX = 10    # minutes: the rooms audit every 2 minutes


def tg_send(text):
    tok, chat = os.environ.get("TG_BOT_TOKEN", ""), os.environ.get("TG_CHAT_ID", "")
    if not tok or not chat: return False
    try:
        body = urllib.parse.urlencode({"chat_id": chat, "text": text[:4000]}).encode()
        urllib.request.urlopen(urllib.request.Request("https://api.telegram.org/bot%s/sendMessage" % tok, data=body), timeout=12).read()
        return True
    except Exception as e:
        print("watchdog: telegram send failed:", type(e).__name__, flush=True)   # never print the URL (it holds the token)
        return False


class Watchdog:
    def __init__(self, ctx, send=tg_send, now=time.time, fetch=None):
        self.ctx, self.now = ctx, now
        self._raw = send
        self.fetch = fetch or self._fetch
        self.fails, self.alerted, self.last_esc = {}, {}, {}
        self.to_noted = set()

    LOG_KEEP = 7 * 86400; LOG_MAX = 300
    def _log_file(self):
        w = self.ctx.get("work")
        return os.path.join(w, "watchdog_log.json") if w else None
    def send(self, text):
        """Every alert goes to Telegram AND to a log on the server (owner, 23 Dec): the hourly checker reads the log and fixes
        the cause, so a fault never waits for someone to watch Telegram. The text only: no token, no chat id."""
        f = self._log_file()
        if f:
            try:
                try: L = json.load(open(f, encoding="utf-8"))
                except Exception: L = []
                t = self.now(); L = [x for x in L if t - x.get("at", 0) < self.LOG_KEEP][-(self.LOG_MAX - 1):]
                L.append({"at": int(t), "text": str(text)[:1500]})
                json.dump(L, open(f + ".tmp", "w", encoding="utf-8"), ensure_ascii=False); os.replace(f + ".tmp", f)
            except Exception as e: print("watchdog: log failed:", type(e).__name__, flush=True)
        return self._raw(text)

    def _heal_file(self):
        w = self.ctx.get("work")
        return os.path.join(w, "watchdog_heal.json") if w else None

    def heal(self, k, d, age=0):
        """Automatic restart for a dead lane / stuck fetcher. -> True if a restart was triggered. Limited to HEAL_MAX per hour (persisted across restarts)."""
        rs = self.ctx.get("restart"); f = self._heal_file()
        if not rs or k.split(":")[0] + ":" not in HEAL_KINDS: return False
        t = self.now()
        # a script that keeps hitting its time limit is healed by the runner itself (its limit grows with each timeout, up to 3x,
        # and is kept across restarts): restarting the whole platform cannot make it faster and only interrupts everything else
        if "انتهت مهلة التشغيل" in d and not k.startswith("lane:"):
            # said once per fault: repeating it every 10 minutes read as if the healing itself were broken (owner, 24 Dec)
            if k in self.to_noted: return True
            self.to_noted.add(k)
            self.send("🔧 علاج تلقائي\n%s\nالمهلة تُرفع تلقائياً مع كل تجاوز (حتى 3 أضعاف) دون إعادة تشغيل المنصة. سيصلك «✅ عاد للعمل» عند التعافي." % d)
            return True
        # a dead fetch lane is restarted in place (no process restart: nothing else stops, a running deploy check survives)
        rv = self.ctx.get("revive")
        if k.startswith("lane:") and rv:
            try: ok = rv(k[5:])
            except Exception as e: ok = False; print("watchdog: revive failed:", type(e).__name__, flush=True)
            if ok:
                self.send("🔧 علاج تلقائي\n%s\nأعدتُ تشغيل المسار وحده دون إيقاف المنصة." % d)
                return True
        # the deploy gate checks a new version in the background (it can take long on a small server and slows the fetchers):
        # a restart would kill that check and it would start over forever, so no new version could ever be deployed
        try:
            ck = (json.load(open(os.path.join(self.ctx.get("work") or "", ".gate.json"))) or {}).get("checking") or {}
            if ck.get("at") and t - ck["at"] < GATE_GRACE and age < POSTPONE_MAX: print("watchdog: deploy check running, restart postponed", flush=True); return False
        except Exception: pass
        try: log = [x for x in json.load(open(f)) if t - x < HEAL_WINDOW] if f else []
        except Exception: log = []
        if len(log) >= HEAL_MAX:
            self.send("🛑 تعذّر العلاج التلقائي\n%s\nأعدتُ التشغيل %d مرات خلال الساعة الماضية ولم يُحل العطل — يلزم تدخّل." % (d, len(log)))
            return False
        log.append(t)
        try:
            if f: json.dump(log, open(f, "w"))
        except Exception: pass
        self.send("🔧 علاج تلقائي\n%s\nأعدتُ تشغيل المنصة الآن (المحاولة %d من %d هذه الساعة). إن عاد العطل سيصلك تنبيه جديد." % (d, len(log), HEAL_MAX))
        try: rs()
        except Exception as e: print("watchdog: restart failed:", type(e).__name__, flush=True)
        return True

    def _fetch(self, url):
        r = urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "rqban-watchdog"}), timeout=10)
        return r.status, r.read()

    def cause(self, *keys):
        """the last recorded reason a script failed (runner's LAST_ERR), as a sentence to append to an alert; says so when nothing was recorded"""
        try: le = (self.ctx.get("last_err") or (lambda: {}))()
        except Exception: le = {}
        for k in keys:
            if k in le:
                ts, why = le[k]; return "\nالسبب: %s (قبل %d دقيقة)" % (why, max(0, (self.now() - ts) / 60))
        return "\nالسبب: لا خطأ مسجّل في آخر تشغيل — الدورة لم تُشغَّل بعد أو متأخرة (ضغط على السيرفر أو انتظار دورها)"

    def problems(self):
        """-> {key: description} of everything that is wrong right now"""
        c, out, t = self.ctx, {}, self.now()
        alive = {th.name for th in threading.enumerate()}
        for lane in c["lanes"]():
            if lane not in alive: out["lane:" + lane] = "مسار الجلب «%s» توقف" % lane + "\nالسبب: خيط المسار انتهى بخطأ غير ملتقط في البرنامج (لا مهلة ولا فشل سكربت)؛ يُعاد تشغيله وحده تلقائياً"
        ok = c["last_ok"]()
        started = c["started"]
        grace = 15 * 60   # right after a restart the first runs have not finished yet
        for feed, mx in YEMEN_MAX.items():
            if not c["feed_on"](feed): continue
            ts = ok.get(feed)
            age = (t - ts) / 60 if ts else (t - started) / 60
            if age > mx and (ts or t - started > grace): out["feed:" + feed] = "مصدر اليمن «%s» لم يكتمل جلبه بنجاح منذ %d دقيقة" % (feed, age) + self.cause(feed, feed + ".py", "fetch_" + feed + ".py")
        for slug in c["countries"]():
            if not c["country_on"](slug): continue
            for feed, mx in COUNTRY_MAX.items():
                if not c["country_feed_on"](slug, feed): continue
                ts = ok.get(slug + "/" + feed)
                age = (t - ts) / 60 if ts else (t - started) / 60
                if age > mx and (ts or t - started > grace): out["feed:%s/%s" % (slug, feed)] = "مصدر %s «%s» لم يكتمل جلبه بنجاح منذ %d دقيقة" % (slug, feed, age) + self.cause(slug + "/" + feed, slug + "/fetch_" + feed + ".py")
        if c.get("work") and t - started > grace:   # the map audit itself must keep running (a silent audit = no accuracy guard)
            for slug, rel in [("yemen", "audit.json")] + [(sl, os.path.join(sl, "audit.json")) for sl in c["countries"]() if c["country_on"](sl)]:
                try:
                    up = json.load(open(os.path.join(c["work"], rel), encoding="utf-8")).get("updated", "")
                    age = (t - (time.mktime(time.strptime(up, "%Y-%m-%dT%H:%M:%SZ")) - time.timezone)) / 60
                except Exception: age = None
                # 1 Jan 2027: Lebanon audits every 10 min (its lane), so a fixed 10-min limit flagged it — and restarted the whole platform — several times a day.
                # A room's limit is two of its own audit intervals plus 2 min, never below the default
                try: every = float((c.get("audit_every") or (lambda s: 0))(slug) or 0)
                except Exception: every = 0
                mx = AUDIT_MAX if slug == "yemen" else max(ROOM_AUDIT_MAX, 2 * every / 60 + 2)
                if age is None or age > mx: out["audit:" + slug] = "مدقق خريطة %s متوقف%s" % (slug, "" if age is None else " منذ %d دقيقة" % age) + self.cause("audit_map.py" if slug == "yemen" else slug + "/audit_map.py")
        if c.get("work") and t - started > grace and os.environ.get("ANTHROPIC_API_KEY"):   # the second reader (Claude Haiku) must keep reading
            ERR = {"auth": "مفتاح Anthropic غير صالح أو انتهت صلاحيته", "credit": "نفد رصيد Anthropic (اشحن من console.anthropic.com)",
                   "permission": "مفتاح Anthropic لا يملك الصلاحية", "sdk": "مكتبة Anthropic غير مثبتة على السيرفر"}
            for slug, rel in [("yemen", "review.json")] + [(sl, os.path.join(sl, "review.json")) for sl in c["countries"]() if c["country_on"](sl)]:
                try:
                    rj = json.load(open(os.path.join(c["work"], rel), encoding="utf-8"))
                    age = (t - (time.mktime(time.strptime(rj.get("updated", ""), "%Y-%m-%dT%H:%M:%SZ")) - time.timezone)) / 60
                except Exception: rj, age = {}, None
                if rj.get("err") in ERR: out["review:" + slug] = "القارئ الثاني (%s) متوقف: %s" % (slug, ERR[rj["err"]])
                elif age is None or age > 15: out["review:" + slug] = "القارئ الثاني (%s) لا يعمل%s" % (slug, "" if age is None else " منذ %d دقيقة" % age) + self.cause("review_events.py" if slug == "yemen" else slug + "/review_events.py")
        for rel in c["pages"]():
            p = os.path.join(c["www"], rel)
            if not os.path.isfile(p) or os.path.getsize(p) < MIN_PAGE_BYTES: out["page:" + rel] = "الصفحة %s مفقودة أو فارغة" % rel
        for rel in c["data"]():
            try: json.load(open(os.path.join(c["www"], rel), encoding="utf-8"))
            except Exception: out["data:" + rel] = "ملف البيانات %s مفقود أو تالف" % rel
        try:
            st, body = self.fetch(PUBLIC_URL)
            j = json.loads(body)
            upd = time.mktime(time.strptime(j.get("updated", ""), "%Y-%m-%dT%H:%M:%SZ")) - time.timezone
            if st != 200 or t - upd > 20 * 60: out["public"] = "الموقع العام لا يعيد حالة حديثة (آخر تحديث منذ %d دقيقة)" % ((t - upd) / 60)
        except Exception as e:
            out["public"] = "تعذّر الوصول إلى الموقع العام (%s)" % type(e).__name__
        return out

    def step(self):
        cur = self.problems()
        for k, d in cur.items():
            self.fails[k] = self.fails.get(k, 0) + 1
            if self.fails[k] >= CONFIRM and k not in self.alerted:
                self.alerted[k] = self.now()
                self.send("⚠️ تنبيه رقبان\n" + d)
                self.last_esc[k] = self.now()
                if self.heal(k, d): return
            elif k in self.alerted and self.now() - self.last_esc.get(k, self.alerted[k]) >= ESCALATE:
                self.last_esc[k] = self.now()
                self.send("🚨 العطل مستمر منذ %d دقيقة\n%s" % ((self.now() - self.alerted[k]) / 60, d))
                if self.heal(k, d, self.now() - self.alerted[k]): return   # a postponed/failed heal is retried, never forgotten
        for k in list(self.fails):
            if k not in cur:
                self.fails.pop(k)
                self.last_esc.pop(k, None); self.to_noted.discard(k)
                if k in self.alerted:
                    since = int((self.now() - self.alerted.pop(k)) / 60)
                    self.send("✅ عاد للعمل (%s)\nدام العطل نحو %d دقيقة" % (k, since))

    def run(self):
        if not (os.environ.get("TG_BOT_TOKEN") and os.environ.get("TG_CHAT_ID")):
            print("watchdog: TG_BOT_TOKEN/TG_CHAT_ID not set, alerts are only logged", flush=True)
            self._raw = lambda text: print("watchdog ALERT:", text.replace("\n", " | "), flush=True)
        while True:
            try: self.step()
            except Exception as e: print("watchdog error:", type(e).__name__, e, flush=True)
            time.sleep(INTERVAL)


def start(ctx):
    w = Watchdog(ctx)
    threading.Thread(target=w.run, daemon=True, name="watchdog").start()
    return w
