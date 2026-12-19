"""Telegram backfill shared by the Yemen and Lebanon breaking feeds.
A channel's web preview holds only ~20 posts per page: a few hours on a busy channel. Each cycle reads the newest page;
this walks back through older pages when
  - a gap is seen: the newest page no longer reaches the last post read before (the server was down, a burst of posts), or
  - six hours have passed since the last full walk (and on the first run),
so no post of the last 24 h is skipped. 15 Dec: posts were lost on the Yemen feed, which had no backfill at all.
19 Dec: a full walk on a busy room (Palestine) took longer than the lane's 60 s on the server, the run was killed before it saved
anything, and the next run started the same walk again (the feed stalled). Now the walking of one run stops at a time budget
(BUDGET seconds after the feed started); a cut full walk remembers the oldest post it reached and the next run carries on from there,
so the newest posts are always published every cycle and the 24 h are still covered within a few cycles."""
import os, time
from datetime import datetime, timedelta
BUDGET = float(os.environ.get("RQ_BACKFILL_BUDGET", "20"))
T0 = time.time()   # the feed script imports this at its start
def _start():   # under the warm runner this module was imported once for many runs: each run's own start comes from RQ_RUN_T0
    v = os.environ.get("RQ_RUN_T0")
    try: return float(v) if v else T0
    except ValueError: return T0

def _ids(msgs):
    return [int(m["post"].split("/")[-1]) for m in msgs if m.get("post", "").split("/")[-1].isdigit()]

STATE_V = 2   # 19 Dec: a cut gap walk used to forget its gap (posts could be skipped); v2 remembers it. A state from before -> one full walk.

def walk_back(ch, msgs, page, state, dirty, now, iso, pages=12):
    ids = _ids(msgs)
    if not ids: return msgs
    if state.get("v") != STATE_V:   # older state: walk the full 24 h once, so anything an earlier cut walk skipped is read now
        for k in [k for k in state if k == ch or k.startswith(("low:", "goal:"))]: state.pop(k, None)
        for k in [k for k in state if not k.startswith(("max:", "low:", "goal:")) and k != "v"]: state[k] = 0
        state["v"] = STATE_V; dirty[0] = 1
    last = state.get("max:" + ch)
    full = now.timestamp() - (state.get(ch) or 0) > 6 * 3600
    if last and min(ids) > last + 1 and not state.get("goal:" + ch): state["goal:" + ch] = last   # a gap: walk back to the last post read
    goal = state.get("goal:" + ch)
    if full or goal:
        low = state.get("low:" + ch)   # a walk cut short by the budget carries on from where it stopped
        if low and low <= min(ids):   # (<=: a quiet channel whose newest page still starts at the cut must still move on)
            more = page(ch, low)
            if more: msgs = msgs + more
        cut = False
        for _ in range(pages):
            ids = _ids(msgs); ts = [iso(m["time"]) for m in msgs if m.get("time") and iso(m["time"])]
            if not ids or not ts: break
            if min(datetime.fromisoformat(x.replace("Z", "+00:00")) for x in ts) < now - timedelta(hours=24): break
            if not full and goal and min(ids) <= goal + 1: break   # the gap is covered
            if time.time() - _start() > BUDGET:
                cut = True; state["low:" + ch] = min(ids)
                break
            more = page(ch, min(ids))
            if not more: break
            msgs = msgs + more
        if not cut:
            if full: state[ch] = now.timestamp()
            state.pop("low:" + ch, None); state.pop("goal:" + ch, None)
        dirty[0] = 1
    mx = max(_ids(msgs))
    if mx != last: state["max:" + ch] = mx; dirty[0] = 1
    return msgs
