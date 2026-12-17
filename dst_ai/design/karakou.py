# -*- coding: utf-8 -*-
"""
فهم طلبات الكاراكو: «رقبة 40 سم بورود ولفات كثيفة بالذهبي» → تصميم من مكتبتك.
"""
import os
import random
import re

from dst_ai.design import composer
from dst_ai.design import designer as dz
from dst_ai.data import library as L

PART_WORDS = {
    'neck': ['رقبة', 'رقبه', 'رقبا', 'الرقبة', 'col', 'neck', 'rakaba', 'rakba', 'ياقة'],
    'sleeve': ['كم', 'الكم', 'اكمام', 'أكمام', 'منش', 'مونش', 'manche', 'monche', 'sleeve'],
    'dfara': ['ضفيرة', 'ظفيرة', 'ضفيره', 'ظفيره', 'dfara', 'braid', 'حاشية', 'شريط', 'border'],
    'back': ['ظهر', 'الظهر', 'ضهر', 'دوس', 'dos', 'dhare', 'back'],
    'trousers': ['سروال', 'سروالة', 'srwal', 'srwale', 'trousers', 'pants'],
}
PART_LOOKUP = {dz.norm(w): k for k, ws in PART_WORDS.items() for w in ws}

KIND_WORDS = {
    'flower': ['ورود', 'ورد', 'وردة', 'زهور', 'زهرة', 'flowers', 'flower', 'roses'],
    'leaf': ['اوراق', 'أوراق', 'ورق', 'ورقة', 'leaves', 'leaf'],
    'dot': ['نقاط', 'نقطة', 'لؤلؤ', 'حبات', 'دوائر صغيرة', 'dots', 'pearls'],
    'swirl': ['لفات', 'لفّات', 'لفة', 'لولبي', 'حلزون', 'حلزوني', 'تعريجات', 'swirls', 'curls', 'scroll'],
}
KIND_LOOKUP = {dz.norm(w): k for k, ws in KIND_WORDS.items() for w in ws}
NO_WORDS = {dz.norm(w) for w in ['بدون', 'بلا', 'دون', 'without', 'no', 'sans', 'ohne', 'sin', 'senza', 'olmadan', 'zonder']}
DENSE = {dz.norm(w): v for v, ws in ((0.30, ['بسيط', 'بسيطة', 'خفيف', 'خفيفة', 'قليل', 'simple', 'light']),
                                      (0.42, ['متوسط', 'متوسطة', 'عادي', 'medium']),
                                      (0.55, ['كثيف', 'كثيفة', 'مزخرف', 'مزخرفة', 'معمر', 'معمرة', 'غني', 'غنية', 'مليان',
                                              'dense', 'rich', 'full'])) for w in ws}
GUIDE_WORDS = {dz.norm(w) for w in ['اطار', 'إطار', 'frame', 'guide', 'خط الوسط']}



def _merge_lexicon():
    from dst_ai.ai import lexicon as LX
    for k, ws in LX.PARTS.items():
        for w in ws:
            PART_LOOKUP.setdefault(dz.norm(w), k)
    for k, ws in LX.KINDS.items():
        for w in ws:
            KIND_LOOKUP.setdefault(dz.norm(w), k)
    NO_WORDS.update(dz.norm(w) for w in LX.NO)
    for v, ws in LX.DENSE.items():
        for w in ws:
            DENSE.setdefault(dz.norm(w), v)
    # نفس مفردات بيانات تدريب «عقل الفهم» (training/make_dataset.py): الدارجة بالحروف اللاتينية وكل اللغات
    try:
        import importlib.util
        f = os.path.join(__import__('dst_ai').TRAINING, 'make_dataset.py')
        spec = importlib.util.spec_from_file_location('_dst_vocab', f)
        V = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(V)
    except Exception:
        return
    for k, langs in V.PARTS.items():
        for ws in langs.values():
            for w in ws:
                if ' ' not in w:
                    PART_LOOKUP.setdefault(dz.norm(w), k)
    for k, langs in V.MOTIF.items():
        for w in langs.values():
            if ' ' not in w:
                KIND_LOOKUP.setdefault(dz.norm(w), k)
    for item in V.WITHOUT.values():
        ws = item if isinstance(item, (list, tuple, set)) else [item]
        for w in ws:
            w = str(w).strip()
            if w and ' ' not in w:
                NO_WORDS.add(dz.norm(w))
    for d, langs in V.DENS.items():
        for w in langs.values():
            if ' ' not in w:
                DENSE.setdefault(dz.norm(w), {'simple': 0.30, 'dense': 0.55}[d])


_merge_lexicon()

TECH_WORDS = {
    'fetla': ['فتلة', 'الفتلة', 'فتله', 'بفتلة', 'بفتله', 'بالفتلة', 'ftla', 'fetla', 'fatla', 'fetfla', 'cordonnet'],
    'majboud': ['مجبود', 'المجبود', 'بمجبود', 'بالمجبود', 'مجبد', 'medjboud', 'majboud', 'mejboud', 'mjboud', 'madjboud'],
    'terz': ['طرز', 'الطرز', 'بطرز', 'بالطرز', 'طرزة', 'ساتان', 'terz', 'tarz', 'satin', 'satén', 'saten', 'remplissage'],
    'geometric': ['قبائلي', 'قبائلية', 'بقبائلي', 'هندسي', 'هندسية', 'بهندسي', 'بربري', 'امازيغي', 'kbayli', 'kabyle', 'berbere', 'amazigh',
                  'géométrique', 'geometrique', 'geometrisch', 'geometric'],
}
TECH_LOOKUP = {dz.norm(w): k for k, ws in TECH_WORDS.items() for w in ws}
FAMILY_WORDS = {
    'gandoura': ['قندورة', 'القندورة', 'قندوره', 'القندوره', 'للقندورة', 'للقندوره', 'gandoura', 'qandoura'],
    'robe': ['روبة', 'الروبة', 'روبه', 'الروبه', 'فستان', 'الفستان', 'robe', 'roba', 'dress', 'abito', 'vestido', 'kleid', 'elbise'],
    'kabyle': ['قبائلية', 'القبائلية', 'قبايلية', 'قبائلي', 'القبائلي', 'قبايلي', 'kabyle'],
    'caftan': ['قفطان', 'القفطان', 'caftan', 'kaftan'],
    'chaoui': ['شاوية', 'الشاوية', 'ملحفة', 'chaoui', 'chaouia'],
}
FAMILY_LOOKUP = {dz.norm(w): k for k, ws in FAMILY_WORDS.items() for w in ws}
LOT_WORDS = {dz.norm(w) for w in ['بزاف', 'bzaf', 'كثير', 'كتير', 'beaucoup', 'lots', 'many', 'muchas', 'muchos', 'viele', 'bol', 'molti', 'molte']}
EXTRA_KIND_TYPOS = {dz.norm(k): v for k, v in [('araesques', 'swirl'), ('feuiles', 'leaf'), ('جوهر', 'dot'), ('لولي', 'dot'), ('نقوش', 'swirl'), ('twri9', 'swirl'), ('wra9', 'leaf')]}
KIND_LOOKUP.update(EXTRA_KIND_TYPOS)
# مقاس المرأة (الأوروبي/الفرنسي 34–56) ← عرض التطريز (docs/PATTERNS_AR.md، تقريبي):
# عرض الأمامين ≈ نصف محيط الصدر + 3 سم، ناقص ≈ 7 سم هوامش. محيط الصدر ≈ 84 + 2×(المقاس − 36).
SIZE_WORDS = {dz.norm(w) for w in ['مقاس', 'المقاس', 'بمقاس', 'قياس', 'القياس', 'ميزور', 'taille', 'size', 'talla',
                                   'beden', 'größe', 'grosse', 'taglia', 'tay', 'tai', 't', 'ta9', 't9', 'taille9']}


def bust_of(size):
    return 84 + 2 * (size - 36)


def width_for_size(part, size):
    """عرض القطعة بالمم لمقاس المرأة، أو None للقطع التي يتبع طولها الحافة (الضفيرة، السروال)."""
    b = bust_of(size)
    if part == 'neck':
        return (b / 2 + 3 - 7) * 10
    if part == 'back':
        return (b / 2 - 10) * 10
    if part == 'sleeve':
        return (24 + 0.5 * (size - 36)) * 10      # طرف الكم مسطحاً قبل غلق الخياطة
    return None


# «سترة كاراكو» / «كاراكو بالورود» بلا قطعة = واجهة السترة (الرقبة)، وهي القطعة الأساسية.
# يلزم ذكر الكاراكو نفسه: «veste» وحدها قد تكون طلب اسم أو شكل على سترة عادية.
JACKET_WORDS = {dz.norm(w) for w in ['كاراكو', 'الكاراكو', 'كراكو', 'الكراكو', 'كركو', 'karakou', 'karako', 'karaku', 'karakow', 'karkou', 'kaakou', 'caraco']}
CLASSIC_WORDS = {dz.norm(w) for w in ['إجرائي', 'classic']}
# تصميم جديد كلياً (generative.py): لا قالب ولا زخرفة من ملفاتك — هيكل ينمو عشوائياً وزخارف مرسومة رياضياً
NEW_WORDS = {dz.norm(w) for w in ['من الصفر', 'جديد كليا', 'جديد كلياً', 'جديد تماما', 'جديد تماماً', 'مبتكر', 'ابتكار', 'ابتكر',
                                  'ليس من التدريب', 'from scratch', 'brand new', 'scratch', 'nouveau complet', 'totalement nouveau',
                                  'generative', 'جديد 100']}


def understand(text):
    """يعيد dict للطلب، أو None إن لم يكن طلب قطعة كاراكو."""
    text = dz._DIAC.sub('', text)
    text = re.sub(r'(\d+(?:[.,]\d+)?)\s*[xX×*]\s*(\d+(?:[.,]\d+)?)', r'\1 × \2', text)
    # كلمات العربيزي بأرقام (ta9، bwra9، 3la، m3amer) كلمة واحدة وليست رقماً
    raw = re.findall(r'[a-zA-Z0-9]+(?:-[a-zA-Z0-9]+)+|[a-zA-Z]*[a-zA-Z][0-9][a-zA-Z0-9]*|[0-9]+[a-zA-Z]*[a-zA-Z][0-9][a-zA-Z0-9]*|[379](?!cm|mm|m|cm)[a-zA-Z]{2,}[a-zA-Z0-9]*|\d+(?:[.,]\d+)?|[^\W\d_]+', text)
    toks = [dz.norm(t) for t in raw]
    req = {'part': None, 'width': None, 'height': None, 'density': 0.45,
           'weights': {'flower': 3, 'leaf': 4, 'dot': 2, 'swirl': 1, 'cluster': 0.5},
           'color': None, 'accent': None, 'only_src': None, 'guides': True}
    colors = []
    accent_colors = []
    nums = []
    skip = set()
    negate = False
    lot_pending = False
    base_w = {'flower': 3, 'leaf': 4, 'dot': 2, 'swirl': 1, 'cluster': 0.5}
    ACCENT_LEAD = {dz.norm(w) for w in ['و', 'et', 'e', 'w', 've', 'والورود', 'والنوار', 'والزهور', 'النوار', 'الورود']}
    for i, t in enumerate(toks):
        if i in skip:
            continue
        if re.match(r'^\d+-', t) or re.match(r'^[a-z]+-[a-z0-9-]+$', t):
            req['only_src'] = raw[i]
            continue
        # عائلة اللباس (قندورة / روبة / فستان / قفطان...)
        if t in FAMILY_LOOKUP and not req.get('family'):
            req['family'] = FAMILY_LOOKUP[t]
            continue
        part, _ = dz._lookup(t, PART_LOOKUP)
        if part and req['part'] is None:
            req['part'] = part
            continue
        if t in NO_WORDS:
            negate = True
            lot_pending = False
            continue
        if t in LOT_WORDS:
            lot_pending = True
            continue
        if not negate and not lot_pending and t in (dz.norm('والورود'), dz.norm('والنوار'), 'flowers', 'fleurs') and i + 1 < len(toks) and dz._lookup(toks[i + 1], dz.COLOR_WORDS)[0]:
            accent_colors.append(dz._lookup(toks[i + 1], dz.COLOR_WORDS)[0])
            skip.add(i + 1)
            continue
        kind, _ = dz._lookup(t, KIND_LOOKUP)
        if not kind and len(t) > 3 and t[0] in 'bwل':
            kind, _ = dz._lookup(t[1:], KIND_LOOKUP)
        if kind:
            nxt_lot = (i + 1 < len(toks) and toks[i + 1] in (dz.norm('بزاف'), 'bzaf'))
            if negate:
                req['weights'][kind] = 0
            elif lot_pending or nxt_lot:
                req['weights'][kind] = base_w.get(kind, 1) * 3
                if nxt_lot:
                    skip.add(i + 1)
            else:
                req['weights'][kind] = base_w.get(kind, 1)
            negate = False
            lot_pending = False
            continue
        if t in GUIDE_WORDS and negate:
            req['guides'] = False
            negate = False
            continue
        if t in DENSE:
            req['density'] = DENSE[t]
            continue
        tech_hit = TECH_LOOKUP.get(t) or (TECH_LOOKUP.get(t[1:]) if len(t) > 3 and t[0] in 'بbwل' else None)
        if tech_hit:
            req['technique'] = tech_hit
            continue
        bi = (t + ' ' + toks[i + 1]) if i + 1 < len(toks) else ''
        if bi in dz.COLOR_WORDS:
            c_found, step_c = dz.COLOR_WORDS[bi], 2
        else:
            c_found, step_c = dz._lookup(t, dz.COLOR_WORDS)[0], 1
        if c_found:
            if i > 0 and toks[i - 1] in ACCENT_LEAD:
                accent_colors.append(c_found)
            else:
                colors.append(c_found)
            if step_c == 2:
                skip.add(i + 1)
            continue
        if t in SIZE_WORDS and i + 1 < len(toks) and re.match(r'^\d{2}$', toks[i + 1]) and 32 <= int(toks[i + 1]) <= 60:
            req['size'] = int(toks[i + 1])
            skip.add(i + 1)
            continue
        m = re.match(r'^t(\d{2})$', t)
        if m and 32 <= int(m.group(1)) <= 60:          # T38
            req['size'] = int(m.group(1))
            continue
        if re.match(r'^\d+(?:[.,]\d+)?$', t):
            v = float(t.replace(',', '.'))
            nxt = toks[i + 1] if i + 1 < len(toks) else ''
            unit, _ = dz._lookup(nxt, dz.UNITS)
            if unit is None and i + 2 < len(toks) and toks[i + 1] in ('×', 'x', '*'):
                nxt3 = toks[i + 3] if i + 3 < len(toks) else ''
                unit, _ = dz._lookup(nxt3, dz.UNITS)
            nums.append(v * (unit or (10.0 if v <= 150 else 1.0)))
    if req['part'] is None:
        if not any(t in JACKET_WORDS for t in toks):
            return None
        req['part'] = 'neck'
        req['jacket'] = True
        req['family'] = 'karakou'           # قوالب الكاراكو فقط (واجهة السترة كما في أمر الزي)
    if req.get('family') == 'kabyle' and not req.get('technique'):
        req['technique'] = 'geometric'
    if nums:
        req['width'] = nums[0]
        if len(nums) > 1:
            req['height'] = nums[1]
    elif req.get('size'):                     # المقاس يحدد العرض إن لم يُذكر عرض صريح بالسنتيمتر
        req['width'] = width_for_size(req['part'], req['size'])
    if colors:
        req['color'] = colors[0]
        if accent_colors:
            req['accent'] = accent_colors[0]
        elif len(colors) > 1:
            req['accent'] = colors[1]
    elif accent_colors:
        req['color'] = accent_colors[0]
        if len(accent_colors) > 1:
            req['accent'] = accent_colors[1]
    elif req.get('jacket'):
        req['color'] = 'gold'               # سترة الكاراكو بالذهبي ما لم يُذكر لون
    nt = dz.norm(text)
    if any(w in nt for w in NEW_WORDS):
        req['engine'] = 'new'
    elif any(w in nt for w in CLASSIC_WORDS):
        req['engine'] = 'classic'
    return req


def describe(req, meta):
    ws = req['weights']
    tops = [L.KIND_AR[k] for k, v in sorted(ws.items(), key=lambda kv: -kv[1]) if v > 1 and k in L.KIND_AR][:3]
    no = [L.KIND_AR[k] for k, v in ws.items() if v == 0]
    s = 'فهمت: %s مقاس %.0f × %.0f سم' % (L.PART_AR.get(req['part'], ''), meta['W'] / 10, meta['H'] / 10)
    if req.get('size'):
        s += ' — لمقاس المرأة %d (محيط صدر ≈ %d سم)' % (req['size'], bust_of(req['size']))
    if meta.get('repeat', 1) > 1:
        s += ' (%d وحدات مكررة)' % meta['repeat']
    s += '\nالزخارف: ' + ('، '.join(tops) if tops else 'متنوعة') + (' — بدون ' + '، '.join(no) if no else '')
    dens = {0.30: 'بسيط', 0.42: 'متوسط', 0.45: 'عادي', 0.55: 'كثيف'}.get(req['density'], '')
    cov = meta.get('coverage', meta.get('verdict', {}).get('coverage', 0)) or 0
    s += ' — الكثافة: %s (تغطية %d%%)' % (dens, round(cov * 100))
    if meta.get('engine') == 'remix':
        s += '\nالطريقة: قالب متعلَّم من تصميمك «%s» — أُبقي الهيكل (%d عنصر) واستُبدلت %d زخرفة بزخارف من مكتبتك' % (
            meta['base'], meta['kept'], meta['replaced'])
        if meta.get('generated'):
            s += '، منها %d زخرفة جديدة من مولّد الزخارف المدرَّب' % meta['generated']
        if meta.get('technique'):
            s += '\nالتقنية: %s — القالب والزخارف البديلة من نفس التقنية فقط' % L.TECHNIQUE_AR.get(meta['technique'], meta['technique'])
            if req.get('technique') == 'majboud':
                s += ' (مجبود: ساتان عريض بخيط معدني فوق حشوة)'
    elif meta.get('engine') == 'new':
        s += ('\nالطريقة: تصميم جديد كلياً — لا قالب ولا زخرفة من ملفاتك: أغصان نمت عشوائياً داخل شكل القطعة '
              '(%d فرعاً) وزخارف مرسومة رياضياً (ورود، أوراق، بُطات، لفّات)، ثم عُكس النصف الأيمن' % meta.get('branches', 0))
    elif meta.get('engine') == 'classic':
        s += '\nالطريقة: تركيب إجرائي على قالب عام'
    if req.get('color'):
        s += '\nاللون: ' + dz.COLORS[req['color']][1]
        if req.get('accent'):
            s += ' — الورود: ' + dz.COLORS[req['accent']][1]
    if req.get('only_src'):
        s += '\nالزخارف من ملف: ' + req['only_src']
    if req.get('jacket'):
        s += ('\nالسترة: هذه واجهة السترة (الرقبة). باقي القطع: «كم كاراكو»، «ظهر كاراكو»، «ضفيرة كاراكو»، '
              'أو كل القطع معاً بأمر الزي: garment «كاراكو»')
    return s


def technique_set(req):
    """التقنيات المسموحة للقالب: المطلوبة، وإلا كاراكو = طرز أو فتلة (لا هندسي ولا مختلط).
    المجبود يُبنى من قوالب الطرز (ساتان عريض) — يُطرَّز بخيط معدني فوق حشوة."""
    t = req.get('technique')
    if t == 'majboud':
        return ('terz',)
    if t:
        return (t,)
    return ('terz', 'fetla')


def generate(lib, req, seed=None, progress=None, attempts=4):
    """يولّد عدة محاولات، يقيّم كل واحدة بالحَكَم (quality.py) ويحتفظ بالأفضل.
    الطريقة الافتراضية: القالب المتعلَّم (remix) من تصاميمك؛ وإن لم يتوفر أساس مناسب: المؤلف الإجرائي."""
    from dst_ai.engine import quality
    from dst_ai.design import remix
    from dst_ai.engine import rules as R
    fam = req.get('family') or 'karakou'
    rule = L.garment_rule(fam, req['part'])
    if rule and not req.get('width') and not req.get('size'):
        req['width'] = rule['w_mm'][1]          # العرض المعتاد لهذه القطعة في هذا اللباس (من ملفاتك)
        if req.get('engine') == 'new' and fam != 'karakou' and req['part'] == 'neck' and not req.get('height'):
            req['height'] = rule['h_mm'][1]     # صدر القندورة أطول من رقبة الكاراكو
    # بلا لون مطلوب: ذهبي (الفتلة والمجبود والكاراكو عموماً يُطرَّز بالذهبي في ملفاتك)
    col = dz.COLORS[req['color']][0] if req.get('color') else '#c9a227'
    acc = dz.COLORS[req['accent']][0] if req.get('accent') else None
    engine = req.get('engine', 'remix')
    fixed_seed = seed is not None
    if seed is None:
        seed = random.randrange(10 ** 6)
    best = None
    tries = 1 if fixed_seed else attempts
    for k in range(tries):
        sd = seed + k * 7919
        res, how = None, 'remix'
        if engine == 'new':
            from dst_ai.design import generative
            how = 'new'
            res = generative.compose(req['part'], width=req['width'], height=req['height'], seed=sd,
                                     density=min(0.65, max(0.45, req['density'] + 0.12)), color=col, accent=acc,
                                     guides=req['guides'], weights=req['weights'])
        elif engine == 'remix':
            res = remix.remix(lib, req['part'], width=req['width'], height=req['height'], seed=sd,
                              weights=req['weights'], only_src=req['only_src'], color=col, accent=acc, guides=req['guides'],
                              density=req['density'], technique=technique_set(req), family=req.get('family') or 'karakou',
                              set_id=req.get('set'))
        if res is None:
            how = 'classic'
            res = composer.compose(lib, req['part'], width=req['width'], height=req['height'], seed=sd,
                                   density=req['density'], weights=req['weights'], only_src=req['only_src'],
                                   color=col, accent=acc, guides=req['guides'], progress=progress)
        pat, meta = res
        R.autofix(pat)
        # قالب غير متناظر أصلاً (نصف رقبة = جهة واحدة من الصدر): لا نعاقب على التناظر
        half = meta.get('symmetry') is not None and meta['symmetry'] < 0.6
        ev = quality.evaluate(pat, req['part'], fabric='velvet', symmetric=False if half else None,
                              metallic=req.get('color') in ('gold', 'silver') and meta.get('technique') != 'fetla')
        meta.update(seed=sd, engine=how, verdict=ev, attempt=k + 1)
        if best is None or ev['score'] > best[1]['verdict']['score']:
            best = (pat, meta)
        if ev['ok'] and ev['score'] >= 80:
            break
    pat, meta = best
    return pat, meta, describe(req, meta) + '\n' + quality.verdict_text(meta['verdict']) + \
        ('\n(أفضل محاولة من %d)' % meta['attempt'] if tries > 1 else '')
