# -*- coding: utf-8 -*-
"""
الموجّه الذكي: يأخذ أي طلب (أي لغة أو لهجة) ويقرر:
  - karakou : قطعة كاراكو من مكتبتك (رقبة، كم، ضفيرة، ظهر، سروال)
  - simple  : أشكال وكتابة
ويستعمل نموذج ذكاء محلي (Ollama) تلقائياً إن كان مثبتاً ومشغّلاً — وإلا القواعد المدمجة (lexicon.py).
كل شيء على الجهاز: Ollama يعمل على 127.0.0.1 فقط.
"""
import json
import urllib.request

from dst_ai.design import designer as dz
from dst_ai.design import karakou as K
from dst_ai.engine import rules as R

OLLAMA = 'http://127.0.0.1:11434'
# نماذج مقترحة حسب قوة الجهاز (بدون كرت NVIDIA: 3–4 مليار معامل هي الأنسب)
PREFERRED_MODELS = ['gemma3:4b', 'qwen2.5:3b', 'qwen2.5:7b', 'gemma3:12b', 'llama3.2:3b', 'qwen3:4b']

SYSTEM = """You turn ANY embroidery request, written in ANY language or dialect (Arabic, Algerian/Moroccan darija,
Egyptian, Gulf, French, English, Spanish, Turkish, German, Amazigh/Berber transliterations...), into JSON only.

Two modes:
1) KARAKOU garment piece built from the user's design library (Algerian karakou embroidery):
{"mode":"karakou","part":"neck|sleeve|dfara|back|trousers|strip","family":"karakou|gandoura|robe|kabyle|caftan|chaoui"|null,"technique":"fetla|majboud|terz|geometric"|null,
 "size":34-56|null,"width_cm":number|null,"height_cm":number|null,
 "motifs":{"flower":0-3,"leaf":0-3,"dot":0-3,"swirl":0-3},   // 0 = none, 1 = normal, 3 = a lot
 "density":"simple|normal|dense","color":COLOR|null,"accent":COLOR|null,"fabric":FABRIC|null,
 "like_file":string|null,"guides":true|false}
  technique: fetla = فتلة/ftla (couched cord, lines only), majboud = مجبود/medjboud (metallic satin over padding),
  size = the woman's clothing size (مقاس 38 / taille 40 / size 42 / T44), NOT centimetres.
  terz = طرز/satin, geometric = قبائلي/kabyle/هندسي; null when not said.
  neck = رقبة/col/encolure/yaka, sleeve = كم/manche, dfara = ضفيرة/braid/border/galon, back = ظهر/dos, trousers = سروال/pantalon,
  strip = حافة/فتحة/جنب/hafa/fente/placket (front-opening edge of a caftan or robe, embroidered twice: left and right).
  family = the garment the piece is for: gandoura = قندورة, robe = روبة/robe/dress, kabyle = قبائلية, caftan = قفطان,
  chaoui = شاوية/ملحفة; null (= karakou) when not said.

2) SIMPLE shapes and lettering:
{"mode":"simple","size_mm":number|null,"layout":"row|nested|column","text_pos":"below|above"|null,"fabric":FABRIC|null,
 "elements":[{"type":"shape","shape":SHAPE,"color":COLOR,"fill":bool,"outline":bool,"outline_color":COLOR|null,
              "points":int,"count":int} | {"type":"text","text":"exact text in its original language/script","color":COLOR}]}
  For "nested" list the OUTER shape first.

SHAPE: %s
COLOR: %s
FABRIC: %s
Reply with one JSON object and nothing else."""


def ollama_models(timeout=0.6):
    try:
        data = json.loads(urllib.request.urlopen(OLLAMA + '/api/tags', timeout=timeout).read())
        return [m['name'] for m in data.get('models', [])]
    except Exception:
        return []


def pick_model(models, wanted=None):
    if wanted and any(m == wanted or m.startswith(wanted + ':') for m in models):
        return wanted
    for w in PREFERRED_MODELS:
        if w in models:
            return w
    return models[0] if models else None


def _ask_llm(text, model, timeout=180):
    prompt = SYSTEM % (sorted(set(dz.SHAPES.values())), sorted(dz.COLORS), list(R.FABRICS))
    body = json.dumps({'model': model, 'system': prompt, 'prompt': text, 'format': 'json', 'stream': False,
                       'options': {'temperature': 0}}).encode()
    req = urllib.request.Request(OLLAMA + '/api/generate', body, {'Content-Type': 'application/json'})
    return json.loads(json.loads(urllib.request.urlopen(req, timeout=timeout).read())['response'])


PART_SEED = {'neck': 'رقبة', 'sleeve': 'كم', 'dfara': 'ضفيرة', 'back': 'ظهر', 'trousers': 'سروال', 'strip': 'حافة'}
FAMILY_ALIASES = {'fergani': 'gandoura', 'annabi': 'gandoura', 'kaftan': 'caftan', 'dress': 'robe', 'blouza': 'robe',
                  'chaouia': 'chaoui'}


def _family(f):
    """عائلة اللباس من النموذج ← مفتاح library.FAMILY_AR، أو None."""
    if not isinstance(f, str) or not f:
        return None
    f = FAMILY_ALIASES.get(f.lower().strip(), f.lower().strip())
    try:
        from dst_ai.data import library
        ok = set(library.FAMILY_AR) - {'logo'}
    except Exception:
        ok = {'karakou', 'gandoura', 'kabyle', 'robe', 'caftan', 'chaoui'}
    return f if f in ok else None


def _from_llm(j):
    mode = j.get('mode')
    fabric = j.get('fabric') if j.get('fabric') in R.FABRICS else None
    if mode == 'karakou' and j.get('part') in PART_SEED:
        req = K.understand(PART_SEED[j['part']])
        if req is None:
            return None
        req['part'] = j['part']
        fam = _family(j.get('family'))
        if fam:
            req['family'] = fam
        if isinstance(j.get('size'), (int, float)) and 32 <= j['size'] <= 60:
            req['size'] = int(j['size'])
            req['width'] = K.width_for_size(req['part'], req['size'])
        if j.get('width_cm'):
            req['width'] = float(j['width_cm']) * 10
        if j.get('height_cm'):
            req['height'] = float(j['height_cm']) * 10
        base = {'flower': 3, 'leaf': 4, 'dot': 2, 'swirl': 1}
        for k, v in (j.get('motifs') or {}).items():
            if k in base and isinstance(v, (int, float)):
                req['weights'][k] = 0 if v <= 0 else base[k] * (1 if v < 2 else 3)
        req['density'] = {'simple': 0.30, 'normal': 0.45, 'dense': 0.55}.get(j.get('density'), 0.45)
        for key in ('color', 'accent'):
            if j.get(key) in dz.COLORS:
                req[key] = j[key]
        if j.get('technique') in ('fetla', 'majboud', 'terz', 'geometric'):
            req['technique'] = j['technique']
        if j.get('like_file'):
            req['only_src'] = str(j['like_file'])
        if j.get('guides') is False:
            req['guides'] = False
        return {'mode': 'karakou', 'req': req, 'fabric': fabric or 'velvet'}
    if mode == 'simple':
        spec = {'size_mm': j.get('size_mm'), 'layout': j.get('layout') if j.get('layout') in ('row', 'nested', 'column') else 'row',
                'text_pos': j.get('text_pos'), 'elements': []}
        for e in j.get('elements') or []:
            if e.get('type') == 'text' and e.get('text'):
                spec['elements'].append({'type': 'text', 'text': str(e['text']), 'color': e.get('color')})
            elif e.get('shape') in dz.SHAPE_AR:
                spec['elements'].append({k: e[k] for k in ('shape', 'color', 'fill', 'outline', 'outline_color', 'points', 'count')
                                         if e.get(k) is not None} | {'type': 'shape'})
        if spec['elements']:
            return {'mode': 'simple', 'spec': dz.finalize(spec), 'fabric': fabric}
    return None


def understand(text, use_llm=True, model=None):
    """يعيد dict: mode, req|spec, fabric, metallic, how, note"""
    out, note = None, ''
    from dst_ai.design import garments
    gm = garments.understand(text)
    if gm and gm[0] != 'karakou':          # زي تقليدي من الكتالوج (أدق من النموذج)
        g = garments.G[gm[0]]
        out = {'mode': 'garment', 'garment': gm[0], 'piece': gm[1], 'set': gm[2], 'fabric': g['fabric'],
               'family': g.get('family'), 'how': 'كتالوج الأزياء الجزائرية'}
        # استخراج اللون والعرض الصريح (سم) إن ذُكرا في الطلب
        import re as _re
        _raw = _re.findall(r'[a-zA-Z]*[a-zA-Z][0-9][a-zA-Z0-9]*|[0-9]+[a-zA-Z][a-zA-Z0-9]*|\d+(?:[.,]\d+)?|[^\W\d_]+', text)
        _toks = [dz.norm(x) for x in _raw]
        for _i, _t in enumerate(_toks):
            _bi = (_t + ' ' + _toks[_i + 1]) if _i + 1 < len(_toks) else ''
            if _bi in dz.COLOR_WORDS and not out.get('color'):
                out['color'] = dz.COLOR_WORDS[_bi]
            elif not out.get('color'):
                _c, _ = dz._lookup(_t, dz.COLOR_WORDS)
                if _c:
                    out['color'] = _c
            if _re.match(r'^\d+(?:[.,]\d+)?$', _t) and _i + 1 < len(_toks):
                _u, _ = dz._lookup(_toks[_i + 1], dz.UNITS)
                if _u and not out.get('width_cm'):
                    out['width_cm'] = round(float(_t.replace(',', '.')) * _u / 10.0)
        if out['piece'] is None and not out['set'] and use_llm:
            # الكتالوج عرف اللباس ولم يعرف القطعة («حافة القفطان»): نسأل «عقل الفهم» المدرَّب عن القطعة فقط
            pl = plan_to_internal(ask_planner(text)) if planner_backend() else None
            if pl and pl.get('mode') == 'garment' and pl.get('garment') == gm[0] and pl.get('piece'):
                out['piece'] = pl['piece']
                out['how'] += ' + النموذج المدرَّب للقطعة'
        use_llm = False
    if use_llm and out is None:            # 1) النموذج المدرَّب خصيصاً (إن وُجد)
        pl = plan_to_internal(ask_planner(text))
        if pl:
            out = pl
            out['how'] = 'النموذج المدرَّب (dst-ai-planner)'
            use_llm = False
    if use_llm:
        models = ollama_models()
        m = pick_model(models, model)
        if m:
            try:
                out = _from_llm(_ask_llm(text, m))
                if out:
                    out['how'] = 'نموذج الذكاء المحلي (%s)' % m
            except Exception as ex:
                note = '(تعذر استعمال النموذج المحلي %s: %s — استعملت الفهم المدمج)' % (m, ex)
    if out is None:
        req = K.understand(text)
        if req is not None:
            out = {'mode': 'karakou', 'req': req, 'fabric': R.fabric_from_text(text, 'velvet')}
        else:
            spec = dz.understand(text)
            if spec['elements']:
                out = {'mode': 'simple', 'spec': spec, 'fabric': R.fabric_from_text(text, 'woven')}
        if out:
            out['how'] = 'الفهم المدمج (قاموس متعدد اللغات)'
    if out:
        out['metallic'] = R.metallic_from_text(text) or (out['mode'] == 'garment' and garments.G[out['garment']].get('metallic', False))
        out['note'] = note
        if out.get('fabric') is None:
            out['fabric'] = R.fabric_from_text(text, 'velvet' if out['mode'] == 'karakou' else 'woven')
    return out


def status():
    be = planner_backend()
    if be:
        return 'عقل الفهم المدرَّب: %s (%s) ✔' % (be[1], be[0])
    models = ollama_models()
    if not models:
        return 'النموذج المحلي: غير مثبت (الفهم المدمج يعمل بـ 9 لغات ولهجات)'
    return 'النموذج المحلي: %s ✔' % pick_model(models)


def make(text, lib=None, seed=None, font='Arial', density='normal', fabric=None, guides=True, use_llm=True,
         size_cm=None, model=None):
    """من أي طلب إلى تصميم جاهز ومفحوص. يعيد (pattern, summary, name, info)."""
    u = understand(text, use_llm, model)
    if not u:
        return None, ('لم أفهم الطلب 🤔 اكتب ما تريد ببساطة، مثلاً: «رقبة 38 سم بورود» أو «قلب أحمر وتحته كلمة "Sara"».\n'
                      'أفهم العربية والدارجة والفرنسية والإنجليزية والإسبانية والتركية والألمانية والإيطالية.'), None, None
    fab = fabric or u['fabric']
    heights = []
    if u['mode'] == 'garment':
        from dst_ai.design import garments
        nt_low = dz.norm(text)
        want_new = any(w in nt_low for w in K.NEW_WORDS)
        if u['garment'] == 'kabyle' and any(w in nt_low for w in ('عصر', 'modern', 'moderne', '40000', '40k')):
            from dst_ai.design import couture as CT
            st = 'modern' if any(w in nt_low for w in ('عصر', 'modern', 'moderne')) else 'traditional'
            pat, meta = CT.kabyle_bodice_rich(size=42, seed=seed, style=st)
            u['seed'] = meta['seed']
            summary = 'تصميم كوتور قبائلي (%s) جديد كلياً — مقاس 42، 0 غرزة في هامش الخياطة' % ('عصري V' if st == 'modern' else 'تقليدي كثيف')
            name = 'kabyle_%s_%d' % (st, meta['seed'])
        elif want_new and u['garment'] in ('caftan', 'fergani', 'blouza', 'chedda'):
            from dst_ai.design import couture as CT
            fn_map = {'caftan': CT.caftan_front_new, 'fergani': CT.fergani_bodice_new,
                      'blouza': CT.blouza_yoke_new, 'chedda': CT.chedda_front_new}
            pat, meta = fn_map[u['garment']](size=42, seed=seed)
            u['seed'] = meta['seed']
            summary = 'تصميم كوتور %s جديد كلياً — مقاس 42، 0 تداخل و0 في هامش الخياطة' % garments.G[u['garment']]['ar']
            name = '%s_new_%d' % (u['garment'], meta['seed'])
        else:
            if lib is None and garments.G[u['garment']]['pieces'][u['piece'] or next(iter(garments.G[u['garment']]['pieces']))]['how'] in ('library', 'classic'):
                raise RuntimeError('المكتبة ما زالت تُفهرس، انتظر قليلاً...')
            pat, summary, name, meta = garments.make_piece(lib, u['garment'], u['piece'], seed, text, size_cm)
            u['seed'] = meta.get('seed')
            others = [p['ar'] for k, p in garments.G[u['garment']]['pieces'].items() if k != meta['piece']]
            if others:
                summary += '\nقطع أخرى لهذا الزي: ' + '، '.join(others) + ' (اذكر اسم القطعة)'
    elif u['mode'] == 'karakou':
        req = u['req']
        if lib is None and req.get('engine') not in ('new', 'classic'):
            raise RuntimeError('المكتبة ما زالت تُفهرس، انتظر قليلاً...')
        req['guides'] = bool(guides) and req.get('guides', True)
        if size_cm:
            req['width'], req['height'] = size_cm * 10, None
        if req.get('jacket') and req.get('engine') == 'new':
            from dst_ai.design import couture as CT
            pat, meta = CT.karakou_jacket_new(size=req.get('size') or 42, seed=seed,
                                              density='dense' if req.get('density', 0.45) >= 0.5 else 'normal')
            summary = ('فهمت: واجهة سترة كاراكو عاصمي جديدة كلياً (مفتوحة من الأمام — مقاس %d، 0 تداخل، 0 في هامش الخياطة)\n(رقم التصميم: %d)'
                       % (meta['size'], meta['seed']))
            name = 'karakou_jacket_%d' % meta['seed']
            u['seed'] = meta['seed']
        else:
            pat, meta, summary = K.generate(lib, req, seed)
            summary += '\n(رقم التصميم: %d)' % meta['seed']
            name = '%s_%d' % (req['part'], meta['seed'])
            u['seed'] = meta['seed']
    else:
        spec = u['spec']
        if size_cm:
            spec['size_mm'] = max(10.0, min(400.0, size_cm * 10))
        pat, warns = dz.build_pattern(spec, font=font, density=density, fabric=fab)
        heights = [e.pop('_height_mm') for e in spec['elements'] if e.get('_height_mm')]
        summary = dz.describe(spec) + ('\n' + '\n'.join(warns) if warns else '')
        words = [e.get('text') or e.get('shape') for e in spec['elements']]
        name = '_'.join(w for w in words if w)[:30] or 'design'
    # فحص التوافق التراثي (منع خلط التقنيات والقطع بين الألبسة)
    if u['mode'] in ('garment', 'karakou'):
        try:
            from dst_ai.patterns import compatibility_matrix as CM
            _gk = u['garment'] if u['mode'] == 'garment' else (u['req'].get('family') or 'karakou')
            _pk = u.get('piece') if u['mode'] == 'garment' else u['req'].get('part')
            _techs = CM.technique_from_text(text)
            if not _techs and u['mode'] == 'karakou' and u['req'].get('technique'):
                _techs = [u['req']['technique']]
            _issues = CM.check(_gk, piece=_pk, technique=_techs or None, fabric=fab,
                               size=u['req'].get('size') if u['mode'] == 'karakou' else None,
                               width_mm=(size_cm * 10) if size_cm else (u['req'].get('width') if u['mode'] == 'karakou' else None))
            if _issues:
                u['compatibility'] = [{'level': lv, 'message': ms, 'suggestion': sg} for lv, ms, sg in _issues]
                warns_cm = [ms + (f' (البديل: {sg})' if sg else '') for lv, ms, sg in _issues if lv == 'error']
                if warns_cm:
                    summary = '⚠ تنبيه توافق تراثي: ' + '؛ '.join(warns_cm) + '\n' + summary
        except Exception:
            pass
    from dst_ai.engine import quality
    fixed = R.autofix(pat)
    part = u['req']['part'] if u['mode'] == 'karakou' else ('neck' if u['mode'] == 'garment' else None)
    # نفس حكم karakou.generate: قالب غير متناظر أصلاً (نصف رقبة، symmetry < 0.6) لا يُعاقَب على التناظر
    tsym = meta.get('symmetry') if u['mode'] in ('karakou', 'garment') and isinstance(meta, dict) else None
    ev = quality.evaluate(pat, part, fabric=fab, metallic=u['metallic'], text_heights=heights,
                          symmetric=False if u['mode'] == 'simple' or (tsym is not None and tsym < 0.6) else True)
    chk = ev['check']
    u['verdict'] = {k: ev[k] for k in ('score', 'ok', 'reasons')}
    rep = R.report_text(chk)
    if u['mode'] == 'simple' or (u['mode'] == 'garment' and 'الحَكَم' not in summary):
        rep += '\n' + quality.verdict_text(ev)
    if fixed:
        rep += '\n🔧 أُصلحت %d غرزة تلقائياً.' % fixed
    u['check'] = chk
    u['summary'] = summary
    head =('%s\n' % u['note'] if u['note'] else '') + 'فهمت (%s):\n' % u['how']
    return pat, head + summary + '\n' + rep, name, u


# ============================================================================
# «عقل الفهم» المدرَّب (training/) — يعمل عبر Ollama أو LM Studio على الجهاز
# ============================================================================
PLANNER_SYSTEM = 'Convert the embroidery request into a DST_AI plan. Reply with JSON only.'
LMSTUDIO = 'http://127.0.0.1:1234'


def _settings():
    import os
    try:
        with open(os.path.join(__import__('dst_ai').CACHE, 'settings.json'), encoding='utf-8') as f:
            return json.load(f)
    except Exception:
        return {}


def _planner_name():
    return _settings().get('planner_model', 'dst-ai-planner')


def _lmstudio_headers():
    import os
    tok = os.environ.get('LM_API_TOKEN') or _settings().get('lmstudio_token')
    h = {'Content-Type': 'application/json'}
    if tok:
        h['Authorization'] = 'Bearer ' + tok
    return h


def planner_backend(timeout=0.6):
    """('ollama'|'lmstudio', model) إن كان النموذج المدرَّب متاحاً، وإلا None."""
    name = _planner_name()
    for m in ollama_models(timeout):
        if m == name or m.startswith(name + ':'):
            return 'ollama', m
    try:
        req = urllib.request.Request(LMSTUDIO + '/v1/models', headers=_lmstudio_headers())
        ids = [m['id'] for m in json.loads(urllib.request.urlopen(req, timeout=timeout).read()).get('data', [])]
        for i in ids:
            if name in i:
                return 'lmstudio', i
    except Exception:
        pass
    return None


def ask_planner(text, timeout=120):
    """يعيد خطة JSON من النموذج المدرَّب، أو None."""
    be = planner_backend()
    if not be:
        return None
    kind, model = be
    msgs = [{'role': 'system', 'content': PLANNER_SYSTEM}, {'role': 'user', 'content': text}]
    try:
        if kind == 'ollama':
            body = json.dumps({'model': model, 'messages': msgs, 'stream': False, 'format': 'json',
                               'options': {'temperature': 0}}).encode()
            r = urllib.request.Request(OLLAMA + '/api/chat', body, {'Content-Type': 'application/json'})
            content = json.loads(urllib.request.urlopen(r, timeout=timeout).read())['message']['content']
        else:
            body = json.dumps({'model': model, 'messages': msgs, 'temperature': 0, 'max_tokens': 200}).encode()
            r = urllib.request.Request(LMSTUDIO + '/v1/chat/completions', body, _lmstudio_headers())
            content = json.loads(urllib.request.urlopen(r, timeout=timeout).read())['choices'][0]['message']['content']
        content = content[content.find('{'): content.rfind('}') + 1]
        return json.loads(content)
    except Exception:
        return None


def plan_to_internal(p):
    """خطة النموذج المدرَّب ← نفس صيغة understand()."""
    if not isinstance(p, dict):
        return None
    mode = p.get('mode')
    if mode == 'garment':
        from dst_ai.design import garments
        if p.get('garment') not in garments.G:
            return None
        g = garments.G[p['garment']]
        piece = p.get('piece') if p.get('piece') in g['pieces'] else None
        return {'mode': 'garment', 'garment': p['garment'], 'piece': piece, 'set': bool(p.get('set')), 'fabric': g['fabric'],
                'family': g.get('family')}
    j = dict(p)
    if mode == 'karakou':
        j['motifs'] = {k: v for k, v in (p.get('motifs') or {}).items()}
        j.setdefault('density', 'normal')
    if mode == 'simple' and p.get('size_cm'):
        j['size_mm'] = float(p['size_cm']) * 10
    return _from_llm(j)
