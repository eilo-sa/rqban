#!/usr/bin/env python3
"""No network: every Telegram channel named anywhere in the code is one the owner approved by name (scripts/approved_sources.py)."""
import glob, json, os, re, sys
H = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(H); sys.path.insert(0, H)
import approved_sources as A
bad = []; n = 0
for f in glob.glob(os.path.join(ROOT, "**", "*.py"), recursive=True) + glob.glob(os.path.join(ROOT, "**", "*.json"), recursive=True):
    r = os.path.relpath(f, ROOT)
    if os.path.basename(f).startswith("test_") or r.startswith((".git", "node_modules")): continue
    if os.path.getsize(f) > 4e6: continue
    t = open(f, encoding="utf-8", errors="replace").read()
    L = re.findall(r"""["']ch["']\s*:\s*["']([A-Za-z0-9_]{4,})["']""", t) + re.findall(r"""t\.me/s/([A-Za-z0-9_]{4,})""", t) + re.findall(r"""^(?:CH|CHANNEL)\s*=\s*["']([A-Za-z0-9_]{4,})["']""", t, re.M)
    m = re.search(r"^OFF\s*=\s*\{(.*?)\}$", t, re.M)
    if m: L += re.findall(r'"([A-Za-z0-9_]{5,})"\s*:\s*\(', m.group(1))
    for c in L:
        n += 1
        if c.lower() not in A.ALL: bad.append("%s: %s" % (r, c))
        elif c.lower() in A.LEBANON and not r.startswith("countries/lebanon"): bad.append("%s: %s is approved for Lebanon only" % (r, c))
        elif c.lower() in A.ALERTS and os.path.basename(f) not in A.ALERT_FILES: bad.append("%s: %s is an alert feed, not a news source" % (r, c))
# the rooms read the one shared list, not copies of it
for c, f, fn in (("iran", "ir_common", "ir_channels"), ("iraq", "iq_common", "iq_channels"), ("palestine", "ps_common", "ps_channels"), ("sudan", "sd_common", "sd_channels")):
    t = open(os.path.join(ROOT, "countries", c, "scripts", f + ".py"), encoding="utf-8").read()
    if not re.search(r"def %s\(\):\n\s+return channels\(\)" % fn, t): bad.append("%s: %s does not use the shared list" % (c, fn))
E1 = {"id": 1, "src": "X", "srcs": ["X"]}; E2 = {"id": 2, "src": "X", "srcs": ["X", "الحدث"]}; E3 = {"id": 3, "src": "الحدث", "srcs": ["الحدث"]}
k = A.keep_events([E1, E2, E3], {"الحدث"})
if [e["id"] for e in k] != [2, 3] or k[0]["src"] != "الحدث" or k[0]["srcs"] != ["الحدث"]: bad.append("keep_events")
if n < 8: bad.append("found only %d channels: the scan is broken" % n)
for b in bad: print("FAIL", "مصدر غير معتمد", b)
print("approved sources:", n, "mentions,", len(bad), "bad"); sys.exit(1 if bad else 0)
