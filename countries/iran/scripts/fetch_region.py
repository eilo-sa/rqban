#!/usr/bin/env python3
"""Alerts of the countries around the front -> region.json (rules in region_alerts.py). Official channels first (the Saudi civil defence, the Qatari news
agency), then the platform's own closed list of trusted channels, which carry the other countries' defence and interior ministries."""
import json, os, re, sys, hashlib, urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone, timedelta
from ir_common import ir_channels, TG, iso, banned
from fetch_civil import regions, CLEAR as SA_CLEAR
from backfill import walk_back
import region_alerts as R
OUT = "region.json"; ST = "region.state"; VOUT = "vital.json"
# the front's vital sectors (owner, 2 Jan 2027): nuclear sites, oil and gas, ports, power and water, bridges and railways, aviation, shipping. The rooms' tickers hold
# only their newest 80 items — six hours on a busy day — so a closed airport or a destroyed bridge was forgotten and the board said «لا بلاغات». Kept here for the full
# 24 hours, from the same approved channels and the same pages; the page itself judges what each report means (frVitOne)
VITAL = re.compile(r"نفط|مصفا[ةه]|مصافي|(?<![\u0621-\u064A])(?:ال|لل|و|ب)*غاز(?![\u0621-\u064A])|بتروكيماو|وقود|ميناء|موانئ|مرفأ|كهرباء|الكهربائي|تحلية|محط(?:ة|ات) (?:ال)?(?:مياه|توليد)|جسر|جسور|سكك|قطار|هرمز(?!غان)|ناقل[ةتا]|سفين|سفن|الملاحة|المجال الجوي|الأجواء|أجواء|مطار|الرحلات|حركة الطائرات|نووي|مفاعل|تخصيب|فوردو|نطنز|[أآا]راك(?![\u0621-\u064A])|خنداب|بارتشين|بارشين|خارك|عسلوية|بارس الجنوبي|بازان|ليفياثان|ديمونا|سوريك"
    r"|نترنت|بلوكس|شبك(?:ة|ات) (?:ال)?(?:اتصال|هاتف|محمول)|خدم(?:ة|ات) (?:ال)?(?:اتصال|هاتف)|الاتصالات (?:الهاتفية|الخلوية|الدولية)|إشعاع|مشع[ةه]?(?![\u0621-\u064A])|جنود الاحتياط|قوات الاحتياط|الاحتياط(?![\u0621-\u064A])|التعبئة العامة|تشويش|سيبراني|هجوم إلكتروني|هجمات إلكترونية|قراصنة|GPS|تحديد المواقع"
    r"|خامنئي|اغتيال|اغتال|(?:مقتل|استشهاد|تصفية|قتل).{0,60}(?:قائد|وزير|نائب|أمين|مستشار|ممثل|رئيس|قادة|مسؤول|جنرال|علماء|المرشد)|(?:منظوم|أنظمة|ترسانة|منصات|منصة|بطاري|مخازن|مخزون|مستودعات|مجموعة|قواعد|مواقع|مدن)\S* .{0,20}(?:صواريخ|صاروخ|الباليستي|الدفاع)|القبة الحديدية")
VSIDE = re.compile(r"خامنئي|الاحتياط|إشعاع|إيران|طهران|إسرائيل|الاحتلال|تل أبيب|بن غوريون|حيفا|أسدود|إيلات|عسقلان|الخضيرة|ديمونا|سوريك|هرمز|ناقل|الخليج|الحرس الثوري|فوردو|نطنز|أصفهان|بوشهر|تبريز|أورومية|مشهد|شيراز|الأهواز|عبادان|بندر عباس|خوزستان|كرمانشاه|خارك|عسلوية|مهرآباد")
try:
    from content_type import classify, ticker_rules, strip_decor
    from promo import is_promo
    INC = ticker_rules("iran")[0]
except Exception as _e: classify = None; print("vital rules:", type(_e).__name__)
def vital(name, post, t, raw):   # the channel is an approved source: what it quotes, and from whom, never drops its report
    h = text(raw)
    if not classify or len(h) < 20 or not VITAL.search(h) or not VSIDE.search(h) or is_promo(h) or classify(h, INC)[0] != "news": return None
    return {"id": hashlib.sha1(post.encode()).hexdigest()[:12], "t": t, "s": name, "h": strip_decor(h)[:600], "url": "https://t.me/" + post}
OFF = {"SaudiDCD": ("الدفاع المدني السعودي", "SA"), "QatarNewsAgency": ("وكالة الأنباء القطرية", "QA")}
def page(ch, before=None):
    u = "https://t.me/s/" + ch + ("?before=%d" % before if before else "")
    req = urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0 (rqban-feed)", "Accept-Language": "ar"})
    p = TG(); p.feed(urllib.request.urlopen(req, timeout=15).read().decode("utf-8", "replace")); return p.msgs
def text(h):
    h = re.sub(r"https?://\S+", " ", h); h = re.sub(r"#(\w+)", lambda m: m.group(1).replace("_", " "), h)
    h = re.split(r"\s(?=‎?‏?[A-Z][a-z]+ [a-z]+ )", h, maxsplit=1)[0]
    return re.sub(r"\s+", " ", re.sub(r"^\s*عاجل\s*[|:\-–]?\s*", "", h.replace("‏", "").replace("‎", ""))).strip(" |")
def rows(ch, name, off, post, t, raw):
    h = text(raw)
    if not off and banned(h): return []
    if ch == "SaudiDCD":
        if not re.search(r"إطلاق إنذار|الإنذار المبكر|زال الخطر|زوال الخطر", h): return []
        k = "clear" if SA_CLEAR.search(h) else "warn"; A = []
        rg = regions(raw + "\n") or re.findall(r"(?:محافظة|مدينة|منطقة)\s+([^\s،,.]+(?:\s+(?:الباطن|الدواسر|تنورة|مشيط))?)", h)[:1]
        for n in rg or [""]:
            la, lo = R.PL["SA"].get(n, R.C["SA"][1:]); A.append({"c": "SA", "k": k, "place": n, "lat": la, "lon": lo})
        h = "الدفاع المدني السعودي: " + ("زال الخطر" if k == "clear" else "إنذار مبكر") + ((" عن " if k == "clear" else " في ") + " و".join(rg) if rg else "")
    else: A = R.alerts(h, off)
    if ch == 'QatarNewsAgency' and 'القطري' not in h: h = re.sub(r'^(وزارة \S+)', r'\1 القطرية', h)
    return [dict(a, id=hashlib.sha1((post + a["c"] + a["place"]).encode()).hexdigest()[:12], t=t, s=name, h=h[:600], o=1 if off else 0, url="https://t.me/" + post) for a in A]
def merge(L):
    """one alert per country, kind and place within 12 minutes: the official (else the first) wording stays, the other sources are added to it"""
    o = []
    for x in sorted(L, key=lambda x: (x["t"], -x["o"])):
        ts = datetime.fromisoformat(x["t"].replace("Z", "+00:00"))
        hit = False
        for y in reversed(o):
            if (ts - datetime.fromisoformat(y["t"].replace("Z", "+00:00"))).total_seconds() > 720: break
            if y["c"] == x["c"] and y["k"] == x["k"] and (y["place"] == x["place"] or not x["place"]):
                if x["s"] not in y["s"].split("، "): y["s"] += "، " + x["s"]
                hit = True; break
        if not hit: o.append(dict(x))
    return o
if __name__ == "__main__":
    now = datetime.now(timezone.utc); CH = {c["ch"]: (c["name"], None) for c in ir_channels()}; CH.update(OFF)
    try: old = json.load(open(OUT, encoding="utf-8"))
    except Exception: old = {}
    try: state = json.load(open(ST, encoding="utf-8"))
    except Exception: state = {}
    if state.get("max:vk") != 2:   # first run with the vital sectors: the last 24 hours are read again, once
        state = {"raw": state.get("raw", []), "vit": state.get("vit", []), "max:vk": 2}
    dirty = [0]; vit = {x["id"]: x for x in state.get("vit", []) if x.get("s") in {c["name"] for c in ir_channels()}}; by = {x["id"]: x for x in state.get("raw", [])}; ok = 0
    import region_alerts as _ra
    for x in by.values():   # an all-clear kept from an older reading is read again
        if x.get("k") == "clear" and not _ra.CLEAR.search(re.sub(r"[ً-ِْٰـ]", "", x.get("h", ""))): x["k"] = _ra.kind(x.get("h", "")) or "hit"; dirty[0] = 1
    def first(ch):
        try: return page(ch)
        except Exception as e: return e
    with ThreadPoolExecutor(max_workers=9) as ex: pre = dict(zip(CH, ex.map(first, list(CH))))
    fresh = {}
    for ch, (name, off) in CH.items():
        m = pre[ch]
        if isinstance(m, Exception): print("fail", ch, type(m).__name__); continue
        ok += 1
        try: m = walk_back(ch, m, page, state, dirty, now, iso)
        except Exception as e: print("walk", ch, type(e).__name__)
        for x in m:
            t = iso(x["time"])
            if x["text"].strip() and t:
                for r in rows(ch, name, off, x["post"], t, x["text"]): fresh[r["id"]] = r
                v = None if ch in OFF else vital(name, x["post"], t, x["text"])
                if v: vit[v["id"]] = v
    if not ok: print("all channels failed; keep old"); sys.exit(0)
    by.update(fresh); lim = (now - timedelta(hours=24)).strftime("%Y-%m-%dT%H:%M:%SZ")
    raw = sorted((x for x in by.values() if x["t"] >= lim), key=lambda x: (x["t"], x["id"]))
    vl = sorted((x for x in vit.values() if x["t"] >= lim), key=lambda x: (x["t"], x["id"]))[-400:]
    if vl != state.get("vit") or not os.path.exists(VOUT):
        json.dump({"updated": now.strftime("%Y-%m-%dT%H:%M:%SZ"), "items": [{k: x[k] for k in ("id", "t", "s", "h", "url")} for x in vl[::-1]]}, open(VOUT + ".tmp", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":")); os.replace(VOUT + ".tmp", VOUT)
    if dirty[0] or raw != state.get("raw") or vl != state.get("vit"): state["raw"] = raw; state["vit"] = vl; json.dump(state, open(ST + ".tmp", "w", encoding="utf-8"), ensure_ascii=False); os.replace(ST + ".tmp", ST)
    items = merge(raw)[::-1][:150]
    if items == old.get("items"): print("no change"); sys.exit(0)
    json.dump({"updated": now.strftime("%Y-%m-%dT%H:%M:%SZ"), "items": items}, open(OUT + ".tmp", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":")); os.replace(OUT + ".tmp", OUT)
    print("saved", len(items))
