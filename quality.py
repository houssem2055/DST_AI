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

import rules as R

PASS = 65
SYMMETRIC_PARTS = {'neck', 'sleeve', 'back', 'dfara', 'trousers'}


def _raster(pat, cell=1.0):
    import embroidery_engine as eng
    K, X, Y = eng.cmd_arrays(pat)
    P = np.column_stack([X[K == 0], Y[K == 0]])
    if len(P) == 0:
        return None, None
    x0, y0 = P.min(0)
    W, H = np.ceil((P.max(0) - (x0, y0)) / cell).astype(int) + 1
    m = np.zeros((H, W), bool)
    m[((P[:, 1] - y0) / cell).astype(int), ((P[:, 0] - x0) / cell).astype(int)] = True
    return m, P


def evaluate(pat, part=None, fabric='woven', metallic=False, text_heights=None, symmetric=None, guides_color=0):
    """يعيد {'score', 'ok', 'reasons': [..], 'check': rules.check(...)}"""
    chk = R.check(pat, text_heights=text_heights, metallic=metallic, fabric=fabric)
    reasons, score = [], 100.0
    errors = [m for l, m in chk['issues'] if l == 'error']
    warns = [m for l, m in chk['issues'] if l == 'warn' and 'المقاس' not in m]   # كِبر القطعة ليس خطأ تصميم
    if errors:
        score -= 50
        reasons += errors
    score -= 4 * len(warns)
    reasons += warns

    # نتجاهل لون الإطار الإرشادي عند الحساب
    pat2 = pat
    if guides_color is not None and len(pat.colors) > 1 and pat.colors[0] == '#c9a227':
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
        from scipy import ndimage
        d = ndimage.binary_dilation(m, iterations=2)
        sym = float((d & d[:, ::-1]).sum() / max(d.sum(), 1))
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

    # قطع صغيرة معزولة (بقايا مقطوعة)
    lab, n = ndimage.label(ndimage.binary_dilation(m, iterations=1))
    if n:
        sizes = ndimage.sum(np.ones_like(lab), lab, range(1, n + 1))
        tiny = int((sizes < 6).sum())
        if tiny > max(6, 0.15 * n):
            score -= min(15, tiny * 0.3)
            reasons.append('%d قطعة صغيرة جداً معزولة — تبدو كبقايا وتزيد القص.' % tiny)

    # القص
    st = chk['stats']
    per_k = st['trims'] / max(st['stitches'] / 1000, 1)
    if per_k > 12:
        score -= min(15, (per_k - 12))
        reasons.append('قص كثير (%.0f لكل 1000 غرزة) — وقت أطول وأطراف خيط أكثر.' % per_k)

    score = max(0.0, min(100.0, score))
    return {'score': round(score), 'ok': score >= PASS and not errors, 'reasons': reasons, 'check': chk,
            'symmetry': sym, 'coverage': cov}


def verdict_text(ev):
    head = ('✅ الحَكَم: تصميم صحيح — %d/100' if ev['ok'] else '❌ الحَكَم: تصميم ضعيف/خطأ — %d/100') % ev['score']
    lines = [head] + ['  • ' + r for r in ev['reasons'][:6]]
    return '\n'.join(lines)
