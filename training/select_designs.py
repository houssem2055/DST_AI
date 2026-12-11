# -*- coding: utf-8 -*-
"""
اختيار التصاميم «الفعالة» فقط للتدريب.

التصميم يُقبل إذا:
  * يُقرأ وفيه 1000 غرزة على الأقل،
  * ليس نسخة مكررة (نفس البايتات، أو نفس الغرز بعد الإزاحة)،
  * بلا أي خطأ ماكينة (rules.check)،
  * كثافة التحذيرات منخفضة (لكل 1000 غرزة): غرز قصيرة ≤ 3، قفزات طويلة بلا قص ≤ 2،
    غرز مائلة طويلة ≤ 2، بدايات بلا ربط ≤ 1، قص ≤ 3.

    python training/select_designs.py "C:/Users/me/Desktop/2026" "C:/Users/me/Documents/MEGA downloads"

الناتج: training/motif_data/designs.json (محلي فقط — لا يُرفع).
"""
import glob
import hashlib
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import numpy as np                      # noqa: E402
from dst_ai.engine import embroidery_engine as eng  # noqa: E402
from dst_ai.engine import rules as R  # noqa: E402

LIMITS = {'short': 3.0, 'jump': 2.0, 'diag': 2.0, 'tie': 1.0, 'trims': 3.0}
PATTERNS = {'short': 'أقصر من', 'jump': 'قفزة أطول', 'diag': 'مائلة', 'tie': 'بدون غرز ربط'}
SKIP_DIRS = ('DST_AI', 'تصاميم_جديدة')


def find_files(roots):
    out = []
    for r in roots:
        for f in glob.glob(os.path.join(r, '**', '*'), recursive=True):
            if f.lower().endswith('.dst') and not any(s in f for s in SKIP_DIRS):
                out.append(f)
    return sorted(set(out))


def evaluate(path):
    p = eng.read_dst_fast(path)
    K, X, Y = eng.cmd_arrays(p)
    s = K == 0
    n = int(s.sum())
    if n < 1000:
        return None, 'too small'
    g = np.stack([X[s] - X[s].min(), Y[s] - Y[s].min()], 1)
    geo = hashlib.md5(g[::max(1, len(g) // 400)].round().astype(np.int32).tobytes()).hexdigest()
    c = R.check(p)
    if any(lv == 'error' for lv, _ in c['issues']):
        return {'geo': geo}, 'machine error'
    rates = {}
    for k, pat in PATTERNS.items():
        v = 0
        for lv, m in c['issues']:
            if re.search(pat, m):
                v = int(m.split()[0])
        rates[k] = v * 1000.0 / n
    rates['trims'] = c['stats'].get('trims', 0) * 1000.0 / n
    bad = [k for k, v in rates.items() if v > LIMITS[k]]
    rec = {'geo': geo, 'n': n, 'w_mm': float(np.ptp(X[s])), 'h_mm': float(np.ptp(Y[s])),
           'rates': {k: round(v, 2) for k, v in rates.items()}}
    return rec, ('too many warnings: ' + ','.join(bad)) if bad else None


def _work(f):
    """يُنفَّذ في عملية منفصلة: بصمة البايتات + التقييم."""
    try:
        b = hashlib.md5(open(f, 'rb').read()).hexdigest()
    except OSError:
        return None, None, 'unreadable'
    try:
        rec, reason = evaluate(f)
    except Exception:
        rec, reason = None, 'unreadable'
    return b, rec, reason


def main():
    from multiprocessing import Pool, cpu_count
    roots = sys.argv[1:] or [os.path.dirname(os.path.dirname(HERE))]
    files = find_files(roots)
    seen_b, seen_g, good = set(), set(), []
    why = {}
    workers = max(1, cpu_count() - 1)
    print('files %d, cores %d' % (len(files), workers), flush=True)
    with Pool(workers) as pool:
        # imap يحافظ على الترتيب → نفس قرارات حذف المكرر كالتشغيل المتسلسل
        for i, (b, rec, reason) in enumerate(pool.imap(_work, files, chunksize=8)):
            f = files[i]
            if b is not None:
                if b in seen_b:
                    why['duplicate'] = why.get('duplicate', 0) + 1
                    continue
                seen_b.add(b)
            if rec and rec['geo'] in seen_g:
                reason = 'duplicate'
            elif rec:
                seen_g.add(rec['geo'])
            if (i + 1) % 500 == 0:
                print('  %d/%d ...' % (i + 1, len(files)), flush=True)
            if reason:
                key = reason.split(':')[0]
                why[key] = why.get(key, 0) + 1
                continue
            rec['file'] = f
            good.append(rec)
    os.makedirs(os.path.join(HERE, 'motif_data'), exist_ok=True)
    with open(os.path.join(HERE, 'motif_data', 'designs.json'), 'w', encoding='utf-8') as fh:
        json.dump(good, fh, ensure_ascii=False)
    print('files %d → effective designs %d   rejected: %s' % (len(files), len(good), why))


if __name__ == '__main__':
    main()
