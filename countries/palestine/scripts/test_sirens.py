"""fetch_sirens.build: drills dropped, cities translated, unknown cities kept without coordinates, old alerts dropped"""
import os, sys, tempfile, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.chdir(tempfile.mkdtemp())
import fetch_sirens as F
ok = fail = 0
def chk(n, c):
    global ok, fail
    if c: ok += 1
    else: fail += 1; print("FAIL", n)
now = time.time()
cm = {"תל אביב - מרכז העיר": ["تل أبيب - مركز المدينة", 32.08, 34.78, 90]}
H = [{"id": 7, "alerts": [{"time": int(now - 60), "cities": ["תל אביב - מרכז העיר", "לא ידוע"], "threat": 0, "isDrill": False},
                          {"time": int(now - 30), "cities": ["תל אביב - מרכז העיר"], "threat": 5, "isDrill": True},
                          {"time": int(now - 3 * 86400), "cities": ["תל אביב - מרכז העיר"], "threat": 0, "isDrill": False}]}]
d = F.build(H, cm, now)
chk("one alert kept", len(d["alerts"]) == 1)
a = d["alerts"][0]
chk("kind", a["kind"] == "mis" and a["kname"] == "صواريخ وقذائف")
chk("arabic name + coords", a["places"][0][:3] == ["تل أبيب - مركز المدينة", 32.08, 34.78])
chk("unknown kept without coords", a["places"][1][1] is None)
print("ok", ok, "fail", fail); sys.exit(1 if fail else 0)
