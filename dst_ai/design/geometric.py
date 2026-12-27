# -*- coding: utf-8 -*-
"""
مولّد التطريز الهندسي الأمازيغي/الصحراوي (القبائلي، التارقي، الشاوي، النايلي، الفوطة...).
أشرطة (bands) ولوحات (panels) من رموز تقليدية عامة:
  معيّن، معيّن بعين، مثلثات (أسنان)، شيفرون، متعرج، صليب أغاديز (تارقي)، ساعة رملية، نقاط، مشط.
كل رمز مضلع يُعبّأ (تاتامي أو ساتان للأشكال الرفيعة) بلون من لوحة ألوان المنطقة.
"""
import math
import random

from dst_ai.engine import embroidery_engine as eng

# لوحات ألوان تقليدية (تقريبية)
PALETTES = {
    'kabyle': ['#c62828', '#f9a825', '#2e7d32', '#1565c0', '#ef6c00', '#111111'],   # أحمر، أصفر، أخضر، أزرق، برتقالي، أسود
    'tuareg': ['#d9d9d9', '#f5f5f5', '#c9a227'],                                       # فضي/أبيض (+ذهبي قليل) على النيلي
    'chaoui': ['#b71c1c', '#111111', '#f5f5f5', '#f9a825'],
    'nailia': ['#c9a227', '#b71c1c', '#1b5e20', '#f5f5f5'],
    'sahara': ['#e65100', '#c62828', '#f9a825', '#1565c0', '#111111'],
    'fouta': ['#c62828', '#f9a825', '#1565c0', '#111111', '#2e7d32'],
}


# ----------------------------------------------------------------------------
# الرموز (مضلعات حول (0,0) بحجم وحدة: العرض = 2، الارتفاع = 2)
# ----------------------------------------------------------------------------
def _ccw(r):
    a = sum(r[i][0] * r[(i + 1) % len(r)][1] - r[(i + 1) % len(r)][0] * r[i][1] for i in range(len(r)))
    return r if a > 0 else r[::-1]


def _cw(r):
    return _ccw(r)[::-1]


def _circle(cx, cy, r, n=24):
    return [(cx + r * math.cos(2 * math.pi * i / n), cy + r * math.sin(2 * math.pi * i / n)) for i in range(n)]


def sym_diamond():
    return [[(0, 1), (-1, 0), (0, -1), (1, 0)]]


def sym_eye():          # معيّن بعين (رمز شائع في القبائلي)
    return [_ccw([(0, 1), (-1, 0), (0, -1), (1, 0)]), _cw([(0, 0.42), (-0.42, 0), (0, -0.42), (0.42, 0)])]


def sym_double_diamond():
    return [_ccw([(0, 1), (-1, 0), (0, -1), (1, 0)]), _cw([(0, 0.62), (-0.62, 0), (0, -0.62), (0.62, 0)]),
            _ccw([(0, 0.3), (-0.3, 0), (0, -0.3), (0.3, 0)])]


def sym_hourglass():
    return [[(-1, 1), (1, 1), (0.12, 0), (1, -1), (-1, -1), (-0.12, 0)]]


def sym_chevron():
    return [[(-1, 0.2), (0, 1), (1, 0.2), (1, -0.35), (0, 0.45), (-1, -0.35)]]


def sym_agadez():       # صليب أغاديز (رمز تارقي تقليدي عام): حلقة + صليب + رأس
    ring = [_ccw(_circle(0, 0.62, 0.36)), _cw(_circle(0, 0.62, 0.17))]
    body = [_ccw([(-0.1, 0.28), (0.1, 0.28), (0.1, 0.08), (0.55, 0.08), (0.55, -0.08), (0.1, -0.08),
                  (0.1, -0.55), (0.32, -0.62), (0, -1), (-0.32, -0.62), (-0.1, -0.55), (-0.1, -0.08),
                  (-0.55, -0.08), (-0.55, 0.08), (-0.1, 0.08)])]
    return ring + body


def sym_cross_diamonds():   # تيسغناس: معيّنات في شكل صليب
    out = []
    for cx, cy in ((0, 0.62), (0, -0.62), (0.62, 0), (-0.62, 0), (0, 0)):
        out.append([(cx, cy + 0.34), (cx - 0.34, cy), (cx, cy - 0.34), (cx + 0.34, cy)])
    return out


def sym_comb():         # مشط
    r = [(-1, 1), (1, 1), (1, 0.55)]
    for i in range(4, -1, -1):
        x = -1 + i * 0.5
        r += [(x + 0.12, 0.55), (x + 0.12, -1), (x - 0.12, -1), (x - 0.12, 0.55)] if i > 0 else [(x + 0.24, 0.55), (x + 0.24, -1), (-1, -1)]
    return [r]


def sym_meander():      # زخرفة أمازيغية حلزونية مربعة (كما في الجبة القبائلية الحديثة)
    from shapely.geometry import LineString
    pts = [
        (-0.86, -0.86), (0.86, -0.86), (0.86, 0.86), (-0.52, 0.86),
        (-0.52, -0.46), (0.46, -0.46), (0.46, 0.46), (-0.12, 0.46),
        (-0.12, -0.06), (0.12, -0.06),
    ]
    g = LineString(pts).buffer(0.13, cap_style=2, join_style=2)
    return [list(g.exterior.coords)] + [list(r.coords) for r in g.interiors]


SYMBOLS = {'diamond': sym_diamond, 'eye': sym_eye, 'double_diamond': sym_double_diamond, 'hourglass': sym_hourglass,
           'chevron': sym_chevron, 'agadez': sym_agadez, 'tisghnas': sym_cross_diamonds, 'comb': sym_comb,
           'meander': sym_meander}

STYLE_SYMBOLS = {
    'kabyle': ['eye', 'double_diamond', 'diamond', 'hourglass', 'chevron'],
    'tuareg': ['agadez', 'tisghnas', 'diamond', 'hourglass'],
    'chaoui': ['eye', 'diamond', 'comb', 'chevron'],
    'nailia': ['double_diamond', 'eye', 'tisghnas'],
    'sahara': ['diamond', 'hourglass', 'eye'],
    'fouta': ['diamond', 'chevron'],
}


def place(rings, cx, cy, sx, sy):
    return [[(cx + x * sx, cy + y * sy) for x, y in r] for r in rings]


# ----------------------------------------------------------------------------
# الصفوف
# ----------------------------------------------------------------------------
def row_bar(x0, x1, y, h):
    return [[(x0, y - h / 2), (x1, y - h / 2), (x1, y + h / 2), (x0, y + h / 2)]]


def row_teeth(x0, x1, y, h, up=True, pitch=None):
    """صف أسنان متصل بقاعدة رفيعة (مضلع واحد مستمر بدلاً من مثلثات متفرقة لتقليل القصّات بـ 70%)."""
    pitch = pitch or h * 1.2
    n = max(2, int((x1 - x0) / pitch))
    pitch = (x1 - x0) / n
    base = min(1.2, h * 0.18)
    if up:
        poly = [(x0, y - h / 2)]
        for i in range(n):
            a, b = x0 + i * pitch, x0 + (i + 1) * pitch
            poly += [(a, y - h / 2 + base), ((a + b) / 2, y + h / 2), (b, y - h / 2 + base)]
        poly += [(x1, y - h / 2)]
    else:
        poly = [(x0, y + h / 2)]
        for i in range(n):
            a, b = x0 + i * pitch, x0 + (i + 1) * pitch
            poly += [(a, y + h / 2 - base), ((a + b) / 2, y - h / 2), (b, y + h / 2 - base)]
        poly += [(x1, y + h / 2)]
    return [poly]


def row_zigzag(x0, x1, y, h, t=1.6, pitch=None):
    pitch = pitch or h * 1.4
    n = max(2, int((x1 - x0) / pitch))
    pitch = (x1 - x0) / n
    top = [(x0 + i * pitch / 2, y + (h / 2 if i % 2 else -h / 2)) for i in range(2 * n + 1)]
    poly = [(x, yy + t / 2) for x, yy in top] + [(x, yy - t / 2) for x, yy in reversed(top)]
    return [poly]


def row_lattice(x0, x1, y, h, t=1.8, pitch=None):
    """سلسلة معينات متشابكة (X-lattice) لشريط قبائلي كثيف."""
    pitch = pitch or h * 1.15
    n = max(2, int((x1 - x0) / pitch))
    pitch = (x1 - x0) / n
    rings = []
    for i in range(n):
        cx = x0 + (i + 0.5) * pitch
        dx = pitch * 0.48
        dy = h * 0.48
        outer = [(cx, y + dy), (cx + dx, y), (cx, y - dy), (cx - dx, y)]
        idx = max(1.2, dx - t * 1.35)
        idy = max(1.2, dy - t * 1.35)
        inner = [(cx, y + idy), (cx - idx, y), (cx, y - idy), (cx + idx, y)]
        rings.extend([outer, inner])
    return rings


def col_teeth(x, y0, y1, w, right=True, pitch=None):
    """صف أسنان مثلثية عمودي لإطارات الأعمدة الجانبية."""
    pitch = pitch or w * 1.5
    n = max(2, int(abs(y1 - y0) / pitch))
    pitch = (y1 - y0) / n
    base = max(0.8, w * 0.16)
    if right:
        poly = [(x - w / 2, y0)]
        for i in range(n):
            a, b = y0 + i * pitch, y0 + (i + 1) * pitch
            poly += [(x - w / 2 + base, a), (x + w / 2, (a + b) / 2), (x - w / 2 + base, b)]
        poly += [(x - w / 2, y1)]
    else:
        poly = [(x + w / 2, y0)]
        for i in range(n):
            a, b = y0 + i * pitch, y0 + (i + 1) * pitch
            poly += [(x + w / 2 - base, a), (x - w / 2, (a + b) / 2), (x + w / 2 - base, b)]
        poly += [(x + w / 2, y1)]
    return [poly]


# ----------------------------------------------------------------------------
# الشريط واللوحة
# ----------------------------------------------------------------------------
def band_objects(W, H, style='kabyle', seed=None, y0=0.0, palette=None):
    """يعيد قائمة (rings, color) لشريط بعرض W وارتفاع H مركزه الأفقي 0."""
    rng = random.Random(seed)
    pal = palette or PALETTES.get(style, PALETTES['kabyle'])
    syms = STYLE_SYMBOLS.get(style, STYLE_SYMBOLS['kabyle'])
    x0, x1 = -W / 2, W / 2
    objs = []
    bar = max(1.6, min(3.0, H * 0.04))
    main = pal[0]
    second = pal[1 % len(pal)]
    # الإطار العلوي والسفلي
    for yy in (y0 + H / 2 - bar / 2, y0 - H / 2 + bar / 2):
        objs.append((row_bar(x0, x1, yy, bar), main))
    inner = H - 2 * bar - 2
    edge_h = inner * rng.choice([0.16, 0.2, 0.24])
    if style in ('kabyle', 'chaoui', 'fouta', 'sahara'):
        objs.append((row_teeth(x0 + 1, x1 - 1, y0 + inner / 2 - edge_h / 2 + 1 - 0.5, edge_h, up=False), second))
        objs.append((row_teeth(x0 + 1, x1 - 1, y0 - inner / 2 + edge_h / 2 - 1 + 0.5, edge_h, up=True), second))
    else:
        objs.append((row_zigzag(x0 + 1, x1 - 1, y0 + inner / 2 - edge_h / 2, edge_h * 0.8), second))
        objs.append((row_zigzag(x0 + 1, x1 - 1, y0 - inner / 2 + edge_h / 2, edge_h * 0.8), second))
    # الصف الأوسط: رمز رئيسي + رمز فاصل
    mid_h = inner - 2 * edge_h - 3
    if mid_h < 4:
        return objs
    a = rng.choice(syms)
    b = rng.choice([s for s in syms if s != a] or syms)
    s_main = mid_h / 2
    s_sep = mid_h * 0.28
    pitch = 2 * s_main + 2 * s_sep + 6
    n = max(1, int(W / pitch))
    pitch = W / n
    cols = pal[2:] or pal
    for i in range(n):
        cx = x0 + (i + 0.5) * pitch
        col = cols[i % len(cols)] if style in ('kabyle', 'fouta', 'sahara') else main
        objs.append((place(SYMBOLS[a](), cx, y0, s_main * (0.9 if a == 'agadez' else 1), s_main), col))
        if i < n - 1:
            objs.append((place(SYMBOLS[b](), cx + pitch / 2, y0, s_sep, s_sep), second))
    return objs


def panel_objects(W, H, style='tuareg', seed=None, rows=None):
    """لوحة (صدر / ظهر): عدة أشرطة متراكبة."""
    rng = random.Random(seed)
    rows = rows or max(1, round(H / (W * 0.28)))
    bh = H / rows
    objs = []
    for r in range(rows):
        y = H / 2 - (r + 0.5) * bh
        objs += band_objects(W, bh - 2, style, rng.randrange(10 ** 6), y0=y)
    return objs


def build(objs, fabric='woven', density='normal'):
    from dst_ai.design import designer as dz
    spacing, stitch, pull, underlay = dz.fabric_params(fabric, density)
    pat = eng.Pattern(travel_max=5.5)
    order = []
    for _, c in objs:
        if c not in order:
            order.append(c)
    for col in order:
        pat.set_color(col)
        # تجميع المضلعات من نفس اللون وترتيبها بأقرب جار لتقليل القصّات والقفزات
        col_groups = []
        for rings, c in objs:
            if c != col:
                continue
            for group in _groups(rings):
                xs = [p[0] for r in group for p in r]
                ys = [p[1] for r in group for p in r]
                cx, cy = (min(xs) + max(xs)) / 2.0, (min(ys) + max(ys)) / 2.0
                col_groups.append((cx, cy, max(xs) - min(xs), max(ys) - min(ys), group))
        # ترتيب جشع بأقرب جار انطلاقاً من أقصى اليسار
        ordered = []
        if col_groups:
            col_groups.sort(key=lambda g: (round(g[1] / 12.0), g[0]))
            cur = col_groups.pop(0)
            ordered.append(cur)
            while col_groups:
                idx = min(range(len(col_groups)), key=lambda i: (col_groups[i][0] - cur[0]) ** 2 + (col_groups[i][1] - cur[1]) ** 2)
                cur = col_groups.pop(idx)
                ordered.append(cur)
        for cx, cy, w, h, group in ordered:
            thin = min(w, h) < 4.5
            ang = 90 if w > 3.5 * h else ((90 if w > h else 0) if thin else 45 + 30 * (len(order) % 3))
            eng.fill_rings(pat, group, angle=ang, spacing=spacing, stitch_len=7.0 if thin else stitch,
                           underlay=False if thin else underlay, pull=pull)
    pat.finish()
    return pat


def _groups(rings):
    """الحلقة الداخلية (اتجاه عكسي) تبقى مع الحلقة الخارجية السابقة (ثقب)."""
    out = []
    for r in rings:
        a = sum(r[i][0] * r[(i + 1) % len(r)][1] - r[(i + 1) % len(r)][0] * r[i][1] for i in range(len(r)))
        if a < 0 and out:
            out[-1].append(r)
        else:
            out.append([r])
    return out


def band(W, H, style='kabyle', seed=None, fabric='woven', density='normal'):
    return build(band_objects(W, H, style, seed), fabric, density)


def panel(W, H, style='tuareg', seed=None, fabric='woven', density='normal'):
    return build(panel_objects(W, H, style, seed), fabric, density)
