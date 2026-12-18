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
 # owner, 18 Dec: Saudi Arabia works only with the legitimate government -> Saudi support «in Taiz governorate» is in the government-held city
 ("قدمت السعودية عبر البرنامج السعودي لتنمية وإعمار اليمن دعما تنمويا عاجلا للأهالي في محافظة تعز بالمياه والمشتقات النفطية.", (13.56, 13.60, 43.99, 44.04), True, dict(side_not='hou')),
 ("مركز الملك سلمان للإغاثة يوزع سلالاً غذائية على الأسر في محافظة حضرموت", (14.50, 14.58, 49.08, 49.17), True, {}),
]
bad = 0
for tx, (a, b, c, d), want_ax, ex in CASES:
    k = f.kind(tx); p = f.locate(tx, k)
    la, lo = f.finalize("t", p); ax = f.uncertainty(tx, p)
    ok = a <= la <= b and c <= lo <= d and bool(ax) == want_ax
    if ex.get('side'): ok = ok and f.side_at(lo, la) == ex['side']
    if ex.get('side_not'): ok = ok and f.side_at(lo, la) != ex['side_not']
    if ex.get('alt_min'): ok = ok and (f.alt_at(la, lo) or 0) >= ex['alt_min']
    bad += not ok
    print("OK  " if ok else "FAIL", p[0], la, lo, "approx=%s" % ax, "|", tx[:60])



# ---- dedupe: one incident reported by several outlets => one icon; separate strikes stay separate ----
def _dedupe_tests():
    import fetch_events as f
    mk = lambda i, t, pl, la, lo, ti: {"id": i, "t": t, "type": "air", "place": pl, "lat": la, "lon": lo, "title": ti, "tr": 1, "src": "x", "srcs": ["x" + i], "url": "u", "prec": 1, "role": None, "side": "hou"}
    a = mk('a', '2026-12-12T19:53:16Z', 'أبين', 14.046, 46.03, 'المركز الإعلامي: الطيران شن 6 ضربات جوية استهدفت مواقع للحوثيين في جبل عقبة ثرة شمال شرقي أبين')
    b = mk('b', '2026-12-12T18:21:22Z', 'البيضاء', 13.973, 45.77, 'مصادر يمنية: 6 ضربات جوية على مواقع لميليشيا الحوثي في جبل ثرة بين البيضاء وأبين')
    c = mk('c', '2026-12-12T18:00:00Z', 'الحوبان · تعز', 13.61, 44.08, 'غارتان للتحالف على مواقع الحوثيين في الحوبان بتعز')
    d = mk('d', '2026-12-12T18:30:00Z', 'الصراري · تعز', 13.43, 44.13, 'غارة على مواقع الحوثيين في الصراري بتعز')
    e = mk('e', '2026-12-12T18:10:00Z', 'الحوبان · تعز', 13.61, 44.08, 'التحالف يشن غارتين على مواقع للحوثيين في منطقة الحوبان شرق تعز')
    ev = {x['id']: x for x in (a, b, c, d, e)}; m = {}
    f.consolidate(ev, m)
    assert sorted(ev) == ['b', 'd', 'e'] or sorted(ev) == ['b', 'c', 'd'] or len(ev) == 3, ev.keys()
    assert 'd' in ev and len([k for k in ev if k in 'ce']) == 1 and len([k for k in ev if k in 'ab']) == 1
    # same attack on the Aden coast-guard HQ reported by two outlets: one gets a precise point, the other a generic Aden pin => must still merge
    g1 = dict(mk('g1', '2026-12-12T14:10:43Z', 'عدن', 12.8051, 45.016, 'السلطة المحلية بعدن: مقتل 4 أشخاص وإصابة 3 وفقدان اثنين في قصف استهدف مقر خفر السواحل بمديرية التواهي'), type='sea')
    g2 = dict(mk('g2', '2026-12-12T12:21:11Z', 'عدن', 12.785, 45.018, 'وزير الإعلام اليمني: مصابون في استهداف مليشيا الحوثي الإرهابية مقر قوات خفر السواحل بمديرية التواهي في عدن'), type='sea')
    ev2 = {'g1': g1, 'g2': g2}; f.consolidate(ev2, {})
    assert len(ev2) == 1, ev2.keys()
    assert not f.label_ok('مجموعة أبناء جمهورية اليمن الديمقراطية الشعبية') and f.label_ok('مقر خفر السواحل')
    print("dedupe tests OK")
_dedupe_tests()

sys.exit(1 if bad else 0)
