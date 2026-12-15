"""Pre-shapes the fixed Show 2 words with the pixel font into SVG paths (show2/words.json).

Why: Safari/iOS does not apply this font's Arabic joining and mark positioning, so letters
came apart on iPhones. Shaping here (HarfBuzz) and shipping outlines makes every device
show exactly the same joined words. Run after changing the words or the font:
    pip install fonttools brotli uharfbuzz && python3 scripts/build_show2_words.py
"""
import io, json, os
import uharfbuzz as hb
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont
from fontTools.pens.recordingPen import DecomposingRecordingPen

HERE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'countries', 'yemen', 'show2')
WORDS = ['آمنة', 'بفضل', 'الله', 'مطمئنة', 'ودونها', 'رجال', 'للخير نخلة', 'وللشر سيفين']
AXES = {'wght': 800, 'ELSH': 2, 'ELGR': 1}

vf = TTFont(os.path.join(HERE, 'pix-ar.woff2'))
st = instantiateVariableFont(vf, AXES)
st.flavor = None
buf = io.BytesIO(); st.save(buf); data = buf.getvalue()
face = hb.Face(data); font = hb.Font(face)
upm = st['head'].unitsPerEm
asc, desc = st['hhea'].ascent, st['hhea'].descent  # desc is negative
gs = st.getGlyphSet(); order = st.getGlyphOrder()
out = {}
for w in WORDS:
    b = hb.Buffer(); b.add_str(w); b.guess_segment_properties()
    b.direction = 'rtl'
    hb.shape(font, b, {'kern': True, 'liga': True})
    x = 0; parts = []
    for info, pos in zip(b.glyph_infos, b.glyph_positions):
        g = order[info.codepoint]
        pen = DecomposingRecordingPen(gs); gs[g].draw(pen)
        # every element of this font is one square "pixel": keep each contour as its bounding box
        pts = []
        for op, args in pen.value + [('closePath', ())]:
            if op in ('closePath', 'endPath'):
                if pts:
                    xs = [p[0] for p in pts]; ys = [p[1] for p in pts]
                    x0 = round(x + pos.x_offset + min(xs)); x1 = round(x + pos.x_offset + max(xs))
                    y0 = round(-(pos.y_offset + max(ys))); y1 = round(-(pos.y_offset + min(ys)))
                    if x1 > x0 and y1 > y0: parts.append(f'M{x0} {y0}h{x1-x0}v{y1-y0}h{x0-x1}z')
                pts = []
            else:
                pts.extend(args)
        x += pos.x_advance
    W, H = x, asc - desc
    out[w] = {'w': round(W / upm, 4), 'h': round(H / upm, 4), 'b': round(-desc / upm, 4),
              'svg': f'<svg class="sv" viewBox="0 {-asc} {W} {H}" aria-hidden="true"><path d="{''.join(parts)}"/></svg>'}
with open(os.path.join(HERE, 'words.json'), 'w', encoding='utf-8') as f:
    json.dump(out, f, ensure_ascii=False, separators=(',', ':'))
print('words.json', os.path.getsize(os.path.join(HERE, 'words.json')), 'bytes,', len(out), 'words')
