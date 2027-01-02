"""The front's state cells never say the opposite of their source (owner, 2 Jan 2027: «لم يُرصد ارتفاع في مستويات الإشعاع» was shown as «رصد تسرب»).
Runs the page's own reader on real headlines when node is there; the rules themselves are checked in every case."""
import os, re, json, shutil, subprocess, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
S = open(os.path.join(ROOT, 'index.html'), encoding='utf-8').read(); bad = []
if S.count('h=frBare(h);') < 2: bad.append('the readers do not drop vowel marks before reading a headline')
if 'رصد تسرب' in S: bad.append('a cell states a radiation leak in our own words')
if "if(FRX_NEG.test(h))return {st:'o'" not in S: bad.append('a denial no longer rules a leak out')
# fixed cells (owner, 2 Jan 2027): a lamp only, never a sentence of ours; the drawer shows the source's own words
m = re.search(r'const mk=k=>`<div class="mk.*?</div>`;', S, re.S)
if not m or 'q.v' in m.group(0): bad.append('a fixed cell writes a conclusion of ours')
elif "x.st!=='o'&&x.st!=='n'" not in m.group(0): bad.append('a denial lights the lamp of a cell')
if 'بلا أي إضافة من المنصة' not in S: bad.append('the drawer no longer says that the words are the sources\' own')
i, j = S.find('const FRV={'), S.find('function frVit(side,k)'); a, b = S.find("const FRX_K="), S.find('function frX(side,k)')
if min(i, j, a, b) < 0: bad.append('the readers were not found')
elif shutil.which('node'):
    DENY = ['وكالة الطاقة الذرية: لم يُرصد ارتفاع في مستويات الإشعاع خارج منشأة فوردو بحسب سلطات إيران', 'الوكالة الدولية للطاقة الذرية: لم يُرصد ارتفاع في مستويات الإشعاع بعد استهداف منشأة فوردو',
            'الوكالة الذرية: لا مخاوف من تلوث إشعاعي بعد هجوم فوردو', 'منظمة الطاقة الذرية الإيرانية: تقييماتنا تفيد بأنه لا خطر لتلوث إشعاعي بمحيط منشأة فوردو',
            'وكالة الطاقة الذرية الإيرانية: لا خطر من تسرب إشعاعات عقب الضربات على مجمع فوردو النووي', 'الطاقة الذرية: إيران أبلغتنا بتعرض "فوردو النووية" لهجمات لا ارتفاع بمستويات الإشعاع في منشأة فوردو',
            'الوكالة الدولية للطاقة الذرية: عدم تسجيل أي زيادة في الإشعاع', 'الكويت: لم نرصد أي ارتفاع في مستويات الإشعاع', 'إيران: مستويات الإشعاع طبيعية', 'السعودية تنفي رصد تسرب إشعاعي من إيران',
            'مصادر: رصد تسرب إشعاعي في فوردو', 'خبراء يحذرون من ارتفاع الإشعاع في إيران']
    YES = ['الوكالة الدولية للطاقة الذرية: رصد تسرب إشعاعي في منشأة فوردو', 'الوكالة الدولية للطاقة الذرية: تسجيل ارتفاع في مستويات الإشعاع قرب نطنز']
    frv = S[i:j]; k = S.rfind('const FRVW', 0, i); pre = S[k:i] if k >= 0 else ''
    atk = re.search(r'FR_ATK=(/.*?/[gimsuy]*)[,;]', S)
    js = (('const FR_ATK=%s;\n' % atk.group(1)) if atk and 'FR_ATK=' not in pre + frv else '') + pre + frv + '\n' + S[a:b] + '\nconst D=%s,Y=%s;const o=[];for(const h of D)for(const s of ["ir","il"])for(const c of [h,frBare(h)]){const r=frXOne(s,"rad",c,"iran");if(r&&r.st==="d")o.push("denial read as a leak: "+h)}for(const h of Y){const r=frXOne("ir","rad",h,"iran");if(!r||r.st!=="d"||!r.who)o.push("a named report is lost or has no name: "+h)}{const r=frXOne("ir","lead","المتحدث باسم البيت الأبيض: معلوماتنا تظهر أن الحرس الثوري الإيراني يدبّر مؤامرات لاغتيال مسؤولين","iran");if(r)o.push("an alleged plot read as a killing")}console.log(JSON.stringify(o))' % (json.dumps(DENY, ensure_ascii=False), json.dumps(YES, ensure_ascii=False))
    r = subprocess.run(['node', '-e', js], capture_output=True, text=True, timeout=30)
    if r.returncode: bad.append('reader did not run: ' + r.stderr.strip()[-300:])
    else: bad += json.loads(r.stdout)
print('\n'.join(bad) if bad else 'ok'); sys.exit(1 if bad else 0)
