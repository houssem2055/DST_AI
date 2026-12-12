# -*- coding: utf-8 -*-
"""
القالب المتعلَّم (Remix): يأخذ تصميماً حقيقياً من مكتبتك كهيكل، يحتفظ بأغصانه ولفّاته والزخارف الكبيرة
بغرزها الأصلية، ويستبدل الورود والأوراق والنقاط بزخارف أخرى من مكتبتك — مع الحفاظ على التناظر
(نفس الزخرفة في الموضعين المتقابلين) وعلى التكرار (العناصر المتشابهة تُستبدل بنفس الزخرفة).
"""
import hashlib
import json
import math
import os
import pickle
import random

import numpy as np

from dst_ai.design import composer
from dst_ai.data import library as L

GRID = 1.0
REPLACEABLE = ('flower', 'leaf', 'dot')
_cache = {}


CDIR = os.path.join(L.HERE, 'cache', 'remix3')   # remix3: library.analyze بإطار/تناظر/غرزة حد مصححة
QFILE = os.path.join(CDIR, 'quality.json')


def _analysis(path):
    """تحليل كامل للتصميم (مع حفظه على القرص لتسريع المرات القادمة)."""
    if path in _cache:
        return _cache[path]
    os.makedirs(CDIR, exist_ok=True)
    f = os.path.join(CDIR, hashlib.md5(path.encode('utf-8')).hexdigest() + '.pkl')
    info = None
    if os.path.exists(f) and os.path.getmtime(f) >= os.path.getmtime(path):
        try:
            with open(f, 'rb') as fh:
                info = pickle.load(fh)
        except Exception:
            info = None
    if info is None:
        info = L.analyze(path, keep_all=True)
        with open(f, 'wb') as fh:
            pickle.dump(info, fh)
    _cache[path] = info
    return info


def _qualities():
    try:
        with open(QFILE, encoding='utf-8') as fh:
            return json.load(fh)
    except Exception:
        return {}


def quality_of(path, qs):
    if path not in qs:
        qs[path] = round(base_quality(_analysis(path)), 3)
        os.makedirs(CDIR, exist_ok=True)
        with open(QFILE, 'w', encoding='utf-8') as fh:
            json.dump(qs, fh)
    return qs[path]


OTHER_GARMENT_NAMES = ('chaou', 'kbayl', 'kabyl', 'kabil', 'tergui', 'targui')


PANEL_PARTS = ('neck', 'back', 'chest')


def pick_base(lib, part, rng, only_src=None, technique=None, width=None, family=None, set_id=None):
    if set_id and not only_src:
        # قطعة من نفس الطقم: كل قطع اللباس من نفس المنشور تتناسق (نفس الزخارف والروح)
        same = [d for d in lib.designs if d.get('set') == set_id and d['part'] == part and d['n_motifs'] >= 4]
        r = L.garment_rule(family or 'karakou', part)
        if r:   # نفس قاعدة الشكل: لا نصف قطعة (40×78) ولا شريط بدل الظهر (48×12)
            lo, hi = 0.8 * r['h_mm'][0] / r['w_mm'][2], 1.25 * r['h_mm'][2] / r['w_mm'][1]
            same = [d for d in same if d.get('w') and d.get('h') and lo <= d['h'] / d['w'] <= hi]
        if same:
            return rng.choice(same)
    ds = [d for d in lib.designs if d['part'] == part] or ([d for d in lib.designs if d['part'] == 'sleeve'] if part == 'trousers' else [])
    if family and not only_src:
        # نفس اللباس أولاً: القوالب المسماة بالقطعة + القوالب التي عرفناها بالصورة (لوحة رقبة/ظهر، كم، ضفيرة)
        vis = [d for d in lib.designs if d.get('family') == family and d['part'] == 'other'
               and (d.get('vpiece') == part or (part in PANEL_PARTS and d.get('vpiece') == 'panel'))]
        fam = [d for d in ds if d.get('family') == family] + vis
        if len([d for d in fam if d['n_motifs'] >= 4]) >= 3:
            ds = fam
        else:
            ds = [d for d in ds if d.get('family') not in ('kabyle', 'robe', 'logo') or d.get('family') == family] or ds
    if technique and not only_src:
        sel = [d for d in ds if d.get('technique') in technique]
        if 'geometric' not in technique:
            # كاراكو: لا قوالب ذات طابع هندسي (≥ 0.19؛ 90% من ملفات karak أقل من 0.18) ولا ملفات أزياء أخرى بالاسم
            sel = [d for d in sel if (d.get('geo') or 0) < 0.19
                   and not any(w in d['name'].lower() for w in OTHER_GARMENT_NAMES)] or sel
        ds = sel or ds          # بدون تصنيف (لم يُشغَّل classify_styles) نبقى على كل القطع
    if only_src:
        sel = [d for d in lib.designs if only_src.lower() in d['name'].lower()]
        ds = sel or ds
    ds = [d for d in ds if d['n_motifs'] >= 4]
    rule = L.garment_rule(family or 'karakou', part) if not only_src else None
    if rule:
        # شكل القطعة في هذا اللباس (من ملفاتك): الكم أفقي ≈ 30×17، رقبة القندورة أطول من رقبة الكاراكو...
        lo = 0.8 * rule['h_mm'][0] / rule['w_mm'][2]
        hi = 1.25 * rule['h_mm'][2] / rule['w_mm'][1]
        shaped = [d for d in ds if d.get('w') and d.get('h') and lo <= d['h'] / d['w'] <= hi]
        if len(shaped) >= 6:
            # الأقرب إلى نسبة القطعة في هذا اللباس (نصف القوالب) — قندورة أطول، كاراكو أعرض
            target = rule['h_mm'][1] / rule['w_mm'][1]
            shaped.sort(key=lambda d: abs(math.log(d['h'] / d['w'] / target)))
            shaped = shaped[:max(3, len(shaped) // 2)]
        ds = shaped if len(shaped) >= 3 else ds
    if width and not only_src:
        # قالب يمكن تكبيره/تصغيره إلى العرض المطلوب (حدود المقياس 0.6–1.6) — الأفضل قريب من 1
        fit = [d for d in ds if d.get('w') and 0.75 <= width / d['w'] <= 1.35]
        ds = fit or [d for d in ds if d.get('w') and 0.6 <= width / d['w'] <= 1.6] or ds
    if only_src and len(ds) <= 3:
        return ds[0] if ds else None
    rng.shuffle(ds)
    qs = _qualities()
    known = [d for d in ds if d['path'] in qs]
    for d in [d for d in ds if d['path'] not in qs][:6]:   # تعلّم تدريجي: نقيّم 6 ملفات جديدة كل مرة
        quality_of(d['path'], qs)
        known.append(d)
    # الفتلة خط متصل واحد (قلّة زخارف قابلة للاستبدال طبيعية فيها): لا نرفضها بعتبة الطرز، وإلا سقط الطلب
    # إلى المؤلف الإجرائي فخرجت رقبة مفككة (65–100 جزء منفصل بدل 1–4 في ملفاتك)
    good = [d for d in known if qs[d['path']] >= (0.0 if d.get('technique') == 'fetla' else 0.15)]
    if not good:
        return None
    w = [qs[d['path']] ** 0.5 for d in good]      # تنويع: لا نختار دائماً أعلى تصميم
    # الخيط المعدني: قالب طرز فيه غرز قصيرة كثيرة (> 22% أقصر من 2 مم؛ 90% من ملفاتك تحت هذا) يورّثها
    # للتصميم فيرسب في فحص Wilcom. نقلّل حظه ولا نحذفه (التنويع). الفتلة لا تُعاقب: قِصرها من التقنية.
    sf = _short_fracs()
    w = [x * (0.2 if d.get('technique') != 'fetla' and short_frac(d['path'], sf) > 0.22 else 1.0)
         for x, d in zip(w, good)]
    _save_short(sf)
    return rng.choices(good, w)[0]


SFILE = os.path.join(CDIR, 'short.json')


def _short_fracs():
    try:
        with open(SFILE, encoding='utf-8') as fh:
            return json.load(fh)
    except Exception:
        return {}


def _save_short(sf):
    if sf.pop('_dirty', False):
        os.makedirs(CDIR, exist_ok=True)
        with open(SFILE, 'w', encoding='utf-8') as fh:
            json.dump(sf, fh)


def short_frac(path, sf):
    """نسبة الغرز بين 0.6 و2 مم في ملف القالب (تُحفظ في cache/remix3/short.json)."""
    if path not in sf:
        from dst_ai.engine import embroidery_engine as eng
        try:
            K, X, Y = eng.cmd_arrays(eng.read_dst_fast(path)) if path.lower().endswith('.dst') else (None, None, None)
        except Exception:
            K = None
        if K is None:
            sf[path] = 0.0
        else:
            d = np.diff(np.c_[X, Y], axis=0)[(K[1:] == 0) & (K[:-1] == 0)]
            Lg = np.hypot(d[:, 0], d[:, 1])
            sf[path] = round(float(((Lg > 0.6) & (Lg < 2)).mean()) if len(Lg) else 0.0, 3)
        sf['_dirty'] = True
    return sf[path]


def base_quality(info):
    """نسبة الغرز التي تنتمي إلى زخارف مستقلة قابلة للاستبدال (وليس شبكة أو تعبئة هندسية)."""
    if not info or not info.get('components'):
        return 0.0
    tot = sum(c['n'] for c in info['components'])
    good = sum(c['n'] for c in info['components'] if replaceable(c))
    return good / max(tot, 1)


def replaceable(c):
    return (c['kind'] in REPLACEABLE and c.get('clean') and not c['big']
            and (c['kind'] == 'dot' or (c['aspect'] < 2.6 and c['fill'] >= 0.3)))


class Grid:
    """شبكة إشغال بسيطة (1 مم) لمنع التداخل."""
    def __init__(self, x0, y0, x1, y1):
        self.x0, self.y0 = x0 - 5, y0 - 5
        self.a = np.zeros((int((y1 - y0) / GRID) + 11, int((x1 - x0) / GRID) + 11), np.int32)

    def idx(self, segs):
        P = np.vstack([_dense(s) for s in segs])
        ix = ((P[:, 0] - self.x0) / GRID).astype(int).clip(0, self.a.shape[1] - 1)
        iy = ((P[:, 1] - self.y0) / GRID).astype(int).clip(0, self.a.shape[0] - 1)
        return np.unique(iy * self.a.shape[1] + ix)

    def add(self, cells, v=1):
        self.a.flat[cells] += v

    def overlap(self, cells):
        return float((self.a.flat[cells] > 0).mean()) if len(cells) else 1.0


def _dense(s, step=0.8):
    if len(s) < 2:
        return s
    d = np.hypot(*np.diff(s, axis=0).T)
    n = np.maximum(1, (d / step).astype(int))
    out = [s[i] + (s[i + 1] - s[i]) * (np.arange(n[i])[:, None] / n[i]) for i in range(len(s) - 1)]
    return np.vstack(out + [s[-1:]])


def _sig(c):
    """توقيع العناصر المتكررة (لا يتأثر بالدوران): نفس التوقيع ← نفس الزخرفة البديلة."""
    a, b = max(c['w'], c['h']), min(c['w'], c['h'])
    return (c['kind'], round(a / 5), round(b / 5), round(math.log2(max(c['n'], 1)) * 2))


def refine_axis(comps, axis, sym, tol=1.5):
    """محور التناظر من الزخارف نفسها: library.analyze يأخذ منتصف كل الغرز، وخط قصّ القطعة غير المتناظر
    (مثل gandoura-bleu) يزيحه فيُقاس قالب متناظر بالعين 0.59 ← لا يُعكس ← نتيجة 76/100.
    نبحث عن المحور الذي تجد عنده أكثر غرز الزخارف نظيرها المعكوس (≤ 1.5 مم)."""
    from scipy.spatial import cKDTree
    pts = [p for c in comps for _, p in c['pieces']]
    if not pts:
        return comps, axis, sym
    P = np.vstack(pts)
    if len(P) > 20000:
        P = P[np.random.default_rng(0).choice(len(P), 20000, replace=False)]
    tree = cKDTree(P)

    def score(a):
        dd, _ = tree.query(np.c_[2 * a - P[:, 0], P[:, 1]], distance_upper_bound=tol)
        return float(np.isfinite(dd).mean())
    mid = (P[:, 0].min() + P[:, 0].max()) / 2
    cands = np.r_[np.arange(mid - 20, mid + 20.01, 1.0), axis]
    best = max(cands, key=score)
    best = max(np.arange(best - 1, best + 1.01, 0.1), key=score)
    s = score(best)
    if s < 0.75 or s < score(axis) + 0.1:
        return comps, axis, sym
    out = []
    for c in comps:
        q = np.vstack([p for _, p in c['pieces']])
        x0, x1 = q[:, 0].min(), q[:, 0].max()
        c = dict(c, center=bool(x0 < best - 0.5 < best + 0.5 < x1 and abs(c['cx'] - best) < 0.12 * c['w'] + 1))
        out.append(c)
    return out, float(best), max(sym, s)


def remix(lib, part='neck', width=None, height=None, seed=None, weights=None, only_src=None,
          color='#b91c1c', accent=None, guides=True, keep_ratio=None, density=None, gen_share=None, technique=None,
          family=None, set_id=None):
    """يعيد (pattern, meta) أو None إن لم يوجد تصميم أساس مناسب.
    technique: مجموعة التقنيات المسموحة للقالب (fetla/terz/geometric/mixed). الزخارف البديلة تكون من تقنية القالب نفسها
    فقط — خلط الفتلة (خطوط) بالطرز (ساتان) يكسّر شكل القطعة."""
    if isinstance(technique, str):
        technique = (technique,)
    rng = random.Random(seed)
    base = pick_base(lib, part, rng, only_src, technique, width, family, set_id)
    if base is None:
        return None
    info = _analysis(base['path'])
    if not info or not info['components']:
        return None
    comps = info['components']
    axis, sym = info['axis'], info['sym']
    if sym < 0.85:
        comps, axis, sym = refine_axis(comps, axis, sym)
    weights = weights or {}
    tech = base.get('technique')
    motifs = lib.motifs
    if tech:
        same_tech = [m for m in motifs if m.get('technique') == tech]
        motifs = same_tech if len(same_tech) >= 30 else motifs
    if keep_ratio is None:            # نُبقي جزءاً من زخارف القالب الأصلية حتى يبقى الشكل متماسكاً
        keep_ratio = 0.35 if tech else 0.0
    pool = composer.Pool(motifs, part, rng, None, weights)
    good = lambda m: m['src'] != base['name'] and (m['kind'] == 'dot' or (m['fill'] >= 0.3 and m['n'] >= 80 and m.get('aspect', 1) < 2.6))
    pool.same = [m for m in pool.same if good(m)] or pool.same
    pool.all = [m for m in pool.all if good(m)] or pool.all

    symmetric = sym >= 0.6
    # التصميم المتناظر: نعمل على النصف الأيمن + عناصر الوسط فقط ثم نعكس ← تناظر مثالي
    if symmetric:
        comps = [c for c in comps if c['center'] or c['cx'] >= axis - 0.5]
    rest = []
    big = max(info['w'], info['h'])
    for _, r in info.get('rest', []):
        ext = np.ptp(r, axis=0)
        if max(ext) > 0.3 * big and (min(ext) < 3 or len(r) < max(ext) / 2):
            continue                           # خط إرشاد (إطار / خط الوسط) وليس جزءاً من الزخرفة
        if symmetric:
            r = r[r[:, 0] >= axis - 0.3]
        if len(r) >= 2:
            rest.append(r)

    P = np.vstack([p for c in comps for _, p in c['pieces']] + rest)
    grid = Grid(*P.min(0), *P.max(0))
    cy0 = (P[:, 1].min() + P[:, 1].max()) / 2
    for c in comps:
        c['_cells'] = grid.idx([p for _, p in c['pieces']])
        grid.add(c['_cells'])
    if rest:
        grid.add(grid.idx(rest))

    mapping = {}      # توقيع ← زخرفة بديلة (لتوحيد التكرار)
    objs = []         # (segs, color, mirror?)
    stats = {'kept': 0, 'replaced': 0, 'removed': 0, 'fallback': 0, 'generated': 0}
    from dst_ai.ai import motifgen
    if gen_share is None:                 # مولّد الزخارف المدرَّب (إن وُجد models/motifgen.npz)
        gen_share = 0.5 if motifgen.available() and tech in (None, 'terz') else 0.0

    def try_replace(c):
        key = _sig(c)
        size = max(c['w'], c['h'])
        cand = mapping.get(key)
        if cand is None and gen_share and c['kind'] in ('flower', 'leaf', 'swirl') and rng.random() < gen_share:
            cand = motifgen.generate(c['kind'], size, seed=rng.randrange(10 ** 9))
            if cand:
                pts = np.vstack([p for _, p in cand['pieces']])
                ev = np.linalg.eigvalsh(np.cov(pts.T))
                cand['aspect'] = float(np.sqrt(ev[1] / max(ev[0], 1e-6)))
        if cand is None:
            cand = pool.pick(c['kind'], size, None)
        if cand is None:
            return None
        msz = max(cand['w'], cand['h'])
        ang = 0.0
        if c['aspect'] > 1.15 and cand.get('aspect', 1) > 1.15:   # نتبع اتجاه العنصر الأصلي (مثلاً على طول المنحنى)
            ang = c['angle'] - composer.motif_axis(cand)
            out = math.atan2(c['cy'] - cy0, c['cx'] - axis)       # رأس الزخرفة نحو الخارج
            if math.cos(c['angle'] - out) < 0:
                ang += math.pi
        for shrink in (1.0, 0.88, 0.76):
            sc = max(0.6, min(1.5, size / msz)) * shrink
            segs = composer.place_motif(cand, c['cx'], c['cy'], ang, sc)
            if symmetric and not c['center'] and min(sg[:, 0].min() for sg in segs) < axis + 0.5:
                continue                       # لا تعبر الزخرفة خط الوسط
            if grid.overlap(grid.idx(segs)) < 0.12:
                if cand.get('generated') and key not in mapping:
                    stats['generated'] += 1
                mapping.setdefault(key, cand)
                return segs, cand['kind']
        return None

    for c in sorted(comps, key=lambda c: -c['n']):
        orig = [p for _, p in c['pieces']]
        grid.add(c['_cells'], -1)
        sparse = density is not None and density <= 0.32 and replaceable(c) and rng.random() < 0.4
        if (replaceable(c) and weights.get(c['kind'], 1) == 0) or sparse:
            stats['removed'] += 1          # المستخدم طلب «بدون» هذا النوع
            continue
        replace = replaceable(c) and rng.random() >= keep_ratio
        res = try_replace(c) if replace else None
        if res is None:
            segs, kind = orig, c['kind'] + '#orig'
            stats['kept' if not replace else 'fallback'] += 1
        else:
            segs, kind = res
            stats['replaced'] += 1
        grid.add(grid.idx(segs))
        col = accent if (accent and kind == 'flower') else color
        objs.append(([sg - (axis, 0) for sg in segs if len(sg) >= 2], col, symmetric and not c['center']))
    for r in rest:
        objs.append(([r - (axis, 0)], color, symmetric))
    full = []
    for segs, col, mir in objs:
        full.append((segs, col))
        if mir:
            full.append(([sg * (-1, 1) for sg in segs], col))
    objs = full

    # المقاس المطلوب: تكبير/تصغير موحد
    Pn = np.vstack([s for segs, _ in objs for s in segs])
    w0, h0 = np.ptp(Pn[:, 0]), np.ptp(Pn[:, 1])
    k = 1.0
    if width:
        k = width / w0
    elif height:
        k = height / h0
    if abs(k - 1) > 0.01:
        k = max(0.6, min(1.6, k))
        objs = [([s * k for s in segs], col) for segs, col in objs]
    pat = composer.build(objs, color, guides, min_stitch=None if tech == 'fetla' else 2.0)
    return pat, {'base': base['name'], 'technique': tech, 'family': base.get('family'), 'set': base.get('set'), 'W': w0 * k, 'H': h0 * k, 'scale': k, 'symmetry': round(sym, 2), **stats}
