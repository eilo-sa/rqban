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
# what is written on the maps reads in the day theme (owner, 2 Jan 2027: some names did not show after the switch)
CV = {}
for p in [os.path.join(ROOT, 'index.html')] + sorted(glob.glob(os.path.join(ROOT, 'countries', '*', 'index.html'))):
    s = open(p, encoding='utf-8').read(); n = os.path.relpath(p, ROOT)
    m = re.search(r"var CP=CanvasRenderingContext2D\.prototype,fs=Object.*?var GA=", s, re.S); CV.setdefault(m.group(0) if m else '', []).append(n)
    if 'html[data-theme=day] .lg text{fill-opacity:1!important}' not in s: bad.append(n + ': region names are faint in the day theme')
    if n != 'index.html' and 'path.bd{fill:#07120d}' not in s: bad.append(n + ': the key icons have no fill of their own and stay black in the day theme')
if len(CV) != 1 or '' in CV or 'strokeText' not in list(CV)[0]: bad.append('names drawn on the map are not written in full ink in the day theme: %s' % list(CV.values()))
I = open(os.path.join(ROOT, 'index.html'), encoding='utf-8').read()
# the front's time strip: a touch never leaves the live view, being away from live is always announced, and a new alert brings it back
for w, k in (("a touch on the time strip leaves the live view", "if(!FRTL.t&&e.pointerType!=='mouse'){drag='pk'"), ('no «not live» bar', "'لست على المباشر<small>'"), ('no automatic return to live', 'Date.now()-FRTL.at>FRBACK)frLive('),
             ('a new alert does not bring the live view back', 'if(window.RQFRONT&&FRTL.t&&((old&&SIR.alerts.some(')):
    if k not in I: bad.append('front: ' + w)
if len(B) != 1 or '' in B: bad.append('the pages do not share the same switch: %s' % list(B.values()))
if 'transition:{duration:0,delay:0}' not in open(os.path.join(ROOT, 'index.html'), encoding='utf-8').read(): bad.append('the front map fades between themes and can freeze half-way')
print('FAIL ' + '; '.join(bad) if bad else 'ok'); sys.exit(1 if bad else 0)
