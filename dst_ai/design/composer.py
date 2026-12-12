# -*- coding: utf-8 -*-
"""
المركّب: يصنع تصميم كاراكو جديداً (رقبة، كم، ضفيرة، ظهر) من زخارف مكتبتك.
1) قالب القطعة (الشكل الخارجي + الأغصان) بمقاسات يتعلمها من ملفاتك.
2) أغصان ساتان ملتفة (لفّات) مثل أسلوب تصاميمك.
3) زخارف حقيقية من ملفاتك (ورود، أوراق، نقاط) توضع بتناظر وبدون تداخل.
"""
import math
import random

import numpy as np

from dst_ai.engine import embroidery_engine as eng

GRID = 1.0    # مم، شبكة منع التداخل
VINE_W = 1.5  # سماكة الأغصان


# ============================================================================
# أدوات المنحنيات
# ============================================================================
def spline(ctrl, step=1.0):
    """منحنى ناعم يمر بنقاط التحكم (Catmull-Rom)."""
    P = [np.array(p, float) for p in ctrl]
    P = [P[0] * 2 - P[1]] + P + [P[-1] * 2 - P[-2]]
    out = []
    for i in range(1, len(P) - 2):
        p0, p1, p2, p3 = P[i - 1], P[i], P[i + 1], P[i + 2]
        L = np.linalg.norm(p2 - p1)
        n = max(2, int(L / step))
        for t in np.linspace(0, 1, n, endpoint=False):
            t2, t3 = t * t, t * t * t
            out.append(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t2 + (-p0 + 3 * p1 - 3 * p2 + p3) * t3))
    out.append(P[-2])
    return np.array(out)


def curl(end, tangent, radius, side=1, turns=1.3, step=0.8):
    """لفّة حلزونية في نهاية الغصن."""
    t = tangent / (np.linalg.norm(tangent) + 1e-9)
    nrm = np.array([-t[1], t[0]]) * side
    c = end + nrm * radius
    a0 = math.atan2(end[1] - c[1], end[0] - c[0])
    total = 2 * math.pi * turns
    pts = []
    n = max(8, int(total * radius / step))
    for k in range(1, n + 1):
        f = k / n
        a = a0 + side * total * f
        r = radius * (1 - 0.75 * f)
        pts.append(c + r * np.array([math.cos(a), math.sin(a)]))
    return np.array(pts)


def satin_path(path, w0, w1, density=0.42):
    """غرز ساتان على طول مسار بعرض متغير (من w0 إلى w1). يعيد قائمة مقاطع."""
    pts = np.array(eng.resample([tuple(p) for p in path], density, closed=False))
    n = len(pts)
    if n < 3:
        return []
    under = np.array(eng.resample([tuple(p) for p in path], 2.0, closed=False))
    zz = []
    for i in range(n):
        a, b = pts[max(0, i - 1)], pts[min(n - 1, i + 1)]
        tg = b - a
        tg /= (np.linalg.norm(tg) + 1e-9)
        nr = np.array([-tg[1], tg[0]])
        w = w0 + (w1 - w0) * i / (n - 1)
        side = 1 if i % 2 == 0 else -1
        zz.append(pts[i] + nr * side * w / 2)
    return [under, np.array(zz)]


def vine(ctrl, width, curl_end=None, curl_start=None, taper=0.35):
    """غصن ساتان مع لفّة اختيارية في طرفه."""
    body = spline(ctrl)
    if curl_end:
        cpts = curl(body[-1], body[-1] - body[-2], curl_end[0], curl_end[1])
        body = np.vstack([body, cpts])
    if curl_start:
        cpts = curl(body[0], body[0] - body[1], curl_start[0], curl_start[1])[::-1]
        body = np.vstack([cpts, body])
    return body


# ============================================================================
# الشبكة: منع التداخل والبقاء داخل الشكل
# ============================================================================
class Canvas:
    def __init__(self, region, margin=2.0):
        self.region = [np.array(r) for r in region]
        allp = np.vstack(self.region)
        self.x0, self.y0 = allp.min(0) - 5
        self.x1, self.y1 = allp.max(0) + 5
        self.W = int((self.x1 - self.x0) / GRID) + 1
        self.H = int((self.y1 - self.y0) / GRID) + 1
        xs = self.x0 + (np.arange(self.W) + 0.5) * GRID
        ys = self.y0 + (np.arange(self.H) + 0.5) * GRID
        X, Y = np.meshgrid(xs, ys)
        inside = np.zeros(X.shape, bool)
        for r in self.region:   # even-odd
            xa, ya = r[:, 0], r[:, 1]
            xb, yb = np.roll(xa, -1), np.roll(ya, -1)
            for k in range(len(r)):
                if ya[k] == yb[k]:
                    continue
                c = ((ya[k] > Y) != (yb[k] > Y)) & (X < (xb[k] - xa[k]) * (Y - ya[k]) / (yb[k] - ya[k]) + xa[k])
                inside ^= c
        from scipy import ndimage
        self.inside = ndimage.binary_erosion(inside, iterations=int(margin / GRID))
        self.occ = np.zeros_like(inside)
        self.area = self.inside.sum()

    def cells(self, segs, pad=1):
        P = []
        for s in segs:
            if len(s) < 2:
                P.append(s)
                continue
            a, b = s[:-1], s[1:]
            L = np.hypot(*(b - a).T)
            n = np.maximum(1, (L / 0.7).astype(int))
            idx = np.repeat(np.arange(len(a)), n)
            t = (np.arange(n.sum()) - np.repeat(np.cumsum(n) - n, n)) / np.repeat(n, n)
            P.append(a[idx] + (b[idx] - a[idx]) * t[:, None])
            P.append(s[-1:])
        P = np.vstack(P)
        ix = ((P[:, 0] - self.x0) / GRID).astype(int)
        iy = ((P[:, 1] - self.y0) / GRID).astype(int)
        a, b = iy.min() - pad, iy.max() + pad + 1
        c, d = ix.min() - pad, ix.max() + pad + 1
        if a < 0 or c < 0 or b > self.H or d > self.W:
            return None
        m = np.zeros((b - a, d - c), bool)
        m[iy - a, ix - c] = True
        if pad:
            from scipy import ndimage
            m = ndimage.binary_dilation(m, iterations=pad)
        return (slice(a, b), slice(c, d), m)

    def fits(self, cm, check_inside=True):
        if cm is None:
            return False
        sy, sx, m = cm
        if (m & self.occ[sy, sx]).any():
            return False
        if check_inside and (m & ~self.inside[sy, sx]).any():
            return False
        return True

    def take(self, cm):
        if cm is not None:
            sy, sx, m = cm
            self.occ[sy, sx] |= m

    def coverage(self):
        return (self.occ & self.inside).sum() / max(self.area, 1)


# ============================================================================
# الزخارف
# ============================================================================
def motif_axis(m):
    pts = np.vstack([p for _, p in m['pieces']])
    c = np.cov(pts.T)
    w, v = np.linalg.eigh(c)
    a = v[:, 1]
    return math.atan2(a[1], a[0])


def place_motif(m, x, y, angle=0.0, scale=1.0, mirror=False):
    out = []
    c, s = math.cos(angle), math.sin(angle)
    R = np.array([[c, -s], [s, c]]) * scale
    for _, p in m['pieces']:
        q = p @ R.T
        if mirror:
            q[:, 0] = -q[:, 0]
        out.append(q + (x, y))
    return out


class Pool:
    def __init__(self, motifs, part, rng, only_src=None, weights=None):
        ms = [m for m in motifs if m.get('clean') and m['n'] >= 40]
        if only_src:
            sel = [m for m in ms if m['src'].lower() == only_src.lower()]
            ms = sel or ms
        self.same = [m for m in ms if m['part'] == part]
        self.all = ms
        self.rng = rng
        self.weights = weights or {'flower': 3, 'leaf': 4, 'dot': 2, 'swirl': 1, 'cluster': 0.5}

    def kind(self):
        ks = list(self.weights)
        return self.rng.choices(ks, [self.weights[k] for k in ks])[0]

    def pick(self, kind, size, center=None):
        for pool in (self.same, self.all):
            c = [m for m in pool if (kind is None or m['kind'] == kind)
                 and 0.6 * size <= max(m['w'], m['h']) <= 1.6 * size
                 and (center is None or m['center'] == center)]
            if c:
                return self.rng.choice(c)
        return None


# ============================================================================
# القوالب (بنسبة عرض = 1، الأصل أعلى الوسط، Y للأعلى، النصف الأيمن فقط)
# ============================================================================
def template(part, W, H):
    """يعيد: المنطقة (كامل)، الأغصان (النصف الأيمن)، مواقع مقترحة، خطوط ثابتة كاملة."""
    S = W
    vines, anchors, solids, region = [], [], [], None
    if part == 'neck':
        h = H / S
        op_w, op_d = 0.30, 0.50 * h
        t = np.linspace(0, math.pi / 2, 40)
        neck_r = np.c_[op_w * np.cos(t), -op_d * np.sin(t)]          # فتحة الرقبة (نصف أيمن)
        outer_r = np.array([(0.5, 0), (0.5, -0.30 * h), (0.36, -0.62 * h), (0.15, -0.88 * h), (0, -h)])
        neck_full = np.vstack([neck_r * (-1, 1), neck_r[::-1][1:]])          # من اليسار للأسفل ثم لليمين
        outer = np.vstack([outer_r * (-1, 1), outer_r[::-1][1:]])
        region = [outer * S, neck_full * S]
        # حد الرقبة ساتان
        solids.append(('satin', neck_full * S, 0.012 * S))
        vines += [
            ([(0.45, -0.03 * h), (0.46, -0.25 * h), (0.36, -0.52 * h), (0.20, -0.75 * h), (0.07, -0.90 * h)], 0.013, (0.035, -1), (0.03, 1)),
            ([(0.36, -0.04 * h), (0.37, -0.30 * h), (0.28, -0.55 * h), (0.12, -0.66 * h)], 0.010, (0.03, 1), None),
            ([(0.42, -0.40 * h), (0.47, -0.50 * h), (0.46, -0.58 * h)], 0.008, (0.025, -1), None),
            ([(0.30, -0.66 * h), (0.33, -0.76 * h), (0.30, -0.83 * h)], 0.008, (0.022, 1), None),
        ]
        anchors += [((0.0, -0.80 * h), 'center', 0.16), ((0.42, -0.14 * h), 'flower', 0.09),
                    ((0.30, -0.42 * h), 'flower', 0.11), ((0.18, -0.64 * h), 'flower', 0.09),
                    ((0.0, -0.58 * h), 'center', 0.08)]
    elif part == 'sleeve':
        h = H / S
        region = [np.array([(-0.5, -h), (0.5, -h), (0.36, -0.55 * h), (0.12, -0.05 * h), (0, 0), (-0.12, -0.05 * h),
                            (-0.36, -0.55 * h)]) * S]
        bar = 0.018
        solids.append(('bar', np.array([(-0.48, -h), (0.48, -h), (0.48, -h + bar), (-0.48, -h + bar)]) * S, 0))
        # إطار القطرة في الوسط
        tt = np.linspace(0, math.pi, 50)
        drop = np.c_[0.14 * np.sin(tt) * np.sin(tt / 2) ** 0.3, -0.62 * h + 0.42 * h * np.cos(tt) * 0.5 - 0.02 * h]
        solids.append(('satin', np.vstack([drop[::-1] * (-1, 1), drop[1:]]) * S, 0.012 * S))
        vines += [
            ([(0.04, -h + bar), (0.12, -0.88 * h), (0.20, -0.70 * h), (0.22, -0.52 * h)], 0.012, (0.04, 1), None),
            ([(0.16, -h + bar), (0.30, -0.92 * h), (0.38, -0.80 * h)], 0.010, (0.035, 1), None),
            ([(0.10, -0.40 * h), (0.10, -0.25 * h), (0.06, -0.12 * h)], 0.008, (0.02, -1), None),
        ]
        anchors += [((0.0, -0.62 * h), 'center', 0.10), ((0.0, -0.10 * h), 'flower', 0.06),
                    ((0.30, -0.60 * h), 'flower', 0.07), ((0.42, -0.88 * h), 'flower', 0.06)]
    elif part == 'back':
        h = H / S
        t = np.linspace(0, 2 * math.pi, 120, endpoint=False)
        shield = np.c_[0.5 * np.sin(t), -h / 2 + (h / 2) * np.cos(t) * (1 - 0.12 * np.sin(t / 2) ** 4)]
        region = [shield * S]
        ring_t = np.linspace(0, math.pi, 60)
        ring = np.c_[0.30 * np.sin(ring_t), -h / 2 + 0.30 * h * np.cos(ring_t)]
        solids.append(('satin', np.vstack([ring[::-1] * (-1, 1), ring[1:]]) * S, 0.010 * S))
        vines += [
            ([(0.05, -0.08 * h), (0.25, -0.12 * h), (0.40, -0.28 * h), (0.42, -0.50 * h)], 0.012, (0.04, -1), None),
            ([(0.05, -0.92 * h), (0.25, -0.88 * h), (0.40, -0.72 * h)], 0.012, (0.04, 1), None),
            ([(0.30, -0.50 * h), (0.38, -0.40 * h)], 0.008, (0.025, 1), None),
        ]
        anchors += [((0.0, -0.5 * h), 'center', 0.30), ((0.0, -0.10 * h), 'center', 0.10),
                    ((0.0, -0.90 * h), 'center', 0.10), ((0.36, -0.50 * h), 'flower', 0.10)]
    elif part == 'dfara':
        # وحدة تتكرر: نصمم وحدة واحدة ثم نكررها
        h = H / S
        region = [np.array([(-0.5, 0), (0.5, 0), (0.5, -h), (-0.5, -h)]) * S]
        vines += [
            ([(0.04, -0.15 * h), (0.25, -0.05 * h), (0.40, -0.12 * h)], 0.020, (0.06, -1), None),
            ([(0.03, -0.55 * h), (0.18, -0.45 * h), (0.30, -0.55 * h)], 0.014, (0.04, 1), None),
        ]
        anchors += [((0.0, -0.40 * h), 'center', 0.45), ((0.0, -0.85 * h), 'center', 0.18)]
    elif part == 'strip':
        # حافة الأمام (فتحة القفطان / الجنب): شريط عمودي — زخارف في المحور، يفصل بينها لفّات متناظرة
        h = H / S
        region = [np.array([(-0.5, 0), (0.5, 0), (0.5, -h), (-0.5, -h)]) * S]
        n = max(2, round(h / 1.15))
        u = h / n
        for i in range(n):
            y0 = -i * u
            anchors.append(((0.0, y0 - 0.5 * u), 'center', 0.50))
            vines.append(([(0.06, y0 - 0.02 * u), (0.30, y0 - 0.12 * u), (0.40, y0 - 0.32 * u), (0.22, y0 - 0.48 * u)],
                          0.035, (0.09, 1), None))
        anchors.append(((0.0, -h + 0.06 * u), 'flower', 0.22))
    return region, vines, anchors, solids


DEFAULT_SIZE = {'neck': (380, 450), 'sleeve': (290, 210), 'back': (470, 470), 'dfara': (990, 470), 'trousers': (300, 200),
                'strip': (120, 600)}


# ============================================================================
# التركيب
# ============================================================================
def compose(lib, part='neck', width=None, height=None, seed=None, density=0.45, weights=None,
            only_src=None, color='#b91c1c', accent=None, guides=True, progress=None):
    rng = random.Random(seed)
    st = lib.part_stats(part) if lib else None
    dw, dh = DEFAULT_SIZE.get(part, (300, 300))
    if st:
        dw, dh = st['w'], st['h']
    if width and not height:
        height = width * dh / dw
    if height and not width:
        width = height * dw / dh
    W, H = width or dw, height or dh
    if part == 'trousers':
        part_t = 'sleeve'
    else:
        part_t = part

    repeat = 1
    if part_t == 'dfara':
        repeat = max(1, round(W / (H * 0.75)))
        unitW = W / repeat
        region, vines, anchors, solids = template('dfara', unitW, H)
        S = unitW
    else:
        region, vines, anchors, solids = template(part_t, W, H)
        S = W
    cv = Canvas(region)
    pool = Pool(lib.motifs if lib else [], part, rng, only_src, weights)
    objs_half, objs_center = [], []    # (segments, color)
    scale_hint = max(0.8, min(1.25, S / dw if part_t != 'dfara' else 1.0))

    # 1) الخطوط الثابتة (حد الرقبة، الشريط...)
    for kind, pts, w in solids:
        if kind == 'satin':
            segs = satin_path(pts, w, w)
            objs_center.append((segs, color))
            cv.take(cv.cells(segs, pad=2))
        else:
            objs_center.append((('fill', pts), color))
            cv.take(cv.cells([np.vstack([pts, pts[:1]])], pad=3))
    # 2) الأغصان واللفّات
    for ctrl, w, ce, cs in vines:
        ctrl = [(x * S, y * S) for x, y in ctrl]
        jit = [(x + rng.uniform(-0.01, 0.01) * S, y + rng.uniform(-0.01, 0.01) * S) for x, y in ctrl]
        ce2 = (ce[0] * S * rng.uniform(0.85, 1.15), ce[1]) if ce else None
        cs2 = (cs[0] * S * rng.uniform(0.85, 1.15), cs[1]) if cs else None
        w = min(w * VINE_W, 10.0 / S)   # Wilcom: عرض الساتان ≤ 10 مم
        m = None
        for attempt in range(6):   # إن خرج الغصن عن حدود القطعة نقرّبه للداخل ونصغّر لفّته
            path = vine(jit, w * S, ce2, cs2)
            segs = satin_path(path, w * S, max(0.8, w * S * 0.25))
            m = cv.cells(segs, pad=2)
            if m is not None and not (m[2] & ~cv.inside[m[0], m[1]]).any():
                break
            jit = [(x * 0.94, y) for x, y in jit]
            ce2 = (ce2[0] * 0.85, ce2[1]) if ce2 else None
            cs2 = (cs2[0] * 0.85, cs2[1]) if cs2 else None
            m = None
        if m is None:
            continue
        cv.take(m)
        objs_half.append((segs, color))
        # أوراق على طول الغصن
        L = len(path)
        for k in range(rng.randint(1, 3)):
            i = rng.randint(int(L * 0.15), int(L * 0.7)) if L > 10 else 0
            p, tg = path[i], path[min(L - 1, i + 1)] - path[max(0, i - 1)]
            nr = np.array([-tg[1], tg[0]]) / (np.linalg.norm(tg) + 1e-9) * rng.choice([-1, 1])
            mot = pool.pick('leaf', 0.06 * S * scale_hint)
            if not mot:
                continue
            sz = max(mot['w'], mot['h'])
            sc = max(0.8, min(1.25, 0.06 * S / sz))
            ang = math.atan2(nr[1], nr[0]) - motif_axis(mot)
            pos = p + nr * (sz * sc / 2 + w * S)
            segs2 = place_motif(mot, pos[0], pos[1], ang, sc)
            m2 = cv.cells(segs2)
            if cv.fits(m2):
                cv.take(m2)
                objs_half.append((segs2, color))
    # 3) المواقع المقترحة (الوسط + ورود)
    for (x, y), kind, size in anchors:
        x, y, target = x * S, y * S, size * S
        for _ in range(12):
            if kind == 'center':
                mot = pool.pick(None, target, center=True) or pool.pick('flower', target)
            else:
                mot = pool.pick(kind, target)
            if not mot:
                break
            sz = max(mot['w'], mot['h'])
            sc = max(0.75, min(1.3, target / sz))
            ang = 0.0 if kind == 'center' else rng.uniform(0, 2 * math.pi)
            segs = place_motif(mot, x, y, ang, sc)
            m = cv.cells(segs)
            if cv.fits(m) and (kind == 'center' or min(p[:, 0].min() for p in segs) > 1.5):
                cv.take(m)
                (objs_center if kind == 'center' else objs_half).append((segs, accent or color))
                break
            target *= 0.9
    # 4) ملء الفراغات بزخارف من مكتبتك
    tries = 0
    xs = np.where(cv.inside.any(0))[0]
    ys = np.where(cv.inside.any(1))[0]
    big_first = 0
    while cv.coverage() < density and tries < 3000:
        tries += 1
        if progress and tries % 200 == 0:
            progress(tries)
        kind = pool.kind()
        # في البداية زخارف أكبر، ثم أصغر لملء الفراغات الصغيرة
        stage = min(1.0, tries / 1500)
        lo, hi = (0.08, 0.16) if stage < 0.4 else ((0.05, 0.11) if stage < 0.8 else (0.025, 0.06))
        target = rng.uniform(lo, hi) * S * (1.5 if kind == 'cluster' else 1)
        mot = pool.pick(kind, target)
        if not mot:
            continue
        cx = cv.x0 + (rng.choice(xs) + 0.5) * GRID
        cy = cv.y0 + (rng.choice(ys) + 0.5) * GRID
        if cx < 2 or not cv.inside[int((cy - cv.y0) / GRID), int((cx - cv.x0) / GRID)]:
            continue
        sz = max(mot['w'], mot['h'])
        sc = max(0.8, min(1.25, target / sz))
        segs = place_motif(mot, cx, cy, rng.uniform(0, 2 * math.pi), sc)
        if min(p[:, 0].min() for p in segs) < 1.5:
            continue
        m = cv.cells(segs)
        if not cv.fits(m):
            continue
        # النسخة المعكوسة يجب أن لا تتداخل أيضاً
        mm = cv.cells([s * (-1, 1) for s in segs])
        if cv.fits(mm, check_inside=False):
            cv.take(m)
            cv.take(mm)
            fl = accent if (accent and mot['kind'] == 'flower') else color
            objs_half.append((segs, fl))

    # 5) التناظر: نعكس النصف الأيمن
    objs = list(objs_center)
    for segs, col in objs_half:
        objs.append((segs, col))
        if isinstance(segs, tuple):
            continue
        objs.append(([s * (-1, 1) for s in segs], col))
    # تكرار الوحدة (للضفيرة)
    if repeat > 1:
        rep = []
        for k in range(repeat):
            dx = (k - (repeat - 1) / 2) * S
            for segs, col in objs:
                if isinstance(segs, tuple):
                    rep.append((('fill', segs[1] + (dx, 0)), col))
                else:
                    rep.append(([s + (dx, 0) for s in segs], col))
        objs = rep
    return build(objs, color, guides), {'W': W, 'H': H, 'repeat': repeat, 'coverage': cv.coverage()}


def merge_short(s, min_len=2.0, tol=0.25):
    """يدمج الغرز القصيرة في الأجزاء المستقيمة تقريباً: تُحذف النقطة إن كانت أقرب من min_len للنقطة السابقة
    وتنحرف أقل من tol مم عن الخط الواصل بين السابقة والتالية (الشكل لا يتغير، الساتان والزوايا تبقى)."""
    if len(s) < 3:
        return s
    out = [s[0]]
    for i in range(1, len(s) - 1):
        a, q, b = out[-1], s[i], s[i + 1]
        if np.hypot(*(q - a)) < min_len:
            ab = b - a
            n = np.hypot(*ab)
            dev = abs(ab[0] * (q - a)[1] - ab[1] * (q - a)[0]) / n if n > 1e-9 else np.hypot(*(q - a))
            if dev < tol and n < 7.0:       # لا نصنع غرزة أطول من 7 مم
                continue
        out.append(q)
    out.append(s[-1])
    return np.array(out)


def drop_crumbs(segs, ppm=2.0, min_px=40):
    """يحذف القطع الصغيرة المعزولة (< ≈10 مم²) — نفس مقياس الحَكَم (quality.broken_pieces):
    ملفات المستخدم الأصلية فيها 0 منها، وهي بقايا زخارف مقطوعة عند حافة القالب أو خلية التبديل."""
    if len(segs) < 2:
        return segs
    from scipy import ndimage
    P = np.vstack(segs)
    lo, hi = P.min(0), P.max(0)
    W, H = int((hi[0] - lo[0]) * ppm) + 4, int((hi[1] - lo[1]) * ppm) + 4
    if W * H > 25_000_000:
        k = (W * H / 25_000_000) ** 0.5
        ppm, min_px = ppm / k, max(8, int(min_px / k / k))
        W, H = int((hi[0] - lo[0]) * ppm) + 4, int((hi[1] - lo[1]) * ppm) + 4
    # نجرّب 4 إزاحات للشبكة: قطعة تلمس جارتها بنصف بكسل قد تُعدّ منفصلة عند الحَكَم حسب التقريب
    xs, ys, firsts = [], [], []
    k0 = 0
    for s in segs:
        d = np.hypot(*np.diff(s, axis=0).T)
        t = np.concatenate([[0.0], np.cumsum(d)])
        u = np.linspace(0, t[-1], max(2, int(t[-1] * ppm * 1.5) + 2))
        xs.append((np.interp(u, t, s[:, 0]) - lo[0]) * ppm + 1)
        ys.append((np.interp(u, t, s[:, 1]) - lo[1]) * ppm + 1)
        firsts.append(k0)
        k0 += len(u)
    X, Y, firsts = np.concatenate(xs), np.concatenate(ys), np.array(firsts)
    small = np.zeros(len(segs), bool)
    for ox, oy in ((0, 0), (0.5, 0), (0, 0.5), (0.5, 0.5)):
        m = np.zeros((H + 1, W + 1), bool)
        px, py = (X + ox).astype(np.int64), (Y + oy).astype(np.int64)
        m[py, px] = True
        lab, n = ndimage.label(m, structure=np.ones((3, 3)))
        sz = np.bincount(lab.ravel(), minlength=n + 1)
        small |= sz[lab[py[firsts], px[firsts]]] < min_px
    return [s for s, f in zip(segs, small) if not f]


def sew_connected(pat, segs, cur, join=1.0, bridge=None, max_travel=150.0, spacing=0.9, direct=2.0):
    """يخيط المقاطع كمسار شبه متصل (مثل ملفات المستخدم: الفتلة الأصلية مسار واحد، وبين الزخارف المنفصلة
    غرز مشي مباشرة 3–7 مم لا قص). رسم بياني: نقاط المقاطع (مكثّفة كل 0.5 مم)، وصلات على طول المقطع وبين
    النقاط الأقرب من join مم (خطوط متلامسة)، وجسر واحد لكل جزأين منفصلين أقرب من bridge مم.
    بين مقطع وآخر تمشي الإبرة على أقصر طريق في هذا الرسم (فوق الخطوط نفسها) بدل القفز ثم القص."""
    from scipy.spatial import cKDTree
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components, dijkstra
    bridge = bridge or getattr(pat, 'hop_max', 6.0) or 6.0
    dense, first, last = [], [], []
    n = 0
    for s in segs:
        d = np.hypot(*np.diff(s, axis=0).T)
        t = np.concatenate([[0.0], np.cumsum(d)])
        u = np.linspace(0, t[-1], max(2, int(np.ceil(t[-1] / spacing)) + 1))
        q = np.c_[np.interp(u, t, s[:, 0]), np.interp(u, t, s[:, 1])]
        dense.append(q)
        first.append(n)
        n += len(q)
        last.append(n - 1)
    P = np.vstack(dense)
    first, last = np.array(first), np.array(last)
    along = np.ones(n - 1, bool)
    along[last[:-1]] = False
    i0 = np.arange(n - 1)[along]
    tree = cKDTree(P)
    pr = tree.query_pairs(join, output_type='ndarray')
    I = np.concatenate([i0, pr[:, 0]])
    J = np.concatenate([i0 + 1, pr[:, 1]])
    _, comp = connected_components(coo_matrix((np.ones(len(I)), (I, J)), shape=(n, n)), directed=False)
    # جسور: لكل زوج أجزاء متجاورين أقصر وصلة (من نقاط كل 2 مم تقريباً)
    # نقطة واحدة لكل (خلية 1.5 مم، جزء): أقرب 24 جاراً لنقطة داخل ساتان كثيف كلها من نفس الجزء، فكان الجزء
    # المجاور على بعد 3–6 مم لا يُرى أبداً ← قفزة طويلة + قص (≈ 4 قص/1000 غرزة في التصميم الجديد كلياً)
    cell = np.floor(P / 1.5).astype(np.int64)
    key0 = (cell[:, 0] - cell[:, 0].min()) * (cell[:, 1].max() - cell[:, 1].min() + 1) + (cell[:, 1] - cell[:, 1].min())
    _, sub = np.unique(np.c_[key0, comp], axis=0, return_index=True)
    pr2 = cKDTree(P[sub]).query_pairs(bridge, output_type='ndarray')
    a_, b_ = sub[pr2[:, 0]], sub[pr2[:, 1]]
    dd = np.hypot(*(P[a_] - P[b_]).T)
    diff = comp[a_] != comp[b_]
    a_, b_, dd = a_[diff], b_[diff], dd[diff]
    if len(a_):
        ca, cb = np.minimum(comp[a_], comp[b_]), np.maximum(comp[a_], comp[b_])
        key = ca.astype(np.int64) * (comp.max() + 1) + cb
        o = np.lexsort((dd, key))
        keep = o[np.r_[True, key[o][1:] != key[o][:-1]]]
        a_, b_, dd = a_[keep], b_[keep], dd[keep]
    I = np.concatenate([I, a_])
    J = np.concatenate([J, b_])
    w = np.hypot(*(P[I] - P[J]).T)
    w[len(w) - len(a_):] = w[len(w) - len(a_):] * 3 + 4       # الجسر مكلف: نفضّل المشي على الخطوط
    G = coo_matrix((np.r_[w, w] + 1e-3, (np.r_[I, J], np.r_[J, I])), shape=(n, n)).tocsr()   # متناظر مرة واحدة
    _, gcomp = connected_components(G, directed=True, connection='weak')
    scomp = gcomp[first]
    PF, PL = P[first], P[last]
    alive = np.ones(len(segs), bool)
    node = None
    for _ in range(len(segs)):
        path = None
        # الحالة الشائعة: مقطع باقٍ يلمس موضع الإبرة — نأخذه مباشرة بلا بحث
        da = np.where(alive, ((PF - cur) ** 2).sum(1), np.inf)
        db = np.where(alive, ((PL - cur) ** 2).sum(1), np.inf)
        i, j = int(da.argmin()), int(db.argmin())
        near = min(da[i], db[j]) <= direct * direct     # ≤ 2 مم: غرزة مباشرة (قوالبك فيها وصلات 3–7 مم)
        rev = db[j] < da[i]
        if rev:
            i = j
        if not near and node is not None and (alive & (scomp == gcomp[node])).any():
            # أقرب مقطع باقٍ على طول الخطوط (لا بخط مستقيم): ترتيب يشبه تتبّع الرسم فلا يحتاج مشياً طويلاً
            for lim in (12.0, max_travel):       # بحث صغير أولاً (أسرع بكثير)، ويتسع فقط عند الحاجة
                dist, pred = dijkstra(G, directed=True, indices=node, return_predecessors=True, limit=lim)
                da = np.where(alive, dist[first], np.inf)
                db = np.where(alive, dist[last], np.inf)
                if np.isfinite(min(da.min(), db.min())):
                    break
            i, j = int(da.argmin()), int(db.argmin())
            rev = db[j] < da[i]
            if rev:
                i = j
            start = last[i] if rev else first[i]
            if np.isfinite(min(da[i], db[i])):        # مقطع باقٍ فعلاً ويمكن بلوغه على الخطوط
                path, k = [start], start
                while k != node:
                    k = pred[k]
                    path.append(k)
                path = path[::-1]
        if path is None and not near:      # بداية، أو لا شيء قريب على الخطوط: أقرب مقطع بخط مستقيم (قفزة/قص)
            da = np.where(alive, ((PF - cur) ** 2).sum(1), np.inf)
            db = np.where(alive, ((PL - cur) ** 2).sum(1), np.inf)
            i, j = int(da.argmin()), int(db.argmin())
            rev = db[j] < da[i]
            if rev:
                i = j
        end = first[i] if rev else last[i]
        alive[i] = False
        if path is not None and len(path) > 1:
            Q = P[np.array(path)]
            cuts = np.where(np.hypot(*np.diff(Q, axis=0).T) > join * 1.01)[0] + 1   # جسور بين أجزاء: غرزة/قفزة قصيرة بلا قص
            for pi, piece in enumerate(np.split(Q, cuts)):
                if pi:
                    pat.move_to(*piece[0])
                if len(piece) < 2:
                    continue
                # غرز مشي متساوية ≈2.5 مم فوق الخطوط (لا غرزة أخيرة قصيرة: الخيط المعدني يحتاج ≥ 2 مم)
                t = np.r_[0.0, np.cumsum(np.hypot(*np.diff(piece, axis=0).T))]
                k = max(1, int(round(t[-1] / 2.5)))
                for u in np.linspace(0, t[-1], k + 1)[1:]:
                    pat.stitch(np.interp(u, t, piece[:, 0]), np.interp(u, t, piece[:, 1]))
        s = segs[i][::-1] if rev else segs[i]
        pat.move_to(*s[0])
        for q in s[1:]:
            pat.stitch(*q)
        cur = np.array(pat.pos)
        node = end
    return cur


def build(objs, main_color, guides=True, hop_max=6.0, min_stitch=2.0):
    """min_stitch: دمج الغرز القصيرة في الأجزاء المستقيمة (None للفتلة: غرز التثبيت القصيرة جزء من التقنية)."""
    pat = eng.Pattern()
    pat.hop_max = hop_max      # < 8 مم (قاعدة الخيط المعلّق) وقفزة DST واحدة < 12.1 مم
    # ترتيب الألوان: الرئيسي أولاً، ثم الثانوي
    allp = []
    for segs, _ in objs:
        if isinstance(segs, tuple):
            allp.append(segs[1])
        else:
            allp.extend(segs)
    P = np.vstack(allp)
    x0, y0 = P.min(0)
    x1, y1 = P.max(0)
    if guides:   # إطار + خط الوسط مثل ملفاتك (لون أول منفصل)
        # إن كان التصميم بالذهبي نفسه يُعطى الإطار أصفر آخر، وإلا اندمج اللونان ولا تتوقف الماكينة بعد الإطار
        used = {c for _, c in objs}
        pat.set_color('#c9a227' if '#c9a227' not in used else '#f0d000')
        g = 8
        frame = [(x0 - g, y1 + g), (x1 + g, y1 + g), (x1 + g, y0 - g), (x0 - g, y0 - g), (x0 - g, y1 + g)]
        pat.move_to(*frame[0])
        for p in eng.resample(frame, 4.0, closed=False)[1:]:
            pat.stitch(*p)
        pat.move_to((x0 + x1) / 2, y1 + g)
        for p in eng.resample([((x0 + x1) / 2, y1 + g), ((x0 + x1) / 2, y0 - g)], 4.0, closed=False)[1:]:
            pat.stitch(*p)
    colors = []
    for _, c in objs:
        if c not in colors:
            colors.append(c)
    for col in colors:
        group = [o for o in objs if o[1] == col]
        pat.set_color(col)
        # ترتيب المقاطع كلها (لا كل زخرفة وحدها) بأقرب جار، مع جواز عكس اتجاه المقطع:
        # الفجوات تصغر فتصير قفزات قصيرة بدون قص بدل قص عند كل قطعة
        cur = np.array([0.0, y1])
        fills = [o[0] for o in group if isinstance(o[0], tuple)]
        segs = [np.asarray(s, float) for o in group if not isinstance(o[0], tuple) for s in o[0] if len(s) >= 2]
        # مقاطع أقصر من 0.6 مم تُحذف عند الكتابة (غرز < 0.3 مم) فتلتصق قفزتان حولها وتطولان
        segs = [s for s in segs if np.hypot(*np.diff(s, axis=0).T).sum() >= 0.6]
        if min_stitch:
            segs = [merge_short(s, min_stitch) for s in segs]
        segs = drop_crumbs(segs)
        for f in fills:
            eng.fill_rings(pat, [[tuple(p) for p in f[1]]], angle=90, spacing=0.4, underlay=False)
            cur = np.array(pat.pos)
        if segs:
            sew_connected(pat, segs, cur)
    pat.finish()
    return pat
