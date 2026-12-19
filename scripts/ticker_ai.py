"""AI reader of the news ticker (owner, 15 Dec 2026): reads ONLY the posts the rules are not sure about, before they are shown.

Fast path never waits: a field incident (the map's own rules) is published at once and never sent to the model.
Every other post the rules let through is read by Claude Haiku in parallel, with a hard deadline (DEADLINE s) per cycle:
  news      -> shown (and the model may mark it urgent when it is a field incident happening now)
  otherwise -> withheld like the rules' own decisions (opinion / analysis / teaser / feature / talkshow / promo), reported
If the key, the SDK or the network is missing, or the deadline passes, the post is shown by the rules' verdict (the model
reads it on a later cycle and can still withdraw it). Verdicts are cached by text in ticker_ai.json (work dir, private).
RQ_TICKER_AI=0 turns it off."""
import hashlib, json, os, re, time
from concurrent.futures import ThreadPoolExecutor, wait
from datetime import datetime, timezone, timedelta

MODEL = "claude-haiku-5-5"
CACHE_F = "ticker_ai.json"
DOWN_F = "ticker_ai.down"      # the model failed on every post of a cycle: skip it for BACKOFF s (no 9 s stall per cycle)
BACKOFF = 60
DEADLINE = float(os.environ.get("RQ_TICKER_AI_DEADLINE", "9"))
PER_RUN = 16
KEEP_H = 30
PV = "3"   # 3: owner 15 Dec — a statement is news only if it carries a fact (incident / decision / action / count); stances, opinions, threats, assessments and other rooms' actors are withheld
COUNTRY_AR = {"yemen": "اليمن", "lebanon": "لبنان", "iran": "إيران", "sudan": "السودان", "palestine": "فلسطين المحتلة", "iraq": "العراق"}
CLASSES = ["news", "opinion", "analysis", "teaser", "feature", "talkshow", "promo", "stance", "other_room"]
LABEL_AR = {"opinion": "رأي", "analysis": "تحليل", "teaser": "تشويقي", "feature": "تقرير منوّع", "talkshow": "برنامج حواري", "promo": "ترويج", "stance": "موقف أو تصريح بلا واقعة", "other_room": "يخص غرفة أخرى"}
# reports attributed to a reporter / news agency / official body are news by construction: not worth a model call
# so are attributed statements ('مصادر دبلوماسية ل"الجديد": …', 'X: …'): a statement is news by the owner's policy
REPORTED = re.compile(r"^\s*[\"«“]?\s*(?:مراسل|مراسلة|موفد|موفدة|مندوب|الوكالة|وكالة|التحكم المروري|الدفاع المدني|قوى الأمن|المديرية|الجيش|القوات المسلحة|القوات الحكومية|التحالف|السلطة المحلية|وزارة)")

def key(h): return hashlib.sha1((PV + "|" + re.sub(r"\s+", " ", h or "").strip()).encode()).hexdigest()[:14]
def on(): return os.environ.get("RQ_TICKER_AI", "1") != "0" and bool(os.environ.get("ANTHROPIC_API_KEY", "").strip())

def needs(h, urgent_by_rules):
    """True when the model should read this post before it is shown"""
    return not urgent_by_rules and not REPORTED.search(h or "")

def schema():
    return {"type": "object", "additionalProperties": False, "required": ["type", "urgent", "why"],
            "properties": {"type": {"type": "string", "enum": CLASSES}, "urgent": {"type": "boolean"}, "why": {"type": "string"}}}

SUDAN_NOTE = "\n  (غرفة السودان: الجيش السوداني يمثل الحكومة الشرعية، والدعم السريع ميليشيا. خبر المعارك والقصف والمسيرات والسيطرة والنزوح داخل السودان news. بيان أي طرف news فقط إذا نقل واقعة أو رقماً، وإلا stance. شؤون جنوب السودان ليست من هذه الغرفة.)"
IRAQ_NOTE = "\n  (غرفة العراق: رصد محايد، الوصف لا التوصيف. الضربات والقصف والمسيرات والعبوات وهجمات داعش والعمليات الأمنية والاحتجاجات داخل العراق وإقليم كردستان news. بيان أي طرف (الحكومة، الحشد، الفصائل، تركيا، أمريكا) news فقط إذا نقل واقعة أو قراراً أو رقماً، وإلا stance. ما يجري داخل إيران أو لبنان أو اليمن أو غزة ليس من هذه الغرفة.)"
PAL_NOTE = "\n  (غرفة فلسطين المحتلة: غزة والضفة والداخل المحتل. الغارات والقصف والاقتحامات والاعتقالات واعتداءات المستوطنين والهدم وإطلاق الصواريخ والمساعدات والمعابر news. التصريحات السياسية للمسؤولين الإسرائيليين news فقط إذا نقلت قراراً أو واقعة، وإلا stance. ما يجري في لبنان أو اليمن أو إيران ليس من هذه الغرفة.)"
IRAN_NOTE = "\n  (غرفة إيران: رصد محايد، الوصف لا التوصيف. بيان أي طرف (الحرس الثوري، السلطات الإيرانية، إسرائيل، أمريكا) هو news فقط إذا نقل واقعة أو قراراً أو رقماً، وإلا stance. الاحتجاجات والأمن الداخلي والانقطاعات داخل إيران news.)"
def prompt(country, h, src):
    return f"""أنت محرر شريط الأخبار العاجلة في منصة رصد أحداث {COUNTRY_AR.get(country, country)}. الشريط للأخبار فقط.
منشور من قناة «{src}»:
«{h}»

- type:
  news: خبر يبلغ عن واقعة حدثت فعلاً في هذه الغرفة، أو قرار أو إجراء رسمي أو حصيلة أو بيان عسكري/أمني/حكومي يحمل معلومة (اشتباك، غارة، توقيف، قرار، أعداد ضحايا، وضع إنساني).
  stance: تصريح أو كلام منسوب لشخص أو جهة يعبّر عن موقف أو رأي أو تقييم أو تهديد أو تعليق سياسي أو وعد أو إدانة أو دعوة دون أن ينقل واقعة جديدة محددة («فلان: نحن مستعدون..»، «قيادي: العدو لن ينتصر»). كلام الأطراف الأخرى عن أحداث الغرفة يدخل هنا ما لم يحمل واقعة.
  other_room: المنشور يخص بلداً أو ساحة غير هذه الغرفة (متحدث أو موضوع من لبنان/حزب الله/إيران/العراق/غزة… وليس حدثاً ميدانياً في هذه الغرفة) حتى لو ذكر الغرفة عرَضاً.
  opinion: مقال رأي أو عنوان يعبّر عن موقف القناة أو كاتب.
  analysis: عنوان تحليلي/قراءة في المشهد لا يبلغ عن واقعة جديدة محددة.
  teaser: عنوان تشويقي يحيل لمقال أو فيديو (سؤال، «إليكم»، «هذا ما كشفه»، نقاط معلقة).
  feature: تقرير منوّعات أو قصة إنسانية أو قائمة أرقام.
  talkshow: كلام ضيف في برنامج حواري تلفزيوني.
  promo: ترويج لنشرة أو برنامج أو بث.
  عند الشك بين news وغيره اختر news (لا نحجب خبراً صحيحاً).{IRAN_NOTE if country == "iran" else SUDAN_NOTE if country == "sudan" else PAL_NOTE if country == "palestine" else IRAQ_NOTE if country == "iraq" else ""}
  احكم على شكل المنشور فقط لا على موقفه: الألفاظ السياسية (مثل «ميليشيا») والانحياز ليست سبباً لاعتباره رأياً.
  تصريح رسمي أو معلومة منسوبة لمصدر يحمل واقعة أو قرارا أو رقماً = news. التصريح الذي هو موقف فقط = stance.
- urgent: true فقط إذا كان حدثاً ميدانياً يقع الآن (غارة، قصف، اشتباك، صاروخ/مسيّرة، تفجير، توغل، دوي انفجارات). التصريحات والتحليلات والملفات القضائية والحصائل ليست عاجلة.
- why: سبب قصير بالعربية (أقل من 12 كلمة)."""

_CLIENT = None
def client():
    global _CLIENT
    if _CLIENT is None:
        from review_core import ensure_sdk
        ensure_sdk()
        import anthropic
        _CLIENT = anthropic.Anthropic(max_retries=0, timeout=DEADLINE)
    return _CLIENT

def ask(country, h, src):
    r = client().messages.create(model=MODEL, max_tokens=300,
        output_config={"effort": "low", "format": {"type": "json_schema", "schema": schema()}},
        messages=[{"role": "user", "content": prompt(country, h, src)}])
    if r.stop_reason == "refusal": return None
    txt = "".join(b.text for b in r.content if getattr(b, "type", "") == "text")
    d = json.loads(txt)
    if d.get("type") not in CLASSES: return None
    return {"c": d["type"], "u": bool(d.get("urgent")), "why": str(d.get("why", ""))[:120]}

def load(path=CACHE_F):
    try: return json.load(open(path, encoding="utf-8"))
    except Exception: return {}

def save(C, path=CACHE_F):
    cut = (datetime.now(timezone.utc) - timedelta(hours=KEEP_H)).strftime("%Y-%m-%dT%H:%M:%SZ")
    C = {k: v for k, v in C.items() if v.get("at", "") >= cut}
    try:
        json.dump(C, open(path + ".tmp", "w", encoding="utf-8"), ensure_ascii=False); os.replace(path + ".tmp", path)
    except OSError: pass

def judge(country, posts, C, asker=None):
    """posts: [(h, src)] the rules let through and could not settle. Reads the unread ones (newest first, at most PER_RUN)
    in parallel within DEADLINE seconds; fills C[key(h)]. Returns the number read. Never raises."""
    asker = asker or ask
    if asker is ask and not on(): return 0
    todo, seen = [], set()
    for h, src in posts:
        k = key(h)
        if k in C or k in seen: continue
        seen.add(k); todo.append((k, h, src))
        if len(todo) >= PER_RUN: break
    if not todo: return 0
    if os.path.isfile(DOWN_F) and time.time() - os.path.getmtime(DOWN_F) < BACKOFF: return 0   # the model failed lately: the ticker does not wait on it
    if asker is ask:
        try: client()
        except Exception as e:
            print("ticker AI unavailable:", type(e).__name__)
            try: open(DOWN_F, "w").close()
            except OSError: pass
            return 0
    ex = ThreadPoolExecutor(max_workers=8)
    futs = {ex.submit(asker, country, h, src): (k, h) for k, h, src in todo}
    done, _ = wait(futs, timeout=DEADLINE)
    ex.shutdown(wait=False, cancel_futures=True)
    n = 0; errs = set(); now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    for f in done:
        k, h = futs[f]
        try: v = f.result()
        except Exception as e: errs.add(type(e).__name__); continue
        if v: v["at"] = now; v["h"] = h[:120]; C[k] = v; n += 1
    if errs: print("ticker AI:", ",".join(sorted(errs)))
    if not n:
        try: open(DOWN_F, "w").close()
        except OSError: pass
    elif os.path.isfile(DOWN_F):
        try: os.remove(DOWN_F)
        except OSError: pass
    return n

def verdict(C, h):
    """-> cached verdict dict or None"""
    return C.get(key(h))
