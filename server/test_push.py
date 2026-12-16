#!/usr/bin/env python3
"""Per-country alerts: a device follows the rooms it chose; it is woken only for those rooms and its service worker
only reads their alerts (plus its own welcome / self-test notes). No network: the push sender is replaced."""
import os, sys, json, tempfile, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import admin as A
bad = ok = 0
def chk(m, c):
    global ok, bad
    if c: ok += 1
    else: bad += 1; print("FAIL", m)
W = tempfile.mkdtemp(); A._ctx["work"] = W; A._ctx["src"] = W; os.makedirs(os.path.join(W, "lebanon"))
woken = []
class FakeWP:
    @staticmethod
    def endpoint_ok(u): return u.startswith("https://push.example/")
    @staticmethod
    def load_private(p): return 1
    @staticmethod
    def send(d, ep, **k): woken.append(ep); return 201
A._wp = FakeWP; A.audit = lambda *a, **k: None
EP = lambda n: "https://push.example/" + n
def sub(n, c): return A.push_subscribe({"sub": {"endpoint": EP(n)}, "countries": c, "ua": "x"}, "ip" + n)
def did(n): return [x for x in A.push_subs() if x["endpoint"] == EP(n)][0]["id"]

sub("ye", ["yemen"]); sub("lb", ["lebanon"]); sub("all", "*")
# an old record without a choice follows every room
L = A.push_subs(); L.append({"id": "0123456789", "endpoint": EP("old"), "label": "x"}); A._subs_save(L)
chk("choice stored", A.push_mine({"endpoint": EP("ye")}) == {"on": True, "countries": ["yemen"]})
chk("all stored as *", A.push_mine({"endpoint": EP("all")})["countries"] == ["*"])
try: sub("bad", ["iraq"]); chk("unknown-only choice refused", False)
except ValueError: chk("unknown-only choice refused", True)
# welcome notes are private to their device
f = A.push_feed_public(did("lb"))["items"]
chk("device sees its own welcome", any(it["tag"] == "welcome" for it in f) and all(it.get("to") in (None, did("lb")) for it in f))
chk("public feed hides private notes", not any(it.get("to") for it in A.push_feed_public()["items"]))

# a new Lebanon event: only Lebanon, all and the old device are woken; the Yemen device is not
def put(slug, items):
    wd = W if slug == "yemen" else os.path.join(W, slug)
    json.dump({"items": items}, open(os.path.join(wd, "events.json"), "w"))
T = lambda: time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
put("yemen", [{"id": "y0", "t": T(), "type": "air", "place": "مأرب", "title": "قديم"}]); put("lebanon", [{"id": "l0", "t": T(), "type": "air", "place": "صور", "title": "قديم"}])
A.push_scan()                                  # first sight: remembers, alerts nothing
woken.clear()
put("lebanon", [{"id": "l0", "t": T(), "type": "air", "place": "صور", "title": "قديم"}, {"id": "l1", "t": T(), "type": "air", "place": "الخيام", "title": "غارة على الخيام"}])
n = A.push_scan()
chk("one alert sent", n == 1)
chk("Lebanon alert wakes lb, all, old only", sorted(woken) == sorted([EP("lb"), EP("all"), EP("old")]))
last = A._feed()["items"][-1]
chk("alert carries its room and page", last.get("c") == "lebanon" and last.get("url") == "/lebanon/")
chk("Yemen device's feed has no Lebanon alert", not any(it.get("c") == "lebanon" for it in A.push_feed_public(did("ye"))["items"]))
chk("Lebanon device's feed has it", any(it.get("tag") == "evl1" for it in A.push_feed_public(did("lb"))["items"]))
chk("all device's feed has it", any(it.get("tag") == "evl1" for it in A.push_feed_public(did("all"))["items"]))
chk("country page list (c=lebanon) has only Lebanon", all(it.get("c") == "lebanon" for it in A.push_feed_public(None, "lebanon")["items"]) and A.push_feed_public(None, "lebanon")["items"])
chk("country page list (c=yemen) empty", A.push_feed_public(None, "yemen")["items"] == [])
# changing the choice keeps the same device record
sub("ye", ["yemen", "lebanon"])
chk("choice updated, one record", A.push_mine({"endpoint": EP("ye")})["countries"] == ["lebanon", "yemen"] and sum(1 for x in A.push_subs() if x["endpoint"] == EP("ye")) == 1)
# turning off forgets the device
A.push_unsubscribe({"endpoint": EP("lb")}, "ip")
chk("unsubscribe forgets device", A.push_mine({"endpoint": EP("lb")})["on"] is False)
A._ctx["countries"] = lambda: {"lebanon": {"name": "لبنان"}}
# regression (16 Dec): a long list of known ids must never make a young alert go out again (arbitrary trimming of a set did)
big = [{"id": "o%d" % i, "t": T(), "type": "air", "place": "صور", "title": "x"} for i in range(900)]
pf = A._pf("push_state.json"); st0 = json.load(open(pf)); st0["ev_lebanon"] = [x["id"] for x in big] + ["l0", "l1"]; json.dump(st0, open(pf, "w"))
put("lebanon", big + [{"id": "l1", "t": T(), "type": "air", "place": "الخيام", "title": "غارة على الخيام"}]); n0 = len(A._feed()["items"])
for _ in range(6): A.push_scan()
chk("no repeats after many scans with a long id list", len(A._feed()["items"]) == n0)
chk("country registry still callable without arguments", A._countries() == {"lebanon": {"name": "لبنان"}})
print("push checks: ok", ok, "fail", bad); sys.exit(1 if bad else 0)
