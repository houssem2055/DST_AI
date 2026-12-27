# -*- coding: utf-8 -*-
"""
مولّد الطقم الكامل المتناسق بضغطة زر (الخطوة 7.2 من خطة المستخدم).

generate_full_set(garment, size, fabric, technique, seed, out_dir)
  نفس الرقم (seed) ونفس الوحدة الزخرفية لكل القطع ← طقم متناسق 100%:
  كاراكو: neck, sleeve_L, sleeve_R, back, dfara, sarouel · فرقاني: bodice, sleeve_L/R, hem ...
كل قطعة: فصالة بالمقاس ← توزيع تكيفي (الوحدة ثابتة الحجم) ← قص للمنطقة الآمنة ← فحص 0 غرزة في الهامش.
"""
import copy
import os
import random

from dst_ai.design import manual as M
from dst_ai.engine import embroidery_engine as eng
from dst_ai.engine import rules as R
from dst_ai.patterns import compatibility_matrix as CM
from dst_ai.patterns import pattern_masks as PM

# اللباس ← [(القطعة في البرنامج، شكل الفصالة، اسم الملف)]
PIECE_CUTS = {
    'karakou': [('neck', 'v_neck', 'neck'), ('sleeve', 'trapezoid_sleeve', 'sleeve'), ('back', 'back_panel', 'back'),
                ('dfara', 'straight_border', 'dfara'), ('trousers', 'sarouel_hem', 'sarouel')],
    'bedroun': [('chest', 'v_neck', 'chest'), ('trousers', 'sarouel_hem', 'sarouel')],
    'caftan': [('front', 'straight_placket', 'front_placket'), ('sleeve', 'trapezoid_sleeve', 'sleeve'),
               ('border', 'hem_curve', 'hem')],
    'chedda': [('caftan_front', 'straight_placket', 'front_placket'), ('sleeve', 'trapezoid_sleeve', 'sleeve'),
               ('border', 'hem_curve', 'hem')],
    'fergani': [('chest', 'full_bodice', 'bodice'), ('sleeve', 'trapezoid_sleeve', 'sleeve'), ('hem', 'hem_curve', 'hem')],
    'annabi': [('chest', 'round_neck', 'chest'), ('sleeve', 'bell_sleeve', 'sleeve'), ('dlala', 'hem_curve', 'hem')],
    'blouza': [('chest', 'round_neck', 'chest'), ('sleeve', 'bell_sleeve', 'sleeve')],
    'kabyle': [('chest', 'kabyle_square', 'chest'), ('sleeve', 'trapezoid_sleeve', 'sleeve'), ('hem', 'hem_curve', 'hem'),
               ('fouta', 'straight_border', 'fouta')],
    'melhfa_chaouia': [('shoulder', 'straight_border', 'shoulder'), ('border', 'straight_border', 'border')],
    'melhfa_sahara': [('border', 'straight_border', 'border')],
    'melhfa_nailia': [('border', 'straight_border', 'border')],
    'tuareg': [('chest', 'kabyle_round', 'chest'), ('border', 'straight_border', 'border')],
    'haik': [('ajar', 'straight_border', 'ajar')],
    'qachabiya': [('front', 'straight_placket', 'front_placket'), ('border', 'straight_border', 'border')],
    'burnous': [('front', 'straight_placket', 'front_placket'), ('shoulder', 'straight_border', 'shoulder')],
}
GEOMETRIC = {'kabyle', 'melhfa_chaouia', 'melhfa_sahara', 'melhfa_nailia', 'tuareg', 'qachabiya', 'burnous'}
FLORAL_KINDS = ['flower', 'tulip', 'pomegranate', 'carnation', 'bud', 'boteh']
GEO_KINDS = ['diamond', 'star', 'cross', 'hexagon', 'triangle']
TECH_SPACING = {'majboud': 0.36, 'fetla': 0.40, 'chaara': 0.42, 'tell': 0.44}


def unit_motif(garment, seed, size_mm=24.0, color='#C9A227', technique=None):
    """الوحدة الزخرفية للطقم كله: ساتان منحني مولّد (ورود) أو شكل هندسي (قبائلي/شاوي/صحراوي)."""
    rng = random.Random(seed)
    if garment in GEOMETRIC:
        kind = rng.choice(GEO_KINDS)
        o = M.shape(kind, 0, 0, size_mm, style='satin', color=color, points=rng.choice([4, 5, 6, 8]))
        o['p']['width'] = 2.6
        inner = M.shape(kind, 0, 0, size_mm * 0.42, style='fill', color=color)
        return [o, inner], kind
    from dst_ai.design import generative as G
    kind = rng.choice(FLORAL_KINDS)
    segs = G.motif(kind, size_mm, rng)
    runs = [[(float(x), float(y)) for x, y in s] for s in segs if len(s) > 1]
    return [M.new_obj('stitches', runs, color, name='زخرفة ' + kind)], kind


def piece_objs(garment, cut, size, unit, motif_mm=24.0, mirror_x=False, style='rich', seed=0, color='#C9A227', kit=None):
    gp = PM.build(cut, size, garment=garment)
    if style in ('rich', 'library'):
        objs = rich_layout(gp, garment, seed, motif_mm, color, kit=kit if style == 'library' else None)
    else:
        objs = PM.adaptive_layout(unit, gp, size_mm=motif_mm)
    objs = PM.clip_to_safe(objs, gp)
    if mirror_x:
        M.flip(objs, True, about=(0, 0))
    return gp, objs


# ----------------------------------------------------------------------------
# تركيب غني: غصن متصل على الحافة + ورود رئيسية + أوراق وبراعم بينها + صف ثانٍ صغير
# ----------------------------------------------------------------------------
def _inward(gp, p, n, R):
    """الجهة الداخلية (الأبعد عن حدود المنطقة الآمنة) من نقطة على المنحنى: +1 أو −1 على العمودي n."""
    from shapely.geometry import Point
    b = gp.safe.boundary
    a = b.distance(Point(p[0] + n[0] * R * 1.4, p[1] + n[1] * R * 1.4))
    c = b.distance(Point(p[0] - n[0] * R * 1.4, p[1] - n[1] * R * 1.4))
    return 1.0 if a >= c else -1.0


def _geo_motif(kind, r, rng):
    """زخرفة هندسية بساتان: إطار الشكل + قلب صغير (قبائلي/شاوي/صحراوي)."""
    import math
    import numpy as np
    from dst_ai.design import designer as dz
    from dst_ai.design import generative as G
    rings = dz.shape_rings(kind, points=4 if kind == 'star' else 5)
    pts = np.array([q for q in rings[0]] + [rings[0][0]], float)
    pts -= pts[:-1].mean(0)
    pts *= r / max(np.abs(pts).max(), 1e-6)
    segs = G.satin(pts, min(2.4, r * 0.28))
    segs += G.dot(max(0.9, r * 0.22))
    return segs


# ----------------------------------------------------------------------------
# زخارف من مكتبة المستخدم (نفس العائلة)
# ----------------------------------------------------------------------------
FAMILY_FALLBACK = {'caftan': ['caftan', 'karakou'], 'chaoui': ['chaoui', 'kabyle'], 'gandoura': ['gandoura', 'karakou'],
                   'robe': ['robe', 'karakou'], 'karakou': ['karakou'], 'kabyle': ['kabyle']}
_LIB = None


def _library():
    global _LIB
    if _LIB is None:
        import argparse
        from dst_ai.cli.dst_cli import lib_root
        from dst_ai.data import library as L
        _LIB = L.Library(lib_root(argparse.Namespace(library=None))).build()
    return _LIB


class LibraryKit:
    """يختار من زخارف مكتبتك النظيفة (نفس عائلة اللباس أولاً) وردة رئيسية، ورقة، برعماً صغيراً، ولفّة —
    نفس الاختيار لكل قطع الطقم (نفس البذرة). المقياس قريب من 1 (0.75–1.35) فلا تتشوه كثافة الغرز."""

    def __init__(self, garment, seed, motif_mm=24.0, lib=None):
        import numpy as np
        from dst_ai.design import garments as GM
        lib = lib or _library()
        self.rng = random.Random(seed)
        fam_of = {d['name']: d.get('family') for d in lib.designs}
        fam = GM.G.get(garment, {}).get('family', 'karakou')
        clean = [m for m in lib.motifs if m.get('clean') and m['n'] >= 40]
        self.pools = []
        for f in FAMILY_FALLBACK.get(fam, [fam]) + [None]:
            pool = [m for m in clean if f is None or fam_of.get(m['src']) == f]
            if pool:
                self.pools.append(pool)
        self.family = fam
        R = motif_mm / 2.0
        # وردة رئيسية مستديرة ممتلئة (ليست شريطاً ولا خطاً رفيعاً)، ورقة طويلة، برعم صغير مستدير
        self.main = (self._pick('flower', motif_mm * 0.8, motif_mm * 1.3, True, max_aspect=1.35, min_fill=0.28)
                     or self._pick('flower', motif_mm * 0.75, motif_mm * 1.35, max_aspect=1.5, min_fill=0.2)
                     or self._pick('cluster', motif_mm * 0.8, motif_mm * 1.3, max_aspect=1.4, min_fill=0.25))
        self.leaf = self._pick('leaf', R * 0.7, R * 1.25, min_aspect=1.8, min_fill=0.2)
        self.bud = (self._pick('flower', motif_mm * 0.3, motif_mm * 0.6, max_aspect=1.4, min_fill=0.25)
                    or self._pick('dot', 2.0, motif_mm * 0.5, max_aspect=1.5))
        self.swirl = None                                 # لفّات المكتبة خطوط رفيعة: تبدو كخدوش منفردة
        self.np = np
        self.names = {k: (getattr(self, k) or {}).get('src') for k in ('main', 'leaf', 'bud')}

    def _pick(self, kind, lo, hi, prefer_center=False, min_aspect=None, max_aspect=None, min_fill=None):
        for pool in self.pools:
            c = [m for m in pool if m['kind'] == kind and lo <= max(m['w'], m['h']) <= hi
                 and (min_aspect is None or m['aspect'] >= min_aspect) and (max_aspect is None or m['aspect'] <= max_aspect)
                 and (min_fill is None or m.get('fill', 0) >= min_fill)]
            if prefer_center and any(m['center'] for m in c):
                c = [m for m in c if m['center']]
            if c:
                return self.rng.choice(c)
        return None

    def segs(self, m, size, angle=0.0, x=0.0, y=0.0, along_axis=False):
        """قطع الزخرفة (مسارات الغرز) بحجم size مم (المقياس محصور 0.75–1.35)، مدارة ومنقولة."""
        import math
        np = self.np
        pts = [np.asarray(p, float) for _, p in m['pieces'] if len(p) >= 2]
        allp = np.vstack(pts)
        c = (allp.max(0) + allp.min(0)) / 2
        pts = [p - c for p in pts]
        if along_axis:                                   # محور الورقة الطويل ← اتجاه الصفر
            cv = np.cov(np.vstack(pts).T)
            w, v = np.linalg.eigh(cv)
            a0 = math.atan2(v[1, 1], v[0, 1])
            angle -= a0
        k = min(1.35, max(0.75, size / max(m['w'], m['h'], 1e-6)))
        ca, sa = math.cos(angle), math.sin(angle)
        Rm = np.array([[ca, -sa], [sa, ca]]) * k
        return [p @ Rm.T + (x, y) for p in pts]


def rich_layout(gp, garment, seed, motif_mm=24.0, color='#C9A227', rows=2, kit=None):
    """يرجع كائنات «غرز جاهزة» لقطعة واحدة: نفس البذرة = نفس العائلة الزخرفية في كل القطع."""
    import math
    import numpy as np
    from shapely.geometry import LineString, Point
    from dst_ai.design import generative as G
    rng = random.Random(seed)
    geo = garment in GEOMETRIC
    R = motif_mm / 2.0
    kinds = rng.sample(GEO_KINDS, 2) if geo else [rng.choice(['flower', 'flower', 'carnation', 'tulip']),
                                                  rng.choice(['bud', 'tulip', 'flower'])]
    petals = rng.choice([5, 6, 8])

    def main(r, k):
        if kit is not None and kit.main is not None and r >= R * 0.9:
            return kit.segs(kit.main, 2 * r)
        if kit is not None and kit.bud is not None and r < R * 0.9:
            return kit.segs(kit.bud, 2 * r)
        rr = random.Random(seed * 31 + int(r * 10))
        if geo:
            return _geo_motif(k, r, rr)
        if k == 'flower':
            return G.flower(r, petals, rr, layers=2 if r > 8 else 1)
        return G.motif(k, 2 * r, rr)

    safe = gp.safe.buffer(-0.4)
    items = []                                           # (segs) لكل عنصر

    def put(segs):
        segs = [np.asarray(q, float) for q in segs if len(q) >= 2]
        if segs and all(safe.contains(Point(*v)) for q in segs for v in q[::3]):
            items.append(segs)
            return True
        return False

    guide = gp.guide_at(gp.seam + R + 1.5)
    if guide is None:
        return []
    lines = [guide] if isinstance(guide, LineString) else list(guide.geoms)
    pitch = motif_mm * 2.05
    for ln in lines:
        L = ln.length
        n = max(1, int(L // pitch))
        start = (L - (n - 1) * pitch) / 2 if n > 1 else L / 2
        centers = [start + i * pitch for i in range(n)]

        def at(sv):
            sv = min(max(sv, 0.0), L)
            p = ln.interpolate(sv)
            q1, q0 = ln.interpolate(min(L, sv + 0.6)), ln.interpolate(max(0.0, sv - 0.6))
            t = np.array([q1.x - q0.x, q1.y - q0.y])
            t /= (np.linalg.norm(t) + 1e-9)
            return np.array([p.x, p.y]), t, np.array([-t[1], t[0]])

        if geo:
            # شريط أمازيغي: زيقزاق مثلثي منتظم على الحافة، والمعينات للداخل فوقه
            ss = np.linspace(0, L, max(3, int(L / 0.6)))
            base = np.array([at(v)[0] for v in ss])
            nr = np.array([at(v)[2] for v in ss])
            amp, per = R * 0.3, R * 0.9
            wave = amp * (2 / math.pi) * np.arcsin(np.sin(2 * math.pi * ss / per))
            sgs = np.array([_inward(gp, base[i], nr[i], R) for i in range(0, len(ss), 25)])
            sg0 = 1.0 if sgs.sum() >= 0 else -1.0
            put(G.satin(base + nr * (wave - sg0 * R * 0.45)[:, None], 1.2))
            for c in centers:
                p, t, n_ = at(c)
                sg = _inward(gp, p, n_, R)
                up = n_ * sg
                ang = math.atan2(up[1], up[0]) - math.pi / 2
                put(G.rot(main(R * 0.62, kinds[0]), ang, *(p + up * R * 0.35)))
        else:
            # غصن متموّج يمر بين الورود (مقطوع تحتها)
            gap = R * 0.72
            cuts = [0.0] + [v for c in centers for v in (c - gap, c + gap)] + [L]
            for a0, a1 in zip(cuts[::2], cuts[1::2]):
                if a1 - a0 < 2.0:
                    continue
                ss = np.linspace(a0, a1, max(3, int((a1 - a0) / 0.8)))
                path = np.array([at(v)[0] + at(v)[2] * R * 0.12 * math.sin(2 * math.pi * v / pitch) for v in ss])
                put(G.satin(path, lambda t_: 1.5 - 0.5 * abs(2 * t_ - 1)))
            for c in centers:                            # الورود الرئيسية: «أعلاها» نحو الداخل
                p, t, nr = at(c)
                sg = _inward(gp, p, nr, R)
                up = nr * sg
                ang = math.atan2(up[1], up[0]) - math.pi / 2
                put(G.rot(main(R, kinds[0]), ang, p[0], p[1]))
        for c0, c1 in zip(centers, centers[1:]):        # بين وردتين: زوجا أوراق + برعم على غصين
            mid = (c0 + c1) / 2
            for sv, side in ((mid - R * 0.55, -1), (mid + R * 0.55, 1)):
                p, t, nr = at(sv)
                sg = _inward(gp, p, nr, R)
                for k in (1, -1):                        # ورقة للداخل وأخرى نحو الحافة (أقصر)
                    Lf = R * (0.85 if k == 1 else 0.55)
                    if geo:
                        if k == 1:
                            put(G.rot(G.dot(max(0.8, R * 0.12)), 0, *(p + nr * sg * R * 0.5)))
                        continue
                    d = nr * sg * k * math.cos(0.6) + t * side * math.sin(0.6)
                    if kit is not None and kit.leaf is not None:
                        a_ = math.atan2(d[1], d[0])
                        ctr = p + d * Lf * 0.5
                        put(kit.segs(kit.leaf, Lf, a_, ctr[0], ctr[1], along_axis=True))
                        continue
                    put(G.rot(G.leaf(Lf, min(G.MAX_SATIN, Lf * 0.42), bend=0.15 * side * k), math.atan2(d[1], d[0]), p[0], p[1]))
            p, t, nr = at(mid)
            sg = _inward(gp, p, nr, R)
            up = nr * sg
            ang = math.atan2(up[1], up[0]) - math.pi / 2
            tip = p + up * R * 1.05
            if geo:
                put(G.rot(main(R * 0.4, kinds[1]), ang, *(p + up * R * 0.45)))
            else:
                put(G.satin(np.array([p, p + up * R * 0.6]), 0.9))          # غصين قصير
                put(G.rot(main(R * 0.5, kinds[1]), ang, *tip))
        if rows >= 2:                                    # صف ثانٍ: وردات صغيرة أبعد للداخل بين الرئيسية
            for c in centers:
                p, t, nr = at(c)
                sg = _inward(gp, p, nr, R)
                up = nr * sg
                ang = math.atan2(up[1], up[0]) - math.pi / 2
                q = p + up * R * (1.75 if geo else 2.0)
                if geo:
                    put(G.rot(G.dot(max(1.0, R * 0.14)), 0, q[0], q[1]))
                elif kit is not None and kit.swirl is not None:   # لفّتان متناظرتان من مكتبتك
                    for sd in (-1, 1):
                        sg_ = kit.segs(kit.swirl, R * 1.2, ang, 0, 0)
                        if sd < 0:
                            sg_ = [np.c_[-q[:, 0], q[:, 1]] for q in kit.segs(kit.swirl, R * 1.2, 0, 0, 0)]
                            sg_ = G.rot(sg_, ang, 0, 0)
                        off = q + t * sd * R * 0.62
                        put([z + off for z in sg_])
                else:
                    put(G.satin(np.array([p + up * R * 1.02, q - up * R * 0.32]), 0.9))
                    put(G.rot(G.flower(R * 0.36, 5, random.Random(seed + 5), layers=1), ang, q[0], q[1]))
    # تناظر يمين/يسار تام: نحتفظ بالنصف الأيمن ونعكسه
    out = []
    for segs in items:
        P = np.vstack(segs)
        cx = float(P[:, 0].mean())
        if P[:, 0].min() < -1.0 and P[:, 0].max() > 1.0 and abs(cx) < R:
            # عنصر يعبر المحور (غصن/شريط حول الرقبة): نصفه الأيمن + صورته، يلتقيان عند x=0
            right = []
            for q in segs:
                keep = q[:, 0] >= 0
                idx = np.flatnonzero(np.diff(np.r_[0, keep.astype(int), 0]))
                for a0, a1 in zip(idx[::2], idx[1::2]):
                    if a1 - a0 >= 2:
                        right.append(q[a0:a1])
            if right:
                out.append(right)
                out.append([q * (-1, 1) for q in right])
            continue
        if cx < -0.5:
            continue
        out.append(list(segs))
        if cx > 0.5:
            out.append([q * (-1, 1) for q in segs])
    return [M.new_obj('stitches', [[tuple(v) for v in q] for q in segs], color, name='زخرفة') for segs in out]


def build_piece(objs, fabric=None):
    """غرز جاهزة (زخارف الساتان المولّدة): تُخاط كمسار شبه متصل مثل ملفاتك (مشي فوق الخطوط وجسور قصيرة بين
    الزخارف بدل القص) — composer.sew_connected. الأشكال الأخرى عبر M.build العادي."""
    import numpy as np
    from dst_ai.design import composer as C
    st = [o for o in objs if o['type'] == 'stitches']
    if not st or len(st) != len(objs):
        return M.build(objs, fabric=fabric, optimize=True)
    pat = eng.Pattern()
    pat.hop_max = 6.0
    for col in dict.fromkeys(o['color'] for o in st):
        segs = [np.asarray(r, float) for o in st if o['color'] == col for r in o['rings'] if len(r) >= 2]
        segs = C.drop_crumbs([C.merge_short(s_, 0.35) for s_ in segs
                              if np.hypot(*np.diff(s_, axis=0).T).sum() >= 0.6])
        if not segs:
            continue
        pat.set_color(col)
        x0, y0, x1, y1 = M.bbox(st)
        C.sew_connected(pat, segs, np.array([(x0 + x1) / 2, y1]))
    pat.finish()
    R.autofix(pat)
    return pat


def generate_full_set(garment, size=40, fabric=None, technique=None, seed=None, out_dir=None, motif_mm=24.0,
                      color='#C9A227', basting=False, ext='.dst', strict=True, style='rich'):
    """يرجع dict: القطع [(الاسم، المسار، غرز، مخالفات الهامش)]، الوحدة، البذرة، المجلد، الرسائل."""
    if garment not in PIECE_CUTS:
        raise CM.CompatibilityError('لباس غير معروف: %s' % garment, sorted(PIECE_CUTS)[0])
    notes = []
    if technique or fabric:
        fixed, issues = CM.validate(garment, technique=technique, fabric=fabric, strict=strict)
        notes += [m for _, m, _ in issues]
    seed = random.randrange(10 ** 6) if seed is None else int(seed)
    unit, kind = unit_motif(garment, seed, motif_mm, color, technique)
    kit = None
    if style == 'library':
        try:
            kit = LibraryKit(garment, seed, motif_mm)
        except Exception as ex:                          # مكتبة غير مفهرسة: نرجع للرسم الرياضي
            notes.append('المكتبة غير متاحة: %s' % ex)
            style = 'rich'
        if kit is not None and kit.main is None:
            notes.append('لا وردة مناسبة في المكتبة لهذا اللباس — رُسمت رياضياً')
        if kit is not None:
            kind = 'library:%s' % kit.names.get('main')
    fab = fabric if fabric in R.FABRICS else ('velvet' if (fabric or '').startswith('velvet') else None)
    from dst_ai import output_dir
    out_dir = out_dir or os.path.join(output_dir(),
                                      'طقم_%s_%d_%d' % (garment, size, seed))
    out_dir = os.path.abspath(out_dir)
    os.makedirs(out_dir, exist_ok=True)
    pieces = []
    for piece, cut, fname in PIECE_CUTS[garment]:
        sides = [('_L', True), ('_R', False)] if 'sleeve' in cut else [('', False)]
        for suf, mir in sides:
            gp, objs = piece_objs(garment, cut, size, [copy.deepcopy(o) for o in unit], motif_mm, mirror_x=mir,
                                  style=style, seed=seed, color=color, kit=kit)
            if not objs:
                notes.append('%s: لا مكان للزخارف' % fname)
                continue
            for o in objs:
                if technique in TECH_SPACING and o['type'] == 'fill':
                    o['p']['spacing'] = TECH_SPACING[technique]
            pat = build_piece(objs, fab)
            pts = [(c[1], c[2]) for c in pat.cmds if c[0] == 'S']
            if mir:
                pts = [(-x, y) for x, y in pts]
            viol = gp.violations(pts)
            if basting:
                from dst_ai.engine import production as P
                pat = P.add_basting(pat)
            path = os.path.join(out_dir, fname + suf + ext)
            if ext.lower() == '.dst':
                eng.write_dst(pat, path, label=(fname + suf)[:16].upper())
            else:
                eng.write_other_format(pat, path)
            pieces.append({'piece': fname + suf, 'cut': cut, 'path': path, 'stitches': pat.stitch_count(),
                           'motifs': len(objs), 'seam_violations': viol, 'pattern': pat})
    return {'garment': garment, 'size': size, 'seed': seed, 'kind': kind, 'dir': out_dir, 'pieces': pieces, 'notes': notes}


def preview_sheet(result, path, px_per_mm=2.0):
    """صورة واحدة لكل قطع الطقم (للتحقق البصري)."""
    from PIL import Image, ImageDraw
    ims = []
    for p in result['pieces']:
        im = M.true_view(p['pattern'], None, px_per_mm=px_per_mm, fabric_rgb=(104, 18, 38), max_px=900)
        lab = Image.new('RGB', (im.width, im.height + 22), (250, 248, 244))
        lab.paste(im, (0, 22))
        ImageDraw.Draw(lab).text((6, 4), '%s  %s st' % (p['piece'], format(p['stitches'], ',')), fill=(30, 30, 30))
        ims.append(lab)
    if not ims:
        return None
    W = sum(i.width for i in ims) + 10 * (len(ims) + 1)
    H = max(i.height for i in ims) + 20
    sheet = Image.new('RGB', (W, H), (250, 248, 244))
    x = 10
    for i in ims:
        sheet.paste(i, (x, 10))
        x += i.width + 10
    sheet.save(path)
    return path
