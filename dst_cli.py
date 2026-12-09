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

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import designer as dz
import embroidery_engine as eng
import digitize as DG
import karakou as K
import library as L
import rules as R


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
    if os.path.splitext(path)[1].lower() == '.dst':
        eng.write_dst(pat, path, label=os.path.splitext(os.path.basename(path))[0])
    elif os.path.splitext(path)[1].lower() == '.emb':
        raise SystemExit('EMB (Wilcom) format is closed/proprietary and cannot be written. Save as .dst and open it in Wilcom.')
    else:
        eng.write_other_format(pat, path)
    return path


def stats(pat):
    x0, y0, x1, y1 = pat.bounds()
    return {'width_cm': round((x1 - x0) / 10, 1), 'height_cm': round((y1 - y0) / 10, 1),
            'stitches': pat.stitch_count(), 'colors': pat.colors}


def cmd_design(a):
    req = K.understand(a.text)
    if req is not None and not a.simple:
        if a.width:
            req['width'] = a.width * 10
        if a.height:
            req['height'] = a.height * 10
        if a.no_guides:
            req['guides'] = False
        lib = L.Library(lib_root(a)).build()
        pat, meta, summary = K.generate(lib, req, a.seed)
        chk = verify(pat, fabric=a.fabric or 'velvet', metallic=req.get('color') in ('gold', 'silver'))
        info = {'check': chk, 'mode': 'karakou', 'part': req['part'], 'seed': meta['seed'], 'summary': summary,
                'request': {k: v for k, v in req.items()}}
    else:
        spec = dz.understand(a.text)
        if a.width:
            spec['size_mm'] = a.width * 10
        if not spec['elements']:
            out({'ok': False, 'error': 'لم أفهم الوصف', 'hint': 'اذكر شكلاً (قلب، نجمة...) أو قطعة (رقبة، كم، ضفيرة، ظهر)'})
            return 1
        fabric = R.fabric_from_text(a.text, a.fabric or 'woven')
        pat, warns = dz.build_pattern(spec, font=a.font, density=a.density, fabric=fabric)
        heights = [e.pop('_height_mm') for e in spec['elements'] if e.get('_height_mm')]
        chk = verify(pat, text_heights=heights, metallic=R.metallic_from_text(a.text), fabric=fabric)
        info = {'check': chk, 'mode': 'simple', 'summary': dz.describe(spec), 'warnings': warns, 'spec': spec}
    path = save(pat, a.output)
    info.update(ok=True, file=path, **stats(pat))
    if a.png:
        png(pat, a.png)
        info['preview'] = os.path.abspath(a.png)
    out(info)
    return 0


def cmd_image(a):
    rgb = DG.load_image(a.file)
    pat = DG.image_to_pattern(rgb, a.width * 10, a.colors, fabric=a.fabric or 'woven', density=a.density, outline=a.outline)
    chk = verify(pat, fabric=a.fabric or 'woven')
    path = save(pat, a.output)
    info = {'ok': True, 'mode': 'image', 'file': path, 'check': chk, **stats(pat)}
    if a.png:
        png(pat, a.png)
        info['preview'] = os.path.abspath(a.png)
    out(info)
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
    from app import pattern_from_dst
    pat = pattern_from_dst(a.file)
    png(pat, a.output)
    out({'ok': True, 'preview': os.path.abspath(a.output), **stats(pat)})
    return 0


def cmd_index(a):
    lib = L.Library(lib_root(a)).build(lambda i, n, f: sys.stderr.write('%d/%d %s\n' % (i, n, f)) if i % 25 == 0 else None)
    out({'ok': True, 'designs': len(lib.designs), 'motifs': len(lib.motifs),
         'clean_motifs': sum(1 for m in lib.motifs if m.get('clean'))})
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
    d.add_argument('--fabric', choices=list(R.FABRICS), help='نوع القماش (الافتراضي: من النص أو woven؛ velvet للكاراكو)')
    d.set_defaults(fn=cmd_design)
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
    ix = sub.add_parser('index', help='إعادة فهرسة المكتبة')
    ix.set_defaults(fn=cmd_index)
    a = p.parse_args()
    sys.exit(a.fn(a))


if __name__ == '__main__':
    main()
