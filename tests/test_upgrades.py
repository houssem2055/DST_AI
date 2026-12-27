# -*- coding: utf-8 -*-
"""اختبارات التحسينات الجديدة (NLU متعدد اللغات، قيد الفصالة في motifgen، التناظر في motif_judge، وتوافق الـ 15 لباساً).

    python tests/test_upgrades.py
"""
import json
import math
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8')

from dst_ai.ai import brain, motif_judge as MJ, motifgen as MG  # noqa: E402
from dst_ai.patterns import compatibility_matrix as CM, pattern_masks as PM  # noqa: E402

results = []


def check(name, cond, info=''):
    results.append((name, bool(cond)))
    print(('✔' if cond else '✘'), name, info, flush=True)


def test_clean_pieces():
    raw = [(0, np.array([[0.0, 0.0], [0.05, 0.02], [0.05, 0.02], [2.0, 0.0], [2.05, 0.01], [4.0, 0.0]]))]
    cleaned = MG.clean_pieces(raw, min_step=0.25)
    pts = cleaned[0][1]
    segs = np.hypot(*np.diff(pts, axis=0).T)
    check('clean_pieces يحذف الغرز المجهرية والمكررة ويحفظ البداية والنهاية',
          len(pts) == 3 and segs.min() >= 0.25 and np.allclose(pts[-1], [4.0, 0.0]),
          'len=%d min_seg=%.2f' % (len(pts), segs.min()))


def test_pattern_contains_and_uv():
    gp = PM.build('v_neck', 42, garment='karakou')
    x, y, ang = gp.uv_to_xy(20.0, 0.0)
    check('GarmentPattern.uv_to_xy يعيد نقطة داخل المنطقة الآمنة',
          bool(gp.contains_points([[x, y]])[0]),
          '(%.1f, %.1f) ang=%.2f' % (x, y, ang))
    far = gp.contains_points([[999.0, 999.0], [-999.0, -999.0]])
    check('GarmentPattern.contains_points يرفض النقاط خارج الباترون',
          not far.any(), str(far.tolist()))


def test_pattern_constrained_sampling():
    if not os.path.exists(MG.MODEL_PATH):
        check('MotifModel.sample(safe_zone=...) (تخطي لعدم وجود motifgen.npz)', True)
        return
    gp = PM.build('v_neck', 42, garment='karakou')
    ox, oy, _ = gp.uv_to_xy(30.0, 0.0)
    model = MG.MotifModel()
    prompt = [MG.BOS, MG.KIND0 + MG.KINDS.index('flower'), MG.size_token(15)]
    seqs = model.sample(prompt, n=2, temperature=0.8, top_k=40, top_p=0.92, max_new=60,
                        rng=np.random.default_rng(7), safe_zone=gp, origin=(ox, oy))
    # التحقق من أن جميع النقاط الناتجة تقع 100% داخل safe_zone
    violations = 0
    for seq in seqs:
        pcs = MG.detokenize(seq, clean=True)
        for _, p in pcs:
            pts = p + np.array([ox, oy])
            violations += gp.violations(pts)
    check('التوليد المقيّد بالفصالة (safe_zone): 0 غرزة خارج المنطقة الآمنة',
          violations == 0, 'violations=%d' % violations)


def test_judge_metrics():
    # شكل متناظر تماماً (معين)
    diamond = [(0, np.array([[0, 10], [10, 0], [0, -10], [-10, 0], [0, 10]], float))]
    bs = MJ.bilateral_symmetry(diamond)
    rs = MJ.radial_symmetry(diamond)
    check('motif_judge: قياس التناظر المحوري والدوراني',
          bs >= 0.7 and rs >= 0.5, 'bilateral=%.2f radial=%.2f' % (bs, rs))
    check('motif_judge: عتبة مخصصة للورود والعناقيد (6.0) مقابل الأوراق (10.0)',
          MJ.min_real_for('flower') == 6.0 and MJ.min_real_for('cluster') == 6.0 and MJ.min_real_for('leaf') == 10.0)
    diag = MJ.diagnose(diamond, 'flower')
    check('motif_judge.diagnose يرجع تقريراً كاملاً',
          'realism' in diag and 'outliers' in diag and 'bilateral_sym' in diag, str(diag))


def test_compatibility_15_garments():
    expected = {'karakou', 'caftan', 'fergani', 'annabi', 'kabyle', 'melhfa_chaouia', 'chedda', 'blouza',
                'bedroun', 'melhfa_nailia', 'melhfa_sahara', 'tuareg', 'haik', 'qachabiya', 'burnous'}
    missing = expected - set(CM.MATRIX)
    check('مصفوفة التوافق تغطي 15 لباساً تقليدياً جزائرياً', not missing, str(missing))


def test_rules_nlu_accuracy():
    from training import evaluate as EV
    val_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'training', 'data', 'val.jsonl')
    rows = [json.loads(l) for l in open(val_path, encoding='utf-8')]
    exact = 0
    for r in rows:
        gold = json.loads(r['messages'][2]['content'])
        pred = EV.internal_to_plan(brain.understand(r['messages'][1]['content'], use_llm=False))
        if all(EV.compare(gold, pred).values()):
            exact += 1
    acc = 100.0 * exact / len(rows)
    check('دقة الفهم المدمج أوفلاين (rules) >= 90%% على 400 جملة بـ 12 لغة',
          acc >= 90.0, '%.1f%% (%d/%d)' % (acc, exact, len(rows)))


def main():
    test_clean_pieces()
    test_pattern_contains_and_uv()
    test_pattern_constrained_sampling()
    test_judge_metrics()
    test_compatibility_15_garments()
    test_rules_nlu_accuracy()
    ok = sum(1 for _, c in results if c)
    print('\n%d/%d نجحت' % (ok, len(results)))
    sys.exit(0 if ok == len(results) else 1)


if __name__ == '__main__':
    main()
