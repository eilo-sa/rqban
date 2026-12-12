#!/usr/bin/env python3
"""Golden tests for the event geocoder. Run before changing fetch_events.py:  python3 scripts/test_geo.py
Every position bug the operator reported becomes a case here so it can never come back."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fetch_events as f
CASES = [
 # (headline, expect box (lat0, lat1, lon0, lon1) for the final point, must be flagged approximate?)
 ("أعلن المركز الإعلامي للقوات المسلحة اليمنية، السبت، أن الطيران الحربي شن 6 ضربات جوية استهدفت مواقع وشبكات اتصالات تابعة للحوثيين في جبل عقبة ثرة، شمال شرقي محافظة أبين.", (13.8, 14.3, 45.8, 46.4), True, dict(side='hou', alt_min=1500)),   # NE Abyan, inside Houthi ground, on a mountain
 ("مصادر يمنية: 6 ضربات جوية على مواقع لميليشيا الحوثي في جبل ثرة بين البيضاء وأبين", (13.7, 14.3, 45.5, 46.1), True, dict(side='hou', alt_min=1500)),                       # on the Bayda/Abyan border, Houthi ground, high
 ("غارات على مواقع الحوثيين في الحوبان بمحافظة تعز", (13.3, 13.8, 43.9, 44.4), False, {}),
]
bad = 0
for tx, (a, b, c, d), want_ax, ex in CASES:
    k = f.kind(tx); p = f.locate(tx, k)
    la, lo = f.finalize("t", p); ax = f.uncertainty(tx, p)
    ok = a <= la <= b and c <= lo <= d and bool(ax) == want_ax
    if ex.get('side'): ok = ok and f.side_at(lo, la) == ex['side']
    if ex.get('alt_min'): ok = ok and (f.alt_at(la, lo) or 0) >= ex['alt_min']
    bad += not ok
    print("OK  " if ok else "FAIL", p[0], la, lo, "approx=%s" % ax, "|", tx[:60])
sys.exit(1 if bad else 0)
