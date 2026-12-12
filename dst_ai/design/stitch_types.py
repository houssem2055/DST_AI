# -*- coding: utf-8 -*-
"""
أنواع غرز إضافية للتصميم اليدوي (مثل أشرطة Outlines و Fills في Wilcom) — بلا واجهة، يستعملها manual.emit.

الحواف (كائن 'run' مع p['style']):
  run جري · zigzag متعرج · estitch غرزة البطانية (E) · diamond زخرفة معيّنات · wave موجة · stem غرزة الساق
التعبئة (كائن 'fill' مع p['pattern']):
  tatami (الافتراضية في المحرك) · satin تعبئة ساتان · contour كنتور · spiral حلزوني · radial شعاعي ·
  circles دوائر متحدة المركز · wave أمواج · pattern مزخرفة (معيّنات) · cross غرزة الصليب · stipple تنقيط متعرّج

كل الحسابات بالمليمتر. الأشكال تُبنى بـ shapely (حلقات متداخلة = ثقوب، قاعدة زوجي/فردي).
"""
import math

import numpy as np
from shapely.geometry import LineString, MultiLineString, Point, Polygon
from shapely.geometry.polygon import orient
from shapely.ops import unary_union

from dst_ai.engine import embroidery_engine as eng

OUTLINE_STYLES = [('run', 'جري'), ('zigzag', 'متعرج'), ('estitch', 'غرزة البطانية (E)'), ('diamond', 'زخرفة معيّنات'),
                  ('wave', 'موجة'), ('stem', 'غرزة الساق')]

# ----------------------------------------------------------------------------
# أدوات هندسية
# ----------------------------------------------------------------------------
def geom(rings):
    """الحلقات ← شكل shapely (التداخل الفردي = ثقب)."""
    g = None
    for r in rings:
        if len(r) < 3:
            continue
        p = Polygon(r).buffer(0)
        if p.is_empty:
            continue
        g = p if g is None else g.symmetric_difference(p)
    return g if g is not None else Polygon()


def _lines(g):
    """كل الخطوط في نتيجة تقاطع (LineString / Multi / Collection)."""
    if g.is_empty:
        return []
    if isinstance(g, LineString):
        return [list(g.coords)]
    if isinstance(g, MultiLineString):
        return [list(x.coords) for x in g.geoms]
    out = []
    for x in getattr(g, 'geoms', []):
        out += _lines(x)
    return out


def _polys(g):
    if g.is_empty:
        return []
    if isinstance(g, Polygon):
        return [g]
    return [p for p in getattr(g, 'geoms', []) if isinstance(p, Polygon) and not p.is_empty]


def _normals(P, closed):
    n = len(P)
    if closed:
        prev, nxt = np.roll(P, 1, 0), np.roll(P, -1, 0)
    else:
        prev = np.vstack([P[:1], P[:-1]])
        nxt = np.vstack([P[1:], P[-1:]])
    t = nxt - prev
    t /= np.linalg.norm(t, axis=1, keepdims=True) + 1e-9
    return np.stack([-t[:, 1], t[:, 0]], 1) if n else t


def _go(pat, q, g=None, link=0.0):
    """انتقال للنقطة q: بغرزة مباشرة إن كانت قريبة والطريق داخل الشكل (بلا قص)، وإلا move_to."""
    if (g is not None and pat.pos is not None and not pat.need_tie_in and 0.05 < math.dist(pat.pos, q) <= link
            and g.buffer(0.3).contains(LineString([pat.pos, q]))):
        pat.stitch(*q)
    else:
        pat.move_to(*q)


def _clip_emit(pat, lines, stitch_len, min_len=0.6, g=None, link=0.0):
    """خطوط مقصوصة ← غرز: كل خط يبدأ من الطرف الأقرب لموضع الإبرة؛ الوصل داخل الشكل بغرزة لا بقص."""
    for ln in lines:
        if len(ln) < 2 or LineString(ln).length < min_len:
            continue
        if pat.pos is not None and math.dist(pat.pos, ln[-1]) < math.dist(pat.pos, ln[0]):
            ln = ln[::-1]
        pts = eng.resample([tuple(q) for q in ln], stitch_len, closed=False)
        _go(pat, pts[0], g, link)
        for q in pts[1:]:
            pat.stitch(*q)


def _nearest_order(lines, start=None):
    """ترتيب الخطوط بأقرب طرف (جار أقرب) — لأقل قفزات عند تقطع الأقواس."""
    rest = [ln for ln in lines if len(ln) >= 2]
    out = []
    cur = start
    while rest:
        if cur is None:
            ln = rest.pop(0)
        else:
            i = min(range(len(rest)), key=lambda j: min(math.dist(cur, rest[j][0]), math.dist(cur, rest[j][-1])))
            ln = rest.pop(i)
            if math.dist(cur, ln[-1]) < math.dist(cur, ln[0]):
                ln = ln[::-1]
        out.append(ln)
        cur = ln[-1]
    return out


def _rot(P, a):
    c, s = math.cos(a), math.sin(a)
    P = np.asarray(P, float)
    return np.stack([P[:, 0] * c - P[:, 1] * s, P[:, 0] * s + P[:, 1] * c], 1)


# ----------------------------------------------------------------------------
# الحواف
# ----------------------------------------------------------------------------
def outline(pts, style, width=2.0, pitch=1.0, stitch_len=2.5):
    """مسار (نقاط) ← نقاط الغرز حسب نوع الحافة. width: عرض الزخرفة، pitch: خطوتها."""
    pts = [tuple(q) for q in pts]
    closed = len(pts) > 2 and math.dist(pts[0], pts[-1]) < 1e-6
    if style == 'run' or len(pts) < 2:
        return eng.resample(pts, stitch_len, closed=False)
    h = max(0.3, width / 2)
    if style == 'zigzag':
        P = np.array(eng.resample(pts, max(pitch, 0.3) / 2, closed=False))
        N = _normals(P, closed)
        sgn = np.where(np.arange(len(P)) % 2 == 0, 1.0, -1.0)[:, None]
        return [tuple(q) for q in P + N * h * sgn]
    if style == 'estitch':
        P = np.array(eng.resample(pts, max(pitch, 1.0), closed=False))
        N = _normals(P, closed)
        out = []
        for p, n in zip(P, N):
            out += [tuple(p), tuple(p + n * width), tuple(p)]
        return out
    if style == 'diamond':
        P = np.array(eng.resample(pts, max(pitch, 1.5), closed=False))
        if len(P) < 2:
            return [tuple(q) for q in P]
        M = (P[1:] + P[:-1]) / 2
        Nm = _normals(P, closed)
        Nm = (Nm[1:] + Nm[:-1]) / 2
        fw = [tuple(P[0])]
        for i in range(len(M)):
            fw += [tuple(M[i] + Nm[i] * h), tuple(P[i + 1])]
        bw = []
        for i in range(len(M) - 1, -1, -1):
            bw += [tuple(M[i] - Nm[i] * h), tuple(P[i])]
        return fw + bw
    if style == 'wave':
        P = np.array(eng.resample(pts, 0.3, closed=False))
        N = _normals(P, closed)
        s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))])
        lam = max(pitch, 1.0) * 4
        W = P + N * (h * np.sin(2 * math.pi * s / lam))[:, None]
        return eng.resample([tuple(q) for q in W], min(stitch_len, lam / 4), closed=False)
    if style == 'stem':                              # خطوتان للأمام وخطوة للخلف بإزاحة جانبية صغيرة
        P = np.array(eng.resample(pts, stitch_len / 2, closed=False))
        N = _normals(P, closed)
        out = [tuple(P[0])]
        for i in range(len(P) - 2):
            out += [tuple(P[i + 2]), tuple(P[i + 1] + N[i + 1] * 0.35)]
        out.append(tuple(P[-1]))
        return out
    return eng.resample(pts, stitch_len, closed=False)


# ----------------------------------------------------------------------------
# التعبئة
# ----------------------------------------------------------------------------
def _edge_underlay(pat, g):
    """بطانة حافة: جري داخل الحدود بـ 0.4 مم (يثبّت القماش قبل التعبئة)."""
    for poly in _polys(g.buffer(-0.4)):
        if poly.area < 20:
            continue
        for ring in [poly.exterior] + list(poly.interiors):
            r = list(ring.coords)[:-1]
            if len(r) >= 3:
                pts = eng.resample(r, 2.5, closed=True)
                pat.move_to(*pts[0])
                for q in pts[1:]:
                    pat.stitch(*q)


def _rows(g, angle, spacing, curve=None, x_step=0.4):
    """صفوف متوازية بزاوية angle (اختيارياً منحنية: curve(x) إزاحة عمودية) مقصوصة على الشكل، متناوبة الاتجاه."""
    a = math.radians(angle)
    x0, y0, x1, y1 = g.bounds
    c = np.array([(x0 + x1) / 2, (y0 + y1) / 2])
    R = math.hypot(x1 - x0, y1 - y0) / 2 + 2
    xs = np.arange(-R, R + x_step, x_step if curve else 2 * R)
    out = []
    for k, y in enumerate(np.arange(-R, R, spacing)):
        ys = y + (curve(xs) if curve else 0)
        P = _rot(np.stack([xs, np.broadcast_to(ys, xs.shape)], 1), a) + c
        segs = _lines(g.intersection(LineString(P)))
        if k % 2:
            segs = [s[::-1] for s in segs[::-1]]
        out += segs
    return out


def _contours(g, spacing):
    """حلقات متداخلة من الحافة للداخل (كل حلقة: قائمة نقاط مغلقة، الخارجية أولاً)."""
    levels = []
    d = spacing / 2
    while True:
        h = g.buffer(-d, join_style=1) if d else g
        ps = _polys(h)
        if not ps:
            break
        levels.append(ps)
        d += spacing
        if len(levels) > 400:
            break
    return levels


def _spiral(levels, stitch_len):
    """من حلقات الكنتور ← حلزون متصل (ينتقل تدريجياً من حلقة إلى التي داخلها) ما دام الشكل قطعة واحدة."""
    out = []
    cur = None
    for k in range(len(levels)):
        if len(levels[k]) != 1:
            break
        A = list(orient(levels[k][0], 1).exterior.coords)[:-1]
        A = np.array(eng.resample(A, stitch_len, closed=True)[:-1])
        if cur is not None:
            i = int(np.argmin(np.linalg.norm(A - cur, axis=1)))
            A = np.roll(A, -i, 0)
        nxt = levels[k + 1] if k + 1 < len(levels) and len(levels[k + 1]) == 1 else None
        if nxt is None:
            out += [tuple(q) for q in A] + [tuple(A[0])]
            return out, k + 1
        B = list(orient(nxt[0], 1).exterior.coords)[:-1]
        B = np.array(eng.resample(B, stitch_len, closed=True)[:-1])
        j = int(np.argmin(np.linalg.norm(B - A[0], axis=1)))
        B = np.roll(B, -j, 0)
        idx = np.linspace(0, len(B), len(A), endpoint=False).astype(int) % len(B)
        t = (np.arange(len(A)) / len(A))[:, None]
        S = A * (1 - t) + B[idx] * t
        out += [tuple(q) for q in S]
        cur = S[-1]
    return out, len(levels)


def _contour_dfs(pat, levels, k, parent, g, sl):
    """حلقات الكنتور بعمق أولاً: كل فص يكتمل حتى مركزه قبل الانتقال للفص التالي (قصّات أقل، بلا خيوط عابرة)."""
    if k >= len(levels):
        return
    kids = [q for q in levels[k] if parent is None or parent.contains(q.representative_point())]
    while kids:
        if pat.pos is not None:
            kids.sort(key=lambda q: q.exterior.distance(Point(pat.pos)))
        poly = kids.pop(0)
        for ring in [poly.exterior] + list(poly.interiors):
            r = list(ring.coords)
            if pat.pos is not None:
                i = int(np.argmin([math.dist(pat.pos, q) for q in r[:-1]]))
                r = r[i:-1] + r[:i + 1]
            _clip_emit(pat, [r], sl, g=g, link=4.0)
        _contour_dfs(pat, levels, k + 1, poly, g, sl)


def _hilbert(order):
    """نقاط منحنى هيلبرت على شبكة 2^order (تملأ المساحة بخط واحد متصل)."""
    n = 1 << order
    pts = []
    for d in range(n * n):
        x = y = 0
        t = d
        s = 1
        while s < n:
            rx = 1 & (t // 2)
            ry = 1 & (t ^ rx)
            if ry == 0:
                if rx == 1:
                    x, y = s - 1 - x, s - 1 - y
                x, y = y, x
            x += s * rx
            y += s * ry
            t //= 4
            s *= 2
        pts.append((x, y))
    return pts


def _chaikin(P, n=2):
    P = np.asarray(P, float)
    for _ in range(n):
        if len(P) < 3:
            break
        Q = np.empty((2 * (len(P) - 1), 2))
        Q[0::2] = 0.75 * P[:-1] + 0.25 * P[1:]
        Q[1::2] = 0.25 * P[:-1] + 0.75 * P[1:]
        P = np.vstack([P[:1], Q, P[-1:]])
    return P


# ----------------------------------------------------------------------------
# أنواع الغرز (مثل قائمة Wilcom) — كل نوع: اسمه، إعداداته الخاصة وقيمها الافتراضية
# مواصفة الإعداد: (المفتاح، العنوان، أدنى، أعلى، خطوة) — أو (المفتاح، العنوان، {قيمة: اسم}) لقائمة اختيار
# ----------------------------------------------------------------------------
_A = ('angle', 'زاوية الغرز°', 0, 179, 5)
_S = ('spacing', 'الكثافة: المسافة (مم)', 0.25, 3.0, 0.02)
_L = ('len', 'طول الغرزة (مم)', 1.0, 7.0, 0.1)
_U = ('underlay', 'بطانة', None, None, None)
_P = ('pull', 'تعويض الشد (مم)', 0.0, 1.0, 0.05)
STITCH_TYPES = [
    # key, الاسم العربي، الاسم في Wilcom، الإعدادات، القيم الافتراضية عند الاختيار
    ('satin', 'ساتان', 'Satin', [_A, ('spacing', 'الكثافة: المسافة (مم)', 0.2, 1.2, 0.02), _U, _P],
     {'spacing': 0.4}),
    ('raised', 'ساتان بارز', 'Satin Raised', [_A, ('spacing', 'الكثافة: المسافة (مم)', 0.2, 1.0, 0.02),
                                             ('lift', 'طبقات الرفع', 1, 4, 1), _P], {'spacing': 0.32, 'lift': 2}),
    ('zigzag', 'متعرج', 'Zigzag', [_A, ('spacing', 'المسافة بين الأسنان (مم)', 0.6, 5.0, 0.1), _U], {'spacing': 1.6}),
    ('estitch', 'غرزة E', 'E Stitch', [_A, ('spacing', 'طول السن = عرض الصف (مم)', 1.0, 8.0, 0.1),
                                      ('pitch', 'المسافة بين الأسنان (مم)', 0.5, 6.0, 0.1), _L], {'spacing': 3.0, 'pitch': 1.5}),
    ('tatami', 'تاتامي', 'Tatami', [_A, _S, _L, _P, _U, ('gradient', 'تدرّج: كثافة النهاية (0 = بدون)', 0.0, 4.0, 0.1)],
     {'spacing': 0.42}),
    ('coil', 'لولبي', 'Coil', [_A, ('spacing', 'المسافة بين الصفوف (مم)', 1.0, 6.0, 0.1),
                               ('coil_r', 'نصف قطر اللفة (مم)', 0.5, 4.0, 0.1), ('pitch', 'تقدّم اللفة (مم)', 0.3, 4.0, 0.1)],
     {'spacing': 2.2, 'coil_r': 1.4, 'pitch': 1.4}),
    ('square', 'مربعات', 'Square', [_A, ('spacing', 'المسافة بين الصفوف (مم)', 0.8, 6.0, 0.1),
                                    ('cell', 'حجم المربع (مم)', 0.8, 8.0, 0.1), _L], {'spacing': 1.6, 'cell': 2.0}),
    ('double_square', 'مربعات مزدوجة', 'Double Square', [_A, ('spacing', 'المسافة بين الصفوف (مم)', 0.8, 6.0, 0.1),
                                                         ('cell', 'حجم المربع (مم)', 0.8, 8.0, 0.1), _L],
     {'spacing': 1.6, 'cell': 2.0}),
    ('island_coil', 'لولب الجزر', 'Island Coil', [('spacing', 'المسافة بين اللفات (مم)', 0.35, 4.0, 0.05), _L],
     {'spacing': 0.6}),
    ('string', 'خيوط مشدودة', 'String', [('chords', 'عدد النقاط على الحافة', 12, 200, 2),
                                         ('skip', 'القفز بين النقاط', 2, 90, 1)], {'chords': 60, 'skip': 23}),
    ('pattern', 'تقسيم مبرمج', 'Program Split', [_A, _S, _L, ('motif_size', 'حجم النقش (مم)', 2.0, 20.0, 0.5), _U],
     {'spacing': 0.42, 'motif_size': 6.0}),
    ('motif', 'تعبئة زخرفية', 'Motif Fill', [('motif', 'الزخرفة', {'diamond': 'معيّن', 'star': 'نجمة', 'heart': 'قلب',
                                                                  'circle': 'دائرة', 'cross': 'صليب'}),
                                             ('cell', 'حجم الزخرفة (مم)', 2.0, 20.0, 0.5),
                                             ('gap', 'المسافة بينها (مم)', 0.0, 10.0, 0.5)],
     {'motif': 'diamond', 'cell': 5.0, 'gap': 0.0}),
    ('cross', 'غرزة الصليب', 'Cross Stitch', [('cell', 'حجم الخانة (مم)', 1.0, 8.0, 0.1),
                                              ('passes', 'عدد التكرار', 1, 3, 1)], {'cell': 2.5, 'passes': 1}),
    ('contour', 'كنتور', 'Contour', [_A, ('spacing', 'المسافة بين الخطوط (مم)', 0.3, 3.0, 0.05), _L, _U],
     {'spacing': 0.6, 'angle': 0.0}),
    ('spiral', 'حلزوني', 'Spiral', [('spacing', 'المسافة بين اللفات (مم)', 0.35, 4.0, 0.05), _L], {'spacing': 0.6}),
    ('offset', 'إزاحة الحواف', 'Offset', [('spacing', 'المسافة بين الحلقات (مم)', 0.35, 4.0, 0.05), _L], {'spacing': 0.6}),
    ('stipple', 'تنقيط', 'Stipple Fill', [('cell', 'حجم الخطوة (مم)', 0.8, 5.0, 0.1), _L], {'cell': 1.3, 'len': 2.0}),
    ('stipple_back', 'تنقيط بغرزة الرجوع', 'Stipple Backstitch', [('cell', 'حجم الخطوة (مم)', 0.8, 5.0, 0.1), _L],
     {'cell': 1.6, 'len': 2.0}),
    ('stipple_stem', 'تنقيط بغرزة الساق', 'Stipple Stemstitch', [('cell', 'حجم الخطوة (مم)', 0.8, 5.0, 0.1), _L],
     {'cell': 1.6, 'len': 2.4}),
    ('photo', 'ساتان فوتوغرافي', 'Photo Satin', [_A, ('spacing', 'أكثف مسافة (مم)', 0.25, 1.0, 0.05),
                                                 ('spacing_max', 'أخف مسافة (مم)', 0.6, 4.0, 0.1)],
     {'spacing': 0.35, 'spacing_max': 2.0}),
    ('sequin', 'ترتر يملأ الشكل', 'Sequin Column Fill', [('size', 'قطر الترترة (مم)', 2.0, 9.0, 0.5),
                                                          ('gap', 'المسافة بينها (مم)', 0.0, 5.0, 0.25)],
     {'size': 5.0, 'gap': 0.5}),
    ('wave', 'أمواج', 'Wave', [_A, ('spacing', 'المسافة بين الصفوف (مم)', 0.3, 3.0, 0.05),
                              ('wave_len', 'طول الموجة (مم)', 3.0, 40.0, 1.0), ('wave_amp', 'ارتفاع الموجة (مم)', 0.5, 10.0, 0.5)],
     {'spacing': 0.5, 'wave_len': 12.0, 'wave_amp': 2.0}),
    ('radial', 'شعاعي', 'Radial', [('spacing', 'المسافة عند الحافة (مم)', 0.3, 3.0, 0.05), _L], {'spacing': 0.42}),
    ('circles', 'دوائر', 'Circles', [('spacing', 'المسافة بين الدوائر (مم)', 0.3, 3.0, 0.05), _L], {'spacing': 0.42}),
]
TYPE_NAMES = {k: ar for k, ar, *_ in STITCH_TYPES}
TYPE_SPECS = {k: sp for k, _, _, sp, _ in STITCH_TYPES}
TYPE_DEFAULTS = {k: d for k, *_, d in STITCH_TYPES}
FILL_PATTERNS = [(k, ar) for k, ar, *_ in STITCH_TYPES]
PHOTO = None       # دالة (x, y) ← عتمة 0..1 تضبطها الواجهة من صورة التتبّع (لـ Photo Satin)


def _stitch_path(pat, pts, g=None, link=0.0):
    if len(pts) < 2:
        return
    _go(pat, tuple(pts[0]), g, link)
    for q in pts[1:]:
        pat.stitch(*q)


def _motif_shape(kind, c, s):
    """زخرفة صغيرة (مسار مغلق) مركزها c وقطرها s."""
    cx, cy = c
    r = s / 2
    if kind == 'circle':
        return [(cx + r * math.cos(t), cy + r * math.sin(t)) for t in np.linspace(0, 2 * math.pi, 17)]
    if kind == 'star':
        pts = [(cx + (r if i % 2 == 0 else r * 0.42) * math.cos(math.pi / 2 + i * math.pi / 5),
                cy + (r if i % 2 == 0 else r * 0.42) * math.sin(math.pi / 2 + i * math.pi / 5)) for i in range(10)]
        return pts + [pts[0]]
    if kind == 'heart':
        t = np.linspace(0, 2 * math.pi, 25)
        x, y = 16 * np.sin(t) ** 3, 13 * np.cos(t) - 5 * np.cos(2 * t) - 2 * np.cos(3 * t) - np.cos(4 * t)
        return [(cx + a * r / 17, cy + b * r / 17) for a, b in zip(x, y)]
    if kind == 'cross':
        return [(cx - r, cy), (cx + r, cy), (cx, cy), (cx, cy + r), (cx, cy - r), (cx, cy)]
    return [(cx, cy + r), (cx + r * 0.7, cy), (cx, cy - r), (cx - r * 0.7, cy), (cx, cy + r)]


def _sequin(pat, c, size):
    c = np.asarray(c, float)
    rad = size / 2
    for a in np.linspace(0, 2 * math.pi, 13):
        pat.stitch(*(c + rad * np.array([math.cos(a), math.sin(a)])))
    for a in (0, 2, 4):
        d = rad * np.array([math.cos(a * math.pi / 3), math.sin(a * math.pi / 3)])
        pat.stitch(*(c + d))
        pat.stitch(*(c - d))
    pat.stitch(*c)


def _true_contour(g, angle, spacing):
    """خطوط تتبع الحافتين (Contour في Wilcom): لكل موضع على المحور نقسم المسافة بين الحافة السفلى والعليا بالتساوي."""
    a = math.radians(angle)
    x0, y0, x1, y1 = g.bounds
    c = np.array([(x0 + x1) / 2, (y0 + y1) / 2])
    R = math.hypot(x1 - x0, y1 - y0) / 2 + 1
    gl = []
    for poly in _polys(g):
        xs = np.arange(-R, R, 0.5)
        lo, hi = [], []
        for x in xs:
            ln = _rot(np.array([[x, -R], [x, R]]), a) + c
            segs = _lines(poly.intersection(LineString(ln)))
            if not segs:
                lo.append(np.nan)
                hi.append(np.nan)
                continue
            ys = [(_rot(np.asarray(s) - c, -a))[:, 1] for s in segs]
            lo.append(min(y.min() for y in ys))
            hi.append(max(y.max() for y in ys))
        lo, hi = np.array(lo), np.array(hi)
        ok = ~np.isnan(lo)
        if ok.sum() < 2:
            continue
        n = max(1, int(np.nanmax(hi - lo) / spacing))
        for k in range(n + 1):
            t = (k + 0.5) / (n + 1)
            Y = lo + (hi - lo) * t
            P = _rot(np.stack([xs[ok], Y[ok]], 1), a) + c
            segs = _lines(poly.intersection(LineString(P)))
            gl += [s[::-1] for s in segs] if k % 2 else segs
    return gl


def _stipple_path(g, cs):
    x0, y0, x1, y1 = g.bounds
    order = max(1, math.ceil(math.log2(max(x1 - x0, y1 - y0) / cs + 1)))
    if order > 9:
        order, cs = 9, max(x1 - x0, y1 - y0) / 511
    runs, cur = [], []
    for i, j in _hilbert(order):
        q = (x0 + (i + 0.5) * cs, y0 + (j + 0.5) * cs)
        if q[0] <= x1 and q[1] <= y1 and g.contains(Point(q)):
            cur.append(q)
        elif cur:
            runs.append(cur)
            cur = []
    if cur:
        runs.append(cur)
    return [[tuple(q) for q in _chaikin(r, 2)] for r in runs if len(r) >= 2]


def fill(pat, rings, p, fabric_pull=0.0):
    """تعبئة بنوع الغرز p['pattern'] وإعداداته."""
    g = geom(rings)
    pull = p.get('pull', 0.0) + fabric_pull
    if pull:
        g = g.buffer(pull, join_style=2)
    if g.is_empty:
        return
    kind = p.get('pattern', 'tatami')
    d = TYPE_DEFAULTS.get(kind, {})
    v = lambda k, dflt=None: float(p[k]) if p.get(k) is not None else float(d.get(k, dflt))   # noqa: E731
    sp = max(0.2, v('spacing', 0.42))
    ang = v('angle', 45.0)
    sl = v('len', 3.5)
    ring_list = [list(r.coords)[:-1] for pl in _polys(g) for r in [pl.exterior, *pl.interiors]]
    if p.get('underlay') and kind in ('satin', 'zigzag', 'contour', 'pattern', 'tatami', 'photo'):
        _edge_underlay(pat, g)
    if kind == 'tatami':
        eng.fill_rings(pat, ring_list, angle=ang, spacing=sp, stitch_len=sl, underlay=p.get('underlay', True), pull=0.0)
    elif kind in ('satin', 'zigzag'):                    # صفوف كاملة؛ الماكينة تقسم ما زاد عن 7 مم
        eng.emit_segments(pat, eng.scan_segments(ring_list, ang, sp), ang, 7.0, stagger=False)
    elif kind == 'raised':                               # طبقات رفع متعامدة ثم ساتان كثيف فوقها (3D)
        for i in range(int(v('lift', 2))):
            la = ang + 90 if i % 2 == 0 else ang + 45
            eng.emit_segments(pat, eng.scan_segments([list(r.coords)[:-1] for pl in _polys(g.buffer(-0.5))
                                                      for r in [pl.exterior, *pl.interiors]], la, 1.0), la, 4.0)
        eng.emit_segments(pat, eng.scan_segments(ring_list, ang, sp), ang, 7.0, stagger=False)
    elif kind == 'estitch':
        pitch = v('pitch', 1.5)
        for ln in _rows(g, ang, sp):
            P = np.array(eng.resample([tuple(q) for q in ln], pitch, closed=False))
            if len(P) < 2:
                continue
            n0 = np.array([-math.sin(math.radians(ang)), math.cos(math.radians(ang))])   # كل الأسنان لنفس الجهة
            out = []
            for q in P:
                seg = _lines(g.intersection(LineString([tuple(q), tuple(q + n0 * sp * 0.9)])))
                tip = seg[0][-1] if seg and math.dist(seg[0][0], q) < 0.05 else None     # السن يُقص عند الحافة
                out += [tuple(q), tuple(tip), tuple(q)] if tip is not None and math.dist(tip, q) > 0.4 else [tuple(q)]
            _stitch_path(pat, out, g, 4.0)
    elif kind == 'coil':
        r, pitch = v('coil_r', 1.4), v('pitch', 1.0)
        a = math.radians(ang)
        x0, y0, x1, y1 = g.bounds
        c = np.array([(x0 + x1) / 2, (y0 + y1) / 2])
        R = math.hypot(x1 - x0, y1 - y0) / 2 + 2
        lines = []
        for k, y in enumerate(np.arange(-R, R, sp)):
            t = np.arange(0, 2 * R / pitch * 2 * math.pi, 0.5)
            X = -R + t / (2 * math.pi) * pitch + r * np.cos(t)
            Y = y + r * np.sin(t)
            P = _rot(np.stack([X, Y], 1), a) + c
            segs = _lines(g.intersection(LineString(P)))
            lines += [s[::-1] for s in segs[::-1]] if k % 2 else segs
        _clip_emit(pat, lines, min(sl, 1.2), g=g, link=4.0)
    elif kind in ('square', 'double_square'):
        cell = v('cell', 2.0)
        sq = lambda x, ph=0.0: (cell / 2) * np.sign(np.sin(math.pi * (x / cell + ph)))   # noqa: E731
        lines = _rows(g, ang, sp, curve=sq, x_step=cell / 8)
        if kind == 'double_square':
            lines += _rows(g, ang, sp, curve=lambda x: sq(x, 1.0), x_step=cell / 8)
        _clip_emit(pat, lines, sl, g=g, link=4.0)
    elif kind == 'island_coil':                          # حلزون مستقل لكل جزيرة (قطعة) من الشكل
        for poly in sorted(_polys(g), key=lambda q: -q.area):
            levels = _contours(poly, sp)
            path, k = _spiral(levels, min(sl, 2.5))
            _stitch_path(pat, path, g, 8.0)
            if k < len(levels):
                _contour_dfs(pat, levels, k, levels[k - 1][0] if k else None, g, sl)
    elif kind == 'string':                               # خيوط مشدودة بين نقاط الحافة (فن الخيوط)
        n, skip = int(v('chords', 60)), int(v('skip', 23))
        for poly in _polys(g):
            B = eng.resample(list(poly.exterior.coords)[:-1], poly.exterior.length / n, closed=True)[:n]
            if len(B) < 4:
                continue
            i, seen = 0, set()
            path = [B[0]]
            while i not in seen:
                seen.add(i)
                j = (i + skip) % len(B)
                if g.buffer(0.3).contains(LineString([B[i], B[j]])):
                    path.append(B[j])
                else:                                    # الوتر يخرج من الشكل: نمر على الحافة بدله
                    path += eng.resample([B[(i + t) % len(B)] for t in range(1, skip + 1)], 3.0, closed=False)
                i = j
            _stitch_path(pat, path, g, 4.0)
    elif kind == 'pattern':                              # تاتامي بنقاط إبرة مرتبة على خطوط معيّنات
        a = math.radians(ang)
        L, Pd = sl, v('motif_size', 6.0)
        x0, y0, x1, y1 = g.bounds
        c = np.array([(x0 + x1) / 2, (y0 + y1) / 2])
        for ln in _rows(g, ang, sp):
            Q = _rot(np.asarray(ln) - c, -a)
            xa, xb, y = Q[0, 0], Q[-1, 0], Q[0, 1]
            ph = abs(((y / Pd) % 2) - 1) * L / 2
            lo, hi = min(xa, xb), max(xa, xb)
            ks = np.arange(math.floor((lo - ph) / L), math.ceil((hi - ph) / L) + 1)
            xs = [lo] + [x for x in (ph + ks * L) if lo + 0.3 < x < hi - 0.3] + [hi]
            if xb < xa:
                xs = xs[::-1]
            P = _rot(np.array([(x, y) for x in xs]), a) + c
            if pat.pos is not None and math.dist(pat.pos, P[-1]) < math.dist(pat.pos, P[0]):
                P = P[::-1]
            _stitch_path(pat, [tuple(q) for q in P], g, 3.0)
    elif kind == 'motif':
        cell, gap = v('cell', 5.0), v('gap', 1.0)
        step = cell + gap
        x0, y0, x1, y1 = g.bounds
        for k, y in enumerate(np.arange(y0 + step / 2, y1, step * 0.87)):
            xs = np.arange(x0 + step / 2 + (step / 2 if k % 2 else 0), x1, step)
            if k % 2:
                xs = xs[::-1]
            for x in xs:
                if not g.buffer(cell * 0.3).contains(Point(x, y)):
                    continue
                m = _motif_shape(p.get('motif') or d.get('motif', 'diamond'), (x, y), cell)
                for part in _lines(g.intersection(LineString(m))):      # الزخارف عند الحافة تُقص عليها
                    if LineString(part).length > 0.8:
                        _stitch_path(pat, eng.resample(part, min(sl, 1.6), closed=False), g, step * 1.6)
    elif kind == 'cross':
        cs = v('cell', 2.5)
        x0, y0, x1, y1 = g.bounds
        for k, y in enumerate(np.arange(y0, y1, cs)):
            xs = np.arange(x0, x1, cs)
            if k % 2:
                xs = xs[::-1]
            for x in xs:
                if not g.contains(Point(x + cs / 2, y + cs / 2)):
                    continue
                bl, br, tl, tr = (x, y), (x + cs, y), (x, y + cs), (x + cs, y + cs)
                seq = [bl, tr, br, tl, bl, br] if k % 2 == 0 else [br, tl, bl, tr, br, bl]
                for _ in range(int(v('passes', 1)) - 1):
                    seq = seq[:5] + seq[:5] + seq[5:]
                _stitch_path(pat, seq, g, cs * 1.5)
    elif kind == 'contour':
        _clip_emit(pat, _true_contour(g, ang, sp), sl, g=g, link=4.0)
    elif kind in ('offset', 'spiral'):
        levels = _contours(g, sp)
        k = 0
        if kind == 'spiral':
            path, k = _spiral(levels, min(sl, 2.5))
            _stitch_path(pat, path, g, 8.0)
        if k < len(levels):
            _contour_dfs(pat, levels, k, levels[k - 1][0] if k else None, g, sl)
    elif kind in ('stipple', 'stipple_back', 'stipple_stem'):
        style = {'stipple': 'run', 'stipple_back': 'back', 'stipple_stem': 'stem'}[kind]
        for path in _stipple_path(g, v('cell', 1.3)):
            pts = eng.resample(path, min(sl, 2.4), closed=False)
            if style == 'back':                          # غرزة الرجوع: كل غرزة تعود نصف خطوة ثم تتقدم
                P = np.array(pts)
                pts = [tuple(P[0])]
                for i in range(1, len(P)):
                    pts += [tuple(P[i]), tuple((P[i] + P[i - 1]) / 2), tuple(P[i])]
            elif style == 'stem':
                pts = outline(path, 'stem', stitch_len=min(sl, 2.4))
            _stitch_path(pat, pts, g, 6.0)
    elif kind == 'photo':                                # كثافة الساتان تتبع عتمة صورة التتبّع (أو تدرجاً)
        smin, smax = sp, max(sp + 0.1, v('spacing_max', 2.0))
        x0, y0, x1, y1 = g.bounds
        dark = PHOTO or (lambda x, y: 1 - (y - y0) / max(y1 - y0, 1e-9))
        a = math.radians(ang)
        lines = []
        for k, ln in enumerate(_rows(g, ang, smin)):
            P = np.array(ln)
            L = np.linalg.norm(P[-1] - P[0])
            n = max(1, int(L / 2.0))
            for j in range(n):
                q0, q1 = P[0] + (P[-1] - P[0]) * j / n, P[0] + (P[-1] - P[0]) * (j + 1) / n
                m = (q0 + q1) / 2
                want = smin + (smax - smin) * (1 - max(0.0, min(1.0, dark(*m))))
                if k % max(1, int(round(want / smin))) == 0:
                    lines.append([tuple(q0), tuple(q1)])
        _clip_emit(pat, _nearest_order(lines, pat.pos), 7.0, min_len=0.3, g=g, link=3.0)
    elif kind == 'sequin':
        size, gap = v('size', 5.0), v('gap', 0.5)
        step = size + gap
        x0, y0, x1, y1 = g.bounds
        for k, y in enumerate(np.arange(y0 + step / 2, y1, step * 0.87)):
            xs = np.arange(x0 + step / 2 + (step / 2 if k % 2 else 0), x1, step)
            if k % 2:
                xs = xs[::-1]
            for x in xs:
                if g.contains(Point(x, y).buffer(size / 2 * 0.9)):
                    _go(pat, (x, y), g, step * 1.6)
                    _sequin(pat, (x, y), size)
    elif kind in ('radial', 'circles'):
        c = g.centroid if g.contains(g.centroid) else g.representative_point()
        cx, cy = c.x, c.y
        x0, y0, x1, y1 = g.bounds
        R = max(math.hypot(x - cx, y - cy) for x in (x0, x1) for y in (y0, y1)) + 1
        lines = []
        if kind == 'radial':
            n = max(12, int(2 * math.pi * R / (sp * 2.5)))
            for i in range(n):
                th = 2 * math.pi * i / n
                f = 0.0 if i % 8 == 0 else 0.12 if i % 4 == 0 else 0.25 if i % 2 == 0 else 0.4
                dd = (math.cos(th), math.sin(th))
                segs = _lines(g.intersection(LineString([(cx + dd[0] * R * f, cy + dd[1] * R * f),
                                                         (cx + dd[0] * R, cy + dd[1] * R)])))
                lines += [s[::-1] for s in segs] if i % 2 else segs
        else:
            r = sp * 1.5
            while r < R:
                m = max(16, int(2 * math.pi * r / 0.5))
                ring = [(cx + r * math.cos(2 * math.pi * j / m), cy + r * math.sin(2 * math.pi * j / m)) for j in range(m + 1)]
                lines += _lines(g.intersection(LineString(ring)))
                r += sp * 1.5
            lines = _nearest_order(lines, pat.pos)
        _clip_emit(pat, lines, sl, g=g, link=16.0)
    elif kind == 'wave':
        lam, amp = v('wave_len', 12.0), v('wave_amp', 2.0)
        lines = _rows(g, ang, sp, curve=lambda x: amp * np.sin(2 * math.pi * x / lam), x_step=0.25)
        _clip_emit(pat, lines, min(sl, lam / 6), min_len=0.8, g=g, link=4.0)
    else:
        eng.fill_rings(pat, ring_list, angle=ang, spacing=sp, stitch_len=sl, underlay=p.get('underlay', True), pull=0.0)
