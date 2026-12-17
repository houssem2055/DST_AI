# -*- coding: utf-8 -*-
"""اختبارات الترقية القصوى لكل أنظمة DST_AI (AI مستقل، NLU >=95%، 2-opt و auto_repair_all، SVG + ورقة الورشة،
أطقم الكوتور الكاملة، عزل خلفية الصورة، أدوات التصميم اليدوي الاحترافية، واجهة/CLI/MCP).

    python tests/test_max_features.py
"""
import inspect
import json
import os
import shutil
import subprocess
import sys
import tempfile

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8')

results = []
TMP = tempfile.mkdtemp(prefix='dst_max_')


def check(name, cond, info=''):
    results.append((name, bool(cond)))
    print(('✔' if cond else '✘'), name, info, flush=True)


def test_standalone_colab_imports():
    iso = os.path.join(TMP, 'standalone')
    os.makedirs(iso, exist_ok=True)
    shutil.copy(os.path.join(ROOT, 'dst_ai', 'ai', 'motifgen.py'), os.path.join(iso, 'motifgen.py'))
    shutil.copy(os.path.join(ROOT, 'dst_ai', 'ai', 'motif_judge.py'), os.path.join(iso, 'motif_judge.py'))
    code = "import sys; sys.path.insert(0, '.'); import motifgen, motif_judge; print('OK', motifgen.VOCAB, len(motif_judge.KINDS))"
    r = subprocess.run([sys.executable, '-I', '-c', code], cwd=iso, capture_output=True, text=True, timeout=30)
    check('استيراد motifgen.py و motif_judge.py بشكل مستقل بدون حزمة dst_ai',
          r.returncode == 0 and 'OK 3739 5' in r.stdout, (r.stdout + r.stderr).strip())


def test_nlu_wxh_prefixes_and_accuracy():
    from dst_ai.ai import brain
    from dst_ai.design import karakou as K
    from training import evaluate as EV

    u1 = K.understand('صمم لي رقبة كراكو بطرز مقاس 32.4×58.9 سم')
    u2 = K.understand('design karakou back بمجبود 40.0x65.8 cm')
    u3 = K.understand('كم بفتلة')
    ok_cases = (
        u1 is not None and u1.get('technique') == 'terz' and abs((u1.get('width') or 0) - 324.0) < 1.0 and abs((u1.get('height') or 0) - 589.0) < 1.0
        and u2 is not None and u2.get('technique') == 'majboud' and abs((u2.get('width') or 0) - 400.0) < 1.0 and abs((u2.get('height') or 0) - 658.0) < 1.0
        and u3 is not None and u3.get('technique') == 'fetla' and u3.get('part') == 'sleeve'
    )
    check('تحليل الأبعاد W×H وبادئة الباء (بطرز/بفتلة/بمجبود)', ok_cases, str((u1 and u1.get('width'), u2 and u2.get('technique'), u3 and u3.get('technique'))))

    accs = []
    for fname in ('val.jsonl', 'media_planner_val.jsonl'):
        fpath = os.path.join(ROOT, 'training', 'data', fname)
        rows = [json.loads(l) for l in open(fpath, encoding='utf-8')]
        exact = sum(
            all(EV.compare(json.loads(r['messages'][2]['content']),
                           EV.internal_to_plan(brain.understand(r['messages'][1]['content'], use_llm=False))).values())
            for r in rows
        )
        accs.append((fname, 100.0 * exact / len(rows)))
    check('دقة NLU أوفلاين >= 95% على val.jsonl و media_planner_val.jsonl',
          all(a >= 95.0 for _, a in accs), ', '.join('%s=%.1f%%' % t for t in accs))


def test_rules_industrial_and_production_outputs():
    from dst_ai.engine import embroidery_engine as eng, production as P, rules as R

    # تصميم بغرز ساتان > 7 مم + كتل ألوان متكررة (مثل DST مستورد) + مسارات غير مرتبة + بؤرة تكدس
    pat = eng.Pattern(travel_max=3.0, max_stitch=12.0)
    pat.set_color('#c9a227')
    for x, y in [(0, 0), (80, 0), (2, 0), (82, 0)]:
        pat.move_to(x, y)
        pat.stitch(x, y + 9.5)       # > 7 مم للساتان
    pat.cmds.extend([('T',), ('C',)])
    pat.colors.append('#c9a227')     # كتلة لون ثانية متطابقة تماماً
    pat.need_tie_in = True
    pat.move_to(5, 5)
    for k in range(55):              # بؤرة تكدس داخل 2×2 مم
        pat.stitch(5 + (k % 2) * 0.4, 5 + (k % 3) * 0.4)
    pat.finish()

    rep = R.auto_repair_all(pat, fabric='velvet')
    chk = R.check(pat, fabric='velvet')
    hot = R.density_hotspots(pat)
    check('rules.auto_repair_all يدمج الألوان، يقلل القصات، يقسّم الساتان، ويخفف التكدّس',
          chk['ok'] and rep['colors_merged'] >= 1 and rep['satin_splits'] >= 1 and hot['hotspot_cells'] == 0 and len(pat.colors) == 1,
          str({k: v for k, v in rep.items() if k != 'pattern'}))

    svg_p = os.path.join(TMP, 'sample.svg')
    svg = P.export_svg(pat, svg_p, show_jumps=True)
    ws_p = os.path.join(TMP, 'sample_ws.html')
    ws = P.production_worksheet(pat, ws_p, title='اختبار ورشة', fabric='velvet')
    check('production.export_svg و production_worksheet ينتجان ملفات صالحة',
          '<svg' in svg and '<path d=' in svg and os.path.exists(svg_p)
          and os.path.exists(ws_p) and 'data:image/png;base64,' in open(ws_p, encoding='utf-8').read() and ws['ok'],
          str(ws))


def test_full_couture_garment_sets():
    from dst_ai.design import couture as CT
    bad = []
    karakou_dir = os.path.join(TMP, 'set_karakou')
    res_k = CT.couture_full_garment_set('karakou', size=42, seed=2026, out_dir=karakou_dir, worksheet=True)
    if len(res_k['pieces']) != 5 or not os.path.exists(res_k.get('manifest', '')):
        bad.append(('karakou_len_or_manifest', len(res_k['pieces'])))
    for g in ('caftan', 'fergani', 'kabyle', 'chedda', 'blouza', 'annabi'):
        gd = os.path.join(TMP, 'set_' + g)
        r = CT.couture_full_garment_set(g, size=42, seed=77, out_dir=gd, worksheet=True)
        if len(r['pieces']) < 3:
            bad.append((g, 'pieces<3'))
        for p in r['pieces']:
            if p['seam_violations'] != 0 or not p['machine_ok'] or not os.path.exists(p['path']) or not os.path.exists(p['worksheet']):
                bad.append((g, p['piece'], p['seam_violations'], p['machine_ok']))
    check('couture_full_garment_set لجميع الألبسة (7 أزياء، 0 هامش خياطة، 0 أخطاء، ورقات الورشة)',
          not bad, str(bad))


def test_photo_isolation_analyzer_and_manual_pro_tools():
    from dst_ai.design import digitize as DG, manual as M

    # صورة خلفية مخملية غامقة غير متجانسة + حلقة ذهبية في الوسط
    rgb = np.full((240, 240, 3), 25, np.uint8)
    yy, xx = np.ogrid[:240, :240]
    rgb[:, :, 0] = np.clip(35 + (xx // 12), 0, 255)  # تدرج بسيط في الخلفية
    ring = ((xx - 120) ** 2 + (yy - 120) ** 2 <= 65 ** 2) & ~((xx - 120) ** 2 + (yy - 120) ** 2 <= 25 ** 2)
    rgb[ring] = [212, 175, 55]

    iso = DG.isolate_foreground(rgb)
    an = DG.analyze_garment_photo(rgb)
    pat_img, fid = DG.image_to_pattern_exact(rgb, width_mm=70.0, ncolors=1, outline=True, clean_bg=True)
    check('عزل الخلفية وتحليل الصورة + مطابقة الشكل >= 75%',
          tuple(iso[0, 0]) == (255, 255, 255) and an['is_metallic'] and fid['fidelity_pct'] >= 75.0 and pat_img.stitch_count() > 300,
          str((an['recommended_garment'], an['recommended_technique'], fid['fidelity_pct'])))

    outer = M.shape('square', 0, 0, 40, style='fill', color='#C9A227')
    inner = M.shape('circle', 0, 0, 16, style='fill', color='#C9A227')
    punched = M.holes_punch(outer, [inner])
    offs = M.offset_outline([outer], distance_mm=2.5, kind='satin', count=2)
    petal = M.shape('oval', 0, 0, 8, style='fill', color='#7A2335')
    kalei = M.kaleidoscope([petal], n=6, cx=0, cy=0, radius_mm=15.0)
    branched = M.auto_branch(offs + kalei)
    pat_m = M.build([punched] + branched)
    check('أدوات manual الاحترافية: holes_punch + offset_outline + kaleidoscope + auto_branch',
          len(punched['rings']) >= 2 and len(offs) == 2 and len(kalei) == 6 and pat_m.stitch_count() > 500,
          'punched_rings=%d offs=%d kalei=%d stitches=%d' % (len(punched['rings']), len(offs), len(kalei), pat_m.stitch_count()))


def test_cli_mcp_and_ui_contracts():
    from dst_ai.cli import mcp_server as MCP
    from dst_ai.ui import app as UI_APP

    tool_names = {t['name'] for t in MCP.tools_list()}
    expected_mcp = {'couture_full_set', 'production_worksheet', 'split_hoop', 'analyze_photo'}
    pv_sig = inspect.signature(UI_APP.Preview.__init__)
    ui_ok = (
        'fabric' in pv_sig.parameters
        and hasattr(UI_APP.Preview, 'set_pattern')
        and hasattr(UI_APP.Preview, 'save_worksheet_svg')
        and hasattr(UI_APP.Inspector, 'auto_repair')
        and hasattr(UI_APP.CoutureScreen, 'generate_full_set')
    )
    check('خادم MCP يعرض الأدوات الأربع الجديدة و Preview/CoutureScreen مصلحة',
          expected_mcp.issubset(tool_names) and ui_ok, str(sorted(expected_mcp)))

    # تجربة CLI worksheet + analyze-photo + couture --full-set
    set_dir = os.path.join(TMP, 'cli_blouza')
    p1 = subprocess.run([sys.executable, 'dst_cli.py', 'couture', 'blouza', '--full-set', '--size', '40', '-o', set_dir],
                        cwd=ROOT, capture_output=True, text=True, encoding='utf-8', timeout=60)
    j1 = json.loads(p1.stdout)
    sample_dst = j1['pieces'][0]['path']
    ws_out = os.path.join(TMP, 'cli_ws.html')
    svg_out = os.path.join(TMP, 'cli_ws.svg')
    p2 = subprocess.run([sys.executable, 'dst_cli.py', 'worksheet', sample_dst, '-o', ws_out, '--svg', svg_out],
                        cwd=ROOT, capture_output=True, text=True, encoding='utf-8', timeout=60)
    j2 = json.loads(p2.stdout)
    check('سطر الأوامر dst_cli.py: couture --full-set و worksheet + svg يعملان بنجاح',
          j1.get('ok') and j2.get('ok') and os.path.exists(ws_out) and os.path.exists(svg_out),
          str((len(j1.get('pieces', [])), j2.get('hoop_parts'))))


def main():
    test_standalone_colab_imports()
    test_nlu_wxh_prefixes_and_accuracy()
    test_rules_industrial_and_production_outputs()
    test_full_couture_garment_sets()
    test_photo_isolation_analyzer_and_manual_pro_tools()
    test_cli_mcp_and_ui_contracts()
    ok = sum(1 for _, c in results if c)
    print('\n%d/%d نجحت' % (ok, len(results)))
    sys.exit(0 if ok == len(results) else 1)


if __name__ == '__main__':
    main()
