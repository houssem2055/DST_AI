# -*- coding: utf-8 -*-
"""
استخراج الزخارف النظيفة (وردة، ورقة، لفّة، لؤلؤة، عنقود) من التصاميم الفعالة، بغرزها الحقيقية.

    python training/select_designs.py ...      (أولاً)
    python training/extract_motifs.py          → training/motif_data/motifs.npz (محلي فقط)

كل زخرفة: قطع (لون نسبي + نقاط بالمم حول مركزها). نحذف المكرر (نفس الشكل تقريباً)،
ونتجاهل الجهة اليسرى المعكوسة في التصاميم المتناظرة (library.analyze يفعل ذلك).
"""
import hashlib
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import numpy as np            # noqa: E402
from dst_ai.data import library as L  # noqa: E402

KINDS = ['flower', 'leaf', 'swirl', 'dot', 'cluster']
MAX_STITCHES = 1500
MIN_STITCHES = 25


def signature(pieces, kind):
    """بصمة شكل تقريبية: شبكة 12×12 بعد التوجيه على المحور الرئيسي + عدد الغرز."""
    pts = np.vstack([p for _, p in pieces])
    pts = pts - pts.mean(0)
    cov = np.cov(pts.T) if len(pts) > 2 else np.eye(2)
    ev, evec = np.linalg.eigh(cov)
    q = pts @ evec[:, ::-1]
    q[:, 0] *= np.sign((q[:, 0] ** 3).sum()) or 1
    q[:, 1] *= np.sign((q[:, 1] ** 3).sum()) or 1
    span = np.abs(q).max() + 1e-6
    g = np.zeros((12, 12), bool)
    ij = np.clip(((q / span + 1) * 6).astype(int), 0, 11)
    g[ij[:, 0], ij[:, 1]] = True
    key = (kind, int(round(span)), len(pts) // 40, g.tobytes())
    return hashlib.md5(repr(key).encode()).hexdigest()


def _work(path):
    """يُنفَّذ في عملية منفصلة: يحلل تصميماً ويعيد زخارفه الصالحة (قبل حذف المكرر)."""
    out, st = [], {'motifs_seen': 0, 'unclean': 0, 'size': 0}
    try:
        a = L.analyze(path)
    except Exception:
        return None, st
    if not a:
        return None, st
    for m in a['motifs']:
        st['motifs_seen'] += 1
        if not m.get('clean'):
            st['unclean'] += 1
            continue
        pcs = [(c, p.astype(np.float32)) for c, p in m['pieces'] if len(p) >= 2]
        n = sum(len(p) for _, p in pcs)
        if not (MIN_STITCHES <= n <= MAX_STITCHES):
            st['size'] += 1
            continue
        out.append((m['kind'], pcs, m['w'], m['h'], signature(pcs, m['kind'])))
    return out, st


def main():
    from multiprocessing import Pool, cpu_count
    designs = json.load(open(os.path.join(HERE, 'motif_data', 'designs.json'), encoding='utf-8'))
    coords, piece_off, piece_col, motif_off, kinds, src, sizes = [], [0], [], [0], [], [], []
    seen = set()
    stats = {'designs': 0, 'motifs_seen': 0, 'kept': 0, 'dup': 0, 'unclean': 0, 'size': 0}
    t = time.time()
    workers = max(1, cpu_count() - 1)
    with Pool(workers) as pool:
        # imap يحافظ على الترتيب → نفس النتيجة كالتشغيل المتسلسل
        for di, (res, st) in enumerate(pool.imap(_work, [d['file'] for d in designs], chunksize=4)):
            if res is None:
                continue
            stats['designs'] += 1
            for k in st:
                stats[k] += st[k]
            for kind, pcs, w, h, sig in res:
                if sig in seen:
                    stats['dup'] += 1
                    continue
                seen.add(sig)
                cmap = {}
                for c, p in pcs:
                    cmap.setdefault(c, len(cmap))
                    coords.append(p)
                    piece_off.append(piece_off[-1] + len(p))
                    piece_col.append(cmap[c])
                motif_off.append(len(piece_col))
                kinds.append(KINDS.index(kind))
                sizes.append((w, h))
                src.append(di)
                stats['kept'] += 1
            if (di + 1) % 100 == 0:
                print('  %d/%d designs, %d motifs, %ds (%d cores)' % (di + 1, len(designs), stats['kept'],
                                                                      time.time() - t, workers), flush=True)
    np.savez_compressed(os.path.join(HERE, 'motif_data', 'motifs.npz'),
                        coords=np.vstack(coords), piece_off=np.array(piece_off, np.int64),
                        piece_col=np.array(piece_col, np.int16), motif_off=np.array(motif_off, np.int64),
                        kind=np.array(kinds, np.int8), size=np.array(sizes, np.float32), src=np.array(src, np.int32))
    k = np.bincount(kinds, minlength=len(KINDS))
    print('done', stats, {KINDS[i]: int(k[i]) for i in range(len(KINDS))})


if __name__ == '__main__':
    main()
