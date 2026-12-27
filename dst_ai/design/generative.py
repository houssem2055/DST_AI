"""تصميم جديد كلياً — لا قالب ولا زخرفة من ملفاتك ولا من أي نموذج مدرَّب.

كل شيء يُرسم رياضياً من رقم التصميم (seed):
  * الهيكل: أغصان تنمو عشوائياً داخل شكل القطعة (الرقبة/الكم/الظهر/الضفيرة) — تنحني وتتفرع وتنتهي بلفّة
    أو وردة، ثم يُعكس النصف الأيمن (تناظر تام كما في الكاراكو).
  * الزخارف: وردة بتلات (5–8)، وردة مزدوجة، توليب، ورقة، بُطة (paisley/boteh)، لفّة، برعم، نقطة —
    كلها ساتان منحني بعرض متغير (بتلة أعرض في الوسط، غصن يرقّ في طرفه).
شكل القطعة نفسه (حدود الرقبة، الكم…) هندسي عام من composer.template. الخياطة والترتيب والفحص
مثل باقي البرنامج (composer.build ← sew_connected، ثم الحَكَم وفحص الدقة).
"""
import math
import random

import numpy as np

from dst_ai.design import composer as C
from dst_ai.engine import embroidery_engine as eng

MAX_SATIN = 6.8        # مم: rules.SATIN_SPLIT = 7 — الأعرض يُقسم في الوسط فيفسد الشكل


# ----------------------------------------------------------------------------
# ساتان بعرض متغير
# ----------------------------------------------------------------------------
def satin(path, width, density=0.42):
    """width: رقم أو دالة t∈[0,1] ← عرض (مم). يعيد [تبطين، زقزاق]."""
    path = np.asarray(path, float)
    if len(path) < 2 or np.hypot(*np.diff(path, axis=0).T).sum() < 1.0:
        return []
    pts = np.array(eng.resample([tuple(p) for p in path], density, closed=False))
    n = len(pts)
    if n < 3:
        return []
    under = np.array(eng.resample([tuple(p) for p in path], 2.0, closed=False))
    wf = width if callable(width) else (lambda t, w=width: w)
    zz = np.empty((n, 2))
    for i in range(n):
        a, b = pts[max(0, i - 1)], pts[min(n - 1, i + 1)]
        tg = b - a
        tg /= (np.linalg.norm(tg) + 1e-9)
        nr = np.array([-tg[1], tg[0]])
        w = min(MAX_SATIN, max(0.35, wf(i / (n - 1))))
        zz[i] = pts[i] + nr * (1 if i % 2 == 0 else -1) * w / 2
    return [under, zz] if len(under) >= 2 else [zz]


def bezier(p0, p1, p2, n=40):
    t = np.linspace(0, 1, n)[:, None]
    return (1 - t) ** 2 * p0 + 2 * (1 - t) * t * p1 + t ** 2 * p2


def rot(segs, ang, x, y, s=1.0):
    c, si = math.cos(ang), math.sin(ang)
    R = np.array([[c, -si], [si, c]]) * s
    return [p @ R.T + (x, y) for p in segs]


# ----------------------------------------------------------------------------
# الزخارف (إحداثيات محلية، الأصل في المركز أو القاعدة)
# ----------------------------------------------------------------------------
def leaf(L, W, bend=0.15, tip=0.8):
    """ورقة/بتلة من القاعدة (0,0) نحو +x."""
    mid = bezier(np.array([0.0, 0]), np.array([L / 2, bend * L]), np.array([L, 0.0]))
    return satin(mid, lambda t: W * math.sin(math.pi * t) ** tip)


def dot(r):
    """قرص ساتان: عرض دائري على خط قطره 2r."""
    line = np.array([(-r, 0.0), (r, 0.0)])
    return satin(line, lambda t: 2 * r * math.sqrt(max(0.0, 1 - (2 * t - 1) ** 2)), density=0.38)


def spiral(R, turns=1.4, w0=1.6, w1=0.6, side=1):
    a = np.linspace(0, 2 * math.pi * turns, max(30, int(18 * turns * R / 3)))
    r = R * (1 - 0.78 * a / a[-1])
    pts = np.c_[r * np.cos(side * a), r * np.sin(side * a)]
    return satin(pts, lambda t: w0 + (w1 - w0) * t)


def flower(r, n, rng, layers=1):
    """وردة بتلات منتظمة (بتلة أولى للأعلى ← متناظرة حول المحور العمودي)."""
    segs = []
    for layer in range(layers):
        rr = r * (1 - 0.32 * layer)
        off = (math.pi / n) * layer
        pl = rr * 0.74
        pw = min(MAX_SATIN, rr * (0.62 if n <= 6 else 0.5) * rng.uniform(0.9, 1.05), 2 * math.pi * rr * 0.55 / n)
        for k in range(n):
            a = math.pi / 2 + off + 2 * math.pi * k / n
            segs += rot(leaf(pl, pw, bend=0.0, tip=0.5), a, rr * 0.24 * math.cos(a), rr * 0.24 * math.sin(a))
    segs += dot(min(3.0, max(0.9, r * 0.24)))
    return segs


def tulip(r, rng):
    """توليب: ثلاث بتلات نحو الأعلى + قاعدة."""
    segs = rot(leaf(r * 1.1, min(MAX_SATIN, r * 0.55), bend=0.0, tip=0.7), math.pi / 2, 0, 0)
    for s in (-1, 1):
        segs += rot(leaf(r, min(MAX_SATIN, r * 0.45), bend=0.18 * s, tip=0.75), math.pi / 2 + s * 0.55, 0, 0)
    segs += dot(max(0.9, r * 0.18))
    return [p + (0, -r * 0.3) for p in segs]


def boteh(r, side=1):
    """بُطة (paisley): جسم دائري يلتف إلى ذيل رفيع."""
    a = np.linspace(0, 2 * math.pi * 1.05, 120)
    rad = r * (0.25 + 0.75 * (a / a[-1]) ** 0.6)
    pts = np.c_[rad * np.cos(side * a + math.pi), rad * np.sin(side * a + math.pi)]
    body = satin(pts[::-1], lambda t: min(MAX_SATIN, 0.6 + r * 0.32 * math.sin(math.pi * t) ** 0.8))
    return body + dot(max(0.8, r * 0.18))


def bud(r, rng):
    """برعم: قطرة نحو الأعلى + كأسان صغيرتان عند القاعدة."""
    segs = rot(leaf(r * 1.5, min(MAX_SATIN, r * 0.85), bend=0.0, tip=0.55), math.pi / 2, 0, -r * 0.6)
    for s in (-1, 1):
        segs += rot(leaf(r * 0.75, r * 0.3, bend=0.2 * s), math.pi / 2 + s * 1.0, 0, -r * 0.6)
    return segs


def pomegranate(r, rng):
    """رمانة: جسم دائري (حلقة ساتان) ببذور في الداخل وتاج من ثلاث ورقات في الأعلى."""
    t = np.linspace(-math.pi / 2, 1.5 * math.pi, 90)
    ring = np.c_[r * 0.62 * np.cos(t), -r * 0.12 + r * 0.62 * np.sin(t)]
    segs = satin(ring, min(MAX_SATIN, max(1.6, r * 0.2)))
    for k, (dx, dy) in enumerate([(0, -0.12), (-0.22, -0.28), (0.22, -0.28), (-0.2, 0.05), (0.2, 0.05)][:rng.choice([3, 5])]):
        segs += [p + (dx * r, dy * r) for p in dot(max(0.8, r * 0.09))]
    for a in (-0.45, 0.0, 0.45):
        segs += rot(leaf(r * 0.48, r * 0.2, bend=0.0, tip=0.6), math.pi / 2 + a, 0, r * 0.48)
    return segs


def carnation(r, rng):
    """قرنفل (مروحة): بتلات تنفتح للأعلى من كأس صغيرة."""
    n = rng.choice([5, 7])
    segs = []
    for k in range(n):
        a = math.pi / 2 + (k - (n - 1) / 2) * (1.9 / (n - 1))
        segs += rot(leaf(r * 1.05, min(MAX_SATIN, r * 0.42), bend=0.0, tip=0.5), a, 0, -r * 0.25)
    segs += rot(leaf(r * 0.55, min(MAX_SATIN, r * 0.5), bend=0.0, tip=0.7), -math.pi / 2, 0, -r * 0.2)
    return segs


_PRIORS_CACHE = None


def _prior(kind):
    global _PRIORS_CACHE
    if _PRIORS_CACHE is None:
        try:
            from dst_ai.ai import self_improve as SI
            _PRIORS_CACHE = SI.load_state().get('learned_priors') or {}
        except Exception:
            _PRIORS_CACHE = {}
    return _PRIORS_CACHE.get(kind) or {}


def motif(kind, size, rng):
    r = size / 2
    pr = _prior(kind)
    if kind == 'flower':
        n_pet = int(pr.get('petals', rng.choice([5, 6, 7, 8]))) if (pr.get('petals') and rng.random() < 0.6) else rng.choice([5, 6, 7, 8])
        lay = 1 if r < 6 else (int(pr.get('layers', 2)) if (pr.get('layers') and rng.random() < 0.6) else rng.choice([1, 2]))
        return flower(r, n_pet, rng, layers=lay)
    if kind == 'tulip':
        return tulip(r, rng)
    if kind == 'pomegranate':
        return pomegranate(r, rng)
    if kind == 'carnation':
        return carnation(r, rng)
    if kind == 'boteh':
        return boteh(r, rng.choice([-1, 1]))
    if kind == 'swirl':
        turns = float(pr.get('turns', rng.uniform(1.2, 1.8))) if (pr.get('turns') and rng.random() < 0.6) else rng.uniform(1.2, 1.8)
        return spiral(r, turns, min(2.4, 0.25 * r + 0.8), 0.6, rng.choice([-1, 1]))
    if kind == 'bud':
        return bud(r, rng)
    if kind == 'leaf':
        asp = float(pr.get('aspect', rng.uniform(0.32, 0.45))) if (pr.get('aspect') and rng.random() < 0.6) else rng.uniform(0.32, 0.45)
        return [p - (r, 0) for p in leaf(size, size * asp, rng.uniform(-0.2, 0.2))]
    return dot(min(r, 2.2))


# ----------------------------------------------------------------------------
# نمو الأغصان
# ----------------------------------------------------------------------------
class Grower:
    def __init__(self, cv, rng, S, objs, color, accent):
        self.cv, self.rng, self.S, self.objs = cv, rng, S, objs
        self.color, self.accent = color, accent
        self.tips = []                 # (نقطة، اتجاه، حجم) لأطراف تنتهي بوردة
        self.paths = []                # الأغصان المرسومة (لتعليق الغصينات عليها)

    def free(self, p, pad=2):
        cv = self.cv
        ix, iy = int((p[0] - cv.x0) / C.GRID), int((p[1] - cv.y0) / C.GRID)
        if not (pad <= ix < cv.W - pad and pad <= iy < cv.H - pad):
            return False
        win = (slice(iy - pad, iy + pad + 1), slice(ix - pad, ix + pad + 1))
        return bool(cv.inside[win].all()) and not cv.occ[win].any() and p[0] > 2.0

    def put(self, segs, color=None, pad=1, ignore=None):
        """ignore=(نقطة، نصف قطر): نقطة الاتصال بالغصن الأب لا تُحسب تداخلاً."""
        chk = segs
        if ignore is not None:
            q, r = np.asarray(ignore[0], float), ignore[1]
            chk = [s[np.hypot(*(s - q).T) > r] for s in segs]
            chk = [s for s in chk if len(s)]
            if not chk:
                return False
        m = self.cv.cells(chk, pad=pad)
        if not self.cv.fits(m):
            return False
        mm = self.cv.cells([s * (-1, 1) for s in chk], pad=pad)     # صورته المعكوسة أيضاً
        if not self.cv.fits(mm, check_inside=False):
            return False
        self.cv.take(self.cv.cells(segs, pad=pad) or m)
        self.cv.take(self.cv.cells([s * (-1, 1) for s in segs], pad=pad) or mm)
        self.objs.append((segs, color or self.color))
        return True

    def decorate(self, path, wf, depth, lo=0.12, hi=0.85, both=False):
        """أوراق متناوبة على طول الغصن (both=True: على الجهتين معاً — للكرمة الحدّية)."""
        rng = self.rng
        L = len(path)
        side = rng.choice([-1, 1])
        i = int(L * lo)
        while i < L * hi:
            p0, tg = path[i], path[min(L - 1, i + 2)] - path[max(0, i - 2)]
            ta = math.atan2(tg[1], tg[0])
            for sd in ((side, -side) if both else (side,)):
                for la in (ta + sd * rng.uniform(0.75, 1.05), ta + sd * 1.3):
                    ll = rng.uniform(9.0, 15.0) * (1 if depth == 0 else 0.85)
                    w = wf(i / L)
                    lf = rot(leaf(ll, ll * rng.uniform(0.40, 0.50), bend=-sd * rng.uniform(0.05, 0.18)), la,
                             *(p0 + (w * 0.45) * np.array([math.cos(la), math.sin(la)])))
                    if self.put(lf, pad=1, ignore=(p0, w + 2.0)):
                        break
            side = -side
            i += rng.randint(3, 6) if not both else rng.randint(5, 8)

    def border(self, path, w0):
        """كرمة حدّية تتبع حافة القطعة (موازية لحد الرقبة أو للإطار الخارجي) بأوراق على الجهتين."""
        path = np.asarray(path, float)
        pad = max(2, int(w0 / 2) + 1)
        ok = np.array([self.free(q, pad=pad) for q in path])
        best, cur = (0, 0), None
        for k, v in enumerate(np.r_[ok, False]):
            if v and cur is None:
                cur = k
            elif not v and cur is not None:
                if k - cur > best[1] - best[0]:
                    best = (cur, k)
                cur = None
        run = path[best[0]:best[1]]
        if len(run) < 2 or np.hypot(*np.diff(run, axis=0).T).sum() < 25:
            return False
        run = C.spline(run[::3] if len(run) > 9 else run, step=1.0)
        if self.rng.random() < 0.7:
            run = np.vstack([run, C.curl(run[-1], run[-1] - run[-2], self.rng.uniform(3, 5), self.rng.choice([-1, 1]), turns=1.2)])
        wf = lambda t: w0 * (0.75 + 0.25 * math.sin(math.pi * min(1.0, t * 1.1)))
        segs = satin(run, wf)
        if not segs or not self.put(segs, pad=1):
            return False
        L = len(run)
        self.paths.append((run, wf, 1, int(L * 0.85)))
        self.decorate(run, wf, 1, 0.06, 0.82, both=True)
        return True

    def stem(self, p, ang, length, w0, depth, attach=None):
        """غصن ينمو بانحناء ناعم (انحناء يتغير ببطء)؛ إن صادف عائقاً ينعطف تدريجياً أو يتوقف — بلا زوايا حادة."""
        rng, step = self.rng, 2.5
        pts, a, curv = [np.array(p, float)], ang, rng.uniform(-0.06, 0.06)
        for _ in range(int(length / step)):
            curv = max(-0.09, min(0.09, curv + rng.uniform(-0.025, 0.025)))
            ok = False
            for turn in (0.0, 0.12, -0.12, 0.25, -0.25):
                na = a + curv + turn
                d = np.array([math.cos(na), math.sin(na)])
                q = pts[-1] + step * d
                if self.free(q + (3.0 + w0 / 2) * d, pad=max(2, int(w0 / 2) + 1)) and self.free(q, pad=1):
                    a, ok = na, True
                    if turn:
                        curv = 0.5 * curv + 0.5 * turn       # يبقى منعطفاً بنعومة
                    pts.append(q)
                    break
            if not ok:
                break
        if len(pts) < 6:
            return False
        path = C.spline(pts[::2] + ([pts[-1]] if len(pts) % 2 == 0 else []), step=1.0)
        end_curl = rng.random() < 0.5
        if end_curl:
            cr = rng.uniform(2.5, 4.5) * (1 if depth == 0 else 0.75)
            path = np.vstack([path, C.curl(path[-1], path[-1] - path[-2], cr, rng.choice([-1, 1]), turns=1.2)])
        w1 = max(2.0, w0 * 0.55)
        wf = lambda t: w0 + (w1 - w0) * t
        segs = satin(path, wf)
        if not segs or not self.put(segs, pad=1, ignore=(attach, 4.0) if attach is not None else None):
            return False
        L = len(path)
        self.paths.append((path, wf, depth, L if not end_curl else int(L * 0.8)))
        if not end_curl:
            self.tips.append((path[-1], math.atan2(*(path[-1] - path[-4])[::-1]), w0))
        self.decorate(path, wf, depth, 0.12, 0.75 if end_curl else 0.85)
        # فروع
        if depth < 3:
            for _ in range(rng.randint(1, 3 if depth == 0 else 2) if depth < 2 else rng.randint(0, 1)):
                j = rng.randint(int(L * 0.2), max(int(L * 0.2) + 1, int(L * 0.7)))
                tg = path[min(L - 1, j + 2)] - path[max(0, j - 2)]
                ba = math.atan2(tg[1], tg[0]) + rng.choice([-1, 1]) * rng.uniform(0.55, 0.95)
                self.stem(path[j] + (wf(j / L) * 0.5 + 0.4) * np.array([math.cos(ba), math.sin(ba)]), ba,
                          length * rng.uniform(0.35, 0.6), max(2.6, wf(j / L) * 0.8), depth + 1, attach=path[j])
        return True

    def sprig(self, kinds, wts, size_rng):
        """غصين قصير يخرج من غصن موجود وينتهي بزخرفة — زخارف متصلة بالهيكل بدل نقاط متناثرة."""
        rng = self.rng
        if not self.paths:
            return False
        path, wf, depth, Lmax = rng.choice(self.paths)
        L = len(path)
        i = rng.randint(int(L * 0.08), max(int(L * 0.08) + 1, Lmax - 1))
        p0, tg = path[i], path[min(L - 1, i + 2)] - path[max(0, i - 2)]
        ta = math.atan2(tg[1], tg[0])
        side = rng.choice([-1, 1])
        a0 = ta + side * rng.uniform(0.5, 1.1)
        w = wf(i / L)
        ln = rng.uniform(4.0, 9.0)
        bend = side * rng.uniform(-0.25, 0.35)
        st0 = p0 + w * 0.45 * np.array([math.cos(a0), math.sin(a0)])
        end = st0 + ln * np.array([math.cos(a0 + bend), math.sin(a0 + bend)])
        ctl = st0 + ln * 0.55 * np.array([math.cos(a0), math.sin(a0)])
        stalk = bezier(st0, ctl, end, 20)
        ea = math.atan2(*(stalk[-1] - stalk[-3])[::-1])
        kind = rng.choices(kinds, wts)[0]
        sz = rng.uniform(*size_rng) * (0.7 if kind in ('dot', 'swirl') else 1)
        mot = motif(kind, sz, rng)
        if kind in ('tulip', 'bud', 'flower', 'carnation', 'pomegranate'):
            mot = rot(mot, ea - math.pi / 2, 0, 0)
            off = sz * (0.5 if kind == 'flower' else 0.35)
        elif kind == 'leaf':
            mot = rot([q + (sz / 2, 0) for q in mot], ea, 0, 0)
            off = 0.0
        else:
            mot = rot(mot, ea, 0, 0)
            off = sz * 0.5
        mot = [q + end + off * np.array([math.cos(ea), math.sin(ea)]) for q in mot]
        segs = satin(stalk, lambda t: max(1.6, min(w, 2.6) * (1 - 0.25 * t))) + mot
        col = self.accent if (self.accent and kind in ('flower', 'tulip', 'pomegranate', 'carnation')) else None
        return self.put(segs, col, pad=1, ignore=(p0, w + 2.0))


def _seeds(part, W, H, rng):
    """نقاط بداية الأغصان واتجاهاتها (النصف الأيمن)."""
    if part == 'neck':
        return [((rng.uniform(0.05, 0.12) * W, -rng.uniform(0.80, 0.88) * H), rng.uniform(0.6, 1.1)),
                ((rng.uniform(0.33, 0.40) * W, -rng.uniform(0.05, 0.10) * H), -rng.uniform(1.4, 1.8)),
                ((rng.uniform(0.15, 0.22) * W, -rng.uniform(0.55, 0.65) * H), rng.uniform(-0.3, 0.4))]
    if part in ('sleeve', 'strip'):
        return [((rng.uniform(0.04, 0.10) * W, -rng.uniform(0.88, 0.95) * H), rng.uniform(0.4, 0.9)),
                ((rng.uniform(0.15, 0.25) * W, -rng.uniform(0.88, 0.95) * H), rng.uniform(0.9, 1.4))]
    if part == 'back':
        return [((rng.uniform(0.04, 0.08) * W, -rng.uniform(0.10, 0.18) * H), rng.uniform(-0.4, 0.1)),
                ((rng.uniform(0.04, 0.08) * W, -rng.uniform(0.82, 0.90) * H), rng.uniform(-0.1, 0.4)),
                ((rng.uniform(0.25, 0.32) * W, -0.5 * H), rng.uniform(-0.8, 0.8))]
    return [((rng.uniform(0.04, 0.10) * W, -rng.uniform(0.80, 0.90) * H), rng.uniform(0.3, 0.8)),
            ((rng.uniform(0.04, 0.10) * W, -rng.uniform(0.10, 0.20) * H), -rng.uniform(0.3, 0.8))]


def _links(half, center, cv, color, reach=5.0, max_len=28.0, width=1.3):
    """يربط كل مجموعة زخارف منفصلة (أبعد من reach مم عن الباقي — مسافة تحتاج قصاً عند الخياطة) بأقرب نقطة من
    المجموعة الرئيسية بساق ساتان رفيعة لا تعبر زخرفة أخرى. يعيد عناصر جديدة (segs, color) للنصف الأيمن."""
    from scipy.spatial import cKDTree
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    items = [segs for segs, _ in half] + [segs for segs, _ in center]
    nh = len(half)
    pts, owner = [], []
    for k, segs in enumerate(items):
        q = np.vstack([np.asarray(s, float) for s in segs])
        q = q[::max(1, len(q) // 400)]
        pts.append(q)
        owner.append(np.full(len(q), k))
    if len(items) < 2:
        return []
    P, O = np.vstack(pts), np.concatenate(owner)
    tree = cKDTree(P)
    pr = tree.query_pairs(reach, output_type='ndarray')
    a, b = O[pr[:, 0]], O[pr[:, 1]]
    m = a != b
    n = len(items)
    _, grp = connected_components(coo_matrix((np.ones(m.sum()), (a[m], b[m])), shape=(n, n)), directed=False)

    def free(q):
        ix, iy = int((q[0] - cv.x0) / C.GRID), int((q[1] - cv.y0) / C.GRID)
        return 0 <= ix < cv.W and 0 <= iy < cv.H and cv.inside[iy, ix] and not cv.occ[iy, ix]
    out = []
    for _ in range(n):
        pts_per = np.array([len(pts[k]) for k in range(n)])
        gsize = np.bincount(grp, weights=pts_per)
        main = int(np.argmax(gsize))
        others = [g for g in np.unique(grp) if g != main]
        if not others:
            break
        mainP = P[grp[O] == main]
        mt = cKDTree(mainP)
        linked = False
        for g_ in sorted(others, key=lambda g_: -gsize[g_]):
            Q = P[grp[O] == g_]
            if not (np.isin(np.where(grp == g_)[0], np.arange(nh))).any():
                continue                                  # مجموعة من زخارف الوسط فقط: تبقى
            dd, ii = mt.query(Q, k=6, distance_upper_bound=max_len)
            cand = sorted((dd[r, c], r, ii[r, c]) for r in range(len(Q)) for c in range(dd.shape[1]) if np.isfinite(dd[r, c]))
            for d0, r, j in cand[:40]:
                p0, p1 = Q[r], mainP[j]
                if min(p0[0], p1[0]) < 1.0:
                    continue
                L = np.hypot(*(p1 - p0))
                t = np.linspace(0, 1, max(3, int(L / 0.8)))
                line = p0 + np.outer(t, p1 - p0)
                inner = line[(t * L > 2.6) & ((1 - t) * L > 2.6)]
                if len(inner) and not all(free(q) for q in inner):
                    continue
                segs = satin(line, lambda tt: width)
                if not segs:
                    continue
                out.append((segs, color))
                cv.take(cv.cells(segs, pad=0))
                grp[grp == g_] = main
                linked = True
                break
            if linked:
                break
        if not linked:
            break
    return out


def _offset_half(path, d, cv, closed):
    """مسار موازٍ لـ path على بعد d (نحو داخل القطعة)، النصف الأيمن فقط (x > 2) كقطعة متصلة."""
    pts = np.array(eng.resample([tuple(p) for p in path], 2.0, closed=closed))
    if len(pts) < 4:
        return None
    tg = np.roll(pts, -1, 0) - np.roll(pts, 1, 0)
    if not closed:
        tg[0], tg[-1] = pts[1] - pts[0], pts[-1] - pts[-2]
    nr = np.c_[-tg[:, 1], tg[:, 0]] / (np.hypot(tg[:, 0], tg[:, 1])[:, None] + 1e-9)

    def inside(q):
        ix, iy = ((q[:, 0] - cv.x0) / C.GRID).astype(int), ((q[:, 1] - cv.y0) / C.GRID).astype(int)
        ok = (ix >= 0) & (iy >= 0) & (ix < cv.W) & (iy < cv.H)
        r = np.zeros(len(q), bool)
        r[ok] = cv.inside[iy[ok], ix[ok]]
        return r
    a, b = pts + nr * d, pts - nr * d
    off = a if inside(a).mean() >= inside(b).mean() else b
    right = off[:, 0] > 2.0
    if closed:                                   # ندوّر المسار ليبدأ من نقطة على المحور
        k = int(np.argmin(right)) if not right.all() else 0
        off, right = np.roll(off, -k, 0), np.roll(right, -k)
    runs, cur = [], None
    for k, v in enumerate(np.r_[right, False]):
        if v and cur is None:
            cur = k
        elif not v and cur is not None:
            runs.append((cur, k))
            cur = None
    if not runs:
        return None
    a0, b0 = max(runs, key=lambda r: r[1] - r[0])
    return off[a0:b0]


def compose(part='neck', width=None, height=None, seed=None, density=0.55, color='#b91c1c', accent=None,
            guides=True, weights=None):
    rng = random.Random(seed)
    dw, dh = C.DEFAULT_SIZE.get(part, (300, 300))
    if width and not height:
        height = width * dh / dw
    if height and not width:
        width = height * dw / dh
    W, H = width or dw, height or dh
    part_t = 'sleeve' if part == 'trousers' else part
    repeat = 1
    if part_t == 'dfara':
        repeat = max(1, round(W / (H * 0.75)))
        W = W / repeat
    region, _, _, solids = C.template(part_t, W, H)
    cv = C.Canvas(region)
    half, center = [], []
    g = Grower(cv, rng, W, half, color, accent)

    # 1) الحدود العامة للقطعة (حد فتحة الرقبة…) — هندسة فقط
    for kind, pts, w in solids:
        segs = C.satin_path(pts, w, w) if kind == 'satin' else None
        if segs:
            center.append((segs, color))
            cv.take(cv.cells(segs, pad=2))
    # 2) زخرفة الوسط على المحور (وردة كبيرة متناظرة)
    ys = [y for y in np.linspace(-0.2 * H, -0.85 * H, 14)]
    rng.shuffle(ys)
    for y in ys[:4]:
        size = min(0.22 * W, 0.22 * H) * rng.uniform(0.8, 1.1)
        kind = rng.choice(['flower', 'flower', 'tulip', 'pomegranate', 'carnation'])
        segs = motif(kind, size, rng)
        segs = [p + (0, y) for p in segs]
        m = cv.cells(segs, pad=1)
        if cv.fits(m):
            cv.take(m)
            center.append((segs, accent or color))
            break
    # 2ب) كرمة حدّية موازية لحد الرقبة / للإطار الخارجي (تُعطي القطعة شكلها كما في الكاراكو)
    borders = []
    for kind, pts, w in solids:
        if kind == 'satin' and part_t == 'neck':
            borders.append((pts, False, rng.uniform(16, 20)))   # مكان للأوراق على الجهتين
    if part_t != 'strip':
        borders.append((np.vstack([region[0], region[0][:1]]), True, max(9.0, min(18.0, 0.05 * min(W, H)))))
    for pts, closed, d in borders:
        half_path = _offset_half(pts, d, cv, closed)
        if half_path is not None and rng.random() < 0.85:
            g.border(half_path, rng.uniform(3.0, 3.8))
    # 3) الأغصان
    for p, a in _seeds(part_t, W, H, rng):
        g.stem(p, a, rng.uniform(0.45, 0.8) * max(W, H) * 0.6, rng.uniform(4.2, 5.2), 0)
    tries = 0
    while not g.paths and tries < 40:                  # لم ينمُ أي غصن: بدايات عشوائية قرب المحور
        tries += 1
        q = (rng.uniform(0.05, 0.3) * W, -rng.uniform(0.1, 0.9) * H)
        if g.free(np.array(q), pad=2):
            g.stem(q, rng.uniform(-math.pi, math.pi), 0.4 * max(W, H), 2.2, 0)
    # أكبر فراغ فارغ في النصف الأيمن ← غصن جديد يبدأ منه (حتى لا تبقى مساحات كبيرة بلا هيكل)
    from scipy import ndimage
    xs_c = cv.x0 + (np.arange(cv.W) + 0.5) * C.GRID
    for _ in range(14):
        free = cv.inside & ~cv.occ & (xs_c[None, :] > 3.0)
        dist = ndimage.distance_transform_edt(free) * C.GRID
        iy, ix = np.unravel_index(int(np.argmax(dist)), dist.shape)
        if dist[iy, ix] < max(9.0, 0.035 * min(W, H)):
            break
        q = np.array([xs_c[ix], cv.y0 + (iy + 0.5) * C.GRID])
        if rng.random() < 0.35 and dist[iy, ix] > 14:             # فراغ كبير: زخرفة بارزة + غصن منها
            kind = rng.choice(['flower', 'pomegranate', 'carnation', 'boteh'])
            sz = min(2 * dist[iy, ix] * 0.7, 0.16 * min(W, H))
            if g.put(rot(motif(kind, sz, rng), 0, *q), accent if kind != 'boteh' else None):
                continue
        grown = False
        for _t in range(6):
            a0 = rng.uniform(-math.pi, math.pi)
            if g.stem(q, a0, rng.uniform(0.25, 0.45) * max(W, H), rng.uniform(3.6, 4.6), 1):
                grown = True
                break
        if not grown:
            cv.take(cv.cells([q[None, :]], pad=3))                 # لا يتسع لغصن: نعلّمه حتى ننتقل لغيره
    # فروع إضافية من الأغصان الموجودة حتى يملأ الهيكل القطعة (يبقى كل شيء متصلاً)
    tries = 0
    while cv.coverage() < density * 0.6 and tries < 300 and g.paths:
        tries += 1
        path, wf, depth, Lmax = rng.choice([pp for pp in g.paths if pp[2] < 2] or g.paths)
        L = len(path)
        j = rng.randint(int(L * 0.1), max(int(L * 0.1) + 1, Lmax - 1))
        tg = path[min(L - 1, j + 2)] - path[max(0, j - 2)]
        ba = math.atan2(tg[1], tg[0]) + rng.choice([-1, 1]) * rng.uniform(0.5, 1.0)
        g.stem(path[j] + (wf(j / L) * 0.5 + 0.4) * np.array([math.cos(ba), math.sin(ba)]), ba,
               rng.uniform(0.18, 0.4) * max(W, H), max(2.6, wf(j / L) * 0.85), depth + 1, attach=path[j])
    # 4) ورود في أطراف الأغصان
    for p, a, w0 in g.tips:
        size = rng.uniform(0.08, 0.13) * min(W, H) + 4
        kind = rng.choice(['flower', 'tulip', 'bud', 'boteh', 'pomegranate', 'carnation'])
        for shrink in (1.0, 0.8, 0.62):
            sz = size * shrink
            q = p + (sz / 2 + 0.5) * np.array([math.cos(a), math.sin(a)])
            segs = rot(motif(kind, sz, rng), a - math.pi / 2 if kind in ('tulip', 'bud', 'carnation', 'pomegranate') else 0, *q)
            if g.put(segs, accent if kind in ('flower', 'tulip', 'pomegranate', 'carnation') else None, ignore=(p, 3.0)):
                break
    # 5) ملء الفراغات بزخارف مرسومة
    ws = {'flower': 3, 'leaf': 2.5, 'swirl': 1.5, 'dot': 0.8, 'boteh': 1.5, 'bud': 1.5, 'tulip': 1, 'pomegranate': 0.8, 'carnation': 1}
    for k, v in (weights or {}).items():
        if k in ws:
            ws[k] = ws[k] * (v / 3.0 if v else 0)
        elif k == 'cluster' and v:
            ws['bud'] *= v / 3.0
    kinds, wts = zip(*[(k, v) for k, v in ws.items() if v > 0]) if any(ws.values()) else (('dot',), (1,))
    tries = 0
    while cv.coverage() < density * 0.92 and tries < 3500:      # غصينات بزخارف معلّقة على الأغصان
        tries += 1
        stage = tries / 3500
        sr = (0.05, 0.085) if stage < 0.5 else (0.035, 0.06)
        g.sprig(kinds, wts, (sr[0] * min(W, H) + 3, sr[1] * min(W, H) + 4))
    xs = np.where(cv.inside.any(0))[0]
    yi = np.where(cv.inside.any(1))[0]
    tries = placed = 0
    while cv.coverage() < density and tries < 2000 and placed < 10:  # قليل من النقاط/اللفّات الحرة للفراغات
        tries += 1
        kind = rng.choice(['dot', 'dot', 'swirl', 'flower'])
        sz = max(2.5, rng.uniform(0.02, 0.04) * min(W, H))
        cx = cv.x0 + (rng.choice(xs) + 0.5) * C.GRID
        cy = cv.y0 + (rng.choice(yi) + 0.5) * C.GRID
        if cx < sz / 2 + 2:
            continue
        ix, iy = int((cx - cv.x0) / C.GRID), int((cy - cv.y0) / C.GRID)
        if not cv.inside[iy, ix] or cv.occ[iy, ix]:
            continue
        segs = rot(motif(kind, sz, rng), 0 if kind == 'flower' else rng.uniform(0, 2 * math.pi), cx, cy)
        if min(p[:, 0].min() for p in segs) >= 1.5 and g.put(segs):
            placed += 1

    # 5ب) سيقان رفيعة تربط الزخارف المعزولة بأقرب غصن: الإبرة تمشي عليها بدل قص الخيط (ملفاتك ≈ 0 قص)
    half += _links(half, center, cv, color)

    # 6) التناظر + التكرار
    objs = list(center)
    for segs, col in half:
        objs.append((segs, col))
        objs.append(([s * (-1, 1) for s in segs], col))
    if repeat > 1:
        objs = [([s + ((k - (repeat - 1) / 2) * W, 0) for s in segs], col) for k in range(repeat) for segs, col in objs]
    pat = C.build(objs, color, guides)
    return pat, {'W': W * repeat, 'H': H, 'repeat': repeat, 'coverage': cv.coverage(), 'symmetry': 1.0,
                 'engine': 'new', 'branches': len(g.tips), 'objects': len(objs)}
