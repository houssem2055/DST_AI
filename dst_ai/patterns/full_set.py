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
}
GEOMETRIC = {'kabyle', 'melhfa_chaouia', 'melhfa_sahara', 'melhfa_nailia', 'tuareg'}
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


def piece_objs(garment, cut, size, unit, motif_mm=24.0, mirror_x=False):
    gp = PM.build(cut, size, garment=garment)
    objs = PM.adaptive_layout(unit, gp, size_mm=motif_mm)
    objs = PM.clip_to_safe(objs, gp)
    if mirror_x:
        M.flip(objs, True, about=(0, 0))
    return gp, objs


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
                      color='#C9A227', basting=False, ext='.dst', strict=True):
    """يرجع dict: القطع [(الاسم، المسار، غرز، مخالفات الهامش)]، الوحدة، البذرة، المجلد، الرسائل."""
    if garment not in PIECE_CUTS:
        raise CM.CompatibilityError('لباس غير معروف: %s' % garment, sorted(PIECE_CUTS)[0])
    notes = []
    if technique or fabric:
        fixed, issues = CM.validate(garment, technique=technique, fabric=fabric, strict=strict)
        notes += [m for _, m, _ in issues]
    seed = random.randrange(10 ** 6) if seed is None else int(seed)
    unit, kind = unit_motif(garment, seed, motif_mm, color, technique)
    fab = fabric if fabric in R.FABRICS else ('velvet' if (fabric or '').startswith('velvet') else None)
    out_dir = out_dir or os.path.join(os.path.dirname(M.__file__), '..', '..', 'تصاميم_جديدة',
                                      'طقم_%s_%d_%d' % (garment, size, seed))
    out_dir = os.path.abspath(out_dir)
    os.makedirs(out_dir, exist_ok=True)
    pieces = []
    for piece, cut, fname in PIECE_CUTS[garment]:
        sides = [('_L', True), ('_R', False)] if 'sleeve' in cut else [('', False)]
        for suf, mir in sides:
            gp, objs = piece_objs(garment, cut, size, [copy.deepcopy(o) for o in unit], motif_mm, mirror_x=mir)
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
