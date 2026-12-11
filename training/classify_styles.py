# -*- coding: utf-8 -*-
"""
تصنيف مكتبة التصاميم حسب الأسلوب (كاراكو / هندسي-قبائلي / ...) — للمراجعة قبل استعماله في التوليد.

    python training/classify_styles.py ["C:/Users/me/Desktop/2026"]
    python training/classify_styles.py --new      # الملفات الجديدة فقط (بعد import_garment_files) إلى أقرب عنقود

الخصائص لكل تصميم (من الغرز نفسها، لا من الاسم):
  geo     نسبة طول الغرز الموجّهة على 0/45/90/135 درجة (الهندسي يقترب من 1، المنحني ≈ 0.13)
  satin   نسبة الغرز «المتعرجة» (ساتان/تعبئة) مقابل الخطوط الرفيعة
  colors  عدد تغييرات الخيط (بدون لون الإطار)
  curv    انحناء الخطوط الرفيعة (متوسط تغير الاتجاه في الخطوط الجارية)
ثم تجميع k-means، ويُسمّى كل عنقود بخصائصه وبعدد الملفات التي اسمها «karak» فيه.

الناتج (بجانب المكتبة، لا يُرفع): تصنيف_الأساليب/index.html + صور مصغرة + styles.json
"""
import base64
import json
import os
import sys
from multiprocessing import Pool, cpu_count

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import numpy as np                  # noqa: E402
from dst_ai.engine import embroidery_engine as eng  # noqa: E402
from dst_ai.data import library as L  # noqa: E402

THUMB = 220
PART_AR = L.PART_AR


def features(path):
    try:
        p = eng.read_dst_fast(path)
    except Exception:
        return None
    A, B, C = eng.segment_arrays(p)
    if len(A) < 200:
        return None
    V = B - A
    Ln = np.hypot(V[:, 0], V[:, 1])
    m = Ln > 0.4
    ang = np.degrees(np.arctan2(V[m, 1], V[m, 0])) % 180
    res = np.abs(((ang + 22.5) % 45) - 22.5)               # البعد عن أقرب مضاعف لـ 45°
    geo = float((Ln[m] * (res < 3)).sum() / max(Ln[m].sum(), 1e-9))
    # تعرّج: غرزتان متتاليتان باتجاهين متعاكسين تقريباً (ساتان/تعبئة)
    u = V[:-1] / np.maximum(Ln[:-1, None], 1e-9)
    w = V[1:] / np.maximum(Ln[1:, None], 1e-9)
    cos = (u * w).sum(1)
    same = C[:-1] == C[1:]
    satin = float(((cos < -0.8) & same).sum() / max(same.sum(), 1))
    run = (cos > 0) & same & (Ln[:-1] < 4) & (Ln[1:] < 4)
    turn = np.degrees(np.arccos(np.clip(cos[run], -1, 1)))
    curv = float(np.mean((turn > 4) & (turn < 40))) if run.any() else 0.0
    K = eng.cmd_arrays(p)[0]
    colors = int((K == 3).sum())
    x0, y0, x1, y1 = p.bounds()
    thumb = None
    s = min((THUMB - 10) / max(x1 - x0, 1), (THUMB - 10) / max(y1 - y0, 1))
    img = eng.rasterize(p, THUMB, THUMB, s, THUMB / 2 - (x0 + x1) / 2 * s, THUMB / 2 + (y0 + y1) / 2 * s,
                        bg=(246, 242, 234), width=1)
    thumb = base64.b64encode(eng.png_bytes(img)).decode()
    return {'geo': geo, 'satin': satin, 'curv': curv, 'colors': colors, 'thumb': thumb}


def kmeans(X, k, seed=0, iters=100):
    rng = np.random.default_rng(seed)
    best = None
    for _ in range(10):
        c = X[rng.choice(len(X), k, replace=False)]
        for _ in range(iters):
            lab = ((X[:, None] - c[None]) ** 2).sum(2).argmin(1)
            c2 = np.array([X[lab == j].mean(0) if (lab == j).any() else c[j] for j in range(k)])
            if np.allclose(c, c2):
                break
            c = c2
        sse = ((X - c[lab]) ** 2).sum()
        if best is None or sse < best[0]:
            best = (sse, lab, c)
    return best[1], best[2]


def main():
    root = sys.argv[1] if len(sys.argv) > 1 else os.path.dirname(os.path.dirname(HERE))
    lib = L.Library(root).build()
    ds = lib.designs
    with Pool(max(1, cpu_count() - 1)) as pool:
        F = pool.map(features, [d['path'] for d in ds])
    rows = [(d, f) for d, f in zip(ds, F) if f]
    X = np.array([[f['geo'], f['satin'], f['curv'], np.log1p(f['colors'])] for _, f in rows])
    Z = (X - X.mean(0)) / (X.std(0) + 1e-9)
    k = 4
    lab, _ = kmeans(Z, k)
    named = np.array(['karakou' in d['style'] for d, _ in rows])
    clusters = []
    for j in range(k):
        m = lab == j
        g, sat, cu, col = X[m].mean(0)
        clusters.append({'id': j, 'n': int(m.sum()), 'karak_named': int((m & named).sum()),
                         'geo': round(float(g), 3), 'satin': round(float(sat), 3), 'curv': round(float(cu), 3),
                         'colors': round(float(np.expm1(col)), 1)})
    # التسمية من خصائص الغرز:
    #   خطوط فقط (بلا ساتان) = فتلة (مسار الخيط المعدني/القيطان الذي يُثبَّت فوق القماش)
    #   الأكثر هندسية وألواناً = هندسي (قبائلي/بربري)
    #   ساتان منحني بلون واحد ومعظم ملفات karak = طرز كاراكو
    #   الباقي = طرز ملوّن مختلط
    for c in clusters:
        c['label'] = None
    for c in clusters:
        if c['satin'] < 0.15:
            c['label'] = 'فتلة (خطوط فقط)'
    rest = [c for c in clusters if not c['label']]
    if rest:
        g = max(rest, key=lambda c: c['geo'] * (1 + c['colors']))
        if g['colors'] >= 2:
            g['label'] = 'هندسي ملوّن (قبائلي/بربري)'
    rest = [c for c in clusters if not c['label']]
    if rest:
        max(rest, key=lambda c: c['karak_named'] / max(c['n'], 1) - c['colors'] / 10)['label'] = 'طرز كاراكو (ساتان منحني، لون واحد)'
    for c in clusters:
        if not c['label']:
            c['label'] = 'طرز ملوّن مختلط'
    out_dir = os.path.join(root, 'تصنيف_الأساليب')
    os.makedirs(out_dir, exist_ok=True)
    result = []
    for (d, f), j in zip(rows, lab):
        result.append({'name': d['name'], 'path': d['path'], 'part': d['part'], 'style': clusters[j]['label'],
                       'cluster': int(j), 'named_karakou': 'karakou' in d['style'],
                       'geo': round(f['geo'], 3), 'satin': round(f['satin'], 3), 'curv': round(f['curv'], 3),
                       'colors': f['colors']})
    with open(os.path.join(out_dir, 'styles.json'), 'w', encoding='utf-8') as fh:
        json.dump({'clusters': clusters, 'designs': result}, fh, ensure_ascii=False, indent=1)
    # صفحة مراجعة
    html = ['<!DOCTYPE html><html lang="ar" dir="rtl"><meta charset="utf-8"><title>تصنيف الأساليب</title><style>',
            'body{font-family:"Noto Sans Arabic",Tahoma,sans-serif;background:#F6F2EA;color:#1F1A24;margin:24px}',
            'h2{margin-top:36px;border-bottom:2px solid #A8781F;padding-bottom:6px}',
            '.g{display:flex;flex-wrap:wrap;gap:10px}.c{background:#fff;border:1px solid #E4DCCB;width:224px;font-size:12px}',
            '.c.k{border:2px solid #A8781F}.c img{display:block}.c div{padding:4px 6px}.m{color:#8C8494}</style>',
            '<h1>تصنيف مكتبتك حسب الأسلوب</h1><p>تصنيف آلي من الغرز نفسها (لا من الأسماء). الإطار الذهبي = ملف في اسمه «karak». '
            'راجع كل مجموعة وأخبرني بالملفات المصنفة خطأً.</p>']
    for c in sorted(clusters, key=lambda c: -c['n']):
        html.append('<h2>%s — %d تصميم <span class="m">(منها %d اسمها karak · هندسية %.0f%% · ساتان %.0f%% · '
                    'انحناء %.0f%% · ألوان ≈%.1f)</span></h2><div class="g">' % (
                        c['label'], c['n'], c['karak_named'], 100 * c['geo'], 100 * c['satin'], 100 * c['curv'], c['colors']))
        for (d, f), j in zip(rows, lab):
            if j == c['id']:
                html.append('<div class="c%s"><img src="data:image/png;base64,%s" width="%d"><div><b>%s</b><br>'
                            '<span class="m">%s · %.0f×%.0f سم · %s غرزة</span></div></div>' % (
                                ' k' if 'karakou' in d['style'] else '', f['thumb'], THUMB, d['name'],
                                PART_AR.get(d['part'], d['part']), d['w'] / 10, d['h'] / 10, format(d['n'], ',')))
        html.append('</div>')
    with open(os.path.join(out_dir, 'index.html'), 'w', encoding='utf-8') as fh:
        fh.write('\n'.join(html))
    print(json.dumps(clusters, ensure_ascii=False, indent=1))
    print('page:', os.path.join(out_dir, 'index.html'))


def add_new(root):
    """يصنّف الملفات الجديدة فقط (غير الموجودة في styles.json) إلى أقرب عنقود محفوظ، بلا إعادة تجميع.
    بدونه تبقى الملفات المستوردة حديثاً (مثل Desktop/2026/karakou) بلا تقنية فلا تُستعمل قوالبَ أبداً."""
    f = os.path.join(root, 'تصنيف_الأساليب', 'styles.json')
    data = json.load(open(f, encoding='utf-8'))
    key = lambda p: os.path.normcase(os.path.abspath(p))      # noqa: E731
    known = {key(d['path']) for d in data['designs']}
    lib = L.Library(root).build()
    new = [d for d in lib.designs if key(d['path']) not in known]
    if not new:
        print('لا ملفات جديدة — styles.json محدَّث.')
        return
    with Pool(max(1, cpu_count() - 1)) as pool:
        F = pool.map(features, [d['path'] for d in new])
    vec = lambda x: [x['geo'], x['satin'], x['curv'], np.log1p(x['colors'])]    # noqa: E731
    X = np.array([vec(d) for d in data['designs']])
    mu, sd = X.mean(0), X.std(0) + 1e-9
    C = (np.array([vec(c) for c in data['clusters']]) - mu) / sd
    added = {}
    for d, ft in zip(new, F):
        if not ft:
            continue
        j = int(((C - (np.array(vec(ft)) - mu) / sd) ** 2).sum(1).argmin())
        c = data['clusters'][j]
        data['designs'].append({'name': d['name'], 'path': d['path'], 'part': d['part'], 'style': c['label'],
                                'cluster': c['id'], 'named_karakou': 'karakou' in d['style'],
                                'geo': round(ft['geo'], 3), 'satin': round(ft['satin'], 3), 'curv': round(ft['curv'], 3),
                                'colors': ft['colors'], 'added': True})
        added[c['label']] = added.get(c['label'], 0) + 1
    with open(f, 'w', encoding='utf-8') as fh:
        json.dump(data, fh, ensure_ascii=False, indent=1)
    print('أُضيف %d ملفاً جديداً إلى styles.json: %s' % (sum(added.values()), added))
    print('ثم: python dst_cli.py index')


if __name__ == '__main__':
    if '--new' in sys.argv:
        args = [a for a in sys.argv[1:] if a != '--new']
        add_new(args[0] if args else os.path.dirname(os.path.dirname(HERE)))
    else:
        main()
