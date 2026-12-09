# -*- coding: utf-8 -*-
"""
خادم MCP لبرنامج DST_AI (Model Context Protocol, stdio, JSON-RPC 2.0).
يسمح لأي تطبيق ذكاء اصطناعي يدعم MCP (Claude Desktop / Claude Code / غيرها) باستعمال أدوات البرنامج:

  design           تصميم من أي وصف (أي لغة/لهجة): كاراكو من مكتبتك أو أشكال وكتابة
  image_to_design  من صورة (أي دقة، JPG/PNG/...) إلى تصميم تطريز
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

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

PROTOCOL = '2025-06-18'
_lib = None


def lib_root():
    try:
        with open(os.path.join(HERE, 'cache', 'settings.json'), encoding='utf-8') as f:
            return json.load(f).get('library') or os.path.dirname(HERE)
    except Exception:
        return os.path.dirname(HERE)


def out_dir():
    d = os.path.join(lib_root(), 'تصاميم_جديدة')
    os.makedirs(d, exist_ok=True)
    return d


def get_lib():
    global _lib
    if _lib is None:
        import library as L
        _lib = L.Library(lib_root()).build()
    return _lib


def png_b64(pat, px=1400):
    import tempfile
    import embroidery_engine as eng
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
    import embroidery_engine as eng
    if not path:
        base = os.path.join(out_dir(), name)
        path, i = base + '.dst', 1
        while os.path.exists(path):
            path = '%s_%d.dst' % (base, i)
            i += 1
    path = os.path.abspath(path)
    ext = os.path.splitext(path)[1].lower()
    if ext == '.emb':
        raise ValueError('EMB (Wilcom) is a closed proprietary format and cannot be written. Use .dst and open it in Wilcom.')
    if ext == '.dst':
        eng.write_dst(pat, path, label=name)
    else:
        eng.write_other_format(pat, path)
    return path


def check_dict(chk):
    return {'ok': chk['ok'], 'stats': chk['stats'], 'issues': [{'level': l, 'message': m} for l, m in chk['issues']]}


# ----------------------------------------------------------------------------
# الأدوات
# ----------------------------------------------------------------------------
def t_design(a):
    import brain
    u = brain.understand(a['text'], use_llm=a.get('use_local_llm', True))
    lib = get_lib() if u and u['mode'] == 'karakou' else None
    pat, summary, name, info = brain.make(a['text'], lib, a.get('seed'), fabric=a.get('fabric'),
                                          guides=a.get('guides', True), use_llm=a.get('use_local_llm', True),
                                          size_cm=a.get('width_cm'), density=a.get('density', 'normal'))
    if pat is None:
        return {'ok': False, 'error': summary}, None
    path = save(pat, a.get('output_path'), name)
    return {'ok': True, 'file': path, 'mode': info['mode'], 'seed': info.get('seed'), 'understood_by': info['how'],
            'summary': summary, 'verdict': info.get('verdict'), 'check': check_dict(info['check']), **stats(pat)}, pat


def t_image(a):
    import digitize as DG
    import rules as R
    rgb = DG.load_image(a['image_path'])
    pat = DG.image_to_pattern(rgb, float(a.get('width_cm', 8)) * 10, int(a.get('colors', 0)),
                              fabric=a.get('fabric', 'woven'), density=a.get('density', 'normal'), outline=a.get('outline', True))
    fixed = R.autofix(pat)
    chk = R.check(pat, fabric=a.get('fabric', 'woven'))
    name = os.path.splitext(os.path.basename(a['image_path']))[0]
    path = save(pat, a.get('output_path'), name)
    return {'ok': True, 'file': path, 'autofixed_stitches': fixed, 'check': check_dict(chk), **stats(pat)}, pat


def t_search(a):
    lib = get_lib()
    ds = lib.search(part=a.get('part'), text=a.get('search'))
    return {'library': lib.root, 'total_designs': len(lib.designs), 'motifs': len(lib.motifs),
            'part_stats': {p: lib.part_stats(p) for p in ('neck', 'sleeve', 'dfara', 'back', 'trousers')},
            'results': [{'name': d['name'], 'part': d['part'], 'width_cm': round(d['w'] / 10, 1),
                         'height_cm': round(d['h'] / 10, 1), 'stitches': d['n'], 'path': d['path']}
                        for d in ds[:int(a.get('limit', 30))]]}, None


def _load_any(path):
    from app import pattern_from_dst
    return pattern_from_dst(path)


def t_preview(a):
    pat = _load_any(a['file'])
    return {'ok': True, **stats(pat)}, pat


def t_check(a):
    import rules as R
    pat = _load_any(a['file'])
    return check_dict(R.check(pat, fabric=a.get('fabric', 'woven'))), None


def t_fabrics(a):
    import rules as R
    return {k: {'name': v['ar'], 'row_spacing_mm': v['spacing'], 'stitch_length_mm': v['stitch'],
                'pull_compensation_mm': v['pull'], 'underlay': v['underlay'], 'tip': v['tip']}
            for k, v in R.FABRICS.items()}, None


FABRIC_ENUM = ['woven', 'velvet', 'knit', 'light', 'heavy', 'towel']
TOOLS = {
    'design': (t_design, 'Create a machine-embroidery design (DST) from a short description in ANY language or dialect '
               '(Arabic, Algerian darija, French, English, Spanish, Turkish, German, Italian...). Karakou garment pieces '
               '(neck/رقبة, sleeve/كم, braid/ضفيرة, back/ظهر, trousers/سروال) are composed from motifs of the user\'s own DST '
               'library; anything else becomes shapes and lettering. The file is checked against machine-safety rules. '
               'Returns the file path, stats, check report and a PNG preview.',
               {'text': {'type': 'string', 'description': 'The request, e.g. "رقبة 38 سم بورود ولفات كثيفة" or "un coeur rouge"'},
                'output_path': {'type': 'string', 'description': 'Optional .dst/.pes/.jef/.exp/.vp3 path. Default: تصاميم_جديدة folder'},
                'seed': {'type': 'integer', 'description': 'Reproduce a karakou layout exactly'},
                'width_cm': {'type': 'number'},
                'fabric': {'type': 'string', 'enum': FABRIC_ENUM},
                'density': {'type': 'string', 'enum': ['light', 'normal', 'dense']},
                'guides': {'type': 'boolean', 'description': 'Add guide frame + centre line (karakou). Default true'},
                'use_local_llm': {'type': 'boolean', 'description': 'Use Ollama if installed. Default true'}},
               ['text']),
    'image_to_design': (t_image, 'Convert an image (any resolution; PNG, JPG, BMP, GIF, WEBP, TIFF) into an embroidery design: '
                        'colour reduction, vector tracing, tatami fill with underlay and pull compensation, optional satin outline.',
                        {'image_path': {'type': 'string'}, 'width_cm': {'type': 'number', 'default': 8},
                         'colors': {'type': 'integer', 'description': '0 = automatic', 'default': 0},
                         'fabric': {'type': 'string', 'enum': FABRIC_ENUM}, 'density': {'type': 'string', 'enum': ['light', 'normal', 'dense']},
                         'outline': {'type': 'boolean', 'default': True}, 'output_path': {'type': 'string'}},
                        ['image_path']),
    'search_library': (t_search, "Search the user's embroidery design library (karakou DST files) by part and/or file name.",
                       {'part': {'type': 'string', 'enum': ['neck', 'sleeve', 'dfara', 'back', 'trousers', 'other']},
                        'search': {'type': 'string'}, 'limit': {'type': 'integer', 'default': 30}}, []),
    'preview': (t_preview, 'Render a PNG preview of an embroidery file (DST, PES, JEF, EXP, VP3...).',
                {'file': {'type': 'string'}}, ['file']),
    'check_design': (t_check, 'Check an embroidery file against machine-safety rules (short/long stitches, density, colours, trims).',
                     {'file': {'type': 'string'}, 'fabric': {'type': 'string', 'enum': FABRIC_ENUM}}, ['file']),
    'fabrics': (t_fabrics, 'List fabric profiles and their stitch settings.', {}, []),
}


def tools_list():
    return [{'name': n, 'description': d, 'inputSchema': {'type': 'object', 'properties': p, 'required': r}}
            for n, (_, d, p, r) in TOOLS.items()]


def call(name, args):
    fn = TOOLS[name][0]
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):     # لا شيء يُطبع على stdout غير بروتوكول MCP
        result, pat = fn(args or {})
    content = [{'type': 'text', 'text': json.dumps(result, ensure_ascii=False, indent=1)}]
    if pat is not None:
        content.append({'type': 'image', 'data': png_b64(pat), 'mimeType': 'image/png'})
    return {'content': content, 'isError': bool(isinstance(result, dict) and result.get('ok') is False)}


def handle(msg):
    mid, method, params = msg.get('id'), msg.get('method'), msg.get('params') or {}
    if method == 'initialize':
        return {'protocolVersion': params.get('protocolVersion', PROTOCOL), 'capabilities': {'tools': {}},
                'serverInfo': {'name': 'dst-ai', 'version': '1.0.0'},
                'instructions': 'Embroidery design tools (offline). Prefer `design` for any request; '
                                'show the user the preview image and the check report.'}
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
