"""Geometry of the «جبهة إيران – الاحتلال» screen (index.html, const FRG): the rooms' own maps, simplified.
Iran: its provinces (Arabic names); occupied Palestine: the occupation (hou) and Palestine: West Bank + Gaza (gov) exactly as the room draws them;
and each room's main cities. Run after a room's geometry changes: python3 scripts/build_front_geo.py (rewrites the FRG line in index.html)."""
import json, os, re
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
def dp(pts, eps):
    if len(pts) < 4: return pts
    a, b = pts[0], pts[-1]; dmax, idx = 0, 0
    for i in range(1, len(pts) - 1):
        x, y = pts[i]; dx, dy = b[0] - a[0], b[1] - a[1]; L = (dx * dx + dy * dy) ** .5 or 1e-9
        d = abs(dy * x - dx * y + b[0] * a[1] - b[1] * a[0]) / L
        if d > dmax: dmax, idx = d, i
    if dmax > eps: return dp(pts[:idx + 1], eps)[:-1] + dp(pts[idx:], eps)
    return [a, b]
def ring(r, eps, nd):
    """a closed ring is simplified as two open halves (both ends equal would collapse it), then closed again"""
    r = r[:-1] if r[0] == r[-1] else r; h = len(r) // 2
    q = dp(r[:h + 1], eps)[:-1] + dp(r[h:] + [r[0]], eps)
    return [[round(x, nd), round(y, nd)] for x, y in q]
def poly(t, c, eps, nd):
    P = [c] if t == "Polygon" else c
    out = [[ring(r, eps, nd) for r in p if len(r) > 3] for p in P]
    return [[r for r in p if len(r) >= 4] for p in out if p and len(p[0]) >= 4]
ir = json.load(open(os.path.join(ROOT, "countries/iran/build/geo_ir_page.json"), encoding="utf-8"))
ps = json.load(open(os.path.join(ROOT, "countries/palestine/build/geo_ps_page.json"), encoding="utf-8"))
FRG = {"ir": [{"n": ir["AR"].get(f["n"], f["n"]), "c": poly(f["t"], f["c"], .02, 2)} for f in ir["GEO"]["ye"]],
       "ps": {k: poly(ps["CTRL"][k]["t"], ps["CTRL"][k]["c"], .004, 3) for k in ("hou", "gov") if ps["CTRL"].get(k, {}).get("c")},
       "psr": [{"n": ps["AR"].get(f["n"], f["n"]), "c": poly(f["t"], f["c"], .004, 3)} for f in ps["GEO"]["ye"]],
       "cities": [c[:3] + [1] for c in ir["CITIES"] if c[3] == 1 and c[0] != "كرج"] + [c[:3] + [2 if c[3] == 1 else 3] for c in ps["CITIES"] if c[3] <= 2]}   # [name, lon, lat, tier]: 1 Iran, 2/3 occupied Palestine (shown closer in)
# Iranian cities the news names, matched as whole words (index.html frStrikes): the Iran room's cities, their other spellings, and towns the
# news names that the room lacks. Abu Musa and the Tunbs are not listed: they are Emirati islands occupied by Iran, never Iranian places.
ALIAS = {"أرومية": ["أورومية", "اورمية"], "مدينة همدان": ["همدان"], "عبادان": ["آبادان", "أبادان"], "بیرجند": ["بيرجند"], "جرجان": ["غرغان", "كركان"], "خميني شهر": [], "الأهواز": ["أهواز", "الاهواز", "اهواز"], "كرج": [], "ساري": []}
EXTRA = [["أنديمشك", 48.35, 32.46, ["آنديمشك", "انديمشك"]], ["مامونية", 50.50, 35.31, ["مأمونية"]], ["بارشين", 51.77, 35.52, ["بارتشين", "پارچين"]],
         ["آبدانان", 47.42, 32.99, ["أبدانان"]], ["قشم", 56.27, 26.95, []], ["جاسك", 57.77, 25.64, []], ["خمين", 50.08, 33.64, []], ["نطنز", 51.92, 33.51, []],
         ["فوردو", 50.99, 34.88, []], ["بوشهر", 50.84, 28.97, []], ["تشابهار", 60.64, 25.29, ["جابهار", "چابهار", "شابهار"]], ["شاهرود", 54.98, 36.42, []],
         ["سمنان", 53.39, 35.58, []], ["إيلام", 46.42, 33.64, ["ايلام"]], ["ياسوج", 51.59, 30.67, []], ["شهركرد", 50.86, 32.33, []], ["بجنورد", 57.33, 37.47, []],
         ["مهاباد", 45.72, 36.76, []], ["كنارك", 60.40, 25.43, []], ["بندر لنجة", 54.88, 26.56, []], ["خارك", 50.32, 29.26, ["جزيرة خرج"]], ["كيش", 53.98, 26.53, []],
         ["أصفهان", 51.68, 32.65, ["اصفهان"]], ["شيراز", 52.53, 29.59, []], ["مشهد", 59.57, 36.30, []], ["إسلام شهر", 51.23, 35.55, ["اسلامشهر"]],
         ["ورامين", 51.65, 35.32, []], ["بندر ماهشهر", 49.19, 30.56, ["ماهشهر"]], ["أميدية", 49.66, 30.75, []], ["سنندج", 46.99, 35.31, []], ["قصر شيرين", 45.58, 34.52, []]]
irc = {}
for c in ir["CITIES"]:
    irc[c[0]] = [c[0], round(c[1], 3), round(c[2], 3), ALIAS.get(c[0], [])]
for n, lo, la, al in EXTRA:
    if n in irc: irc[n][3] = sorted(set(irc[n][3] + al))
    else: irc[n] = [n, lo, la, al]
FRG["irc"] = list(irc.values())
# the Iran room's towns are named on the front too as the camera closes in (the room's list first, then the towns the news names)
have = {c[0] for c in FRG["cities"]}
main = {c[0] for c in ir["CITIES"]}
for n, lo, la, al in FRG["irc"]:
    if n not in have: FRG["cities"].append([n, lo, la, 2 if n in main else 3]); have.add(n)
FRG["irp"] = [ir["AR"].get(f["n"], f["n"]) for f in ir["GEO"]["ye"]]
js = "const FRG=" + json.dumps(FRG, ensure_ascii=False, separators=(",", ":")) + ";"
p = os.path.join(ROOT, "index.html"); s = open(p, encoding="utf-8").read()
s, n = re.subn(r"(?m)^const FRG=.*;$", lambda _: js, s)
if not n: s = s.replace("// ---- «جبهة إيران – الاحتلال»", js + "\n// ---- «جبهة إيران – الاحتلال»", 1)
open(p, "w", encoding="utf-8").write(s); print("FRG", len(js), "bytes")

# the rooms' event icons (owner, 2 Jan: «الأيقونة الأحداث على الخرائط مشابهة للغرف»): the kinds, shapes, glyphs and the title->kind rules are
# copied from each room's built page as they are, so the front shows an event with the same icon its room shows, and follows the template when it changes
def room_icons(slug):
    t = open(os.path.join(ROOT, "countries", slug, "index.html"), encoding="utf-8").read()   # the built room page: its own kinds and rules
    i, j = t.index("const EVK="), t.index("function ukIcon")
    return "(()=>{" + "\n".join(l for l in t[i:j].strip().split("\n") if not l.lstrip().startswith("//")) + " return {EVK,EVSH,evKind}})()"
fri = "const FRI={iran:" + room_icons("iran") + ",palestine:" + room_icons("palestine") + "};"
s = open(p, encoding="utf-8").read()
s, n = re.subn(r"(?m)^const FRI=.*;$", lambda _: fri, s)
if not n: s = re.sub(r"(?m)^(const FRG=.*;)$", lambda m: m.group(1) + "\n" + fri, s, count=1)
open(p, "w", encoding="utf-8").write(s); print("FRI", len(fri), "bytes")
