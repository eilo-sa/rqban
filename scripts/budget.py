"""Monthly credit budget for paid APIs: spreads calls evenly so the plan never runs out.
State lives in usage.json (committed): {"fr24": {"month", "used", "last", "last_cost"}, ...}."""
import json, time, calendar
from datetime import datetime, timezone
F = "usage.json"

def _load():
    try: return json.load(open(F))
    except Exception: return {}

def allow(name, monthly, min_every_min, default_cost):
    """Return (ok, info). ok=False means skip this run to stay within budget."""
    st = _load().get(name, {}); now = datetime.now(timezone.utc); m = now.strftime("%Y-%m")
    used = st.get("used", 0) if st.get("month") == m else 0
    last, cost = st.get("last", 0), max(1, st.get("last_cost", default_cost))
    days = calendar.monthrange(now.year, now.month)[1]
    mins_left = max(30, (days - now.day) * 1440 + (1440 - now.hour * 60 - now.minute))
    remaining = monthly * 0.95 - used
    if remaining < cost: return False, f"budget exhausted ({used}/{monthly})"
    every = max(min_every_min, cost * mins_left / remaining)
    if time.time() - last < every * 60 - 40: return False, f"wait (every {every:.0f} min, used {used}/{monthly})"
    return True, f"every {every:.0f} min, used {used}/{monthly}"

def spend(name, credits):
    d = _load(); now = datetime.now(timezone.utc); m = now.strftime("%Y-%m"); st = d.get(name, {})
    if st.get("month") != m: st = {"month": m, "used": 0}
    st["used"] = st.get("used", 0) + int(credits); st["last"] = int(time.time())
    if credits: st["last_cost"] = int(credits)
    st["calls"] = st.get("calls", 0) + 1 if st.get("month") == m else 1
    d[name] = st; json.dump(d, open(F, "w"), indent=1)
