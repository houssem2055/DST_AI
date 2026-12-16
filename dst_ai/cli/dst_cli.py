# -*- coding: utf-8 -*-
"""
واجهة سطر الأوامر لـ DST_AI (تستعملها مهارة Claude أو أي برنامج آخر). المخرجات JSON.

أمثلة:
  python dst_cli.py design "رقبة 38 سم بورود كثيفة" -o out.dst --png out.png
  python dst_cli.py design "قلب أحمر داخل دائرة زرقاء" -o heart.dst --png heart.png
  python dst_cli.py design "كم بسيط" -o k.dst --seed 1234          # نفس التصميم مرة أخرى
  python dst_cli.py library --part neck
  python dst_cli.py preview "C:/path/file.dst" -o file.png
  python dst_cli.py index                                           # إعادة فهرسة المكتبة
"""
import argparse
import json
import os
import sys

from dst_ai import ROOT as HERE  # noqa: E402
sys.path.insert(0, HERE)

from dst_ai.design import designer as dz
from dst_ai.engine import embroidery_engine as eng
from dst_ai.design import digitize as DG
from dst_ai.design import karakou as K
from dst_ai.data import library as L
from dst_ai.engine import rules as R


def lib_root(args):
    if args.library:
        return args.library
    try:
        with open(os.path.join(HERE, 'cache', 'settings.json'), encoding='utf-8') as f:
            return json.load(f).get('library') or os.path.dirname(HERE)
    except Exception:
        return os.path.dirname(HERE)


def out(obj):
    sys.stdout.write(json.dumps(obj, ensure_ascii=False, indent=1) + '\n')


def png(pat, path):
    x0, y0, x1, y1 = pat.bounds()
    eng.render_png(pat, path, px_per_mm=min(6, 1400 / max(x1 - x0, y1 - y0, 1)))


def verify(pat, **kw):
    fixed = R.autofix(pat)
    res = R.check(pat, **kw)
    return {'ok': res['ok'], 'autofixed': fixed, 'stats': res['stats'],
            'issues': [{'level': l, 'message': m} for l, m in res['issues']]}


def save(pat, path):
    path = os.path.abspath(path)
    label = os.path.splitext(os.path.basename(path))[0]
    if os.path.splitext(path)[1].lower() == '.emb':
        # EMB (Wilcom) مشفّر: نكتبه بمحرك Wilcom المثبّت محلياً (wilcom.py). بدونه: DST بنفس الاسم.
        from dst_ai.engine import wilcom
        r = wilcom.save_emb(pat, path, label) if wilcom.available() else {'ok': False}
        if not r.get('ok'):
            path = os.path.splitext(path)[0] + '.dst'
            EMB_NOTE[path] = EMB_MSG
    ext = os.path.splitext(path)[1].lower()

    def write():
        if ext == '.dst':
            eng.write_dst(pat, path, label=label)
        elif ext == '.emb':
            wilcom.save_emb(pat, path, label)
        else:
            eng.write_other_format(pat, path)
    if ext != '.emb':
        write()
    # فحص الدقة: نقرأ الملف من القرص ونقارن كل غرزة بمكانها (حد الصيغة 0.1 مم). إعادة كتابة مرة عند الخطأ.
    from dst_ai.engine import precision
    pr = precision.verify_safe(pat, path)
    if pr.get('ok') is False:
        write()
        pr = precision.verify_safe(pat, path)
    PRECISION[path] = pr
    return path


PRECISION = {}     # مسار الملف ← نتيجة precision.verify
EMB_NOTE = {}
EMB_MSG = ('لم يُعثر على Wilcom (أو فشل التحويل) فحُفظ الملف DST بنفس الاسم. '
           'افتحه في Wilcom ثم File › Save As › EMB.')


def stats(pat):
    x0, y0, x1, y1 = pat.bounds()
    return {'width_cm': round((x1 - x0) / 10, 1), 'height_cm': round((y1 - y0) / 10, 1),
            'stitches': pat.stitch_count(), 'colors': pat.colors}


def cmd_design(a):
    from dst_ai.ai import brain
    lib = None
    if not a.simple:
        u = brain.understand(a.text, use_llm=not a.no_llm)
        need_lib = False
        if u and u['mode'] == 'karakou':
            need_lib = u['req'].get('engine') not in ('new', 'classic')
        elif u and u['mode'] == 'garment':
            from dst_ai.design import garments as _G
            _g = _G.G[u['garment']]
            _pk = u['piece'] or next(iter(_g['pieces']))
            need_lib = _g['pieces'][_pk].get('how') in ('library', 'classic')
        if need_lib:
            lib = L.Library(lib_root(a)).build()
    text = a.text
    pat, summary, name, info = brain.make(text, lib, a.seed, font=a.font, density=a.density, fabric=a.fabric,
                                          guides=not a.no_guides, use_llm=not a.no_llm, size_cm=a.width)
    if pat is None:
        out({'ok': False, 'error': summary})
        return 1
    if a.height:
        # الارتفاع المطلوب حدّ أقصى: إن خرج التصميم أطول نعيده بنفس الرقم (seed) وعرض أصغر بنفس النسبة
        # (لا نضغط الغرز: ذلك يجعل الساتان أكثف من اللازم)
        x0, y0, x1, y1 = pat.bounds()
        h_cm, w_cm = (y1 - y0) / 10, (x1 - x0) / 10
        if h_cm > a.height * 1.02 and w_cm > 0:
            w2 = round(w_cm * a.height / h_cm, 1)
            p2 = brain.make(text, lib, info.get('seed') if a.seed is None else a.seed, font=a.font, density=a.density,
                            fabric=a.fabric, guides=not a.no_guides, use_llm=not a.no_llm, size_cm=w2)
            if p2[0] is not None:
                pat, summary, name, info = p2
    path = save(pat, a.output)
    chk = info.pop('check')
    pr = PRECISION.get(path, {})
    summary = summary + '\n' + pr.get('message', '') + ('\n⚠ ' + EMB_NOTE[path] if path in EMB_NOTE else '')
    res = {'ok': True, 'mode': info['mode'], 'understood_by': info['how'], 'summary': summary, 'file': path, 'precision': pr,
           'seed': info.get('seed'), 'verdict': info.get('verdict'), 'fabric': a.fabric or info.get('fabric'),
           'check': {'ok': chk['ok'], 'stats': chk['stats'], 'issues': [{'level': l, 'message': m} for l, m in chk['issues']]},
           **stats(pat)}
    if a.png:
        png(pat, a.png)
        res['preview'] = os.path.abspath(a.png)
    out(res)
    return 0


def cmd_image(a):
    rgb = DG.load_image(a.file)
    pat, fid = DG.image_to_pattern_exact(rgb, a.width * 10, a.colors, fabric=a.fabric or 'woven',
                                         density=a.density, outline=a.outline)
    chk = verify(pat, fabric=a.fabric or 'woven')
    path = save(pat, a.output)
    info = {'ok': True, 'mode': 'image', 'file': path, 'shape_fidelity': fid,
            'check': chk, 'precision': PRECISION.get(path), **stats(pat)}
    if a.png:
        png(pat, a.png)
        info['preview'] = os.path.abspath(a.png)
    out(info)
    return 0


def cmd_garment(a):
    """كتالوج الأزياء الجزائرية: يطبع الكتالوج، أو يولّد كل قطع زي في مجلد."""
    from dst_ai.design import garments
    from dst_ai.engine import quality
    if not a.name:
        out({'ok': True, 'catalog': {k: {'name': g['ar'], 'region': g['region'], 'pieces': {pk: p['ar'] for pk, p in g['pieces'].items()}}
                                     for k, g in garments.G.items()}})
        return 0
    gm = garments.understand(a.name)
    gk = a.name if a.name in garments.G else (gm[0] if gm else None)
    if not gk:
        out({'ok': False, 'error': 'unknown garment', 'known': list(garments.G)})
        return 1
    lib = L.Library(lib_root(a)).build()
    a.output = a.output or os.path.join(lib_root(a), 'تصاميم_جديدة', gk)
    os.makedirs(a.output, exist_ok=True)
    files = []
    sid = garments.pick_set(lib, gk, a.seed)
    for pk in garments.G[gk]['pieces']:
        pat, summary, name, meta = garments.make_piece(lib, gk, pk, a.seed, a.name, set_id=sid)
        R.autofix(pat)
        ev = quality.evaluate(pat, 'neck', fabric=meta['fabric'], metallic=meta['metallic'])
        path = save(pat, os.path.join(a.output, name + '.dst'))
        png(pat, os.path.splitext(path)[0] + '.png')
        pr = PRECISION.get(path, {})
        files.append({'piece': pk, 'file': path, 'stitches': pat.stitch_count(), 'score': ev['score'], 'ok': ev['ok'],
                      'precision_ok': pr.get('ok'), 'precision': pr.get('message')})
    out({'ok': True, 'garment': gk, 'files': files})
    return 0


def cmd_library(a):
    lib = L.Library(lib_root(a)).build()
    ds = lib.search(part=a.part, text=a.search)
    out({'root': lib.root, 'designs': len(lib.designs), 'motifs': len(lib.motifs),
         'parts': {p: lib.part_stats(p) for p in ('neck', 'sleeve', 'dfara', 'back', 'trousers')},
         'results': [{'name': d['name'], 'part': d['part'], 'w_cm': round(d['w'] / 10, 1), 'h_cm': round(d['h'] / 10, 1),
                      'stitches': d['n'], 'path': d['path']} for d in ds[:a.limit]]})
    return 0


def cmd_preview(a):
    from dst_ai.ui.app import pattern_from_dst
    pat = pattern_from_dst(a.file)
    png(pat, a.output)
    out({'ok': True, 'preview': os.path.abspath(a.output), **stats(pat)})
    return 0


def cmd_check(a):
    """فحص ملف موجود (من زبون مثلاً): قواعد الماكينة + علامة الحَكَم، و --fix يحفظ نسخة مُصلحة."""
    from dst_ai.engine import quality
    from dst_ai.ui.app import pattern_from_dst
    pat = pattern_from_dst(a.file)
    fab = a.fabric or 'woven'
    fixed = 0
    if a.fix:
        fixed = R.autofix(pat)
    ev = quality.evaluate(pat, None, fabric=fab, metallic=a.metallic, symmetric=False)
    chk = ev['check']
    res = {'ok': chk['ok'], 'file': os.path.abspath(a.file), 'fabric': fab, 'score': ev['score'], 'judge_ok': ev['ok'],
           'reasons': ev['reasons'], 'issues': [{'level': l, 'message': m} for l, m in chk['issues']], **stats(pat)}
    if a.fix:
        path = a.output or os.path.splitext(a.file)[0] + '_fixed.dst'
        if os.path.abspath(path) == os.path.abspath(a.file):
            out({'ok': False, 'error': 'refusing to overwrite the original file; give another -o'})
            return 1
        res['fixed_stitches'] = fixed
        res['fixed_file'] = save(pat, path)
        res['precision'] = PRECISION.get(res['fixed_file'])
    out(res)
    return 0


def cmd_fullset(a):
    """طقم كامل متناسق (نفس الوحدة الزخرفية والرقم) بالمقاس، داخل المنطقة الآمنة لكل قطعة."""
    from dst_ai.patterns import full_set as FS
    outd = a.output or os.path.join(lib_root(a), 'تصاميم_جديدة', 'طقم_%s_%d' % (a.garment, a.size))
    r = FS.generate_full_set(a.garment, a.size, fabric=a.fabric, technique=a.technique, seed=a.seed, out_dir=outd,
                             motif_mm=a.motif, basting=a.basting, strict=not a.force, style=a.style)
    sheet = FS.preview_sheet(r, os.path.join(r['dir'], 'preview_set.png'))
    out({'ok': all(p['seam_violations'] == 0 for p in r['pieces']), 'garment': r['garment'], 'size': r['size'],
         'seed': r['seed'], 'motif': r['kind'], 'dir': r['dir'], 'preview': sheet, 'notes': r['notes'],
         'pieces': [{k: v for k, v in p.items() if k != 'pattern'} for p in r['pieces']]})
    return 0


def cmd_split(a):
    """تقسيم ملف أكبر من الطارة إلى أجزاء + علامات مطابقة."""
    from dst_ai.engine import production as P
    from dst_ai.ui.app import pattern_from_dst
    pat = pattern_from_dst(a.file)
    w, h = (float(v) for v in a.hoop.lower().replace('×', 'x').split('x'))
    parts = P.split_hoop(pat, (w, h))
    outd = a.output or os.path.splitext(a.file)[0] + '_parts'
    paths = P.save_parts(parts, outd, stem='part')
    out({'ok': True, 'parts': [{'file': p, 'stitches': pp.stitch_count(), 'center_mm': [round(c[0], 1), round(c[1], 1)]}
                               for p, (pp, c, ij) in zip(paths, parts)], 'dir': os.path.abspath(outd)})
    return 0


def cmd_baste(a):
    from dst_ai.engine import production as P
    from dst_ai.ui.app import pattern_from_dst
    pat = P.add_basting(pattern_from_dst(a.file), margin=a.margin)
    path = a.output or os.path.splitext(a.file)[0] + '_basting.dst'
    if os.path.abspath(path) == os.path.abspath(a.file):
        out({'ok': False, 'error': 'refusing to overwrite the original file; give another -o'})
        return 1
    out({'ok': True, 'file': save(pat, path), **stats(pat)})
    return 0


def cmd_quote(a):
    from dst_ai.engine import production as P
    from dst_ai.ui.app import pattern_from_dst
    pat = pattern_from_dst(a.file)
    q = P.quote(pat, price_per_1k=a.price, thread_cost_m=a.thread_cost, spm=a.spm)
    res = {'ok': True, **q, 'text': P.quote_text(q)}
    if a.mockup:
        P.mockup(pat, a.mockup, fabric=a.fabric_color, card=P.quote_text(q))
        res['mockup'] = os.path.abspath(a.mockup)
    out(res)
    return 0


def cmd_compat(a):
    from dst_ai.patterns import compatibility_matrix as CM
    issues = CM.check(a.garment, a.piece, a.technique, a.fabric, a.size, a.width, a.spacing)
    out({'ok': not any(l == 'error' for l, _, _ in issues),
         'issues': [{'level': l, 'message': m, 'suggestion': s} for l, m, s in issues]})
    return 0


def cmd_index(a):
    lib = L.Library(lib_root(a)).build(lambda i, n, f: sys.stderr.write('%d/%d %s\n' % (i, n, f)) if i % 25 == 0 else None)
    out({'ok': True, 'designs': len(lib.designs), 'motifs': len(lib.motifs),
         'clean_motifs': sum(1 for m in lib.motifs if m.get('clean'))})
    return 0


def cmd_couture(a):
    """تصميم كوتور جزائري جديد كلياً 100% (بلا تداخل، 0 غرزة في هامش الخياطة 12 مم)."""
    from dst_ai.design import couture as CT
    if a.kind == 'karakou':
        pat, meta = CT.karakou_jacket_new(size=a.size, seed=a.seed, density=a.density)
        fab = 'velvet'
    elif a.kind == 'karakou_sleeve':
        pat, meta = CT.karakou_sleeve_new(size=a.size, seed=a.seed)
        fab = 'velvet'
    elif a.kind == 'karakou_back':
        pat, meta = CT.karakou_back_new(size=a.size, seed=a.seed, zipper=a.zipper)
        fab = 'velvet'
    elif a.kind == 'caftan':
        pat, meta = CT.caftan_front_new(size=a.size, seed=a.seed, density=a.density)
        fab = 'velvet'
    elif a.kind == 'fergani':
        pat, meta = CT.fergani_bodice_new(size=a.size, seed=a.seed)
        fab = 'velvet'
    elif a.kind == 'blouza':
        pat, meta = CT.blouza_yoke_new(size=a.size, seed=a.seed)
        fab = 'light'
    elif a.kind == 'chedda':
        pat, meta = CT.chedda_front_new(size=a.size, seed=a.seed)
        fab = 'velvet'
    elif a.kind == 'karakou_sarouel':
        pat, meta = CT.karakou_sarouel_new(size=a.size, seed=a.seed)
        fab = 'velvet'
    elif a.kind == 'annabi':
        pat, meta = CT.annabi_bodice_new(size=a.size, seed=a.seed)
        fab = 'velvet'
    elif a.kind == 'chaoui':
        pat, meta = CT.chaoui_melhfa_new(size=a.size, seed=a.seed)
        fab = 'light'
    elif a.kind == 'nailia':
        pat, meta = CT.nailia_dress_new(size=a.size, seed=a.seed)
        fab = 'light'
    elif a.kind == 'tuareg':
        pat, meta = CT.tuareg_chest_new(size=a.size, seed=a.seed)
        fab = 'light'
    elif a.kind in ('qachabiya', 'burnous'):
        pat, meta = CT.qachabiya_burnous_new(size=a.size, seed=a.seed, kind=a.kind)
        fab = 'heavy'
    elif a.kind == 'kabyle_modern':
        pat, meta = CT.kabyle_bodice_rich(size=a.size, seed=a.seed, style='modern')
        fab = 'velvet'
    else:
        pat, meta = CT.kabyle_bodice_rich(size=a.size, seed=a.seed, style='traditional')
        fab = 'woven'
    if a.optimize_trims:
        pat = R.optimize_trims(pat)
    chk = verify(pat, fabric=fab)
    hot = R.density_hotspots(pat)
    path = save(pat, a.output)
    res = {'ok': True, 'mode': 'couture', 'kind': a.kind, 'meta': meta, 'file': path,
           'precision': PRECISION.get(path), 'check': chk, 'density_hotspots': hot, **stats(pat)}
    if a.png:
        png(pat, a.png)
        res['preview'] = os.path.abspath(a.png)
    out(res)
    return 0


def cmd_optimize(a):
    """تحسين ملف تطريز موجود: تقليل القصّات بأقرب جار + إصلاح الغرز + كشف بؤر التكدّس."""
    from dst_ai.ui.app import pattern_from_dst
    pat = pattern_from_dst(a.file)
    before = R.check(pat)['stats']
    opt = R.optimize_trims(pat)
    fixed = R.autofix(opt)
    after = R.check(opt)['stats']
    hot = R.density_hotspots(opt)
    dst_out = a.output or (os.path.splitext(a.file)[0] + '_opt.dst')
    path = save(opt, dst_out)
    out({'ok': True, 'file': path, 'before': before, 'after': after, 'autofixed': fixed,
         'density_hotspots': hot, 'precision': PRECISION.get(path)})
    return 0


def cmd_compare(a):
    """مقارنة دقيقة بين لباسين جزائريين: الفروق في الأجزاء، التقنيات، الأقمشة، والكثافة."""
    from dst_ai.patterns import compatibility_matrix as CM
    if a.garment2:
        out({'ok': True, 'comparison': CM.compare_garments(a.garment1, a.garment2)})
    else:
        out({'ok': True, 'garment': CM.describe_garment(a.garment1)})
    return 0


def cmd_self_improve(a):
    """تشغيل دورات التعلّم الذاتي المستمر (10,000 دورة افتراضياً) لتطوير الأداء وتعلّم أفضل البذور تلقائياً."""
    from dst_ai.ai import self_improve as SI
    res = SI.run_cycles(cycles=a.cycles, couture_probes=a.probes, seed=a.seed)
    out({'ok': True, 'total_cycles': res['total_cycles'], 'last_run': res['last_run'],
         'champions': {k: v[0] for k, v in res['champions'].items() if v}})
    return 0


def main():
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8')
    p = argparse.ArgumentParser(description='DST_AI command line')
    p.add_argument('--library', help='مجلد التصاميم (الافتراضي: من الإعدادات أو المجلد الأب)')
    sub = p.add_subparsers(dest='cmd', required=True)
    d = sub.add_parser('design', help='صمّم من وصف')
    d.add_argument('text')
    d.add_argument('-o', '--output', required=True, help='.dst أو .pes/.jef/.exp/.vp3')
    d.add_argument('--png', help='حفظ صورة معاينة')
    d.add_argument('--seed', type=int, help='رقم التصميم (نفس الرقم = نفس التصميم)')
    d.add_argument('--width', type=float, help='العرض بالسم')
    d.add_argument('--height', type=float, help='الارتفاع بالسم')
    d.add_argument('--simple', action='store_true', help='اجبار وضع الأشكال البسيطة')
    d.add_argument('--no-guides', action='store_true', help='بدون إطار وخط وسط')
    d.add_argument('--font', default='Arial')
    d.add_argument('--density', default='normal', choices=['light', 'normal', 'dense'])
    d.add_argument('--no-llm', action='store_true', help='لا تستعمل نموذج Ollama حتى لو كان مثبتاً')
    d.add_argument('--fabric', choices=list(R.FABRICS), help='نوع القماش (الافتراضي: من النص أو woven؛ velvet للكاراكو)')
    d.set_defaults(fn=cmd_design)
    gp = sub.add_parser('garment', help='كتالوج الأزياء الجزائرية / توليد كل قطع زي')
    gp.add_argument('name', nargs='?', help='اسم الزي (فارغ = عرض الكتالوج)')
    gp.add_argument('-o', '--output', help='مجلد الحفظ (الافتراضي: تصاميم_جديدة بجانب المكتبة)')
    gp.add_argument('--seed', type=int)
    gp.add_argument('--library')
    gp.set_defaults(fn=cmd_garment)
    im = sub.add_parser('image', help='من صورة إلى تصميم (PNG/JPG/BMP/GIF...)')
    im.add_argument('file')
    im.add_argument('-o', '--output', required=True)
    im.add_argument('--png')
    im.add_argument('--width', type=float, default=8.0, help='العرض بالسم')
    im.add_argument('--colors', type=int, default=3)
    im.add_argument('--fabric', choices=list(R.FABRICS))
    im.add_argument('--density', default='normal', choices=['light', 'normal', 'dense'])
    im.add_argument('--outline', action='store_true', help='إطار ساتان بأغمق لون')
    im.set_defaults(fn=cmd_image)
    lb = sub.add_parser('library', help='عرض/بحث في المكتبة')
    lb.add_argument('--part', choices=['neck', 'sleeve', 'dfara', 'back', 'trousers', 'other'])
    lb.add_argument('--search')
    lb.add_argument('--limit', type=int, default=50)
    lb.set_defaults(fn=cmd_library)
    pv = sub.add_parser('preview', help='صورة PNG لملف DST')
    pv.add_argument('file')
    pv.add_argument('-o', '--output', required=True)
    pv.set_defaults(fn=cmd_preview)
    ck = sub.add_parser('check', help='فحص ملف تطريز موجود (قواعد الماكينة + الحَكَم)')
    ck.add_argument('file')
    ck.add_argument('--fabric', choices=list(R.FABRICS))
    ck.add_argument('--metallic', action='store_true', help='خيط معدني (ذهبي/فضي)')
    ck.add_argument('--fix', action='store_true', help='إصلاح الغرز القصيرة/الطويلة وحفظ نسخة جديدة (الأصل لا يُمسّ)')
    ck.add_argument('-o', '--output', help='مسار النسخة المُصلحة (الافتراضي: <name>_fixed.dst)')
    ck.set_defaults(fn=cmd_check)
    fs = sub.add_parser('fullset', help='طقم كامل متناسق بالمقاس (كاراكو، قفطان، فرقاني، قبائلي...)')
    fs.add_argument('garment')
    fs.add_argument('--size', type=int, default=40, help='المقاس 36–54')
    fs.add_argument('--fabric')
    fs.add_argument('--technique')
    fs.add_argument('--seed', type=int)
    fs.add_argument('--motif', type=float, default=24.0, help='حجم الوحدة الزخرفية (مم) — ثابت في كل المقاسات')
    fs.add_argument('--style', default='library', choices=['library', 'rich', 'simple'],
                    help='library: ورود وأوراق من مكتبتك على غصن؛ rich: نفس التركيب مرسوماً؛ simple: تكرار الوحدة')
    fs.add_argument('--basting', action='store_true', help='غرزة تثبيت + علامة المركز في أول كل ملف')
    fs.add_argument('--force', action='store_true', help='تجاهل أخطاء التوافق (تحذير فقط)')
    fs.add_argument('-o', '--output')
    fs.set_defaults(fn=cmd_fullset)
    sp = sub.add_parser('split', help='تقسيم تصميم أكبر من الطارة إلى أجزاء مع علامات مطابقة')
    sp.add_argument('file')
    sp.add_argument('--hoop', default='200x300')
    sp.add_argument('-o', '--output')
    sp.set_defaults(fn=cmd_split)
    bs = sub.add_parser('baste', help='إضافة غرزة تثبيت حول التصميم وعلامة المركز (نسخة جديدة)')
    bs.add_argument('file')
    bs.add_argument('--margin', type=float, default=6.0)
    bs.add_argument('-o', '--output')
    bs.set_defaults(fn=cmd_baste)
    qt = sub.add_parser('quote', help='السعر والوقت والخيط + صورة عرض للزبونة')
    qt.add_argument('file')
    qt.add_argument('--price', type=float, default=60.0, help='السعر لكل 1000 غرزة')
    qt.add_argument('--thread-cost', type=float, default=0.5, help='سعر متر الخيط')
    qt.add_argument('--spm', type=int, default=800)
    qt.add_argument('--mockup', help='حفظ صورة عرض PNG')
    qt.add_argument('--fabric-color', default='قطيفة عنابية')
    qt.set_defaults(fn=cmd_quote)
    cp = sub.add_parser('compat', help='هل الطلب متوافق مع اللباس؟ (منع الخلط)')
    cp.add_argument('garment')
    cp.add_argument('--piece')
    cp.add_argument('--technique')
    cp.add_argument('--fabric')
    cp.add_argument('--size', type=int)
    cp.add_argument('--width', type=float)
    cp.add_argument('--spacing', type=float)
    cp.set_defaults(fn=cmd_compat)
    ix = sub.add_parser('index', help='إعادة فهرسة المكتبة')
    ix.set_defaults(fn=cmd_index)
    ct = sub.add_parser('couture', help='تصميم كوتور جزائري جديد كلياً (كل الألبسة الوطنية)')
    ct.add_argument('kind', choices=['karakou', 'karakou_sleeve', 'karakou_back', 'karakou_sarouel', 'caftan', 'fergani', 'annabi', 'blouza', 'chedda', 'kabyle_traditional', 'kabyle_modern', 'chaoui', 'nailia', 'tuareg', 'qachabiya', 'burnous'])
    ct.add_argument('--size', type=int, default=42, help='المقاس النسائي 36–54')
    ct.add_argument('--density', default='normal', choices=['normal', 'dense'])
    ct.add_argument('--zipper', action='store_true', help='ترك فراغ سحاب 20 مم في ظهر الكاراكو')
    ct.add_argument('--seed', type=int)
    ct.add_argument('--optimize-trims', action='store_true')
    ct.add_argument('-o', '--output', required=True)
    ct.add_argument('--png')
    ct.set_defaults(fn=cmd_couture)
    op = sub.add_parser('optimize', help='تحسين مسار الغرز وتقليل القصّات في ملف DST موجود')
    op.add_argument('file')
    op.add_argument('-o', '--output')
    op.set_defaults(fn=cmd_optimize)
    si = sub.add_parser('self-improve', help='تعلّم ذاتي وتحسين تلقائي مستمر للذكاء الاصطناعي (10,000 دورة)')
    si.add_argument('--cycles', type=int, default=10000)
    si.add_argument('--probes', type=int, default=18)
    si.add_argument('--seed', type=int, default=2026)
    si.set_defaults(fn=cmd_self_improve)
    cm_p = sub.add_parser('compare', help='مقارنة الفروق والأجزاء بين الألبسة الجزائرية (أو عرض تفاصيل لباس)')
    cm_p.add_argument('garment1')
    cm_p.add_argument('garment2', nargs='?')
    cm_p.set_defaults(fn=cmd_compare)
    a = p.parse_args()
    f = getattr(a, 'file', None)
    if f and not os.path.exists(f):
        out({'ok': False, 'error': 'الملف غير موجود: %s' % f})
        sys.exit(1)
    try:
        sys.exit(a.fn(a))
    except (IOError, ValueError) as ex:      # ملف تالف/غير مدعوم: رسالة واضحة بدل Traceback
        out({'ok': False, 'error': '%s: %s' % (type(ex).__name__, ex)})
        sys.exit(1)


if __name__ == '__main__':
    main()
