# -*- coding: utf-8 -*-
"""اختبارات الفصالة والمقاسات ومنع الخلط وأدوات الورشة (الخطوة 6 من خطة المستخدم).

    python tests/test_heritage_patterns.py
"""
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8')

from dst_ai.design import manual as M                                  # noqa: E402
from dst_ai.engine import embroidery_engine as eng, production as P, rules as R   # noqa: E402
from dst_ai.patterns import compatibility_matrix as CM, full_set as FS  # noqa: E402
from dst_ai.patterns import pattern_masks as PM, sizing_table as SZ     # noqa: E402

results = []
OUT = tempfile.mkdtemp(prefix='heritage_')


def check(name, cond, info=''):
    results.append((name, bool(cond)))
    print(('✔' if cond else '✘'), name, info, flush=True)


def flower():
    return [M.shape('flower', 0, 0, 24, color='#C9A227')]


def stitches(pat):
    return [(c[1], c[2]) for c in pat.cmds if c[0] == 'S']


def test_zero_seam_violation():
    bad = []
    for cut in PM.CUTS:
        for size in SZ.SIZES:
            gp = PM.build(cut, size, garment='karakou')
            objs = PM.clip_to_safe(PM.adaptive_layout(flower(), gp, size_mm=22), gp)
            if not objs:
                bad.append((cut, size, 'empty'))
                continue
            v = gp.violations(stitches(M.build(objs)))
            if v:
                bad.append((cut, size, v))
    check('0%% من الغرز في هامش الخياطة (12 مم) — %d قطعة × 10 مقاسات' % len(PM.CUTS), not bad, str(bad[:5]))


def test_no_motif_stretching_on_grading():
    for cut in ('v_neck', 'trapezoid_sleeve', 'hem_curve', 'straight_placket'):
        a = PM.adaptive_layout(flower(), PM.build(cut, 38), size_mm=24)
        b = PM.adaptive_layout(flower(), PM.build(cut, 48), size_mm=24)
        sa = max(M.bbox([a[0]])[2] - M.bbox([a[0]])[0], M.bbox([a[0]])[3] - M.bbox([a[0]])[1])
        sb = max(M.bbox([b[0]])[2] - M.bbox([b[0]])[0], M.bbox([b[0]])[3] - M.bbox([b[0]])[1])
        check('%s: الوردة في 48 = 38 (±10%%) والزيادة تكرارات' % cut, abs(sb - sa) <= 0.1 * sa and len(b) > len(a),
              '%.1f/%.1f مم، %d→%d' % (sa, sb, len(a), len(b)))


def test_strict_style_separation():
    try:
        CM.validate('karakou', 'neck', 'zigzag')
        check('رفض «زيقزاق قبائلي على رقبة كاراكو»', False)
    except CM.CompatibilityError as e:
        check('رفض «زيقزاق قبائلي على رقبة كاراكو»', e.suggestion == 'fetla', str(e))
    check('رفض «فوطة لقفطان»', any(l == 'error' for l, _, _ in CM.check('caftan', 'fouta')))
    check('رفض «كم 60 سم لمقاس 38»', any(l == 'error' for l, _, _ in CM.check('karakou', 'sleeve', size=38, width_mm=600)))
    check('قبول «فتلة على كاراكو قطيفة»', not CM.check('karakou', 'neck', 'fetla', 'velvet', spacing=0.4))
    check('التقنية من النص', CM.technique_from_text('رقبة كاراكو بالزيقزاق') == ['zigzag'])


def test_machine_safety_dst():
    r = FS.generate_full_set('karakou', 40, fabric='velvet', technique='fetla', seed=11, out_dir=os.path.join(OUT, 'set'))
    names = sorted(p['piece'] for p in r['pieces'])
    check('طقم الكاراكو: كل القطع', names == ['back', 'dfara', 'neck', 'sarouel', 'sleeve_L', 'sleeve_R'], str(names))
    from dst_ai.ui.app import pattern_from_dst
    for p in r['pieces']:
        pat = pattern_from_dst(p['path'])
        K, X, Y = eng.cmd_arrays(pat)
        errs = [m for l, m in R.check(pat)['issues'] if l == 'error'] if isinstance(R.check(pat), dict) else \
            [m for l, m in R.check(pat) if l == 'error']
        check('%s: لا أخطاء ماكينة، 0 في الهامش' % p['piece'], not errs and p['seam_violations'] == 0, str(errs[:2]))
    k = FS.generate_full_set('kabyle', 44, seed=2, out_dir=os.path.join(OUT, 'kab'), strict=False)
    check('الطقم القبائلي هندسي (لا ورود)', k['kind'] in FS.GEO_KINDS, k['kind'])


def test_rich_composition():
    import numpy as np
    for g, piece in (('karakou', 'neck'), ('kabyle', 'chest'), ('annabi', 'sleeve_R')):
        r = FS.generate_full_set(g, 42, seed=9, out_dir=os.path.join(OUT, 'rich_' + g), strict=False)
        p = [x for x in r['pieces'] if x['piece'] == piece][0]
        P = np.array(stitches(p['pattern']))
        L, Rr = (P[:, 0] < -1).sum(), (P[:, 0] > 1).sum()
        st = M.stats(p['pattern'])
        check('%s %s: غصن + زخارف متناظرة، قص قليل، 0 في الهامش' % (g, piece),
              p['motifs'] >= 20 and abs(L - Rr) <= 0.03 * max(L, Rr) and st['trims'] <= 15 and p['seam_violations'] == 0,
              '%d عنصر، يسار %d / يمين %d، قص %d' % (p['motifs'], L, Rr, st['trims']))
    a = FS.generate_full_set('karakou', 40, seed=4, out_dir=os.path.join(OUT, 's1'), style='simple')
    check('النمط البسيط ما زال متاحاً', all(x['seam_violations'] == 0 for x in a['pieces']))


def test_library_set():
    try:
        kit = FS.LibraryKit('karakou', 9)
    except Exception as ex:
        print('… المكتبة غير متاحة، تخطي:', ex)
        return
    check('زخارف من مكتبتك: وردة وورقة وبرعم', kit.main is not None and kit.leaf is not None and kit.bud is not None,
          str(kit.names))
    r = FS.generate_full_set('karakou', 42, seed=9, out_dir=os.path.join(OUT, 'lib'), style='library', strict=False)
    bad = [(p['piece'], p['seam_violations'], [m for l, m in R.check(p['pattern'])['issues'] if l == 'error'][:1])
           for p in r['pieces'] if p['seam_violations'] or any(l == 'error' for l, m in R.check(p['pattern'])['issues'])]
    check('طقم من مكتبتك: 0 في الهامش ولا أخطاء ماكينة', r['kind'].startswith('library:') and not bad, str(bad or r['kind']))


def test_workshop():
    r = FS.generate_full_set('caftan', 48, seed=3, out_dir=os.path.join(OUT, 'caf'))
    pat = r['pieces'][0]['pattern']
    parts = P.split_hoop(pat, (200, 300))
    ok = all((lambda b: b[2] - b[0] <= 180 and b[3] - b[1] <= 280)(p.bounds()) for p, c, ij in parts)
    n = sum(p.stitch_count() for p, c, ij in parts)
    check('تقسيم الطارة: كل جزء داخل 200×300 والغرز محفوظة', len(parts) >= 2 and ok and n >= pat.stitch_count(),
          '%d جزء، %d / %d' % (len(parts), n, pat.stitch_count()))
    check('علامات المطابقة لون أول في كل جزء', all(p.colors[0] == P.MARK_COLOR for p, c, ij in parts))
    b = P.add_basting(pat)
    check('غرزة التثبيت: لون مستقل في البداية', b.colors[0] == P.BASTE_COLOR and b.stitch_count() > pat.stitch_count())
    q = P.quote(pat, price_per_1k=50)
    check('التسعير', q['price'] > 0 and q['thread_m'] > 0 and q['minutes'] > 0, P.quote_text(q).replace('\n', ' | '))
    path = os.path.join(OUT, 'mock.png')
    P.mockup(pat, path, card=P.quote_text(q))
    check('صورة العرض للزبونة', os.path.getsize(path) > 5000)
    fb = os.path.join(OUT, 'fb.jsonl')
    P.record_feedback('approve', {'t': 1}, path=fb)
    P.record_feedback('reject', {'t': 2}, path=fb)
    check('تقييم الورشة محلياً', P.feedback_summary(fb) == {'approve': 1, 'reject': 1, 'total': 2})


for fn in (test_zero_seam_violation, test_no_motif_stretching_on_grading, test_strict_style_separation,
           test_machine_safety_dst, test_rich_composition, test_library_set, test_workshop):
    try:
        fn()
    except Exception as ex:
        import traceback
        traceback.print_exc()
        check(fn.__name__ + ' (استثناء)', False, str(ex))
fails = [r for r in results if not r[1]]
print('\n%d/%d نجحت — المخرجات في %s' % (len(results) - len(fails), len(results), OUT))
sys.exit(1 if fails else 0)
