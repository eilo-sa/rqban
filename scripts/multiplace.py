"""«دوي انفجارات بمنطقتي تل أبيب والقدس» is an incident in each town it lists (owner, 2 Jan 2027: a breaking report is an event and must be on the map).
The rooms' place() answers only when a text names ONE place, so a report with a list was dropped whole. listed() reads the list, and only a list: names joined
by «و» or a comma with nothing between them but words like «مدينة» or «محيطها». Two places told any other way («شهيد من X بقصف على Y») stay unplaced, never guessed."""
import re
SPEAKER = re.compile(r"^[^:]{2,70}:\s*")
_W = r"(?:و?(?:ال)?(?:مدينه|مدن|بلده|بلدات|منطقه|مناطق|مخيم|قضاء|محيطها|محيط|الكبري|ضواحي|ضواحيها|كذلك|ايضا|في|شمال|جنوب|شرق|غرب|وسط))"
JOIN = re.compile(r"^\s*(?:" + _W + r"\s*)*[،,]?\s*(?:" + _W + r"\s*)*$")
def _scan(t, E):
    gen = getattr(E, "GENERIC", ()); L = []
    names = [(k, ps) for k, ps in E.PLACES.items() if k not in gen]
    names += [(E.norm(a), E.PLACES[E.norm(f)]) for a, f in getattr(E, "ALIAS", {}).items() if E.norm(f) in E.PLACES]
    for key, ps in names:
        ps = [p for p in ps if p.get("lat") is not None and p.get("k") != "province"]
        if not ps: continue
        for m in re.finditer(r"(?<!\w)(و?)((?:[فبل]|في )?)(?:ال)?" + re.escape(key) + r"(?!\w)", t): L.append((m.start(), m.end(), bool(m[1]), ps[0]))
    out = []
    for x in sorted(L, key=lambda x: (x[0] - x[1], x[0])):   # the longest name wins where two overlap
        if not any(x[0] < y[1] and y[0] < x[1] for y in out): out.append(x)
    return sorted(out, key=lambda x: x[0])
def listed(text, E):
    """the places of the text's list of towns (two or more), or []"""
    t = E.norm(text); m = SPEAKER.match(t)
    if m: t = t[m.end():]
    if len(t) > 400: return []
    best, run = [], []
    for x in _scan(t, E):
        gap = t[run[-1][1]:x[0]] if run else ""
        if run and JOIN.match(gap) and (x[2] or "،" in gap or "," in gap or re.search(r"(?<!\w)و", gap)): run.append(x)
        else: run = [x]
        if len(run) > len(best): best = run[:]
    out, seen = [], set()
    for x in best:
        k = (round(x[3]["lat"], 2), round(x[3]["lon"], 2))
        if k not in seen: seen.add(k); out.append(x[3])
    return out if len(out) > 1 else []
