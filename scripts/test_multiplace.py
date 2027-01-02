#!/usr/bin/env python3
"""A report listing several towns is an incident in each of them (owner, 2 Jan 2027), in every room that reads one place per text."""
import os, sys, subprocess, json
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CASES = {"palestine": ("ps_events", [
    ("مراسل الجزيرة: دوي انفجارات ضخمة بمنطقتي تل أبيب والقدس ومستوطنات وسط الضفة الغربية", ["تل أبيب", "القدس"]),
    ("مراسل الجزيرة: صفارات إنذار في مناطق تل ابيب الكبرى واللد ومحيطها ومستوطنات شمال الضفة", ["تل أبيب", "اللد", "شمال الضفة"]),
    ("صفارات الإنذار تدوي في حيفا وعكا ونهاريا", ["حيفا", "عكا", "نهاريا"]),
    ("شهيد من بيت لاهيا في قصف إسرائيلي على خان يونس", []),   # not a list: never guessed
    ("صفارات الإنذار تدوي في تل أبيب", ["تل أبيب"])]),
 "iraq": ("iq_events", [("دوي انفجارات في البصرة وكركوك", ["البصرة", "كركوك"])]),
 "sudan": ("sd_events", [("غارات بالطيران المسير على الأبيض وكوستي", ["الأبيض", "كوستي"])])}
if len(sys.argv) > 1:
    c = sys.argv[1]; m, L = CASES[c]; sys.path[:0] = [os.path.join(R, "countries", c, "scripts"), os.path.join(R, "scripts")]
    E = __import__(m); sys.path.insert(0, os.path.join(R, "countries", c, "scripts")); import fetch_events as F; from datetime import datetime, timezone; bad = []
    for t, want in L:
        ev = E.event(t) or {}; got = [p["ar"] for p in ev.get("places") or []]
        if got != want: bad.append((t[:60], ev.get("kind"), got))
    out = F.build([{"id": "a", "t": "2027-01-01T23:35:00Z", "s": "x", "h": L[0][0]}], datetime.now(timezone.utc))[0]
    if len(out) != len(L[0][1]) or len({e["id"] for e in out}) != len(out): bad.append(("build", [(e["id"], e["place"]) for e in out]))
    print("FAIL" if bad else "ok", c, bad or ""); sys.exit(1 if bad else 0)
r = [subprocess.run([sys.executable, os.path.abspath(__file__), c]).returncode for c in CASES]
sys.exit(1 if any(r) else 0)
