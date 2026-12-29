"""Shared core for the @Erickdanielson9 X Map Kit templates.

House spec: 4:5 canvas 1620x2025, high-quality JPG < 5 MB, subtle @Erickdanielson9
signature, source footer, optional phone-feed preview, layout/bounds check.

Everything is drawn in *design pixels* (1620x2025 space) at 2x supersampling.
Templates are accelerators, never a cage: every color/font/size can be overridden
per spec via "theme", and an optional spec["decorate"] callback (Python API only)
gets the Canvas for fully custom drawing.
"""
import json, os, sys, math
from PIL import Image, ImageDraw, ImageFont

KIT = os.environ.get('X_MAP_KIT_DIR', os.path.dirname(os.path.abspath(__file__)) + '/')
TPL = os.path.dirname(os.path.abspath(__file__)) + '/'
DATA = os.path.join(os.environ.get('X_MAP_KIT_DATA_DIR', os.path.join(TPL, 'data')), '')
FONT_DIR = os.path.join(os.environ.get('X_MAP_KIT_FONT_DIR', os.path.join(TPL, 'fonts')), '')
AVATAR = os.environ.get('X_MAP_KIT_AVATAR', '')
S = 2                      # supersampling factor
CW, CH = 1620, 2025        # house canvas
HANDLE = '@Erickdanielson9'
MAX_BYTES = 5 * 1024 * 1024
MARGIN = 64

# ---------------------------------------------------------------- colors
def rgb(c):
    """'#RRGGBB', '#RGB', [r,g,b] or (r,g,b) -> (r,g,b)."""
    if c is None: return None
    if isinstance(c, (list, tuple)): return tuple(int(v) for v in c[:3])
    c = str(c).strip()
    if c.startswith('#'):
        h = c[1:]
        if len(h) == 3: h = ''.join(ch * 2 for ch in h)
        return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))
    raise ValueError('bad color %r (use #RRGGBB)' % c)

def mix(a, b, t):
    return tuple(int(round(a[i] * (1 - t) + b[i] * t)) for i in range(3))

def luminance(c):
    f = lambda v: (v / 255) ** 2.2
    return 0.2126 * f(c[0]) + 0.7152 * f(c[1]) + 0.0722 * f(c[2])

def contrast_text(bg, dark=(14, 17, 24), light=(244, 246, 248)):
    return dark if luminance(bg) > 0.35 else light

DEFAULT_THEME = {
    'bg': '#0B101B', 'panel': '#131924', 'panel_line': '#2E3848',
    'text': '#F4F6F8', 'muted': '#98A2B0', 'soft': '#C4CBD4', 'dim': '#687280',
    'accent': '#FBBF24', 'accent2': '#EF4444', 'good': '#22C55E', 'bar': '#64748B',
    'rule': '#26303F',
    'sea': '#04070D', 'land': '#1E2940', 'border': '#3C5074', 'coast': '#4E6A96',
    'font': 'Barlow', 'font_condensed': 'Barlow Condensed',
    'signature': HANDLE, 'signature_color': '#98A2B0',
}

class Theme(dict):
    def c(self, name, default=None):
        v = self.get(name, default)
        if v is None: v = DEFAULT_THEME.get(name)
        return rgb(v) if not isinstance(v, tuple) else v

def make_theme(spec):
    t = Theme(DEFAULT_THEME)
    t.update(spec.get('theme') or {})
    for k in ('bg', 'accent'):
        if k in spec: t[k] = spec[k]
    return t

# ---------------------------------------------------------------- fonts
_FONT_CACHE = {}
_FAMILIES = {
    'Barlow': 'Barlow/Barlow-',
    'Barlow Condensed': 'Barlow Condensed/BarlowCondensed-',
    'Barlow Semi Condensed': 'Barlow Semi Condensed/BarlowSemiCondensed-',
}
def font_path(family, weight):
    if family in _FAMILIES:
        return FONT_DIR + _FAMILIES[family] + weight + '.ttf'
    if family.endswith(('.ttf', '.otf')) and os.path.exists(family):
        return family   # direct font file path override
    base = FONT_DIR + family + '/' + family.replace(' ', '')
    for cand in (base + '-' + weight + '.ttf', base + '.ttf'):
        if os.path.exists(cand): return cand
    raise FileNotFoundError('font family not found: %s' % family)

def font(family, weight, size):
    key = (family, weight, round(size, 2))
    if key not in _FONT_CACHE:
        _FONT_CACHE[key] = ImageFont.truetype(font_path(family, weight), max(1, int(round(size * S))))
    return _FONT_CACHE[key]

# ---------------------------------------------------------------- canvas
class Canvas:
    """2x-supersampled drawing surface. All coordinates are design pixels."""
    def __init__(self, theme, w=CW, h=CH):
        self.theme = theme; self.w = w; self.h = h
        self.im = Image.new('RGB', (w * S, h * S), theme.c('bg'))
        self.d = ImageDraw.Draw(self.im)
        self.texts = []
        self.warnings = []
        self.family = theme.get('font', 'Barlow')
        self.cond = theme.get('font_condensed', 'Barlow Condensed')

    def F(self, weight, size, family=None):
        return font(family or self.family, weight, size)
    def FC(self, weight, size):
        return font(self.cond, weight, size)

    def tw(self, s, f, track=0):
        s = str(s)
        if track:
            return (sum(self.d.textlength(ch, font=f) for ch in s) + track * S * (len(s) - 1)) / S
        bb = self.d.textbbox((0, 0), s, font=f)
        return (bb[2] - bb[0]) / S

    # shapes
    def rect(self, x0, y0, x1, y1, fill=None, outline=None, width=1, radius=0):
        box = [x0 * S, y0 * S, x1 * S, y1 * S]
        if radius:
            self.d.rounded_rectangle(box, radius=radius * S, fill=fill, outline=outline, width=int(round(width * S)))
        else:
            self.d.rectangle(box, fill=fill, outline=outline, width=int(round(width * S)))
    def circle(self, cx, cy, r, fill=None, outline=None, width=1):
        self.d.ellipse([(cx - r) * S, (cy - r) * S, (cx + r) * S, (cy + r) * S], fill=fill, outline=outline, width=max(1, int(round(width * S))))
    def line(self, pts, fill, width=2, dash=None):
        P = [(x * S, y * S) for x, y in pts]
        if len(P) < 2: return
        if not dash:
            self.d.line(P, fill=fill, width=max(1, int(round(width * S))), joint='curve'); return
        on, off = dash[0] * S, dash[1] * S
        for (x0, y0), (x1, y1) in zip(P, P[1:]):
            L = math.hypot(x1 - x0, y1 - y0)
            if L == 0: continue
            t = 0.0
            while t < L:
                t2 = min(L, t + on)
                a = (x0 + (x1 - x0) * t / L, y0 + (y1 - y0) * t / L)
                b = (x0 + (x1 - x0) * t2 / L, y0 + (y1 - y0) * t2 / L)
                self.d.line([a, b], fill=fill, width=max(1, int(round(width * S))))
                t += on + off
    def polygon(self, pts, fill=None, outline=None, width=1):
        P = [(x * S, y * S) for x, y in pts]
        if len(P) >= 3:
            self.d.polygon(P, fill=fill, outline=outline, width=max(1, int(round(width * S))))

    # text
    def text(self, xy, s, f, fill=None, anchor='la', tag=None, track=0, record=True, box=None, stroke=0, stroke_fill=None):
        """Draw text; returns bbox in design px. box=(x0,y0,x1,y1) declares the container it must stay in."""
        s = str(s); x, y = xy
        if fill is None: fill = self.theme.c('text')
        sw = int(round(stroke * S))
        if track and s:
            widths = [self.d.textlength(ch, font=f) for ch in s]
            tot = sum(widths) + track * S * (len(s) - 1)
            sx = x * S
            if anchor[0] == 'm': sx -= tot / 2
            elif anchor[0] == 'r': sx -= tot
            left = sx; top = bot = None
            for ch, w in zip(s, widths):
                self.d.text((sx, y * S), ch, font=f, fill=fill, anchor='l' + anchor[1], stroke_width=sw, stroke_fill=stroke_fill)
                bb = self.d.textbbox((sx, y * S), ch, font=f, anchor='l' + anchor[1], stroke_width=sw)
                top = bb[1] if top is None else min(top, bb[1]); bot = bb[3] if bot is None else max(bot, bb[3])
                sx += w + track * S
            bb = (left, top, left + tot, bot)
        else:
            self.d.text((x * S, y * S), s, font=f, fill=fill, anchor=anchor, stroke_width=sw, stroke_fill=stroke_fill)
            bb = self.d.textbbox((x * S, y * S), s, font=f, anchor=anchor, stroke_width=sw)
        bb = tuple(v / S for v in bb)
        if record and s.strip():
            self.texts.append({'bb': bb, 'tag': tag or s[:40], 'box': box})
        return bb

    def runs(self, parts, x, y, gap=12, align='l', anchor_y='a', tag=''):
        """Horizontal run of (text, font, color). align l/m/r relative to x. Returns (left, right)."""
        parts = [p for p in parts if str(p[0]) != '']
        if not parts: return x, x
        tot = sum(self.tw(t, f) for t, f, c in parts) + gap * (len(parts) - 1)
        xx = x if align == 'l' else (x - tot / 2 if align == 'm' else x - tot)
        left = xx
        for (t, f, c) in parts:
            self.text((xx, y), t, f, fill=c, anchor='l' + anchor_y, tag='%s:%s' % (tag, str(t)[:14]))
            xx += self.tw(t, f) + gap
        return left, xx - gap

    # wrapping / fitting
    def wrap(self, s, f, maxw):
        out = []
        for para in str(s).split('\n'):
            cur = ''
            for w in para.split(' '):
                t = (cur + ' ' + w).strip()
                if self.tw(t, f) <= maxw or not cur: cur = t
                else: out.append(cur); cur = w
            out.append(cur)
        return out

    def fit(self, s, weight, size, maxw, maxh=None, min_size=None, max_lines=1, family=None, track=0, lh=1.15, tag=None):
        """Shrink font size until the (wrapped) text fits maxw x maxh within max_lines."""
        s = str(s); min_size = min_size or max(12, size * 0.45)
        sz = float(size)
        while True:
            f = self.F(weight, sz, family)
            lines = self.wrap(s, f, maxw) if max_lines > 1 else s.split('\n')
            widest = max(self.tw(l, f, track) for l in lines)
            line_h = sz * lh
            height = line_h * len(lines)
            ok = widest <= maxw and len(lines) <= max_lines and (maxh is None or height <= maxh)
            if ok or sz <= min_size:
                if not ok:
                    self.warnings.append('TEXT MAY OVERFLOW %s: %r at min size %d (needs %.0fpx wide, box %.0fpx, %d lines)' % (tag or '', s[:50], sz, widest, maxw, len(lines)))
                return dict(font=f, size=sz, lines=lines, line_h=line_h, width=widest, height=height, fits=ok)
            sz -= max(1.0, sz * 0.04)

    def fit_text(self, s, xy, weight, size, maxw, fill=None, anchor='la', max_lines=1, min_size=None,
                 family=None, track=0, lh=1.15, tag=None, box=None, maxh=None, stroke=0, stroke_fill=None):
        """Auto-fit + draw, multi-line aware. Vertical anchor applies to the block
        ('a' top, 'm' middle, 's' bottom). Returns bbox of the whole block."""
        r = self.fit(s, weight, size, maxw, maxh, min_size, max_lines, family, track, lh, tag)
        x, y = xy; f = r['font']
        ha = anchor[0]; va = anchor[1] if len(anchor) > 1 else 'a'
        n = len(r['lines']); total_h = r['line_h'] * n
        if va == 'm': top = y - total_h / 2
        elif va in 'sb': top = y - total_h
        else: top = y
        bbs = []
        for i, ln in enumerate(r['lines']):
            bbs.append(self.text((x, top + r['line_h'] * i), ln, f, fill=fill, anchor=ha + 'a',
                                 tag=(tag or str(s)[:30]) + ('' if n == 1 else '#%d' % i), track=track, box=box,
                                 stroke=stroke, stroke_fill=stroke_fill))
        return (min(b[0] for b in bbs), min(b[1] for b in bbs), max(b[2] for b in bbs), max(b[3] for b in bbs)), r

    # layout check
    def check(self, margin=28, verbose=True):
        bad = list(self.warnings)
        T = self.texts
        for i in range(len(T)):
            for j in range(i + 1, len(T)):
                a, b = T[i]['bb'], T[j]['bb']
                if a[0] < b[2] - 1 and b[0] < a[2] - 1 and a[1] < b[3] - 1 and b[1] < a[3] - 1:
                    bad.append('OVERLAP: %r <-> %r' % (T[i]['tag'], T[j]['tag']))
        for t in T:
            b = t['bb']
            if b[0] < margin or b[2] > self.w - margin or b[1] < margin * 0.6 or b[3] > self.h - margin * 0.5:
                bad.append('NEAR EDGE/CLIPPED: %r %s' % (t['tag'], tuple(round(v) for v in b)))
            if t['box']:
                x0, y0, x1, y1 = t['box']
                if b[0] < x0 - 1 or b[2] > x1 + 1 or b[1] < y0 - 1 or b[3] > y1 + 1:
                    bad.append('OUTSIDE BOX: %r %s not in %s' % (t['tag'], tuple(round(v) for v in b), tuple(round(v) for v in t['box'])))
        if verbose:
            if bad:
                print('LAYOUT CHECK: %d issue(s)' % len(bad))
                for m in bad: print('  !! ' + m)
            else:
                print('LAYOUT CHECK: OK (%d text items, no overlaps, no clipping)' % len(T))
        return bad

# ---------------------------------------------------------------- header / footer
def plain_text(value):
    if isinstance(value, str): return value
    return ''.join(p.get('text', '') if isinstance(p, dict) else str(p) for p in value)

def rich_parts(value, f, base_color, accent):
    """Title as string or list of strings / {text, color|accent:true} for colored words."""
    if isinstance(value, str): return [(value, f, base_color)]
    parts = []
    for p in value:
        if isinstance(p, dict):
            col = rgb(p['color']) if p.get('color') else (accent if p.get('accent') else base_color)
            parts.append((p.get('text', ''), f, col))
        else: parts.append((str(p), f, base_color))
    return parts

def draw_header(cv, spec, top=44, align=None):
    """Kicker + title + subtitle. Returns y where content can start."""
    th = cv.theme
    align = align or spec.get('header_align', 'center')
    L, R = MARGIN + 8, CW - MARGIN - 8
    y = top
    kicker = spec.get('kicker')
    if kicker:
        ks = spec.get('kicker_size', 36)
        r = cv.fit(str(kicker).upper(), 'SemiBold', ks, R - L - 110, family=cv.cond, track=6, tag='kicker')
        kc = rgb(spec['kicker_color']) if spec.get('kicker_color') else th.c('accent')
        if align == 'center':
            cv.text((CW / 2, y), str(kicker).upper(), r['font'], fill=kc, anchor='ma', track=6, tag='kicker')
        else:
            cv.rect(L, y + r['size'] * 0.45, L + 84, y + r['size'] * 0.45 + 8, fill=th.c('accent'))
            cv.text((L + 104, y), str(kicker).upper(), r['font'], fill=kc, anchor='la', track=5, tag='kicker')
        y += r['size'] * 1.45 + 10
    title = spec.get('title')
    if title:
        tsize = spec.get('title_size', 104)
        weight = spec.get('title_weight', 'ExtraBold')
        plain = plain_text(title)
        explicit = plain.split('\n')
        if len(explicit) > 1 and not isinstance(title, list):
            r = cv.fit(max(explicit, key=len), weight, tsize, R - L, min_size=tsize * 0.5, tag='title')
            lines = explicit
        else:
            r = cv.fit(plain, weight, tsize, R - L, min_size=tsize * 0.5, max_lines=spec.get('title_lines', 1) if isinstance(title, list) else spec.get('title_lines', 2), tag='title')
            lines = r['lines']
        f = r['font']; lh = r['size'] * 1.1
        for i, ln in enumerate(lines):
            yy = y + lh * i
            if isinstance(title, list):
                cv.runs(rich_parts(title, f, th.c('text'), th.c('accent2')), CW / 2 if align == 'center' else L, yy, gap=0,
                        align='m' if align == 'center' else 'l', tag='title')
            else:
                cv.text((CW / 2 if align == 'center' else L, yy), ln, f, fill=th.c('text'), anchor='ma' if align == 'center' else 'la', tag='title#%d' % i)
        y += lh * len(lines) + 4
    sub = spec.get('subtitle')
    if sub:
        ssize = spec.get('subtitle_size', 42)
        r = cv.fit(sub, 'Medium', ssize, R - L, min_size=ssize * 0.6, max_lines=spec.get('subtitle_lines', 2), tag='subtitle')
        sc = rgb(spec['subtitle_color']) if spec.get('subtitle_color') else th.c('soft')
        for i, ln in enumerate(r['lines']):
            cv.text((CW / 2 if align == 'center' else L, y + r['line_h'] * i), ln, r['font'], fill=sc, anchor='ma' if align == 'center' else 'la', tag='subtitle#%d' % i)
        y += r['line_h'] * len(r['lines'])
    return y + spec.get('header_gap', 26)

def draw_footer(cv, spec, y=None):
    """Source (left) + subtle signature (right)."""
    th = cv.theme
    y = spec.get('footer_y', y if y is not None else CH - 58)
    L, R = MARGIN + 8, CW - MARGIN - 8
    sig = spec.get('signature', th.get('signature', HANDLE))
    sig_w = 0
    if sig:
        fs = cv.F(spec.get('signature_weight', 'SemiBold'), spec.get('signature_size', 30))
        sig_w = cv.tw(sig, fs) + 44
        cv.text((R, y), sig, fs, fill=rgb(spec['signature_color']) if spec.get('signature_color') else th.c('signature_color'), anchor='ra', tag='signature')
    src = spec.get('source')
    if src:
        s = str(src)
        if spec.get('source_prefix') is not None: s = spec['source_prefix'] + s
        elif not s.lower().startswith('source'):
            s = ('Sources: ' if ('·' in s or ';' in s or ',' in s) else 'Source: ') + s
        r = cv.fit(s, 'Regular', spec.get('source_size', 28), R - L - sig_w, min_size=18, tag='source')
        cv.text((L, y + 2), r['lines'][0], r['font'], fill=rgb(spec['source_color']) if spec.get('source_color') else th.c('dim'), anchor='la', tag='source')
    return y

# ---------------------------------------------------------------- phone preview
def phone_preview(img_path, out, text='', name='Daniel Ericksen | The Map Info Guy', handle=HANDLE, scale=2):
    """Phone-feed mock of a single 4:5 image post in the X iPhone app (dark mode).
    Callable version of epstein_vote_2026-12-17/phone_mock.py. scale=2 keeps files small."""
    I = FONT_DIR + 'Inter/Inter-VariableFont_opsz,wght.ttf'
    k = scale
    def f(sz, w=400):
        ft = ImageFont.truetype(I, int(sz * k))
        try: ft.set_variation_by_axes([14 if sz < 20 else 32, w])
        except Exception: pass
        return ft
    SW, SH = int(393 * k), int(852 * k)
    u = k / 3.0   # original constants were 3x pixels
    cv = Image.new('RGB', (SW, SH), (0, 0, 0)); d = ImageDraw.Draw(cv)
    WH = (231, 233, 234); G = (113, 118, 123); LINE = (47, 51, 54)
    W1 = max(1, int(round(u)))
    d.text((96 * u, 62 * u), '10:41', font=f(17, 600), fill=WH)
    for i, h in enumerate([12, 18, 24, 30]):
        d.rounded_rectangle([960 * u + i * 18 * u, 92 * u - h * u, 972 * u + i * 18 * u, 92 * u], radius=3 * u, fill=WH)
    d.rounded_rectangle([1050 * u, 58 * u, 1128 * u, 94 * u], radius=10 * u, outline=WH, width=max(1, int(3 * u)))
    d.rounded_rectangle([1056 * u, 64 * u, 1110 * u, 88 * u], radius=6 * u, fill=WH)
    def circ(im, sz):
        im = im.resize((sz, sz), Image.LANCZOS); m = Image.new('L', (sz * 4, sz * 4), 0)
        ImageDraw.Draw(m).ellipse([0, 0, sz * 4 - 1, sz * 4 - 1], fill=255)
        return im, m.resize((sz, sz), Image.LANCZOS)
    try: av = Image.open(AVATAR).convert('RGB')
    except Exception: av = Image.new('RGB', (96, 96), (60, 70, 90))
    a, m = circ(av, int(96 * u)); cv.paste(a, (int(48 * u), int(150 * u)), m)
    d.text((SW / 2, 198 * u), 'X', font=f(30, 800), fill=WH, anchor='mm')
    ty = 300 * u
    d.text((SW * 0.25, ty + 40 * u), 'For you', font=f(15, 700), fill=WH, anchor='mm')
    d.text((SW * 0.75, ty + 40 * u), 'Following', font=f(15, 500), fill=G, anchor='mm')
    d.rounded_rectangle([SW * 0.25 - 90 * u, ty + 92 * u, SW * 0.25 + 90 * u, ty + 104 * u], radius=6 * u, fill=(29, 155, 240))
    d.line([0, ty + 106 * u, SW, ty + 106 * u], fill=LINE, width=max(1, int(2 * u)))
    py = ty + 140 * u
    a, m = circ(av, int(120 * u)); cv.paste(a, (int(48 * u), int(py)), m)
    x0 = 204 * u; fn = f(15, 700); fh = f(15, 400)
    hnd = ' ' + handle + ' · 1m'
    maxw = SW - 48 * u - x0 - 60 * u
    def tw(s, ft): b = d.textbbox((0, 0), s, font=ft); return b[2] - b[0]
    nm = name
    while tw(nm, fn) > maxw * 0.62: nm = nm[:-1]
    if nm != name: nm = nm.rstrip() + '…'
    d.text((x0, py), nm, font=fn, fill=WH)
    hx = x0 + tw(nm, fn); hd = hnd
    while tw(hd, fh) > maxw - (hx - x0): hd = hd[:-1]
    if hd != hnd: hd = hd.rstrip() + '…'
    d.text((hx, py), hd, font=fh, fill=G)
    d.text((SW - 60 * u, py + 6 * u), '···', font=f(15, 700), fill=G, anchor='ra')
    ft = f(15, 400); y = py + 62 * u; lines = []
    for para in (text or '').split('\n'):
        cur = ''
        for w in para.split(' '):
            t = (cur + ' ' + w).strip()
            if tw(t, ft) <= SW - x0 - 48 * u: cur = t
            else: lines.append(cur); cur = w
        lines.append(cur)
    for ln in lines:
        if ln: d.text((x0, y), ln, font=ft, fill=WH)
        y += 60 * u if ln else 30 * u
    if text: y += 24 * u
    im = Image.open(img_path).convert('RGB'); iw = int(SW - x0 - 48 * u); ih = int(iw * im.size[1] / im.size[0])
    im = im.resize((iw, ih), Image.LANCZOS)
    mk = Image.new('L', (iw, ih), 0); ImageDraw.Draw(mk).rounded_rectangle([0, 0, iw - 1, ih - 1], radius=int(48 * u), fill=255)
    cv.paste(im, (int(x0), int(y)), mk)
    d.rounded_rectangle([x0, y, x0 + iw - 1, y + ih - 1], radius=48 * u, outline=LINE, width=max(1, int(3 * u)))
    y += ih + 40 * u
    for i, lab in enumerate(['12', '48', '310', '41K']):
        d.text((x0 + i * int(iw / 4.3) + 60 * u, y), lab, font=f(13, 400), fill=G)
        d.ellipse([x0 + i * int(iw / 4.3), y + 6 * u, x0 + i * int(iw / 4.3) + 40 * u, y + 46 * u], outline=G, width=max(1, int(4 * u)))
    d.rectangle([0, SH - 250 * u, SW, SH], fill=(0, 0, 0)); d.line([0, SH - 250 * u, SW, SH - 250 * u], fill=LINE, width=max(1, int(2 * u)))
    for i in range(5):
        d.ellipse([SW * (i + 0.5) / 5 - 36 * u, SH - 200 * u, SW * (i + 0.5) / 5 + 36 * u, SH - 128 * u], outline=WH if i == 0 else G, width=max(1, int(6 * u)))
    d.rounded_rectangle([SW / 2 - 210 * u, SH - 34 * u, SW / 2 + 210 * u, SH - 22 * u], radius=6 * u, fill=WH)
    fr = Image.new('RGB', (int(SW + 60 * u), int(SH + 60 * u)), (28, 28, 30))
    mk = Image.new('L', (SW, SH), 0); ImageDraw.Draw(mk).rounded_rectangle([0, 0, SW - 1, SH - 1], radius=int(150 * u), fill=255)
    fr.paste(cv, (int(30 * u), int(30 * u)), mk)
    ImageDraw.Draw(fr).rounded_rectangle([SW / 2 + 30 * u - 190 * u, 48 * u, SW / 2 + 30 * u + 190 * u, 150 * u], radius=52 * u, fill=(0, 0, 0))
    if out.lower().endswith(('.jpg', '.jpeg')): fr.save(out, quality=90, subsampling=0)
    else: fr.save(out)
    return out

# ---------------------------------------------------------------- save + metadata
def resolve_out(spec, default_name, spec_path=None):
    out = spec.get('output') or default_name
    if str(out).endswith(('.jpg', '.jpeg', '.png')): out = os.path.splitext(out)[0]
    if not os.path.isabs(out):
        base = os.path.dirname(os.path.abspath(spec_path)) if spec_path else os.getcwd()
        out = os.path.join(base, out)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    return out

def save_jpg(im, path, quality=93):
    q = quality
    while True:
        im.save(path, 'JPEG', quality=q, subsampling=0, optimize=True)
        if os.path.getsize(path) < MAX_BYTES or q <= 70: break
        q -= 4
    return q

def finish(cv, spec, default_name, spec_path=None, template=''):
    """Downsample, save JPG (+ optional PNG), layout check, phone preview, metadata JSON."""
    fin = cv.im.resize((cv.w, cv.h), Image.LANCZOS)
    out = resolve_out(spec, default_name, spec_path)
    jpg = out + '.jpg'
    q = save_jpg(fin, jpg, spec.get('quality', 93))
    png = None
    if spec.get('png'):
        png = out + '.png'; fin.save(png)
    issues = cv.check() if spec.get('check', True) else []
    if issues and spec.get('strict'):
        raise SystemExit('strict mode: layout issues found, see above')
    phone = None
    if spec.get('phone', True):
        phone = out + '_phone.jpg'
        phone_preview(jpg, phone, spec.get('phone_text', ''))
    size = os.path.getsize(jpg)
    meta = {
        'template': template, 'jpg': jpg, 'width': fin.size[0], 'height': fin.size[1],
        'bytes': size, 'kb': round(size / 1024, 1), 'mb': round(size / 1024 / 1024, 3),
        'under_5mb': size < MAX_BYTES, 'jpeg_quality': q, 'png': png, 'phone': phone,
        'layout_ok': not issues, 'layout_issues': issues,
        'suggested_library_name': os.path.basename(jpg),
    }
    with open(out + '.meta.json', 'w') as fh: json.dump(meta, fh, indent=2)
    meta['metadata'] = out + '.meta.json'
    print('saved %s  %dx%d  %.0f KB  q=%d' % (jpg, fin.size[0], fin.size[1], size / 1024, q))
    if phone: print('phone %s' % phone)
    print('metadata %s' % meta['metadata'])
    return meta

def load_spec(path):
    with open(path) as fh: return json.load(fh)

def cli_main(render_fn, argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if not argv or argv[0] in ('-h', '--help'):
        print('usage: python3 %s spec.json [--out PATH] [--no-phone] [--png] [--strict]' % os.path.basename(sys.argv[0])); return
    spec = load_spec(argv[0]); sp = argv[0]
    if '--out' in argv: spec['output'] = os.path.abspath(argv[argv.index('--out') + 1])
    if '--no-phone' in argv: spec['phone'] = False
    if '--png' in argv: spec['png'] = True
    if '--strict' in argv: spec['strict'] = True
    meta = render_fn(spec, spec_path=sp)
    print(json.dumps(meta, indent=2))
    return meta
