# -*- coding: utf-8 -*-
"""اختبارات الترقية الشاملة لجانب البرنامج (DST_AI v2.0 Software Upgrade).

يغطي:
  1. المسارات الديناميكية (output_dir / DST_AI_LIBRARY) وحزم التثبيت (pyproject.toml / setup.cfg / Dependabot / CI)
  2. المعاينة ثلاثية الأبعاد (rasterize_trueview) + القفزات وحدود الطارة
  3. جدول خيوط المصانع العالمية (Madeira 40 / Isacord 40) + ورقة الورشة HTML
  4. التحويل الهندسي الآمن للكثافة (transform_pattern: تكبير/تصغير/تدوير/مرآة/تلوين)
  5. المحوّل الموحّد ودفعات الصيغ (load_any_pattern + batch_convert: DST/PES/JEF/EXP/SVG/PNG/HTML)
  6. توحيد الأزياء الـ 15 بالكامل (garments.G + MATRIX + PIECE_CUTS: قشابية + برنوس)
  7. الترجمة ثلاثية اللغات (i18n: ar / fr / en)
  8. أوامر سطر الأوامر (doctor / convert / transform) وأدوات MCP الـ 20
  9. اختبار دخاني لواجهة Preview التفاعلية و ManualScreen.load_pattern

    python -u tests/test_software_upgrade.py
"""
import configparser
import json
import os
import subprocess
import sys
import tempfile
import tomllib

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8')

import dst_ai  # noqa: E402
from dst_ai.cli import mcp_server  # noqa: E402
from dst_ai.design import couture as CT, designer as dz, garments as GM, manual as M  # noqa: E402
from dst_ai.engine import embroidery_engine as eng, production as P, rules as R  # noqa: E402
from dst_ai.patterns import compatibility_matrix as CM, full_set as FS  # noqa: E402
from dst_ai.ui import i18n  # noqa: E402

results = []


def check(name, cond, info=''):
    results.append((name, bool(cond)))
    print(('✔' if cond else '✘'), name, info, flush=True)


def _sample_pat():
    objs = [
        M.shape('heart', 0, 0, 34.0, style='fill', color='#C9A227'),
        M.shape('heart', 0, 0, 34.0, style='satin', color='#7A2335'),
    ]
    p = M.build(objs, fabric='velvet')
    R.autofix(p)
    return p


def test_dynamic_paths_and_packaging():
    prev_env = os.environ.get('DST_AI_LIBRARY')
    with tempfile.TemporaryDirectory() as tmp:
        try:
            os.environ['DST_AI_LIBRARY'] = tmp
            od = dst_ai.output_dir()
            check('output_dir() يتحدّث ديناميكياً حسب DST_AI_LIBRARY',
                  os.path.abspath(od) == os.path.abspath(os.path.join(tmp, 'تصاميم_جديدة')), od)
        finally:
            if prev_env is None:
                os.environ.pop('DST_AI_LIBRARY', None)
            else:
                os.environ['DST_AI_LIBRARY'] = prev_env
            dst_ai.output_dir()

    with open(os.path.join(ROOT, 'pyproject.toml'), 'rb') as f:
        pyp = tomllib.load(f)
    cp = configparser.ConfigParser()
    cp.read(os.path.join(ROOT, 'setup.cfg'), encoding='utf-8')
    has_gh = (
        os.path.exists(os.path.join(ROOT, '.github', 'dependabot.yml'))
        and os.path.exists(os.path.join(ROOT, '.github', 'workflows', 'ci.yml'))
        and os.path.exists(os.path.join(ROOT, 'requirements-training.txt'))
    )
    check('ملفات الحزم و GitHub Dependency Graph صالحة (pyproject + setup.cfg + CI)',
          pyp['project']['version'] == '2.0.0'
          and 'dst-ai-cli' in pyp['project'].get('scripts', {})
          and 'dst-ai' in pyp['project'].get('gui-scripts', {})
          and cp.get('metadata', 'version') == '2.0.0'
          and has_gh,
          'v=%s' % pyp['project']['version'])


def test_trueview_and_thread_charts():
    pat = _sample_pat()
    img = eng.rasterize_trueview(pat, 360, 360, 5.0, 180.0, 180.0, show_jumps=True, hoop_mm=(200, 300))
    hm = eng.rasterize_heatmap(pat, 360, 360, 5.0, 180.0, 180.0)
    check('rasterize_trueview و rasterize_heatmap ينتجان صور RGB بحدود الطارة وخريطة الكثافة',
          img.shape == (360, 360, 3) and img.dtype.name == 'uint8' and int(img.std()) > 5
          and hm.shape == (360, 360, 3) and hm.dtype.name == 'uint8' and int(hm.std()) > 3,
          str(img.shape))

    m_gold = P.match_thread('#C9A227', 'madeira_40')
    m_burg = P.match_thread('#7A2335', 'isacord_40')
    tbl = P.palette_thread_table(pat)
    check('match_thread & palette_thread_table يطابق Madeira 40 و Isacord 40',
          m_gold['code'] == '1025' and m_burg['code'] == '2222' and len(tbl) >= 2,
          'gold=%s burg=%s' % (m_gold['code'], m_burg['code']))

    with tempfile.TemporaryDirectory() as tmp:
        hp = os.path.join(tmp, 'sheet.html')
        res = P.production_worksheet(pat, hp, title='Test Karakou')
        html_txt = open(hp, encoding='utf-8').read()
        check('production_worksheet يضمّن رموز Madeira 40 و Isacord 40',
              res['ok'] and 'Madeira' in html_txt and 'Isacord' in html_txt and m_gold['code'] in html_txt)


def test_transform_pattern():
    pat = _sample_pat()
    x0, y0, x1, y1 = pat.bounds()
    w0, h0 = x1 - x0, y1 - y0

    up, rep_up = P.transform_pattern(pat, scale=1.6)
    chk_up = R.check(up)
    ux0, uy0, ux1, uy1 = up.bounds()
    check('transform_pattern (تكبير 160%): يحافظ على سلامة الماكينة ويقسّم الغرز الطويلة',
          chk_up['ok'] and abs((ux1 - ux0) - w0 * 1.6) < 2.5,
          'st %d->%d w=%.1f' % (pat.stitch_count(), up.stitch_count(), ux1 - ux0))

    dn, rep_dn = P.transform_pattern(pat, scale=0.55)
    check('transform_pattern (تصغير 55%): يحذف الغرز المجهرية وسليم للماكينة',
          R.check(dn)['ok'] and dn.stitch_count() > 50,
          'st=%d' % dn.stitch_count())

    rot, _ = P.transform_pattern(pat, rotate_deg=90.0, mirror_x=True, recolor=['#15803D', '#1D4ED8'])
    rx0, ry0, rx1, ry1 = rot.bounds()
    check('transform_pattern (تدوير 90° + مرآة + إعادة تلوين)',
          abs((rx1 - rx0) - h0) < 2.0 and abs((ry1 - ry0) - w0) < 2.0 and rot.colors[:2] == ['#15803D', '#1D4ED8'],
          'rot=%.1fx%.1f vs orig=%.1fx%.1f' % (rx1 - rx0, ry1 - ry0, w0, h0))


def test_batch_convert_and_loader():
    pat = _sample_pat()
    with tempfile.TemporaryDirectory() as tmp:
        src = os.path.join(tmp, 'src_heart.dst')
        outd = os.path.join(tmp, 'out')
        eng.write_dst(pat, src, label='SRC_HEART')
        res = P.batch_convert(src, outd, formats=('dst', 'pes', 'jef', 'exp', 'svg', 'png', 'html'))
        outs = res['converted'][0]['outputs'] if res['converted'] else {}
        reloaded = P.load_any_pattern(outs['pes'])
        bx0, by0, bx1, by1 = pat.bounds()
        px0, py0, px1, py1 = reloaded.bounds()
        bw, bh = bx1 - bx0, by1 - by0
        pw, ph = px1 - px0, py1 - py0
        check('batch_convert & load_any_pattern (DST->PES/JEF/EXP/SVG/PNG/HTML + قراءة PES بنفس الأبعاد)',
              res['ok'] and len(outs) == 7 and all(os.path.exists(v) for v in outs.values())
              and abs(pw - bw) < 0.6 and abs(ph - bh) < 0.6,
              'pes=%.1fx%.1f dst=%.1fx%.1f' % (pw, ph, bw, bh))


def test_unified_15_garments():
    ok_keys = set(GM.G) == set(CM.MATRIX) == set(FS.PIECE_CUTS) and len(GM.G) == 15
    u_q = GM.understand('فتحة قشابية')
    u_b = GM.understand('واجهة برنوس')
    with tempfile.TemporaryDirectory() as tmp:
        rq = FS.generate_full_set('qachabiya', size=42, style='rich', seed=2026, out_dir=os.path.join(tmp, 'q'))
        rb = FS.generate_full_set('burnous', size=42, style='rich', seed=2026, out_dir=os.path.join(tmp, 'b'))
    q_ok = rq['pieces'] and all(p['seam_violations'] == 0 for p in rq['pieces'])
    b_ok = rb['pieces'] and all(p['seam_violations'] == 0 for p in rb['pieces'])
    check('كتالوج الـ 15 زياً موحّد عبر garments و MATRIX و full_set (مع قشابية وبرنوس)',
          ok_keys and u_q and u_q[0] == 'qachabiya' and u_b and u_b[0] == 'burnous' and q_ok and b_ok,
          'counts=(%d,%d,%d)' % (len(GM.G), len(CM.MATRIX), len(FS.PIECE_CUTS)))


def test_i18n_trilingual():
    old_lang = i18n.LANG
    try:
        i18n.LANG = 'fr'
        i18n._compile()
        fr_lbl = i18n.tr('كوتور جديد')
        fr_hm = i18n.tr('خريطة الكثافة')
        fr_rel = i18n.tr('تخفيف الكثافة')
        fr_sub = i18n.tr('15 زيّاً من كل الجهات — اختر زيّاً ثم قطعة، أو ولّد الطقم كاملاً (DST + معاينة لكل قطعة)')
        i18n.LANG = 'en'
        i18n._compile()
        en_lbl = i18n.tr('3D واقعي')
        en_hm = i18n.tr('خريطة الكثافة')
        en_rel = i18n.tr('تخفيف الكثافة')
        en_v3 = i18n.tr('3 اقتراحات')
        en_q = i18n.tr('القشابية الجزائرية')
        check('i18n يترجم النصوص الجديدة بالفرنسية والإنجليزية',
              fr_lbl == 'Haute couture' and fr_hm == 'Carte de densité' and fr_rel == 'Réduire densité'
              and '15 tenues' in fr_sub
              and en_lbl == 'TrueView 3D' and en_hm == 'Density map' and en_rel == 'Relieve density'
              and en_v3 == '3 variations' and en_q == 'Algerian qachabiya',
              'fr=%s | en=%s' % (fr_lbl, en_lbl))
    finally:
        i18n.LANG = old_lang
        i18n._compile()


def test_cli_and_mcp():
    with tempfile.TemporaryDirectory() as tmp:
        pat = _sample_pat()
        src = os.path.join(tmp, 'cli_in.dst')
        tr_out = os.path.join(tmp, 'cli_tr.dst')
        conv_dir = os.path.join(tmp, 'conv')
        eng.write_dst(pat, src, label='CLI_IN')

        r_doc = subprocess.run([sys.executable, '-u', 'dst_cli.py', 'doctor'],
                               cwd=ROOT, capture_output=True, text=True, encoding='utf-8')
        d_doc = json.loads(r_doc.stdout)
        r_conv = subprocess.run([sys.executable, '-u', 'dst_cli.py', 'convert', src, '-o', conv_dir, '--to', 'pes,svg'],
                                cwd=ROOT, capture_output=True, text=True, encoding='utf-8')
        d_conv = json.loads(r_conv.stdout)
        r_tr = subprocess.run([sys.executable, '-u', 'dst_cli.py', 'transform', src, '-o', tr_out, '--scale', '1.2', '--rotate', '90', '--threads'],
                              cwd=ROOT, capture_output=True, text=True, encoding='utf-8')
        d_tr = json.loads(r_tr.stdout)
        v_dir = os.path.join(tmp, 'vars')
        r_var = subprocess.run([sys.executable, '-u', 'dst_cli.py', 'variations', 'سترة كاراكو جديد كلياً', '--count', '2', '-o', v_dir, '--no-llm'],
                               cwd=ROOT, capture_output=True, text=True, encoding='utf-8')
        d_var = json.loads(r_var.stdout)

        check('CLI doctor / convert / transform / variations تعمل بنجاح وتعيد JSON صريح',
              r_doc.returncode == 0 and d_doc.get('ok') and d_doc['catalog']['unified_15']
              and r_conv.returncode == 0 and d_conv.get('converted_count') == 1
              and r_tr.returncode == 0 and d_tr.get('ok') and len(d_tr.get('threads', [])) >= 1
              and r_var.returncode == 0 and d_var.get('ok') and d_var.get('count') == 2,
              'cli_ver=%s' % d_doc.get('version'))

        init = mcp_server.handle({'id': 1, 'method': 'initialize', 'params': {}})
        tlist = mcp_server.handle({'id': 2, 'method': 'tools/list', 'params': {}})
        tnames = {t['name'] for t in tlist['tools']}
        m_doc = json.loads(mcp_server.handle({'id': 3, 'method': 'tools/call', 'params': {'name': 'doctor', 'arguments': {}}})['content'][0]['text'])
        m_tr = json.loads(mcp_server.handle({'id': 4, 'method': 'tools/call', 'params': {'name': 'transform_design', 'arguments': {'file': src, 'output_path': os.path.join(tmp, 'mcp_tr.dst'), 'scale': 1.1, 'mirror_x': True}}})['content'][0]['text'])
        check('MCP initialize (2.0.0) و 21 أداة تشمل doctor / convert_format / transform_design / generate_variations',
              init['serverInfo']['version'] == '2.0.0'
              and {'doctor', 'convert_format', 'transform_design', 'generate_variations'} <= tnames
              and len(tnames) == 21
              and m_doc.get('ok') and m_tr.get('ok'),
              'tools=%d' % len(tnames))


def test_ui_smoke():
    import tkinter as tk
    from dst_ai.ui import app as ui_app, manual_ui
    try:
        root = tk.Tk()
        root.withdraw()
    except tk.TclError as ex:
        check('UI Smoke Test (تخطي في بيئة بلا شاشة: %s)' % ex, True)
        return
    try:
        ui_app.F.update(title=('Arial', 16, 'bold'), h2=('Arial', 13, 'bold'), h3=('Arial', 11, 'bold'),
                        body=('Arial', 10), bodym=('Arial', 10, 'bold'), small=('Arial', 9),
                        btn=('Arial', 10, 'bold'), num=('Arial', 13, 'bold'), score=('Arial', 20, 'bold'),
                        icon=('Arial', 12), icon_s=('Arial', 10), _icons=False)
        pv = ui_app.Preview(root)
        pat = _sample_pat()
        pv.show(pat, 'smoke_heart', 'velvet')
        pv.toggle_trueview()
        tv_was = pv.trueview
        pv.toggle_heatmap()
        hm_now = pv.heatmap and not pv.trueview
        rel_n = pv.relieve_density_now()
        pv._apply_recolor(['#C9A227'])
        pv.toggle_overlays()
        pv._apply_transform(scale=1.1, mirror_x=True)
        pv.reset_view()

        ms_cls = manual_ui.screen_class(vars(ui_app))
        dummy_app = type('DummyApp', (), {'lib': None, 'settings': {}, 'set_status': lambda *a: None})()
        ms = ms_cls(root, dummy_app)
        loaded_n = ms.load_pattern(pat, name='smoke')
        check('UI Smoke: Preview التفاعلية (3D/Heatmap/Relieve/Recolor/Overlays/Transform) + ManualScreen.load_pattern',
              tv_was and hm_now and rel_n >= 0 and pv.show_overlays and pv.zoom == 1.0 and loaded_n >= 1,
              'loaded_objs=%d' % loaded_n)
    finally:
        root.destroy()


def main():
    test_dynamic_paths_and_packaging()
    test_trueview_and_thread_charts()
    test_transform_pattern()
    test_batch_convert_and_loader()
    test_unified_15_garments()
    test_i18n_trilingual()
    test_cli_and_mcp()
    test_ui_smoke()
    passed = sum(1 for _, ok in results if ok)
    print('\nSummary: %d/%d passed' % (passed, len(results)), flush=True)
    return 0 if passed == len(results) else 1


if __name__ == '__main__':
    sys.exit(main())
