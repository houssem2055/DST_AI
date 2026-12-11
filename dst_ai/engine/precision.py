"""فحص دقة الملف بعد الحفظ: نقرأ الملف المكتوب من القرص ونقارن كل غرزة بمكانها المقصود.

الدقة القصوى لملف DST (وPES/JEF/EXP) هي 0.1 مم: كل إحداثية تُقرَّب لأقرب 0.1 مم، فأقصى انحراف
ممكن لغرزة صحيحة هو نصف خطوة في كل محور = 0.05·√2 ≈ 0.071 مم، ولا يتراكم (التقريب على الموضع
المطلق لا على الفرق). أي غرزة أبعد من ذلك = خطأ حقيقي في الكتابة.

نعدّ:
  • غرز مكتوبة خارج الشبكة (أبعد من 0.071 مم عن أقرب غرزة مقصودة)  → خطأ
  • غرز مقصودة مفقودة (لا غرزة مكتوبة على بعد 0.38 مم)                 → خطأ
    (الكاتب يحذف عمداً الغرز التي يصير طولها بعد التقريب < 0.3 مم: هذه «مدمجة» وليست خطأ)
  • عدد تغييرات اللون، والمقاس (±0.1 مم)                               → خطأ إن اختلف
"""
import os
import numpy as np

GRID = 0.1
TOL = 0.05 * 2 ** 0.5 + 1e-6      # نصف خطوة في المحورين
MERGED = 0.3 + TOL + 0.01         # غرزة قصيرة دُمجت مع جارتها عند الكتابة


def _points(pat):
    S = np.array([(c[1], c[2]) for c in pat.cmds if c[0] == 'S'], float).reshape(-1, 2)
    colors = sum(1 for c in pat.cmds if c[0] == 'C')
    return S, colors


def _read_back(path):
    from dst_ai.engine import embroidery_engine as eng
    if path.lower().endswith('.emb'):          # EMB مشفّر: نقرؤه عبر محرك Wilcom المحلي (wilcom.py)
        from dst_ai.engine import wilcom
        S, colors = _points(wilcom.load(path))
        return S, colors, False
    if path.lower().endswith('.dst'):
        p = eng.read_dst_fast(path)
        S, colors = _points(p)
        return S, colors, True                  # DST: الأصل = مركز التصميم (كما يكتبه write_dst)
    import pyembroidery as pe
    ep = pe.read(path)
    S = np.array([(x / 10.0, -y / 10.0) for x, y, c in ep.stitches if (c & pe.COMMAND_MASK) == pe.STITCH], float).reshape(-1, 2)
    colors = sum(1 for x, y, c in ep.stitches if (c & pe.COMMAND_MASK) == pe.COLOR_CHANGE)
    return S, colors, False


def verify(pat, path):
    """يعيد dict: ok, checked, errors, error_rate_percent, max_err_mm, drift_mm, merged, size_diff_mm, colors_ok, message"""
    from scipy.spatial import cKDTree
    P, colors = _points(pat)
    Q, qcolors, centered = _read_back(path)
    if not len(P) or not len(Q):
        return {'ok': False, 'checked': 0, 'errors': 1, 'message': 'الملف فارغ أو لم يُقرأ.'}
    x0, y0, x1, y1 = pat.bounds()
    c = np.array([(x0 + x1) / 2, (y0 + y1) / 2])
    if centered:
        Pc = P - c
    else:                                        # صيغ أخرى: قد تعيد المكتبة توسيط التصميم
        Pc = P - (P.min(0) + P.max(0)) / 2
        Q = Q - (Q.min(0) + Q.max(0)) / 2
    d_w, _ = cKDTree(Pc).query(Q)                # كل غرزة مكتوبة ← أقرب غرزة مقصودة
    d_i, _ = cKDTree(Q).query(Pc)                # كل غرزة مقصودة ← أقرب غرزة مكتوبة
    off_grid = int((d_w > TOL).sum())
    missing = int((d_i > MERGED).sum())
    merged = int(((d_i > TOL) & (d_i <= MERGED)).sum())
    size_diff = float(np.abs(np.ptp(Q, 0) - np.ptp(Pc, 0)).max())
    colors_ok = qcolors == colors
    errors = off_grid + missing + (0 if colors_ok else 1) + (0 if size_diff <= GRID + 1e-6 else 1)
    checked = len(Q) + len(Pc)
    drift = float(np.hypot(*(Q[-1] - Pc[-1]))) if centered else None
    res = {'ok': errors == 0, 'checked': checked, 'errors': errors,
           'error_rate_percent': 100.0 * errors / checked,
           'max_err_mm': round(float(d_w.max()), 3), 'drift_mm': None if drift is None else round(drift, 3),
           'off_grid': off_grid, 'missing': missing, 'merged': merged,
           'size_diff_mm': round(size_diff, 2), 'colors_ok': colors_ok}
    if res['ok']:
        res['message'] = ('✔ دقة الملف: %d غرزة فُحصت بعد القراءة من القرص — 0 خطأ (%.6f%%)، أقصى انحراف %.3f مم '
                          '(حد الصيغة 0.1 مم)%s.' % (len(Q), 0.0, res['max_err_mm'],
                                                    '' if drift is None else '، انحراف آخر غرزة %.3f مم' % drift))
    else:
        parts = []
        if off_grid:
            parts.append('%d غرزة خارج مكانها' % off_grid)
        if missing:
            parts.append('%d غرزة مفقودة' % missing)
        if not colors_ok:
            parts.append('عدد الألوان %d بدل %d' % (qcolors, colors))
        if size_diff > GRID:
            parts.append('المقاس يختلف %.1f مم' % size_diff)
        res['message'] = '✘ دقة الملف: %s — نسبة الخطأ %.6f%%.' % ('، '.join(parts), res['error_rate_percent'])
    return res


def verify_safe(pat, path):
    """مثل verify لكن لا يُفشل الحفظ أبداً."""
    try:
        return verify(pat, path)
    except Exception as e:                       # noqa: BLE001
        return {'ok': None, 'message': 'تعذّر فحص الدقة: %s' % e}
