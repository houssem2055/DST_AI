"""منشورات قناة تيليجرام المصدَّرة (result.json): كل منشور = صور + ملفات تطريز + نص، تُرسل معاً.

    python training/telegram_posts.py "<ChatExport folder>"   # cache/telegram_posts.json + إحصاءات

التجميع: رسائل متتالية بفارق ≤ 90 ثانية من نفس المرسل = منشور واحد.
"""
import json
import os
import sys

EMB = ('.dst', '.pes', '.emb', '.dgt', '.dsb', '.jef', '.exp')
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)


def text_of(m):
    t = m.get('text', '')
    if isinstance(t, list):
        t = ''.join(x if isinstance(x, str) else x.get('text', '') for x in t)
    return t.strip()


def posts(folder):
    d = json.load(open(os.path.join(folder, 'result.json'), encoding='utf-8'))
    out, cur, last = [], None, None
    for m in d['messages']:
        if m.get('type') != 'message':
            continue
        t = int(m['date_unixtime'])
        if cur is None or t - last > 90 or m.get('from_id') != cur['from_id']:
            cur = {'id': m['id'], 'date': m['date'], 'from_id': m.get('from_id'), 'photos': [], 'files': [], 'text': [],
                   'forwarded': bool(m.get('forwarded_from'))}
            out.append(cur)
        last = t
        if m.get('photo'):
            cur['photos'].append(os.path.join(folder, m['photo']))
        f = m.get('file')
        if f and os.path.splitext(f)[1].lower() in EMB:
            cur['files'].append(os.path.join(folder, f))
        elif f and os.path.splitext(f)[1].lower() in ('.jpg', '.jpeg', '.png'):
            cur['photos'].append(os.path.join(folder, f))
        tx = text_of(m)
        if tx:
            cur['text'].append(tx)
    return out


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    P = posts(sys.argv[1])
    json.dump(P, open(os.path.join(ROOT, 'cache', 'telegram_posts.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
    wf = [p for p in P if p['files']]
    print('posts', len(P), 'with files', len(wf), 'files', sum(len(p['files']) for p in wf),
          'with files+photo', sum(1 for p in wf if p['photos']), 'with files+text', sum(1 for p in wf if p['text']))
    import collections
    print('files per post', collections.Counter(min(len(p['files']), 10) for p in wf))
    for p in wf[::25][:40]:
        print(len(p['photos']), len(p['files']), ' | '.join(p['text'])[:140].replace('\n', ' '), '|', ', '.join(os.path.basename(f) for f in p['files'][:4]))
