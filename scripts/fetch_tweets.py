#!/usr/bin/env python3
"""Fetch the latest tweets of the coalition spokesperson into tweets.json (X API v2).
Needs the repo secret X_BEARER_TOKEN; exits quietly when it is missing."""
import json, os, sys, urllib.request, urllib.parse
USER = os.environ.get("X_USER", "cjfcspox")
TOKEN = os.environ.get("X_BEARER_TOKEN", "").strip()
OUT = "tweets.json"
if not TOKEN:
    print("X_BEARER_TOKEN not set; skipping."); sys.exit(0)
def get(path, **q):
    url = "https://api.x.com/2/" + path + ("?" + urllib.parse.urlencode(q) if q else "")
    req = urllib.request.Request(url, headers={"Authorization": "Bearer " + TOKEN, "User-Agent": "rqban-feed"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)
try:
    old = json.load(open(OUT, encoding="utf-8"))
except Exception:
    old = {}
uid = old.get("user_id") or get("users/by/username/" + USER)["data"]["id"]
q = {"max_results": 10, "tweet.fields": "created_at", "exclude": "replies,retweets"}
if old.get("tweets"):
    q["since_id"] = old["tweets"][0]["id"]
try:
    new = get(f"users/{uid}/tweets", **q).get("data", [])
except urllib.error.HTTPError as e:
    print("X API error", e.code, e.read()[:300]); sys.exit(0)
if not new and old.get("tweets"):
    print("no new tweets"); sys.exit(0)
seen, tweets = set(), []
for t in new + old.get("tweets", []):
    if t["id"] in seen: continue
    seen.add(t["id"]); tweets.append({"id": t["id"], "created_at": t.get("created_at", ""), "text": t["text"]})
tweets.sort(key=lambda t: (len(t["id"]), t["id"]), reverse=True)
json.dump({"user": USER, "user_id": uid, "tweets": tweets[:20]}, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("saved", len(tweets[:20]), "tweets")
