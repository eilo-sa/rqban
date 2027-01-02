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
js = "const FRG=" + json.dumps(FRG, ensure_ascii=False, separators=(",", ":")) + ";"
p = os.path.join(ROOT, "index.html"); s = open(p, encoding="utf-8").read()
s, n = re.subn(r"(?m)^const FRG=.*;$", lambda _: js, s)
if not n: s = s.replace("// ---- «جبهة إيران – الاحتلال»", js + "\n// ---- «جبهة إيران – الاحتلال»", 1)
open(p, "w", encoding="utf-8").write(s); print("FRG", len(js), "bytes")
