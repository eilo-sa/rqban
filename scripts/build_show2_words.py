"""Show 2 pixel lettering (8-bit), drawn from GNU Unifont bitmaps (scripts/show2_unifont.hex).

Builds, in countries/yemen/show2/:
  words.json  - the fixed show words, already joined right-to-left, as pixel SVG. No font shaping
                happens on the phone, so every device (iPhone included) shows the same joined words.
  pix8.woff2  - a small pixel font of the same bitmaps, used only for the scramble effect before
                each word settles (loose letters, digits, blocks).
Letters are emboldened one pixel to the right and every pixel is a square with a thin gap, for the
8-bit look. Run after changing a word:
    pip install fonttools brotli && python3 scripts/build_show2_words.py
Unifont: dual license SIL OFL 1.1 / GNU GPL 2+ with the font embedding exception (see show2/LICENSE-Unifont.txt).
"""
import json, os, unicodedata
from fontTools.fontBuilder import FontBuilder
from fontTools.pens.ttGlyphPen import TTGlyphPen

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'countries', 'yemen', 'show2')
WORDS = ['آمنة', 'بفضل', 'الله', 'مطمئنة', 'ودونها', 'رجال', 'للخير نخلة', 'وللشر سيفين']
SCRAMBLE = 'ابتثجحخدذرزسشصضطظعغفقكلمنهوي█▓▒░٠١٢٣٤٥٦٧٨٩'
ROWS, BASE = 16, 14          # 16 pixel rows; rows 0-13 sit above the baseline, 14-15 below
U, SQ = 8, 7                 # SVG units per pixel, and the drawn square (the rest is the gap)
SPACE = 6                    # pixel columns between two words inside one entry

HEX = {}
for ln in open(os.path.join(ROOT, 'scripts', 'show2_unifont.hex'), encoding='ascii'):
    if ln.strip() and not ln.startswith('#'):
        c, h = ln.strip().split(':'); HEX[int(c, 16)] = h

def bitmap(cp):
    """columns x rows of 0/1, emboldened one pixel to the right"""
    h = HEX[cp]; n = len(h) // ROWS; w = n * 4
    rows = [int(h[r * n:(r + 1) * n], 16) for r in range(ROWS)]
    rows = [r | (r >> 1) for r in rows]
    return [[(rows[y] >> (w - 1 - x)) & 1 for y in range(ROWS)] for x in range(w)]

# Arabic contextual forms, read from Unicode's own decomposition of the presentation forms
FORMS = {}
for cp in range(0xFE70, 0xFF00):
    d = unicodedata.decomposition(chr(cp))
    if d.startswith('<'):
        tag, *rest = d.split(); FORMS[(tuple(int(x, 16) for x in rest), tag.strip('<>'))] = cp
def joins_left(ch):  # dual-joining letters connect to the following letter
    return ((ord(ch),), 'initial') in FORMS

def shape(word):
    """logical Arabic text -> presentation-form code points, still in logical order"""
    out, s, i = [], list(word), 0
    while i < len(s):
        ch = s[i]
        if ch == ' ':
            out.append(None); i += 1; continue
        prev = i > 0 and s[i - 1] != ' ' and joins_left(s[i - 1])
        if ch == 'ل' and i + 1 < len(s) and s[i + 1] in 'اآأإ':   # lam-alef ligature
            out.append(FORMS[((0x644, ord(s[i + 1])), 'final' if prev else 'isolated')]); i += 2; continue
        nxt = i + 1 < len(s) and s[i + 1] != ' ' and joins_left(ch)
        form = 'medial' if prev and nxt else 'final' if prev else 'initial' if nxt else 'isolated'
        out.append(FORMS.get(((ord(ch),), form)) or FORMS.get(((ord(ch),), 'isolated')) or ord(ch)); i += 1
    return out

def word_svg(word):
    cols = []
    for cp in reversed(shape(word)):        # right-to-left: the last letter is drawn first, at the left
        cols += [[0] * ROWS] * SPACE if cp is None else bitmap(cp)
    path = ''.join(f'M{x * U} {(y - BASE) * U}h{SQ}v{SQ}h-{SQ}z'
                   for x, col in enumerate(cols) for y, v in enumerate(col) if v)
    W = len(cols)
    return {'w': round(W / ROWS, 4), 'h': 1, 'b': round((ROWS - BASE) / ROWS, 4),
            'svg': f'<svg class="sv" viewBox="0 {-BASE * U} {W * U} {ROWS * U}" aria-hidden="true"><path d="{path}"/></svg>'}

words = {w: word_svg(w) for w in WORDS}
with open(os.path.join(OUT, 'words.json'), 'w', encoding='utf-8') as f:
    json.dump(words, f, ensure_ascii=False, separators=(',', ':'))

# the scramble font: same pixels, 1 em = 16 rows
EM = 1024; PX = EM // ROWS; G = round(PX * SQ / U)
chars = sorted({ord(c) for c in SCRAMBLE} | set(range(0x20, 0x7F)))
order, glyphs, metrics, cmap = ['.notdef'], {}, {}, {}
pen = TTGlyphPen(None); glyphs['.notdef'] = pen.glyph(); metrics['.notdef'] = (EM // 2, 0)
for cp in chars:
    if cp not in HEX: continue
    name = 'u%04X' % cp; bm = bitmap(cp); pen = TTGlyphPen(None)
    for x, col in enumerate(bm):
        for y, v in enumerate(col):
            if v:
                x0, y1 = x * PX, (BASE - y) * PX
                pen.moveTo((x0, y1)); pen.lineTo((x0 + G, y1)); pen.lineTo((x0 + G, y1 - G)); pen.lineTo((x0, y1 - G)); pen.closePath()
    order.append(name); glyphs[name] = pen.glyph(); metrics[name] = (len(bm) * PX, 0); cmap[cp] = name
fb = FontBuilder(EM, isTTF=True)
fb.setupGlyphOrder(order); fb.setupCharacterMap(cmap); fb.setupGlyf(glyphs)
for n, g in glyphs.items():
    g.recalcBounds(fb.font['glyf'])
fb.setupHorizontalMetrics({n: (metrics[n][0], getattr(glyphs[n], 'xMin', 0)) for n in order})
fb.setupHorizontalHeader(ascent=BASE * PX, descent=-(ROWS - BASE) * PX)
fb.setupNameTable({'familyName': 'S2Pix', 'styleName': 'Regular',
                   'copyright': 'Pixels from GNU Unifont (C) 1998-2023 Roman Czyborra, Paul Hardy, et al.',
                   'licenseDescription': 'SIL Open Font License 1.1 / GNU GPL 2+ with font embedding exception'})
fb.setupOS2(sTypoAscender=BASE * PX, sTypoDescender=-(ROWS - BASE) * PX, usWinAscent=BASE * PX, usWinDescent=(ROWS - BASE) * PX)
fb.setupPost()
fb.font.flavor = 'woff2'
fb.save(os.path.join(OUT, 'pix8.woff2'))
for n in ('words.json', 'pix8.woff2'):
    print(n, os.path.getsize(os.path.join(OUT, n)), 'bytes')
