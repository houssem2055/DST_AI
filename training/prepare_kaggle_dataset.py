# -*- coding: utf-8 -*-
"""
يجهّز مجلد مجموعة البيانات (Dataset) التي تُرفع إلى Kaggle لتدريب النموذجين:
    python training/prepare_kaggle_dataset.py
  → training/motif_data/kaggle_upload/   (داخل مجلد لا يُرفع إلى GitHub)

ينسخ ستة ملفات فقط، كلها خصائص تدريب مستخرجة أو كود، وليس فيها أي ملف تصميم خام:
  motifs.npz      إحداثيات غرز الزخارف المستخرجة (training/extract_motifs.py)، بلا أسماء ملفات
  motif_ref.npz   خصائص شكلية رقمية لحَكَم الشكل (cache/motif_ref.npz)
  train.jsonl / val.jsonl   جمل طلبات اصطناعية → خطة JSON (training/make_dataset.py)
  motifgen.py / motif_judge.py   كود النموذج والحَكَم
ثم يتحقق: لا امتدادات تطريز، لا designs.json (فيه مسارات ملفاتك)، ومفاتيح ملفات npz هي المتوقعة فقط.
"""
import json
import os
import shutil
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT = os.path.join(HERE, 'motif_data', 'kaggle_upload')

FILES = {
    'motifs.npz': os.path.join(HERE, 'motif_data', 'motifs.npz'),
    'motif_ref.npz': os.path.join(ROOT, 'cache', 'motif_ref.npz'),
    'train.jsonl': os.path.join(HERE, 'data', 'train.jsonl'),
    'val.jsonl': os.path.join(HERE, 'data', 'val.jsonl'),
    'motifgen.py': os.path.join(ROOT, 'dst_ai', 'ai', 'motifgen.py'),
    'motif_judge.py': os.path.join(ROOT, 'dst_ai', 'ai', 'motif_judge.py'),
}
# ما يُسمح أن يحتويه كل ملف npz (أي مفتاح آخر = توقف)
NPZ_KEYS = {
    'motifs.npz': {'coords', 'piece_off', 'piece_col', 'motif_off', 'kind', 'size', 'src'},
    'motif_ref.npz': {k + s for k in ['flower', 'leaf', 'swirl', 'dot', 'cluster'] for s in ['_Z', '_mu', '_sd', '_self']},
}
RAW_EXT = ('.dst', '.emb', '.dgt', '.pes', '.jef', '.exp', '.vp3', '.pec', '.xxx', '.hus', '.vip', '.sew')
HOW = {
    'motifs.npz': 'python training/select_designs.py <folders>  ثم  python training/extract_motifs.py',
    'motif_ref.npz': 'python dst_ai/ai/motif_judge.py selftest   (يبني المرجع إن لم يوجد)',
    'train.jsonl': 'python training/make_dataset.py',
    'val.jsonl': 'python training/make_dataset.py',
}


def check(name, path):
    """يرفض أي ملف قد يكون تصميماً خاماً أو يحمل مسارات ملفات المستخدم."""
    if name.lower().endswith(RAW_EXT) or name == 'designs.json':
        sys.exit('STOP: %s is not training data' % name)
    if name.endswith('.npz'):
        z = np.load(path, allow_pickle=False)          # allow_pickle=False: أرقام فقط، لا كائنات ولا نصوص مخفية
        extra = set(z.files) - NPZ_KEYS[name]
        if extra:
            sys.exit('STOP: %s has unexpected arrays %s' % (name, sorted(extra)))
        for k in z.files:
            if z[k].dtype.kind not in 'fiu':
                sys.exit('STOP: %s[%s] is not numeric (%s)' % (name, k, z[k].dtype))
    elif name.endswith('.jsonl'):
        with open(path, encoding='utf-8') as f:
            for i, line in enumerate(f):
                row = json.loads(line)
                if set(row) - {'messages', 'lang'}:
                    sys.exit('STOP: %s line %d has unexpected fields %s' % (name, i + 1, sorted(set(row))))
                text = json.dumps(row, ensure_ascii=False).lower()
                if ':/' in text or ':\\\\' in text or any(e in text for e in ('.dst"', '.emb"')):
                    sys.exit('STOP: %s line %d looks like it contains a file path' % (name, i + 1))


def main():
    missing = [n for n, p in FILES.items() if not os.path.exists(p)]
    if missing:
        for n in missing:
            print('missing', n, '←', FILES[n], ('\n   build it with: ' + HOW[n]) if n in HOW else '')
        sys.exit(1)
    if os.path.isdir(OUT):
        shutil.rmtree(OUT)
    os.makedirs(OUT)
    total = 0
    for name, path in FILES.items():
        check(name, path)
        shutil.copy(path, os.path.join(OUT, name))
        size = os.path.getsize(path)
        total += size
        print('%-15s %8.1f MB  ok' % (name, size / 1e6))
    left = sorted(os.listdir(OUT))
    assert left == sorted(FILES), left                    # لا شيء غير الملفات الستة
    print('\n%d files, %.0f MB → %s' % (len(left), total / 1e6, OUT))
    print('Upload this folder to Kaggle as a PRIVATE dataset (see docs/KAGGLE_AR.md).')


if __name__ == '__main__':
    main()
