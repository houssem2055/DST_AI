"""نسخ «أطقم» قناة تيليجرام (منشور = لباس كامل: أمام، ظهر، كم…) إلى المكتبة، مع رقم الطقم في الاسم.

    python training/import_telegram_sets.py      # بعد training/telegram_posts.py

ينسخ فقط (لا ينقل ولا يكتب فوق شيء) إلى  Desktop/2026/<family>/<family>-<piece>-set<id>-<الاسم>.dst
الطقم = منشور فيه 3 قطع مسمّاة مختلفة على الأقل. اللباس من الاسم (gandoura/kabyle/caftan…) وإلا كاراكو
(القناة كلها كاراكو تقريباً — راجعتُ صور المنشورات).
"""
import json
import os
import re
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, ROOT)
from dst_ai import library_root  # noqa: E402
LIB = library_root()
import garment_analysis as GA      # noqa: E402

TOKEN = {'neck': 'rakba', 'chest': 'rakba', 'back': 'dhar', 'sleeve': 'monche', 'dfara': 'dfara', 'bottom': 'dfara',
         'trousers': 'srwal'}
FAMILY = {'karakou': 'karakou', 'karakou?': 'karakou', 'gandoura': 'gandoura', 'kabyle': 'kabyle', 'caftan': 'caftan',
          'robe': 'robe', 'chaoui': 'chaoui'}


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    P = json.load(open(os.path.join(ROOT, 'cache', 'telegram_posts.json'), encoding='utf-8'))
    n_sets, n_files = 0, 0
    for p in P:
        items = []
        for f in p['files']:
            if not f.lower().endswith('.dst') or not os.path.exists(f):
                continue
            g, pc = GA.tag(f)
            if pc in TOKEN:
                items.append((f, g, TOKEN[pc]))
        if len({t for _, _, t in items}) < 3:
            continue
        fams = [FAMILY.get(g) for _, g, _ in items if FAMILY.get(g) and g not in ('karakou?',)]
        fam = max(set(fams), key=fams.count) if fams else 'karakou'
        n_sets += 1
        for f, _, tok in items:
            d = os.path.join(LIB, fam)
            os.makedirs(d, exist_ok=True)
            clean = re.sub(r'[^\w\- ]+', '', os.path.splitext(os.path.basename(f))[0]).strip()[:50]
            dst = os.path.join(d, '%s-%s-set%s-%s.dst' % (fam, tok, p['id'], clean))
            if not os.path.exists(dst):
                shutil.copy2(f, dst)
                n_files += 1
    print('sets', n_sets, 'files copied', n_files)


if __name__ == '__main__':
    main()
