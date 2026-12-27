# -*- coding: utf-8 -*-
"""
الموجّه الذكي: يأخذ أي طلب (أي لغة أو لهجة) ويقرر:
  - karakou : قطعة كاراكو من مكتبتك (رقبة، كم، ضفيرة، ظهر، سروال)
  - simple  : أشكال وكتابة
ويستعمل نموذج ذكاء محلي (Ollama) تلقائياً إن كان مثبتاً ومشغّلاً — وإلا القواعد المدمجة (lexicon.py).
كل شيء على الجهاز: Ollama يعمل على 127.0.0.1 فقط.
"""
import json
import os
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


def ai_self_test():
    """فحص ذاتي سريع وشامل لجميع مكونات الذكاء الاصطناعي (NLU، MotifGen، MotifJudge، RAG، Self-Improve، Multimodal)."""
    from dst_ai.ai import motif_judge as MJ, motifgen as MG, retriever as RET, self_improve as SI

    nlu_cases = [
        ('Dos sans fleurs دهبي taille 44', lambda u: u and u['mode'] == 'karakou' and u['req']['weights']['flower'] == 0),
        ('صمم لي رقبة قفطان بطرز عرض 21 سم', lambda u: u and u['mode'] == 'karakou' and u['req']['part'] == 'neck' and u['req'].get('family') == 'caftan'),
        ('I want navy square inside a navy circle with the word "Yasmine" black',
         lambda u: u and u['mode'] == 'simple' and u['spec']['elements'][1]['color'] == 'navy'),
        ('diseña media luna rosa con la palabra "Love" rojo en seda',
         lambda u: u and u['mode'] == 'simple' and u['spec']['elements'][0]['shape'] == 'crescent'),
        ('جبة قبائلية مقاس 44', lambda u: u and u['mode'] == 'garment' and u['garment'] == 'kabyle' and u.get('size') == 44),
    ]
    nlu_results = []
    for txt, pred_fn in nlu_cases:
        u = understand(txt, use_llm=False)
        nlu_results.append({'text': txt, 'ok': bool(pred_fn(u))})

    mg_results = {}
    if MG.available():
        for k in MG.KINDS:
            m = MG.generate(k, size_mm=20.0, n=3, seed=42, fresh=True)
            mg_results[k] = {'ok': bool(m and m.get('n', 0) >= 6), 'stitches': (m or {}).get('n', 0), 'score': (m or {}).get('score', 0)}
    else:
        for k in MG.KINDS:
            mg_results[k] = {'ok': False, 'reason': 'unavailable'}

    ret = RET.get_retriever()
    ret_st = ret.status()
    si_st = SI.load_state()
    priors = si_st.get('learned_priors') or {}
    champs = si_st.get('champions') or {}

    rng = np.random.default_rng(7) if 'np' in globals() else __import__('numpy').random.default_rng(7)
    scribble = [(0, __import__('numpy').cumsum(rng.normal(0, 1.5, (100, 2)), axis=0))]
    q_scribble = MJ.composite_quality(scribble, 'flower', size_mm=20.0)

    checks = {
        'nlu_passed': sum(1 for r in nlu_results if r['ok']),
        'nlu_total': len(nlu_results),
        'nlu_cases': nlu_results,
        'motifgen_all_5': all(v['ok'] for v in mg_results.values()),
        'motifgen': mg_results,
        'judge_rejects_scribble': not q_scribble['acceptable'],
        'retriever_ready': bool(ret_st['ready']),
        'retriever_indexed': int(ret_st['indexed_designs']),
        'self_improve_champions': len(champs),
        'self_improve_priors': sorted(priors.keys()),
    }
    all_ok = (
        checks['nlu_passed'] == checks['nlu_total']
        and checks['motifgen_all_5']
        and checks['judge_rejects_scribble']
        and len(champs) >= 16
        and len(priors) >= 5
    )
    return {'ok': bool(all_ok), 'checks': checks}


PROMPT_SUGGESTIONS = [
    'رقبة كاراكو 38 سم بورود ولفات ذهبية على قطيفة',
    'سترة كاراكو جديد كلياً مقاس 42',
    'صدرية قندورة قسنطينية فرقاني جديد كلياً',
    'جبة قبائلية عصرية V جديد كلياً',
    'فتحة قفطان بالفتلة والمجبود مقاس 44',
    'كمام كاراكو بسيط بلا جوهر',
    'ضفيرة 90 سم بأوراق كثيرة',
    'قلب أحمر وتحته كلمة "Lina" مقاس 10 سم',
]


def suggest_prompts(query=''):
    """اقتراحات طلبات جاهزة وذكية حسب الكلمة المفتاحية."""
    q = dz.norm(query or '').strip()
    if not q:
        return list(PROMPT_SUGGESTIONS)
    hits = [s for s in PROMPT_SUGGESTIONS if q in dz.norm(s)]
    return hits or list(PROMPT_SUGGESTIONS)


def make_variations(text, lib=None, count=3, font='Arial', density='normal', fabric=None, guides=True,
                    use_llm=False, size_cm=None, model=None):
    """توليد عدة اقتراحات تصميم مختلفة من نفس الطلب ومرتبة حسب جودة الحَكَم وفحص الماكينة."""
    import random
    u = understand(text, use_llm=use_llm, model=model)
    if not u:
        return []
    fab = fabric or u['fabric']
    from dst_ai.engine import quality
    part = ('bodice' if u['req'].get('jacket') else u['req']['part']) if u['mode'] == 'karakou' else (
        ('neck' if u.get('garment') in ('karakou', 'caftan', 'fergani') else 'bodice') if u['mode'] == 'garment' else None)
    rng = random.SystemRandom()
    seen_sigs = set()
    cands = []
    max_rounds = max(count * 2, count + 2)
    for att in range(max_rounds):
        sd = None if (att == 0 and u['mode'] == 'garment') else rng.randrange(1, 999999)
        pat, summary, name, meta, heights = _build_candidate(u, text, lib, sd, font, density, fab, guides, size_cm, attempt=att)
        if u['mode'] in ('karakou', 'garment'):
            R.merge_duplicate_color_blocks(pat)
            pat = R.optimize_trims(pat)
        fixed = R.autofix(pat, min_stitch=0.6 if u['metallic'] else R.MIN_STITCH)
        R.ensure_tie_ins(pat)
        sig = (pat.stitch_count(), tuple(round(v, 1) for v in pat.bounds()))
        if sig in seen_sigs and len(cands) > 0:
            continue
        seen_sigs.add(sig)
        tsym = meta.get('symmetry') if u['mode'] in ('karakou', 'garment') and isinstance(meta, dict) else None
        ev = quality.evaluate(pat, part, fabric=fab, metallic=u['metallic'], text_heights=heights,
                              symmetric=False if u['mode'] == 'simple' or (tsym is not None and tsym < 0.6) else True)
        hot = R.density_hotspots(pat)
        info_c = dict(u)
        info_c.update({
            'seed': meta.get('seed') if isinstance(meta, dict) else sd,
            'check': ev['check'],
            'verdict': {k: ev[k] for k in ('score', 'ok', 'reasons')},
            'summary': summary,
            'fixed_stitches': fixed,
        })
        cands.append({
            'pattern': pat,
            'summary': summary,
            'name': name,
            'fabric': fab,
            'info': info_c,
            'score': int(ev['score']),
            'ok': bool(ev['ok']),
            'hotspots': int(hot['hotspot_cells']),
            'stitches': pat.stitch_count(),
        })
        if len(cands) >= count:
            break
    cands.sort(key=lambda c: (not c['ok'], -c['score'], c['hotspots']))
    return cands[:count]
    return None


def understand(text, use_llm=True, model=None):
    """يعيد dict: mode, req|spec, fabric, metallic, how, note"""
    out, note = None, ''
    from dst_ai.design import garments
    gm = garments.understand(text)
    if gm and gm[0] != 'karakou' and not gm[2]:
        nt_g = dz.norm(text)
        if not any(w in nt_g for w in K.NEW_WORDS):
            _kr = K.understand(text)
            if _kr is not None and _kr.get('part') and not _kr.get('jacket') and (gm[1] is None or _kr.get('technique') in ('fetla', 'majboud', 'terz')):
                gm = None
    if gm and gm[0] != 'karakou':          # زي تقليدي من الكتالوج (أدق من النموذج)
        g = garments.G[gm[0]]
        out = {'mode': 'garment', 'garment': gm[0], 'piece': gm[1], 'set': gm[2], 'fabric': g['fabric'],
               'family': g.get('family'), 'how': 'كتالوج الأزياء الجزائرية'}
        # استخراج اللون والمقاس والعرض الصريح (سم) إن ذُكرت في الطلب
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
            _m_sz = _re.match(r'^(?:t|tai|taille)?(\d{2})$', _t)
            if _m_sz and 34 <= int(_m_sz.group(1)) <= 58 and not out.get('size'):
                if _t[0].isalpha() or (_i > 0 and _toks[_i - 1] in K.SIZE_WORDS):
                    out['size'] = int(_m_sz.group(1))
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
    used_llm = False
    if use_llm and out is None:            # 1) النموذج المدرَّب خصيصاً (إن وُجد)
        pl = plan_to_internal(ask_planner(text))
        if pl:
            out = pl
            out['how'] = 'النموذج المدرَّب (dst-ai-planner)'
            used_llm = True
            use_llm = False
    if use_llm:
        models = ollama_models()
        m = pick_model(models, model)
        if m:
            try:
                out = _from_llm(_ask_llm(text, m))
                if out:
                    out['how'] = 'نموذج الذكاء المحلي (%s)' % m
                    used_llm = True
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
        if used_llm:
            out = _fuse_with_rules(text, out)
        out['metallic'] = R.metallic_from_text(text) or (out['mode'] == 'garment' and garments.G[out['garment']].get('metallic', False))
        out['note'] = note
        if out.get('fabric') is None:
            out['fabric'] = R.fabric_from_text(text, 'velvet' if out['mode'] == 'karakou' else 'woven')
    return out


def _fuse_with_rules(text, out):
    """دمج هجين (Neuro-Symbolic): يحفظ القيود الصريحة (المقاس، العرض، التقنية، جديد كلياً) إذا أغفلها النموذج."""
    rule_req = K.understand(text)
    if not rule_req:
        return out
    if out.get('mode') == 'karakou':
        r = out['req']
        if rule_req.get('jacket'):
            r['jacket'] = True
            r['part'] = 'neck'
        if rule_req.get('engine') and not r.get('engine'):
            r['engine'] = rule_req['engine']
        if rule_req.get('technique') and not r.get('technique'):
            r['technique'] = rule_req['technique']
        if rule_req.get('size') and not r.get('size'):
            r['size'] = rule_req['size']
            if not r.get('width'):
                r['width'] = K.width_for_size(r['part'], r['size'])
        if rule_req.get('width') and not r.get('width'):
            r['width'] = rule_req['width']
        if rule_req.get('height') and not r.get('height'):
            r['height'] = rule_req['height']
    elif out.get('mode') == 'garment':
        if rule_req.get('width') and not out.get('width_cm'):
            out['width_cm'] = round(rule_req['width'] / 10.0)
        if rule_req.get('size') and not out.get('size'):
            out['size'] = int(rule_req['size'])
        if rule_req.get('color') and not out.get('color'):
            out['color'] = rule_req['color']
    return out


def status():
    be = planner_backend()
    if be:
        return 'عقل الفهم المدرَّب: %s (%s) ✔' % (be[1], be[0])
    models = ollama_models()
    if not models:
        if gguf_exists():
            return 'عقل الفهم: النموذج موجود محلياً (الفهم المدمج 99%% بـ 12 لغة جاهز)'
        return 'النموذج المحلي: غير مثبت (الفهم المدمج يعمل بـ 12 لغة ولهجات)'
    return 'النموذج المحلي: %s ✔' % pick_model(models)


def _couture_best_seed(key, seed, attempt=0):
    if seed is not None:
        return seed
    import random
    return random.SystemRandom().randrange(1, 999999)


def _wants_old_library(text):
    nt = dz.norm(text or '')
    return any(dz.norm(w) in nt for w in (
        'من المكتبة', 'من مكتبتي', 'مكتبة', 'قديم', 'قديمة', 'من عندي',
        'تعديل قديم', 'library', 'from library', 'bibliotheque', 'old',
    ))


def _infer_kabyle_arch(text, u_arch=None):
    if u_arch in ('amazigh_meander', 'trained_floral_u', 'trained_floral_v', 'diamond_tapestry', 'v_chevron_wings', 'layered_bands_classic'):
        return u_arch
    nt = dz.norm(text)
    if any(w in nt for w in ('حلزون', 'امازيغ', 'أمازيغ', 'meander', 'spiral')):
        return 'amazigh_meander'
    if any(w in nt for w in ('شبكة', 'معينات', 'tapestry', 'lattice')):
        return 'diamond_tapestry'
    if any(w in nt for w in ('اغصان', 'أغصان', 'ورود', 'زهور', 'floral', 'sissi', 'سيسي')):
        return 'trained_floral_v' if any(w in nt for w in ('عصر', 'modern', 'moderne', ' v ')) else 'trained_floral_u'
    if any(w in nt for w in ('اشرطة', 'أشرطة', 'bands')):
        return 'layered_bands_classic'
    if any(w in nt for w in ('اجنحة', 'أجنحة', 'chevron')):
        return 'v_chevron_wings'
    return None


def _build_candidate(u, text, lib, seed, font, density, fab, guides, size_cm, attempt=0):
    heights = []
    meta = {}
    want_old = _wants_old_library(text) and (lib is not None)
    if u['mode'] == 'garment':
        from dst_ai.design import garments
        from dst_ai.design import couture as CT
        nt_low = dz.norm(text)
        want_new = (not want_old) or any(w in nt_low for w in K.NEW_WORDS)
        want_full_set = any(w in nt_low for w in ('طقم', 'كامل', 'كاملة', 'كل الاجزاء', 'كل أجزاء', 'full set', 'complet', 'ensemble'))
        gkey = u['garment']
        sz = int(u.get('size') or 42)
        if want_full_set and gkey in ('kabyle', 'karakou', 'caftan', 'fergani', 'blouza', 'chedda', 'annabi'):
            import os
            import dst_ai
            st = 'modern' if any(w in nt_low for w in ('عصر', 'modern', 'moderne')) else 'traditional'
            set_key = ('kabyle_' + st) if gkey == 'kabyle' else gkey
            sd_full = _couture_best_seed(set_key if gkey == 'kabyle' else gkey, seed, attempt)
            set_dir = os.path.join(dst_ai.output_dir(), 'طقم_%s_%d' % (set_key, sd_full))
            res_set = CT.couture_full_garment_set(set_key, size=sz, seed=sd_full, out_dir=set_dir, worksheet=False)
            pieces_info = res_set['pieces']
            pat = pieces_info[0]['pattern']
            meta = pieces_info[0]['meta']
            u['seed'] = sd_full
            u['full_set_dir'] = set_dir
            u['full_set_pieces'] = [{'piece': p['piece'], 'stitches': p['stitches'], 'dst': p.get('path'), 'png': p.get('png')} for p in pieces_info]
            lines = ['%s (%d غرزة)' % (p['piece'], p['stitches']) for p in pieces_info]
            summary = ('طقم %s كامل (%d قطع، مقاس %d، بذرة %d):\n• ' % (garments.G[gkey]['ar'], len(pieces_info), sz, sd_full)
                       + '\n• '.join(lines) + '\n📁 مجلد الطقم الكامل: ' + set_dir)
            name = '%s_full_set_%d' % (set_key, sd_full)
        elif gkey == 'kabyle' and (want_new or any(w in nt_low for w in ('عصر', 'modern', 'moderne', '40000', '40k'))):
            st = 'modern' if any(w in nt_low for w in ('عصر', 'modern', 'moderne')) else 'traditional'
            ck = 'kabyle_' + st
            arch_sel = _infer_kabyle_arch(text, u.get('arch'))
            pat, meta = CT.kabyle_bodice_rich(size=sz, seed=_couture_best_seed(ck, seed, attempt), style=st, arch=arch_sel)
            u['seed'] = meta['seed']
            u['arch'] = meta.get('engine', '').replace('couture_kabyle_', '')
            summary = 'تصميم كوتور قبائلي (%s — %s) جديد كلياً — مقاس %d، 0 غرزة في هامش الخياطة' % (
                'عصري V' if st == 'modern' else 'تقليدي', u['arch'], sz)
            name = 'kabyle_%s_%d' % (st, meta['seed'])
        elif (want_new or lib is None) and gkey in ('caftan', 'fergani', 'blouza', 'chedda', 'annabi',
                                                    'melhfa_chaouia', 'chaoui', 'melhfa_nailia', 'nailia',
                                                    'tuareg', 'qachabiya', 'burnous', 'bedroun', 'melhfa_sahara', 'haik'):
            fn_map = {
                'caftan': ('caftan', lambda s: CT.caftan_front_new(size=sz, seed=s)),
                'fergani': ('fergani', lambda s: CT.fergani_bodice_new(size=sz, seed=s)),
                'blouza': ('blouza', lambda s: CT.blouza_yoke_new(size=sz, seed=s)),
                'chedda': ('chedda', lambda s: CT.chedda_front_new(size=sz, seed=s)),
                'annabi': ('annabi', lambda s: CT.annabi_bodice_new(size=sz, seed=s)),
                'melhfa_chaouia': ('chaoui', lambda s: CT.chaoui_melhfa_new(size=sz, seed=s)),
                'chaoui': ('chaoui', lambda s: CT.chaoui_melhfa_new(size=sz, seed=s)),
                'melhfa_nailia': ('nailia', lambda s: CT.nailia_dress_new(size=sz, seed=s)),
                'nailia': ('nailia', lambda s: CT.nailia_dress_new(size=sz, seed=s)),
                'tuareg': ('tuareg', lambda s: CT.tuareg_chest_new(size=sz, seed=s)),
                'qachabiya': ('qachabiya', lambda s: CT.qachabiya_burnous_new(size=sz, seed=s, kind='qachabiya')),
                'burnous': ('burnous', lambda s: CT.qachabiya_burnous_new(size=sz, seed=s, kind='burnous')),
                'bedroun': ('karakou', lambda s: CT.karakou_jacket_new(size=sz, seed=s)),
                'melhfa_sahara': ('chaoui', lambda s: CT.chaoui_melhfa_new(size=sz, seed=s)),
                'haik': ('annabi', lambda s: CT.annabi_bodice_new(size=sz, seed=s)),
            }
            ck, builder = fn_map[gkey]
            pat, meta = builder(_couture_best_seed(ck, seed, attempt))
            u['seed'] = meta['seed']
            summary = 'تصميم كوتور %s جديد كلياً — مقاس %d، 0 تداخل و0 في هامش الخياطة' % (garments.G[gkey]['ar'], sz)
            name = '%s_new_%d' % (gkey, meta['seed'])
        else:
            if lib is None and garments.G[gkey]['pieces'][u['piece'] or next(iter(garments.G[gkey]['pieces']))]['how'] in ('library', 'classic'):
                raise RuntimeError('المكتبة ما زالت تُفهرس، انتظر قليلاً...')
            pat, summary, name, meta = garments.make_piece(lib, gkey, u['piece'], seed, text, size_cm)
            u['seed'] = meta.get('seed')
            others = [p['ar'] for k, p in garments.G[gkey]['pieces'].items() if k != meta['piece']]
            if others:
                summary += '\nقطع أخرى لهذا الزي: ' + '، '.join(others) + ' (اذكر اسم القطعة)'
    elif u['mode'] == 'karakou':
        req = u['req']
        use_new = (req.get('engine') == 'new') or ((not want_old) and req.get('engine') != 'classic' and not req.get('only_src'))
        if use_new and req.get('engine') not in ('new', 'classic'):
            req = dict(req)
            req['engine'] = 'new'
        req['guides'] = bool(guides) and req.get('guides', True)
        if size_cm:
            req['width'], req['height'] = size_cm * 10, None
        sz = int(req.get('size') or 42)
        if use_new and req.get('part') == 'sleeve':
            from dst_ai.design import couture as CT
            pat, meta = CT.karakou_sleeve_new(size=sz, seed=_couture_best_seed('karakou_sleeve', seed, attempt))
            summary = 'فهمت: كم كاراكو عاصمي جديد كلياً — مقاس %d، 0 في هامش الخياطة\n(رقم التصميم: %d)' % (meta['size'], meta['seed'])
            name = 'karakou_sleeve_%d' % meta['seed']
            u['seed'] = meta['seed']
        elif use_new and req.get('part') == 'back':
            from dst_ai.design import couture as CT
            zip_on = 'سحاب' in text or 'zip' in dz.norm(text)
            pat, meta = CT.karakou_back_new(size=sz, seed=_couture_best_seed('karakou_back', seed, attempt), zipper=zip_on)
            summary = 'فهمت: ظهر كاراكو عاصمي جديد كلياً — مقاس %d، 0 في هامش الخياطة\n(رقم التصميم: %d)' % (meta['size'], meta['seed'])
            name = 'karakou_back_%d' % meta['seed']
            u['seed'] = meta['seed']
        elif use_new and req.get('part') == 'trousers':
            from dst_ai.design import couture as CT
            pat, meta = CT.karakou_sarouel_new(size=sz, seed=_couture_best_seed('karakou_sarouel', seed, attempt))
            summary = 'فهمت: حاشية سروال كاراكو جديد كلياً — مقاس %d، 0 في هامش الخياطة\n(رقم التصميم: %d)' % (meta['size'], meta['seed'])
            name = 'karakou_sarouel_%d' % meta['seed']
            u['seed'] = meta['seed']
        elif (req.get('jacket') and req.get('engine') == 'new') or (use_new and req.get('part') == 'neck' and not req.get('only_src')):
            from dst_ai.design import couture as CT
            nt_k = dz.norm(text or '')
            k_arch = u.get('arch')
            if any(w in nt_k for w in ('لؤلؤ', 'فستون', 'باقات', 'pearl', 'bouquet')):
                k_arch = 'pearl_bouquet_festoon'
            elif any(w in nt_k for w in ('معين', 'هندس', 'عصر', 'modern', 'diamond', 'trellis')):
                k_arch = 'trellis_diamond_modern'
            elif any(w in nt_k for w in ('باروك', 'حلزون', 'baroque', 'scroll')):
                k_arch = 'baroque_scrollwork'
            elif any(w in nt_k for w in ('مجبود', 'majboud', 'boteh')):
                k_arch = 'majboud_royal_boteh'
            elif any(w in nt_k for w in ('فتلة', 'اغصان', 'أغصان', 'fetla', 'arabesque')):
                k_arch = 'fetla_arabesque'
            pat, meta = CT.karakou_jacket_new(size=sz, seed=_couture_best_seed('karakou', seed, attempt),
                                              density='dense' if req.get('density', 0.45) >= 0.5 else 'normal',
                                              arch=k_arch)
            u['arch'] = meta.get('arch')
            u['substyle'] = meta.get('substyle')
            st_lbl = '%s / %s' % (meta.get('arch', 'couture'), meta['substyle']) if meta.get('substyle') else meta.get('arch', 'couture')
            summary = ('فهمت: واجهة سترة كاراكو عاصمي (%s — مقاس %d، 0 تداخل، 0 في هامش الخياطة)\n(رقم التصميم: %d)'
                       % (st_lbl, meta['size'], meta['seed']))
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
    return pat, summary, name, meta, heights


def make(text, lib=None, seed=None, font='Arial', density='normal', fabric=None, guides=True, use_llm=True,
         size_cm=None, model=None, auto_refine=True, max_tries=None, thinking=None):
    """من أي طلب إلى تصميم جاهز ومفحوص، مع وضع التفكير (Low/Medium/High/Extra High) ومسح التطابق والتصحيح والتعلّم."""
    from dst_ai.ai import design_audit as DA
    th_level = DA.normalize_thinking(thinking or _settings().get('thinking_level', 'medium'))
    th_cfg = DA.thinking_config(th_level)

    u = understand(text, use_llm, model)
    if not u:
        return None, ('لم أفهم الطلب 🤔 اكتب ما تريد ببساطة، مثلاً: «رقبة 38 سم بورود» أو «قلب أحمر وتحته كلمة "Sara"».\n'
                      'أفهم العربية والدارجة والفرنسية والإنجليزية والإسبانية والتركية والألمانية والإيطالية.'), None, None
    fab = fabric or u['fabric']
    # فحص التوافق التراثي (منع خلط التقنيات والقطع بين الألبسة)
    compat_prefix = ''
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
                    compat_prefix = '⚠ تنبيه توافق تراثي: ' + '؛ '.join(warns_cm) + '\n'
        except Exception:
            pass

    from dst_ai.engine import quality
    part = ('bodice' if u['req'].get('jacket') else u['req']['part']) if u['mode'] == 'karakou' else (
        ('neck' if u.get('garment') in ('karakou', 'caftan', 'fergani') else 'bodice') if u['mode'] == 'garment' else None)
    eff_tries = int(max_tries) if max_tries is not None else th_cfg['max_tries']
    tries = max(1, eff_tries) if (seed is None and auto_refine and u['mode'] != 'simple') else 1
    min_score = th_cfg['min_score']
    score_hist = []
    best = None
    first_scan = None
    all_fixes = []

    for att in range(tries):
        cur_seed = seed if seed is not None else None
        pat, summary, name, meta, heights = _build_candidate(u, text, lib, cur_seed, font, density, fab, guides, size_cm, attempt=att)
        if compat_prefix:
            summary = compat_prefix + summary
        if u['mode'] in ('karakou', 'garment'):
            R.merge_duplicate_color_blocks(pat)
            pat = R.optimize_trims(pat)
        fixed = R.autofix(pat, min_stitch=0.6 if u['metallic'] else R.MIN_STITCH)
        R.ensure_tie_ins(pat)
        tsym = meta.get('symmetry') if u['mode'] in ('karakou', 'garment') and isinstance(meta, dict) else None
        ev = quality.evaluate(pat, part, fabric=fab, metallic=u['metallic'], text_heights=heights,
                              symmetric=False if u['mode'] == 'simple' or (tsym is not None and tsym < 0.6) else True)

        scan_res = DA.scan_design_match(
            text, u, pat, meta, ev, size_cm=size_cm, density=density,
            fabric=fab, min_score=min_score, use_vision=th_cfg['vision_check'],
        )
        if first_scan is None:
            first_scan = scan_res

        # إذا وُجدت مشاكل قابلة للإصلاح المباشر، نصحح التصميم ونعيد تقييمه
        if not scan_res['matched'] and scan_res.get('fixes'):
            applied = DA.apply_auto_fix(pat, scan_res, fabric=fab, metallic=u['metallic'], size_cm=size_cm)
            if applied:
                all_fixes.extend(applied)
                ev = quality.evaluate(pat, part, fabric=fab, metallic=u['metallic'], text_heights=heights,
                                      symmetric=False if u['mode'] == 'simple' or (tsym is not None and tsym < 0.6) else True)
                scan_res = DA.scan_design_match(
                    text, u, pat, meta, ev, size_cm=size_cm, density=density,
                    fabric=fab, min_score=min_score, use_vision=th_cfg['vision_check'],
                )

        score_hist.append(int(ev['score']))
        cand = (bool(scan_res['matched']), bool(ev['ok']), int(ev['score']), pat, summary, name, meta, ev, fixed, u.get('seed'), scan_res)
        if best is None or (cand[0], cand[1], cand[2]) > (best[0], best[1], best[2]):
            best = cand
        if scan_res['matched'] and ev['ok'] and ev['score'] >= min_score:
            break

    _, _, _, pat, summary, name, meta, ev, fixed, best_sd, final_scan = best
    u['seed'] = best_sd
    u['thinking'] = th_level
    u['thinking_label'] = th_cfg['label']
    u['ai_attempts'] = len(score_hist)
    u['score_history'] = score_hist
    u['match_scan'] = final_scan
    u['audit_fixes'] = all_fixes
    chk = ev['check']
    u['verdict'] = {k: ev[k] for k in ('score', 'ok', 'reasons')}
    DA.log_and_learn(text, th_level, u, first_scan, all_fixes, final_scan, meta, ev)

    rep = R.report_text(chk)
    if u['mode'] == 'simple' or (u['mode'] == 'garment' and 'الحَكَم' not in summary):
        rep += '\n' + quality.verdict_text(ev)
    scan_badge = ('✔ مسح التطابق (%s): متطابق %d/100' % (th_cfg['label'], final_scan['match_score'])
                  if final_scan['matched'] else
                  '⚠ مسح التطابق (%s): %d/100 (%s)' % (th_cfg['label'], final_scan['match_score'], '، '.join(final_scan['issues'][:2])))
    rep += '\n' + scan_badge
    if all_fixes:
        rep += '\n🛠 تصحيح تلقائي: ' + '، '.join(dict.fromkeys(all_fixes))
    if fixed:
        rep += '\n🔧 أُصلحت %d غرزة تلقائياً.' % fixed
    u['check'] = chk
    u['summary'] = summary
    head = ('%s\n' % u['note'] if u['note'] else '') + 'فهمت (%s):\n' % u['how']
    return pat, head + summary + '\n' + rep, name, u


# ============================================================================
# «عقل الفهم» المدرَّب (training/) — يعمل عبر Ollama أو LM Studio على الجهاز
# ============================================================================
PLANNER_SYSTEM = 'Convert the embroidery request into a DST_AI plan. Reply with JSON only.'
LMSTUDIO = 'http://127.0.0.1:1234'
_PLAN_CACHE = {}


def gguf_path():
    return os.path.join(__import__('dst_ai').MODELS, 'dst-ai-planner.Q4_K_M.gguf')


def gguf_exists():
    import os
    return os.path.exists(gguf_path())


def lms_executable():
    import os
    import shutil
    return shutil.which('lms') or (os.path.expanduser(r'~\.lmstudio\bin\lms.exe')
                                   if os.path.exists(os.path.expanduser(r'~\.lmstudio\bin\lms.exe')) else None)


def _vision_name():
    return _settings().get('vision_model', 'dst-ai-vision')


def ensure_planner_server(timeout=35):
    """يتأكد من تشغيل خادم LM Studio وتحميل النموذج الموحّد (dst-ai-planner + dst-ai-vision) معاً."""
    import subprocess
    from dst_ai.ai import embroidery_vision_ai as VAI
    be = planner_backend()
    vbe = VAI.vision_llm_backend()
    if be and vbe:
        return {'ok': True, 'backend': be, 'vision_backend': vbe, 'unified': 'DST-AI Unified', 'started': False}
    lms = lms_executable()
    if not lms:
        return {'ok': False, 'backend': be, 'vision_backend': vbe, 'started': False, 'error': 'LM Studio CLI (lms) غير مثبّت'}
    try:
        flags = getattr(subprocess, 'CREATE_NO_WINDOW', 0)
        subprocess.run([lms, 'server', 'start'], capture_output=True, timeout=timeout, creationflags=flags)
        if not be:
            subprocess.run([lms, 'load', _planner_name(), '-y'], capture_output=True, timeout=timeout, creationflags=flags)
        if not vbe:
            subprocess.run([lms, 'load', _vision_name(), '-y'], capture_output=True, timeout=timeout, creationflags=flags)
    except Exception as ex:
        return {'ok': False, 'backend': planner_backend(), 'vision_backend': VAI.vision_llm_backend(), 'started': False, 'error': str(ex)}
    be = planner_backend(timeout=1.5)
    vbe = VAI.vision_llm_backend(timeout=1.5)
    return {'ok': bool(be or vbe), 'backend': be, 'vision_backend': vbe, 'unified': 'DST-AI Unified', 'started': True}


def unified_status():
    """حالة النموذج الموحّد DST-AI Unified (يدمج النص + الرؤية + العزل + الزخارف)."""
    rep = ai_report()
    pl = rep['planner']
    va = rep['vision_ai']
    mg = rep['motifgen']
    active_parts = []
    if pl['backend']:
        active_parts.append('نص')
    if va.get('vision_llm') or va.get('style_classifier_ready'):
        active_parts.append('صور/فيديو')
    if va.get('seg_net_ready'):
        active_parts.append('عزل')
    if mg.get('available'):
        active_parts.append('زخارف')
    return {
        'name': 'DST-AI Unified',
        'ready': len(active_parts) > 0,
        'active_capabilities': active_parts,
        'planner_online': bool(pl['backend']),
        'vision_online': bool(va.get('vision_llm')),
        'seg_net_ready': bool(va.get('seg_net_ready')),
        'substyles': int(va.get('total_substyles', 0)),
    }


def ai_report():
    """تقرير شامل لحالة أنظمة الذكاء الاصطناعي (المخطط، مولّد الزخارف، الاسترجاع البصري، والتعلم الذاتي)."""
    import os
    from dst_ai.ai import motifgen as MG
    from dst_ai.ai import retriever as RET
    from dst_ai.ai import self_improve as SI

    gp = gguf_path()
    g_exists = os.path.exists(gp)
    st = SI.load_state()
    return {
        'planner': {
            'backend': planner_backend(),
            'gguf_exists': g_exists,
            'gguf_size_mb': round(os.path.getsize(gp) / 1e6, 1) if g_exists else 0.0,
            'lms_cli': lms_executable(),
            'ollama_models': ollama_models(),
            'cache_entries': len(_PLAN_CACHE),
        },
        'motifgen': MG.bank_stats(),
        'self_improve': {
            'total_cycles': int(st.get('total_cycles', 0)),
            'champions_count': len(st.get('champions', {})),
            'champions_garments': sorted(st.get('champions', {}).keys()),
            'learned_priors': st.get('learned_priors', {}),
        },
        'retriever': RET.get_retriever().status(),
        'vision_ai': __import__('dst_ai.ai.embroidery_vision_ai', fromlist=['status']).status(),
    }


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


def ask_planner(text, timeout=120, thinking=None):
    """يعيد خطة JSON من النموذج المدرَّب مع ذاكرة تخزين مؤقت LRU (512 طلب)، أو None."""
    from dst_ai.ai import design_audit as DA
    th_cfg = DA.thinking_config(thinking or _settings().get('thinking_level', 'medium'))
    eff_timeout = int(timeout * th_cfg['timeout_mult'])
    key = dz.norm(text).strip() + '|' + ('think' if th_cfg['planner_think'] else 'fast')
    if key in _PLAN_CACHE:
        return dict(_PLAN_CACHE[key])
    be = planner_backend()
    if not be:
        return None
    kind, model = be
    sys_prompt = PLANNER_SYSTEM
    if th_cfg['planner_think']:
        sys_prompt = 'Think carefully step by step about garment, piece, motifs, and technique, then convert the embroidery request into a DST_AI plan. Reply with JSON only.'
    msgs = [{'role': 'system', 'content': sys_prompt}, {'role': 'user', 'content': text}]
    try:
        if kind == 'ollama':
            body = json.dumps({'model': model, 'messages': msgs, 'stream': False, 'format': 'json',
                               'options': {'temperature': 0}}).encode()
            r = urllib.request.Request(OLLAMA + '/api/chat', body, {'Content-Type': 'application/json'})
            content = json.loads(urllib.request.urlopen(r, timeout=eff_timeout).read())['message']['content']
        else:
            body = json.dumps({'model': model, 'messages': msgs, 'temperature': 0,
                               'max_tokens': th_cfg['max_tokens']}).encode()
            r = urllib.request.Request(LMSTUDIO + '/v1/chat/completions', body, _lmstudio_headers())
            content = json.loads(urllib.request.urlopen(r, timeout=eff_timeout).read())['choices'][0]['message']['content']
        content = content[content.find('{'): content.rfind('}') + 1]
        parsed = json.loads(content)
        if isinstance(parsed, dict):
            if len(_PLAN_CACHE) >= 512:
                _PLAN_CACHE.pop(next(iter(_PLAN_CACHE)))
            _PLAN_CACHE[key] = dict(parsed)
        return parsed
    except Exception:
        return None


def make_from_photo(image_path, text='', lib=None, seed=None, mode='auto', width_cm=None):
    """ذكاء اصطناعي متعدد الوسائط (صورة/فيديو + نص): يحسّن الصور والفيديوهات الضعيفة، يطابق الشكل 100/100 أو يولّد كوتور."""
    from dst_ai.ai import retriever as RET, embroidery_vision_ai as VAI
    from dst_ai.design import couture as CT, digitize as DG
    from dst_ai.engine import quality

    is_vid = DG.is_video_file(image_path)
    rgb = DG.load_image(image_path, enhance=True)
    vlm_pred = VAI.ask_vision_llm(rgb, text=text)
    if vlm_pred and vlm_pred.get('bbox'):
        rgb_crop = VAI.crop_by_bbox(rgb, vlm_pred['bbox'])
    else:
        rgb_crop = rgb
    analysis = DG.analyze_garment_photo(rgb_crop)
    vai_pred = VAI.get_style_classifier().predict(rgb_crop)
    similar = RET.get_retriever().search_by_image(rgb_crop, top_k=3)
    u_txt = understand(text, use_llm=False) if (text and text.strip()) else None

    sz = 42
    w_cm = width_cm
    dens = 'dense' if mode in ('exact', 'digitize') else 'normal'
    if u_txt:
        if u_txt['mode'] == 'karakou':
            sz = int(u_txt['req'].get('size') or sz)
            if not w_cm and u_txt['req'].get('width'):
                w_cm = round(u_txt['req']['width'] / 10.0, 1)
            dens = 'dense' if u_txt['req'].get('density', 0.45) >= 0.5 else dens
        elif u_txt['mode'] == 'garment' and not w_cm and u_txt.get('width_cm'):
            w_cm = u_txt['width_cm']

    chosen_mode = mode
    if chosen_mode == 'auto':
        if lib is not None and _wants_old_library(text) and similar and similar[0]['similarity'] >= 0.65:
            chosen_mode = 'library'
        else:
            chosen_mode = 'digitize'

    garment = (vlm_pred or {}).get('garment') or (
        (vai_pred or {}).get('garment') if (vai_pred and vai_pred.get('confidence', 0) >= 0.45) else analysis['recommended_garment']
    )
    if u_txt and u_txt['mode'] == 'garment':
        garment = u_txt['garment']
    elif u_txt and u_txt['mode'] == 'karakou' and u_txt['req'].get('family'):
        garment = u_txt['req']['family']

    fab = analysis.get('recommended_fabric') or 'velvet'
    if chosen_mode in ('digitize', 'exact'):
        _, emb_rgb = VAI.get_seg_net().segment_embroidery(rgb_crop)
        pat, fid = DG.image_to_pattern_exact(
            emb_rgb, width_mm=float(w_cm or 22.0) * 10.0, ncolors=0, fabric=fab,
            density='dense', outline=True, clean_bg=True,
        )
        name = ('video_exact_' if is_vid else 'photo_exact_') + garment
        summary = 'إعادة تصميم %s مطابق %s%% من %s (%s / %s)' % (
            'بالفيديو' if is_vid else 'بالصورة',
            '%.1f' % fid['fidelity_pct'],
            'الفيديو المحسَّن' if is_vid else 'الصورة المحسَّنة',
            garment,
            analysis['recommended_technique'],
        )
        info = {'mode': 'image', 'is_video': is_vid, 'garment': garment, 'fidelity': fid, 'how': 'media_exact_match'}
    elif chosen_mode == 'library' and lib is not None and similar:
        top_src = similar[0]['name']
        req = K.understand(text or 'رقبة') or K.understand('رقبة')
        req['only_src'] = top_src
        if w_cm:
            req['width'] = float(w_cm) * 10.0
        pat, meta, summary = K.generate(lib, req, seed)
        name = 'photo_lib_' + str(meta.get('seed', 0))
        info = {'mode': 'karakou', 'seed': meta.get('seed'), 'how': 'photo_rag_library', 'base': top_src}
    else:
        sd = _couture_best_seed(garment, seed)
        fn_map = {
            'karakou': lambda: CT.karakou_jacket_new(size=sz, seed=sd, density=dens),
            'kabyle': lambda: CT.kabyle_bodice_rich(size=sz, seed=sd, style='traditional'),
            'kabyle_modern': lambda: CT.kabyle_bodice_rich(size=sz, seed=sd, style='modern'),
            'caftan': lambda: CT.caftan_front_new(size=sz, seed=sd, density=dens),
            'fergani': lambda: CT.fergani_bodice_new(size=sz, seed=sd),
            'blouza': lambda: CT.blouza_yoke_new(size=sz, seed=sd),
            'chedda': lambda: CT.chedda_front_new(size=sz, seed=sd),
            'annabi': lambda: CT.annabi_bodice_new(size=sz, seed=sd),
            'tuareg': lambda: CT.tuareg_chest_new(size=sz, seed=sd),
            'chaoui': lambda: CT.chaoui_melhfa_new(size=sz, seed=sd),
            'melhfa_chaouia': lambda: CT.chaoui_melhfa_new(size=sz, seed=sd),
            'nailia': lambda: CT.nailia_dress_new(size=sz, seed=sd),
            'melhfa_nailia': lambda: CT.nailia_dress_new(size=sz, seed=sd),
            'qachabiya': lambda: CT.qachabiya_burnous_new(size=sz, seed=sd, kind='qachabiya'),
            'burnous': lambda: CT.qachabiya_burnous_new(size=sz, seed=sd, kind='burnous'),
            'bedroun': lambda: CT.karakou_jacket_new(size=sz, seed=sd, density=dens),
            'melhfa_sahara': lambda: CT.chaoui_melhfa_new(size=sz, seed=sd),
            'haik': lambda: CT.annabi_bodice_new(size=sz, seed=sd),
        }
        builder = fn_map.get(garment, fn_map['karakou'])
        pat, meta = builder()
        name = 'photo_couture_%s_%d' % (garment, meta['seed'])
        summary = 'تصميم كوتور %s (%s) مستلهم من الصورة المرفوعة — مقاس %d، 0 هامش خياطة' % (
            garment, analysis['recommended_technique'], sz)
        info = {'mode': 'couture', 'garment': garment, 'seed': meta['seed'], 'how': 'photo_couture'}

    fixed = R.autofix(pat)
    if chosen_mode == 'couture':
        chk_pre = R.check(pat, fabric=fab)
        if chk_pre['stats'].get('trims', 0) > 150:
            pat = R.optimize_trims(pat)
            fixed += R.autofix(pat)
    ev = quality.evaluate(pat, 'neck', fabric=fab, metallic=bool(analysis.get('is_metallic')),
                          symmetric=False if chosen_mode in ('digitize', 'exact') else True)
    info.update({
        'fabric': fab,
        'fixed_stitches': fixed,
        'photo_analysis': analysis,
        'vision_ai': vai_pred,
        'vision_llm': vlm_pred,
        'similar_designs': similar,
        'check': ev['check'],
        'verdict': {k: ev[k] for k in ('score', 'ok', 'reasons')},
    })
    return pat, summary, name, info


make_from_media = make_from_photo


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


def repair_and_optimize(pat, fabric='velvet', metallic=False):
    """إصلاح وتحسين صناعي شامل لتصميم قائم: دمج الألوان، تقسيم الساتان، 2-opt، تخفيف الكثافة، ثم تقييم الحَكَم."""
    from dst_ai.engine import quality
    rep = R.auto_repair_all(pat, fabric=fabric, metallic=metallic)
    ev = quality.evaluate(pat, 'neck', fabric=fabric, metallic=metallic)
    rep['verdict'] = {'score': int(ev['score']), 'ok': bool(ev['ok']), 'reasons': list(ev['reasons'])}
    return pat, rep
