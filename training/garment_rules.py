"""قواعد كل لباس × قطعة (أرقام فقط، بلا تصاميم) من cache/garment_labels.json → data/garment_rules.json (يُرفع مع البرنامج).

    python training/garment_rules.py
"""
import collections
import json
import os

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
PIECES = ('neck', 'back', 'chest', 'panel', 'sleeve', 'dfara', 'band', 'belt', 'strip', 'trousers', 'bottom')


def main():
    L = json.load(open(os.path.join(ROOT, 'cache', 'garment_labels.json'), encoding='utf-8'))
    G = collections.defaultdict(list)
    for o in L:
        if o['piece'] in PIECES:
            G[(o['family'], o['piece'])].append(o)
    rules = {}
    for (f, p), rs in G.items():
        if len(rs) < 6:
            continue
        a = lambda k, q=50: round(float(np.percentile([r[k] for r in rs if r[k] is not None], q)), 3)
        rules.setdefault(f, {})[p] = {
            'count': len(rs), 'w_mm': [a('w', 25), a('w'), a('w', 75)], 'h_mm': [a('h', 25), a('h'), a('h', 75)],
            'colors': a('colors'), 'geo': a('geo'), 'satin': a('satin'), 'curv': a('curv'), 'sym': a('sym'),
            'density': a('density')}
    out = os.path.join(ROOT, 'data', 'garment_rules.json')
    json.dump(rules, open(out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('wrote', out, {f: sorted(v) for f, v in rules.items()})


if __name__ == '__main__':
    main()
