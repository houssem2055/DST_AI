"""تصنيف كل ملف فعّال: القطعة (بالشكل) + عائلة اللباس (بالاسم ثم بالأسلوب).

القطعة: من الاسم إن وُجد، وإلا k-NN على «بصمة الشكل» (garment_vision) مدرَّب على الملفات المسمّاة،
        + قواعد واضحة: شريط أفقي (band)، شريط عمودي (strip)، زخرفة/شعار صغير (motif).
اللباس: من الاسم إن وُجد، وإلا من الأسلوب كما في المراجع (docs/GARMENTS_AR.md):
        هندسي ملوّن → قبائلي؛ ملوّن غير هندسي → روب/قندورة ملوّنة؛ لون واحد منحني → عائلة الكاراكو/الفرقاني (قطيفة).

    python training/garment_classify.py      # cache/garment_labels.json + ../تحليل_الأزياء/labels.html + sheets
"""
import collections
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import garment_vision as GV      # noqa: E402

LABELS = os.path.join(ROOT, 'cache', 'garment_labels.json')
# الرقبة والظهر والصدر تتشابه في الصورة (لوحة متناظرة كبيرة): k-NN يتنبأ بـ «لوحة» فقط (دقة 88% عند الثقة)
COARSE = {'neck': 'panel', 'back': 'panel', 'chest': 'panel', 'sleeve': 'sleeve', 'dfara': 'dfara', 'trousers': 'trousers',
          'belt': 'band'}
MIN_CONF = 0.6
FAMILY_OF_NAME = {'karakou': 'karakou', 'karakou?': None, 'gandoura': 'gandoura', 'kabyle': 'kabyle', 'chaoui': 'chaoui',
                  'caftan': 'caftan', 'abaya': 'robe', 'robe': 'robe', 'jupe': 'robe', 'belt': None, 'unknown': None}
FAMILY_AR = {'karakou': 'كاراكو / فرقاني (قطيفة، ذهبي)', 'gandoura': 'قندورة', 'kabyle': 'قبائلي', 'chaoui': 'شاوي',
             'caftan': 'قفطان', 'robe': 'روب / عباية ملوّنة', 'logo': 'شعار / رسم (ليس لباساً)'}
PIECE_AR = {'neck': 'رقبة', 'sleeve': 'كم', 'dfara': 'ضفيرة / حاشية', 'back': 'ظهر', 'trousers': 'سروال', 'chest': 'صدر / أمام',
            'belt': 'حزام', 'bottom': 'ذيل', 'band': 'شريط أفقي (قالون/حاشية)', 'strip': 'شريط عمودي (فتحة الأمام/جانب)',
            'motif': 'زخرفة منفردة', 'layout': 'مخطط لباس كامل', 'panel': 'لوحة (رقبة/ظهر/صدر)', 'other': 'غير محدد'}


def shape_rules(d):
    w, h = d['w'], d['h']
    if max(w, h) >= 2000 and d['colors'] >= 2:
        return 'layout'                                 # مخطط لباس كامل (عدة قطع في ملف واحد)
    if max(w, h) < 180:
        return 'motif'
    if w / max(h, 1) >= 3.5 and h < 160:
        return 'band'
    if h / max(w, 1) >= 3.0 and w < 160:
        return 'strip'
    return None


def style_family(d):
    if d['geo'] >= 0.19 and d['colors'] >= 2:
        return 'kabyle'
    if d['colors'] >= 3:
        return 'robe'
    return 'karakou'


def knn_piece(X, y, k=9):
    """y: قطعة أو None. يرجع (توقع، ثقة) لكل صف، مع استبعاد الصف نفسه (تقدير صادق للدقة)."""
    lab = np.array([i for i, t in enumerate(y) if t])
    L = X[lab]
    out = []
    for i in range(len(X)):
        d = ((L - X[i]) ** 2).sum(1)
        d[lab == i] = np.inf
        nn = np.argsort(d)[:k]
        votes = collections.Counter()
        for j, dist in zip(nn, d[nn]):
            votes[y[lab[j]]] += 1.0 / (1e-3 + np.sqrt(dist))
        p, v = votes.most_common(1)[0]
        out.append((p, v / sum(votes.values())))
    return out


def main():
    D = GV.designs()
    _, grid = GV.load()
    X = GV.feature_matrix(D, grid)
    named = [COARSE.get(d['piece']) for d in D]
    pred = knn_piece(X, named)
    # دقة على الملفات المسمّاة (بدون الملف نفسه)
    ok = [pred[i][0] == named[i] for i in range(len(D)) if named[i]]
    conf_ok = [pred[i][0] == named[i] for i in range(len(D)) if named[i] and pred[i][1] >= MIN_CONF]
    print('k-NN piece accuracy on named files: %.0f%% (n=%d); when confident: %.0f%% (n=%d)'
          % (100 * np.mean(ok), len(ok), 100 * np.mean(conf_ok), len(conf_ok)))
    out = []
    for i, d in enumerate(D):
        rule = shape_rules(d)
        if d['piece'] != 'other':
            piece, src = d['piece'], 'name'
            if rule == 'motif':
                piece, src = 'motif', 'shape'
        elif rule:
            piece, src = rule, 'shape'
        elif pred[i][1] >= MIN_CONF:
            piece, src = pred[i][0], 'knn'
            w, h = d['w'], d['h']
            if piece == 'sleeve' and h > 1.05 * w:          # الكم أفقي دائماً؛ العمودي الصغير زخرفة منفردة
                piece, src = ('motif', 'shape') if max(w, h) < 450 else ('other', 'none')
        else:
            piece, src = 'other', 'none'
        fam = FAMILY_OF_NAME.get(d['garment'])
        fsrc = 'name' if fam else 'style'
        if not fam:
            fam = style_family(d)
        if piece == 'motif' and d['sym'] is not None and d['sym'] < 0.55:
            fam, fsrc = 'logo', 'shape'             # رسم/شعار غير متناظر وصغير
        out.append({'file': d['file'], 'name': d['name'], 'piece': piece, 'piece_src': src, 'piece_conf': round(pred[i][1], 2),
                    'family': fam, 'family_src': fsrc, 'w': d['w'], 'h': d['h'], 'colors': d['colors'], 'geo': d['geo'],
                    'satin': d['satin'], 'curv': d['curv'], 'sym': d['sym'], 'density': d['density']})
    json.dump(out, open(LABELS, 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
    c = collections.Counter((o['family'], o['piece']) for o in out)
    print(collections.Counter(o['piece'] for o in out))
    print(collections.Counter(o['family'] for o in out))
    print(collections.Counter(o['piece_src'] for o in out))
    # أوراق صور للمراجعة: القطع المتوقعة بالشكل فقط (لم يذكرها الاسم)
    rng = np.random.default_rng(2)
    for p in ('panel', 'sleeve', 'dfara', 'trousers', 'band', 'strip', 'motif', 'layout', 'other'):
        ids = [i for i, o in enumerate(out) if o['piece'] == p and o['piece_src'] in ('knn', 'shape', 'none')]
        if ids:
            GV.sheet(sorted(rng.choice(ids, min(60, len(ids)), replace=False).tolist()), 'pred_' + p, cols=12)
    for f in ('kabyle', 'robe', 'karakou'):
        ids = [i for i, o in enumerate(out) if o['family'] == f and o['family_src'] == 'style']
        if ids:
            GV.sheet(sorted(rng.choice(ids, min(60, len(ids)), replace=False).tolist()), 'fam_' + f, cols=12)
    return out


if __name__ == '__main__':
    main()
