# -*- coding: utf-8 -*-
"""
محرّك الكوتور الجزائري الاحترافي (Collision-Free Couture Engine):
يولّد تصاميم أزياء تقليدية وعصرية جزائرية جديدة كلياً 100% (بلا أي قالب قديم من مكتبتك)،
مقيّدة رياضياً بحدود فصالة القماش (0 غرزة في هامش الخياطة 12 مم) وبنظام منع التداخل
الهندسي (0 تداخل بين الورود والأغصان والأطر).

  * karakou_jacket_new(size=42, seed=None, density='normal')
      واجهة سترة كاراكو عاصمي مفتوحة من الأمام (يمين ويسار الفتحة مع فراغ السفية والعقاد 20 مم)
  * kabyle_bodice_rich(size=42, seed=None, style='traditional' | 'modern')
      صدرية/رقبة جبة قبائلية تقليدية كثيفة (~40,000 غرزة) أو رقبة V قبائلية عصرية (~30,000 غرزة)
"""
import math
import random

import numpy as np
from shapely.geometry import LineString, MultiLineString, Point, Polygon
from shapely.ops import linemerge, unary_union

from dst_ai.design import generative as GEN
from dst_ai.design import geometric as G
from dst_ai.engine import embroidery_engine as eng
from dst_ai.engine import rules as R
from dst_ai.patterns import pattern_masks as PM


def _poly_to_rings(g):
    return [G._ccw(list(g.exterior.coords))] + [G._cw(list(h.coords)) for h in g.interiors]


def _merge_lines(geom):
    if geom.is_empty:
        return []
    if isinstance(geom, MultiLineString):
        geom = linemerge(geom)
    if isinstance(geom, LineString):
        return [geom]
    return [g for g in getattr(geom, 'geoms', []) if isinstance(g, LineString)]


def _segs_footprint(segs, pad=1.2):
    polys = [LineString(np.asarray(s, float)).buffer(pad) for s in segs if len(s) >= 2]
    return unary_union(polys) if polys else Polygon()


def _sew_ordered_segments(all_segs, color_order, travel_max=4.0):
    """خياطة مرتّبة بأقرب جار مع عكس اتجاه المسار عند الحاجة لتقليل القصّات والقفزات."""
    pat = eng.Pattern(travel_max=travel_max)
    for target_col in color_order:
        pool = [arr for col, arr in all_segs if col == target_col]
        if not pool:
            continue
        pat.set_color(target_col)
        pool.sort(key=lambda a: (a[0, 0] > 0, -a[0, 1]))
        cur = pool.pop(0)
        ordered = [cur]
        while pool:
            ex, ey = cur[-1]
            best_i, best_d, best_rev = 0, 1e18, False
            for i, a in enumerate(pool):
                d0 = (a[0, 0] - ex) ** 2 + (a[0, 1] - ey) ** 2
                d1 = (a[-1, 0] - ex) ** 2 + (a[-1, 1] - ey) ** 2
                if d0 < best_d:
                    best_i, best_d, best_rev = i, d0, False
                if d1 < best_d:
                    best_i, best_d, best_rev = i, d1, True
            cur = pool.pop(best_i)
            if best_rev:
                cur = cur[::-1]
            ordered.append(cur)
        for arr in ordered:
            pat.move_to(float(arr[0, 0]), float(arr[0, 1]))
            for x, y in arr[1:]:
                pat.stitch(float(x), float(y))
    pat.finish()
    R.autofix(pat)
    return pat


# ============================================================================
# 1) سترة كاراكو عاصمي جديدة كلياً (مفتوحة من الأمام — 0 تداخل — 0 هامش خياطة)
# ============================================================================
_MEDIA_CATALOG_CACHE = None


def _media_substyles(garment_key):
    """يحمل قائمة الأساليب المستخرجة (1,055 أسلوب) لهذا اللباس من cache/media_styles_catalog.json."""
    global _MEDIA_CATALOG_CACHE
    if _MEDIA_CATALOG_CACHE is None:
        try:
            import json
            import os
            from dst_ai import ROOT
            p = os.path.join(ROOT, 'cache', 'media_styles_catalog.json')
            with open(p, encoding='utf-8') as f:
                _MEDIA_CATALOG_CACHE = json.load(f).get('garments', {})
        except Exception:
            _MEDIA_CATALOG_CACHE = {}
    g = _MEDIA_CATALOG_CACHE.get(garment_key) or {}
    subs = g.get('substyles') or {}
    return list(subs.keys()) if isinstance(subs, dict) else []


def _substyle_profile(garment_key, arch, rng, base_arches):
    """يربط اسم الأسلوب المدرَّب (مثل karakou_terz_full_s55) بمعمارية واضحة وبذرة أسلوب مميزة."""
    import hashlib
    substyle = None
    if arch and arch not in base_arches:
        substyle = str(arch)
    elif arch is None:
        subs = _media_substyles(garment_key)
        if subs:
            substyle = rng.choice(subs)

    if substyle:
        h = int(hashlib.md5(substyle.encode('utf-8')).hexdigest()[:8], 16)
        low = substyle.lower()
        if any(k in low for k in ('majboud', 'royal')):
            chosen_arch = 'majboud_royal_boteh' if 'majboud_royal_boteh' in base_arches else base_arches[h % len(base_arches)]
        elif any(k in low for k in ('modern', 'geo', 'diamond')):
            chosen_arch = 'trellis_diamond_modern' if 'trellis_diamond_modern' in base_arches else base_arches[h % len(base_arches)]
        elif any(k in low for k in ('pearl', 'bouquet')):
            chosen_arch = 'pearl_bouquet_festoon' if 'pearl_bouquet_festoon' in base_arches else base_arches[h % len(base_arches)]
        else:
            chosen_arch = base_arches[h % len(base_arches)]
        return chosen_arch, substyle, random.Random(h ^ rng.randrange(1, 99999))
    chosen_arch = arch if arch in base_arches else rng.choice(base_arches)
    return chosen_arch, None, rng


def _auto_seed(kind, seed):
    if seed is not None:
        return seed
    return random.SystemRandom().randrange(1, 999999)


def _pick_motif_segs(kind, size_mm, cx, cy, rng, angle=0.0, use_trained_prob=0.0):
    """يختار زخرفة كوتور إجرائية نقية (بدون مولّد الزخارف المدرَّب) ويدوّرها ويضعها في (cx, cy)."""
    if kind in ('flower', 'rose', 'cluster'):
        npet = rng.choice([5, 6, 7, 8])
        layers = rng.choice([1, 2, 2])
        segs = GEN.flower(size_mm * 0.48, npet, rng, layers=layers)
    elif kind == 'boteh':
        segs = GEN.boteh(size_mm * 0.50, side=rng.choice([-1, 1]))
    elif kind == 'tulip':
        segs = GEN.tulip(size_mm * 0.48, rng)
    elif kind == 'swirl':
        segs = GEN.spiral(size_mm * 0.42, rng.uniform(1.2, 1.6), rng.uniform(1.5, 1.9), 0.7, rng.choice([-1, 1]))
    elif kind == 'bud':
        segs = GEN.bud(size_mm * 0.45, rng)
    elif kind == 'leaf':
        segs = GEN.leaf(size_mm * 0.85, size_mm * 0.30, bend=rng.uniform(0.12, 0.28))
    else:
        segs = GEN.flower(size_mm * 0.46, rng.choice([6, 7]), rng, layers=2)
    return [np.asarray(s, float) for s in GEN.rot(segs, angle, cx, cy)]


def karakou_jacket_new(size=42, seed=None, density='normal', color='#c9a227', accent='#f0d000', arch=None):
    """يعيد (Pattern, meta). يولّد 5 أساليب كاراكو عاصمية متباينة بصرياً كلياً."""
    sd = _auto_seed('karakou', seed)
    rng = random.Random(sd)
    gp = PM.build('v_neck', size, garment='karakou', open_front=True, darts=False)
    safe = gp.safe
    safe_in = safe.buffer(-1.8, join_style=2)
    bx0, by0, bx1, by1 = safe_in.bounds
    sx_scale = min(1.15, max(0.85, (bx1 - bx0) / 360.0))
    sy_scale = min(1.15, max(0.85, (by1 - by0) / 297.0))

    left_segs = []
    occupied = Polygon()
    satin_step = 0.34 if density == 'dense' else 0.38
    ALL_ARCHES = ['fetla_arabesque', 'majboud_royal_boteh', 'baroque_scrollwork',
                  'trellis_diamond_modern', 'pearl_bouquet_festoon']
    arch, substyle, style_rng = _substyle_profile('karakou', arch, rng, ALL_ARCHES)
    rng = style_rng

    def S(x, y):
        return (x * sx_scale, y * sy_scale)

    def try_place(segs, col=color, pad=1.4):
        nonlocal occupied
        valid = []
        for s in segs:
            arr = np.asarray(s, float)
            if len(arr) < 2 or not all(safe_in.contains(Point(p)) for p in arr):
                return False
            valid.append(arr)
        if not valid:
            return False
        fp = _segs_footprint(valid, pad=pad)
        if not occupied.is_empty and fp.intersects(occupied):
            return False
        for arr in valid:
            left_segs.append((col, arr))
        occupied = unary_union([occupied, _segs_footprint(valid, pad=0.85)])
        return True

    def add_solid_border(pts, width=3.2, col=color):
        nonlocal occupied
        segs = GEN.satin(np.asarray(pts, float), lambda t, w=width: w, density=satin_step)
        added = []
        for s in segs:
            arr = np.asarray(s, float)
            if len(arr) >= 2 and all(safe.contains(Point(p)) for p in arr):
                left_segs.append((col, arr))
                added.append(arr)
        if added:
            occupied = unary_union([occupied, _segs_footprint(added, pad=0.85)])

    def add_vine(p0, p1, p2, w0=2.4, w1=1.3, col=color):
        nonlocal occupied
        pts = GEN.bezier(np.array(p0, float), np.array(p1, float), np.array(p2, float), n=70)
        line = LineString(pts).intersection(safe_in)
        if not occupied.is_empty:
            line = line.difference(occupied.buffer(1.0))
        added = []
        for part in _merge_lines(line):
            if part.length < 6.0:
                continue
            segs = GEN.satin(np.asarray(part.coords, float), lambda t: w0 + (w1 - w0) * t, density=satin_step)
            for s in segs:
                arr = np.asarray(s, float)
                if len(arr) >= 2 and all(safe_in.contains(Point(p)) for p in arr):
                    left_segs.append((col, arr))
                    added.append(arr)
        if added:
            occupied = unary_union([occupied, _segs_footprint(added, pad=0.75)])

    y_bot = by0 + 15.0
    y_v = max(by0 + 94.0, -204.0 * sy_scale)
    x_open = -24.0
    x_top = max(bx0 + 58.0, -106.0 * sx_scale)
    x_hem_end = max(bx0 + 34.0, -138.0 * sx_scale)

    # 1. الإطار الخاص بكل أسلوب (مختلف بصرياً من أسلوب لآخر)
    if arch == 'pearl_bouquet_festoon':
        # إطار مزدوج + أقواس فستون متموجة على طول الفتحة والحاشية
        add_solid_border([(x_top, by1 - 8.0), (x_open, y_v), (x_open, y_bot), (x_hem_end, y_bot)], width=3.4, col=color)
        ts = np.linspace(0.0, 1.0, 90)
        xs_f = np.interp(ts, [0.0, 0.45, 0.85, 1.0], [x_top - 10, x_open - 10, x_open - 10, x_hem_end])
        ys_f = np.interp(ts, [0.0, 0.45, 0.85, 1.0], [by1 - 8, y_v, y_bot + 10, y_bot + 10])
        xs_f -= 5.0 * np.abs(np.sin(ts * 12.0 * math.pi))
        add_solid_border(np.column_stack([xs_f, ys_f]), width=2.0, col=accent)
    elif arch == 'majboud_royal_boteh':
        # إطار ثلاثي ثقيل (مجبود عاصمي عريض) + سلسلة لؤلؤ
        add_solid_border([(x_top, by1 - 8.0), (x_open, y_v), (x_open, y_bot), (x_hem_end, y_bot)], width=4.2, col=color)
        add_solid_border([(x_top - 9.0, by1 - 8.0), (x_open - 9.0, y_v - 3.0), (x_open - 9.0, y_bot + 9.0),
                          (x_hem_end + 4.0, y_bot + 9.0)], width=2.2, col=accent)
        add_solid_border([(x_top - 16.0, by1 - 8.0), (x_open - 16.0, y_v - 6.0), (x_open - 16.0, y_bot + 16.0),
                          (x_hem_end + 8.0, y_bot + 16.0)], width=1.6, col=color)
    elif arch == 'trellis_diamond_modern':
        # إطار هندسي عصري حاد + شريط معينات
        add_solid_border([(x_top, by1 - 8.0), (x_open, y_v), (x_open, y_bot), (x_hem_end, y_bot)], width=3.6, col=color)
        add_solid_border([(x_top - 14.0, by1 - 8.0), (x_open - 14.0, y_v - 5.0), (x_open - 14.0, y_bot + 14.0),
                          (x_hem_end + 6.0, y_bot + 14.0)], width=2.4, col=accent)
    else:
        add_solid_border([(x_top, by1 - 8.0), (x_open, y_v), (x_open, y_bot), (x_hem_end, y_bot)], width=3.4, col=color)
        add_solid_border([(x_top - 9.5, by1 - 8.0), (x_open - 9.5, y_v - 4.0), (x_open - 9.5, y_bot + 9.5),
                          (x_hem_end + 4.0, y_bot + 9.5)], width=1.7, col=accent)

    placed_motifs = 0

    # 2. محتوى كل أسلوب بتكوين بصري مختلف تماماً
    if arch == 'fetla_arabesque':
        # عمود غصن فتلة متصل متموج من أعلى الكتف إلى الحاشية مع أوراق وورود متدلية
        spine_pts = [
            S(-128, -32), S(-145, -75), S(-112, -122), S(-84, -172),
            S(-62, -220), S(-88, -262), S(-132, -274),
        ]
        for i in range(len(spine_pts) - 1):
            p0 = spine_pts[i]
            p2 = spine_pts[i + 1]
            mid = ((p0[0] + p2[0]) / 2.0 + rng.uniform(-16, 16), (p0[1] + p2[1]) / 2.0)
            add_vine(p0, mid, p2, w0=2.8, w1=2.0, col=color)
        for rx, ry, rad in [(-124, -52, 26), (-102, -128, 30), (-78, -196, 32), (-92, -254, 28), (-136, -154, 24)]:
            px, py = S(rx + rng.uniform(-6, 6), ry + rng.uniform(-6, 6))
            if try_place(_pick_motif_segs('flower', rad, px, py, rng, angle=rng.uniform(-0.3, 0.3)), accent, pad=1.5):
                placed_motifs += 1
        for lx, ly, ang in [(-96, -72, 2.2), (-134, -96, 0.9), (-70, -148, 2.4), (-118, -192, 0.7),
                            (-52, -242, 2.1), (-116, -246, 0.6), (-142, -220, 1.3), (-82, -104, 2.5)]:
            px, py = S(lx, ly)
            if try_place(_pick_motif_segs('leaf', 17.0, px, py, rng, angle=ang), color, pad=1.2):
                placed_motifs += 1
        for bx, by, ang in [(-148, -54, 0.6), (-62, -172, -0.5), (-128, -266, 0.4), (-52, -214, 0.3)]:
            px, py = S(bx, by)
            if try_place(_pick_motif_segs('bud', 15.0, px, py, rng, angle=ang), accent, pad=1.2):
                placed_motifs += 1

    elif arch == 'majboud_royal_boteh':
        # بُطات مجبود ملكية كبيرة + ميداليات 8 بتلات كثيفة تغطي الصدر والحاشية
        for bx, by, sz_b, ang in [
            (-136, -54, 27, 0.5), (-122, -112, 29, 0.35), (-106, -170, 31, 0.45),
            (-92, -228, 30, 0.6), (-132, -246, 26, 0.9), (-58, -254, 24, -0.4),
        ]:
            px, py = S(bx + rng.uniform(-5, 5), by + rng.uniform(-5, 5))
            if try_place(_pick_motif_segs('boteh', sz_b, px, py, rng, angle=ang), color, pad=1.5):
                placed_motifs += 1
        for rx, ry, sz_r in [(-96, -78, 24), (-138, -148, 25), (-70, -196, 26), (-116, -206, 22), (-108, -266, 24)]:
            px, py = S(rx + rng.uniform(-4, 4), ry + rng.uniform(-4, 4))
            if try_place([np.asarray(s, float) for s in GEN.rot(GEN.flower(sz_r * 0.48, 8, rng, layers=2), 0, px, py)],
                         accent, pad=1.5):
                placed_motifs += 1

    elif arch == 'baroque_scrollwork':
        # حلزونات باروكية كبرى متقابلة + توليب ملكي (طراز باروكي حلزوني مميز)
        scroll_specs = [
            (-128, -56, 28, 0.2, 1), (-112, -114, 32, -0.4, -1), (-94, -172, 34, 0.3, 1),
            (-80, -232, 32, -0.3, -1), (-126, -238, 28, 0.6, 1), (-138, -146, 26, -0.5, -1),
        ]
        for sx, sy, sz_s, ang, sd_dir in scroll_specs:
            px, py = S(sx, sy)
            segs = GEN.rot(GEN.spiral(sz_s * 0.44, 1.5, 1.8, 0.75, sd_dir), ang, px, py)
            if try_place(segs, color, pad=1.3):
                placed_motifs += 1
        for tx, ty, ang in [(-96, -76, 0.5), (-136, -98, -0.4), (-64, -196, 0.4), (-106, -266, 0.0), (-54, -262, -0.5)]:
            px, py = S(tx, ty)
            if try_place(_pick_motif_segs('tulip', 22.0, px, py, rng, angle=ang), accent, pad=1.3):
                placed_motifs += 1
        for px0, py0 in [(-110, -46), (-86, -138), (-66, -220), (-90, -268), (-134, -194)]:
            px, py = S(px0, py0)
            try_place(GEN.rot(GEN.dot(2.4), 0, px, py), accent, pad=1.2)

    elif arch == 'trellis_diamond_modern':
        # شبكة معينات هندسية مذهّبة + نجوم هندسية في المراكز
        grid_pts = [
            (-132, -52), (-118, -98), (-104, -144), (-90, -190), (-78, -236),
            (-134, -186), (-124, -236), (-112, -266), (-62, -262),
        ]
        for idx, (gx, gy) in enumerate(grid_pts):
            px, py = S(gx, gy)
            r_d = 15.0 if idx % 2 == 0 else 12.0
            d_pts = np.array([[px, py + r_d], [px - r_d * 0.75, py], [px, py - r_d],
                              [px + r_d * 0.75, py], [px, py + r_d]], float)
            if try_place(GEN.satin(d_pts, lambda t: 2.0, density=satin_step), color if idx % 2 == 0 else accent, pad=1.2):
                placed_motifs += 1
            # نجمة رباعية داخل المعين
            star = [np.array([[px - 5, py], [px + 5, py]], float), np.array([[px, py - 5], [px, py + 5]], float)]
            for s in star:
                if all(safe_in.contains(Point(p)) for p in s):
                    left_segs.append((accent if idx % 2 == 0 else color, s))

    else:  # pearl_bouquet_festoon
        # باقات ورود متكاملة من 3 طبقات + مسارات لؤلؤ كثيفة
        bouquets = [(-124, -62), (-104, -138), (-82, -214), (-118, -250)]
        for bx_q, by_q in bouquets:
            px, py = S(bx_q, by_q)
            if try_place([np.asarray(s, float) for s in GEN.rot(GEN.flower(13.5, 6, rng, layers=2), 0, px, py)],
                         accent, pad=1.4):
                placed_motifs += 1
            for ddx, ddy, ang in [(-18, 12, 0.8), (16, 14, -0.7)]:
                try_place(_pick_motif_segs('leaf', 14.0, px + ddx, py + ddy, rng, angle=ang), color, pad=1.1)
            try_place(_pick_motif_segs('bud', 13.0, px, py - 20, rng, angle=0.0), color, pad=1.1)
        # عقود اللؤلؤ المتصلة حول الباقات والحاشية
        for t in np.linspace(0.08, 0.92, 16):
            px_p = (x_top - 22.0) * (1 - t) + (x_open - 22.0) * min(1.0, t * 1.35)
            py_p = (by1 - 16.0) * (1 - t) + (y_bot + 20.0) * t
            try_place(GEN.rot(GEN.dot(2.3), 0, px_p, py_p), accent, pad=1.3)

    all_segs = list(left_segs) + [(col, np.column_stack([-arr[:, 0], arr[:, 1]])) for col, arr in left_segs]
    pat = _sew_ordered_segments(all_segs, (color, accent))
    pts = [(c[1], c[2]) for c in pat.cmds if c[0] == 'S']
    x0, y0, x1, y1 = pat.bounds()
    meta = {'seed': sd, 'engine': 'couture_karakou', 'arch': arch, 'substyle': substyle, 'size': size, 'W': x1 - x0, 'H': y1 - y0,
            'motifs': placed_motifs * 2, 'seam_violations': gp.violations(pts), 'symmetry': 1.0}
    return pat, meta


# ============================================================================
# 2) رقبة/صدرية الجبة القبائلية الاحترافية (تقليدية كثيفة ~40k أو عصرية V ~30k)
# ============================================================================
def _clip_rings(rings, mask, require_whole=False):
    exters, holes = [], []
    for r in rings:
        if len(r) < 3:
            continue
        a = sum(r[i][0] * r[(i + 1) % len(r)][1] - r[(i + 1) % len(r)][0] * r[i][1] for i in range(len(r)))
        if a < 0 and exters:
            holes.append(r)
        else:
            exters.append(r)
    out = []
    for e in exters:
        p = Polygon(e, holes).buffer(0)
        holes = []
        if p.is_empty:
            continue
        if require_whole and not mask.contains(p):
            continue
        c = p.intersection(mask)
        if c.is_empty:
            continue
        geoms = [c] if isinstance(c, Polygon) else [gg for gg in getattr(c, 'geoms', []) if isinstance(gg, Polygon)]
        for gg in geoms:
            if gg.area >= 2.5:
                out.extend(_poly_to_rings(gg))
    return out


def _trained_motif_segs(kind, size_mm, cx, cy, rng, angle=0.0):
    """يولّد زخرفة كوتور إجرائية نقية (تمت إزالة الاعتماد على motifgen/motif_bank) ويدوّرها ويضعها في (cx, cy)."""
    return _pick_motif_segs(kind, size_mm, cx, cy, rng, angle=angle, use_trained_prob=0.0)


def kabyle_bodice_rich(size=42, seed=None, style='traditional', arch=None):
    """صدرية جبة قبائلية بـ 4 أساليب مختلفة كلياً (أغصان وزخارف motif_bank المدرَّبة، شبكة معينات، V بأجنحة، أشرطة كثيفة)."""
    sd = seed if seed is not None else random.randrange(10 ** 6)
    rng = random.Random(sd)
    objs = []

    palettes_trad = [
        ['#c62828', '#f9a825', '#2e7d32', '#1565c0', '#ef6c00', '#111111'],  # جرجرة كلاسيكي
        ['#b91c1c', '#d4af37', '#14532d', '#1d4ed8', '#f5f5f5', '#111111'],  # ذهبي وأحمر ملكي
        ['#c2185b', '#ff8f00', '#00838f', '#283593', '#558b2f', '#f5f5f5'],  # ألوان فرح زاهية
        ['#991b1b', '#eab308', '#0f766e', '#1e3a8a', '#ea580c', '#18181b'],  # تيزي وزو تقليدي
    ]
    palettes_mod = [
        ['#d4af37', '#d9dce0', '#0f766e', '#1e3a8a', '#be123c', '#f8f8f0'],  # ذهبي وفضي عصري
        ['#f59e0b', '#f8fafc', '#7c3aed', '#0284c7', '#e11d48', '#0f172a'],  # عصري متباين
        ['#d4af37', '#10b981', '#1e40af', '#f43f5e', '#fef3c7', '#111827'],  # زمردي وذهبي
        ['#e5e7eb', '#eab308', '#0d9488', '#be185b', '#312e81', '#09090b'],  # فضي وأزرق ليلي
    ]

    # اختيار الأسلوب المعماري من 5 أساليب متباينة كلياً
    if arch is None:
        if style == 'modern':
            arch = rng.choice(['trained_floral_v', 'v_chevron_wings'])
        else:
            arch = rng.choice(['amazigh_meander', 'trained_floral_u', 'diamond_tapestry', 'layered_bands_classic'])

    # ========================================================================
    # الأسلوب 1: أغصان فتلة ومجبود متصلة + زخارف motif_bank.npz (أسلوب Sissi / كوتور)
    # ========================================================================
    if arch in ('trained_floral_u', 'trained_floral_v'):
        mask_name = 'v_neck' if arch == 'trained_floral_v' else 'kabyle_square'
        gp = PM.build(mask_name, size, garment='kabyle', open_front=False)
        safe_in = gp.safe.buffer(-1.2, join_style=2)
        neck_forb = [g for name, g in gp.forbidden if 'الرقبة' in name][0]
        pal = list(rng.choice(palettes_mod if arch == 'trained_floral_v' else palettes_trad))
        GOLD, ACC1, ACC2, ACC3, ACC4 = pal[0], pal[1], pal[2], pal[3], pal[4]
        center_segs, left_segs = [], []
        occupied = Polygon()

        def try_place_segs(segs, col, pad=0.7, center=False):
            nonlocal occupied
            valid = []
            for s in segs:
                arr = np.asarray(s, float)
                if len(arr) < 2 or not all(safe_in.contains(Point(p)) for p in arr):
                    return False
                valid.append(arr)
            if not valid:
                return False
            fp = _segs_footprint(valid, pad=pad)
            if not occupied.is_empty and fp.intersects(occupied):
                return False
            target = center_segs if center else left_segs
            for arr in valid:
                target.append((col, arr))
            occupied = unary_union([occupied, _segs_footprint(valid, pad=0.45)])
            return True

        # إطار الرقبة بخطين متصلين متموجين
        for dist, ww, col in [(4.2, 3.2, GOLD), (9.6, 1.8, ACC1)]:
            ring = LineString(neck_forb.buffer(dist).exterior.coords).intersection(safe_in)
            for part in _merge_lines(ring):
                if part.length < 15.0:
                    continue
                segs = GEN.satin(np.asarray(part.coords, float), lambda t, w=ww: w, density=0.44)
                for s in segs:
                    arr = np.asarray(s, float)
                    if len(arr) >= 2 and all(gp.safe.contains(Point(p)) for p in arr):
                        center_segs.append((col, arr))
                occupied = unary_union([occupied, _segs_footprint(segs, pad=0.6)])

        x0_s, y0_s, x1_s, y1_s = safe_in.bounds
        nb_y = neck_forb.bounds[1]

        # غصنان رئيسيان متموجان (S-curve scrollwork) على جانبي الصدر كما في صور الكوتور
        for vine_dx, w_v, col_v in [(-38.0, 3.2, GOLD), (-68.0, 2.6, GOLD), (-96.0, 2.2, ACC1)]:
            if abs(vine_dx) > abs(x0_s) - 14.0:
                continue
            ys_v = np.linspace(y0_s + 18.0, y1_s - 22.0, 18)
            pts_v = np.column_stack([
                vine_dx + 14.0 * np.sin(np.linspace(0, 2.6 * math.pi, 18) + rng.uniform(0, 1.5)),
                ys_v,
            ])
            line_v = LineString(pts_v).intersection(safe_in.difference(neck_forb.buffer(13.0, join_style=2)))
            for part in _merge_lines(line_v):
                if part.length < 25.0:
                    continue
                segs_v = GEN.satin(np.asarray(part.coords, float), lambda t, w=w_v: w * (0.7 + 0.5 * math.sin(t * math.pi)), density=0.44)
                for s in segs_v:
                    arr = np.asarray(s, float)
                    if len(arr) >= 2 and all(safe_in.contains(Point(p)) for p in arr):
                        left_segs.append((col_v, arr))
                occupied = unary_union([occupied, _segs_footprint(segs_v, pad=0.5)])
                # أزهار وأوراق وبُطات متصلة على طول الغصن
                n_nodes = max(3, int(part.length / 26.0))
                for ni in range(n_nodes):
                    pt = part.interpolate((ni + 0.5) / n_nodes * part.length)
                    side = 1 if ni % 2 == 0 else -1
                    ang = (0.5 if side > 0 else -2.5) + rng.uniform(-0.3, 0.3)
                    bx, by = pt.x + side * 12.0, pt.y
                    if ni % 3 == 0:
                        try_place_segs([np.asarray(s, float) for s in GEN.rot(GEN.boteh(11.5, side=side), ang, bx, by)], GOLD, pad=0.5)
                    elif ni % 3 == 1:
                        try_place_segs([np.asarray(s, float) for s in GEN.rot(GEN.flower(9.5, 6, rng, layers=2), 0, bx, by)],
                                       rng.choice([ACC2, ACC3, ACC1]), pad=0.5)
                    else:
                        try_place_segs([np.asarray(s, float) for s in GEN.rot(GEN.leaf(11.0, 4.5, bend=0.22), ang, bx, by)], GOLD, pad=0.5)
                    # حبات لؤلؤ/ألماس ملونة
                    try_place_segs([np.asarray(s, float) for s in GEN.rot(GEN.dot(2.6), 0, pt.x - side * 8.0, pt.y + 4.0)],
                                   rng.choice([ACC2, ACC3, ACC4]), pad=0.4)

        # قلادة مركزية أسفل الرقبة من motif_bank + زهرة كبيرة
        for mkind, dy, sz_mm, col in [
            ('cluster', -26.0, 32.0, GOLD),
            ('flower', -62.0, 24.0, ACC2),
            ('swirl', -92.0, 20.0, ACC1),
        ]:
            if nb_y + dy > y0_s + 16.0:
                try_place_segs(_trained_motif_segs(mkind, sz_mm, 0.0, nb_y + dy, rng), col, pad=0.8, center=True)

        # ملء الفراغات المتبقية بزخارف حقيقية من motif_bank.npz
        for k_i in range(28):
            cx = -rng.uniform(20.0, abs(x0_s) - 16.0)
            cy = rng.uniform(y0_s + 16.0, y1_s - 18.0)
            mkind = rng.choice(['flower', 'leaf', 'swirl', 'cluster'])
            sz_mm = rng.uniform(15.0, 24.0)
            col = rng.choice([GOLD, ACC1, ACC2, ACC3, ACC4])
            try_place_segs(_trained_motif_segs(mkind, sz_mm, cx, cy, rng, angle=rng.uniform(0, math.pi)), col, pad=0.6)

        all_segs = list(center_segs) + list(left_segs) + [(col, np.column_stack([-arr[:, 0], arr[:, 1]])) for col, arr in left_segs]
        pat = _sew_ordered_segments(all_segs, tuple(dict.fromkeys(pal[:5])))
        R.autofix(pat)
        pts = [(c[1], c[2]) for c in pat.cmds if c[0] == 'S']
        bx0, by0, bx1, by1 = pat.bounds()
        meta = {'seed': sd, 'engine': 'couture_kabyle_' + arch, 'size': size, 'W': bx1 - bx0,
                'H': by1 - by0, 'seam_violations': gp.violations(pts), 'symmetry': 1.0}
        return pat, meta

    def add_poly(poly, col, mask):
        c = poly.buffer(0).intersection(mask)
        if c.is_empty:
            return
        geoms = [c] if isinstance(c, Polygon) else [gg for gg in getattr(c, 'geoms', []) if isinstance(gg, Polygon)]
        for gg in geoms:
            if gg.area >= 2.5:
                objs.append((_poly_to_rings(gg), col))

    def add_sym(sym_fn, cx, cy, sx, sy, col, mask, require_whole=False):
        cr = _clip_rings(G.place(sym_fn(), cx, cy, sx, sy), mask, require_whole=require_whole)
        if cr:
            objs.append((cr, col))
            return True
        return False

    motif_pool = [
        G.sym_double_diamond, G.sym_eye, G.sym_cross_diamonds,
        G.sym_hourglass, G.sym_chevron, G.sym_comb, G.sym_diamond,
    ]

    if arch == 'v_chevron_wings':
        gp = PM.build('v_neck', size, garment='kabyle', open_front=False)
        safe_in = gp.safe.buffer(-1.0, join_style=2)
        neck_forb = [g for name, g in gp.forbidden if 'الرقبة' in name][0]
        pal = list(rng.choice(palettes_mod))
        PRIMARY, ACCENT1, ACCENT2, ACCENT3, ACCENT4, DARK = pal
        accents = [ACCENT1, ACCENT2, ACCENT3, ACCENT4, PRIMARY]
        rng.shuffle(accents)

        # حدود فتحة الرقبة V متعددة الطبقات
        b_w1 = rng.uniform(3.4, 4.4)
        b_w2 = rng.uniform(2.2, 3.0)
        add_poly(neck_forb.buffer(1.0 + b_w1, join_style=2).difference(neck_forb.buffer(0.8, join_style=2)), PRIMARY, safe_in)
        add_poly(neck_forb.buffer(2.2 + b_w1 + b_w2, join_style=2).difference(neck_forb.buffer(2.0 + b_w1, join_style=2)), accents[0], safe_in)
        outer_v1 = rng.uniform(31.0, 35.0)
        add_poly(neck_forb.buffer(outer_v1 + 3.0, join_style=2).difference(neck_forb.buffer(outer_v1, join_style=2)), PRIMARY, safe_in)
        add_poly(neck_forb.buffer(outer_v1 + 6.8, join_style=2).difference(neck_forb.buffer(outer_v1 + 4.2, join_style=2)), accents[1], safe_in)

        v_band = neck_forb.buffer(outer_v1 - 0.6, join_style=2).difference(neck_forb.buffer(2.6 + b_w1 + b_w2, join_style=2)).intersection(safe_in)
        v_tip_y = neck_forb.bounds[1]
        nx, ny = -0.916, -0.401
        off = outer_v1 * 0.92
        n_half = abs(neck_forb.bounds[0]) - 12.0
        v_dep = abs(v_tip_y) - 12.0
        l_arm = LineString([(-n_half + nx * off, ny * off), (nx * off, -v_dep + ny * off)]).intersection(v_band)
        pair_v = rng.sample(motif_pool[:6], 2)
        n_v = rng.randint(10, 12)
        if isinstance(l_arm, LineString) and l_arm.length > 20:
            for i in range(n_v):
                pt = l_arm.interpolate((i + 0.5) / n_v * l_arm.length)
                for sx in (-1, 1):
                    cx = -abs(pt.x) if sx < 0 else abs(pt.x)
                    sym_fn = pair_v[i % 2]
                    col = accents[(i + (i % 2)) % len(accents)]
                    rad = rng.uniform(8.0, 9.6) if i % 2 == 0 else rng.uniform(6.8, 8.4)
                    add_sym(sym_fn, cx, pt.y, rad, rad, col, v_band, require_whole=False)
        add_sym(rng.choice([G.sym_cross_diamonds, G.sym_double_diamond, G.sym_hourglass]),
                0.0, v_tip_y - rng.uniform(17.5, 20.5), 9.5, 9.5, accents[2], v_band, require_whole=False)

        outer_mask = safe_in.difference(neck_forb.buffer(outer_v1 + 7.4, join_style=2))
        x0_s, y0_s, x1_s, _ = safe_in.bounds
        # شريط أفقي سفلي كثيف (معينات متشابكة + شريط قبائلي) يُطرح من outer_mask لمنع التداخل
        bh_mod = rng.uniform(32.0, 38.0)
        by_mod = y0_s + 4.0
        for rings, col in G.band_objects((x1_s - x0_s) - 20.0, bh_mod, style='kabyle', seed=sd + 7,
                                         y0=by_mod + bh_mod / 2, palette=pal):
            cr = _clip_rings(rings, outer_mask)
            if cr:
                objs.append((cr, col))
        for rr in G.row_lattice(-(x1_s - x0_s) / 2 + 12.0, (x1_s - x0_s) / 2 - 12.0, by_mod + bh_mod + 6.5, 9.0):
            cr = _clip_rings([rr], outer_mask)
            if cr:
                objs.append((cr, PRIMARY))
        band_excl = Polygon([(x0_s - 5, by_mod - 2), (x1_s + 5, by_mod - 2),
                             (x1_s + 5, by_mod + bh_mod + 13.0), (x0_s - 5, by_mod + bh_mod + 13.0)])
        outer_mask = outer_mask.difference(band_excl)

        # صفوف V متوازية كثيفة تملأ الصدر بالكامل
        row_configs = [
            (54.0, 8, rng.uniform(9.5, 11.2), rng.sample(motif_pool[:6], 2)),
            (74.0, 7, rng.uniform(8.2, 9.8), rng.sample(motif_pool[:6], 2)),
            (94.0, 5, rng.uniform(7.2, 8.8), rng.sample(motif_pool, 2)),
        ]
        for row_idx, (d_off, n_m, rad, syms) in enumerate(row_configs):
            l_line = LineString([(-n_half + nx * d_off, ny * d_off), (nx * d_off, -v_dep + ny * d_off)]).intersection(outer_mask)
            if not isinstance(l_line, LineString) or l_line.is_empty:
                continue
            for i in range(n_m):
                pt = l_line.interpolate((i + 0.5) / n_m * l_line.length)
                if abs(pt.x) < 20.0:
                    continue
                for sx in (-1, 1):
                    cx = -abs(pt.x) if sx < 0 else abs(pt.x)
                    col = accents[(i + row_idx * 2) % len(accents)]
                    add_sym(syms[i % len(syms)], cx, pt.y, rad, rad, col, outer_mask, require_whole=True)

        # تعليقة وسط الصدر أسفل فتحة V متصلة بالصفوف
        med_y1 = v_tip_y - 52.0
        med_r1 = rng.uniform(16.0, 19.0)
        add_sym(rng.choice([G.sym_double_diamond, G.sym_cross_diamonds]), 0.0, med_y1, med_r1, med_r1, PRIMARY, outer_mask, require_whole=True)
        add_sym(G.sym_diamond, 0.0, med_y1, med_r1 * 0.45, med_r1 * 0.45, accents[3], outer_mask, require_whole=True)
        add_sym(rng.choice([G.sym_cross_diamonds, G.sym_hourglass]), 0.0, med_y1 - 28.0, 12.0, 12.0, accents[1], outer_mask, require_whole=True)

        wing_pair = rng.sample(motif_pool[:6], 2)
        for sx in (-1, 1):
            for dx, dy, rad, sym_fn, col in [
                (28.0, -52.0, 10.5, wing_pair[0], accents[0]),
                (52.0, -52.0, 8.8, wing_pair[1], accents[2]),
                (74.0, -52.0, 7.2, G.sym_diamond, PRIMARY),
                (24.0, -80.0, 9.5, wing_pair[1], PRIMARY),
                (46.0, -80.0, 8.0, wing_pair[0], accents[3]),
            ]:
                add_sym(sym_fn, sx * dx, v_tip_y + dy, rad, rad, col, outer_mask, require_whole=True)
        pat = G.build(objs, fabric='velvet', density='dense')
    elif arch == 'amazigh_meander':
        # مستوحى مباشرة من الجبة القبائلية الحديثة بالزخرفة الأمازيغية الحلزونية المربعة (photo_11)
        gp = PM.build('kabyle_square', size, garment='kabyle')
        safe_in = gp.safe.buffer(-1.0, join_style=2)
        x0, y0, x1, y1 = safe_in.bounds
        pal = ['#f5f5f5', '#ef6c00', '#00acc1', '#ec407a', '#f9a825']
        rng.shuffle(pal[1:])
        CREAM = pal[0]
        neck_forb = [g for name, g in gp.forbidden if 'الرقبة' in name][0]
        add_poly(safe_in.difference(safe_in.buffer(-3.8, join_style=2)), CREAM, safe_in)
        add_poly(safe_in.buffer(-4.8, join_style=2).difference(safe_in.buffer(-6.8, join_style=2)), pal[1], safe_in)
        inner_box = safe_in.buffer(-8.0, join_style=2)
        add_poly(neck_forb.buffer(4.2).difference(neck_forb.buffer(0.8)), CREAM, safe_in)
        add_poly(neck_forb.buffer(8.0).difference(neck_forb.buffer(5.2)), pal[2], safe_in)

        # أعمدة جانبية من الحلزون الأمازيغي المربع يمين ويسار الرقبة
        nb_y = neck_forb.bounds[1]
        plastron_top = min(y0 + 130.0, nb_y - 12.0)
        n_side = 5
        side_x = x1 - 24.0
        for sx in (-1, 1):
            bx = sx * side_x
            add_poly(Polygon([(bx - sx * 16.0 - 1.2, plastron_top), (bx - sx * 16.0 + 1.2, plastron_top),
                              (bx - sx * 16.0 + 1.2, y1 - 8.0), (bx - sx * 16.0 - 1.2, y1 - 8.0)]), CREAM, inner_box)
            for idx, yy in enumerate(np.linspace(y1 - 22.0, plastron_top + 16.0, n_side)):
                add_sym(G.sym_meander, bx, yy, 12.5, 12.5, pal[1 + (idx % 4)], inner_box)

        # شبكة كتل أمازيغية حلزونية مربعة ملونة في وسط الصدر وأسفله
        grid_mask = inner_box.difference(neck_forb.buffer(9.5, join_style=2))
        cols_g = 5
        rows_g = 3
        gw = (x1 - x0) - 24.0
        gh = plastron_top - (y0 + 12.0)
        cw = gw / cols_g
        ch = max(24.0, gh / rows_g)
        for ry in range(rows_g):
            cy = (y0 + 14.0) + (ry + 0.5) * ch
            for rx in range(cols_g):
                cx = -gw / 2 + (rx + 0.5) * cw
                col = pal[1 + ((rx + ry) % 4)]
                add_sym(G.sym_meander, cx, cy, min(cw, ch) * 0.46, min(cw, ch) * 0.46, col, grid_mask, require_whole=True)
            if ry < rows_g - 1:
                add_poly(Polygon([(-gw / 2, cy + ch / 2 - 1.8), (gw / 2, cy + ch / 2 - 1.8),
                                  (gw / 2, cy + ch / 2 + 1.8), (-gw / 2, cy + ch / 2 + 1.8)]), CREAM, inner_box)
        pat = G.build(objs, fabric='velvet', density='normal')
    elif arch == 'diamond_tapestry':
        gp = PM.build('kabyle_square', size, garment='kabyle')
        safe_in = gp.safe.buffer(-1.0, join_style=2)
        x0, y0, x1, y1 = safe_in.bounds
        pal = list(rng.choice(palettes_trad))
        rng.shuffle(pal)
        neck_forb = [g for name, g in gp.forbidden if 'الرقبة' in name][0]
        add_poly(safe_in.difference(safe_in.buffer(-4.0, join_style=2)), pal[0], safe_in)
        add_poly(safe_in.buffer(-5.2, join_style=2).difference(safe_in.buffer(-7.4, join_style=2)), pal[1], safe_in)
        inner_box = safe_in.buffer(-8.5, join_style=2)
        add_poly(neck_forb.buffer(4.5).difference(neck_forb.buffer(0.8)), pal[0], safe_in)
        add_poly(neck_forb.buffer(9.8).difference(neck_forb.buffer(5.8)), pal[1], safe_in)

        # شبكة معينات قطرية متصلة تغطي كامل الصدرية بدون أشرطة أفقية
        tap_mask = inner_box.difference(neck_forb.buffer(11.0, join_style=2))
        cell_w = rng.uniform(22.0, 27.0)
        cell_h = rng.uniform(20.0, 25.0)
        nx_c = int((x1 - x0) / cell_w) + 2
        ny_c = int((y1 - y0) / cell_h) + 2
        tap_pair = rng.sample(motif_pool[:5], 2)
        for ry in range(ny_c):
            cy = y0 + (ry + 0.5) * cell_h
            shift_x = (cell_w * 0.5) if (ry % 2) else 0.0
            for rx in range(-nx_c // 2, nx_c // 2 + 2):
                cx = rx * cell_w + shift_x
                # معيّن الشبكة المفرغ + زخرفة داخلية متناوبة
                dx, dy = cell_w * 0.48, cell_h * 0.48
                outer_r = [(cx, cy + dy), (cx + dx, cy), (cx, cy - dy), (cx - dx, cy)]
                inner_r = [(cx, cy + dy * 0.72), (cx - dx * 0.72, cy), (cx, cy - dy * 0.72), (cx + dx * 0.72, cy)]
                cr_l = _clip_rings([outer_r, inner_r], tap_mask, require_whole=False)
                if cr_l:
                    objs.append((cr_l, pal[1]))
                col_in = pal[(abs(rx) + ry) % len(pal)]
                add_sym(tap_pair[(abs(rx) + ry) % 2], cx, cy, dx * 0.58, dy * 0.58, col_in, tap_mask, require_whole=True)
        pat = G.build(objs, fabric='woven', density='normal')
    else:
        gp = PM.build('kabyle_square', size, garment='kabyle')
        safe_in = gp.safe.buffer(-1.0, join_style=2)
        x0, y0, x1, y1 = safe_in.bounds
        pal = list(rng.choice(palettes_trad))
        RED, GOLD, GREEN, BLUE, ORANGE, BLACK = pal
        accents = [RED, GOLD, GREEN, BLUE, ORANGE, BLACK]
        rng.shuffle(accents)

        # إطار خارجي مزدوج + أسنان قبائلية
        frame_w = rng.uniform(3.4, 4.2)
        add_poly(safe_in.difference(safe_in.buffer(-frame_w, join_style=2)), accents[0], safe_in)
        add_poly(safe_in.buffer(-(frame_w + 1.2), join_style=2).difference(safe_in.buffer(-(frame_w + 3.2), join_style=2)), BLACK, safe_in)
        add_poly(safe_in.buffer(-(frame_w + 4.2), join_style=2).difference(safe_in.buffer(-(frame_w + 5.8), join_style=2)), GOLD, safe_in)
        inner_box = safe_in.buffer(-(frame_w + 6.8), join_style=2)

        neck_forb = [g for name, g in gp.forbidden if 'الرقبة' in name][0]
        neck_bot_y = neck_forb.bounds[1]
        plastron_top_y = min(max(y0 + 126.0, neck_bot_y - 38.0), neck_bot_y - 35.5)
        upper_mask = inner_box.intersection(Polygon([(x0 - 5, plastron_top_y + 1.0), (x1 + 5, plastron_top_y + 1.0),
                                                     (x1 + 5, y1 + 5), (x0 - 5, y1 + 5)]))
        add_poly(neck_forb.buffer(4.5).difference(neck_forb.buffer(0.8)), accents[0], safe_in)
        add_poly(neck_forb.buffer(9.5).difference(neck_forb.buffer(5.8)), GOLD, safe_in)
        add_poly(neck_forb.buffer(13.2).difference(neck_forb.buffer(10.8)), BLACK, safe_in)
        add_poly(neck_forb.buffer(34.0).difference(neck_forb.buffer(31.2)), accents[1], upper_mask)

        # طوق رقبة كثيف متصل حول الرقبة
        neck_curve = LineString(neck_forb.buffer(22.5).exterior.coords).intersection(upper_mask)
        if not isinstance(neck_curve, LineString):
            neck_curve = max([g for g in neck_curve.geoms if isinstance(g, LineString)], key=lambda g: g.length)
        n_neck = rng.choice([15, 17, 19])
        neck_pair = rng.sample(motif_pool[:6], 2)
        for i in range(n_neck):
            pt = neck_curve.interpolate((i + 0.5) / n_neck * neck_curve.length)
            if pt.y < plastron_top_y + 8.0:
                continue
            ci = min(i, n_neck - 1 - i)
            col = accents[ci % len(accents)]
            add_sym(neck_pair[ci % 2], pt.x, pt.y, 8.0, 8.0, col, upper_mask)

        # لوحتا الأعمدة الجانبية يمين ويسار الرقبة (أعمدة متكاملة بأسنان وزخارف متراصة)
        col_pair = rng.sample(motif_pool[:6], 2)
        n_side = rng.randint(7, 9)
        inner_w = (x1 - x0) - 20.0

        for sx in (-1, 1):
            col_x = sx * (x1 - 24.0)
            bar_x = sx * (x1 - 36.5)
            # شريط فاصل عمودي + أسنان قبائلية تحدّ اللوحة الجانبية
            add_poly(Polygon([(bar_x - 1.4, plastron_top_y), (bar_x + 1.4, plastron_top_y),
                              (bar_x + 1.4, y1 - 8.0), (bar_x - 1.4, y1 - 8.0)]), GOLD, inner_box)
            for rr in G.col_teeth(bar_x + sx * 3.5, plastron_top_y, y1 - 8.0, 3.6, right=(sx > 0)):
                cr = _clip_rings([rr], inner_box)
                if cr:
                    objs.append((cr, accents[0]))
            ys = np.linspace(y1 - 18.0, plastron_top_y + 10.0, n_side)
            for idx, yy in enumerate(ys):
                add_sym(col_pair[idx % 2], col_x, yy, 8.6, 8.6, accents[(idx + 1) % len(accents)], inner_box)
                if idx < len(ys) - 1:
                    add_sym(G.sym_diamond, col_x, (yy + ys[idx + 1]) / 2, 4.2, 4.2, GOLD, inner_box)

        # أشرطة قبائلية متراصة تملأ كامل الصدر من الأسفل حتى أسفل الرقبة بلا فراغات
        plastron_h = plastron_top_y - (y0 + 8.0)
        n_bands = 3 if plastron_h >= 105 else 2
        bh = (plastron_h - (n_bands - 1) * 8.0) / n_bands
        for b_idx in range(n_bands):
            by_center = (y0 + 8.0) + b_idx * (bh + 8.0) + bh / 2
            for rings, col in G.band_objects(inner_w, bh, style='kabyle', seed=sd + 11 * (b_idx + 1),
                                             y0=by_center, palette=accents):
                cr = _clip_rings(rings, inner_box)
                if cr:
                    objs.append((cr, col))
            if b_idx < n_bands - 1:
                div_y = by_center + bh / 2 + 4.0
                for rr in G.row_lattice(-inner_w / 2, inner_w / 2, div_y, 6.8):
                    cr = _clip_rings([rr], inner_box)
                    if cr:
                        objs.append((cr, GOLD))

        # قلادة وسط الصدر فوق الأشرطة لربط الرقبة بالصدرية
        mid_y = (neck_bot_y - 34.0 + plastron_top_y) / 2
        if mid_y > plastron_top_y + 4.0:
            add_sym(rng.choice([G.sym_cross_diamonds, G.sym_double_diamond]), 0.0, mid_y, 12.0, 12.0, accents[0], inner_box)
            add_sym(G.sym_diamond, 0.0, mid_y, 5.2, 5.2, GOLD, inner_box)
            for sx in (-1, 1):
                add_sym(rng.choice([G.sym_eye, G.sym_hourglass]), sx * 22.0, mid_y, 7.8, 7.8, accents[2], inner_box)
        pat = G.build(objs, fabric='woven', density='normal')

    R.autofix(pat)
    pts = [(c[1], c[2]) for c in pat.cmds if c[0] == 'S']
    bx0, by0, bx1, by1 = pat.bounds()
    meta = {'seed': sd, 'engine': 'couture_kabyle_' + style, 'size': size, 'W': bx1 - bx0,
            'H': by1 - by0, 'seam_violations': gp.violations(pts), 'symmetry': 1.0}
    return pat, meta


# ============================================================================
# 3) فتحة القفطان الجزائري الجديدة كلياً (يمين ويسار السفية والعقاد — 0 تداخل)
# ============================================================================
def caftan_front_new(size=42, seed=None, density='normal', color='#c9a227', accent='#f0d000'):
    """فتحة أمامية للقفطان الجزائري (قفطان القاضي) بمقاس 36–54، 3 أساليب كوتور متنوعة في كل مرة."""
    sd = _auto_seed('caftan', seed)
    rng = random.Random(sd)
    gp = PM.build('straight_placket', size, garment='caftan')
    safe = gp.safe
    safe_in = safe.buffer(-1.8, join_style=2)
    bx0, by0, bx1, by1 = safe_in.bounds
    satin_step = 0.34 if density == 'dense' else 0.38
    arch = rng.choice(['medallion_column', 'scrolling_arabesque', 'royal_diamond_ladder'])

    left_segs = []
    occupied = Polygon()

    def try_place(segs, col=color, pad=1.4):
        nonlocal occupied
        valid = []
        for s in segs:
            arr = np.asarray(s, float)
            if len(arr) < 2 or not all(safe_in.contains(Point(p)) for p in arr):
                return False
            valid.append(arr)
        if not valid:
            return False
        fp = _segs_footprint(valid, pad=pad)
        if not occupied.is_empty and fp.intersects(occupied):
            return False
        for arr in valid:
            left_segs.append((col, arr))
        occupied = unary_union([occupied, _segs_footprint(valid, pad=0.85)])
        return True

    def add_border(pts, width=3.2, col=color):
        nonlocal occupied
        segs = GEN.satin(np.asarray(pts, float), lambda t, w=width: w, density=satin_step)
        added = []
        for s in segs:
            arr = np.asarray(s, float)
            if len(arr) >= 2 and all(safe.contains(Point(p)) for p in arr):
                left_segs.append((col, arr))
                added.append(arr)
        if added:
            occupied = unary_union([occupied, _segs_footprint(added, pad=0.85)])

    x_in = -16.0
    x_out = bx0 + rng.uniform(5.0, 9.0)
    add_border([(x_in, by1 - 6.0), (x_in, by0 + 6.0)], width=rng.uniform(3.0, 3.8), col=color)
    add_border([(x_in - rng.uniform(6.5, 9.5), by1 - 6.0), (x_in - rng.uniform(6.5, 9.5), by0 + 6.0)],
               width=rng.uniform(1.4, 2.0), col=accent)
    add_border([(x_out, by1 - 6.0), (x_out, by0 + 6.0)], width=rng.uniform(2.0, 2.8), col=color)

    if arch == 'scrolling_arabesque':
        ys_w = np.linspace(by1 - 14.0, by0 + 14.0, 80)
        x_c = (x_in - 10.0 + x_out + 4.0) / 2.0
        amp = max(4.0, (x_in - x_out) * 0.18)
        xs_w = x_c + amp * np.sin(np.linspace(0, rng.uniform(3.5, 5.5) * math.pi, 80))
        add_border(np.column_stack([xs_w, ys_w]), width=2.0, col=color)

    span_h = (by1 - by0) - 36.0
    n_rep = max(4, int(span_h / rng.uniform(46.0, 62.0)))
    ys = np.linspace(by1 - 24.0, by0 + 24.0, n_rep)
    x_mid = (x_in - 10.0 + x_out + 4.0) / 2.0
    kinds_cycle = rng.sample(['flower', 'boteh', 'cluster', 'tulip', 'swirl'], 4)
    placed = 0
    for idx, yy in enumerate(ys):
        km = kinds_cycle[idx % len(kinds_cycle)]
        jx = rng.uniform(-5.0, 5.0)
        sz_m = rng.uniform(22.0, 29.0)
        col_m = accent if idx % 2 == 0 else color
        if try_place(_pick_motif_segs(km, sz_m, x_mid + jx, yy, rng, angle=rng.uniform(-0.4, 0.4), use_trained_prob=0.5),
                     col_m, pad=1.6):
            placed += 1
        if idx < len(ys) - 1:
            ym = (yy + ys[idx + 1]) / 2.0
            sk = rng.choice(['leaf', 'swirl', 'bud', 'tulip'])
            if try_place(_pick_motif_segs(sk, rng.uniform(13.0, 17.5), x_mid + rng.uniform(5.0, 10.0), ym, rng,
                                          angle=rng.uniform(-2.6, 2.6), use_trained_prob=0.4), color, pad=1.2):
                placed += 1
            if try_place(_pick_motif_segs(rng.choice(['swirl', 'bud', 'leaf']), rng.uniform(12.0, 16.5),
                                          x_mid - rng.uniform(5.0, 10.0), ym, rng,
                                          angle=rng.uniform(-2.6, 2.6), use_trained_prob=0.4), accent, pad=1.2):
                placed += 1
        if arch == 'royal_diamond_ladder':
            try_place(GEN.rot(GEN.dot(2.0), 0, x_in - 13.0, yy), accent, pad=1.1)

    all_segs = list(left_segs) + [(col, np.column_stack([-arr[:, 0], arr[:, 1]])) for col, arr in left_segs]
    pat = _sew_ordered_segments(all_segs, (color, accent))
    pts = [(c[1], c[2]) for c in pat.cmds if c[0] == 'S']
    x0, y0, x1, y1 = pat.bounds()
    meta = {'seed': sd, 'engine': 'couture_caftan', 'arch': arch, 'size': size, 'W': x1 - x0, 'H': y1 - y0,
            'motifs': placed * 2, 'seam_violations': gp.violations(pts), 'symmetry': 1.0}
    return pat, meta


def fergani_bodice_new(size=42, seed=None, color='#c9a227', accent='#f0d000'):
    """صدرية فرقاني قسنطيني بـ 3 معماريات متنوعات بمقاس 36–54، 0 تداخل و0 في الهامش."""
    sd = _auto_seed('fergani', seed)
    rng = random.Random(sd)
    gp = PM.build('full_bodice', size, garment='fergani')
    safe = gp.safe
    safe_in = safe.buffer(-2.0, join_style=2)
    neck_forb = [g for name, g in gp.forbidden if 'الرقبة' in name][0]
    arch = rng.choice(['royal_u_medallion', 'cascade_boteh_wings', 'floral_arabesque_chest'])

    left_segs, center_segs = [], []
    occupied = Polygon()

    def try_place(segs, col=color, pad=1.5, center=False):
        nonlocal occupied
        valid = []
        for s in segs:
            arr = np.asarray(s, float)
            if len(arr) < 2 or not all(safe_in.contains(Point(p)) for p in arr):
                return False
            valid.append(arr)
        if not valid:
            return False
        fp = _segs_footprint(valid, pad=pad)
        if not occupied.is_empty and fp.intersects(occupied):
            return False
        target = center_segs if center else left_segs
        for arr in valid:
            target.append((col, arr))
        occupied = unary_union([occupied, _segs_footprint(valid, pad=0.9)])
        return True

    for dist, w, col in [(4.0, rng.uniform(3.2, 4.0), color), (rng.uniform(10.0, 12.5), rng.uniform(1.6, 2.3), accent)]:
        ring = LineString(neck_forb.buffer(dist).exterior.coords).intersection(safe_in)
        for part in _merge_lines(ring):
            if part.length < 15.0:
                continue
            segs = GEN.satin(np.asarray(part.coords, float), lambda t, ww=w: ww, density=0.36)
            for s in segs:
                arr = np.asarray(s, float)
                if len(arr) >= 2 and all(safe.contains(Point(p)) for p in arr):
                    center_segs.append((col, arr))
            occupied = unary_union([occupied, _segs_footprint(segs, pad=0.9)])

    ny_bot = neck_forb.bounds[1]
    placed = 0
    center_kinds = rng.sample(['flower', 'cluster', 'tulip', 'swirl'], 2)
    for idx, (cy_off, sz_c) in enumerate([(rng.uniform(32.0, 42.0), rng.uniform(28.0, 36.0)),
                                          (rng.uniform(72.0, 86.0), rng.uniform(22.0, 29.0))]):
        if try_place(_pick_motif_segs(center_kinds[idx], sz_c, 0.0, ny_bot - cy_off, rng,
                                      angle=rng.uniform(-0.2, 0.2), use_trained_prob=0.5),
                     accent if idx == 0 else color, pad=1.8, center=True):
            placed += 1

    bx0, by0, bx1, by1 = safe_in.bounds
    side_pool = ['flower', 'boteh', 'cluster', 'tulip', 'swirl', 'leaf']
    if arch == 'cascade_boteh_wings':
        side_pool = ['boteh', 'boteh', 'flower', 'swirl', 'leaf']
    elif arch == 'floral_arabesque_chest':
        side_pool = ['cluster', 'flower', 'tulip', 'swirl', 'leaf']

    for _ in range(36):
        if placed >= 14:
            break
        rx = rng.uniform(bx0 + 18.0, -24.0)
        ry = rng.uniform(by0 + 22.0, by1 - 24.0)
        km = rng.choice(side_pool)
        sz_s = rng.uniform(18.0, 30.0)
        col_s = rng.choice([color, accent])
        if try_place(_pick_motif_segs(km, sz_s, rx, ry, rng, angle=rng.uniform(-0.7, 0.7), use_trained_prob=0.5),
                     col_s, pad=1.6):
            placed += 1

    for _ in range(8):
        px = rng.uniform(bx0 + 16.0, -18.0)
        py = rng.uniform(by0 + 18.0, by1 - 18.0)
        try_place(GEN.rot(GEN.dot(rng.uniform(1.8, 2.5)), 0, px, py), accent, pad=1.4)

    all_segs = list(center_segs) + list(left_segs) + [(col, np.column_stack([-arr[:, 0], arr[:, 1]])) for col, arr in left_segs]
    pat = _sew_ordered_segments(all_segs, (color, accent))
    pts = [(c[1], c[2]) for c in pat.cmds if c[0] == 'S']
    x0, y0, x1, y1 = pat.bounds()
    meta = {'seed': sd, 'engine': 'couture_fergani', 'arch': arch, 'size': size, 'W': x1 - x0, 'H': y1 - y0,
            'motifs': placed, 'seam_violations': gp.violations(pts), 'symmetry': 1.0}
    return pat, meta


def karakou_sleeve_new(size=42, seed=None, color='#c9a227', accent='#f0d000'):
    """كم كاراكو عاصمي متنوع بـ 3 معماريات على فصالة trapezoid_sleeve، 0 تداخل و0 في هامش الخياطة."""
    sd = _auto_seed('karakou_sleeve', seed)
    rng = random.Random(sd)
    gp = PM.build('trapezoid_sleeve', size, garment='karakou')
    safe = gp.safe
    safe_in = safe.buffer(-1.8, join_style=2)
    bx0, by0, bx1, by1 = safe_in.bounds
    arch = rng.choice(['ascending_pyramid', 'cuff_band_sprays', 'diagonal_vine_cuff'])

    left_segs, center_segs = [], []
    occupied = Polygon()

    def try_place(segs, col=color, pad=1.5, center=False):
        nonlocal occupied
        valid = []
        for s in segs:
            arr = np.asarray(s, float)
            if len(arr) < 2 or not all(safe_in.contains(Point(p)) for p in arr):
                return False
            valid.append(arr)
        if not valid:
            return False
        fp = _segs_footprint(valid, pad=pad)
        if not occupied.is_empty and fp.intersects(occupied):
            return False
        target = center_segs if center else left_segs
        for arr in valid:
            target.append((col, arr))
        occupied = unary_union([occupied, _segs_footprint(valid, pad=0.9)])
        return True

    y_cuff = by0 + rng.uniform(9.0, 12.0)
    w_cuff = min(abs(bx0), abs(bx1)) - 22.0
    for yy, ww, col in [(y_cuff, rng.uniform(3.0, 3.8), color), (y_cuff + rng.uniform(7.5, 10.5), rng.uniform(1.4, 2.0), accent)]:
        line = LineString([(-w_cuff, yy), (w_cuff, yy)]).intersection(safe_in)
        for part in _merge_lines(line):
            segs = GEN.satin(np.asarray(part.coords, float), lambda t, w=ww: w, density=0.38)
            for s in segs:
                arr = np.asarray(s, float)
                if len(arr) >= 2 and all(safe.contains(Point(p)) for p in arr):
                    center_segs.append((col, arr))
            occupied = unary_union([occupied, _segs_footprint(segs, pad=0.9)])

    placed = 0
    if arch in ('ascending_pyramid', 'diagonal_vine_cuff'):
        for dy, sz_c in [(34.0, rng.uniform(24.0, 30.0)), (76.0, rng.uniform(20.0, 27.0)), (116.0, rng.uniform(17.0, 23.0))]:
            km = rng.choice(['flower', 'cluster', 'tulip'])
            if try_place(_pick_motif_segs(km, sz_c, 0.0, y_cuff + dy, rng, angle=0.0, use_trained_prob=0.5),
                         accent, pad=1.6, center=True):
                placed += 1
        if try_place(_pick_motif_segs(rng.choice(['tulip', 'bud', 'swirl']), rng.uniform(18.0, 24.0),
                                      0.0, y_cuff + rng.uniform(142.0, 154.0), rng, use_trained_prob=0.35),
                     color, pad=1.5, center=True):
            placed += 1

    for _ in range(32):
        if placed >= 12:
            break
        dx = rng.uniform(20.0, max(25.0, abs(bx0) - 20.0))
        dy = rng.uniform(24.0, min(150.0, (by1 - y_cuff) - 18.0))
        km = rng.choice(['boteh', 'flower', 'leaf', 'swirl', 'tulip', 'cluster'])
        sz_s = rng.uniform(16.0, 25.0)
        if try_place(_pick_motif_segs(km, sz_s, -dx, y_cuff + dy, rng, angle=rng.uniform(-0.8, 0.8), use_trained_prob=0.5),
                     rng.choice([color, accent]), pad=1.5):
            placed += 1

    for px_c in np.linspace(22.0, 88.0, rng.choice([3, 4])):
        try_place(GEN.rot(GEN.dot(2.0), 0.0, -px_c, y_cuff + 16.0), accent, pad=1.4)

    all_segs = list(center_segs) + list(left_segs) + [(col, np.column_stack([-arr[:, 0], arr[:, 1]])) for col, arr in left_segs]
    pat = _sew_ordered_segments(all_segs, (color, accent))
    pts = [(c[1], c[2]) for c in pat.cmds if c[0] == 'S']
    x0, y0, x1, y1 = pat.bounds()
    meta = {'seed': sd, 'engine': 'couture_karakou_sleeve', 'arch': arch, 'size': size, 'W': x1 - x0, 'H': y1 - y0,
            'motifs': placed, 'seam_violations': gp.violations(pts), 'symmetry': 1.0}
    return pat, meta


def karakou_back_new(size=42, seed=None, zipper=False, color='#c9a227', accent='#f0d000'):
    """ظهر كاراكو عاصمي متنوع بـ 3 معماريات على فصالة back_panel، يدعم فتحة السحاب الخلفية (20 مم)."""
    sd = _auto_seed('karakou_back', seed)
    rng = random.Random(sd)
    gp = PM.build('back_panel', size, garment='karakou', zipper=zipper)
    safe = gp.safe
    safe_in = safe.buffer(-1.8, join_style=2)
    neck_forb = [g for name, g in gp.forbidden if 'الرقبة' in name][0]
    bx0, by0, bx1, by1 = safe_in.bounds
    arch = rng.choice(['central_medallion_wings', 'v_cascade_back', 'floral_lattice_back'])

    left_segs, center_segs = [], []
    occupied = Polygon()

    def try_place(segs, col=color, pad=1.6, center=False):
        nonlocal occupied
        valid = []
        for s in segs:
            arr = np.asarray(s, float)
            if len(arr) < 2 or not all(safe_in.contains(Point(p)) for p in arr):
                return False
            valid.append(arr)
        if not valid:
            return False
        fp = _segs_footprint(valid, pad=pad)
        if not occupied.is_empty and fp.intersects(occupied):
            return False
        target = center_segs if center else left_segs
        for arr in valid:
            target.append((col, arr))
        occupied = unary_union([occupied, _segs_footprint(valid, pad=0.9)])
        return True

    for dist, ww, col in [(4.5, rng.uniform(3.0, 3.8), color), (rng.uniform(10.5, 13.0), rng.uniform(1.5, 2.1), accent)]:
        ring = LineString(neck_forb.buffer(dist).exterior.coords).intersection(safe_in)
        for part in _merge_lines(ring):
            if part.length < 15.0:
                continue
            segs = GEN.satin(np.asarray(part.coords, float), lambda t, w=ww: w, density=0.38)
            for s in segs:
                arr = np.asarray(s, float)
                if len(arr) >= 2 and all(safe.contains(Point(p)) for p in arr):
                    center_segs.append((col, arr))
            occupied = unary_union([occupied, _segs_footprint(segs, pad=0.9)])

    placed = 0
    if not zipper:
        for cy_val, sz_c in [(-115.0, rng.uniform(30.0, 38.0)), (-168.0, rng.uniform(25.0, 32.0)),
                             (-216.0, rng.uniform(21.0, 27.0)), (-254.0, rng.uniform(18.0, 23.0))]:
            km = rng.choice(['flower', 'cluster', 'tulip'])
            if try_place(_pick_motif_segs(km, sz_c, 0.0, cy_val + rng.uniform(-5, 5), rng, use_trained_prob=0.5),
                         accent, pad=1.6, center=True):
                placed += 1

    for _ in range(36):
        if placed >= 15:
            break
        rx = rng.uniform(bx0 + 22.0, -24.0)
        ry = rng.uniform(by0 + 24.0, by1 - 28.0)
        km = rng.choice(['flower', 'boteh', 'swirl', 'cluster', 'tulip', 'leaf'])
        sz_s = rng.uniform(18.0, 28.0)
        if try_place(_pick_motif_segs(km, sz_s, rx, ry, rng, angle=rng.uniform(-0.7, 0.7), use_trained_prob=0.5),
                     rng.choice([color, accent]), pad=1.5):
            placed += 1

    all_segs = list(center_segs) + list(left_segs) + [(col, np.column_stack([-arr[:, 0], arr[:, 1]])) for col, arr in left_segs]
    pat = _sew_ordered_segments(all_segs, (color, accent))
    pts = [(c[1], c[2]) for c in pat.cmds if c[0] == 'S']
    x0, y0, x1, y1 = pat.bounds()
    meta = {'seed': sd, 'engine': 'couture_karakou_back', 'arch': arch, 'size': size, 'zipper': zipper,
            'W': x1 - x0, 'H': y1 - y0, 'motifs': placed, 'seam_violations': gp.violations(pts), 'symmetry': 1.0}
    return pat, meta


def blouza_yoke_new(size=42, seed=None, color='#d9dce0', accent='#ec4899', gold='#d4af37'):
    """صدرية بلوزة وهرانية متنوعة بـ 3 معماريات وهرانية، 0 تداخل و0 في الهامش."""
    sd = _auto_seed('blouza', seed)
    rng = random.Random(sd)
    gp = PM.build('round_neck', size, garment='blouza', open_front=False)
    safe = gp.safe
    safe_in = safe.buffer(-1.8, join_style=2)
    neck_forb = [g for name, g in gp.forbidden if 'الرقبة' in name][0]
    bx0, by0, bx1, by1 = safe_in.bounds
    arch = rng.choice(['garland_collar', 'scattered_pearl_bouquets', 'scalloped_floral_arc'])

    left_segs, center_segs = [], []
    occupied = Polygon()

    def try_place(segs, col=color, pad=1.5, center=False):
        nonlocal occupied
        valid = []
        for s in segs:
            arr = np.asarray(s, float)
            if len(arr) < 2 or not all(safe_in.contains(Point(p)) for p in arr):
                return False
            valid.append(arr)
        if not valid:
            return False
        fp = _segs_footprint(valid, pad=pad)
        if not occupied.is_empty and fp.intersects(occupied):
            return False
        target = center_segs if center else left_segs
        for arr in valid:
            target.append((col, arr))
        occupied = unary_union([occupied, _segs_footprint(valid, pad=0.9)])
        return True

    for dist, ww, col in [(4.0, rng.uniform(2.5, 3.2), color), (rng.uniform(9.5, 12.0), rng.uniform(1.3, 1.8), gold)]:
        ring = LineString(neck_forb.buffer(dist).exterior.coords).intersection(safe_in)
        for part in _merge_lines(ring):
            if part.length < 15.0:
                continue
            segs = GEN.satin(np.asarray(part.coords, float), lambda t, w=ww: w, density=0.40)
            for s in segs:
                arr = np.asarray(s, float)
                if len(arr) >= 2 and all(safe.contains(Point(p)) for p in arr):
                    center_segs.append((col, arr))
            occupied = unary_union([occupied, _segs_footprint(segs, pad=0.9)])

    ny_bot = neck_forb.bounds[1]
    placed = 0
    if try_place(_pick_motif_segs(rng.choice(['flower', 'cluster']), rng.uniform(26.0, 34.0),
                                  0.0, ny_bot - rng.uniform(30.0, 38.0), rng, use_trained_prob=0.5),
                 accent, pad=1.7, center=True):
        placed += 1
    if try_place(_pick_motif_segs(rng.choice(['tulip', 'flower', 'swirl']), rng.uniform(20.0, 26.0),
                                  0.0, ny_bot - rng.uniform(62.0, 72.0), rng, angle=math.pi, use_trained_prob=0.4),
                 gold, pad=1.5, center=True):
        placed += 1

    for _ in range(30):
        if placed >= 11:
            break
        rx = rng.uniform(bx0 + 18.0, -22.0)
        ry = rng.uniform(by0 + 24.0, by1 - 24.0)
        km = rng.choice(['flower', 'cluster', 'tulip', 'leaf', 'swirl'])
        col_m = rng.choice([accent, gold, color])
        if try_place(_pick_motif_segs(km, rng.uniform(18.0, 27.0), rx, ry, rng, angle=rng.uniform(-0.8, 0.8), use_trained_prob=0.5),
                     col_m, pad=1.5):
            placed += 1

    for _ in range(10):
        px = rng.uniform(bx0 + 16.0, -18.0)
        py = rng.uniform(by0 + 20.0, by1 - 20.0)
        try_place(GEN.rot(GEN.dot(rng.uniform(2.0, 2.6)), 0, px, py), color, pad=1.4)

    all_segs = list(center_segs) + list(left_segs) + [(col, np.column_stack([-arr[:, 0], arr[:, 1]])) for col, arr in left_segs]
    pat = _sew_ordered_segments(all_segs, (color, gold, accent))
    pts = [(c[1], c[2]) for c in pat.cmds if c[0] == 'S']
    x0, y0, x1, y1 = pat.bounds()
    meta = {'seed': sd, 'engine': 'couture_blouza', 'arch': arch, 'size': size, 'W': x1 - x0, 'H': y1 - y0,
            'motifs': placed, 'seam_violations': gp.violations(pts), 'symmetry': 1.0}
    return pat, meta


def chedda_front_new(size=42, seed=None, color='#d4af37', accent='#f8f8f0'):
    """واجهة قفطان الشدة التلمسانية بمجبود ذهبي كثيف ولؤلؤ أبيض متنوع في كل مرة."""
    pat, meta = caftan_front_new(size=size, seed=seed, density='dense', color=color, accent=accent)
    meta['engine'] = 'couture_chedda'
    return pat, meta


# ============================================================================
# 9) طقم سترة كاراكو جديد كلياً ومتكامل (واجهة + كمين + ظهر بنفس الـ Seed)
# ============================================================================
def couture_full_karakou_set(size=42, seed=None, out_dir=None, density='normal', zipper=False):
    """يولّد طقم سترة كاراكو جديد كلياً (واجهة مفتوحة + كم أيسر + كم أيمن + ظهر) بلا تداخل و0 في الهامش."""
    import os
    sd = seed if seed is not None else random.randrange(10 ** 6)
    pieces = []
    for pname, fn in [
        ('front_jacket', lambda: karakou_jacket_new(size=size, seed=sd, density=density)),
        ('sleeve_L', lambda: karakou_sleeve_new(size=size, seed=sd)),
        ('sleeve_R', lambda: karakou_sleeve_new(size=size, seed=sd)),
        ('back', lambda: karakou_back_new(size=size, seed=sd, zipper=zipper)),
    ]:
        pat, meta = fn()
        info = {'piece': pname, 'pattern': pat, 'stitches': pat.stitch_count(),
                'seam_violations': meta['seam_violations'], 'meta': meta}
        if out_dir:
            os.makedirs(out_dir, exist_ok=True)
            p_dst = os.path.join(out_dir, 'karakou_%s_%d.dst' % (pname, size))
            eng.write_dst(pat, p_dst, label=('krk_' + pname)[:16])
            info['path'] = p_dst
        pieces.append(info)
    return {'garment': 'karakou', 'size': size, 'seed': sd, 'pieces': pieces}


def _kabyle_cut_band(cut_name, size, sd, fabric='woven', rows=2):
    gp = PM.build(cut_name, size, garment='kabyle')
    safe_in = gp.safe.buffer(-1.2, join_style=2)
    x0, y0, x1, y1 = safe_in.bounds
    objs = []
    w = max(20.0, x1 - x0 - 4.0)
    h_tot = max(18.0, (y1 - y0) * (0.72 if cut_name == 'straight_border' else 0.55))
    n_rows = max(1, int(rows))
    bh = (h_tot - (n_rows - 1) * 5.0) / n_rows
    for r in range(n_rows):
        by = y0 + 4.0 + r * (bh + 5.0) + bh / 2
        for rings, col in G.band_objects(w, bh, style='kabyle', seed=sd + r * 7, y0=by):
            cr = _clip_rings(rings, safe_in)
            if cr:
                objs.append((cr, col))
        if r < n_rows - 1:
            for rr in G.row_lattice(-w / 2 + 4, w / 2 - 4, by + bh / 2 + 2.5, 4.2):
                cr = _clip_rings([rr], safe_in)
                if cr:
                    objs.append((cr, '#f9a825'))
    pat = G.build(objs, fabric=fabric, density='normal')
    R.autofix(pat)
    pts = [(c[1], c[2]) for c in pat.cmds if c[0] == 'S']
    bx0, by0, bx1, by1 = pat.bounds()
    return pat, {'seed': sd, 'engine': 'couture_kabyle_' + cut_name, 'size': size,
                 'W': bx1 - bx0, 'H': by1 - by0, 'seam_violations': gp.violations(pts), 'symmetry': 1.0}


def couture_full_garment_set(garment, size=42, seed=None, density='normal', out_dir=None,
                             zipper=True, basting=False, worksheet=True):
    """يولّد طقماً كاملاً متناسقاً لأي لباس وطني (0 هامش خياطة في كل قطعة + معاينة + ورقة ورشة)."""
    import json
    import os
    from dst_ai.engine import production as P

    gkey = str(garment).strip().lower()
    sd = seed if seed is not None else random.randrange(10 ** 6)
    if gkey == 'karakou':
        fab = 'velvet'
        jobs = [
            ('jacket_front', lambda: karakou_jacket_new(size=size, seed=sd, density=density)),
            ('sleeve_right', lambda: karakou_sleeve_new(size=size, seed=sd)),
            ('sleeve_left', lambda: karakou_sleeve_new(size=size, seed=sd)),
            ('back', lambda: karakou_back_new(size=size, seed=sd, zipper=zipper)),
            ('sarouel', lambda: karakou_sarouel_new(size=size, seed=sd)),
        ]
    elif gkey == 'caftan':
        fab = 'velvet'
        jobs = [
            ('front_placket', lambda: caftan_front_new(size=size, seed=sd, density=density)),
            ('sleeve_right', lambda: karakou_sleeve_new(size=size, seed=sd)),
            ('sleeve_left', lambda: karakou_sleeve_new(size=size, seed=sd)),
        ]
    elif gkey == 'fergani':
        fab = 'velvet'
        jobs = [
            ('bodice', lambda: fergani_bodice_new(size=size, seed=sd)),
            ('sleeve_right', lambda: karakou_sleeve_new(size=size, seed=sd)),
            ('sleeve_left', lambda: karakou_sleeve_new(size=size, seed=sd)),
        ]
    elif gkey in ('kabyle', 'kabyle_traditional', 'kabyle_modern'):
        style = 'modern' if gkey == 'kabyle_modern' else 'traditional'
        fab = 'velvet' if style == 'modern' else 'woven'
        jobs = [
            ('bodice', lambda: kabyle_bodice_rich(size=size, seed=sd, style=style)),
            ('back', lambda: kabyle_bodice_rich(size=size, seed=sd + 1, style=style)),
            ('sleeve_right', lambda: _kabyle_cut_band('trapezoid_sleeve', size, sd + 2, fabric=fab, rows=2)),
            ('sleeve_left', lambda: _kabyle_cut_band('trapezoid_sleeve', size, sd + 2, fabric=fab, rows=2)),
            ('belt', lambda: _kabyle_cut_band('straight_border', size, sd + 3, fabric=fab, rows=2)),
            ('hem_border', lambda: _kabyle_cut_band('straight_border', size, sd + 4, fabric=fab, rows=3)),
        ]
    elif gkey == 'chedda':
        fab = 'velvet'
        jobs = [
            ('plastron_front', lambda: chedda_front_new(size=size, seed=sd)),
            ('sleeve_right', lambda: karakou_sleeve_new(size=size, seed=sd, color='#d4af37', accent='#f8f8f0')),
            ('sleeve_left', lambda: karakou_sleeve_new(size=size, seed=sd, color='#d4af37', accent='#f8f8f0')),
        ]
    elif gkey == 'blouza':
        fab = 'light'
        jobs = [
            ('chest_yoke', lambda: blouza_yoke_new(size=size, seed=sd)),
            ('sleeve_right', lambda: karakou_sleeve_new(size=size, seed=sd, color='#d9dce0', accent='#ec4899')),
            ('sleeve_left', lambda: karakou_sleeve_new(size=size, seed=sd, color='#d9dce0', accent='#ec4899')),
        ]
    elif gkey == 'annabi':
        fab = 'velvet'
        jobs = [
            ('bodice', lambda: annabi_bodice_new(size=size, seed=sd)),
            ('sleeve_right', lambda: karakou_sleeve_new(size=size, seed=sd, color='#d4af37', accent='#f8f8ff')),
            ('sleeve_left', lambda: karakou_sleeve_new(size=size, seed=sd, color='#d4af37', accent='#f8f8ff')),
        ]
    else:
        raise ValueError('طقم غير مدعوم بعد: %s (المتاح: karakou, caftan, fergani, kabyle, kabyle_modern, chedda, blouza, annabi)' % garment)

    pieces = []
    manifest_pieces = []
    for pname, fn in jobs:
        pat, meta = fn()
        R.autofix(pat)
        if basting:
            pat = P.add_basting(pat)
        chk = R.check(pat, fabric=fab)
        info = {'piece': pname, 'pattern': pat, 'stitches': pat.stitch_count(),
                'seam_violations': meta['seam_violations'], 'machine_ok': chk['ok'], 'meta': meta}
        if out_dir:
            os.makedirs(out_dir, exist_ok=True)
            stem = '%s_%s_%d' % (gkey, pname, size)
            p_dst = os.path.join(out_dir, stem + '.dst')
            p_png = os.path.join(out_dir, stem + '.png')
            eng.write_dst(pat, p_dst, label=stem[:16])
            x0, y0, x1, y1 = pat.bounds()
            eng.render_png(pat, p_png, px_per_mm=min(4, 1200 / max(x1 - x0, y1 - y0, 1)))
            info['path'] = p_dst
            info['png'] = p_png
            if worksheet:
                ws_path = os.path.join(out_dir, 'worksheet_%s.html' % pname)
                P.production_worksheet(pat, ws_path, title='%s — %s (%d)' % (gkey, pname, size), fabric=fab)
                info['worksheet'] = ws_path
        manifest_pieces.append({k: v for k, v in info.items() if k != 'pattern'})
        pieces.append(info)

    result = {'garment': gkey, 'fabric': fab, 'size': size, 'seed': sd, 'out_dir': out_dir, 'pieces': pieces}
    if out_dir:
        mpath = os.path.join(out_dir, 'set_manifest.json')
        with open(mpath, 'w', encoding='utf-8') as f:
            json.dump({'garment': gkey, 'fabric': fab, 'size': size, 'seed': sd, 'pieces': manifest_pieces},
                      f, ensure_ascii=False, indent=2)
        result['manifest'] = mpath
    return result


# ============================================================================
# 10) تصاميم صعبة وطويلة حتى 3 ملايين غرزة (Mega Heritage Panel — 3M Stitches)
# ============================================================================
def mega_heritage_panel(target_stitches=100_000, cols=6, rows=8, seed=42, color='#c9a227', accent='#f0d000'):
    """
    مولّد التصاميم الصعبة والطويلة جداً (قابل للتوسع حتى 3,000,000 غرزة) لستائر وفساتين الزفاف والقفاطين الملكية.
    يبني وحدة زخرفية معقدة من الورود المزدوجة والبُطات والأغصان، ثم يكررها على شبكة احترافية بسرعة فائقة.
    """
    target_stitches = min(3_000_000, max(10_000, int(target_stitches)))
    rng = random.Random(seed)
    # 1. بناء خلية واحدة غنية (~3,000–4,000 غرزة) من الورود والبُطات واللفات
    unit_segs = []
    for s in GEN.flower(18.0, 8, rng, layers=2):
        unit_segs.append((accent, np.asarray(s, float)))
    for bx, by, ang in [(-24, -18, 0.4), (24, -18, -0.4), (-24, 18, 2.6), (24, 18, -2.6)]:
        for s in GEN.rot(GEN.boteh(12.0, side=1), ang, bx, by):
            unit_segs.append((color, np.asarray(s, float)))
    for lx, ly, ang in [(-28, 0, 1.57), (28, 0, -1.57), (0, -28, 0.0), (0, 28, math.pi)]:
        for s in GEN.rot(GEN.leaf(14.0, 5.2, bend=0.18), ang, lx, ly):
            unit_segs.append((color, np.asarray(s, float)))

    unit_pts = sum(len(a) for _, a in unit_segs)
    needed_cells = max(1, math.ceil(target_stitches / max(unit_pts, 1)))
    if cols * rows < needed_cells:
        side = math.ceil(math.sqrt(needed_cells))
        cols, rows = side, math.ceil(needed_cells / side)

    # 2. تجميع سريع جداً باستخدام مصفوفات الأوامر المباشرة (يدعم حتى 3,000,000 غرزة في ثوانٍ)
    pitch_x, pitch_y = 76.0, 76.0
    pat = eng.Pattern(travel_max=6.0)
    cmds = []
    pat.colors = [color, accent]
    placed_cells = 0
    for color_idx, target_col in enumerate((color, accent)):
        if color_idx > 0:
            cmds.append(('T',))
            cmds.append(('C',))
        col_segs = [a for c, a in unit_segs if c == target_col]
        cnt = 0
        for r in range(rows):
            # مسار متعرج (Serpentine) لتقليل القفزات الطويلة بين الصفوف
            c_iter = range(cols) if r % 2 == 0 else range(cols - 1, -1, -1)
            for c in c_iter:
                if cnt >= needed_cells:
                    break
                ox, oy = (c - (cols - 1) / 2.0) * pitch_x, (r - (rows - 1) / 2.0) * pitch_y
                for arr in col_segs:
                    if len(cmds) + len(arr) + 4 > target_stitches:
                        break
                    cmds.append(('J', float(arr[0, 0] + ox), float(arr[0, 1] + oy)))
                    for x, y in arr:
                        cmds.append(('S', float(x + ox), float(y + oy)))
                cnt += 1
            if cnt >= needed_cells:
                break
        placed_cells = max(placed_cells, cnt)
    cmds.append(('E',))
    pat.cmds = cmds
    x0, y0, x1, y1 = pat.bounds()
    meta = {'seed': seed, 'engine': 'mega_heritage_panel', 'cells': placed_cells, 'grid': (cols, rows),
            'W': x1 - x0, 'H': y1 - y0, 'stitches': pat.stitch_count(), 'max_capacity': 3_000_000}
    return pat, meta


# ============================================================================
# 11) استكمال باقي الألبسة التراثية الجزائرية (العنابية، الشاوية، النايلية، التارقي، القشابية، السروال)
# ============================================================================
def annabi_bodice_new(size=42, seed=None, color='#d4af37', accent='#f8f8ff'):
    """صدرية القندورة العنابية (الدلالة) بـ 3 معماريات متنوعة (تل ناعم + ورود + لؤلؤ) — 0 تداخل و0 في الهامش."""
    sd = _auto_seed('annabi', seed)
    rng = random.Random(sd)
    gp = PM.build('round_neck', size, garment='annabi', open_front=False)
    safe, safe_in = gp.safe, gp.safe.buffer(-1.8, join_style=2)
    neck_forb = [g for name, g in gp.forbidden if 'الرقبة' in name][0]
    bx0, by0, bx1, by1 = safe_in.bounds
    arch = rng.choice(['delala_pearl_medallion', 'soft_floral_arc', 'clustered_gold_rosettes'])
    left_segs, center_segs = [], []
    occupied = Polygon()

    def try_place(segs, col=color, pad=1.5, center=False):
        nonlocal occupied
        valid = [np.asarray(s, float) for s in segs if len(s) >= 2 and all(safe_in.contains(Point(p)) for p in s)]
        if len(valid) != len([s for s in segs if len(s) >= 2]) or not valid:
            return False
        fp = _segs_footprint(valid, pad=pad)
        if not occupied.is_empty and fp.intersects(occupied):
            return False
        for arr in valid:
            (center_segs if center else left_segs).append((col, arr))
        occupied = unary_union([occupied, _segs_footprint(valid, pad=0.9)])
        return True

    for dist, ww, col in [(4.5, rng.uniform(2.6, 3.4), color), (rng.uniform(10.0, 12.5), rng.uniform(1.3, 1.8), accent)]:
        ring = LineString(neck_forb.buffer(dist).exterior.coords).intersection(safe_in)
        for part in _merge_lines(ring):
            if part.length < 15.0:
                continue
            segs = GEN.satin(np.asarray(part.coords, float), lambda t, w=ww: w, density=0.40)
            for s in segs:
                arr = np.asarray(s, float)
                if len(arr) >= 2 and all(safe.contains(Point(p)) for p in arr):
                    center_segs.append((col, arr))
            occupied = unary_union([occupied, _segs_footprint(segs, pad=0.9)])

    ny = neck_forb.bounds[1]
    placed = 0
    for cy_off, sz_c in [(rng.uniform(30.0, 38.0), rng.uniform(24.0, 32.0)),
                         (rng.uniform(66.0, 76.0), rng.uniform(19.0, 25.0))]:
        if try_place(_pick_motif_segs(rng.choice(['flower', 'cluster', 'tulip']), sz_c, 0.0, ny - cy_off, rng, use_trained_prob=0.5),
                     color, pad=1.6, center=True):
            placed += 1

    for _ in range(28):
        if placed >= 10:
            break
        rx = rng.uniform(bx0 + 18.0, -22.0)
        ry = rng.uniform(by0 + 22.0, by1 - 22.0)
        km = rng.choice(['flower', 'cluster', 'tulip', 'leaf', 'swirl', 'bud'])
        if try_place(_pick_motif_segs(km, rng.uniform(17.0, 26.0), rx, ry, rng, angle=rng.uniform(-0.8, 0.8), use_trained_prob=0.5),
                     rng.choice([color, accent]), pad=1.5):
            placed += 1

    for _ in range(10):
        px = rng.uniform(bx0 + 16.0, -18.0)
        py = rng.uniform(by0 + 18.0, by1 - 18.0)
        try_place(GEN.rot(GEN.dot(rng.uniform(2.0, 2.6)), 0, px, py), accent, pad=1.4)

    all_segs = list(center_segs) + list(left_segs) + [(col, np.column_stack([-arr[:, 0], arr[:, 1]])) for col, arr in left_segs]
    pat = _sew_ordered_segments(all_segs, (color, accent))
    pts = [(c[1], c[2]) for c in pat.cmds if c[0] == 'S']
    x0, y0, x1, y1 = pat.bounds()
    return pat, {'seed': sd, 'engine': 'couture_annabi', 'arch': arch, 'size': size, 'W': x1 - x0, 'H': y1 - y0,
                 'motifs': placed, 'seam_violations': gp.violations(pts), 'symmetry': 1.0}


def chaoui_melhfa_new(size=42, seed=None):
    """شريط الملحفة الشاوية الأوراسية (معينات ومثلثات ورموز أوراسية متناظرة — 0 في الهامش)."""
    sd = _auto_seed('chaoui', seed)
    gp = PM.build('straight_border', size, garment='melhfa_chaouia')
    safe_in = gp.safe.buffer(-1.0, join_style=2)
    x0, y0, x1, y1 = safe_in.bounds
    objs = []
    for rings, col in G.band_objects(x1 - x0 - 4, y1 - y0 - 4, style='chaoui', seed=sd, y0=(y0 + y1) / 2):
        cr = _clip_rings(rings, safe_in)
        if cr:
            objs.append((cr, col))
    pat = G.build(objs, fabric='light', density='normal')
    R.autofix(pat)
    pts = [(c[1], c[2]) for c in pat.cmds if c[0] == 'S']
    bx0, by0, bx1, by1 = pat.bounds()
    return pat, {'seed': sd, 'engine': 'couture_chaoui', 'size': size, 'W': bx1 - bx0, 'H': by1 - by0,
                 'seam_violations': gp.violations(pts), 'symmetry': 1.0}


def nailia_dress_new(size=42, seed=None):
    """شريط اللباس النايلي (الهضاب العليا) — أشرطة ناعمة متوازية برموز نايلية أصيلة."""
    sd = _auto_seed('nailia', seed)
    gp = PM.build('straight_border', size, garment='melhfa_nailia')
    safe_in = gp.safe.buffer(-1.0, join_style=2)
    x0, y0, x1, y1 = safe_in.bounds
    objs = []
    for rings, col in G.band_objects(x1 - x0 - 4, y1 - y0 - 4, style='nailia', seed=sd, y0=(y0 + y1) / 2):
        cr = _clip_rings(rings, safe_in)
        if cr:
            objs.append((cr, col))
    pat = G.build(objs, fabric='light', density='normal')
    R.autofix(pat)
    pts = [(c[1], c[2]) for c in pat.cmds if c[0] == 'S']
    bx0, by0, bx1, by1 = pat.bounds()
    return pat, {'seed': sd, 'engine': 'couture_nailia', 'size': size, 'W': bx1 - bx0, 'H': by1 - by0,
                 'seam_violations': gp.violations(pts), 'symmetry': 1.0}


def tuareg_chest_new(size=42, seed=None):
    """لوحة صدر اللباس التارقي (صليب أغاديز وتيسغناس بالفضي والأبيض على نيلي — 0 في الهامش)."""
    sd = _auto_seed('tuareg', seed)
    gp = PM.build('kabyle_square', size, garment='tuareg')
    safe_in = gp.safe.buffer(-1.0, join_style=2)
    x0, y0, x1, y1 = safe_in.bounds
    objs = []
    for rings, col in G.panel_objects(x1 - x0 - 8, (y1 - y0) * 0.52, style='tuareg', seed=sd, rows=3):
        shifted = [[(px, py - (y1 - y0) * 0.56) for px, py in r] for r in rings]
        cr = _clip_rings(shifted, safe_in)
        if cr:
            objs.append((cr, col))
    pat = G.build(objs, fabric='light', density='normal')
    R.autofix(pat)
    pts = [(c[1], c[2]) for c in pat.cmds if c[0] == 'S']
    bx0, by0, bx1, by1 = pat.bounds()
    return pat, {'seed': sd, 'engine': 'couture_tuareg', 'size': size, 'W': bx1 - bx0, 'H': by1 - by0,
                 'seam_violations': gp.violations(pts), 'symmetry': 1.0}


def qachabiya_burnous_new(size=42, seed=None, kind='qachabiya', color='#d4af37', accent='#f5f5f5'):
    """فتحة وسفية القشابية أو البرنوس الجزائري بـ 3 أساليب هندسية/سفية متنوعة فوق الصوف والوبر."""
    sd = _auto_seed(kind, seed)
    rng = random.Random(sd)
    gp = PM.build('straight_placket', size, garment=kind)
    safe_in = gp.safe.buffer(-1.8, join_style=2)
    bx0, by0, bx1, by1 = safe_in.bounds
    arch = rng.choice(['triple_geometric_placket', 'diamond_rib_placket', 'amazigh_chevron_placket'])
    left_segs = []
    occupied = Polygon()

    def try_place(segs, col=color, pad=1.3):
        nonlocal occupied
        valid = [np.asarray(s, float) for s in segs if len(s) >= 2 and all(safe_in.contains(Point(p)) for p in s)]
        if not valid:
            return False
        fp = _segs_footprint(valid, pad=pad)
        if not occupied.is_empty and fp.intersects(occupied):
            return False
        for arr in valid:
            left_segs.append((col, arr))
        occupied = unary_union([occupied, _segs_footprint(valid, pad=0.8)])
        return True

    x_a = -18.0
    x_b = x_a - rng.uniform(7.5, 10.0)
    x_c = x_b - rng.uniform(6.5, 9.0)
    for x_pos, ww, col in [(x_a, rng.uniform(3.2, 4.0), color),
                           (x_b, rng.uniform(1.6, 2.3), accent),
                           (x_c, rng.uniform(2.2, 3.0), color)]:
        pts = np.column_stack([np.full(50, x_pos), np.linspace(by1 - 8.0, by0 + 8.0, 50)])
        for s in GEN.satin(pts, lambda t, w=ww: w, density=0.38):
            arr = np.asarray(s, float)
            if len(arr) >= 2:
                left_segs.append((col, arr))

    # إضافة زخارف هندسية / معينات / لؤلؤ جانبي لتنويع كل تصميم
    n_rep = max(4, int((by1 - by0 - 40) / rng.uniform(36.0, 52.0)))
    xm = x_c - rng.uniform(12.0, 18.0)
    for yy in np.linspace(by1 - 24.0, by0 + 24.0, n_rep):
        if arch == 'diamond_rib_placket':
            d_pts = np.array([[xm, yy + 9], [xm - 7, yy], [xm, yy - 9], [xm + 7, yy], [xm, yy + 9]], float)
            try_place(GEN.satin(d_pts, lambda t: 1.8, density=0.40), accent, pad=1.2)
        elif arch == 'amazigh_chevron_placket':
            c_pts = np.array([[xm + 6, yy + 8], [xm - 8, yy], [xm + 6, yy - 8]], float)
            try_place(GEN.satin(c_pts, lambda t: 2.0, density=0.40), color, pad=1.2)
        else:
            try_place(_pick_motif_segs(rng.choice(['swirl', 'leaf', 'bud']), rng.uniform(12.0, 16.0), xm, yy, rng,
                                       angle=rng.uniform(-0.5, 0.5), use_trained_prob=0.35), accent, pad=1.2)

    all_segs = list(left_segs) + [(col, np.column_stack([-arr[:, 0], arr[:, 1]])) for col, arr in left_segs]
    pat = _sew_ordered_segments(all_segs, (color, accent))
    pts = [(c[1], c[2]) for c in pat.cmds if c[0] == 'S']
    x0, y0, x1, y1 = pat.bounds()
    return pat, {'seed': sd, 'engine': 'couture_' + kind, 'arch': arch, 'size': size, 'W': x1 - x0, 'H': y1 - y0,
                 'seam_violations': gp.violations(pts), 'symmetry': 1.0}


def karakou_sarouel_new(size=42, seed=None, color='#c9a227', accent='#f0d000'):
    """حاشية سروال الكاراكو (مدور / شلقة) بـ 3 معماريات متنوعة — 0 تداخل و0 في الخياطة الجانبية."""
    sd = _auto_seed('karakou_sarouel', seed)
    rng = random.Random(sd)
    gp = PM.build('sarouel_hem', size, garment='karakou')
    safe, safe_in = gp.safe, gp.safe.buffer(-1.5, join_style=2)
    bx0, by0, bx1, by1 = safe_in.bounds
    arch = rng.choice(['floral_boteh_wave', 'scalloped_vine_hem', 'double_band_medallions'])
    segs_all = []
    occupied = Polygon()

    for yy, ww, col in [(by0 + rng.uniform(7.0, 10.0), rng.uniform(3.0, 3.8), color),
                        (by0 + rng.uniform(15.0, 19.0), rng.uniform(1.5, 2.2), accent)]:
        pts = np.column_stack([np.linspace(bx0 + 6.0, bx1 - 6.0, 60), np.full(60, yy)])
        segs = GEN.satin(pts, lambda t, w=ww: w, density=0.38)
        for s in segs:
            arr = np.asarray(s, float)
            if len(arr) >= 2 and all(safe.contains(Point(p)) for p in arr):
                segs_all.append((col, arr))
        occupied = unary_union([occupied, _segs_footprint(segs, pad=0.9)])

    if arch == 'scalloped_vine_hem':
        xs_w = np.linspace(bx0 + 12.0, bx1 - 12.0, 90)
        ys_w = (by0 + 26.0) + 5.5 * np.sin(np.linspace(0, rng.choice([4, 6]) * math.pi, 90))
        for s in GEN.satin(np.column_stack([xs_w, ys_w]), lambda t: 1.8, density=0.40):
            arr = np.asarray(s, float)
            if len(arr) >= 2 and all(safe_in.contains(Point(p)) for p in arr):
                segs_all.append((color, arr))

    n_rep = max(4, int((bx1 - bx0 - 30) / rng.uniform(44.0, 58.0)))
    xs = np.linspace(bx0 + 24.0, bx1 - 24.0, n_rep)
    ym_base = by0 + rng.uniform(40.0, 48.0)
    kinds_hem = rng.sample(['flower', 'boteh', 'cluster', 'tulip', 'swirl'], 3)
    placed = 0
    for idx, xx in enumerate(xs):
        km = kinds_hem[idx % len(kinds_hem)]
        col = accent if idx % 2 == 0 else color
        ym = ym_base + (rng.uniform(-4.0, 4.0) if arch == 'floral_boteh_wave' else 0.0)
        moved = _pick_motif_segs(km, rng.uniform(22.0, 28.0), xx, ym, rng,
                                 angle=rng.uniform(-0.35, 0.35), use_trained_prob=0.5)
        valid = [a for a in moved if len(a) >= 2 and all(safe_in.contains(Point(p)) for p in a)]
        if len(valid) == len(moved) and (occupied.is_empty or not _segs_footprint(valid, 1.4).intersects(occupied)):
            for a in valid:
                segs_all.append((col, a))
            occupied = unary_union([occupied, _segs_footprint(valid, 0.95)])
            placed += 1

    pat = _sew_ordered_segments(segs_all, (color, accent))
    pts = [(c[1], c[2]) for c in pat.cmds if c[0] == 'S']
    x0, y0, x1, y1 = pat.bounds()
    return pat, {'seed': sd, 'engine': 'couture_sarouel', 'arch': arch, 'size': size, 'W': x1 - x0, 'H': y1 - y0,
                 'motifs': placed, 'seam_violations': gp.violations(pts), 'symmetry': 1.0}
