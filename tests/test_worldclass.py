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


def test_couture_sleeve_back_blouza_chedda_and_set():
    pat_s, meta_s = CT.karakou_sleeve_new(size=42, seed=5)
    check('كوتور كم كاراكو (شبه منحرف): 0 هامش خياطة وسليم للماكينة',
          meta_s['seam_violations'] == 0 and R.check(pat_s, fabric='velvet')['ok'] and pat_s.stitch_count() >= 5000,
          'stitches=%d seam=%d' % (pat_s.stitch_count(), meta_s['seam_violations']))

    pat_b, meta_b = CT.karakou_back_new(size=42, seed=5, zipper=True)
    # التحقق من أن فراغ السحاب الخلفي (-9..+9 مم) فارغ من الغرز
    zip_hits = sum(1 for c in pat_b.cmds if c[0] == 'S' and abs(c[1]) < 9.0)
    check('كوتور ظهر كاراكو مع فراغ سحاب 20 مم: 0 في الهامش و0 في السحاب',
          meta_b['seam_violations'] == 0 and zip_hits == 0 and R.check(pat_b, fabric='velvet')['ok'],
          'stitches=%d zip_hits=%d' % (pat_b.stitch_count(), zip_hits))

    pat_bl, meta_bl = CT.blouza_yoke_new(size=42, seed=5)
    check('كوتور صدرية بلوزة وهرانية: 0 هامش خياطة وسليم للماكينة',
          meta_bl['seam_violations'] == 0 and R.check(pat_bl, fabric='light')['ok'] and pat_bl.stitch_count() >= 6000,
          'stitches=%d seam=%d' % (pat_bl.stitch_count(), meta_bl['seam_violations']))

    pat_ch, meta_ch = CT.chedda_front_new(size=42, seed=5)
    check('كوتور واجهة شدة تلمسانية: 0 هامش خياطة وسليم للماكينة',
          meta_ch['seam_violations'] == 0 and R.check(pat_ch, fabric='velvet')['ok'] and pat_ch.stitch_count() >= 10000,
          'stitches=%d seam=%d' % (pat_ch.stitch_count(), meta_ch['seam_violations']))

    fset = CT.couture_full_karakou_set(size=42, seed=9, out_dir=os.path.join(TMP, 'full_krk'), zipper=True)
    check('طقم سترة كاراكو جديد كلياً (4 قطع): 0 هامش خياطة في كل القطع',
          len(fset['pieces']) == 4 and all(p['seam_violations'] == 0 and os.path.exists(p['path']) for p in fset['pieces']),
          str([(p['piece'], p['stitches']) for p in fset['pieces']]))

    pat_r, sum_r, _, _ = brain.make('بلوزة وهرانية جديد كلياً', lib=None, seed=5, use_llm=False)
    check('brain.make يوجّه «بلوزة وهرانية جديد كلياً» لمحرّك الكوتور بدون تحميل المكتبة',
          pat_r is not None and pat_r.stitch_count() >= 6000,
          'stitches=%d' % (pat_r.stitch_count() if pat_r else 0))

    from dst_ai.ai import self_improve as SI
    from dst_ai.engine import production as P_
    import shutil
    # نسخة مؤقتة من الحالة وتقييم الورشة: الاختبار لا يغيّر الجينات الحقيقية ولا سجل الدورات
    real_state, real_fb = SI.STATE_PATH, P_.FEEDBACK_PATH
    SI.STATE_PATH = os.path.join(TMP, 'self_improve_state.json')
    P_.FEEDBACK_PATH = os.path.join(TMP, 'workshop_feedback.jsonl')
    if os.path.exists(real_state):
        shutil.copyfile(real_state, SI.STATE_PATH)
    try:
        st = SI.run_cycles(cycles=200, couture_probes=2, seed=99)
    finally:
        SI.STATE_PATH, P_.FEEDBACK_PATH = real_state, real_fb
    check('محرّك التعلّم الذاتي (self_improve) يحفظ البذور الأبطال تلقائياً',
          st['last_run']['cycles'] == 200 and len(st['champions']) >= 1,
          'total_cycles=%d champions=%d' % (st['total_cycles'], len(st['champions'])))

    from dst_ai.ui import app as UI_APP
    check('الواجهة الرسومية (app.py) تحتوي شاشة الكوتور والتعلّم الذاتي',
          hasattr(UI_APP, 'CoutureScreen') and any(k == 'couture' for k, _, _ in UI_APP.NAV))


def test_garment_differences_3m_and_image_fidelity():
    import numpy as np
    from dst_ai.patterns import compatibility_matrix as CM
    from dst_ai.design import digitize as DG

    # 1. الفروق بين الألبسة وأجزاء كل نوع
    diff = CM.compare_garments('karakou', 'kabyle')
    check('مقارنة الفروق بين الكاراكو والقبائلي: أجزاء وتقنيات حصرية دقيقة',
          'fouta' in diff['only_in_2_pieces'] and 'fetla' in diff['only_in_1_techniques'] and 'zigzag' in diff['only_in_2_techniques'],
          str((diff['only_in_1_techniques'], diff['only_in_2_pieces'])))

    # 2. تصميم عملاق يصل إلى 3 ملايين غرزة (3,000,000) + كتابة DST وفحص check_mega
    pat_3m, meta_3m = CT.mega_heritage_panel(target_stitches=3_000_000, seed=42)
    mega_chk = R.check_mega(pat_3m, max_stitches=3_000_000)
    dst_3m = os.path.join(TMP, 'mega_3m.dst')
    cnt_3m, _ = eng.write_dst(pat_3m, dst_3m, label='MEGA3M')
    check('تصميم عملاق (3 ملايين غرزة): التوليد + check_mega + حفظ DST بنجاح',
          2_500_000 <= pat_3m.stitch_count() <= 3_000_000 and mega_chk['ok'] and os.path.getsize(dst_3m) > 7_000_000,
          'stitches=%d records=%d size_mb=%.2f' % (pat_3m.stitch_count(), cnt_3m, os.path.getsize(dst_3m) / (1024 * 1024)))

    # 3. التحويل من صورة مرفوعة مع مطابقة الشكل (shape_fidelity)
    rgb = np.full((300, 300, 3), 255, np.uint8)
    yy, xx = np.ogrid[:300, :300]
    star_mask = ((xx - 150) ** 2 + (yy - 150) ** 2 <= 95 ** 2) & ~((xx - 150) ** 2 + (yy - 150) ** 2 <= 35 ** 2)
    rgb[star_mask] = [180, 20, 40]
    pat_img, fid = DG.image_to_pattern_exact(rgb, width_mm=80.0, ncolors=1, outline=True)
    check('التحويل من صورة مرفوعة: مطابقة عالية للشكل (shape_fidelity >= 75%%)',
          fid['fidelity_pct'] >= 75.0 and pat_img.stitch_count() > 500,
          str(fid))


def test_remaining_6_heritage_couture():
    bad = []
    for name, fn, fab in [
        ('annabi', lambda: CT.annabi_bodice_new(42, seed=3), 'velvet'),
        ('chaoui', lambda: CT.chaoui_melhfa_new(42, seed=3), 'light'),
        ('nailia', lambda: CT.nailia_dress_new(42, seed=3), 'light'),
        ('tuareg', lambda: CT.tuareg_chest_new(42, seed=3), 'light'),
        ('qachabiya', lambda: CT.qachabiya_burnous_new(42, seed=3, kind='qachabiya'), 'heavy'),
        ('burnous', lambda: CT.qachabiya_burnous_new(42, seed=3, kind='burnous'), 'heavy'),
        ('karakou_sarouel', lambda: CT.karakou_sarouel_new(42, seed=3), 'velvet'),
    ]:
        pat, meta = fn()
        chk = R.check(pat, fabric=fab)
        if meta['seam_violations'] != 0 or not chk['ok'] or pat.stitch_count() < 1500:
            bad.append((name, meta['seam_violations'], chk['ok'], pat.stitch_count()))
    check('استكمال كوتور باقي الألبسة (عنابية، شاوية، نايلية، تارقي، قشابية، برنوس، سروال): 0 هامش خياطة',
          not bad, str(bad))


def main():
    test_couture_karakou()
    test_couture_kabyle_modern_and_traditional()
    test_couture_caftan_and_fergani_and_mcp()
    test_couture_sleeve_back_blouza_chedda_and_set()
    test_trim_optimizer_and_hotspots()
    test_brain_routing()
    test_garment_differences_3m_and_image_fidelity()
    test_remaining_6_heritage_couture()
    ok = sum(1 for _, c in results if c)
    print('\n%d/%d نجحت' % (ok, len(results)))
    sys.exit(0 if ok == len(results) else 1)


if __name__ == '__main__':
    main()
