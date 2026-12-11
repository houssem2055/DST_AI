"""تحليل «طريقة تصميم» كل لباس وكل قطعة من الملفات الفعّالة (training/motif_data/designs.json).

لكل ملف: اللباس (من اسم الملف والمجلد) + القطعة + خصائص التصميم:
المقاس، الاستطالة، التناظر، التقنية (ساتان/خطوط، هندسي، منحني)، عدد الألوان، كثافة الغرز.
ثم ملخص لكل (لباس × قطعة) وصفحة HTML بصور مصغرة للمراجعة.

    python training/garment_analysis.py            # يكتب ../تحليل_الأزياء/index.html و garments.json
الصفحة محلية فقط (فيها ملفات تصاميمك): لا تُرفع ولا تُنشر.
"""
import collections
import json
import os
import re
import sys
from multiprocessing import Pool, cpu_count

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)

GARMENTS = [   # (مفتاح، كلمات في المسار، الاسم)
    ('karakou', ['karak', 'karako', 'karakou', 'karko', 'kerko', 'kaarraakk', 'vestkarako', 'karkou', 'karaco', 'caraco'], 'كاراكو'),
    ('gandoura', ['gandoura', 'gnd', 'gndr', 'gandora', 'ganddoura', 'fergani', 'ferguani', 'constantinoise', 'qsantini'], 'قندورة'),
    ('kabyle', ['kabyle', 'kabil', 'kbayli', 'kabylie', 'berb', 'berbere', 'amazigh', 'ber', 'tqendurt'], 'قبائلي'),
    ('chaoui', ['chawi', 'chaoui', 'chaouiv', 'chaouia', 'mlahfa', 'melhfa'], 'شاوي'),
    ('caftan', ['cafton', 'caftan', 'kaftan', 'qaftan'], 'قفطان'),
    ('abaya', ['abaya', 'abaye'], 'عباية'),
    ('robe', ['robe', 'rob', 'roube', 'robehmra', 'dress', 'jba', 'jaba', 'djeba', 'jebba'], 'روب / جبة'),
    ('belt', ['hzam', 'ceinture', 'sabta', 'spta', 'sapta', 'mdama', 'medama'], 'حزام'),
    ('jupe', ['jupe', 'jup'], 'تنورة'),
]
PIECES = [
    ('neck', ['rakaba', 'rakba', 'rkaba', 'rakabe', 'col', 'cole', 'ragba', 'rakapa', 'encolure', 'yaka'], 'رقبة'),
    ('chest', ['sder', 'sdr', 'sdar', 'sadr', 'devant', 'avant', 'avt', 'dvnt', 'amam', 'avat', 'plastron'], 'صدر / أمام'),
    ('back', ['dhare', 'dhar', 'dos', 'dhr', 'dehar', 'dahr', 'dhrae', 'arriere', 'dosp'], 'ظهر'),
    ('sleeve', ['monche', 'manche', 'moneche', 'mounche', 'monch', 'mnch', 'manch', 'yed', 'kmam', 'manvhe'], 'كم'),
    ('dfara', ['dfara', 'dafara', 'dfra', 'dfare', 'dfr', 'defer', 'dfer', 'galon'], 'ضفيرة / حاشية'),
    ('bottom', ['bas', 'chutte', 'trane', 'traine', 'chuttep', 'tahti'], 'أسفل / ذيل'),
    ('trousers', ['srwale', 'serwal', 'sarwal', 'srwal', 'srwle', 'pantalon', 'pontalon', 'pantaon'], 'سروال'),
    ('belt', ['hzam', 'ceinture', 'sabta', 'spta', 'sapta'], 'حزام'),
]
G_AR = {k: ar for k, _, ar in GARMENTS}
P_AR = {k: ar for k, _, ar in PIECES}


def _tokens(path):
    rel = path.replace('\\', '/')
    for cut in ('/Desktop/2026/', '/Downloads/'):
        if cut in rel:
            rel = rel.split(cut, 1)[1]
    return re.split(r'[^a-z]+', rel.lower())


def tag(path):
    toks = _tokens(path)
    joined = ' '.join(toks)
    garment = next((k for k, ws, _ in GARMENTS for t in toks if t in ws or any(t.startswith(w) for w in ws if len(w) >= 5)), None)
    piece = next((k for k, ws, _ in PIECES for t in reversed(toks) if t in ws), None)
    if garment is None and piece in ('neck', 'sleeve', 'dfara', 'back', 'trousers') and 'robe' not in joined:
        garment = 'karakou?'          # قطع الكاراكو المعتادة بلا اسم لباس
    if piece is None and garment == 'belt':
        piece = 'belt'
    return garment or 'unknown', piece or 'other'


def _work(rec):
    import classify_styles as CS
    from dst_ai.engine import embroidery_engine as eng
    path = rec['file']
    f = CS.features(path)
    if f is None:
        return None
    try:
        p = eng.read_dst_fast(path)
        A, B, _ = eng.segment_arrays(p)
        P = np.vstack([A, B])
        cx = (P[:, 0].min() + P[:, 0].max()) / 2
        # تناظر يسار/يمين: نسبة الخلايا (2 مم) المشغولة التي لها مقابل في الجهة الأخرى
        g = 2.0
        q = np.unique(np.c_[np.round((P[:, 0] - cx) / g), np.round(P[:, 1] / g)].astype(int), axis=0)
        s = set(map(tuple, q))
        sym = float(np.mean([(-a, b) in s or (-a + 1, b) in s or (-a - 1, b) in s for a, b in q]))
    except Exception:
        sym = None
    g_, p_ = tag(path)
    w, h = rec['w_mm'], rec['h_mm']
    return {'file': path, 'name': os.path.splitext(os.path.basename(path))[0], 'garment': g_, 'piece': p_,
            'w': w, 'h': h, 'aspect': round(max(w, h) / max(min(w, h), 1), 2), 'n': rec['n'],
            'density': round(rec['n'] / max(w * h / 100, 1), 1),      # غرز لكل سم²
            'sym': None if sym is None else round(sym, 2), 'geo': f['geo'], 'satin': f['satin'], 'curv': f['curv'],
            'colors': f['colors'], 'thumb': f['thumb']}


def summarize(rows):
    out = []
    groups = collections.defaultdict(list)
    for r in rows:
        groups[(r['garment'], r['piece'])].append(r)
    for (g, p), rs in sorted(groups.items(), key=lambda kv: -len(kv[1])):
        def med(k):
            v = [r[k] for r in rs if r[k] is not None]
            return round(float(np.median(v)), 2) if v else None
        out.append({'garment': g, 'piece': p, 'count': len(rs), 'w_cm': round(med('w') / 10, 1), 'h_cm': round(med('h') / 10, 1),
                    'aspect': med('aspect'), 'sym': med('sym'), 'satin': med('satin'), 'geo': med('geo'), 'curv': med('curv'),
                    'colors': med('colors'), 'density': med('density'),
                    'lines_only': round(float(np.mean([r['satin'] < 0.15 for r in rs])), 2),
                    'examples': [r['name'] for r in rs[:6]]})
    return out


def describe(s):
    """جملة عربية تصف طريقة التصميم من الأرقام."""
    t = []
    t.append('%s × %s سم تقريباً' % (s['w_cm'], s['h_cm']))
    if s['aspect'] and s['aspect'] >= 3:
        t.append('شريط طويل')
    if s['sym'] is not None:
        t.append('متناظر' if s['sym'] >= 0.8 else ('شبه متناظر' if s['sym'] >= 0.6 else 'غير متناظر'))
    if s['lines_only'] >= 0.5:
        t.append('خطوط فقط (فتلة) في %d%% من الملفات' % (100 * s['lines_only']))
    else:
        t.append('ساتان/تعبئة')
    if s['geo'] is not None and s['geo'] >= 0.19:
        t.append('هندسي')
    elif s['curv'] is not None and s['curv'] >= 0.55:
        t.append('منحني نباتي')
    if s['colors'] and s['colors'] >= 3:
        t.append('ملوّن (%d ألوان)' % s['colors'])
    else:
        t.append('لون أو لونان')
    return '، '.join(t)


def main():
    D = json.load(open(os.path.join(HERE, 'motif_data', 'designs.json'), encoding='utf-8'))
    with Pool(max(1, cpu_count() - 1)) as pool:
        rows = [r for r in pool.imap(_work, D, chunksize=8) if r]
    summ = summarize(rows)
    for s in summ:
        s['method'] = describe(s)
    out_dir = os.path.join(os.path.dirname(os.path.dirname(HERE)), 'تحليل_الأزياء')
    os.makedirs(out_dir, exist_ok=True)
    json.dump({'summary': summ, 'designs': [{k: v for k, v in r.items() if k != 'thumb'} for r in rows]},
              open(os.path.join(out_dir, 'garments.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    # HTML للمراجعة
    by = collections.defaultdict(list)
    for r in rows:
        by[(r['garment'], r['piece'])].append(r)
    h = ['<!doctype html><html dir="rtl" lang="ar"><meta charset="utf-8"><title>تحليل الأزياء</title>',
         '<style>body{font-family:Tahoma,sans-serif;background:#f6f2ea;color:#2b1520;margin:24px}'
         'table{border-collapse:collapse;margin-bottom:24px}td,th{border:1px solid #d8cbb5;padding:4px 8px;font-size:13px}'
         'h2{margin-top:32px;color:#a8781f}.g img{width:110px;height:110px;object-fit:contain;background:#fff;margin:3px;border:1px solid #e5dccb}'
         '.g span{display:inline-block;text-align:center;font-size:10px;width:116px;vertical-align:top;word-break:break-all}</style>',
         '<h1>طريقة تصميم كل لباس وكل قطعة — من ملفاتك الفعّالة (%d ملف)</h1>' % len(rows),
         '<p>محلي فقط. صحّح أي خطأ في اسم اللباس أو القطعة أو الوصف.</p>',
         '<table><tr><th>اللباس</th><th>القطعة</th><th>عدد</th><th>الطريقة (من الأرقام)</th><th>تناظر</th><th>ساتان</th><th>هندسي</th><th>ألوان</th></tr>']
    for s in summ:
        h.append('<tr><td>%s</td><td>%s</td><td>%d</td><td>%s</td><td>%s</td><td>%s</td><td>%s</td><td>%s</td></tr>' % (
            G_AR.get(s['garment'], s['garment']), P_AR.get(s['piece'], s['piece']), s['count'], s['method'],
            s['sym'], s['satin'], s['geo'], s['colors']))
    h.append('</table>')
    for s in summ:
        if s['count'] < 3 or s['garment'] == 'unknown':
            continue
        rs = by[(s['garment'], s['piece'])][:24]
        h.append('<h2>%s — %s (%d)</h2><p>%s</p><div class="g">' % (G_AR.get(s['garment'], s['garment']), P_AR.get(s['piece'], s['piece']), s['count'], s['method']))
        h += ['<span><img src="data:image/png;base64,%s"><br>%s</span>' % (r['thumb'], r['name'][:40]) for r in rs]
        h.append('</div>')
    open(os.path.join(out_dir, 'index.html'), 'w', encoding='utf-8').write('\n'.join(h))
    for s in summ[:45]:
        print('%-10s %-9s %4d  %s' % (s['garment'], s['piece'], s['count'], s['method']))
    print('->', out_dir)


if __name__ == '__main__':
    main()
