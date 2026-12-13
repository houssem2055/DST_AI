# -*- coding: utf-8 -*-
"""اختبارات محرّك الكوتور الجزائري (بلا تداخل، 0 هامش خياطة)، محسّن القصّات، وكاشف بؤر التكدّس.

    python tests/test_worldclass.py
"""
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8')

from dst_ai.ai import brain  # noqa: E402
from dst_ai.design import couture as CT  # noqa: E402
from dst_ai.engine import embroidery_engine as eng, precision, rules as R  # noqa: E402

results = []
TMP = tempfile.mkdtemp(prefix='dst_wc_')


def check(name, cond, info=''):
    results.append((name, bool(cond)))
    print(('✔' if cond else '✘'), name, info, flush=True)


def test_couture_karakou():
    pat, meta = CT.karakou_jacket_new(size=42, seed=2026)
    out = os.path.join(TMP, 'karakou.dst')
    eng.write_dst(pat, out, label='karakou')
    chk = R.check(pat, fabric='velvet')
    pr = precision.verify_safe(pat, out)
    check('كوتور كاراكو مفتوح: 0 هامش خياطة، 0 أخطاء ماكينة، دقة 100%',
          meta['seam_violations'] == 0 and chk['ok'] and pr.get('ok') and pat.stitch_count() >= 10000,
          'stitches=%d trims=%d seam=%d' % (pat.stitch_count(), chk['stats']['trims'], meta['seam_violations']))


def test_couture_kabyle_modern_and_traditional():
    pat_m, meta_m = CT.kabyle_bodice_rich(size=42, seed=42, style='modern')
    chk_m = R.check(pat_m, fabric='velvet')
    check('كوتور قبائلي عصري V: 0 هامش خياطة وسليم للماكينة',
          meta_m['seam_violations'] == 0 and chk_m['ok'] and pat_m.stitch_count() >= 25000,
          'stitches=%d seam=%d' % (pat_m.stitch_count(), meta_m['seam_violations']))

    pat_t, meta_t = CT.kabyle_bodice_rich(size=42, seed=42, style='traditional')
    chk_t = R.check(pat_t, fabric='woven')
    check('كوتور قبائلي تقليدي 40k: 0 هامش خياطة وسليم للماكينة',
          meta_t['seam_violations'] == 0 and chk_t['ok'] and pat_t.stitch_count() >= 38000,
          'stitches=%d seam=%d' % (pat_t.stitch_count(), meta_t['seam_violations']))


def test_trim_optimizer_and_hotspots():
    # تصميم عشوائي متفرق بمسارات غير مرتبة
    pat = eng.Pattern(travel_max=3.0)
    pat.set_color('#c9a227')
    coords = [(0, 0), (100, 0), (1, 0), (101, 0), (2, 0), (102, 0)]
    for x, y in coords:
        pat.move_to(x, y)
        pat.stitch(x, y + 5.0)
    pat.finish()
    before = R.check(pat)['stats']['trims']
    opt = R.optimize_trims(pat, travel_max=3.0)
    after = R.check(opt)['stats']['trims']
    check('rules.optimize_trims يقلّل القصّات والقفزات بذكاء',
          after < before, 'trims %d → %d' % (before, after))

    hot = R.density_hotspots(opt)
    check('rules.density_hotspots يكتشف بؤر التكدّس بدقة',
          hot['ok'] and hot['hotspot_cells'] == 0, str(hot))


def test_brain_routing():
    pat, summary, name, info = brain.make('سترة كاراكو جديد كلياً', lib=None, seed=7, use_llm=False)
    check('brain.make يوجّه «سترة كاراكو جديد كلياً» لمحرّك الكوتور الجديد بدون تحميل المكتبة',
          pat is not None and 'كلياً' in summary and pat.stitch_count() >= 10000,
          'stitches=%d' % (pat.stitch_count() if pat else 0))

    pat2, summary2, _, _ = brain.make('تصميم قبائلي عصري', lib=None, seed=7, use_llm=False)
    check('brain.make يوجّه «تصميم قبائلي عصري» لمحرّك الكوتور العصري بدون تحميل المكتبة',
          pat2 is not None and 'عصري' in summary2 and pat2.stitch_count() >= 25000,
          'stitches=%d' % (pat2.stitch_count() if pat2 else 0))


def test_couture_caftan_and_fergani_and_mcp():
    pat_c, meta_c = CT.caftan_front_new(size=44, seed=10)
    chk_c = R.check(pat_c, fabric='velvet')
    check('كوتور فتحة قفطان مقاس 44: 0 هامش خياطة وسليم للماكينة',
          meta_c['seam_violations'] == 0 and chk_c['ok'] and pat_c.stitch_count() >= 8000,
          'stitches=%d seam=%d' % (pat_c.stitch_count(), meta_c['seam_violations']))

    pat_f, meta_f = CT.fergani_bodice_new(size=42, seed=10)
    chk_f = R.check(pat_f, fabric='velvet')
    check('كوتور صدرية فرقاني قسنطيني (تتجنب البنسات): 0 هامش خياطة وسليم للماكينة',
          meta_f['seam_violations'] == 0 and chk_f['ok'] and pat_f.stitch_count() >= 8000,
          'stitches=%d seam=%d' % (pat_f.stitch_count(), meta_f['seam_violations']))

    from dst_ai.cli import mcp_server as MCP
    names = {t['name'] for t in MCP.tools_list()}
    check('خادم MCP يعرض أدوات couture و optimize_design',
          'couture' in names and 'optimize_design' in names, str(sorted(names)))


def main():
    test_couture_karakou()
    test_couture_kabyle_modern_and_traditional()
    test_couture_caftan_and_fergani_and_mcp()
    test_trim_optimizer_and_hotspots()
    test_brain_routing()
    ok = sum(1 for _, c in results if c)
    print('\n%d/%d نجحت' % (ok, len(results)))
    sys.exit(0 if ok == len(results) else 1)


if __name__ == '__main__':
    main()
