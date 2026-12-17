# -*- coding: utf-8 -*-
"""
تقييم «عقل الفهم» على بيانات val: دقة كل حقل (النوع، القطعة، الزي، اللون، المقاس، الزخارف...).

    python training/evaluate.py --backend rules          # الفهم المدمج (القاموس)
    python training/evaluate.py --backend planner        # النموذج المدرَّب (Ollama أو LM Studio)
"""
import argparse
import collections
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))


def internal_to_plan(u):
    """تحويل نتيجة brain.understand إلى صيغة الخطة للمقارنة."""
    if not u:
        return {}
    if u['mode'] == 'garment':
        return {'mode': 'garment', 'garment': u['garment'], 'family': u.get('family'), 'piece': u.get('piece'),
                'set': u.get('set') or None, 'color': u.get('color'), 'width_cm': u.get('width_cm')}
    if u['mode'] == 'karakou':
        r = u['req']
        base = {'flower': 3, 'leaf': 4, 'dot': 2, 'swirl': 1}
        motifs = {}
        for k, b in base.items():
            v = r['weights'].get(k, b)
            if v == 0:
                motifs[k] = 0
            elif v > b:
                motifs[k] = 3
        dens = {0.30: 'simple', 0.55: 'dense'}.get(r['density'])
        width = r.get('width')
        if width and r.get('size'):
            from dst_ai.design import karakou as K
            if K.width_for_size(r['part'], r['size']) == width:     # العرض محسوب من المقاس وليس مذكوراً
                width = None
        fam = r.get('family') if r.get('family') not in ('karakou', None) else None
        return {'mode': 'karakou', 'part': r['part'], 'family': fam, 'technique': r.get('technique'), 'size': r.get('size'),
                'width_cm': round(width / 10) if width else None,
                'motifs': motifs or None, 'density': dens, 'color': r.get('color'), 'accent': r.get('accent'),
                'fabric': u.get('fabric') if u.get('fabric') not in ('velvet', None) else None}
    s = u['spec']
    els = []
    for e in s['elements']:
        if e['type'] == 'text':
            els.append({'type': 'text', 'text': e.get('text'), 'color': e.get('color')})
        else:
            els.append({'type': 'shape', 'shape': e.get('shape'), 'color': e.get('color'), 'count': e.get('count', 1)})
    sz_cm = round(s['size_mm'] / 10) if s.get('_explicit_size') and s.get('size_mm') else None
    return {'mode': 'simple', 'elements': els, 'layout': s.get('layout') if s.get('layout') != 'row' else None,
            'size_cm': sz_cm}


FIELDS = {'karakou': ['part', 'family', 'technique', 'size', 'width_cm', 'motifs', 'density', 'color', 'accent'],
          'garment': ['garment', 'family', 'piece', 'set', 'color', 'width_cm'],
          'simple': ['elements', 'layout', 'size_cm']}


def norm_el(els):
    out = []
    for e in els or []:
        if e.get('type') == 'text':
            out.append(('text', str(e.get('text', '')).strip('"«» ').lower(), e.get('color')))
        else:
            out.append(('shape', e.get('shape'), e.get('color'), int(e.get('count') or 1)))
    return sorted(out, key=str)


def compare(gold, pred):
    res = {'mode': gold.get('mode') == pred.get('mode')}
    if not res['mode']:
        for f in FIELDS.get(gold.get('mode'), []):
            res[f] = False
        return res
    for f in FIELDS[gold['mode']]:
        g, p = gold.get(f), pred.get(f)
        if f == 'elements':
            res[f] = norm_el(g) == norm_el(p)
        elif f == 'motifs':
            # القيمة 1 = «مذكور بالقدر العادي»: تُهمَل في الطرفين معاً (كانت تُهمَل في التوقع فقط فيُحسب الصحيح خطأ)
            res[f] = {k: v for k, v in (g or {}).items() if v != 1} == {k: v for k, v in (p or {}).items() if v != 1}
        elif f in ('width_cm', 'size_cm'):
            res[f] = (g is None and p is None) or (g is not None and p is not None and abs(float(g) - float(p)) < 0.6)
        else:
            res[f] = (g or None) == (p or None)
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--backend', default='rules', choices=['rules', 'planner'])
    ap.add_argument('--file', default=os.path.join(HERE, 'data', 'val.jsonl'))
    ap.add_argument('--limit', type=int, default=0)
    ap.add_argument('--show', type=int, default=8, help='اطبع أمثلة من الأخطاء')
    a = ap.parse_args()
    from dst_ai.ai import brain
    rows = [json.loads(l) for l in open(a.file, encoding='utf-8')]
    if a.limit:
        rows = rows[:a.limit]
    tot = collections.Counter()
    ok = collections.Counter()
    by_lang = collections.defaultdict(lambda: [0, 0])
    bad = []
    for r in rows:
        text = r['messages'][1]['content']
        gold = json.loads(r['messages'][2]['content'])
        if a.backend == 'rules':
            pred = internal_to_plan(brain.understand(text, use_llm=False))
        else:
            pred = brain.ask_planner(text) or {}
        c = compare(gold, pred)
        for f, v in c.items():
            tot[f] += 1
            ok[f] += v
        allok = all(c.values())
        by_lang[r['lang']][0] += allok
        by_lang[r['lang']][1] += 1
        if not allok and len(bad) < a.show:
            bad.append((r['lang'], text, gold, pred))
    exact = sum(v[0] for v in by_lang.values()) / max(len(rows), 1)
    print('backend=%s  examples=%d  EXACT=%.1f%%' % (a.backend, len(rows), exact * 100))
    print('fields: ' + '  '.join('%s %.0f%%' % (f, 100 * ok[f] / tot[f]) for f in tot))
    print('languages: ' + '  '.join('%s %.0f%%' % (l, 100 * v[0] / v[1]) for l, v in sorted(by_lang.items())))
    for lang, text, gold, pred in bad:
        print('\n[%s] %s\n  gold: %s\n  pred: %s' % (lang, text, json.dumps(gold, ensure_ascii=False), json.dumps(pred, ensure_ascii=False)))


if __name__ == '__main__':
    main()
