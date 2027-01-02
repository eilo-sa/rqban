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
# the Home Front Command's Telegram channel: kinds, drills dropped, town names that hold commas, early warnings, one launch over several messages
cm = {"תל אביב - מרכז העיר": ["تل أبيب - مركز المدينة", 32.08, 34.78, 90], "אשדוד - א,ב,ד,ה": ["أسدود - أ", 31.8, 34.65, 45], "לוד": ["اللد", 31.95, 34.89, 90],
      "אשדוד -יא,יב,טו,יז,מרינה,סיט": ["أسدود - يا", 31.79, 34.63, 45]}
m = F.tg_alert(5, 1000, "🚨 ירי רקטות וטילים (2/1/2027) 4:52\n\nאזור דן\nתל אביב - מרכז העיר, אשדוד - א,ב,ד,ה, לוד (דקה וחצי)\n\nהיכנסו למרחב המוגן", cm)
chk("tg kind", m and m["kind"] == "mis")
chk("tg towns with commas", m and [p[0] for p in m["places"]] == ["تل أبيب - مركز المدينة", "أسدود - أ", "اللد"])
chk("tg truncated city key", [x[1][0] for x in F.split_names("אשדוד -יא,יב,טו,יז,מרינה,סיטי", cm)] == ["أسدود - يا"])
chk("tg drill dropped", F.tg_alert(6, 1000, "תרגיל - ירי רקטות וטילים\nאזור דן\nלוד", cm) is None)
pre = F.tg_alert(7, 900, "⚠️ מבזק (2/1/2027) 4:47\n\nהתקרבו למרחב מוגן\nבדקות הקרובות צפויות להתקבל התרעות באזורך.\n\nאזור דן\nלוד", cm)
chk("tg early warning", pre and pre["kind"] == "pre")
L = F.salvos([dict(m, k="a", ts=1000), dict(m, k="b", ts=1100), dict(m, k="c", ts=2000), pre])
chk("tg one launch over messages", L[0]["salvo"] == L[1]["salvo"] != L[2]["salvo"] and "salvo" not in pre)
print("ok", ok, "fail", fail); sys.exit(1 if fail else 0)
