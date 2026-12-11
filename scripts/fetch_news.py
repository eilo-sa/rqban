#!/usr/bin/env python3
"""Collect coalition-spokesperson statements published by the Saudi Press Agency (SPA)
into coalition.json. Free sources only: SPA's own RSS if available, else Google News RSS
restricted to spa.gov.sa."""
import json, re, sys, hashlib, urllib.request, urllib.parse, xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime
from datetime import timezone
from fetch_ticker import BAN  # hostile/Houthi framing filter, shared across feeds
OUT = "coalition.json"
KEY = re.compile(r"التحالف|المالكي|دعم الشرعية")
GN = "https://news.google.com/rss/search?" + urllib.parse.urlencode(
    {"q": 'site:spa.gov.sa (التحالف OR "دعم الشرعية") when:7d', "hl": "ar", "gl": "SA", "ceid": "SA:ar"})
SOURCES = ["https://www.spa.gov.sa/rss/ar", "https://www.spa.gov.sa/ar/rss", "https://www.spa.gov.sa/rss", GN]
def fetch(u):
    req = urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0 (rqban-feed)"})
    with urllib.request.urlopen(req, timeout=25) as r:
        return r.read()
def iso(s):
    try: return parsedate_to_datetime(s).astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    except Exception: return ""
items, used = [], None
for u in SOURCES:
    try:
        root = ET.fromstring(fetch(u))
    except Exception as e:
        print("skip", u[:60], type(e).__name__, str(e)[:120]); continue
    got = []
    for it in root.iter("item"):
        t = (it.findtext("title") or "").strip()
        t = re.sub(r"\s+[-–|]\s*(واس|وكالة الأنباء السعودية|SPA)\s*$", "", t)
        t = re.sub(r"^\s*(عام|سياسي|محلي|دولي)\s*/\s*", "", t)
        link = (it.findtext("link") or "").strip()
        if not t or not KEY.search(t) or BAN.search(t): continue
        got.append({"id": hashlib.sha1((link or t).encode()).hexdigest()[:16], "created_at": iso(it.findtext("pubDate") or ""),
                    "text": t, "url": link})
    print(u[:60], "->", len(got), "matching items")
    if got: items, used = got, u; break
if not used:
    print("no source returned items"); sys.exit(0)
try: old = json.load(open(OUT, encoding="utf-8")).get("items", [])
except Exception: old = []
for x in old:
    x["text"] = re.sub(r"^\s*(عام|سياسي|محلي|دولي)\s*/\s*", "", x["text"])
seen, merged = set(), []
for x in sorted(items + old, key=lambda x: x["created_at"]):
    if BAN.search(x.get("text", "")): continue  # drop any hostile-framed item, old or new
    k = re.sub(r"\W", "", x["text"])
    if x["id"] in seen or k in seen: continue
    seen.update((x["id"], k)); merged.append(x)
merged.sort(key=lambda x: x["created_at"], reverse=True)
merged = merged[:20]
if merged == old:
    print("no change"); sys.exit(0)
json.dump({"source": "واس", "items": merged}, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("saved", len(merged))
