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
def karakou_jacket_new(size=42, seed=None, density='normal', color='#c9a227', accent='#f0d000'):
    """يعيد (Pattern, meta). density: 'normal' (~14k غرزة) أو 'dense' (~26k غرزة)."""
    sd = seed if seed is not None else random.randrange(10 ** 6)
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
