"""نسخ ملفات لباس معيّن (قندورة، قفطان…) من أماكن تصاميمك إلى المكتبة بأسماء تحمل القطعة.

    python training/import_garment_files.py gandoura caftan

ينسخ فقط (لا ينقل ولا يكتب فوق أي ملف) إلى  Desktop/2026/<family>/<family>-<piece>-<الاسم الأصلي>.dst
القطعة من التصنيف (cache/garment_labels.json): صدر/رقبة → rakba، ظهر → dhar، كم → monche، ضفيرة/ذيل → dfara.
تُترك المخططات الكاملة (> 1.5 م) والزخارف المنفردة والأشرطة العمودية.
"""
import json
import os
import re
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
LIB = os.path.dirname(ROOT)
TOKEN = {'neck': 'rakba', 'chest': 'rakba', 'back': 'dhar', 'sleeve': 'monche', 'dfara': 'dfara', 'bottom': 'dfara'}
BACK_WORDS = ('dos', 'dosss', 'dhar', 'dharr', 'dhr', 'dahr', 'dhare', 'arriere')
SLEEVE_WORDS = ('mnche', 'mnch', 'monche', 'manche', 'monch', 'kmam', 'mon')
DFARA_WORDS = ('dfira', 'dfara', 'dfar', 'dfr', 'dfare')


def piece_token(o):
    if o['h'] >= 1.6 * o['w'] and 60 <= o['w'] <= (450 if o['family'] == 'caftan' else 200) and o['h'] >= 350 and (o['sym'] or 0) >= 0.85             and (o['piece'] in ('strip', 'other') or '3arssa' in o['name'].lower()):
        return 'hafa'                     # شريط عمودي متناظر: حافة فتحة القفطان / الجنب
    if o['piece'] in TOKEN:
        return TOKEN[o['piece']]
    if o['piece'] == 'panel':
        words = re.split(r'[^a-z]+', o['name'].lower())
        if any(w in SLEEVE_WORDS for w in words):
            return 'monche'
        if any(w in DFARA_WORDS for w in words):
            return 'dfara'
        return 'dhar' if any(w in BACK_WORDS for w in words) else 'rakba'
    return None


def main(families):
    labels = json.load(open(os.path.join(ROOT, 'cache', 'garment_labels.json'), encoding='utf-8'))
    done = []
    for o in labels:
        if o['family'] not in families or max(o['w'], o['h']) > 1500:
            continue
        tok = piece_token(o)
        if o['family'] not in ('gandoura', 'caftan') and tok != 'hafa':
            continue                      # من الكاراكو نأخذ الأشرطة العمودية فقط (قوالب حافة الأمام)
        src = o['file']
        if not tok or not os.path.exists(src) or os.path.normcase(LIB) in os.path.normcase(os.path.abspath(src)):
            continue
        dst_dir = os.path.join(LIB, o['family'])
        os.makedirs(dst_dir, exist_ok=True)
        clean = re.sub(r'[^\w\- ]+', '', os.path.splitext(os.path.basename(src))[0]).strip()
        dst = os.path.join(dst_dir, '%s-%s-%s%s' % (o['family'], tok, clean, os.path.splitext(src)[1].lower()))
        if os.path.exists(dst):
            continue
        shutil.copy2(src, dst)
        done.append((o['family'], tok, os.path.basename(dst)))
    for d in done:
        print(*d)
    print('copied', len(done))


if __name__ == '__main__':
    main(sys.argv[1:] or ['gandoura', 'caftan'])
