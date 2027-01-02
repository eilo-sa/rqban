#!/usr/bin/env python3
"""The Iran–Israel front draws a missile path only from the Home Front Command's record (early warning / sirens), never from a news text
(owner, 2 Jan 2027: a path was on the map while nothing was happening)."""
import os, re, sys
S = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'index.html'), encoding='utf-8').read()
def body(name):
    i = S.index('function ' + name + '(')
    return S[i:S.index('\nfunction ', i + 9)]
bad = [w for w in ('frLaunchNews', 'frFly', 'frArc') if w in S]
traj = body('frTraj')
calls = [m.start() for m in re.finditer(r'(?<!function )\b(?:frPath|frHead)\(', S)]
i0 = S.index(traj)
if any(not i0 <= p < i0 + len(traj) for p in calls): bad.append('a path drawn outside frTraj')
if re.search(r'frPool|FRB\b|ACT\[', traj): bad.append('frTraj reads the news')
if 'frWaves()' not in traj or 'PG.forEach' not in traj: bad.append('frTraj no longer reads the official record')
card = body('card')
if 'F=!!window.RQFRONT' not in card or "$('lvg').hidden=F" not in card: bad.append('the front card points to a room again')
if 'if(window.RQFRONT)return;' not in body('go'): bad.append('a room opens from the front')
if "FRVR=['palestine','iran','vital']" not in S: bad.append('the board forgets what is older than the tickers')
mk = S[S.index('const mk=k=>'):S.index('const side=(k,f,n)')]
if "${t?' lit':''}" not in mk or 'filter(x=>x.h&&x.t' not in mk or 'q.v' in mk: bad.append('a sector without a report is shown as a state')
# the map key (owner, 2 Jan 2027) lists what the map really draws: the icons come from the map's own set, and both buttons open it
g = body('frGuide') if 'function frGuide(' in S else ''
if 'frIconImg(' not in g or 'FRI.iran.EVK' not in g or 'FRI.palestine.EVK' not in g: bad.append('the map key no longer follows the icons of the map')
if S.count('class="frgd') < 2: bad.append('the map key has no button')
# the entry page says who may enter, above the code field (owner, 2 Jan 2027)
if not 0 < S.find('<b>الدخول للمصرح لهم فقط</b>') < S.find('id="gpw"'): bad.append('the entry page no longer says that entry is for authorised people only')
print('FAIL ' + '; '.join(bad) if bad else 'ok')
sys.exit(1 if bad else 0)
