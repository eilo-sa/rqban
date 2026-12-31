"""«دوي انفجارات — السبب غير معروف» (owner's decision, 15 Dec 2026: every incident is reported, none is dropped).
Explosions heard with no cause named get their own honest marker (kind 'boom') instead of being left off the map. When a report
of the cause (a strike, an interception, a clash...) arrives near the same place within a few hours, the boom is absorbed into it:
its sources join that event and the boom marker leaves, so the map never shows the same blasts twice. Shared by Yemen and Lebanon."""
import re
from datetime import datetime
# 'سماع دوي انفجارات' / 'سمع دوي 6 انفجارات' / 'سماع دوي في منطقة البقاع' / 'دوي انفجار في...' / 'أصوات انفجارات'
HEARD = re.compile(r"(?<!\w)(?:سماع|سمع|سُمع|تسمع|يسمع)\s+(?:\S+\s+){0,1}?(?:دوي|أصوات|اصوات|صوت)(?!\w)|(?<!\w)دوي\s+(?:\S+\s+){0,2}?(?:انفجار|انفجارات|انفجارين|انفجاران)(?!\w)|(?<!\w)(?:أصوات|اصوات)\s+(?:\S+\s+){0,1}?(?:انفجار|انفجارات|انفجارين|انفجاران)(?!\w)|(?<!\w)(?:انفجار|انفجارات)\s+(?:\S+\s+){0,1}?(?:تهز|يهز|هزت|هز)(?!\w)|(?<!\w)انفجارات\s+(?:عنيفة\s+|قوية\s+)?(?:في|ب)(?:\s+|(?=\w))")   # 'انفجارات في العاصمة صنعاء' (a reporter: blasts, no cause named)   # 'انفجارات تهز مدينة عدن' 
# words that name the cause: with one of these the report is classified by the normal rules (air, drone, clash...)
CAUSE = re.compile(r"غار|طيران|طائر|قصف|صاروخ|صواريخ|مسير|مسيّر|استهد|هجوم|اشتباك|قذيف|مدفع|عبوة|لغم|ألغام|اعتراض|اعترا|تفجير|نسف|إطلاق نار|اطلاق نار|رصاص")
CAUSE_KINDS = {"air", "drone", "clash", "blast", "mine", "ord", "fire", "sea", "int", "mis"}
def heard_only(text):
    """explosions heard and nothing said about what caused them"""
    return bool(HEARD.search(text)) and not CAUSE.search(HEARD.sub(" ", text))

def _t(e): return datetime.fromisoformat(e["t"].replace("Z", "+00:00"))
def _gv(g):   # the capital (أمانة العاصمة) is an enclave of Sanaa governorate and both are called «صنعاء»: one area here (26 Dec: «دوي انفجارات في صنعاء» then «غارات على مديرية همدان» 24 km away, 26 min later)
    return "صنعاء" if g in ("أمانة العاصمة", "صنعاء") else g
def absorb_booms(ev, merged, km, hours=6, radius=30):
    """ev: id -> event. A boom followed (up to `hours` later, or reported up to 1 h after) by a cause event at the same place or within
    `radius` km (+ the events' uncertainty) is absorbed into the closest one in time. Returns the number absorbed."""
    n = 0
    for e in ev.values(): e.pop("heard", None)   # recomputed on every run (never stale, never doubled)
    for k in [k for k, e in ev.items() if e.get("type") == "boom"]:
        b = ev[k]; tb = _t(b); best = None
        for e in ev.values():
            if e is b or e.get("type") not in CAUSE_KINDS: continue
            dt = (_t(e) - tb).total_seconds() / 3600
            if dt < -1 or dt > hours: continue
            if e.get("place") != b.get("place"):   # another place: only in the same governorate and close (a governorate-wide ring never stretches it:
                if b.get("gov") and e.get("gov") and _gv(b["gov"]) != _gv(e["gov"]): continue   # 15 Dec, Sanaa blasts were swallowed by a Dhamar strike 90 km away)
                if km(b["lat"], b["lon"], e["lat"], e["lon"]) > radius: continue
            if best is None or abs(dt) < best[0]: best = (abs(dt), e)
        if best:
            e = best[1]
            for s in b.get("srcs") or [b.get("src")]:
                if s and s not in e.setdefault("srcs", []): e["srcs"].append(s)
            e["heard"] = (e.get("heard") or []) + [b.get("title", "")[:160]]
            del ev[k]; n += 1   # not remembered in `merged`: the boom is rebuilt and re-checked every run, so a wrong match can never stick
    return n
