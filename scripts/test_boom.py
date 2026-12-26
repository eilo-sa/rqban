#!/usr/bin/env python3
"""«دوي انفجارات — السبب غير معروف» (owner, 15 Dec 2026): explosions heard with no cause named get their own marker in Yemen and
Lebanon (never dropped), and are absorbed by the cause report (strike, interception...) near the same place within a few hours."""
import sys, os, importlib.util
H = os.path.dirname(os.path.abspath(__file__)); R = os.path.dirname(H)
sys.path.insert(0, H); os.environ["RQ_OFFLINE"] = "1"
import tempfile; os.chdir(tempfile.mkdtemp())
from boom import heard_only, absorb_booms
ok = bad = 0
def chk(m, c):
    global ok, bad
    if c: ok += 1
    else: bad += 1; print("FAIL", m)
for t in ["مصادر من صنعاء: سماع دوي انفجارات في المدينة", "مصادر من صنعاء: سماع دوي 6 انفجارات في أنحاء متفرقة من المدينة",
          "سماع دوي في منطقة البقاع جاري المتابعه", "دوي انفجار في الضاحية الجنوبية لبيروت", "سكان: أصوات انفجارات في عدن"]:
    chk("heard only: " + t, heard_only(t))
for t in ["سماع دوي انفجارات بالتزامن مع تحليق للطيران الحربي", "سماع دوي انفجار إثر غارة جوية", "دوي انفجارات ناجمة عن اعتراض مسيّرة",
          "سماع إطلاق نار في محيط السراي", "غارة إسرائيلية تستهدف كفرتبنيت"]:
    chk("not heard-only: " + t, not heard_only(t))
import fetch_events as Y
chk("Yemen: Sanaa explosions -> boom", Y.kind("مصادر من صنعاء: سماع دوي انفجارات في المدينة") == "boom")
chk("Yemen: Dhamar explosions + warplanes -> air", Y.kind("سكان في ذمار باليمن: سماع دوي 5 انفجارات بالتزامن مع تحليق للطيران الحربي") == "air")
sys.path.insert(0, os.path.join(R, "countries", "lebanon", "scripts"))
sp = importlib.util.spec_from_file_location("lb_fe", os.path.join(R, "countries", "lebanon", "scripts", "fetch_events.py")); L = importlib.util.module_from_spec(sp); sp.loader.exec_module(L)
chk("Lebanon: Bekaa boom", L.kind("سماع دوي في منطقة البقاع جاري المتابعه") == "boom")
chk("Lebanon: boom placed", (L.locate("سماع دوي في منطقة البقاع جاري المتابعه") or {}).get("place") == "البقاع")
chk("Lebanon: explosion caused by a strike stays air", L.kind("سماع دوي انفجار ناجم عن غارة على بلدة كفركلا") == "air")
chk("Lebanon: joined village spelling found", (L.locate("غارة إسرائيلية تستهدف كفرتبنيت جنوبي لبنان") or {}).get("place") == "كفر تبنيت")
chk("Lebanon: 'east Lebanon' = Bekaa (area level)", (L.locate("غارات إسرائيلية تضرب مواقع عسكرية لحزب الله شرقي لبنان") or {}).get("place") == "البقاع")
# absorption
B = {"id": "b", "t": "2026-12-14T18:40:00Z", "type": "boom", "lat": 15.35, "lon": 44.2, "place": "صنعاء", "title": "سماع دوي", "srcs": ["الحدث"]}
far = {"id": "f", "t": "2026-12-14T18:48:00Z", "type": "air", "lat": 14.55, "lon": 44.4, "place": "ذمار", "title": "x", "srcs": ["الحدث"]}
ev = {"b": dict(B), "f": dict(far)}; chk("a strike 90 km away does not explain it", absorb_booms(ev, {}, Y.km_between) == 0 and "b" in ev)
wide = dict(far, approx=60, gov="ذمار"); ev = {"b": dict(B, approx=20, gov="أمانة العاصمة"), "w": wide}
chk("a wide governorate ring 90 km away does not explain it", absorb_booms(ev, {}, Y.km_between) == 0 and "b" in ev)
a = {"id": "a", "t": "2026-12-14T19:30:00Z", "type": "air", "lat": 15.37, "lon": 44.19, "place": "صنعاء", "title": "غارات على صنعاء", "srcs": ["العربية"]}
ev = {"b": dict(B), "a": a, "f": dict(far)}; m = {}
chk("a strike on the same city within hours absorbs it", absorb_booms(ev, m, Y.km_between) == 1 and "b" not in ev and "الحدث" in a["srcs"] and a.get("heard"))
late = dict(a, id="l", t="2026-12-15T03:00:00Z"); ev = {"b": dict(B), "l": late}
chk("a strike 8 h later does not", absorb_booms(ev, {}, Y.km_between) == 0)
hum = dict(a, id="h", type="hum"); ev = {"b": dict(B), "h": hum}
chk("a non-violent event never explains it", absorb_booms(ev, {}, Y.km_between) == 0)
# 26 Dec: blasts heard in Sanaa (the capital) explained by strikes on Hamdan (Sanaa governorate) 24 km away, 26 min later
_b = {"id": "sb", "type": "boom", "t": "2026-12-26T09:23:01Z", "place": "صنعاء", "gov": "أمانة العاصمة", "lat": 15.3296, "lon": 44.2337, "title": "مصادر الحدث: سماع دوي انفجارات في صنعاء", "srcs": ["الحدث"]}
_s = {"id": "sh", "type": "air", "t": "2026-12-26T09:49:58Z", "place": "مديرية همدان · صنعاء", "gov": "صنعاء", "lat": 15.4824, "lon": 44.0727, "title": "غارات جوية على مديرية همدان وقاع المنقب في صنعاء", "srcs": ["الجزيرة"]}
ev = {"sb": dict(_b), "sh": dict(_s)}; chk("capital blasts are explained by a strike in Sanaa governorate next to it", absorb_booms(ev, {}, Y.km_between) == 1 and "sb" not in ev)
ev = {"sb": dict(_b), "dh": dict(_s, id="dh", gov="ذمار", place="ذمار")}; chk("...but not by one in another governorate", absorb_booms(ev, {}, Y.km_between) == 0)
print("boom checks: ok", ok, "fail", bad); sys.exit(1 if bad else 0)
