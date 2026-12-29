"""Template 1: Dark geopolitical / regional map for @Erickdanielson9.

Usage:  python3 dark_geo_map.py spec.json [--out PATH] [--no-phone] [--png] [--strict]
Python: from dark_geo_map import render; meta = render(spec)

Natural Earth GeoJSON in ./data (or X_MAP_KIT_DATA_DIR; no geopandas needed; PIL draws polygons).
See README.md for the JSON schema.
"""
import json, math, os, sys, pickle
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from PIL import Image, ImageDraw, ImageFilter, ImageChops
import core
from core import rgb, mix, S, CW, CH

CACHE = os.path.join(os.path.dirname(os.path.abspath(__file__)), '.cache')

# ---------------------------------------------------------------- data
def _load(name):
    """Load GeoJSON, cached as pickle keyed by mtime for faster repeat renders."""
    src = core.DATA + name
    os.makedirs(CACHE, exist_ok=True)
    pk = os.path.join(CACHE, name + '.pkl')
    if os.path.exists(pk) and os.path.getmtime(pk) >= os.path.getmtime(src):
        try:
            with open(pk, 'rb') as fh: return pickle.load(fh)
        except Exception: pass
    with open(src) as fh: feats = json.load(fh)['features']
    try:
        with open(pk, 'wb') as fh: pickle.dump(feats, fh)
    except Exception: pass
    return feats

def polys(geom):
    if geom is None: return []
    if geom['type'] == 'Polygon': return [geom['coordinates']]
    if geom['type'] == 'MultiPolygon': return geom['coordinates']
    if geom['type'] == 'GeometryCollection':
        out = []
        for g in geom['geometries']: out += polys(g)
        return out
    return []

def _match_country(feat, key):
    p = feat['properties']; k = str(key).strip().lower()
    for f in ('ADMIN', 'NAME', 'NAME_LONG', 'SOVEREIGNT', 'GEOUNIT', 'BRK_NAME', 'FORMAL_EN', 'NAME_SORT'):
        if p.get(f) and str(p[f]).lower() == k: return True
    if len(k) == 3:
        for f in ('ISO_A3', 'ISO_A3_EH', 'ADM0_A3', 'ADM0_A3_US', 'SOV_A3'):
            if p.get(f) and str(p[f]).lower() == k: return True
    if len(k) == 2:
        for f in ('ISO_A2', 'ISO_A2_EH', 'POSTAL'):
            if p.get(f) and str(p[f]).lower() == k: return True
    return False

def _match_state(feat, key, country=None):
    p = feat['properties']; k = str(key).strip().lower()
    if country and str(p.get('admin', '')).lower() != country.lower() and str(p.get('adm0_a3', '')).lower() != country.lower():
        return False
    for f in ('name', 'name_en', 'gn_name', 'iso_3166_2', 'postal'):
        if p.get(f) and str(p[f]).lower() == k: return True
    return False

# ---------------------------------------------------------------- projections
def equal_earth(lon, lat):
    A1, A2, A3, A4 = 1.340264, -0.081106, 0.000893, 0.003796; M = math.sqrt(3) / 2
    lam = math.radians(lon); th = math.asin(M * math.sin(math.radians(max(-90, min(90, lat)))))
    x = 2 * math.sqrt(3) * lam * math.cos(th) / (3 * (9 * A4 * th ** 8 + 7 * A3 * th ** 6 + 3 * A2 * th ** 2 + A1))
    y = A4 * th ** 9 + A3 * th ** 7 + A2 * th ** 3 + A1 * th
    return x, y

def merc_y(lat):
    lat = max(-85.0, min(85.0, lat))
    return math.log(math.tan(math.pi / 4 + math.radians(lat) / 2))

class Proj:
    """Maps lon/lat -> design px inside rect. kind: 'world' (Equal Earth) or 'regional' (Mercator / equirect)."""
    def __init__(self, rect, kind, **kw):
        self.rect = rect; self.kind = kind
        x0, y0, x1, y1 = rect
        if kind == 'world':
            lat1 = kw.get('lat1', 84); lat0 = kw.get('lat0', -58)
            self.lon_c = kw.get('lon_c', 0)
            ex = equal_earth(180, 0)[0]
            yt = equal_earth(0, lat1)[1]; yb = equal_earth(0, lat0)[1]
            kx = (x1 - x0) / (2 * ex); ky = (y1 - y0) / (yt - yb)
            self.k = min(kx, ky)
            self.cx = (x0 + x1) / 2; self.cy = (y0 + y1) / 2; self.ymid = (yt + yb) / 2
        else:
            lon0, lat0, lon1, lat1 = kw['bbox']
            self.lon_c = (lon0 + lon1) / 2
            self.merc = kw.get('merc', True)
            if self.merc:
                top, bot = merc_y(lat1), merc_y(lat0)
                span_x = math.radians(lon1 - lon0); span_y = top - bot
            else:
                self.cosl = math.cos(math.radians((lat0 + lat1) / 2))
                top, bot = lat1, lat0
                span_x = (lon1 - lon0) * self.cosl; span_y = lat1 - lat0
            self.top = top
            fit = kw.get('fit', 'cover')
            kx = (x1 - x0) / span_x; ky = (y1 - y0) / span_y
            self.k = max(kx, ky) if fit == 'cover' else min(kx, ky)
            # center the bbox in the rect
            self.cx = (x0 + x1) / 2
            self.cy = (y0 + y1) / 2
            self.ymid = (top + bot) / 2
    def _dlon(self, lon):
        d = lon - self.lon_c
        if getattr(self, 'nowrap', False): return d
        while d > 180: d -= 360
        while d < -180: d += 360
        return d
    def P(self, lon, lat):
        if self.kind == 'world':
            X, Y = equal_earth(self._dlon(lon), lat)
            return (self.cx + X * self.k, self.cy + (self.ymid - Y) * self.k)
        dl = self._dlon(lon)
        if self.merc:
            return (self.cx + math.radians(dl) * self.k, self.cy + (self.ymid - merc_y(lat)) * self.k)
        return (self.cx + dl * self.cosl * self.k, self.cy + (self.ymid - lat) * self.k)

# ---------------------------------------------------------------- drawing helpers
def unwrap(ring):
    """Make longitudes continuous so a ring crossing the antimeridian doesn't jump 360 degrees."""
    out = [list(ring[0][:2])]; off = 0.0
    for pt in ring[1:]:
        lon = pt[0] + off
        prev = out[-1][0]
        while lon - prev > 180: lon -= 360; off -= 360
        while lon - prev < -180: lon += 360; off += 360
        out.append([lon, pt[1]])
    return out

def _ring_px(proj, ring):
    u = unwrap(ring)
    proj.nowrap = True
    try: pts = [proj.P(lon, lat) for lon, lat in u]
    finally: proj.nowrap = False
    return pts, u

def _lon_span_px(proj):
    proj.nowrap = True
    try: return proj.P(proj.lon_c + 180, 0)[0] - proj.P(proj.lon_c - 180, 0)[0]
    finally: proj.nowrap = False

def draw_polys(draw, proj, plist, fill=255, hole=0, dx=0.0):
    """Draw polygon rings (with holes) onto an L mask, handling antimeridian crossings."""
    span = _lon_span_px(proj)
    for rings in plist:
        if not rings or len(rings[0]) < 3: continue
        outer, u = _ring_px(proj, rings[0])
        lons = [p[0] for p in u]
        shifts = [0.0]
        if max(lons) > proj.lon_c + 180: shifts.append(-span)
        if min(lons) < proj.lon_c - 180: shifts.append(span)
        holes = [_ring_px(proj, h)[0] for h in rings[1:] if len(h) >= 3]
        for sh in shifts:
            draw.polygon([((px + sh) * S + dx, py * S) for px, py in outer], fill=fill)
            for hp in holes:
                # align hole longitudes with the outer ring (holes share the same wrap side)
                hx = sum(p[0] for p in hp) / len(hp); ox = sum(p[0] for p in outer) / len(outer)
                adj = 0.0
                if hx - ox > span / 2: adj = -span
                elif ox - hx > span / 2: adj = span
                draw.polygon([((px + sh + adj) * S + dx, py * S) for px, py in hp], fill=hole)

def feature_mask(size, proj, plist):
    m = Image.new('L', size, 0); d = ImageDraw.Draw(m)
    draw_polys(d, proj, plist)
    if proj.kind == 'world':   # wrapped copies for centers shifted by 360
        draw_polys(d, proj, plist, dx=0)  # already centered via _dlon
    return m

def ring_area(pts):
    a = 0
    for (x0, y0), (x1, y1) in zip(pts, pts[1:] + pts[:1]): a += x0 * y1 - x1 * y0
    return abs(a) / 2

def largest_ring_pts(proj, plist):
    best, ba = None, -1
    for rings in plist:
        pts = [proj.P(lon, lat) for lon, lat in rings[0]]
        a = ring_area(pts)
        if a > ba: ba, best = a, pts
    return best

def pole_of_inaccessibility(mask_img, rect):
    """Approx pole of inaccessibility of the mask inside rect, computed at low res with scipy EDT."""
    from scipy import ndimage
    import numpy as np
    x0, y0, x1, y1 = [int(v) for v in rect]
    crop = mask_img.crop((x0 * S, y0 * S, x1 * S, y1 * S))
    f = 6
    small = crop.resize((max(1, crop.size[0] // f), max(1, crop.size[1] // f)), Image.BOX)
    m = np.asarray(small) > 127
    if not m.any(): return None
    m = np.pad(m, 1)
    dist = ndimage.distance_transform_edt(m)
    iy, ix = np.unravel_index(dist.argmax(), dist.shape)
    return (x0 + (ix - 1 + 0.5) * f / S, y0 + (iy - 1 + 0.5) * f / S, dist[iy, ix] * f / S)

def smooth_curve(pts, n=14):
    """Catmull-Rom through control points (for routes / arrows)."""
    if len(pts) < 3: return pts
    P = [pts[0]] + list(pts) + [pts[-1]]; out = []
    for i in range(1, len(P) - 2):
        p0, p1, p2, p3 = P[i - 1], P[i], P[i + 1], P[i + 2]
        for j in range(n):
            t = j / n
            x = 0.5 * ((2 * p1[0]) + (-p0[0] + p2[0]) * t + (2 * p0[0] - 5 * p1[0] + 4 * p2[0] - p3[0]) * t * t + (-p0[0] + 3 * p1[0] - 3 * p2[0] + p3[0]) * t ** 3)
            y = 0.5 * ((2 * p1[1]) + (-p0[1] + p2[1]) * t + (2 * p0[1] - 5 * p1[1] + 4 * p2[1] - p3[1]) * t * t + (-p0[1] + 3 * p1[1] - 3 * p2[1] + p3[1]) * t ** 3)
            out.append((x, y))
    out.append(pts[-1]); return out

def arrow_head(cv, a, b, size, color):
    ang = math.atan2(b[1] - a[1], b[0] - a[0])
    p1 = (b[0] - size * math.cos(ang - 0.42), b[1] - size * math.sin(ang - 0.42))
    p2 = (b[0] - size * math.cos(ang + 0.42), b[1] - size * math.sin(ang + 0.42))
    cv.polygon([b, p1, p2], fill=color)

def overlaps(a, b, pad=0):
    return a[0] < b[2] + pad and b[0] < a[2] + pad and a[1] < b[3] + pad and b[1] < a[3] + pad

def draw_inset(cv, ins, panel, countries, highlights, th):
    """Draw an optional regional inset inside the main map panel."""
    w, h = int(ins.get('width', 600)), int(ins.get('height', 400))
    margin = int(ins.get('margin', 32))
    pos = ins.get('position', 'bottom-right')
    x0 = int(panel[0] + margin if 'left' in pos else panel[2] - margin - w) + int(ins.get('dx', 0))
    y0 = int(panel[1] + margin if 'top' in pos else panel[3] - margin - h) + int(ins.get('dy', 0))
    box = (x0, y0, x0 + w, y0 + h)
    title = ins.get('title')
    head = int(ins.get('title_height', 64)) if title else 0
    area = (0, head, w, h)
    pr = Proj(area, 'regional', bbox=ins['bbox'], merc=ins.get('mercator', True), fit='contain')
    size = (w * S, h * S)
    sea_c = th.c('sea')
    im = Image.new('RGB', size, sea_c)

    fills = {}
    for i, ft in enumerate(countries):
        if ft['properties'].get('ADMIN') == 'Antarctica':
            continue
        fills[i] = th.c('land')
    outlines = {}
    for hl in highlights:
        if hl.get('state') or hl.get('states'):
            continue
        keys = hl.get('countries') or [hl.get('country')]
        col = rgb(hl['color']) if hl.get('color') else th.c('accent')
        for i, ft in enumerate(countries):
            if any(_match_country(ft, k) for k in keys):
                fills[i] = col
                outlines[i] = hl

    # Skip polygons that fall outside this inset.
    visible = []
    span = _lon_span_px(pr)
    for i, ft in enumerate(countries):
        if i not in fills:
            continue
        selected = []
        for rings in polys(ft['geometry']):
            if not rings or len(rings[0]) < 3:
                continue
            pts, u = _ring_px(pr, rings[0])
            xs = [p[0] for p in pts]; ys = [p[1] for p in pts]
            if max(ys) < head or min(ys) > h:
                continue
            if any(max(xs) + sh >= 0 and min(xs) + sh <= w for sh in (-span, 0, span)):
                selected.append(rings)
        if selected:
            visible.append((i, selected))

    land = Image.new('L', size, 0)
    borders = Image.new('L', size, 0)
    bd = ImageDraw.Draw(borders)
    hi = []
    for i, selected in visible:
        m = Image.new('L', size, 0)
        draw_polys(ImageDraw.Draw(m), pr, selected)
        im.paste(Image.new('RGB', size, fills[i]), (0, 0), m)
        land = ImageChops.lighter(land, m)
        if i in outlines:
            hi.append((i, m))
        for rings in selected:
            for ring in rings:
                pts, _ = _ring_px(pr, ring)
                if len(pts) > 1:
                    bd.line([(x * S, y * S) for x, y in pts], fill=255,
                            width=max(1, int(ins.get('border_width', 1.6) * S)))
    im.paste(Image.new('RGB', size, th.c('border')), (0, 0), borders)
    edge = ImageChops.subtract(land.filter(ImageFilter.MaxFilter(3)), land)
    im.paste(Image.new('RGB', size, th.c('coast')), (0, 0), edge.point(lambda v: int(v * 0.8)))
    for i, m in hi:
        hl = outlines[i]
        col = rgb(hl['color']) if hl.get('color') else th.c('accent')
        width = int(hl.get('outline_width', 3))
        width = max(3, width if width % 2 else width + 1)
        e = ImageChops.subtract(m.filter(ImageFilter.MaxFilter(width)), m)
        oc = rgb(hl['outline_color']) if hl.get('outline_color') else mix(col, (255, 255, 255), 0.45)
        im.paste(Image.new('RGB', size, oc), (0, 0), e)

    if title:
        dr = ImageDraw.Draw(im)
        dr.rectangle([0, 0, w * S, head * S], fill=th.c('panel'))
        dr.line([(0, head * S), (w * S, head * S)], fill=th.c('panel_line'), width=S)

    mask = Image.new('L', size, 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, w * S - 1, h * S - 1], radius=16 * S, fill=255)
    cv.im.paste(im, (x0 * S, y0 * S), mask)
    cv.d = ImageDraw.Draw(cv.im)
    line_color = rgb(ins['border_color']) if ins.get('border_color') else th.c('soft')
    cv.rect(x0, y0, x0 + w, y0 + h, outline=line_color, width=2, radius=16)

    if title:
        tc = rgb(ins['title_color']) if ins.get('title_color') else th.c('text')
        cv.text((x0 + 24, y0 + head / 2), title, cv.F('Bold', ins.get('title_size', 32)),
                fill=tc, anchor='lm', track=1, tag='inset:title', box=box)
    for j, lb in enumerate(ins.get('labels', [])):
        lx, ly = pr.P(lb['lon'], lb['lat'])
        lx += x0 + lb.get('dx', 0); ly += y0 + lb.get('dy', 0)
        fs = lb.get('size', 34)
        lines = str(lb['text']).split('\n')
        f = cv.F(lb.get('weight', 'Bold'), fs, cv.cond if lb.get('condensed') else None)
        halo = rgb(lb['halo_color']) if lb.get('halo_color') else sea_c
        color = rgb(lb['color']) if lb.get('color') else th.c('text')
        for k, line in enumerate(lines):
            yy = ly + (k - (len(lines) - 1) / 2) * fs * 1.12
            cv.text((lx, yy), line, f, fill=color, anchor=lb.get('anchor', 'mm'), track=lb.get('track', 1),
                    tag='inset:label%d' % j + (':%d' % k), stroke=lb.get('halo', 2), stroke_fill=halo,
                    box=(x0 + 12, y0 + head + 8, x0 + w - 12, y0 + h - 12))
    if not (box[0] >= panel[0] and box[1] >= panel[1] and box[2] <= panel[2] and box[3] <= panel[3]):
        cv.warnings.append('INSET outside map panel: %s' % (tuple(box),))
    return box

# ---------------------------------------------------------------- main render
def render(spec, spec_path=None):
    th = core.make_theme(spec)
    cv = core.Canvas(th)
    top = core.draw_header(cv, spec)
    footer_top = CH - 84

    # ----- vertical layout: map panel, optional bottom card
    px0, px1 = spec.get('panel_margin', 36), CW - spec.get('panel_margin', 36)
    py0 = spec.get('map_top', top)
    py1 = spec.get('map_bottom', footer_top - 8)
    bottom = spec.get('bottom')
    if bottom:
        bh = bottom.get('height', 330)
        by1 = footer_top - 8; by0 = by1 - bh
        py1 = by0 - 22
    panel = (px0, py0, px1, py1)

    # ----- projection
    res = spec.get('resolution')
    bbox = spec.get('bbox')
    world = spec.get('projection', 'world' if not bbox else 'regional') == 'world'
    if world:
        proj = Proj(panel, 'world', lon_c=spec.get('center_lon', 0), lat0=spec.get('lat_min', -58), lat1=spec.get('lat_max', 84))
        res = res or '50m'
    else:
        proj = Proj(panel, 'regional', bbox=bbox, merc=spec.get('mercator', True), fit=spec.get('fit', 'cover'))
        span = max(bbox[2] - bbox[0], bbox[3] - bbox[1])
        res = res or ('10m' if span < 45 else '50m')
    countries = _load('ne_%s_admin_0_countries.geojson' % res)

    # ----- base masks
    size = cv.im.size
    msz = size
    land = Image.new('L', msz, 0); ld = ImageDraw.Draw(land)
    for ft in countries:
        if ft['properties'].get('ADMIN') == 'Antarctica' and not spec.get('antarctica', world): continue
        draw_polys(ld, proj, polys(ft['geometry']))
    # clip everything to the panel
    clip = Image.new('L', msz, 0)
    ImageDraw.Draw(clip).rounded_rectangle([panel[0] * S, panel[1] * S, panel[2] * S, panel[3] * S], radius=spec.get('panel_radius', 26) * S, fill=255)

    sea_c = th.c('sea'); land_c = th.c('land')
    base = Image.new('RGB', msz, sea_c)
    # subtle ocean texture: faint vignette toward edges of panel
    base.paste(Image.new('RGB', msz, land_c), (0, 0), land)
    cv.im.paste(base, (0, 0), clip)

    # ----- highlights
    glow = Image.new('RGB', msz, (0, 0, 0))
    hl_masks = {}
    highlights = spec.get('highlights', [])
    norm_hl = []
    for h in highlights:
        if isinstance(h, str): h = {'country': h}
        norm_hl.append(h)
    states = None
    for h in norm_hl:
        if h.get('state') or h.get('states'):
            if states is None: states = _load('ne_%s_admin_1_states_provinces.geojson' % spec.get('states_resolution', '50m'))
            keys = h.get('states') or [h.get('state')]
            feats = [f for f in states if any(_match_state(f, k, h.get('country')) for k in keys)]
            name = h.get('name') or ', '.join(keys)
        else:
            keys = h.get('countries') or [h.get('country')]
            feats = [f for f in countries if any(_match_country(f, k) for k in keys)]
            name = h.get('name') or ', '.join(str(k) for k in keys)
        if not feats:
            cv.warnings.append('HIGHLIGHT not found: %s' % name); continue
        plist = []
        for f in feats: plist += polys(f['geometry'])
        m = Image.new('L', msz, 0); draw_polys(ImageDraw.Draw(m), proj, plist)
        m = ImageChops.multiply(m, clip)
        col = rgb(h.get('color')) if h.get('color') else th.c('accent')
        cv.im.paste(Image.new('RGB', msz, col), (0, 0), m)
        hl_masks[name] = (m, plist, h, feats)
        if h.get('glow', spec.get('glow', True)):
            g = m.filter(ImageFilter.GaussianBlur(h.get('glow_radius', 16) * S))
            glow = ImageChops.add(glow, Image.merge('RGB', [g.point(lambda v, c=c: int(v * c / 255 * h.get('glow_strength', 0.55))) for c in col]))

    # ----- borders + coastlines on top of fills
    borders = Image.new('L', msz, 0); bd = ImageDraw.Draw(borders)
    bw = spec.get('border_width', 1.6)
    for ft in countries:
        for rings in polys(ft['geometry']):
            for ring in rings:
                pts0, _u = _ring_px(proj, ring)
                span = _lon_span_px(proj)
                lons = [p[0] for p in _u]
                shifts = [0.0]
                if max(lons) > proj.lon_c + 180: shifts.append(-span)
                if min(lons) < proj.lon_c - 180: shifts.append(span)
                for sh in shifts:
                  pts = [(x + sh, y) for x, y in pts0]
                  if True:
                    pass
                  # split at world wrap jumps
                  seg = [pts[0]]
                  for a, b in zip(pts, pts[1:]):
                      if abs(b[0] - a[0]) > CW * 0.5:
                          if len(seg) > 1: bd.line([(x * S, y * S) for x, y in seg], fill=255, width=max(1, int(bw * S)))
                          seg = [b]
                      else: seg.append(b)
                  if len(seg) > 1: bd.line([(x * S, y * S) for x, y in seg], fill=255, width=max(1, int(bw * S)))
    if spec.get('state_borders'):
        if states is None: states = _load('ne_%s_admin_1_states_provinces.geojson' % spec.get('states_resolution', '50m'))
        sb = Image.new('L', msz, 0); sd = ImageDraw.Draw(sb)
        only = spec.get('state_borders') if isinstance(spec.get('state_borders'), list) else None
        for ft in states:
            if only and str(ft['properties'].get('admin', '')).lower() not in [o.lower() for o in only]: continue
            for rings in polys(ft['geometry']):
                for ring in rings:
                    pts = [proj.P(lon, lat) for lon, lat in ring]
                    if len(pts) > 1: sd.line([(x * S, y * S) for x, y in pts], fill=255, width=max(1, int(1.1 * S)))
        sb = ImageChops.multiply(sb, land)
        cv.im.paste(Image.new('RGB', msz, mix(land_c, th.c('border'), 0.6)), (0, 0), ImageChops.multiply(sb, clip).point(lambda v: int(v * 0.7)))
    borders = ImageChops.multiply(borders, clip)
    cv.im.paste(Image.new('RGB', msz, th.c('border')), (0, 0), borders)
    # coastline highlight: land edge
    edge = ImageChops.subtract(land.filter(ImageFilter.MaxFilter(3)), land)
    edge = ImageChops.multiply(edge, clip)
    cv.im.paste(Image.new('RGB', msz, th.c('coast')), (0, 0), edge.point(lambda v: int(v * 0.8)))
    # redraw highlight outlines in a lighter tint for crisp edges
    for name, (m, plist, h, feats) in hl_masks.items():
        col = rgb(h.get('color')) if h.get('color') else th.c('accent')
        if 'outline_width' in h or 'outline_color' in h:
            ow = int(h.get('outline_width', 3))
            ow = max(3, ow if ow % 2 else ow + 1)
            e = ImageChops.multiply(ImageChops.subtract(m.filter(ImageFilter.MaxFilter(ow)), m), clip)
            oc = rgb(h['outline_color']) if h.get('outline_color') else mix(col, (255, 255, 255), 0.45)
        else:
            e = ImageChops.subtract(m.filter(ImageFilter.MaxFilter(3)), m)
            oc = mix(col, (255, 255, 255), 0.45)
        cv.im.paste(Image.new('RGB', msz, oc), (0, 0), e)
    if spec.get('glow', True):
        cv.im = ImageChops.add(cv.im, glow)
    cv.d = ImageDraw.Draw(cv.im)
    # panel outline
    cv.rect(panel[0], panel[1], panel[2], panel[3], outline=th.c('panel_line'), width=2, radius=spec.get('panel_radius', 26))

    placed = []   # occupied label boxes on the map
    def reserve(bb): placed.append(bb)

    # ----- overlays that occupy space first: callout, legend (reserve their boxes)
    overlays = []

    # ----- routes / arrows
    for r in spec.get('routes', []):
        pts = [proj.P(lon, lat) for lon, lat in r['points']]
        if r.get('curve', True): pts = smooth_curve(pts)
        col = rgb(r.get('color')) if r.get('color') else th.c('accent')
        w = r.get('width', 6)
        if r.get('casing', True):
            cv.line(pts, sea_c, width=w + 5, dash=r.get('dash'))
        cv.line(pts, col, width=w, dash=r.get('dash'))
        if r.get('arrow', True):
            arrow_head(cv, pts[-2], pts[-1], r.get('arrow_size', w * 4.2), col)
        if r.get('label'):
            i = int(len(pts) * r.get('label_at', 0.5)); lx, ly = pts[min(i, len(pts) - 1)]
            lx += r.get('label_dx', 0); ly += r.get('label_dy', -34)
            f = cv.F(r.get('weight', 'Bold'), r.get('size', 34))
            cv.fit_text(r['label'], (lx, ly), r.get('weight', 'Bold'), r.get('size', 34), 600, fill=rgb(r['label_color']) if r.get('label_color') else col,
                        anchor='mm', tag='route:' + r['label'][:20], stroke=r.get('halo', 5), stroke_fill=sea_c)

    # ----- markers / pins
    for mk in spec.get('markers', []):
        x, y = proj.P(mk['lon'], mk['lat'])
        col = rgb(mk.get('color')) if mk.get('color') else th.c('accent2')
        r = mk.get('size', 13)
        style = mk.get('style', 'dot')
        if mk.get('pulse', style == 'pulse'):
            for k, a in ((3.2, 0.18), (2.2, 0.32)):
                lay = Image.new('RGB', cv.im.size, (0, 0, 0))
                ImageDraw.Draw(lay).ellipse([(x - r * k) * S, (y - r * k) * S, (x + r * k) * S, (y + r * k) * S], fill=tuple(int(c * a) for c in col))
                cv.im = ImageChops.add(cv.im, lay)
            cv.d = ImageDraw.Draw(cv.im)
            cv.circle(x, y, r * 1.35, fill=mix(col, (255, 255, 255), 0.25), outline=(255, 255, 255), width=3)
            cv.circle(x, y, r * 0.55, fill=(255, 255, 255))
        elif style == 'ring':
            cv.circle(x, y, r, outline=col, width=5)
        elif style == 'square':
            cv.rect(x - r, y - r, x + r, y + r, fill=col, outline=(255, 255, 255), width=3)
        else:
            cv.circle(x, y, r, fill=col, outline=(255, 255, 255), width=3)
        if mk.get('label'):
            pos = mk.get('label_pos', 'right')
            gap = r * (3.4 if mk.get('pulse', style == 'pulse') else 1.6) + 10
            size_ = mk.get('label_size', 38)
            fill = rgb(mk['label_color']) if mk.get('label_color') else th.c('text')
            if pos == 'right': xy, an = (x + gap, y), 'lm'
            elif pos == 'left': xy, an = (x - gap, y), 'rm'
            elif pos == 'above': xy, an = (x, y - gap), 'mb'
            else: xy, an = (x, y + gap), 'ma'
            xy = (xy[0] + mk.get('label_dx', 0), xy[1] + mk.get('label_dy', 0))
            if mk.get('label_box'):
                fnt = cv.fit(mk['label'], 'Bold', size_, 700, max_lines=2)['font']
                lines = mk['label'].split('\n')
                wdt = max(cv.tw(l, fnt) for l in lines); hgt = size_ * 1.2 * len(lines)
                if an == 'lm': bx0 = xy[0] - 16
                elif an == 'rm': bx0 = xy[0] - wdt - 16
                else: bx0 = xy[0] - wdt / 2 - 16
                by0 = xy[1] - hgt / 2 - 12 if an in ('lm', 'rm') else (xy[1] - 12 if an == 'ma' else xy[1] - hgt - 12)
                cv.rect(bx0, by0, bx0 + wdt + 32, by0 + hgt + 24, fill=th.c('panel'), outline=col, width=3, radius=14)
                reserve((bx0, by0, bx0 + wdt + 32, by0 + hgt + 24))
            bb, _ = cv.fit_text(mk['label'], xy, 'Bold', size_, 700, fill=fill, anchor=an, max_lines=2,
                                tag='marker:' + mk['label'][:20], stroke=0 if mk.get('label_box') else mk.get('halo', 5), stroke_fill=sea_c)
            reserve(bb)

    # ----- optional insets: draw first and reserve their space
    inset_boxes = []
    for ins in spec.get('insets', []):
        inset_countries = countries if ins.get('resolution', res) == res else _load('ne_%s_admin_0_countries.geojson' % ins['resolution'])
        ib = draw_inset(cv, ins, panel, inset_countries, norm_hl, th)
        for t in cv.texts:
            if str(t['tag']).startswith(('marker:', 'route:')) and overlaps(t['bb'], ib):
                cv.warnings.append('INSET overlaps: %s' % t['tag'])
        reserve(ib)
        inset_boxes.append(ib)

    # ----- labels (countries / regions / seas)
    halo = sea_c
    label_specs = list(spec.get('labels', []))
    if spec.get('auto_highlight_labels', True):
        named = {str(l.get('country', l.get('text', ''))).lower() for l in label_specs}
        for name, (m, plist, h, feats) in hl_masks.items():
            if h.get('label', True) is False: continue
            if h.get('state') or h.get('states'):
                label_specs.append({'state': (h.get('states') or [h.get('state')])[0], 'in': h.get('country'), 'text': h.get('label') or name.upper(),
                                    'color': h.get('label_color'), 'size': h.get('label_size', 44), 'focus': h.get('focus', False)})
                continue
            if name.lower() in named or any(str(k).lower() in named for k in (h.get('countries') or [h.get('country', '')])): continue
            label_specs.append({'text': h.get('label') or name.upper(), '_auto': name, 'color': h.get('label_color'),
                                'size': h.get('label_size', 50), 'focus': h.get('focus', False)})
    for lb in label_specs:
        if isinstance(lb, str): lb = {'country': lb}
        text = lb.get('text')
        anchor_pt = None
        if 'lon' in lb and 'lat' in lb:
            anchor_pt = proj.P(lb['lon'], lb['lat'])
        else:
            key = lb.get('_auto') or lb.get('country') or lb.get('state')
            entry = hl_masks.get(key) if key in hl_masks else None
            if entry is None and key:
                if lb.get('state'):
                    if states is None: states = _load('ne_%s_admin_1_states_provinces.geojson' % spec.get('states_resolution', '50m'))
                    feats = [f for f in states if _match_state(f, key, lb.get('in'))]
                else:
                    feats = [f for f in countries if _match_country(f, key)]
                if feats:
                    plist = []
                    for f in feats: plist += polys(f['geometry'])
                    m = Image.new('L', msz, 0); draw_polys(ImageDraw.Draw(m), proj, plist)
                    entry = (m, plist, {}, feats)
            if entry is None:
                cv.warnings.append('LABEL target not found: %r' % key); continue
            m, plist, h, feats = entry
            if text is None: text = str(key).upper()
            use_ne = lb.get('use_ne_label', True) and not world is None
            p0 = feats[0]['properties']
            if use_ne and 'LABEL_X' in p0 and p0.get('LABEL_X') is not None and len(feats) == 1:
                anchor_pt = proj.P(p0['LABEL_X'], p0['LABEL_Y'])
                # if NE label point is off panel, fall back
                if not (panel[0] < anchor_pt[0] < panel[2] and panel[1] < anchor_pt[1] < panel[3]): anchor_pt = None
            if anchor_pt is None:
                pp = pole_of_inaccessibility(ImageChops.multiply(m, clip), panel)
                if pp: anchor_pt = (pp[0], pp[1])
            if anchor_pt is None:
                cv.warnings.append('LABEL off map, skipped: %r' % text); continue
        if text is None: continue
        x, y = anchor_pt
        x += lb.get('dx', 0); y += lb.get('dy', 0)
        weight = lb.get('weight', 'Bold')
        size_ = lb.get('size', 46 if not lb.get('focus') else 58)
        family = cv.cond if lb.get('condensed') else None
        track = lb.get('track', 3 if lb.get('sea') else 1)
        lines = str(text).split('\n')
        f = cv.F(weight, size_, family)
        # shrink if a line is too wide for the panel
        while max(cv.tw(l, f, track) for l in lines) > (panel[2] - panel[0]) * 0.6 and size_ > 22:
            size_ -= 2; f = cv.F(weight, size_, family)
        wdt = max(cv.tw(l, f, track) for l in lines); lh = size_ * 1.12; hgt = lh * len(lines)
        col = rgb(lb['color']) if lb.get('color') else (mix(th.c('coast'), (255, 255, 255), 0.35) if lb.get('sea') else th.c('text'))
        def box_at(cx, cy): return (cx - wdt / 2, cy - hgt / 2, cx + wdt / 2, cy + hgt / 2)
        bb = box_at(x, y)
        if lb.get('avoid', True) and 'dx' not in lb and 'dy' not in lb:
            cands = [(0, 0)] + [(0, k * hgt * 0.9) for k in (1, -1, 2, -2)] + [(k * wdt * 0.55, 0) for k in (1, -1)] + \
                    [(sx * wdt * 0.5, sy * hgt) for sx in (1, -1) for sy in (1, -1)]
            for ox, oy in cands:
                t = box_at(x + ox, y + oy)
                inside = t[0] > panel[0] + 14 and t[2] < panel[2] - 14 and t[1] > panel[1] + 10 and t[3] < panel[3] - 10
                if inside and not any(overlaps(t, p, 8) for p in placed):
                    bb = t; break
        cx, cy = (bb[0] + bb[2]) / 2, (bb[1] + bb[3]) / 2
        for i, ln in enumerate(lines):
            ly = bb[1] + lh * i + lh / 2
            st = lb.get('halo', 0 if lb.get('sea') else 5)
            cv.text((cx, ly), ln, f, fill=col, anchor='mm', track=track, tag='label:' + ln[:20],
                    stroke=st, stroke_fill=rgb(lb['halo_color']) if lb.get('halo_color') else (sea_c if not _on_land(land, cx, ly) else mix(land_c, (0, 0, 0), 0.35)))
        for ib in inset_boxes:
            if overlaps(bb, ib):
                cv.warnings.append('LABEL overlaps inset: %r' % text)
        reserve(bb)

    # ----- legend
    legend = spec.get('legend')
    if legend:
        items = legend.get('items', legend if isinstance(legend, list) else [])
        pos = legend.get('position', 'bottom-left') if isinstance(legend, dict) else 'bottom-left'
        fs = legend.get('size', 32) if isinstance(legend, dict) else 32
        f = cv.F('SemiBold', fs)
        rowh = fs * 1.65
        wdt = max(cv.tw(it['label'] if isinstance(it, dict) else it[1], f) for it in items) + fs * 1.6 + 56
        hgt = rowh * len(items) + 28 + (fs * 1.6 if isinstance(legend, dict) and legend.get('title') else 0)
        pad = 26
        if 'left' in pos: lx0 = panel[0] + pad
        else: lx0 = panel[2] - pad - wdt
        if 'top' in pos: ly0 = panel[1] + pad
        else: ly0 = panel[3] - pad - hgt
        if isinstance(legend, dict):
            lx0 += legend.get('dx', 0); ly0 += legend.get('dy', 0)
        cv.rect(lx0, ly0, lx0 + wdt, ly0 + hgt, fill=th.c('panel'), outline=th.c('panel_line'), width=2, radius=18)
        yy = ly0 + 14
        if isinstance(legend, dict) and legend.get('title'):
            cv.text((lx0 + 24, yy), legend['title'].upper(), cv.FC('Bold', fs * 1.05), fill=th.c('muted'), anchor='la', track=2, tag='legend:title')
            yy += fs * 1.6
        for it in items:
            it = it if isinstance(it, dict) else {'color': it[0], 'label': it[1]}
            cy = yy + rowh / 2
            col = rgb(it.get('color')) if it.get('color') else th.c('accent')
            kind = it.get('kind', 'swatch')
            sx = lx0 + 24
            if kind == 'dot': cv.circle(sx + fs * 0.45, cy, fs * 0.36, fill=col, outline=(255, 255, 255), width=2)
            elif kind == 'line': cv.line([(sx, cy), (sx + fs * 1.1, cy)], col, width=6, dash=it.get('dash'))
            elif kind == 'dash': cv.line([(sx, cy), (sx + fs * 1.1, cy)], col, width=6, dash=(12, 8))
            else: cv.rect(sx, cy - fs * 0.42, sx + fs * 1.1, cy + fs * 0.42, fill=col, radius=5)
            cv.text((sx + fs * 1.6, cy), it['label'], f, fill=th.c('soft'), anchor='lm', tag='legend:' + it['label'][:20])
            yy += rowh
        reserve((lx0, ly0, lx0 + wdt, ly0 + hgt))

    # ----- big "wait, really?" stat callout on the map
    co = spec.get('callout')
    if co:
        pos = co.get('position', 'bottom-left')
        stat = str(co.get('stat', '')); lines = str(co.get('text', '')).split('\n') if co.get('text') else []
        ssz = co.get('stat_size', 92); tsz = co.get('text_size', 36)
        fstat = cv.FC('ExtraBold', ssz); ftxt = cv.F('SemiBold', tsz)
        inner_w = max([cv.tw(stat, fstat)] + [cv.tw(l, ftxt) for l in lines])
        max_w = co.get('max_width', (panel[2] - panel[0]) * 0.62)
        if inner_w > max_w - 64:
            # wrap text lines
            lines = [w for l in lines for w in cv.wrap(l, ftxt, max_w - 64)]
            inner_w = max([cv.tw(stat, fstat)] + [cv.tw(l, ftxt) for l in lines])
        wdt = min(max_w, inner_w + 64)
        hgt = 26 + (ssz * 1.02 if stat else 0) + len(lines) * tsz * 1.28 + 22
        pad = 26
        cx0 = panel[0] + pad if 'left' in pos else (panel[2] - pad - wdt if 'right' in pos else (panel[0] + panel[2]) / 2 - wdt / 2)
        cy0 = panel[1] + pad if 'top' in pos else panel[3] - pad - hgt
        cx0 += co.get('dx', 0); cy0 += co.get('dy', 0)
        accent = rgb(co.get('color')) if co.get('color') else th.c('accent')
        cv.rect(cx0, cy0, cx0 + wdt, cy0 + hgt, fill=th.c('panel'), outline=accent, width=3, radius=20)
        cv.rect(cx0, cy0 + 18, cx0 + 8, cy0 + hgt - 18, fill=accent, radius=4)
        yy = cy0 + 22
        if stat:
            cv.text((cx0 + 36, yy), stat, fstat, fill=accent, anchor='la', tag='callout:stat', box=(cx0, cy0, cx0 + wdt, cy0 + hgt))
            yy += ssz * 1.02
        for l in lines:
            cv.text((cx0 + 36, yy), l, ftxt, fill=th.c('text'), anchor='la', tag='callout:' + l[:20], box=(cx0, cy0, cx0 + wdt, cy0 + hgt))
            yy += tsz * 1.28

    # ----- bottom card (stat strip / mini comparison)
    if bottom:
        draw_bottom(cv, bottom, px0, by0, px1, by1, th)

    if callable(spec.get('decorate')): spec['decorate'](cv, {'panel': panel, 'proj': proj})
    core.draw_footer(cv, spec)
    return core.finish(cv, spec, 'dark_geo_map', spec_path, 'dark_geo_map')

def _on_land(land, x, y):
    try: return land.getpixel((int(x * S), int(y * S))) > 127
    except Exception: return False

def draw_bottom(cv, b, x0, y0, x1, y1, th):
    cv.rect(x0, y0, x1, y1, fill=th.c('panel'), outline=th.c('panel_line'), width=2, radius=26)
    stats = b.get('stats', [])
    bars = b.get('bars')
    pad = 40
    yy = y0 + 26
    if b.get('title'):
        cv.text((x0 + pad, yy), b['title'].upper(), cv.FC('Bold', 40), fill=th.c('accent'), anchor='la', track=3, tag='bottom:title')
        yy += 58
    if bars:
        items = bars['items'] if isinstance(bars, dict) else bars
        n = len(items)
        lab_f = cv.F('SemiBold', 36)
        labw = max(cv.tw(it['label'], lab_f) for it in items)
        valw = 0
        avail_h = (y1 - 26 - yy) if not stats else (y1 - 26 - yy) * 0.55
        rowh = min(78, avail_h / n)
        bx0 = x0 + pad + labw + 30
        vmax = max(abs(it['value']) for it in items) or 1
        vals = [it.get('value_label', str(it['value'])) for it in items]
        vf = cv.F('Bold', 40)
        valw = max(cv.tw(v, vf) for v in vals)
        bx1 = x1 - pad - valw - 30
        for i, it in enumerate(items):
            cy = yy + rowh * i + rowh / 2
            cv.text((x0 + pad, cy), it['label'], lab_f, fill=th.c('text'), anchor='lm', tag='bottom:bar:' + it['label'][:16])
            col = rgb(it.get('color')) if it.get('color') else (th.c('accent') if it.get('focus') else th.c('bar'))
            w = (bx1 - bx0) * abs(it['value']) / vmax
            bh = rowh * 0.52
            cv.rect(bx0, cy - bh / 2, bx0 + max(w, 4), cy + bh / 2, fill=col, radius=8)
            cv.text((bx0 + max(w, 4) + 20, cy), vals[i], vf, fill=col if it.get('focus') or it.get('color') else th.c('text'), anchor='lm', tag='bottom:val:' + it['label'][:16])
        yy += rowh * n + 16
        if stats: cv.line([(x0 + pad, yy - 6), (x1 - pad, yy - 6)], th.c('rule'), width=2); yy += 8
    if stats:
        n = len(stats)
        cw = (x1 - x0 - 2 * pad) / n
        avail = y1 - 24 - yy
        for i, st in enumerate(stats):
            cx0 = x0 + pad + cw * i
            if i: cv.line([(cx0 - 10, yy + 6), (cx0 - 10, y1 - 26)], th.c('rule'), width=2)
            col = rgb(st.get('color')) if st.get('color') else th.c('text')
            vsz = st.get('size', 70)
            (vb, r) = cv.fit_text(str(st.get('value', '')), (cx0 + (14 if i else 0), yy), 'ExtraBold', vsz, cw - 36, fill=col, anchor='la', family=cv.cond, tag='bottom:stat%d' % i)
            ly = vb[3] + 10
            for j, l in enumerate(str(st.get('label', '')).split('\n')):
                cv.fit_text(l, (cx0 + (14 if i else 0), ly + j * 40), 'SemiBold', 32, cw - 36, fill=th.c('soft'), anchor='la', tag='bottom:lab%d_%d' % (i, j))
            if st.get('note'):
                nl = len(str(st.get('label', '')).split('\n'))
                cv.fit_text(st['note'], (cx0 + (14 if i else 0), ly + nl * 40 + 2), 'Regular', 28, cw - 36, fill=th.c('muted'), anchor='la', tag='bottom:note%d' % i)

if __name__ == '__main__':
    core.cli_main(render)
