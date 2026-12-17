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
def _auto_seed(kind, seed):
    if seed is not None:
        return seed
    try:
        from dst_ai.ai import self_improve as SI
        learned = SI.best_seed(kind)
        if learned is not None:
            return learned
    except Exception:
        pass
    return random.randrange(10 ** 6)


def karakou_jacket_new(size=42, seed=None, density='normal', color='#c9a227', accent='#f0d000'):
    """يعيد (Pattern, meta). density: 'normal' (~14k غرزة) أو 'dense' (~26k غرزة)."""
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

    def S(x, y):
        return (x * sx_scale, y * sy_scale)

    def try_place(segs, col=color, pad=1.6):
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
        occupied = unary_union([occupied, _segs_footprint(valid, pad=1.0)])
        return True

    def add_solid_border(pts, width=3.2, col=color):
        nonlocal occupied
        segs = GEN.satin(np.asarray(pts, float), lambda t: width, density=satin_step)
        added = []
        for s in segs:
            arr = np.asarray(s, float)
            if len(arr) >= 2 and all(safe.contains(Point(p)) for p in arr):
                left_segs.append((col, arr))
                added.append(arr)
        if added:
            occupied = unary_union([occupied, _segs_footprint(added, pad=0.9)])

    def add_vine(p0, p1, p2, w0=2.4, w1=1.3, col=color):
        nonlocal occupied
        pts = GEN.bezier(np.array(p0, float), np.array(p1, float), np.array(p2, float), n=70)
        line = LineString(pts).intersection(safe_in)
        if not occupied.is_empty:
            line = line.difference(occupied.buffer(1.2))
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
            occupied = unary_union([occupied, _segs_footprint(added, pad=0.8)])

    # 1. الإطار المتصل 100% (رقبة V ← الفتحة الأمامية ← الحاشية السفلية)
    y_bot = by0 + 15.0
    y_v = max(by0 + 95.0, -204.0 * sy_scale)
    x_open = -24.0
    x_top = max(bx0 + 60.0, -106.0 * sx_scale)
    x_hem_end = max(bx0 + 35.0, -136.0 * sx_scale)

    add_solid_border([(x_top, by1 - 8.0), (x_open, y_v), (x_open, y_bot), (x_hem_end, y_bot)], width=3.4, col=color)
    add_solid_border([(x_top - 10.0, by1 - 8.0), (x_open - 9.0, y_v - 4.0), (x_open - 9.0, y_bot + 9.0),
                      (x_hem_end + 4.0, y_bot + 9.0)], width=1.6, col=accent)

    # 2. الورود العاصمية المزدوجة (تتغير بتلاتها وتدويرها قليلاً حسب seed)
    placed_motifs = 0
    rose_specs = [(-124, -52, 13.0, 6), (-102, -130, 15.5, 7), (-78, -198, 16.5, 7),
                  (-88, -258, 15.5, 6), (-56, -236, 11.5, 6)]
    if density == 'dense':
        rose_specs += [(-132, -148, 11.5, 6), (-110, -86, 11.0, 6)]
    for rx, ry, rad, npet in rose_specs:
        px, py = S(rx, ry)
        if try_place(GEN.rot(GEN.flower(rad, npet, rng, layers=2), rng.uniform(-0.2, 0.2), px, py), accent, pad=1.9):
            placed_motifs += 1

    # 3. البُطات العاصمية (Paisley / Boteh)
    for bx, by, rad, ang, side in [(-138, -104, 13.5, 0.5, 1), (-118, -172, 14.5, 0.3, -1),
                                   (-118, -230, 14.0, 0.7, 1), (-144, -28, 10.5, 0.9, 1)]:
        px, py = S(bx, by)
        if try_place(GEN.rot(GEN.boteh(rad, side=side), ang, px, py), color, pad=1.7):
            placed_motifs += 1

    # 4. التوليب واللفّات والبراعم
    for segs, ax, ay, ang, col in [
        (GEN.tulip(11.0, rng), -150, -64, 0.6, accent), (GEN.tulip(11.5, rng), -60, -158, -0.5, accent),
        (GEN.tulip(11.5, rng), -122, -268, 0.4, accent), (GEN.spiral(9.5, 1.4, 1.7, 0.7, 1), -108, -86, 0.2, color),
        (GEN.spiral(9.5, 1.4, 1.7, 0.7, -1), -56, -268, 0.0, color), (GEN.spiral(9.0, 1.4, 1.7, 0.7, 1), -104, -204, 0.4, color),
        (GEN.bud(8.5, rng), -86, -92, 0.9, accent), (GEN.bud(9.0, rng), -48, -184, 0.3, accent),
        (GEN.bud(8.5, rng), -74, -228, -0.6, accent),
    ]:
        px, py = S(ax, ay)
        if try_place(GEN.rot(segs, ang, px, py), col, pad=1.5):
            placed_motifs += 1

    # 5. الأوراق المنحنية في الفراغات النظيفة
    for (lx, ly, ang, L, W) in [
        (-94, -70, 2.3, 15, 5.2), (-136, -42, 1.2, 14, 5.0), (-80, -114, 2.6, 16, 5.4), (-124, -124, 0.8, 15, 5.2),
        (-62, -138, 2.5, 15, 5.2), (-100, -154, 0.7, 15, 5.2), (-52, -210, 2.4, 15, 5.2), (-98, -186, 0.6, 15, 5.2),
        (-64, -246, 2.3, 14, 5.0), (-102, -244, 0.7, 15, 5.2),
    ]:
        px, py = S(lx, ly)
        if try_place(GEN.rot(GEN.leaf(L, W, bend=0.18), ang, px, py), color, pad=1.4):
            placed_motifs += 1

    # 6. الأغصان الرابطة المقصوصة عند حدود كل زخرفة
    for p0, p1, p2 in [
        (S(-80, -86), S(-118, -74), S(-150, -40)), (S(-66, -125), S(-114, -118), S(-142, -88)),
        (S(-48, -168), S(-100, -162), S(-132, -138)), (S(-38, -210), S(-95, -206), S(-128, -182)),
        (S(-38, -250), S(-88, -244), S(-124, -222)), (S(-50, -278), S(-96, -270), S(-126, -250)),
    ]:
        add_vine(p0, p1, p2, w0=2.4, w1=1.3, col=color)

    # 7. نقاط اللؤلؤ
    for (px, py) in [S(-112, -45), S(-96, -80), S(-80, -115), S(-64, -150), S(-48, -185),
                     S(-42, -220), S(-42, -250), S(-42, -276), S(-68, -278), S(-98, -278), S(-122, -278)]:
        try_place(GEN.rot(GEN.dot(2.0), 0, px, py), accent, pad=1.4)

    all_segs = list(left_segs) + [(col, np.column_stack([-arr[:, 0], arr[:, 1]])) for col, arr in left_segs]
    pat = _sew_ordered_segments(all_segs, (color, accent))
    pts = [(c[1], c[2]) for c in pat.cmds if c[0] == 'S']
    x0, y0, x1, y1 = pat.bounds()
    meta = {'seed': sd, 'engine': 'couture_karakou', 'size': size, 'W': x1 - x0, 'H': y1 - y0,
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


def kabyle_bodice_rich(size=42, seed=None, style='traditional'):
    """style='traditional' (صدر مربع قبائلي أصيل ~43k غرزة) أو 'modern' (رقبة V قبائلية عصرية ~30k غرزة)."""
    sd = seed if seed is not None else random.randrange(10 ** 6)
    objs = []

    def add_poly(poly, col, mask):
        c = poly.buffer(0).intersection(mask)
        if c.is_empty:
            return
        geoms = [c] if isinstance(c, Polygon) else [gg for gg in getattr(c, 'geoms', []) if isinstance(gg, Polygon)]
        for gg in geoms:
            if gg.area >= 2.5:
                objs.append((_poly_to_rings(gg), col))

    if style == 'modern':
        gp = PM.build('v_neck', size, garment='kabyle', open_front=False)
        safe_in = gp.safe.buffer(-1.0, join_style=2)
        neck_forb = [g for name, g in gp.forbidden if 'الرقبة' in name][0]
        GOLD, SILVER, TEAL, NAVY, CORAL = '#d4af37', '#d9dce0', '#0f766e', '#1e3a8a', '#be123c'

        add_poly(neck_forb.buffer(4.8, join_style=2).difference(neck_forb.buffer(0.8, join_style=2)), GOLD, safe_in)
        add_poly(neck_forb.buffer(8.8, join_style=2).difference(neck_forb.buffer(6.2, join_style=2)), NAVY, safe_in)
        add_poly(neck_forb.buffer(34.5, join_style=2).difference(neck_forb.buffer(31.2, join_style=2)), GOLD, safe_in)
        add_poly(neck_forb.buffer(38.8, join_style=2).difference(neck_forb.buffer(36.2, join_style=2)), TEAL, safe_in)

        v_band = neck_forb.buffer(30.5, join_style=2).difference(neck_forb.buffer(9.5, join_style=2)).intersection(safe_in)
        v_tip_y = neck_forb.bounds[1]
        nx, ny = -0.916, -0.401
        off = 31.8
        n_half = abs(neck_forb.bounds[0]) - 12.0
        v_dep = abs(v_tip_y) - 12.0
        l_arm = LineString([(-n_half + nx * off, ny * off), (nx * off, -v_dep + ny * off)]).intersection(v_band)
        if isinstance(l_arm, LineString) and l_arm.length > 20:
            for i in range(9):
                pt = l_arm.interpolate((i + 0.5) / 9 * l_arm.length)
                for sx in (-1, 1):
                    cx = -abs(pt.x) if sx < 0 else abs(pt.x)
                    sym = G.sym_double_diamond() if i % 2 == 0 else G.sym_eye()
                    col = [TEAL, NAVY, CORAL, GOLD][i // 2 % 4] if i % 2 == 0 else (SILVER if i % 3 else GOLD)
                    rad = 9.0 if i % 2 == 0 else 7.8
                    cr = _clip_rings(G.place(sym, cx, pt.y, rad, rad), v_band, require_whole=False)
                    if cr:
                        objs.append((cr, col))
        cr = _clip_rings(G.place(G.sym_double_diamond(), 0.0, v_tip_y - 19.5, 9.2, 9.2), v_band, require_whole=False)
        if cr:
            objs.append((cr, CORAL))

        outer_mask = safe_in.difference(neck_forb.buffer(39.5, join_style=2))
        for row_idx, (d_off, n_m, rad, syms) in enumerate([
            (66.0, 6, 11.5, [G.sym_cross_diamonds, G.sym_chevron]),
            (92.0, 4, 8.8, [G.sym_eye, G.sym_diamond]),
        ]):
            l_line = LineString([(-n_half + nx * d_off, ny * d_off), (nx * d_off, -v_dep + ny * d_off)]).intersection(outer_mask)
            if not isinstance(l_line, LineString) or l_line.is_empty:
                continue
            for i in range(n_m):
                pt = l_line.interpolate((i + 0.5) / n_m * l_line.length)
                if abs(pt.x) < 26.0:
                    continue
                for sx in (-1, 1):
                    cx = -abs(pt.x) if sx < 0 else abs(pt.x)
                    col = [GOLD, TEAL, NAVY, CORAL, SILVER][(i + row_idx * 2) % 5]
                    cr = _clip_rings(G.place(syms[i % len(syms)](), cx, pt.y, rad, rad), outer_mask, require_whole=True)
                    if cr:
                        objs.append((cr, col))

        for cy, rad, sym, col in [(v_tip_y - 58.0, 19.0, G.sym_double_diamond(), GOLD),
                                  (v_tip_y - 58.0, 9.0, G.sym_diamond(), CORAL),
                                  (v_tip_y - 90.0, 14.0, G.sym_cross_diamonds(), TEAL)]:
            cr = _clip_rings(G.place(sym, 0.0, cy, rad, rad), outer_mask, require_whole=True)
            if cr:
                objs.append((cr, col))
        for sx in (-1, 1):
            for dx, dy, rad, sym, col in [(34.0, -58.0, 11.5, G.sym_eye(), NAVY),
                                          (60.0, -58.0, 8.5, G.sym_double_diamond(), SILVER),
                                          (82.0, -58.0, 6.5, G.sym_diamond(), GOLD),
                                          (28.0, -88.0, 9.5, G.sym_diamond(), GOLD),
                                          (52.0, -88.0, 7.5, G.sym_eye(), CORAL)]:
                cr = _clip_rings(G.place(sym, sx * dx, v_tip_y + dy, rad, rad), outer_mask, require_whole=True)
                if cr:
                    objs.append((cr, col))
        pat = G.build(objs, fabric='velvet', density='dense')
    else:
        gp = PM.build('kabyle_square', size, garment='kabyle')
        safe_in = gp.safe.buffer(-1.0, join_style=2)
        x0, y0, x1, y1 = safe_in.bounds
        pal = ['#c62828', '#f9a825', '#2e7d32', '#1565c0', '#ef6c00', '#111111']
        RED, GOLD, GREEN, BLUE, ORANGE, BLACK = pal

        add_poly(safe_in.difference(safe_in.buffer(-3.5, join_style=2)), RED, safe_in)
        add_poly(safe_in.buffer(-5.0, join_style=2).difference(safe_in.buffer(-7.0, join_style=2)), BLACK, safe_in)
        inner_box = safe_in.buffer(-9.0, join_style=2)
        neck_forb = [g for name, g in gp.forbidden if 'الرقبة' in name][0]
        add_poly(neck_forb.buffer(4.5).difference(neck_forb.buffer(1.0)), RED, safe_in)
        add_poly(neck_forb.buffer(9.5).difference(neck_forb.buffer(6.0)), GOLD, safe_in)

        neck_curve = LineString(neck_forb.buffer(21.5).exterior.coords).intersection(inner_box)
        if not isinstance(neck_curve, LineString):
            neck_curve = max([g for g in neck_curve.geoms if isinstance(g, LineString)], key=lambda g: g.length)
        for i in range(11):
            pt = neck_curve.interpolate((i + 0.5) / 11 * neck_curve.length)
            if pt.y < y0 + 110:
                continue
            ci = min(i, 10 - i)
            col = [GREEN, ORANGE, BLUE, RED, BLACK, GOLD][ci % 6]
            sym = G.sym_eye() if ci % 2 == 0 else G.sym_double_diamond()
            cr = _clip_rings(G.place(sym, pt.x, pt.y, 8.5, 8.5), inner_box)
            if cr:
                objs.append((cr, col))

        for sx in (-1, 1):
            col_x = sx * (x1 - 21.0)
            ys = np.linspace(y1 - 22.0, y0 + 128.0, 5)
            for idx, yy in enumerate(ys):
                sym = G.sym_double_diamond() if idx % 2 == 0 else G.sym_eye()
                cr = _clip_rings(G.place(sym, col_x, yy, 9.0, 9.0), inner_box)
                if cr:
                    objs.append((cr, [GREEN, BLUE, ORANGE, RED, BLACK][idx % 5]))
                if idx < len(ys) - 1:
                    cr2 = _clip_rings(G.place(G.sym_diamond(), col_x, (yy + ys[idx + 1]) / 2, 4.2, 4.2), inner_box)
                    if cr2:
                        objs.append((cr2, GOLD))

        inner_w = (x1 - x0) - 24.0
        for by, bh, b_sd in [(y0 + 82.0, 40.0, sd + 1), (y0 + 32.0, 40.0, sd + 2)]:
            for rings, col in G.band_objects(inner_w, bh, style='kabyle', seed=b_sd, y0=by, palette=pal):
                cr = _clip_rings(rings, inner_box)
                if cr:
                    objs.append((cr, col))
        pat = G.build(objs, fabric='woven', density='normal')

    R.autofix(pat)
    pts = [(c[1], c[2]) for c in pat.cmds if c[0] == 'S']
    bx0, by0, bx1, by1 = pat.bounds()
    meta = {'seed': sd, 'engine': 'couture_kabyle_' + style, 'size': size, 'W': bx1 - x0 if style != 'modern' else bx1 - bx0,
            'H': by1 - by0, 'seam_violations': gp.violations(pts), 'symmetry': 1.0}
    return pat, meta


# ============================================================================
# 3) فتحة القفطان الجزائري الجديدة كلياً (يمين ويسار السفية والعقاد — 0 تداخل)
# ============================================================================
def caftan_front_new(size=42, seed=None, density='normal', color='#c9a227', accent='#f0d000'):
    """فتحة أمامية للقفطان الجزائري (قفطان القاضي) بمقاس 36–54، 0 تداخل و0 غرزة في فراغ السفية."""
    sd = seed if seed is not None else random.randrange(10 ** 6)
    rng = random.Random(sd)
    gp = PM.build('straight_placket', size, garment='caftan')
    safe = gp.safe
    safe_in = safe.buffer(-1.8, join_style=2)
    bx0, by0, bx1, by1 = safe_in.bounds
    satin_step = 0.34 if density == 'dense' else 0.38

    left_segs = []
    occupied = Polygon()

    def try_place(segs, col=color, pad=1.5):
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
        occupied = unary_union([occupied, _segs_footprint(valid, pad=0.9)])
        return True

    def add_border(pts, width=3.2, col=color):
        nonlocal occupied
        segs = GEN.satin(np.asarray(pts, float), lambda t: width, density=satin_step)
        added = []
        for s in segs:
            arr = np.asarray(s, float)
            if len(arr) >= 2 and all(safe.contains(Point(p)) for p in arr):
                left_segs.append((col, arr))
                added.append(arr)
        if added:
            occupied = unary_union([occupied, _segs_footprint(added, pad=0.9)])

    # إطار الفتحة الأمامية المتصل 100% على اليسار (بمحاذاة فراغ السفية 20 مم)
    x_in = -16.0
    x_out = bx0 + 6.0
    add_border([(x_in, by1 - 6.0), (x_in, by0 + 6.0)], width=3.4, col=color)
    add_border([(x_in - 8.0, by1 - 6.0), (x_in - 8.0, by0 + 6.0)], width=1.6, col=accent)
    add_border([(x_out, by1 - 6.0), (x_out, by0 + 6.0)], width=2.4, col=color)

    # توزيع متناظر متكرر على طول فتحة القفطان (ورود + بُطات + أوراق + لفّات) — يزيد العدد تلقائياً مع المقاس!
    span_h = (by1 - by0) - 36.0
    n_rep = max(4, int(span_h / 58.0))
    ys = np.linspace(by1 - 24.0, by0 + 24.0, n_rep)
    x_mid = (x_in - 10.0 + x_out + 4.0) / 2.0
    placed = 0
    for idx, yy in enumerate(ys):
        if idx % 2 == 0:
            if try_place(GEN.rot(GEN.flower(13.5, 6, rng, layers=2), 0, x_mid, yy), accent, pad=1.8):
                placed += 1
        else:
            if try_place(GEN.rot(GEN.boteh(13.5, side=1), 0.3, x_mid, yy), color, pad=1.8):
                placed += 1
        if idx < len(ys) - 1:
            ym = (yy + ys[idx + 1]) / 2.0
            if try_place(GEN.rot(GEN.leaf(14.0, 5.0, bend=0.2), 2.3, x_mid + 8.0, ym), color, pad=1.3):
                placed += 1
            if try_place(GEN.rot(GEN.spiral(8.0, 1.3, 1.6, 0.7, -1), 0.0, x_mid - 8.0, ym), accent, pad=1.3):
                placed += 1

    all_segs = list(left_segs) + [(col, np.column_stack([-arr[:, 0], arr[:, 1]])) for col, arr in left_segs]
    pat = _sew_ordered_segments(all_segs, (color, accent))
    pts = [(c[1], c[2]) for c in pat.cmds if c[0] == 'S']
    x0, y0, x1, y1 = pat.bounds()
    meta = {'seed': sd, 'engine': 'couture_caftan', 'size': size, 'W': x1 - x0, 'H': y1 - y0,
            'motifs': placed * 2, 'seam_violations': gp.violations(pts), 'symmetry': 1.0}
    return pat, meta


# ============================================================================
# 4) صدرية القندورة القسنطينية (الفرقاني) الجديدة كلياً (مع تجنب بنسات الصدر)
# ============================================================================
def fergani_bodice_new(size=42, seed=None, color='#c9a227', accent='#f0d000'):
    """صدرية فرقاني قسنطيني جديدة كلياً بمقاس 36–54، تتجنب البنسات وهامش الخياطة تلقائياً (0 تداخل)."""
    sd = seed if seed is not None else random.randrange(10 ** 6)
    rng = random.Random(sd)
    gp = PM.build('full_bodice', size, garment='fergani')
    safe = gp.safe
    safe_in = safe.buffer(-2.0, join_style=2)
    neck_forb = [g for name, g in gp.forbidden if 'الرقبة' in name][0]

    left_segs = []
    center_segs = []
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

    # 1. ياقة U قسنطينية مزدوجة متصلة حول الرقبة
    for dist, w, col in [(4.0, 3.6, color), (11.0, 2.0, accent)]:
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

    # 2. ميدالية الصدر المركزية القسنطينية (الصينية والورود الملكية تحت فتحة U)
    ny_bot = neck_forb.bounds[1]
    placed = 0
    for cy, rad, npet in [(ny_bot - 36.0, 18.0, 8), (ny_bot - 78.0, 15.0, 7)]:
        if try_place(GEN.rot(GEN.flower(rad, npet, rng, layers=2), 0, 0.0, cy), accent, pad=2.0, center=True):
            placed += 1

    # 3. زخارف متناظرة غنية على جانبي الصدر والكتفين (تتجنب البنسات تلقائياً بفضل safe_in!)
    bx0, by0, bx1, by1 = safe_in.bounds
    for rx, ry, rad, npet in [(-128, -44, 13.0, 6), (-124, -108, 14.5, 7), (-96, -180, 15.0, 7), (-46, -242, 13.5, 6)]:
        if try_place(GEN.rot(GEN.flower(rad, npet, rng, layers=2), 0, rx, ry), accent, pad=1.8):
            placed += 1
    for bx, by, rad, ang in [(-132, -76, 13.0, 0.5), (-120, -148, 14.0, -0.4), (-52, -206, 13.0, 0.6), (-42, -276, 12.5, -0.5)]:
        if try_place(GEN.rot(GEN.boteh(rad, side=1), ang, bx, by), color, pad=1.6):
            placed += 1
    for ax, ay, rad in [(-136, -140, 9.0), (-92, -214, 9.5), (-38, -172, 8.5)]:
        if try_place(GEN.rot(GEN.tulip(rad, rng), 0.3, ax, ay), accent, pad=1.5):
            placed += 1

    all_segs = list(center_segs) + list(left_segs) + [(col, np.column_stack([-arr[:, 0], arr[:, 1]])) for col, arr in left_segs]
    pat = _sew_ordered_segments(all_segs, (color, accent))
    pts = [(c[1], c[2]) for c in pat.cmds if c[0] == 'S']
    x0, y0, x1, y1 = pat.bounds()
    meta = {'seed': sd, 'engine': 'couture_fergani', 'size': size, 'W': x1 - x0, 'H': y1 - y0,
            'motifs': placed, 'seam_violations': gp.violations(pts), 'symmetry': 1.0}
    return pat, meta


# ============================================================================
# 5) كم الكاراكو العاصمي الجديد (فصالة شبه منحرف — سوارة معصم + هرم زخرفي صاعد)
# ============================================================================
def karakou_sleeve_new(size=42, seed=None, color='#c9a227', accent='#f0d000'):
    """كم كاراكو عاصمي جديد كلياً على فصالة trapezoid_sleeve، 0 تداخل و0 في هامش الخياطة."""
    sd = seed if seed is not None else random.randrange(10 ** 6)
    rng = random.Random(sd)
    gp = PM.build('trapezoid_sleeve', size, garment='karakou')
    safe = gp.safe
    safe_in = safe.buffer(-1.8, join_style=2)
    bx0, by0, bx1, by1 = safe_in.bounds

    left_segs = []
    center_segs = []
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

    # سوارة المعصم المتصلة أسفل الكم (خط ذهبي مزدوج)
    y_cuff = by0 + 10.0
    w_cuff = min(abs(bx0), abs(bx1)) - 22.0
    # عرض المعصم عند y_cuff أضيق من أعلى الكم (شبه منحرف) — نأخذ تقاطع الخط مع safe_in
    for yy, ww, col in [(y_cuff, 3.4, color), (y_cuff + 8.5, 1.6, accent)]:
        line = LineString([(-w_cuff, yy), (w_cuff, yy)]).intersection(safe_in)
        for part in _merge_lines(line):
            segs = GEN.satin(np.asarray(part.coords, float), lambda t, w=ww: w, density=0.38)
            for s in segs:
                arr = np.asarray(s, float)
                if len(arr) >= 2 and all(safe.contains(Point(p)) for p in arr):
                    center_segs.append((col, arr))
            occupied = unary_union([occupied, _segs_footprint(segs, pad=0.9)])

    # هرم زخرفي صاعد من منتصف المعصم نحو منتصف الذراع
    placed = 0
    for dy, rad, npet in [(34.0, 15.0, 7), (76.0, 13.5, 6), (114.0, 11.5, 6)]:
        if try_place(GEN.rot(GEN.flower(rad, npet, rng, layers=2), 0, 0.0, y_cuff + dy), accent, pad=1.8, center=True):
            placed += 1
    if try_place(GEN.rot(GEN.tulip(12.0, rng), 0.0, 0.0, y_cuff + 148.0), accent, pad=1.6, center=True):
        placed += 1

    # زخارف متناظرة يمين ويسار السوارة والهرم الصاعد
    for dx, dy, rad, ang in [(36.0, 32.0, 12.5, 0.4), (70.0, 28.0, 10.5, -0.3), (32.0, 72.0, 11.5, -0.5), (26.0, 108.0, 10.0, 0.5)]:
        if try_place(GEN.rot(GEN.boteh(rad, side=1), ang, -dx, y_cuff + dy), color, pad=1.6):
            placed += 1
    for dx, dy, rad, npet in [(54.0, 56.0, 11.0, 6), (88.0, 34.0, 10.5, 6), (48.0, 96.0, 10.0, 6)]:
        if try_place(GEN.rot(GEN.flower(rad, npet, rng, layers=2), 0.0, -dx, y_cuff + dy), accent, pad=1.6):
            placed += 1
    for dx, dy, ang in [(24.0, 52.0, 2.2), (66.0, 78.0, 1.4), (42.0, 126.0, 1.8), (82.0, 58.0, 2.5)]:
        if try_place(GEN.rot(GEN.leaf(15.0, 5.2, bend=0.2), ang, -dx, y_cuff + dy), color, pad=1.4):
            placed += 1
    for dx, dy, rad in [(56.0, 16.0, 2.0), (26.0, 16.0, 2.0), (86.0, 16.0, 2.0)]:
        if try_place(GEN.rot(GEN.dot(rad), 0.0, -dx, y_cuff + dy), accent, pad=1.4):
            placed += 1

    all_segs = list(center_segs) + list(left_segs) + [(col, np.column_stack([-arr[:, 0], arr[:, 1]])) for col, arr in left_segs]
    pat = _sew_ordered_segments(all_segs, (color, accent))
    pts = [(c[1], c[2]) for c in pat.cmds if c[0] == 'S']
    x0, y0, x1, y1 = pat.bounds()
    meta = {'seed': sd, 'engine': 'couture_karakou_sleeve', 'size': size, 'W': x1 - x0, 'H': y1 - y0,
            'motifs': placed, 'seam_violations': gp.violations(pts), 'symmetry': 1.0}
    return pat, meta


# ============================================================================
# 6) ظهر الكاراكو العاصمي الجديد (مع خيار فتحة السحاب zipper=True/False)
# ============================================================================
def karakou_back_new(size=42, seed=None, zipper=False, color='#c9a227', accent='#f0d000'):
    """ظهر كاراكو عاصمي جديد كلياً على فصالة back_panel، يدعم فتحة السحاب الخلفية (20 مم)."""
    sd = seed if seed is not None else random.randrange(10 ** 6)
    rng = random.Random(sd)
    gp = PM.build('back_panel', size, garment='karakou', zipper=zipper)
    safe = gp.safe
    safe_in = safe.buffer(-1.8, join_style=2)
    neck_forb = [g for name, g in gp.forbidden if 'الرقبة' in name][0]
    bx0, by0, bx1, by1 = safe_in.bounds

    left_segs = []
    center_segs = []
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

    # قوس ياقة الظهر العلوية
    for dist, ww, col in [(4.5, 3.4, color), (11.5, 1.8, accent)]:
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
        # ميدالية ظهر مركزية كبرى
        for cy, rad, npet in [(-115.0, 19.0, 8), (-165.0, 16.0, 7), (-212.0, 13.5, 6), (-252.0, 11.0, 6)]:
            if try_place(GEN.rot(GEN.flower(rad, npet, rng, layers=2), 0, 0.0, cy), accent, pad=1.8, center=True):
                placed += 1

    # أجنحة الظهر المتناظرة (تعمل سواء بوجود سحاب في الوسط أو بدونه!)
    for rx, ry, rad, npet in [(-48, -108, 14.0, 6), (-86, -138, 13.5, 6), (-50, -172, 14.5, 7),
                              (-84, -206, 13.0, 6), (-46, -242, 12.5, 6), (-98, -72, 12.0, 6)]:
        if try_place(GEN.rot(GEN.flower(rad, npet, rng, layers=2), 0, rx, ry), accent, pad=1.8):
            placed += 1
    for bx, by, rad, ang in [(-118, -110, 13.5, 0.4), (-114, -172, 13.5, -0.4), (-84, -246, 12.5, 0.6), (-48, -68, 11.5, -0.5)]:
        if try_place(GEN.rot(GEN.boteh(rad, side=1), ang, bx, by), color, pad=1.6):
            placed += 1
    for sx, sy, rad in [(-78, -96, 8.5), (-110, -214, 9.0), (-78, -174, 8.5)]:
        if try_place(GEN.rot(GEN.spiral(rad, 1.4, 1.6, 0.7, 1), 0.2, sx, sy), color, pad=1.5):
            placed += 1

    all_segs = list(center_segs) + list(left_segs) + [(col, np.column_stack([-arr[:, 0], arr[:, 1]])) for col, arr in left_segs]
    pat = _sew_ordered_segments(all_segs, (color, accent))
    pts = [(c[1], c[2]) for c in pat.cmds if c[0] == 'S']
    x0, y0, x1, y1 = pat.bounds()
    meta = {'seed': sd, 'engine': 'couture_karakou_back', 'size': size, 'zipper': zipper,
            'W': x1 - x0, 'H': y1 - y0, 'motifs': placed, 'seam_violations': gp.violations(pts), 'symmetry': 1.0}
    return pat, meta


# ============================================================================
# 7) صدرية البلوزة الوهرانية (ورود ناعمة + لؤلؤ وترتر بألوان حريرية فخمة)
# ============================================================================
def blouza_yoke_new(size=42, seed=None, color='#d9dce0', accent='#ec4899', gold='#d4af37'):
    """صدرية بلوزة وهرانية جديدة كلياً (رقبة دائرية مزينة بباقات الورود واللؤلؤ)، 0 تداخل و0 في الهامش."""
    sd = seed if seed is not None else random.randrange(10 ** 6)
    rng = random.Random(sd)
    gp = PM.build('round_neck', size, garment='blouza', open_front=False)
    safe = gp.safe
    safe_in = safe.buffer(-1.8, join_style=2)
    neck_forb = [g for name, g in gp.forbidden if 'الرقبة' in name][0]

    left_segs = []
    center_segs = []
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

    # شريط ياقة البلوزة الدائري المزدوج (فضي + ذهبي ناعم)
    for dist, ww, col in [(4.0, 2.8, color), (10.0, 1.5, gold)]:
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

    # باقات الورود الوهرانية على قوس الصدر
    ny_bot = neck_forb.bounds[1]
    placed = 0
    if try_place(GEN.rot(GEN.flower(16.0, 7, rng, layers=2), 0, 0.0, ny_bot - 34.0), accent, pad=1.8, center=True):
        placed += 1
    if try_place(GEN.rot(GEN.tulip(12.0, rng), math.pi, 0.0, ny_bot - 66.0), gold, pad=1.6, center=True):
        placed += 1

    # ورود وأوراق ولؤلؤ متناظر حول الصدر
    for rx, ry, rad, npet, col in [
        (-42, ny_bot - 28, 13.5, 6, accent), (-82, ny_bot - 6, 13.0, 6, accent),
        (-112, ny_bot + 32, 12.0, 6, accent), (-124, ny_bot + 78, 11.5, 6, accent),
        (-36, ny_bot - 60, 10.5, 5, gold), (-74, ny_bot - 42, 11.0, 6, color),
    ]:
        if try_place(GEN.rot(GEN.flower(rad, npet, rng, layers=2), 0, rx, ry), col, pad=1.6):
            placed += 1
    # حبات اللؤلؤ والترتر الموزعة برقة
    for px, py in [(-22, ny_bot - 50), (-60, ny_bot - 24), (-98, ny_bot + 10), (-118, ny_bot + 54), (-56, ny_bot - 56), (-92, ny_bot - 26)]:
        if try_place(GEN.rot(GEN.dot(2.4), 0, px, py), color, pad=1.5):
            placed += 1

    all_segs = list(center_segs) + list(left_segs) + [(col, np.column_stack([-arr[:, 0], arr[:, 1]])) for col, arr in left_segs]
    pat = _sew_ordered_segments(all_segs, (color, gold, accent))
    pts = [(c[1], c[2]) for c in pat.cmds if c[0] == 'S']
    x0, y0, x1, y1 = pat.bounds()
    meta = {'seed': sd, 'engine': 'couture_blouza', 'size': size, 'W': x1 - x0, 'H': y1 - y0,
            'motifs': placed, 'seam_violations': gp.violations(pts), 'symmetry': 1.0}
    return pat, meta


# ============================================================================
# 8) واجهة قفطان الشدة التلمسانية (مجبود ذهبي أندلسي كثيف + لؤلؤ)
# ============================================================================
def chedda_front_new(size=42, seed=None, color='#d4af37', accent='#f8f8f0'):
    """واجهة قفطان الشدة التلمسانية بمجبود ذهبي كثيف ولؤلؤ أبيض، 0 تداخل و0 في هامش الخياطة."""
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


def _kabyle_cut_band(cut_name, size, sd, fabric='woven'):
    gp = PM.build(cut_name, size, garment='kabyle')
    safe_in = gp.safe.buffer(-1.2, join_style=2)
    x0, y0, x1, y1 = safe_in.bounds
    objs = []
    for rings, col in G.band_objects(max(20.0, x1 - x0 - 4), min(80.0, max(18.0, (y1 - y0) * 0.45)),
                                     style='kabyle', seed=sd, y0=y0 + min(38.0, (y1 - y0) * 0.3)):
        cr = _clip_rings(rings, safe_in)
        if cr:
            objs.append((cr, col))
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
            ('cuff_band', lambda: _kabyle_cut_band('trapezoid_sleeve', size, sd, fabric=fab)),
            ('hem_border', lambda: _kabyle_cut_band('straight_border', size, sd + 1, fabric=fab)),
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
    """صدرية القندورة العنابية (الدلالة) بطرز التل الناعم واللؤلؤ المتباعد — 0 تداخل و0 في الهامش."""
    sd = _auto_seed('annabi', seed)
    rng = random.Random(sd)
    gp = PM.build('round_neck', size, garment='annabi', open_front=False)
    safe, safe_in = gp.safe, gp.safe.buffer(-1.8, join_style=2)
    neck_forb = [g for name, g in gp.forbidden if 'الرقبة' in name][0]
    left_segs, center_segs = [], []
    occupied = Polygon()

    def try_place(segs, col=color, pad=1.6, center=False):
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

    for dist, ww, col in [(4.5, 3.0, color), (11.0, 1.5, accent)]:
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
    for cy, rad, npet in [(ny - 34.0, 15.0, 8), (ny - 70.0, 12.0, 6)]:
        if try_place(GEN.rot(GEN.flower(rad, npet, rng, layers=2), 0, 0.0, cy), color, pad=1.8, center=True):
            placed += 1
    for rx, ry, rad in [(-46, ny - 26, 12.5), (-88, ny + 2, 12.0), (-118, ny + 44, 11.5), (-62, ny - 58, 10.5)]:
        if try_place(GEN.rot(GEN.flower(rad, 6, rng, layers=2), 0, rx, ry), color, pad=1.8):
            placed += 1
    for px, py in [(-24, ny - 48), (-66, ny - 18), (-102, ny + 22), (-126, ny + 72), (-40, ny - 76), (-90, ny - 36)]:
        if try_place(GEN.rot(GEN.dot(2.4), 0, px, py), accent, pad=1.5):
            placed += 1

    all_segs = list(center_segs) + list(left_segs) + [(col, np.column_stack([-arr[:, 0], arr[:, 1]])) for col, arr in left_segs]
    pat = _sew_ordered_segments(all_segs, (color, accent))
    pts = [(c[1], c[2]) for c in pat.cmds if c[0] == 'S']
    x0, y0, x1, y1 = pat.bounds()
    return pat, {'seed': sd, 'engine': 'couture_annabi', 'size': size, 'W': x1 - x0, 'H': y1 - y0,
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
    """فتحة وسفية القشابية أو البرنوس الجزائري بغرز متينة مزدوجة فوق الصوف والوبر."""
    sd = _auto_seed(kind, seed)
    gp = PM.build('straight_placket', size, garment=kind)
    safe_in = gp.safe.buffer(-1.8, join_style=2)
    bx0, by0, bx1, by1 = safe_in.bounds
    left_segs = []
    for x_pos, ww, col in [(-18.0, 3.8, color), (-26.0, 2.0, accent), (-33.0, 2.6, color)]:
        pts = np.column_stack([np.full(50, x_pos), np.linspace(by1 - 8.0, by0 + 8.0, 50)])
        for s in GEN.satin(pts, lambda t, w=ww: w, density=0.38):
            arr = np.asarray(s, float)
            if len(arr) >= 2:
                left_segs.append((col, arr))
    all_segs = list(left_segs) + [(col, np.column_stack([-arr[:, 0], arr[:, 1]])) for col, arr in left_segs]
    pat = _sew_ordered_segments(all_segs, (color, accent))
    pts = [(c[1], c[2]) for c in pat.cmds if c[0] == 'S']
    x0, y0, x1, y1 = pat.bounds()
    return pat, {'seed': sd, 'engine': 'couture_' + kind, 'size': size, 'W': x1 - x0, 'H': y1 - y0,
                 'seam_violations': gp.violations(pts), 'symmetry': 1.0}


def karakou_sarouel_new(size=42, seed=None, color='#c9a227', accent='#f0d000'):
    """حاشية سروال الكاراكو (مدور / شلقة) — 0 تداخل و0 في الخياطة الجانبية."""
    sd = _auto_seed('karakou_sarouel', seed)
    rng = random.Random(sd)
    gp = PM.build('sarouel_hem', size, garment='karakou')
    safe, safe_in = gp.safe, gp.safe.buffer(-1.5, join_style=2)
    bx0, by0, bx1, by1 = safe_in.bounds
    segs_all = []
    occupied = Polygon()

    for yy, ww, col in [(by0 + 8.0, 3.4, color), (by0 + 16.0, 1.8, accent)]:
        pts = np.column_stack([np.linspace(bx0 + 6.0, bx1 - 6.0, 60), np.full(60, yy)])
        segs = GEN.satin(pts, lambda t, w=ww: w, density=0.38)
        for s in segs:
            arr = np.asarray(s, float)
            if len(arr) >= 2 and all(safe.contains(Point(p)) for p in arr):
                segs_all.append((col, arr))
        occupied = unary_union([occupied, _segs_footprint(segs, pad=0.9)])

    n_rep = max(4, int((bx1 - bx0 - 30) / 52.0))
    xs = np.linspace(bx0 + 24.0, bx1 - 24.0, n_rep)
    ym = by0 + 44.0
    placed = 0
    for idx, xx in enumerate(xs):
        sym = GEN.flower(13.0, 6, rng, layers=2) if idx % 2 == 0 else GEN.rot(GEN.boteh(12.5, side=1), 0.3, 0, 0)
        col = accent if idx % 2 == 0 else color
        moved = [np.asarray(s, float) + (xx, ym) for s in sym]
        valid = [a for a in moved if len(a) >= 2 and all(safe_in.contains(Point(p)) for p in a)]
        if len(valid) == len(moved) and (occupied.is_empty or not _segs_footprint(valid, 1.5).intersects(occupied)):
            for a in valid:
                segs_all.append((col, a))
            occupied = unary_union([occupied, _segs_footprint(valid, 1.0)])
            placed += 1

    pat = _sew_ordered_segments(segs_all, (color, accent))
    pts = [(c[1], c[2]) for c in pat.cmds if c[0] == 'S']
    x0, y0, x1, y1 = pat.bounds()
    return pat, {'seed': sd, 'engine': 'couture_sarouel', 'size': size, 'W': x1 - x0, 'H': y1 - y0,
                 'motifs': placed, 'seam_violations': gp.violations(pts), 'symmetry': 1.0}
