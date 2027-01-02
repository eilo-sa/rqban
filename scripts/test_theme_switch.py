#!/usr/bin/env python3
"""Switching day/night never touches the page's own style sheets (owner, 2 Jan 2027: the page lost its layout after a switch). A sheet that was still arriving had been
copied half-way and the half copy was written back at every switch. Each sheet keeps its text for good; a day twin beside it is switched on or off."""
import glob, os, re, sys
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'); bad = []; B = {}
for p in [os.path.join(ROOT, 'index.html')] + sorted(glob.glob(os.path.join(ROOT, 'countries', '*', 'index.html'))):
    s = open(p, encoding='utf-8').read(); n = os.path.relpath(p, ROOT)
    if 'window.rqTheme=function' not in s: bad.append(n + ': no theme code'); continue
    i = s.index('window.rqTheme=function'); a = s.rindex('<script', 0, i); t = s[a:s.index('</script>', i)]
    for w in set(re.findall(r'([\w.\[\]]+)\.(?:textContent|innerHTML|innerText)\s*=(?!=)', t)) - {'x', 'T.e'}: bad.append(n + ': the theme code writes into ' + w)
    if 'SAVE' in t or 'replaceSync' in t: bad.append(n + ': sheets are saved and written back')
    if "DOMContentLoaded',function(){twins()" not in t: bad.append(n + ': sheets are not read again once the page has fully arrived')
    m = re.search(r'function twin\(st\).*?function observe\(on\).*?attributeFilter:ATTR\}\)\}', t, re.S); B.setdefault(m.group(0) if m else '', []).append(n)
if len(B) != 1 or '' in B: bad.append('the pages do not share the same switch: %s' % list(B.values()))
if 'transition:{duration:0,delay:0}' not in open(os.path.join(ROOT, 'index.html'), encoding='utf-8').read(): bad.append('the front map fades between themes and can freeze half-way')
print('FAIL ' + '; '.join(bad) if bad else 'ok'); sys.exit(1 if bad else 0)
