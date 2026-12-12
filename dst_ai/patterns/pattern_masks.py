# -*- coding: utf-8 -*-
"""
فصالة القماش (الباترون) والمنطقة الآمنة للتطريز — الخطوة 2 و7 من خطة المستخدم.

كل قطعة = GarmentPattern بالمليمتر (مركز أفقي على x=0، الحافة العليا على y=0، Y للأعلى مثل DST):
  cut        مضلّع القماش بعد القص
  forbidden  [(الاسم، شكل)] : هامش الخياطة 12 مم، فتحة الرقبة، شريط السفية/الأزرار، البنسات، فتحة السحاب
  safe       = cut مُقلّص 12 مم − forbidden   ← الإبرة لا تخرج منها
  guide      منحنى مرجعي يتبع الحافة (الرقبة/المعصم/الذيل) لتوزيع الزخارف عليه

adaptive_layout يضع زخرفة بمقاس ثابت على المنحنى بخطوة ثابتة: المقاس الأكبر = تكرارات أكثر، لا تمطيط.
"""
import copy
import math

import numpy as np
from shapely.geometry import LineString, MultiLineString, Point, Polygon, box
from shapely.ops import unary_union

from dst_ai.patterns import sizing_table as ST

CUTS = {
    'v_neck': 'رقبة V (كاراكو)', 'square_neck': 'رقبة مربعة', 'round_neck': 'رقبة دائرية', 'u_neck': 'رقبة U (فرقاني)',
    'back_panel': 'ظهر', 'trapezoid_sleeve': 'كم شبه منحرف', 'bell_sleeve': 'كم مروحي قصير (بلوزة)',
    'straight_placket': 'فتحة القفطان الأمامية', 'full_bodice': 'صدرية الفرقاني', 'kabyle_square': 'صدر قبائلي مربع',
    'kabyle_round': 'صدر قبائلي دائري', 'hem_curve': 'ذيل / حاشية', 'sarouel_hem': 'حاشية السروال',
    'straight_border': 'شريط مستقيم',
}


class GarmentPattern:
    def __init__(self, name, cut, forbidden, guide_fn, size, seam=ST.SEAM_ALLOWANCE_MM):
        self.name, self.cut, self.size, self.seam = name, cut, size, seam
        self.forbidden = [('هامش الخياطة', cut.difference(cut.buffer(-seam, join_style=2)))] + list(forbidden)
        bad = unary_union([g for _, g in self.forbidden[1:]]) if forbidden else Polygon()
        self.safe = cut.buffer(-seam, join_style=2).difference(bad)
        self._gfn = guide_fn                              # d (مم من الحافة المرجعية) ← منحنى
        self.guide = self.guide_at(seam + 15.0)

    def guide_at(self, d):
        """منحنى التوزيع على بعد d مم من الحافة المرجعية (الرقبة/المعصم/الذيل)، مقصوصاً بالمنطقة الآمنة."""
        return None if self._gfn is None else self._clip_guide(self._gfn(d))

    def _clip_guide(self, guide):
        if guide is None:
            return None
        g = guide.intersection(self.safe)
        parts = [g] if isinstance(g, LineString) else [x for x in getattr(g, 'geoms', []) if isinstance(x, LineString)]
        parts = [p for p in parts if p.length > 5]
        if not parts:
            return None
        return parts[0] if len(parts) == 1 else MultiLineString(parts)

    def bounds(self):
        return self.cut.bounds

    def violations(self, pts):
        """عدد النقاط (غرز) خارج المنطقة الآمنة — يجب أن يكون 0."""
        if not len(pts):
            return 0
        return int((~self.contains_points(pts)).sum())

    def contains_points(self, xy):
        """فحص متجهي سريع لمصفوفة نقاط (N, 2) بالمليمتر داخل المنطقة الآمنة — يُستعمل في motifgen.sample(safe_zone=gp)."""
        arr = np.asarray(xy, float)
        if arr.ndim == 1:
            arr = arr[None, :]
        if len(arr) == 0:
            return np.zeros(0, bool)
        safe = self.safe.buffer(1e-6)
        try:
            import shapely
            if hasattr(shapely, 'contains_xy'):
                return np.asarray(shapely.contains_xy(safe, arr[:, 0], arr[:, 1]), bool)
        except Exception:
            pass
        from shapely.prepared import prep
        ps = prep(safe)
        return np.array([ps.contains(Point(float(x), float(y))) for x, y in arr], bool)

    def uv_to_xy(self, u, v=0.0):
        """تحويل إحداثيات منحنية (u على طول المنحنى المرجعي، v للداخل) → (x, y, angle_rad)."""
        if self.guide is None:
            return (0.0, 0.0, 0.0)
        line = self.guide if isinstance(self.guide, LineString) else max(self.guide.geoms, key=lambda g: g.length)
        u = max(0.0, min(float(u), line.length))
        eps = min(0.5, max(line.length * 0.005, 1e-3))
        p0 = line.interpolate(max(0.0, u - eps))
        p1 = line.interpolate(min(line.length, u + eps))
        pm = line.interpolate(u)
        ang = math.atan2(p1.y - p0.y, p1.x - p0.x)
        nx, ny = -math.sin(ang), math.cos(ang)
        return (pm.x + nx * v, pm.y + ny * v, ang)

    def to_objs(self):
        """الفصالة كخطوط إرشاد للتصميم اليدوي (لا تُطرّز): خط القص، حد المنطقة الآمنة، المنحنى المرجعي."""
        from dst_ai.design import manual as M
        out = []

        def rings(g):
            for p in ([g] if isinstance(g, Polygon) else list(getattr(g, 'geoms', []))):
                if isinstance(p, Polygon) and not p.is_empty:
                    yield [list(q) for q in p.exterior.coords]
                    for h in p.interiors:
                        yield [list(q) for q in h.coords]
        for name, g, col in (('خط القص', self.cut, '#888888'), ('المنطقة الآمنة', self.safe, '#15803D')):
            o = M.new_obj('run', list(rings(g)), col, name='%s — %s' % (name, self.name))
            o['guide'] = True
            out.append(o)
        if self.guide is not None:
            ls = [self.guide] if isinstance(self.guide, LineString) else list(self.guide.geoms)
            o = M.new_obj('run', [[list(q) for q in l.coords] for l in ls], '#C9A227', name='منحنى التوزيع — ' + self.name)
            o['guide'] = True
            out.append(o)
        return out


def _ellipse_half(cx, top, rx, ry, n=40, down=True):
    t = np.linspace(0, math.pi, n)
    return [(cx + rx * math.cos(a), top - (ry * math.sin(a) if down else -ry * math.sin(a))) for a in t]


def _neck_opening(kind, m):
    N = m['neck_width']
    if kind == 'v_neck':
        return Polygon([(-N / 2, 0.5), (0, -m['v_depth']), (N / 2, 0.5)])
    if kind == 'square_neck':
        return box(-N / 2, -m['square_depth'], N / 2, 0.5)
    if kind == 'u_neck':
        return Polygon([(-N * 0.55, 0.5)] + _ellipse_half(0, 0, N * 0.55, m['square_depth'] * 1.3)[::-1] + [(N * 0.55, 0.5)])
    return Polygon([(-N / 2, 0.5)] + _ellipse_half(0, 0, N / 2, m['square_depth'])[::-1] + [(N / 2, 0.5)])


def _bodice(m, waist_k=1.0):
    W, H = m['shoulder'], m['bodice_len']
    across = max(m['chest_front'], 0.78 * W)              # عرض الصدر تحت الإبط
    arm = H * 0.42                                        # عمق تقويرة الإبط
    left = [(-W / 2, 0)] + [(-W / 2 + (W - across) / 2 * math.sin(t * math.pi / 2), -arm * t) for t in np.linspace(0, 1, 12)[1:]]
    bot = across / 2 * waist_k
    pts = left + [(-bot, -H), (bot, -H)] + [(-x, y) for x, y in reversed(left)]
    return Polygon(pts).buffer(0)


def build(cut, size=40, garment=None, open_front=None, zipper=False, darts=None, hem_width=None):
    """قطعة فصالة بمقاس size. open_front: شريط سفية/أزرار في الوسط (الكاراكو والقفطان مفتوحان افتراضياً)."""
    m = ST.size(size)
    seam = ST.SEAM_ALLOWANCE_MM
    forb = []
    gfn = None
    if open_front is None:
        open_front = garment in ('karakou', 'caftan', 'chedda', 'bedroun') and cut in ('v_neck', 'square_neck', 'round_neck')
    if cut in ('v_neck', 'square_neck', 'round_neck', 'u_neck', 'full_bodice'):
        body = _bodice(m, waist_k=0.85 if cut == 'full_bodice' else 1.0)
        neck = _neck_opening('u_neck' if cut == 'full_bodice' else cut, m)
        cutp = body.difference(neck)
        forb.append(('فتحة الرقبة', neck.buffer(seam)))
        if open_front:
            forb.append(('شريط السفية / الأزرار', box(-10, -m['bodice_len'] - 1, 10, 1)))
        if cut == 'full_bodice' or darts:                 # بنسات الصدر: الزخارف تُوزّع حولها
            H, W = m['bodice_len'], m['shoulder']
            for sx in (-1, 1):
                x = sx * W * 0.22
                forb.append(('بنسة', Polygon([(x - 9, -H), (x + 9, -H), (x, -H + 95)]).buffer(4)))
        gfn = lambda d, nk=neck: LineString(nk.buffer(d, join_style=1).exterior.coords)
    elif cut == 'back_panel':
        W, H = m['shoulder'], m['bodice_len'] + 40
        neck = Polygon([(-m['neck_width'] / 2, 0.5)] + _ellipse_half(0, 0, m['neck_width'] / 2, 25)[::-1] + [(m['neck_width'] / 2, 0.5)])
        cutp = _bodice(dict(m, bodice_len=H)).difference(neck)
        forb.append(('فتحة الرقبة', neck.buffer(seam)))
        if zipper:
            forb.append(('فتحة السحاب', box(-10, -H - 1, 10, 1)))
        gfn = lambda d, nk=neck: LineString(nk.buffer(d, join_style=1).exterior.coords)
    elif cut == 'trapezoid_sleeve':
        T, B, L = m['sleeve_top'], m['wrist'], m['sleeve_len']
        cutp = Polygon([(-T / 2, 0), (T / 2, 0), (B / 2, -L), (-B / 2, -L)])
        gfn = lambda d: LineString([(-T, -L + d), (T, -L + d)])          # السوارة عند المعصم
    elif cut == 'bell_sleeve':
        R, h = m['sleeve_top'] * 0.62, 145.0
        a = np.linspace(math.radians(200), math.radians(340), 40)
        outer = [(R * math.cos(t), R * math.sin(t)) for t in a]
        inner = [((R - h) * math.cos(t), (R - h) * math.sin(t)) for t in a[::-1]]
        cutp = Polygon(outer + inner).buffer(0)
        gfn = lambda d: LineString([((R - d) * math.cos(t), (R - d) * math.sin(t)) for t in a])
    elif cut == 'straight_placket':
        L, w = m['placket_len'], 85.0
        cutp = box(-w - 10, -L, w + 10, 0)
        forb.append(('فراغ السفية والعقاد (20 مم)', box(-10, -L - 1, 10, 1)))
        gfn = lambda d: MultiLineString([[(-10 - w / 2, 0), (-10 - w / 2, -L)], [(10 + w / 2, 0), (10 + w / 2, -L)]])
    elif cut in ('kabyle_square', 'kabyle_round'):
        S = m['chest_front'] * 1.25
        cutp = box(-S / 2, -S, S / 2, 0) if cut == 'kabyle_square' else Point(0, -S / 2).buffer(S / 2, 64)
        neck = _neck_opening('round_neck', m)
        cutp = cutp.difference(neck)
        forb.append(('فتحة الرقبة', neck.buffer(seam)))
        gfn = lambda d, c=cutp: LineString(c.buffer(-d, join_style=2).exterior.coords) if not c.buffer(-d).is_empty else None
    else:                                                 # hem_curve / sarouel_hem / straight_border
        W = hem_width or (m['wrist'] * 2.0 if cut == 'sarouel_hem' else m['shoulder'] * 1.6)
        h = 120.0 if cut != 'straight_border' else 70.0
        if cut == 'hem_curve':
            xs = np.linspace(-W / 2, W / 2, 40)
            sag = 0.04 * W
            bottom = [(x, -h - sag * (1 - (2 * x / W) ** 2)) for x in xs]
            cutp = Polygon([(-W / 2, 0), (W / 2, 0)] + bottom[::-1])
            gfn = lambda d, b=bottom: LineString([(x, y + d) for x, y in b])
        else:
            cutp = box(-W / 2, -h, W / 2, 0)
            gfn = lambda d: LineString([(-W / 2, -h + d), (W / 2, -h + d)])
            if cut == 'sarouel_hem':
                forb.append(('خياطة جانبية', box(W / 2 - 15, -h - 1, W / 2 + 1, 1)))
    return GarmentPattern('%s %d' % (CUTS.get(cut, cut), m['size']), cutp, forb, gfn, m['size'])


# ----------------------------------------------------------------------------
# التوزيع التكيفي: وحدة زخرفية بمقاس ثابت تتكرر على المنحنى المرجعي
# ----------------------------------------------------------------------------
def adaptive_layout(motif, gp, pitch=None, size_mm=24.0, offset=0.0, rotate=True, mirror=True):
    """motif: قائمة كائنات التصميم اليدوي (الوحدة الزخرفية). تُصغّر/تُكبّر مرة واحدة إلى size_mm ثم تُنسخ على
    gp.guide كل pitch مم (الافتراضي = المقاس × 1.15) وتُدوّر مع اتجاه المنحنى. لا تُوضع نسخة تخرج عن المنطقة
    الآمنة. mirror: النسخ متناظرة حول x=0 (رقبة/ظهر). يرجع قائمة الكائنات."""
    from dst_ai.design import manual as M
    unit = [copy.deepcopy(o) for o in motif]
    x0, y0, x1, y1 = M.bbox(unit)
    M.scale(unit, size_mm / max(x1 - x0, y1 - y0, 1e-6))
    M.set_position(unit, 0, 0)
    pitch = pitch or size_mm * 1.15
    # الوحدة كاملة داخل المنطقة الآمنة: المنحنى على بعد هامش الخياطة + نصف قطر الوحدة
    rad = max(math.hypot(x, y) for o in unit for r in o['rings'] for x, y in r)
    guide = gp.guide_at(gp.seam + rad + 1.5 + offset)
    if guide is None:
        raise ValueError('هذه القطعة بلا منحنى توزيع')
    offset = 0.0
    lines = [guide] if isinstance(guide, LineString) else list(guide.geoms)
    safe = gp.safe.buffer(1e-6)
    out = []
    placed = []
    for ln in lines:
        L = ln.length
        n = int(L // pitch)
        if n < 1:
            continue
        start = (L - (n - 1) * pitch) / 2 if n > 1 else L / 2
        for i in range(n):
            s = start + i * pitch
            p = ln.interpolate(s)
            q = ln.interpolate(min(L, s + 0.5))
            q0 = ln.interpolate(max(0.0, s - 0.5))
            ang = math.degrees(math.atan2(q.y - q0.y, q.x - q0.x)) if rotate else 0.0
            cp = [copy.deepcopy(o) for o in unit]
            if rotate:
                M.rotate(cp, ang, about=(0, 0))
            M.move(cp, p.x, p.y + offset)
            pts = [tuple(v) for o in cp for r in o['rings'] for v in r]
            if all(safe.contains(Point(v)) for v in pts):
                out += cp
                placed.append((p.x, p.y))
    if mirror:                                            # التناظر: نعكس ما وُضع يميناً ونحذف اليسار المحسوب
        right = [o for o in out if M.center([o])[0] >= -1e-6]
        left = [copy.deepcopy(o) for o in right if M.center([o])[0] > 1]
        M.flip(left, True, about=(0, 0))
        left = [o for o in left if all(safe.contains(Point(tuple(v))) for r in o['rings'] for v in r)]
        out = right + left
    return out


def clip_to_safe(objs, gp):
    """يحذف من الكائنات (غرز أو تعبئة) ما يخرج عن المنطقة الآمنة — للضمان النهائي قبل الحفظ."""
    from dst_ai.design import manual as M
    from dst_ai.design import stitch_types as STY
    out = []
    for o in objs:
        if o.get('guide'):
            continue
        if o['type'] == 'fill':
            g = STY.geom(o['rings']).intersection(gp.safe)
            rings = M._geom_rings(g)
            if rings:
                n = copy.deepcopy(o)
                n['rings'] = [[list(q) for q in r] for r in rings]
                out.append(n)
        else:
            rings = []
            w = {'satin': o['p'].get('width', 0.0), 'beads': o['p'].get('size', 0.0)}.get(o['type'], 0.0)
            zone = gp.safe.buffer(-w / 2) if w else gp.safe        # عرض العمود/الحبة يبقى داخل المنطقة الآمنة
            for r in o['rings']:
                if len(r) < 2:
                    continue
                inter = LineString(r).intersection(zone)
                parts = [inter] if isinstance(inter, LineString) else [x for x in getattr(inter, 'geoms', []) if isinstance(x, LineString)]
                rings += [[list(q) for q in p.coords] for p in parts if p.length > 0.5]
            if rings:
                n = copy.deepcopy(o)
                n['rings'] = rings
                out.append(n)
    return out
