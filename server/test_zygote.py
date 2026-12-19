#!/usr/bin/env python3
"""Warm runner (server/zygote.py): a script run through it gives the same exit code, output and files as `python3 script.py`,
a run past its time limit is killed, a change to a file the warm process read makes it restart (that run goes the old way),
and a script never sees another run's leftovers."""
import os, sys, time, json, tempfile, subprocess
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import zygote
d = tempfile.mkdtemp(); lib = os.path.join(d, "lib"); work = os.path.join(d, "work"); os.makedirs(lib); os.makedirs(work)
open(os.path.join(lib, "cfgmod.py"), "w").write("import json\nCFG = json.load(open('cfg.json'))\nSTATE = []\n")
open(os.path.join(work, "cfg.json"), "w").write('{"v": 1}')
sc = os.path.join(lib, "job.py")
open(sc, "w").write("import sys, json, os, cfgmod\ncfgmod.STATE.append(1)\nprint('v', cfgmod.CFG['v'], 'state', len(cfgmod.STATE), 'main', __name__, os.path.basename(sys.argv[0]), os.path.basename(sys.path[0]))\n"
                    "json.dump({'v': cfgmod.CFG['v']}, open('out.json', 'w'))\nprint('to stderr', file=sys.stderr)\nsys.exit(int(os.environ.get('RC', '0')))\n")
open(os.path.join(lib, "clock.py"), "w").write("import os, time\nprint(round(time.time() - float(os.environ['RQ_RUN_T0']), 1))\n")
open(os.path.join(lib, "slow.py"), "w").write("import time\ntime.sleep(20)\n")
env = dict(os.environ, PYTHONPATH=lib, PYTHONDONTWRITEBYTECODE="1", RC="4")
fails = 0
def check(c, m):
    global fails
    print(("ok " if c else "FAIL ") + m); fails += 0 if c else 1
r = subprocess.run([sys.executable, sc], cwd=work, env=env, capture_output=True, text=True)
classic = (r.returncode, (r.stdout + r.stderr).strip().splitlines(), open(os.path.join(work, "out.json")).read())
w = zygote.Warm("t", d, env, work, ["cfgmod"])
check(w.run(sc, work, 30) is None, "first call starts the warm process and runs the old way")
for _ in range(200):
    if os.path.exists(w.sock): break
    time.sleep(.05)
os.remove(os.path.join(work, "out.json"))
rc, out = w.run(sc, work, 30)
check((rc, out, open(os.path.join(work, "out.json")).read()) == classic, "same exit code, output and files as python3 script.py")
rc2, out2 = w.run(sc, work, 30)
check(out2 == out, "no state leaks from one run to the next")
time.sleep(1.5); rcc, oc = w.run(os.path.join(lib, "clock.py"), work, 30)
check(oc and float(oc[0]) < 1, "each run has its own start time (RQ_RUN_T0), not the warm process's")
try: w.run(os.path.join(lib, "slow.py"), work, 1); check(False, "timeout")
except subprocess.TimeoutExpired: check(True, "a run past its limit is killed")
open(os.path.join(work, "cfg.json"), "w").write('{"v": 2}')
check(w.run(sc, work, 30) is None, "a changed file the warm process read: restart, this run the old way")
for _ in range(200):
    w._ready()
    if os.path.exists(w.sock) and w.proc and w.proc.poll() is None: break
    time.sleep(.05)
rc3, out3 = w.run(sc, work, 30)
check(out3 and out3[0].startswith("v 2"), "after the restart the new content is used")
w.stop()
sys.exit(1 if fails else 0)
