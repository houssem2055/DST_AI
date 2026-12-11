"""صور مصغرة + «بصمة شكل» لكل ملف فعّال، لتصنيف اللباس والقطعة بالصورة (لا بالاسم فقط).

    python training/garment_vision.py build          # cache/garment_vision.npz (صور 72 بكسل + شبكة 24×24)
    python training/garment_vision.py clusters 48    # تجميع الملفات + ورقة صور لكل عنقود في ../تحليل_الأزياء/sheets
    python training/garment_vision.py sheet <ids...> # ورقة صور لأرقام معيّنة

كل شيء محلي (ملفات تصاميمك): لا يُرفع.
"""
import json
import os
import sys
from multiprocessing import Pool, cpu_count

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
CACHE = os.path.join(ROOT, 'cache', 'garment_vision.npz')
OUT = os.path.join(os.path.dirname(ROOT), 'تحليل_الأزياء')
TH, GR = 72, 24


def _one(path):
    from dst_ai.engine import embroidery_engine as eng
    try:
        p = eng.read_dst_fast(path)
        x0, y0, x1, y1 = p.bounds()
        s = min((TH - 4) / max(x1 - x0, 1), (TH - 4) / max(y1 - y0, 1))
        img = eng.rasterize(p, TH, TH, s, TH / 2 - (x0 + x1) / 2 * s, TH / 2 + (y0 + y1) / 2 * s,
                            bg=(255, 255, 255), width=1)
        img = np.asarray(img, dtype=np.uint8).reshape(TH, TH, -1)[:, :, :3]
        occ = (img.min(2) < 200).astype(np.float32)
        g = occ.reshape(GR, TH // GR, GR, TH // GR).mean((1, 3))
        return img, g
    except Exception:
        return np.full((TH, TH, 3), 255, np.uint8), np.zeros((GR, GR), np.float32)


def designs():
    return json.load(open(os.path.join(OUT, 'garments.json'), encoding='utf-8'))['designs']


def build():
    D = designs()
    with Pool(max(1, cpu_count() - 1)) as pool:
        res = pool.map(_one, [d['file'] for d in D], chunksize=8)
    np.savez_compressed(CACHE, img=np.stack([r[0] for r in res]), grid=np.stack([r[1] for r in res]))
    print('saved', CACHE, len(res))


def load():
    z = np.load(CACHE)
    return z['img'], z['grid']


def feature_matrix(D, grid):
    num = np.array([[np.log1p(d['w']), np.log1p(d['h']), np.log(d['aspect']), d['sym'] or 0, d['geo'], d['satin'],
                     d['curv'], min(d['colors'], 8) / 8, np.log1p(d['density'])] for d in D], np.float32)
    num = (num - num.mean(0)) / (num.std(0) + 1e-6)
    g = grid.reshape(len(D), -1)
    # الصورة بنفس اتجاه الوضع (عرض أكبر = أفقي): نضيف النسخة المعكوسة يمين/يسار للتناظر
    g = (g + grid[:, :, ::-1].reshape(len(D), -1)) / 2
    g = (g - g.mean(0)) / (g.std(0) + 1e-6)
    return np.hstack([num * 2.0, g * (2.0 / np.sqrt(g.shape[1] / num.shape[1]))])


def sheet(ids, name, labels=None, cols=10):
    from PIL import Image, ImageDraw
    img, _ = load()
    D = designs()
    rows = (len(ids) + cols - 1) // cols
    cell = TH + 16
    sh = Image.new('RGB', (cols * cell, rows * cell), (240, 236, 228))
    dr = ImageDraw.Draw(sh)
    for k, i in enumerate(ids):
        x, y = (k % cols) * cell, (k // cols) * cell
        sh.paste(Image.fromarray(img[i]), (x + 8, y + 2))
        t = '%d %.0fx%.0f' % (i, D[i]['w'] / 10, D[i]['h'] / 10)
        if labels:
            t = labels[k][:3] + ' ' + t
        dr.text((x + 2, y + TH + 3), t, fill=(60, 20, 30))
    os.makedirs(os.path.join(OUT, 'sheets'), exist_ok=True)
    out = os.path.join(OUT, 'sheets', name + '.png')
    sh.save(out)
    return out


def kmeans(X, k, seed=0, iters=60):
    rng = np.random.default_rng(seed)
    C = X[rng.choice(len(X), k, replace=False)]
    for _ in range(iters):
        d = ((X[:, None, :] - C[None]) ** 2).sum(-1)
        a = d.argmin(1)
        C = np.stack([X[a == j].mean(0) if (a == j).any() else C[j] for j in range(k)])
    return a


if __name__ == '__main__':
    cmd = sys.argv[1]
    if cmd == 'build':
        build()
    elif cmd == 'clusters':
        k = int(sys.argv[2]) if len(sys.argv) > 2 else 48
        D = designs()
        _, grid = load()
        X = feature_matrix(D, grid)
        a = kmeans(X, k)
        np.save(os.path.join(ROOT, 'cache', 'garment_clusters.npy'), a)
        rng = np.random.default_rng(0)
        for j in range(k):
            ids = np.where(a == j)[0]
            pick = sorted(rng.choice(ids, min(40, len(ids)), replace=False).tolist())
            lab = [D[i]['garment'][:3] + '/' + D[i]['piece'][:3] if D[i]['garment'] != 'unknown' else '' for i in pick]
            sheet(pick, 'c%02d' % j, labels=None)
            from collections import Counter
            print('c%02d n=%4d  %s  %s' % (j, len(ids), Counter(D[i]['garment'] for i in ids).most_common(4),
                                          Counter(D[i]['piece'] for i in ids).most_common(3)))
    elif cmd == 'sheet':
        print(sheet([int(x) for x in sys.argv[3:]], sys.argv[2]))
