# -*- coding: utf-8 -*-
"""
خادم MCP لبرنامج DST_AI (Model Context Protocol, stdio, JSON-RPC 2.0).
يسمح لأي تطبيق ذكاء اصطناعي يدعم MCP (Claude Desktop / Claude Code / غيرها) باستعمال أدوات البرنامج:

  design           تصميم من أي وصف (أي لغة/لهجة): كاراكو من مكتبتك أو أشكال وكتابة
  image_to_design  من صورة (أي دقة، JPG/PNG/...) إلى تصميم تطريز
  garment          الأزياء الجزائرية: الكتالوج، أو كل قطع زي (DST + PNG)
  search_library   بحث في مكتبة تصاميمك
  preview          صورة معاينة لأي ملف تطريز
  check_design     فحص ملف تطريز بقواعد الماكينة
  fabrics          أنواع القماش والإعدادات

بدون مكتبات إضافية. التشغيل:  python mcp_server.py
"""
import base64
import contextlib
import io
import json
import os
import sys
import traceback

from dst_ai import ROOT as HERE  # noqa: E402
sys.path.insert(0, HERE)

PROTOCOL = '2025-06-18'
_lib = None


def lib_root():
    import dst_ai
    return dst_ai.library_root()


def out_dir():
    import dst_ai
    d = dst_ai.output_dir()
    os.makedirs(d, exist_ok=True)
    return d


def get_lib():
    global _lib
    if _lib is None:
        from dst_ai.data import library as L
        _lib = L.Library(lib_root()).build()
    return _lib


def png_b64(pat, px=1400):
    import tempfile
    from dst_ai.engine import embroidery_engine as eng
    x0, y0, x1, y1 = pat.bounds()
    path = os.path.join(tempfile.gettempdir(), 'dstai_mcp_preview.png')
    eng.render_png(pat, path, px_per_mm=min(6, px / max(x1 - x0, y1 - y0, 1)))
    with open(path, 'rb') as f:
        return base64.b64encode(f.read()).decode()


def stats(pat):
    x0, y0, x1, y1 = pat.bounds()
    return {'width_cm': round((x1 - x0) / 10, 1), 'height_cm': round((y1 - y0) / 10, 1),
            'stitches': pat.stitch_count(), 'thread_colors_in_order': pat.colors}


def save(pat, path, name):
    from dst_ai.engine import embroidery_engine as eng
    if not path:
        base = os.path.join(out_dir(), name)
        path, i = base + '.dst', 1
        while os.path.exists(path):
            path = '%s_%d.dst' % (base, i)
            i += 1
    path = os.path.abspath(path)
    if os.path.isdir(path) or not os.path.splitext(path)[1]:     # مجلد فقط → اسم تلقائي داخله
        path = os.path.join(path, name + '.dst')
    os.makedirs(os.path.dirname(path), exist_ok=True)
    ext = os.path.splitext(path)[1].lower()
    from dst_ai.engine import wilcom
    if ext == '.emb' and not wilcom.available():   # بدون Wilcom لا يُكتب EMB: DST بنفس الاسم
        path, ext = os.path.splitext(path)[0] + '.dst', '.dst'
        EMB_NOTE[path] = ('Wilcom is not installed, so EMB cannot be written: saved as DST with the same name. '
                          'Open it in Wilcom, then File > Save As > EMB.')
    from dst_ai.engine import precision
    for _ in range(2):       # فحص الدقة بعد الكتابة (قراءة من القرص)، وإعادة الكتابة مرة عند الخطأ
        if ext == '.dst':
            eng.write_dst(pat, path, label=name)
        elif ext == '.emb':  # EMB حقيقي عبر محرك Wilcom المحلي (wilcom.py)
            if not wilcom.save_emb(pat, path, name).get('ok'):
                path, ext = os.path.splitext(path)[0] + '.dst', '.dst'
                EMB_NOTE[path] = 'Wilcom could not write EMB: saved as DST with the same name.'
                eng.write_dst(pat, path, label=name)
        else:
            eng.write_other_format(pat, path)
        PRECISION[path] = precision.verify_safe(pat, path)
        if PRECISION[path].get('ok') is not False:
            break
    return path


PRECISION = {}
EMB_NOTE = {}


def check_dict(chk):
    return {'ok': chk['ok'], 'stats': chk['stats'], 'issues': [{'level': l, 'message': m} for l, m in chk['issues']]}


# ----------------------------------------------------------------------------
# الأدوات
# ----------------------------------------------------------------------------
def t_design(a):
    from dst_ai.ai import brain
    u = brain.understand(a['text'], use_llm=a.get('use_local_llm', True))
    need_lib = False
    if u and u['mode'] == 'karakou':
        need_lib = u['req'].get('engine') not in ('new', 'classic')
    elif u and u['mode'] == 'garment':
        from dst_ai.design import garments as _G
        _g = _G.G[u['garment']]
        _pk = u['piece'] or next(iter(_g['pieces']))
        need_lib = _g['pieces'][_pk].get('how') in ('library', 'classic')
    lib = get_lib() if need_lib else None
    pat, summary, name, info = brain.make(a['text'], lib, a.get('seed'), fabric=a.get('fabric'),
                                          guides=a.get('guides', True), use_llm=a.get('use_local_llm', True),
                                          size_cm=a.get('width_cm'), density=a.get('density', 'normal'))
    if pat is None:
        return {'ok': False, 'error': summary}, None
    path = save(pat, a.get('output_path'), name)
    return {'ok': True, 'file': path, 'mode': info['mode'], 'seed': info.get('seed'), 'understood_by': info['how'],
            'summary': summary + '\n' + PRECISION.get(path, {}).get('message', ''), 'precision': PRECISION.get(path),
            'note': EMB_NOTE.get(path), 'verdict': info.get('verdict'), 'check': check_dict(info['check']), **stats(pat)}, pat


def t_image(a):
    from dst_ai.design import digitize as DG
    from dst_ai.engine import rules as R
    rgb = DG.load_image(a['image_path'])
    pat, fid = DG.image_to_pattern_exact(rgb, float(a.get('width_cm', 8)) * 10, int(a.get('colors', 0)),
                                         fabric=a.get('fabric', 'woven'), density=a.get('density', 'normal'),
                                         outline=a.get('outline', True))
    fixed = R.autofix(pat)
    chk = R.check(pat, fabric=a.get('fabric', 'woven'))
    name = os.path.splitext(os.path.basename(a['image_path']))[0]
    path = save(pat, a.get('output_path'), name)
    return {'ok': True, 'file': path, 'shape_fidelity': fid, 'autofixed_stitches': fixed,
            'check': check_dict(chk), 'precision': PRECISION.get(path), **stats(pat)}, pat


def t_search(a):
    lib = get_lib()
    ds = lib.search(part=a.get('part'), text=a.get('search'))
    return {'library': lib.root, 'total_designs': len(lib.designs), 'motifs': len(lib.motifs),
            'part_stats': {p: lib.part_stats(p) for p in ('neck', 'sleeve', 'dfara', 'back', 'trousers')},
            'results': [{'name': d['name'], 'part': d['part'], 'width_cm': round(d['w'] / 10, 1),
                         'height_cm': round(d['h'] / 10, 1), 'stitches': d['n'], 'path': d['path']}
                        for d in ds[:int(a.get('limit', 30))]]}, None


def _load_any(path):
    from dst_ai.engine import production as P
    return P.load_any_pattern(path)


def t_garment(a):
    """زي جزائري: بدون اسم = الكتالوج؛ مع اسم = كل القطع (أو قطعة واحدة بـ piece) في مجلد."""
    from dst_ai.design import garments
    from dst_ai.engine import quality
    from dst_ai.engine import rules as R
    name = (a.get('name') or '').strip()
    if not name:
        return {'ok': True, 'catalog': {k: {'name': g['ar'], 'region': g['region'], 'pieces': {pk: p['ar'] for pk, p in g['pieces'].items()}}
                                        for k, g in garments.G.items()}}, None
    gm = garments.understand(name)
    gk = name if name in garments.G else (gm[0] if gm else None)
    if not gk:
        return {'ok': False, 'error': 'unknown garment', 'known': list(garments.G)}, None
    pieces = list(garments.G[gk]['pieces'])
    if a.get('piece'):
        want = a['piece'].strip().lower()
        ar = {p: garments.G[gk]['pieces'][p]['ar'] for p in pieces}
        hit = [p for p in pieces if want == p or want in ar[p] or ar[p] in want]
        if not hit:
            return {'ok': False, 'error': 'unknown piece', 'pieces': ar}, None
        pieces = hit[:1]
    folder = a.get('output_dir') or os.path.join(out_dir(), gk)
    lib, files = get_lib(), []
    from dst_ai.engine import embroidery_engine as eng
    sid = garments.pick_set(lib, gk, a.get('seed')) if len(pieces) > 1 else None
    for pk in pieces:
        pat, summary, pname, meta = garments.make_piece(lib, gk, pk, a.get('seed'), name, set_id=sid)
        R.autofix(pat)
        ev = quality.evaluate(pat, 'neck', fabric=meta['fabric'], metallic=meta['metallic'])
        path = save(pat, os.path.join(folder, pname + '.dst'), pname)
        eng.render_png(pat, os.path.splitext(path)[0] + '.png', px_per_mm=2, max_px=1600)
        files.append({'piece': garments.G[gk]['pieces'][pk]['ar'], 'file': path, 'png': os.path.splitext(path)[0] + '.png',
                      'stitches': pat.stitch_count(), 'score': ev['score'], 'ok': ev['ok'], 'seed': meta.get('seed'),
                      'issues': [m for l, m in ev['check']['issues'] if l != 'info'][:3],
                      'precision': PRECISION.get(path, {}).get('message')})
    return {'ok': True, 'garment': garments.G[gk]['ar'], 'folder': folder, 'files': files}, None


def t_preview(a):
    pat = _load_any(a['file'])
    return {'ok': True, **stats(pat)}, pat


def t_check(a):
    from dst_ai.engine import quality
    pat = _load_any(a['file'])
    ev = quality.evaluate(pat, None, fabric=a.get('fabric', 'woven'), metallic=bool(a.get('metallic')), symmetric=False)
    return {**check_dict(ev['check']), 'verdict': {'score': ev['score'], 'ok': ev['ok'], 'reasons': ev['reasons'][:3]},
            **stats(pat)}, None


def t_fabrics(a):
    from dst_ai.engine import rules as R
    return {k: {'name': v['ar'], 'row_spacing_mm': v['spacing'], 'stitch_length_mm': v['stitch'],
                'pull_compensation_mm': v['pull'], 'underlay': v['underlay'], 'tip': v['tip']}
            for k, v in R.FABRICS.items()}, None


def t_couture(a):
    """Brand-new collision-free Algerian couture design (0 seam violations, 0 overlap)."""
    from dst_ai.design import couture as CT
    from dst_ai.engine import rules as R
    kind = a.get('kind', 'karakou')
    size = int(a.get('size', 42))
    seed = a.get('seed')
    density = a.get('density', 'normal')
    if kind == 'karakou':
        pat, meta = CT.karakou_jacket_new(size=size, seed=seed, density=density)
        fab = 'velvet'
    elif kind == 'karakou_sleeve':
        pat, meta = CT.karakou_sleeve_new(size=size, seed=seed)
        fab = 'velvet'
    elif kind == 'karakou_back':
        pat, meta = CT.karakou_back_new(size=size, seed=seed, zipper=bool(a.get('zipper')))
        fab = 'velvet'
    elif kind == 'caftan':
        pat, meta = CT.caftan_front_new(size=size, seed=seed, density=density)
        fab = 'velvet'
    elif kind == 'fergani':
        pat, meta = CT.fergani_bodice_new(size=size, seed=seed)
        fab = 'velvet'
    elif kind == 'blouza':
        pat, meta = CT.blouza_yoke_new(size=size, seed=seed)
        fab = 'light'
    elif kind == 'chedda':
        pat, meta = CT.chedda_front_new(size=size, seed=seed)
        fab = 'velvet'
    elif kind == 'karakou_sarouel':
        pat, meta = CT.karakou_sarouel_new(size=size, seed=seed)
        fab = 'velvet'
    elif kind == 'annabi':
        pat, meta = CT.annabi_bodice_new(size=size, seed=seed)
        fab = 'velvet'
    elif kind == 'chaoui':
        pat, meta = CT.chaoui_melhfa_new(size=size, seed=seed)
        fab = 'light'
    elif kind == 'nailia':
        pat, meta = CT.nailia_dress_new(size=size, seed=seed)
        fab = 'light'
    elif kind == 'tuareg':
        pat, meta = CT.tuareg_chest_new(size=size, seed=seed)
        fab = 'light'
    elif kind in ('qachabiya', 'burnous'):
        pat, meta = CT.qachabiya_burnous_new(size=size, seed=seed, kind=kind)
        fab = 'heavy'
    elif kind == 'kabyle_modern':
        pat, meta = CT.kabyle_bodice_rich(size=size, seed=seed, style='modern')
        fab = 'velvet'
    else:
        pat, meta = CT.kabyle_bodice_rich(size=size, seed=seed, style='traditional')
        fab = 'woven'
    chk = R.check(pat, fabric=fab)
    hot = R.density_hotspots(pat)
    path = save(pat, a.get('output_path'), 'couture_%s_%d' % (kind, size))
    return {'ok': True, 'file': path, 'kind': kind, 'meta': meta, 'check': check_dict(chk),
            'density_hotspots': hot, 'precision': PRECISION.get(path), **stats(pat)}, pat


def t_optimize(a):
    """Optimize trims/jumps, relieve needle-break density hotspots, and autofix an existing DST file."""
    from dst_ai.engine import rules as R
    pat = _load_any(a['file'])
    before = R.check(pat)['stats']
    opt = R.optimize_trims(pat)
    fixed = R.autofix(opt)
    hot_pre = R.density_hotspots(opt)
    relieved = R.relieve_hotspots(opt) if hot_pre['hotspot_cells'] > 0 else 0
    if relieved:
        fixed += R.autofix(opt)
    after = R.check(opt)['stats']
    hot = R.density_hotspots(opt)
    dst_out = a.get('output_path') or (os.path.splitext(a['file'])[0] + '_opt.dst')
    path = save(opt, dst_out, os.path.splitext(os.path.basename(dst_out))[0])
    return {'ok': True, 'file': path, 'before': before, 'after': after, 'autofixed': fixed,
            'hotspots_relieved': relieved, 'density_hotspots': hot, 'precision': PRECISION.get(path)}, opt


def t_compare_garments(a):
    """Compare two Algerian garments (parts, exclusive techniques, fabrics, differences) or describe one."""
    from dst_ai.patterns import compatibility_matrix as CM
    g1, g2 = a['garment1'], a.get('garment2')
    if g2:
        return {'ok': True, 'comparison': CM.compare_garments(g1, g2)}, None
    return {'ok': True, 'garment': CM.describe_garment(g1)}, None


def t_self_improve(a):
    """Run autonomous self-improvement cycles (default 10000) so the AI learns best seeds and motifs automatically."""
    from dst_ai.ai import self_improve as SI
    res = SI.run_cycles(cycles=int(a.get('cycles', 10000)), couture_probes=int(a.get('probes', 18)))
    return {'ok': True, 'total_cycles': res['total_cycles'], 'last_run': res['last_run'],
            'champions': {k: v[0]['seed'] for k, v in res['champions'].items() if v}}, None


def t_couture_full_set(a):
    """Generate a full multi-piece collision-free Algerian couture garment set with HTML worksheets."""
    from dst_ai.design import couture as CT
    garment = a.get('garment', 'karakou')
    size = int(a.get('size', 42))
    odir = a.get('output_dir') or os.path.join(out_dir(), 'set_%s_%d' % (garment, size))
    r = CT.couture_full_garment_set(
        garment, size=size, seed=a.get('seed'), density=a.get('density', 'normal'),
        out_dir=odir, zipper=bool(a.get('zipper', True)), basting=bool(a.get('basting', False)), worksheet=True,
    )
    return {'ok': all(p['seam_violations'] == 0 and p['machine_ok'] for p in r['pieces']),
            'garment': r['garment'], 'fabric': r['fabric'], 'size': r['size'], 'seed': r['seed'],
            'out_dir': r['out_dir'], 'manifest': r.get('manifest'),
            'pieces': [{k: v for k, v in p.items() if k != 'pattern'} for p in r['pieces']]}, None


def t_production_worksheet(a):
    """Generate HTML workshop production worksheet + SVG vector file + quote + multi-hoop info."""
    from dst_ai.engine import production as P
    pat = _load_any(a['file'])
    hoop_str = str(a.get('hoop', '200x300')).lower().replace('×', 'x')
    hw, hh = (float(v) for v in hoop_str.split('x'))
    base = os.path.splitext(a['file'])[0]
    html_out = a.get('output_path') or (base + '_worksheet.html')
    svg_out = a.get('svg_path') or (base + '.svg')
    title = os.path.splitext(os.path.basename(a['file']))[0]
    res = P.production_worksheet(pat, html_out, title=title, fabric=a.get('fabric', 'velvet'), hoop=(hw, hh))
    P.export_svg(pat, svg_out)
    return {'ok': True, 'svg': os.path.abspath(svg_out), **res}, None


def t_split_hoop(a):
    """Split an oversized embroidery file into multi-hoop parts with + alignment marks."""
    from dst_ai.engine import production as P
    pat = _load_any(a['file'])
    hoop_str = str(a.get('hoop', '200x300')).lower().replace('×', 'x')
    hw, hh = (float(v) for v in hoop_str.split('x'))
    parts = P.split_hoop(pat, (hw, hh))
    odir = a.get('output_dir') or (os.path.splitext(a['file'])[0] + '_parts')
    paths = P.save_parts(parts, odir, stem='part')
    return {'ok': True, 'dir': os.path.abspath(odir), 'count': len(paths),
            'parts': [{'file': p, 'stitches': pp.stitch_count()} for p, (pp, _, _) in zip(paths, parts)]}, None


def t_analyze_photo(a):
    """Analyze a garment/embroidery image offline and recommend garment, technique, fabric, and palette."""
    from dst_ai.design import digitize as DG
    rgb = DG.load_image(a['image_path'])
    return {'ok': True, 'image_path': os.path.abspath(a['image_path']), **DG.analyze_garment_photo(rgb)}, None


def t_ai_status(a):
    """Return full AI status (Planner GGUF/LM Studio, MotifGen neural bank, Visual RAG retriever, Self-Improve)."""
    from dst_ai.ai import brain
    srv = brain.ensure_planner_server() if a.get('start_llm') else None
    rep = brain.ai_report()
    res = {'ok': True, **rep}
    if srv is not None:
        res['server_action'] = srv
    if a.get('run_self_test'):
        st = brain.ai_self_test()
        res['self_test'] = st
        res['ok'] = bool(st['ok'])
    return res, None


def t_find_similar(a):
    """Find top-K visually and structurally similar designs from the user's 3,769+ indexed library designs."""
    from dst_ai.ai import retriever as RET
    from dst_ai.design import digitize as DG
    fp = a['file']
    ext = os.path.splitext(fp)[1].lower()
    ret = RET.get_retriever()
    top_k = int(a.get('top_k', 5))
    if ext in ('.png', '.jpg', '.jpeg', '.bmp', '.webp', '.gif', '.tif', '.tiff'):
        hits = ret.search_by_image(DG.load_image(fp), top_k=top_k, family=a.get('family'), piece=a.get('piece'))
    else:
        pat = _load_any(fp)
        hits = ret.search_by_pattern(pat, top_k=top_k, family=a.get('family'), piece=a.get('piece'),
                                     exclude_name=os.path.splitext(os.path.basename(fp))[0])
    return {'ok': True, 'file': os.path.abspath(fp), 'count': len(hits), 'matches': hits}, None


def t_design_from_photo(a):
    """Multimodal photo + text AI: analyze photo, retrieve library inspirations, generate couture/digitized DST."""
    from dst_ai.ai import brain
    mode = a.get('mode', 'auto')
    lib = get_lib() if (mode == 'library' or a.get('use_library')) else None
    pat, summary, name, info = brain.make_from_photo(
        a['image_path'], text=a.get('text', ''), lib=lib, seed=a.get('seed'),
        mode=mode, width_cm=a.get('width_cm'),
    )
    path = save(pat, a.get('output_path'), name)
    return {'ok': True, 'file': path, 'how': info.get('how'), 'summary': summary,
            'photo_analysis': info.get('photo_analysis'), 'similar_designs': info.get('similar_designs'),
            'verdict': info.get('verdict'), 'check': check_dict(info['check']),
            'precision': PRECISION.get(path), **stats(pat)}, pat


def t_convert_format(a):
    """Batch or single convert embroidery files to DST/PES/JEF/EXP/VP3/EMB/SVG/PNG/HTML."""
    from dst_ai.engine import production as P
    fmts = a.get('formats') or ['dst']
    if isinstance(fmts, str):
        fmts = [x.strip() for x in fmts.split(',') if x.strip()]
    odir = a.get('output_dir') or os.path.join(out_dir(), 'converted')
    res = P.batch_convert(
        a['input_path'], odir, formats=fmts,
        recursive=bool(a.get('recursive', False)),
        auto_repair=bool(a.get('auto_repair', False)),
        overwrite=bool(a.get('overwrite', False)),
    )
    return res, None


def t_transform_design(a):
    """Density-safe scale/rotate/mirror/recolor and match Madeira 40 / Isacord 40 thread chart codes."""
    from dst_ai.engine import production as P
    pat = P.load_any_pattern(a['file'])
    out_pat, rep = P.transform_pattern(
        pat, scale=float(a.get('scale', 1.0)), rotate_deg=float(a.get('rotate_deg', 0.0)),
        mirror_x=bool(a.get('mirror_x', False)), mirror_y=bool(a.get('mirror_y', False)),
        recolor=a.get('recolor'),
    )
    stem = os.path.splitext(os.path.basename(a['file']))[0] + '_tr'
    path = save(out_pat, a.get('output_path'), stem)
    return {'ok': rep['machine_ok'], 'file': path, 'transform': rep,
            'threads': P.palette_thread_table(out_pat),
            'precision': PRECISION.get(path), **stats(out_pat)}, out_pat


def t_doctor(a):
    """Return full software, engine, dependency, 15-garment catalog, and AI health report."""
    import dst_ai
    from dst_ai.ai import brain
    from dst_ai.design import garments as GM
    from dst_ai.engine import wilcom
    from dst_ai.patterns import compatibility_matrix as CM, full_set as FS
    deps = {}
    for mod in ('numpy', 'PIL', 'shapely', 'scipy', 'pyembroidery', 'onnxruntime'):
        try:
            m = __import__(mod)
            deps[mod] = getattr(m, '__version__', 'installed')
        except Exception:
            deps[mod] = None
    return {
        'ok': all(deps[k] is not None for k in ('numpy', 'PIL', 'shapely', 'scipy', 'pyembroidery')) and len(GM.G) == 15,
        'version': dst_ai.__version__,
        'dependencies': deps,
        'wilcom_available': wilcom.available(),
        'library_root': lib_root(),
        'output_dir': out_dir(),
        'catalog_15': len(GM.G) == 15 and len(CM.MATRIX) == 15 and len(FS.PIECE_CUTS) == 15,
        'ai': brain.ai_report(),
    }, None


def t_generate_variations(a):
    """Generate K ranked design variations from a single prompt, save DST files, and return scores."""
    from dst_ai.ai import brain
    count = max(1, min(6, int(a.get('count', 3))))
    vars_list = brain.make_variations(
        a['text'], lib=None, count=count,
        density=a.get('density', 'normal'), fabric=a.get('fabric'),
        use_llm=False, size_cm=a.get('width_cm'),
    )
    odir = a.get('output_dir') or os.path.join(out_dir(), 'variations')
    os.makedirs(odir, exist_ok=True)
    items = []
    for idx, v in enumerate(vars_list, 1):
        p = save(v['pattern'], os.path.join(odir, '%s_v%d.dst' % (v.get('name') or 'design', idx)))
        items.append({
            'rank': idx, 'file': p, 'score': v['score'], 'ok': v['ok'],
            'stitches': v['stitches'], 'hotspots': v['hotspots'],
            'seed': v.get('info', {}).get('seed'), 'summary': v['summary'],
        })
    return {'ok': bool(items), 'count': len(items), 'variations': items}, None


FABRIC_ENUM = ['woven', 'velvet', 'knit', 'light', 'heavy', 'towel']
_F = {'type': 'string', 'enum': FABRIC_ENUM}
_PV = {'type': 'boolean', 'description': 'attach PNG image (costs tokens); default: path only'}
# أوصاف قصيرة عمداً: كل حرف هنا يُرسل للنموذج في كل جلسة
TOOLS = {
    'design': (t_design, 'Make an embroidery DST from a short request in any language (karakou parts: neck/sleeve/dfara/back/trousers, or shapes+text). Returns file, score, issues.',
               {'text': {'type': 'string'}, 'output_path': {'type': 'string'}, 'seed': {'type': 'integer'},
                'width_cm': {'type': 'number'}, 'fabric': _F, 'preview': _PV}, ['text']),
    'image_to_design': (t_image, 'Convert an image (any format/resolution) to an embroidery DST.',
                        {'image_path': {'type': 'string'}, 'width_cm': {'type': 'number'},
                         'colors': {'type': 'integer', 'description': '0=auto'}, 'fabric': _F,
                         'outline': {'type': 'boolean'}, 'output_path': {'type': 'string'}, 'preview': _PV}, ['image_path']),
    'garment': (t_garment, 'Algerian traditional garment: no name = catalogue; name = make every piece (or one with piece) as DST+PNG.',
                {'name': {'type': 'string'}, 'piece': {'type': 'string'}, 'seed': {'type': 'integer'},
                 'output_dir': {'type': 'string'}}, []),
    'search_library': (t_search, "Search the user's DST library.",
                       {'part': {'type': 'string'}, 'search': {'type': 'string'}, 'limit': {'type': 'integer'}}, []),
    'preview': (t_preview, 'PNG preview of an embroidery file.', {'file': {'type': 'string'}, 'preview': _PV}, ['file']),
    'check_design': (t_check, 'Machine-safety check + judge score of an existing embroidery file.', {'file': {'type': 'string'}, 'fabric': _F, 'metallic': {'type': 'boolean'}}, ['file']),
    'couture': (t_couture, 'Generate a 100% brand-new collision-free Algerian couture piece across all 15 national garments with 0 seam violations.',
                {'kind': {'type': 'string', 'enum': ['karakou', 'karakou_sleeve', 'karakou_back', 'karakou_sarouel', 'caftan', 'fergani', 'annabi', 'blouza', 'chedda', 'kabyle_traditional', 'kabyle_modern', 'chaoui', 'nailia', 'tuareg', 'qachabiya', 'burnous']},
                 'size': {'type': 'integer'}, 'density': {'type': 'string', 'enum': ['normal', 'dense']},
                 'zipper': {'type': 'boolean'}, 'seed': {'type': 'integer'}, 'output_path': {'type': 'string'}, 'preview': _PV}, ['kind']),
    'optimize_design': (t_optimize, 'Reorder stitch paths to reduce trims/jumps and check needle-break density hotspots.',
                        {'file': {'type': 'string'}, 'output_path': {'type': 'string'}, 'preview': _PV}, ['file']),
    'self_improve': (t_self_improve, 'Run N autonomous self-improvement cycles (default 10000) to learn better couture seeds and motif priors.',
                     {'cycles': {'type': 'integer'}, 'probes': {'type': 'integer'}}, []),
    'compare_garments': (t_compare_garments, 'Show parts, techniques, fabrics, and differences between two Algerian garments.',
                         {'garment1': {'type': 'string'}, 'garment2': {'type': 'string'}}, ['garment1']),
    'couture_full_set': (t_couture_full_set, 'Generate a full multi-piece collision-free Algerian couture set (karakou, caftan, fergani, kabyle, chedda, blouza, annabi) with HTML worksheets.',
                         {'garment': {'type': 'string'}, 'size': {'type': 'integer'}, 'density': {'type': 'string', 'enum': ['normal', 'dense']},
                          'zipper': {'type': 'boolean'}, 'basting': {'type': 'boolean'}, 'seed': {'type': 'integer'}, 'output_dir': {'type': 'string'}}, ['garment']),
    'production_worksheet': (t_production_worksheet, 'Generate HTML workshop production tech-sheet, vector SVG, quote, and multi-hoop info.',
                             {'file': {'type': 'string'}, 'fabric': _F, 'hoop': {'type': 'string'}, 'output_path': {'type': 'string'}, 'svg_path': {'type': 'string'}}, ['file']),
    'split_hoop': (t_split_hoop, 'Split an oversized embroidery file into multi-hoop parts with + alignment marks.',
                   {'file': {'type': 'string'}, 'hoop': {'type': 'string'}, 'output_dir': {'type': 'string'}}, ['file']),
    'analyze_photo': (t_analyze_photo, 'Analyze a garment/embroidery image offline to recommend garment family, technique, fabric, and palette.',
                      {'image_path': {'type': 'string'}}, ['image_path']),
    'ai_status': (t_ai_status, 'Inspect status of all DST_AI AI models (Planner, MotifGen, Visual RAG, Self-Improve), optionally start LM Studio or run self-test.',
                  {'start_llm': {'type': 'boolean'}, 'run_self_test': {'type': 'boolean'}}, []),
    'find_similar': (t_find_similar, 'Find top-K visually and structurally similar library designs from an embroidery file or photo.',
                     {'file': {'type': 'string'}, 'top_k': {'type': 'integer'}, 'family': {'type': 'string'}, 'piece': {'type': 'string'}}, ['file']),
    'design_from_photo': (t_design_from_photo, 'Multimodal photo+text AI: analyze garment photo, retrieve matches, and generate couture or digitized DST.',
                          {'image_path': {'type': 'string'}, 'text': {'type': 'string'}, 'mode': {'type': 'string', 'enum': ['auto', 'couture', 'digitize', 'library']},
                           'width_cm': {'type': 'number'}, 'seed': {'type': 'integer'}, 'use_library': {'type': 'boolean'},
                           'output_path': {'type': 'string'}, 'preview': _PV}, ['image_path']),
    'convert_format': (t_convert_format, 'Batch/single convert embroidery files (DST/PES/JEF/EXP/VP3/EMB) to DST, PES, JEF, EXP, VP3, EMB, SVG, PNG, or HTML worksheet.',
                       {'input_path': {'type': 'string'}, 'output_dir': {'type': 'string'},
                        'formats': {'type': 'array', 'items': {'type': 'string'}},
                        'recursive': {'type': 'boolean'}, 'auto_repair': {'type': 'boolean'},
                        'overwrite': {'type': 'boolean'}}, ['input_path']),
    'transform_design': (t_transform_design, 'Scale (with density/stitch protection), rotate, mirror, recolor an embroidery file and match Madeira 40 / Isacord 40 thread codes.',
                         {'file': {'type': 'string'}, 'output_path': {'type': 'string'}, 'scale': {'type': 'number'},
                          'rotate_deg': {'type': 'number'}, 'mirror_x': {'type': 'boolean'}, 'mirror_y': {'type': 'boolean'},
                          'recolor': {'type': 'array', 'items': {'type': 'string'}}, 'preview': _PV}, ['file']),
    'doctor': (t_doctor, 'Run full DST_AI software, engine, Wilcom, library, 15-garment catalog, and AI diagnostics.', {}, []),
    'generate_variations': (t_generate_variations, 'Generate multiple distinct, quality-ranked embroidery variations from a single prompt.',
                            {'text': {'type': 'string'}, 'count': {'type': 'integer'}, 'width_cm': {'type': 'number'},
                             'density': {'type': 'string', 'enum': ['light', 'normal', 'dense']},
                             'fabric': _F, 'output_dir': {'type': 'string'}}, ['text']),
}


def compact(result):
    """نتيجة مختصرة: الحقول المهمة فقط، والتحذيرات بدون الملاحظات (info)."""
    if not isinstance(result, dict):
        return result
    out = {k: v for k, v in result.items() if k not in ('summary', 'check', 'understood_by', 'part_stats')}
    chk = result.get('check')
    if isinstance(chk, dict):
        out['issues'] = [i['message'] for i in chk.get('issues', []) if i['level'] != 'info'][:5]
        out['machine_ok'] = chk.get('ok')
    v = result.get('verdict')
    if isinstance(v, dict):
        out['verdict'] = {'score': v.get('score'), 'ok': v.get('ok')}
    if 'summary' in result:
        lines = [l for l in result['summary'].split('\n') if l.strip() and not l.startswith('فهمت (') and not l.startswith('(')]
        out['summary'] = ' | '.join(lines[:2])[:200]
    if isinstance(out.get('issues'), list) and out['issues'] and isinstance(out['issues'][0], dict):
        out['issues'] = [i['message'] for i in out['issues'] if i['level'] != 'info'][:5]
    if 'thread_colors_in_order' in out:
        out['colors'] = out.pop('thread_colors_in_order')
    if 'results' in out:
        out['results'] = [{'name': r['name'], 'part': r['part'], 'path': r['path']} for r in out['results']]
    return out


def tools_list():
    return [{'name': n, 'description': d, 'inputSchema': {'type': 'object', 'properties': p, 'required': r}}
            for n, (_, d, p, r) in TOOLS.items()]


def call(name, args):
    fn = TOOLS[name][0]
    args = args or {}
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):     # لا شيء يُطبع على stdout غير بروتوكول MCP
        result, pat = fn(args)
        if pat is not None and isinstance(result, dict):
            from dst_ai.engine import embroidery_engine as eng
            png = os.path.splitext(result.get('file') or os.path.join(out_dir(), 'preview.dst'))[0] + '.png'
            eng.render_png(pat, png, px_per_mm=2, max_px=1600)
            result['png'] = png
    full = os.environ.get('DSTAI_MCP_VERBOSE') == '1'
    text = json.dumps(result if full else compact(result), ensure_ascii=False, separators=(',', ':'))
    content = [{'type': 'text', 'text': text}]
    if pat is not None and args.get('preview'):
        content.append({'type': 'image', 'data': png_b64(pat, 900), 'mimeType': 'image/png'})
    return {'content': content, 'isError': bool(isinstance(result, dict) and result.get('ok') is False)}


def handle(msg):
    mid, method, params = msg.get('id'), msg.get('method'), msg.get('params') or {}
    if method == 'initialize':
        import dst_ai
        return {'protocolVersion': params.get('protocolVersion', PROTOCOL), 'capabilities': {'tools': {}},
                'serverInfo': {'name': 'dst-ai', 'version': dst_ai.__version__},
                'instructions': 'Offline embroidery tools. Use design for any request; report verdict and issues.'}
    if method == 'ping':
        return {}
    if method == 'tools/list':
        return {'tools': tools_list()}
    if method == 'tools/call':
        name = params.get('name')
        if name not in TOOLS:
            raise KeyError('unknown tool: %s' % name)
        try:
            return call(name, params.get('arguments'))
        except Exception as ex:
            traceback.print_exc(file=sys.stderr)
            return {'content': [{'type': 'text', 'text': 'Error: %s' % ex}], 'isError': True}
    if mid is None:
        return None   # إشعار (notification)
    raise NotImplementedError(method)


def main():
    out = sys.stdout.buffer
    for line in sys.stdin.buffer:
        line = line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line.decode('utf-8'))
        except Exception:
            continue
        mid = msg.get('id')
        try:
            res = handle(msg)
            if mid is None:
                continue
            resp = {'jsonrpc': '2.0', 'id': mid, 'result': res}
        except NotImplementedError as ex:
            resp = {'jsonrpc': '2.0', 'id': mid, 'error': {'code': -32601, 'message': 'Method not found: %s' % ex}}
        except Exception as ex:
            resp = {'jsonrpc': '2.0', 'id': mid, 'error': {'code': -32602, 'message': str(ex)}}
        out.write(json.dumps(resp, ensure_ascii=False).encode('utf-8') + b'\n')
        out.flush()


if __name__ == '__main__':
    main()
