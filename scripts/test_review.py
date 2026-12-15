#!/usr/bin/env python3
"""Second reader (review_core): decisions and their application, with the model call replaced by fixed answers (no network)."""
import json, os, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
os.environ["RQ_OFFLINE"] = "1"
import review_core as R
import fetch_events as F
from ksa import in_ksa
bad = ok = 0
def chk(m, c):
    global ok, bad
    if c: ok += 1
    else: bad += 1; print("FAIL", m)
T = R.now().strftime("%Y-%m-%dT%H:%M:%SZ")
def ev(i, title, typ, lat, lon, place, prec=1): return {"id": i, "t": T, "type": typ, "lat": lat, "lon": lon, "place": place, "prec": prec, "title": title}
AI = lambda **k: dict({"incident": True, "kind": "air", "place": "", "facility": "", "governorate": "", "confidence": "high"}, **k)

# 15 Dec case: the rule reader put the airport strike in farmland 28 km away -> the reviewer moves it onto the airport
e = ev("a1", "مصادر من الحديدة: ضربات جوية تستهدف مواقع عسكرية حوثية بمطار الحديدة", "air", 14.834, 43.219, "الحديدة")
act, loc, why = R.decide("yemen", F, e, AI(facility="مطار الحديدة", place="مطار الحديدة", governorate="الحديدة"), in_ksa)
chk("airport strike is moved onto the airport", act == "move" and loc and loc[0] == "مطار الحديدة" and abs(loc[1] - 14.753) < .01)
# 'source' city is not the place: the model gives no place -> nothing moves
act, loc, why = R.decide("yemen", F, e, AI(), in_ksa)
chk("no place from the model -> keep", act == "keep" and loc is None)
# low confidence never changes anything
act, _, _ = R.decide("yemen", F, e, AI(facility="مطار الحديدة", confidence="medium"), in_ksa)
chk("medium confidence -> keep", act == "keep")
# not an incident: logged only, never removed
act, _, why = R.decide("yemen", F, e, AI(incident=False), in_ksa)
chk("not an incident -> keep (logged)", act == "keep" and "not an incident" in why)
# a kind correction alone
act, _, _ = R.decide("yemen", F, ev("a2", "تحليق مسيرة فوق مأرب", "air", 15.46, 45.32, "مأرب"), AI(kind="drone"), in_ksa)
chk("kind correction", act == "type")
# a model kind outside the country's list is ignored
act, _, _ = R.decide("yemen", F, ev("a3", "x", "air", 15.46, 45.32, "مأرب"), AI(kind="road"), in_ksa)
chk("unknown kind ignored", act == "keep")
# a reviewer place inside the Kingdom is refused
act, loc, why = R.decide("yemen", F, ev("a4", "x", "air", 15.46, 45.32, "مأرب"), AI(place="نجران"), in_ksa)
chk("place inside the Kingdom refused", act == "keep" and (loc is None or "Kingdom" in why or "outside" in why))
# a more precise rule placement is never replaced by a coarser one
act, _, _ = R.decide("yemen", F, ev("a5", "x", "air", 14.753, 42.9763, "مطار الحديدة", 3), AI(place="الحديدة"), in_ksa)
chk("coarser reviewer place does not replace a precise one", act == "keep")
# 15 Dec live cases: an answer at the same level as the rule reader's (the city of Taiz) must not move the point
act, _, _ = R.decide("yemen", F, ev("a6", "غارات عنيفة ضد مواقع حوثية في تعز", "air", 13.5989, 44.0378, "محيط مدينة تعز", 2), AI(place="تعز", governorate="تعز"), in_ksa)
chk("same-level answer (Houthi positions in Taiz) keeps the Houthi-ground point", act == "keep")
act, _, _ = R.decide("yemen", F, ev("a7", "مقتل أم وطفلتها بقصف حوثي استهدف منزلا في حي المطار القديم غربي مدينة تعز", "clash", 13.5789, 43.9678, "مدينة تعز", 2), AI(kind="clash", place="حي المطار القديم", governorate="تعز"), in_ksa)
chk("unknown district resolving to the city does not move the point", act == "keep")

# application: shadow mode marks nothing; apply mode moves and marks, the Kingdom guard holds
d = tempfile.mkdtemp(); p = os.path.join(d, "reviews.json")
rv = {"updated": T, "apply": False, "items": {"a1": {"h": R.th(e["title"]), "at": T, "act": "move", "ai": AI(), "loc": ["مطار الحديدة", 14.753, 42.9763, 3, "الحديدة"]}}}
json.dump(rv, open(p, "w"))
items = [dict(e)]; info = R.apply(items, path=p)
chk("shadow mode changes nothing", items[0]["lat"] == 14.834 and "rv" not in items[0] and info == {"on": False})
rv["apply"] = True; json.dump(rv, open(p, "w"))
items = [dict(e)]; rv["items"]["a1"]["act"] = "type"; rv["items"]["a1"]["ai"] = AI(kind="drone"); json.dump(rv, open(p, "w")); R.apply(items, path=p)
chk("a kind change waits for its own approval (apply_kind)", items[0]["type"] == "air")
rv["apply_kind"] = True; json.dump(rv, open(p, "w")); items = [dict(e)]; R.apply(items, path=p)
chk("apply_kind on: the kind follows the reviewer", items[0]["type"] == "drone")
rv["items"]["a1"]["act"] = "move"; rv["items"]["a1"]["ai"] = AI(); rv["apply_kind"] = False; json.dump(rv, open(p, "w"))
items = [dict(e)]; info = R.apply(items, path=p)
chk("apply mode moves and marks fix", items[0]["lat"] == 14.753 and items[0]["rv"] == "fix" and info == {"on": True})
rv["items"]["a1"]["loc"] = ["x", 17.5, 44.2, 2, ""]; json.dump(rv, open(p, "w"))   # Najran
items = [dict(e)]; R.apply(items, path=p)
chk("apply never moves into the Kingdom", items[0]["lat"] == 14.834)
items = [dict(e, title="عنوان آخر")]; R.apply(items, path=p)
chk("a changed title is not covered by an old review", "rv" not in items[0] and items[0]["lat"] == 14.834)
old = dict(e, t="2026-01-01T00:00:00Z"); rv["items"]["a1"]["loc"] = ["مطار الحديدة", 14.753, 42.9763, 3, "الحديدة"]; json.dump(rv, open(p, "w"))
items = [old]; R.apply(items, path=p)
chk("events older than 24 h are never edited", items[0]["lat"] == 14.834)
# without a key the lane does nothing
os.environ.pop("ANTHROPIC_API_KEY", None); cwd = os.getcwd(); os.chdir(d)
chk("no key -> no work", R.run("yemen") == 0); os.chdir(cwd)
print("review checks: ok", ok, "fail", bad); sys.exit(1 if bad else 0)
