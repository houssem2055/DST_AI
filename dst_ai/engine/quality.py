# -*- coding: utf-8 -*-
"""
الحَكَم التلقائي: يعطي كل تصميم مولَّد علامة من 100 ويقرر «صحيح» أو «خطأ».
يجمع بين:
  1) قواعد الماكينة (rules.check)   — أي خطأ ⛔ = رسوب مباشر
  2) التناظر (لقطع الكاراكو المتناظرة)
  3) التوازن والتغطية (ليس فارغاً ولا مكدساً)
  4) النظافة: قطع صغيرة معزولة، كثرة القص، تراكم الغرز
البرنامج يولّد عدة محاولات ويحتفظ بالأفضل، ويعيد المحاولة تلقائياً إن رسب التصميم.
"""
import numpy as np

from dst_ai.engine import rules as R

PASS = 65
SYMMETRIC_PARTS = {'neck', 'sleeve', 'back', 'dfara', 'trousers', 'strip'}


def _raster(pat, cell=1.0):
    from dst_ai.engine import embroidery_engine as eng
    K, X, Y = eng.cmd_arrays(pat)
    P = np.column_stack([X[K == 0], Y[K == 0]])
    if len(P) == 0:
        return None, None
    x0, y0 = P.min(0)
    W, H = np.ceil((P.max(0) - (x0, y0)) / cell).astype(int) + 1
    m = np.zeros((H, W), bool)
    m[((P[:, 1] - y0) / cell).astype(int), ((P[:, 0] - x0) / cell).astype(int)] = True
    return m, P


def broken_pieces(pat, ppm=2.0, min_px=40):
    from dst_ai.engine import embroidery_engine as eng
    from scipy import ndimage
    x0, y0, x1, y1 = pat.bounds()
    W, H = int((x1 - x0) * ppm) + 10, int((y1 - y0) * ppm) + 10
    if W * H > 25_000_000:                    # تصميم ضخم: دقة أقل
        k = (W * H / 25_000_000) ** 0.5
        ppm, min_px = ppm / k, max(8, int(min_px / k / k))
        W, H = int((x1 - x0) * ppm) + 10, int((y1 - y0) * ppm) + 10
    img = eng.rasterize(pat, W, H, ppm, 5 - x0 * ppm, 5 + y1 * ppm, bg=(255, 255, 255), width=1)
    m = img.sum(2) < 700
    lab, n = ndimage.label(m, structure=np.ones((3, 3)))
    if not n:
        return 0
    sz = ndimage.sum(m, lab, range(1, n + 1))
    return int((sz < min_px).sum())


def islands(pat, ppm=2.0, min_mm2=3.0):
    """عدد الأجزاء المنفصلة في رسم الغرز (أكبر من min_mm2) — القفزات لا تُرسم."""
    from dst_ai.engine import embroidery_engine as eng
    from scipy import ndimage
    x0, y0, x1, y1 = pat.bounds()
    W, H = int((x1 - x0) * ppm) + 10, int((y1 - y0) * ppm) + 10
    if W * H > 25_000_000:
        ppm = ppm / (W * H / 25_000_000) ** 0.5
        W, H = int((x1 - x0) * ppm) + 10, int((y1 - y0) * ppm) + 10
    img = eng.rasterize(pat, W, H, ppm, 5 - x0 * ppm, 5 + y1 * ppm, bg=(255, 255, 255), width=1)
    m = img.sum(2) < 700
    lab, n = ndimage.label(m, structure=np.ones((3, 3)))
    if not n:
        return 0
    sz = np.asarray(ndimage.sum(m, lab, range(1, n + 1))) / ppm / ppm
    return int((sz >= min_mm2).sum())


def couched(pat, satin_max=0.15):
    """تصميم فتلة (حبل مثبَّت): غرز مشي في أغلبها، وقليل من الساتان (اتجاه ينعكس من غرزة لأخرى)."""
    from dst_ai.engine import embroidery_engine as eng
    K, X, Y = eng.cmd_arrays(pat)
    d = np.diff(np.c_[X, Y], axis=0)
    st = (K[1:] == 0) & (K[:-1] == 0)
    d = d[st]
    if len(d) < 50:
        return False
    rev = (d[1:] * d[:-1]).sum(1) < 0
    return float(rev.mean()) < satin_max


def evaluate(pat, part=None, fabric='woven', metallic=False, text_heights=None, symmetric=None, guides_color=0):
    """يعيد {'score', 'ok', 'reasons': [..], 'check': rules.check(...)}"""
    chk = R.check(pat, text_heights=text_heights, metallic=metallic, fabric=fabric)
    reasons, score = [], 100.0
    errors = [m for l, m in chk['issues'] if l == 'error']
    warns = [m for l, m in chk['issues'] if l == 'warn' and 'المقاس' not in m]   # كِبر القطعة ليس خطأ تصميم
    if metallic and couched(pat):
        # الفتلة: الخيط الذهبي حبل يُثبَّت بغرز قصيرة بخيط عادي — قصر الغرز هنا من التقنية (ملفاتك 80–90%)
        warns = [m for m in warns if 'المعدني' not in m]
    if errors:
        score -= 50
        reasons += errors
    score -= 4 * len(warns)
    reasons += warns

    # نتجاهل لون الإطار الإرشادي عند الحساب
    pat2 = pat
    if guides_color is not None and len(pat.colors) > 1 and pat.colors[0] in ('#c9a227', '#f0d000'):
        import copy
        pat2 = copy.copy(pat)
        cmds, ci = [], 0
        for c in pat.cmds:
            if c[0] == 'C':
                ci += 1
            if ci > 0:
                cmds.append(c)
        pat2.cmds = cmds
    m, P = _raster(pat2)
    if m is None:
        return {'score': 0, 'ok': False, 'reasons': ['التصميم فارغ'], 'check': chk}

    # التناظر
    if symmetric is None:
        symmetric = part in SYMMETRIC_PARTS
    sym = None
    if symmetric:
        # نسبة الغرز التي لها نظير معكوس (حول محور الإطار) على بعد ≤ 1.5 مم. القياس القديم بالبكسل كان
        # يزيح الصورة المعكوسة حتى خليتين فيُعطي تصميماً متناظراً تماماً بخطوط رفيعة 84% فقط.
        from scipy.spatial import cKDTree
        Q = P if len(P) <= 80000 else P[np.random.default_rng(0).choice(len(P), 80000, replace=False)]
        ax = (P[:, 0].min() + P[:, 0].max()) / 2
        dd, _ = cKDTree(P).query(np.c_[2 * ax - Q[:, 0], Q[:, 1]], distance_upper_bound=1.5)
        sym = float(np.isfinite(dd).mean())
        if sym < 0.85:
            score -= (0.85 - sym) * 120
            reasons.append('التناظر ضعيف (%.0f%%) — الجهتان غير متطابقتين.' % (sym * 100))

    # التغطية والتوازن
    from scipy import ndimage
    cov = float(ndimage.binary_dilation(m, iterations=2).mean())
    if cov < 0.12:
        score -= (0.12 - cov) * 200
        reasons.append('التصميم فارغ جداً (تغطية %.0f%%).' % (cov * 100))
    H, W = m.shape
    top, bot = m[: H // 2].sum(), m[H // 2:].sum()
    if not symmetric:
        left, right = m[:, : W // 2].sum(), m[:, W // 2:].sum()
        bal = min(left, right) / max(left, right, 1)
        if bal < 0.35:
            score -= 10
            reasons.append('التصميم غير متوازن (جهة أثقل كثيراً من الأخرى).')

    # قطع مكسورة: نرسم الغرز خطوطاً (2 بكسل/مم) ونعدّ الأجزاء المنفصلة الأصغر من ≈10 مم².
    # معايَر على مكتبة المستخدم: الملفات الأصلية 0–2 قطعة، والتصاميم المكسورة/المختلطة 4–150.
    broken = broken_pieces(pat2)
    if part == 'bodice':
        if broken > 60:
            score -= min(10, 0.15 * (broken - 60))
            reasons.append('%d قطعة صغيرة معزولة في الصدرية.' % broken)
    elif broken > 3:
        score -= min(25, 1.5 * (broken - 3))
        reasons.append('%d قطعة مكسورة صغيرة معزولة — تبدو كبقايا زخارف مقطوعة (الملفات الأصلية فيها 0–2).' % broken)

    # التفكك: ملفاتك الأصلية (رقاب الطرز والفتلة) 1–4 أجزاء متصلة (الحد الأقصى المقيس 7)؛
    # المؤلف الإجرائي كان يخرج 65–100 جزءاً منفصلاً فيبدو التصميم قطعاً متناثرة، والحَكَم يعطيه 100.
    if part in SYMMETRIC_PARTS or part in ('sleeve', 'dfara', 'trousers'):
        isl = islands(pat2)
        if isl > 8:
            score -= min(45, 1.5 * (isl - 8))
            reasons.append('التصميم مفكك: %d جزءاً منفصلاً (ملفاتك الأصلية 1–4 أجزاء متصلة).' % isl)

    # القص
    st = chk['stats']
    # المقام 5000 غرزة على الأقل: تصميم صغير (1300 غرزة، 3 أشكال منفصلة) لا يُقاس بمعدل لكل 1000
    per_k = st['trims'] / max(st['stitches'] / 1000, 5)
    # ملفات المكتبة الأصلية ≈ 0 قص لكل 1000 غرزة (مسار متصل، مبدأ الفتلة). الكتابة تحتاج قصاً بين الحروف
    # والكلمات (خيط معلّق بينها يظهر على القماش) فلا نعاقبها.
    if per_k > 4 and not text_heights:
        score -= min(15, 1.5 * (per_k - 4))
        reasons.append('قص كثير (%.1f لكل 1000 غرزة؛ ملفاتك الأصلية ≈ 0) — وقت أطول وأطراف خيط أكثر.' % per_k)

    score = max(0.0, min(100.0, score))
    return {'score': round(score), 'ok': score >= PASS and not errors, 'reasons': reasons, 'check': chk,
            'symmetry': sym, 'coverage': cov}


def verdict_text(ev):
    head = ('✅ الحَكَم: تصميم صحيح — %d/100' if ev['ok'] else '❌ الحَكَم: تصميم ضعيف/خطأ — %d/100') % ev['score']
    lines = [head] + ['  • ' + r for r in ev['reasons'][:6]]
    return '\n'.join(lines)
