"""Telegram backfill shared by the Yemen and Lebanon breaking feeds.
A channel's web preview holds only ~20 posts per page: a few hours on a busy channel. Each cycle reads the newest page;
this walks back through older pages when
  - a gap is seen: the newest page no longer reaches the last post read before (the server was down, a burst of posts), or
  - six hours have passed since the last full walk (and on the first run),
so no post of the last 24 h is skipped. 15 Dec: posts were lost on the Yemen feed, which had no backfill at all."""
from datetime import datetime, timedelta

def _ids(msgs):
    return [int(m["post"].split("/")[-1]) for m in msgs if m.get("post", "").split("/")[-1].isdigit()]

def walk_back(ch, msgs, page, state, dirty, now, iso, pages=12):
    ids = _ids(msgs)
    if not ids: return msgs
    last = state.get("max:" + ch)
    full = now.timestamp() - (state.get(ch) or 0) > 6 * 3600
    gap = bool(last) and min(ids) > last + 1
    if full or gap:
        for _ in range(pages):
            ids = _ids(msgs); ts = [iso(m["time"]) for m in msgs if m.get("time") and iso(m["time"])]
            if not ids or not ts: break
            if min(datetime.fromisoformat(x.replace("Z", "+00:00")) for x in ts) < now - timedelta(hours=24): break
            if not full and last and min(ids) <= last + 1: break   # the gap is covered
            more = page(ch, min(ids))
            if not more: break
            msgs = msgs + more
        if full: state[ch] = now.timestamp()
        dirty[0] = 1
    mx = max(_ids(msgs))
    if mx != last: state["max:" + ch] = mx; dirty[0] = 1
    return msgs
