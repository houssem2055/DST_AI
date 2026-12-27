# -*- coding: utf-8 -*-
"""
"العقل" المحلي: يفهم الوصف (عربي / إنجليزي) ويحوّله لتصميم، ثم لغرز.
- فهم بالقواعد مدمج (بدون إنترنت وبدون تحميل أي شيء).
- اختيارياً: إن كان Ollama مثبتاً على الجهاز يُستعمل كنموذج ذكاء محلي (يبقى بدون إنترنت).
"""
import json
import math
import re
import sys
import urllib.request

from dst_ai.engine import embroidery_engine as eng

# ============================================================================
# 1) القواميس
# ============================================================================
_DIAC = re.compile('[ً-ْـٰ]')
_TR = str.maketrans({'أ': 'ا', 'إ': 'ا', 'آ': 'ا', 'ة': 'ه', 'ى': 'ي', 'ؤ': 'و', 'ئ': 'ي', 'ء': None,
                     '٠': '0', '١': '1', '٢': '2', '٣': '3', '٤': '4', '٥': '5', '٦': '6', '٧': '7', '٨': '8', '٩': '9',
                     '۰': '0', '۱': '1', '۲': '2', '۳': '3', '۴': '4', '۵': '5', '۶': '6', '۷': '7', '۸': '8', '۹': '9',
                     '٫': '.'})


def norm(s):
    return _DIAC.sub('', s).translate(_TR).lower()


def _d(mapping):
    out = {}
    for key, words in mapping.items():
        for w in words:
            out[norm(w)] = key
    return out


SHAPES = _d({
    'circle': ['دائرة', 'دايرة', 'دوائر', 'دواير', 'circle', 'circles', 'round'],
    'oval': ['بيضاوي', 'بيضاوية', 'اهليلج', 'oval', 'ovals', 'ellipse'],
    'square': ['مربع', 'مربعات', 'square', 'squares'],
    'rectangle': ['مستطيل', 'مستطيلات', 'rectangle', 'rectangles', 'rect'],
    'triangle': ['مثلث', 'مثلثات', 'triangle', 'triangles'],
    'star': ['نجمة', 'نجوم', 'نجم', 'star', 'stars'],
    'heart': ['قلب', 'قلوب', 'heart', 'hearts'],
    'hexagon': ['سداسي', 'سداسية', 'مسدس', 'hexagon'],
    'pentagon': ['خماسي', 'خماسية', 'مخمس', 'pentagon'],
    'octagon': ['ثماني', 'ثمانية الاضلاع', 'مثمن', 'octagon'],
    'diamond': ['معين', 'ماسة', 'الماسة', 'diamond', 'diamonds', 'rhombus'],
    'flower': ['وردة', 'زهرة', 'ورود', 'زهور', 'flower', 'flowers', 'rose', 'roses'],
    'crescent': ['هلال', 'قمر', 'crescent', 'moon'],
    'cross': ['صليب', 'زائد', 'plus', 'cross'],
    'arrow': ['سهم', 'اسهم', 'arrow', 'arrows'],
    'drop': ['قطرة', 'drop', 'droplet', 'teardrop'],
    'ring': ['حلقة', 'خاتم', 'ring', 'donut'],
    'crown': ['تاج', 'تيجان', 'crown', 'crowns', 'couronne'],
    'butterfly': ['فراشة', 'فراشات', 'butterfly', 'butterflies', 'papillon'],
})
SHAPE_AR = {'circle': 'دائرة', 'oval': 'بيضاوي', 'square': 'مربع', 'rectangle': 'مستطيل', 'triangle': 'مثلث',
            'star': 'نجمة', 'heart': 'قلب', 'hexagon': 'سداسي', 'pentagon': 'خماسي', 'octagon': 'ثماني',
            'diamond': 'معين', 'flower': 'وردة', 'crescent': 'هلال', 'cross': 'صليب', 'arrow': 'سهم',
            'drop': 'قطرة', 'ring': 'حلقة', 'crown': 'تاج', 'butterfly': 'فراشة'}

COLORS = {  # key: (hex, arabic name, words)
    'red': ('#d62828', 'أحمر', ['احمر', 'حمراء', 'red']),
    'blue': ('#1d4ed8', 'أزرق', ['ازرق', 'زرقاء', 'blue']),
    'green': ('#15803d', 'أخضر', ['اخضر', 'خضراء', 'green']),
    'yellow': ('#facc15', 'أصفر', ['اصفر', 'صفراء', 'yellow']),
    'black': ('#111111', 'أسود', ['اسود', 'سوداء', 'black']),
    'white': ('#fafafa', 'أبيض', ['ابيض', 'بيضاء', 'white']),
    'orange': ('#f97316', 'برتقالي', ['برتقالي', 'برتقالية', 'orange']),
    'purple': ('#7e22ce', 'بنفسجي', ['بنفسجي', 'بنفسجية', 'موف', 'ارجواني', 'purple', 'violet']),
    'pink': ('#ec4899', 'وردي', ['وردي', 'وردية', 'زهري', 'زهرية', 'pink']),
    'gold': ('#c9a227', 'ذهبي', ['ذهبي', 'ذهبية', 'gold', 'golden']),
    'silver': ('#a8a9ad', 'فضي', ['فضي', 'فضية', 'silver']),
    'brown': ('#7c4a1e', 'بني', ['بني', 'بنية', 'brown']),
    'gray': ('#6b7280', 'رمادي', ['رمادي', 'رمادية', 'gray', 'grey']),
    'sky': ('#38bdf8', 'سماوي', ['سماوي', 'سماوية', 'sky', 'cyan']),
    'navy': ('#1e3a8a', 'كحلي', ['كحلي', 'كحلية', 'navy']),
    'turquoise': ('#14b8a6', 'فيروزي', ['فيروزي', 'تركواز', 'turquoise', 'teal']),
    'beige': ('#e7d3a8', 'بيج', ['بيج', 'beige']),
}
COLOR_WORDS = {norm(w): k for k, (_, _, ws) in COLORS.items() for w in ws}

FILL_WORDS = {norm(w) for w in ['مملوء', 'مملوءة', 'ممتلئ', 'ممتلئة', 'معبأ', 'معبأة', 'معبا', 'تعبئة', 'ملان', 'مليان',
                                'كامل', 'fill', 'filled', 'solid']}
HOLLOW_WORDS = {norm(w) for w in ['فارغ', 'فارغة', 'مفرغ', 'مفرغة', 'مجوف', 'hollow', 'empty']}
OUTLINE_WORDS = {norm(w) for w in ['حدود', 'اطار', 'إطار', 'حواف', 'محيط', 'خط', 'outline', 'outlined', 'border', 'frame', 'edge', 'stroke']}
THIN_WORDS = {norm(w) for w in ['رفيع', 'رفيعة', 'رقيق', 'thin', 'fine']}
THICK_WORDS = {norm(w) for w in ['عريض', 'عريضة', 'سميك', 'سميكة', 'thick', 'bold', 'wide']}

UNITS = {norm(w): f for f, ws in ((10.0, ['سم', 'سنتيمتر', 'سانتي', 'سنتي', 'cm', 'centimeter', 'centimeters']),
                                   (1.0, ['مم', 'ملم', 'مليمتر', 'mm', 'millimeter']),
                                   (25.4, ['انش', 'بوصة', 'inch', 'inches', 'in'])) for w in ws}
SIZE_WORDS = {norm(w): v for v, ws in ((50, ['صغير', 'صغيرة', 'small', 'tiny']),
                                        (80, ['متوسط', 'متوسطة', 'medium']),
                                        (120, ['كبير', 'كبيرة', 'large', 'big'])) for w in ws}
SIZE_LEAD = {norm(w) for w in ['مقاس', 'حجم', 'قياس', 'عرض', 'طول', 'size', 'width']}
POINT_WORDS = {norm(w) for w in ['رؤوس', 'رووس', 'روس', 'راس', 'اطراف', 'زوايا', 'اذرع', 'points', 'point', 'pointed', 'tips']}
NUM_WORDS = {norm(w): v for v, ws in ((1, ['واحد', 'واحدة', 'one', 'a']), (2, ['اثنين', 'اثنان', 'اثنتين', 'two']),
                                       (3, ['ثلاث', 'ثلاثة', 'three']), (4, ['اربع', 'أربعة', 'four']),
                                       (5, ['خمس', 'خمسة', 'five']), (6, ['ست', 'ستة', 'six']),
                                       (7, ['سبع', 'سبعة', 'seven']), (8, ['ثمان', 'ثمانية', 'eight']),
                                       (9, ['تسع', 'تسعة', 'nine']), (10, ['عشر', 'عشرة', 'ten'])) for w in ws}
TEXT_WORDS = {norm(w) for w in ['كلمة', 'نص', 'اسم', 'عبارة', 'جملة', 'اكتب', 'مكتوب', 'مكتوبة', 'كتابة', 'حروف',
                                'text', 'word', 'name', 'write', 'written', 'label', 'saying', 'says']}
IN_PREP = {norm(w) for w in ['داخل', 'بداخل', 'في', 'وسط', 'بوسط', 'ضمن', 'inside', 'in', 'within', 'into', 'center']}
IN_PRON = {norm(w) for w in ['بداخلها', 'بداخله', 'داخلها', 'داخله', 'فيها', 'فيه', 'وسطها', 'وسطه', 'بوسطها', 'بوسطه',
                             'يحتوي', 'تحتوي', 'containing', 'contains', 'around']}
BESIDE = {norm(w) for w in ['بجانب', 'جانب', 'جنب', 'بجنب', 'بجوار', 'جوار', 'next', 'beside', 'side', 'row']}
ABOVE = {norm(w) for w in ['فوق', 'فوقه', 'فوقها', 'اعلي', 'above', 'over', 'top']}
BELOW = {norm(w) for w in ['تحت', 'تحته', 'تحتها', 'اسفل', 'below', 'under', 'beneath', 'bottom']}
STOP = {norm(w) for w in ['و', 'مع', 'لون', 'باللون', 'بلون', 'اللون', 'with', 'and', 'color', 'colour', 'the', 'of', 'a', 'an',
                          'بخط', 'على', 'شكل', 'تصميم', 'صمم', 'design', 'make', 'draw', 'ارسم', 'اريد', 'بدي', 'عايز']}



POST_COLOR = set()   # ألوان تأتي بعد الاسم (فرنسي/إسباني/إيطالي)


def _merge_lexicon():
    """إضافة اللغات واللهجات من lexicon.py"""
    from dst_ai.ai import lexicon as LX
    for k, ws in LX.SHAPES.items():
        for w in ws:
            SHAPES.setdefault(norm(w), k)
    for table in (LX.COLORS, LX.COLORS_EXTRA):
        for k, ws in table.items():
            for w in ws:
                COLOR_WORDS.setdefault(norm(w), k)
    POST_COLOR.update(norm(w) for w in LX.POST_NOUN_COLORS)
    for target, src in ((FILL_WORDS, LX.FILL), (HOLLOW_WORDS, LX.HOLLOW), (OUTLINE_WORDS, LX.OUTLINE),
                        (TEXT_WORDS, LX.TEXT), (IN_PREP, LX.IN_PREP), (IN_PRON, LX.IN_PRON), (BESIDE, LX.BESIDE),
                        (ABOVE, LX.ABOVE), (BELOW, LX.BELOW), (POINT_WORDS, LX.POINTS)):
        target.update(norm(w) for w in src)
    for v, ws in ((50, LX.SMALL), (80, LX.MEDIUM), (120, LX.LARGE)):
        for w in ws:
            SIZE_WORDS.setdefault(norm(w), v)
    for w in LX.UNITS_CM:
        UNITS.setdefault(norm(w), 10.0)
    for v, ws in LX.NUMBERS.items():
        for w in ws:
            NUM_WORDS.setdefault(norm(w), v)


_merge_lexicon()

def _variants(t):
    """(الكلمة بعد إزالة السوابق مثل و/ب/ال، هل هي مثنى)"""
    out = [(t, False)]
    for p in ('و', 'ف'):
        if t.startswith(p) and len(t) > 3:
            out.append((t[1:], False))
    for v, _ in list(out):
        for p in ('وبال', 'بال', 'لل', 'كال', 'ال', 'ب', 'ل', 'ك'):
            if v.startswith(p) and len(v) - len(p) >= 2:
                out.append((v[len(p):], False))
    for v, _ in list(out):
        if v.endswith('تين') and len(v) > 4:
            out.append((v[:-3] + 'ه', True))
        if v.endswith('تان') and len(v) > 4:
            out.append((v[:-3] + 'ه', True))
        if v.endswith('ين') and len(v) > 3:
            out.append((v[:-2], True))
        if v.endswith('ان') and len(v) > 3:
            out.append((v[:-2], True))
    return out


def _lookup(t, table):
    for v, dual in _variants(t):
        if v in table:
            return (table[v] if isinstance(table, dict) else v), dual
    return None, False


def _is_arabic(s):
    return any('؀' <= ch <= 'ۿ' for ch in s)


# ============================================================================
# 2) فهم الوصف بالقواعد
# ============================================================================
def understand(text):
    spec = {'size_mm': None, 'layout': 'row', 'elements': [], 'text_pos': None, 'density': None}
    # استخراج النصوص بين علامات التنصيص
    quoted = []

    def _q(m):
        quoted.append(m.group(1) or m.group(2) or m.group(3) or m.group(4) or m.group(5))
        return ' __TXT%d__ ' % (len(quoted) - 1)
    t2 = re.sub(r'"([^"]+)"|“([^”]+)”|«([^»]+)»|\'([^\']+)\'|‘([^’]+)’', _q, text)

    raw = re.findall(r'__TXT\d+__|[a-zA-Z]*[a-zA-Z][0-9][a-zA-Z0-9]*|[0-9]+[a-zA-Z][a-zA-Z0-9]*|\d+(?:[.,٫]\d+)?|[^\W\d_]+', t2)
    toks = [norm(r) for r in raw]
    n = len(toks)
    els = spec['elements']
    pending_color = None
    expect_outline = None   # العنصر الذي ننتظر لون إطاره
    inside = None           # 'A_in_B' أو 'B_in_A'
    column = None
    used = [False] * n

    def last_el():
        return els[-1] if els else None

    def next_is_element(i, k=3):
        for j in range(i + 1, min(n, i + 1 + k)):
            if toks[j].startswith('__txt') or _lookup(toks[j], SHAPES)[0] or toks[j] in TEXT_WORDS:
                return True
            if j + 1 < n and (toks[j] + ' ' + toks[j + 1]) in SHAPES:
                return True
        return False

    def new_el(e):
        nonlocal pending_color
        if pending_color:
            e['color'] = pending_color
            e['_explicit_color'] = True
            pending_color = None
        els.append(e)
        return e

    i = 0
    while i < n:
        t, r = toks[i], raw[i]
        # نص مقتبس
        if t.startswith('__txt'):
            idx = int(re.findall(r'\d+', t)[0])
            new_el({'type': 'text', 'text': quoted[idx].strip()})
            i += 1
            continue
        # رقم
        if re.match(r'^\d+(?:[.,٫]\d+)?$', t) or t in NUM_WORDS:
            val = float(t.replace(',', '.').replace('٫', '.')) if re.match(r'^\d+(?:[.,٫]\d+)?$', t) else NUM_WORDS[t]
            nxt = toks[i + 1] if i + 1 < n else ''
            unit, _ = _lookup(nxt, UNITS)
            if unit:
                spec['size_mm'] = val * unit
                spec['_explicit_size'] = True
                i += 2
                continue
            if nxt in POINT_WORDS or _lookup(nxt, {w: 1 for w in POINT_WORDS})[0]:
                stars = [e for e in els if e.get('shape') == 'star']
                if stars:
                    stars[-1]['points'] = int(val)
                else:
                    spec['_points'] = int(val)
                i += 2
                continue
            shp, _ = _lookup(nxt, SHAPES)
            nxt2 = toks[i + 2] if i + 2 < n else ''
            if shp or (_lookup(nxt, COLOR_WORDS)[0] and _lookup(nxt2, SHAPES)[0]):
                spec['_count'] = int(val)
                i += 1
                continue
            if i > 0 and toks[i - 1] in SIZE_LEAD:
                spec['size_mm'] = val * 10 if val <= 40 else val
                spec['_explicit_size'] = True
            i += 1
            continue
        # شكل (الكلمة rose بعد شكل بلا لون تعني اللون الوردي وليست وردة ثانية)
        bi_s = (t + ' ' + toks[i + 1]) if i + 1 < n else ''
        if bi_s in SHAPES:
            shp, dual, step_s = SHAPES[bi_s], False, 2
        else:
            shp, dual = _lookup(t, SHAPES)
            step_s = 1
        if shp == 'flower' and t == 'rose' and last_el() is not None and 'color' not in last_el():
            shp = None
        if shp:
            le = last_el()
            # "نجمة سداسية" = نجمة بستة رؤوس
            if step_s == 1 and shp in ('hexagon', 'pentagon', 'octagon') and le and le.get('shape') == 'star' and le.get('_tok') == i - 1:
                le['points'] = {'hexagon': 6, 'pentagon': 5, 'octagon': 8}[shp]
                i += 1
                continue
            e = new_el({'type': 'shape', 'shape': shp, '_tok': i,
                        'count': 2 if dual else spec.pop('_count', 1)})
            if shp == 'star' and '_points' in spec:
                e['points'] = spec.pop('_points')
            i += step_s
            continue
        # لون (يدعم الألوان المركّبة من كلمتين مثل bleu marine / بلو مارين / azul marino / blu navy)
        bi = (t + ' ' + toks[i + 1]) if i + 1 < n else ''
        if bi in COLOR_WORDS:
            col, step, tok_c = COLOR_WORDS[bi], 2, bi
        else:
            col, _ = _lookup(t, COLOR_WORDS)
            step, tok_c = 1, t
        if col:
            le = last_el()
            if expect_outline is not None:
                expect_outline['outline_color'] = col
                expect_outline = None
            elif le is not None and le.get('type') == 'text' and 'color' not in le and not next_is_element(i):
                le['color'] = col
                le['_explicit_color'] = True
            elif (_is_arabic(r) or tok_c in POST_COLOR) and le is not None and 'color' not in le:
                le['color'] = col
                le['_explicit_color'] = True
            elif _is_arabic(r) and le is None:
                pending_color = col
            else:
                pending_color = col
            i += step
            continue
        tv, _ = _lookup(t, {w: w for w in FILL_WORDS})
        if tv:
            if last_el():
                last_el()['fill'] = True
            i += 1
            continue
        tv, _ = _lookup(t, {w: w for w in HOLLOW_WORDS})
        if tv:
            if last_el():
                last_el()['fill'] = False
                last_el()['outline'] = True
            i += 1
            continue
        tv, _ = _lookup(t, {w: w for w in OUTLINE_WORDS})
        if tv:
            le = last_el()
            if le:
                le['outline'] = True
                if 'fill' not in le and 'color' not in le:
                    le['fill'] = False
                expect_outline = le if le.get('fill', True) else None
                if le.get('fill') is False:
                    # "قلب بحدود حمراء" -> اللون للحد نفسه
                    expect_outline = None
                    le['_outline_takes_color'] = True
            i += 1
            continue
        if t in THIN_WORDS or _lookup(t, {w: w for w in THIN_WORDS})[0]:
            if last_el():
                last_el()['outline_style'] = 'run'
            i += 1
            continue
        if t in THICK_WORDS or _lookup(t, {w: w for w in THICK_WORDS})[0]:
            if last_el():
                last_el()['outline_style'] = 'thick'
            i += 1
            continue
        # علاقات
        if t in IN_PRON:
            inside = inside or 'B_in_A'
            i += 1
            continue
        if t in IN_PREP:
            if next_is_element(i):
                inside = inside or ('A_in_B' if els else 'B_in_A')
            elif els and t not in ('في', 'in'):
                inside = inside or 'B_in_A'
            i += 1
            continue
        if t in BESIDE:
            i += 1
            continue
        if t in ABOVE or t in BELOW:
            above = t in ABOVE
            le = last_el()
            nxt_text = any(toks[j].startswith('__txt') or toks[j] in TEXT_WORDS for j in range(i + 1, min(n, i + 4)))
            if (le and le['type'] == 'text') or nxt_text:
                # "النص فوق القلب" أو "فوقه كلمة..."
                if le and le['type'] == 'text':
                    spec['text_pos'] = 'above' if above else 'below'
                else:
                    spec['text_pos'] = 'below' if above else 'above'
                    if t in (norm('فوقه'), norm('فوقها'), norm('تحته'), norm('تحتها')):
                        spec['text_pos'] = 'above' if above else 'below'
            else:
                column = 'keep' if above else 'reverse'
            i += 1
            continue
        if t in SIZE_WORDS:
            spec['size_mm'] = spec['size_mm'] or SIZE_WORDS[t]
            i += 1
            continue
        if t in TEXT_WORDS:
            # كلمة بدون تنصيص: خذ الكلمات التالية غير المعروفة
            if i + 1 < n and toks[i + 1].startswith('__txt'):
                i += 1
                continue
            words = []
            j = i + 1
            while j < n and toks[j] in TEXT_WORDS:
                j += 1
            if j < n and toks[j].startswith('__txt'):
                i = j
                continue
            while j < n and _is_free_word(toks[j]):
                words.append(raw[j])
                j += 1
            if words:
                new_el({'type': 'text', 'text': ' '.join(words)})
                i = j
                continue
            i += 1
            continue
        i += 1

    # ---- ما بعد التحليل ----
    if pending_color and els:
        for e in reversed(els):
            if 'color' not in e:
                e['color'] = pending_color
                e['_explicit_color'] = True
                break
    for e in els:
        if e.pop('_outline_takes_color', False) and 'color' in e:
            e['outline_color'] = e.pop('color')
        e.pop('_tok', None)

    shapes = [e for e in els if e['type'] == 'shape']
    texts = [e for e in els if e['type'] == 'text']
    if inside and (len(shapes) >= 2 or (shapes and texts)):
        spec['layout'] = 'nested'
        if inside == 'A_in_B' and len(shapes) >= 2:
            # "نجمة داخل دائرة": الخارجي هو الأخير
            order = list(reversed(shapes))
            spec['elements'] = order + texts
    elif column:
        spec['layout'] = 'column'
        if column == 'reverse':
            spec['elements'] = list(reversed(shapes)) + texts
    elif shapes and texts and (spec.get('text_pos') in ('below', 'above') or any(w in toks for w in BELOW | ABOVE | TEXT_WORDS)):
        spec['layout'] = 'column'
    return finalize(spec)


def _is_free_word(t):
    if t.startswith('__txt') or t in STOP or t in IN_PREP or t in IN_PRON or t in ABOVE or t in BELOW or t in BESIDE:
        return False
    for table in (SHAPES, COLOR_WORDS, UNITS):
        if _lookup(t, table)[0]:
            return False
    if re.match(r'^\d', t) or t in SIZE_WORDS:
        return False
    return True


DEFAULT_COLORS = ['red', 'blue', 'green', 'gold', 'purple', 'black']


def finalize(spec):
    """إكمال القيم الناقصة وجعل التصميم منطقياً."""
    els = spec.get('elements') or []
    ci = 0
    prev_color = None
    for e in els:
        e.setdefault('type', 'shape')
        if e['type'] == 'shape':
            e.setdefault('fill', True)
            e.setdefault('outline', False)
            e.setdefault('count', 1)
            e['count'] = max(1, min(int(e['count'] or 1), 12))
            if e.get('shape') == 'star':
                e['points'] = max(3, min(int(e.get('points') or 5), 16))
        if e.get('color') not in COLORS:
            if e['type'] == 'text':
                e['color'] = 'black'
            else:
                while DEFAULT_COLORS[ci % len(DEFAULT_COLORS)] == prev_color:
                    ci += 1
                e['color'] = DEFAULT_COLORS[ci % len(DEFAULT_COLORS)]
                ci += 1
        if e.get('outline_color') not in COLORS:
            e.pop('outline_color', None)
        prev_color = e['color']
    # في التصميم المتداخل: لا تجعل الداخلي بنفس لون الخارجي المملوء إلا إذا طلب المستخدم اللون صراحةً
    if spec.get('layout') == 'nested':
        shapes = [e for e in els if e['type'] == 'shape']
        texts = [e for e in els if e['type'] == 'text']
        inners = shapes[1:] + ([] if spec.get('text_pos') in ('below', 'above') else texts[:1])
        for outer, inner in zip(shapes, inners):
            if outer.get('fill', True) and inner['color'] == outer['color'] and not inner.get('_explicit_color'):
                inner['color'] = 'white' if outer['color'] in ('black', 'navy', 'blue', 'red', 'purple', 'green', 'brown') else 'black'
    for e in els:
        e.pop('_explicit_color', None)
    if not spec.get('size_mm'):
        spec['size_mm'] = 80.0
    spec['size_mm'] = float(max(10, min(spec['size_mm'], 400)))
    spec.setdefault('layout', 'row')
    return spec


def describe(spec):
    lines = []
    for e in spec['elements']:
        c = COLORS[e['color']][1]
        if e['type'] == 'text':
            lines.append('• نص «%s» باللون %s' % (e['text'], c))
            continue
        name = SHAPE_AR.get(e['shape'], e['shape'])
        if e['shape'] == 'star':
            name += ' (%d رؤوس)' % e['points']
        if e.get('count', 1) > 1:
            name = '%d × %s' % (e['count'], name)
        style = 'مملوء' if e.get('fill', True) else 'إطار فقط'
        if e.get('outline') and e.get('fill', True):
            style += ' + إطار'
        if e.get('outline_color'):
            style += ' ' + COLORS[e['outline_color']][1]
        lines.append('• %s، %s، %s' % (name, c, style))
    lay = {'row': 'بجانب بعض', 'nested': 'متداخل (داخل بعض)', 'column': 'فوق بعض'}[spec['layout']]
    lines.append('الترتيب: %s — المقاس: %.1f سم' % (lay, spec['size_mm'] / 10))
    return '\n'.join(lines)


# ============================================================================
# 3) نموذج ذكاء محلي اختياري (Ollama) — يعمل بدون إنترنت بعد تثبيته
# ============================================================================
LLM_PROMPT = """You convert an embroidery request (Arabic or English) into JSON only.
Schema: {"size_mm": number, "layout": "row"|"nested"|"column", "text_pos": "below"|"above"|null,
"elements": [ {"type":"shape","shape": one of %s, "color": one of %s, "fill": bool, "outline": bool,
"outline_color": color or null, "points": int (stars only), "count": int}
| {"type":"text","text": string (keep original language), "color": color} ]}
For "nested", list the OUTER shape first. Reply with JSON only.
Request: """


def ollama_available(timeout=0.5):
    try:
        urllib.request.urlopen('http://127.0.0.1:11434/api/tags', timeout=timeout).read()
        return True
    except Exception:
        return False


def understand_with_llm(text, model='qwen2.5:3b'):
    prompt = LLM_PROMPT % (sorted(set(SHAPES.values())), sorted(COLORS)) + text
    body = json.dumps({'model': model, 'prompt': prompt, 'format': 'json', 'stream': False,
                       'options': {'temperature': 0}}).encode()
    req = urllib.request.Request('http://127.0.0.1:11434/api/generate', body, {'Content-Type': 'application/json'})
    resp = json.loads(urllib.request.urlopen(req, timeout=120).read())
    spec = json.loads(resp['response'])
    clean = {'size_mm': spec.get('size_mm'), 'layout': spec.get('layout') if spec.get('layout') in ('row', 'nested', 'column') else 'row',
             'text_pos': spec.get('text_pos'), 'elements': []}
    for e in spec.get('elements', []):
        if e.get('type') == 'text' and e.get('text'):
            clean['elements'].append({'type': 'text', 'text': str(e['text']), 'color': e.get('color')})
        elif e.get('shape') in SHAPE_AR:
            clean['elements'].append({k: e.get(k) for k in ('shape', 'color', 'fill', 'outline', 'outline_color', 'points', 'count')
                                      if e.get(k) is not None} | {'type': 'shape'})
    if not clean['elements']:
        raise ValueError('empty')
    return finalize(clean)


# ============================================================================
# 4) الأشكال (مضلعات، حجم وحدة)
# ============================================================================
def _circle(n=120, rx=1.0, ry=1.0):
    return [(rx * math.cos(2 * math.pi * k / n), ry * math.sin(2 * math.pi * k / n)) for k in range(n)]


def _regular(k, start=90):
    return [(math.cos(math.radians(start + 360 * i / k)), math.sin(math.radians(start + 360 * i / k))) for i in range(k)]


def shape_rings(shape, points=5):
    if shape == 'circle':
        rings = [_circle()]
    elif shape == 'oval':
        rings = [_circle(rx=1.0, ry=0.65)]
    elif shape == 'square':
        rings = [[(-1, -1), (1, -1), (1, 1), (-1, 1)]]
    elif shape == 'rectangle':
        rings = [[(-1, -0.5), (1, -0.5), (1, 0.5), (-1, 0.5)]]
    elif shape == 'triangle':
        rings = [_regular(3)]
    elif shape == 'pentagon':
        rings = [_regular(5)]
    elif shape == 'hexagon':
        rings = [_regular(6, 0)]
    elif shape == 'octagon':
        rings = [_regular(8, 22.5)]
    elif shape == 'diamond':
        rings = [[(0, 1), (-0.65, 0), (0, -1), (0.65, 0)]]
    elif shape == 'star':
        inner = 0.40 if points <= 5 else 0.5
        pts = []
        for i in range(points * 2):
            r = 1 if i % 2 == 0 else inner
            a = math.radians(90 + 180 * i / points)
            pts.append((r * math.cos(a), r * math.sin(a)))
        rings = [pts]
    elif shape == 'heart':
        pts = []
        for k in range(160):
            t = 2 * math.pi * k / 160
            pts.append((16 * math.sin(t) ** 3, 13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t)))
        rings = [pts[::-1]]
    elif shape == 'flower':
        pts = []
        for k in range(300):
            a = 2 * math.pi * k / 300
            r = 0.5 + 0.5 * abs(math.cos(2.5 * a))
            pts.append((r * math.cos(a + math.pi / 2), r * math.sin(a + math.pi / 2)))
        rings = [pts]
    elif shape == 'crescent':
        d, r2 = 0.45, 0.85
        xi = (d * d + 1 - r2 * r2) / (2 * d)
        yi = math.sqrt(1 - xi * xi)
        a1 = math.atan2(yi, xi)
        pts = []
        for k in range(101):  # قوس الدائرة الكبيرة (الجهة اليسرى)
            a = a1 + (2 * math.pi - 2 * a1) * k / 100
            pts.append((math.cos(a), math.sin(a)))
        b1 = math.atan2(-yi, xi - d)
        b2 = math.atan2(yi, xi - d)
        b1 = b1 % (2 * math.pi)
        for k in range(1, 100):
            a = b1 - (b1 - b2) * k / 100
            pts.append((d + r2 * math.cos(a), r2 * math.sin(a)))
        rings = [pts]
    elif shape == 'cross':
        w = 0.33
        rings = [[(-w, 1), (w, 1), (w, w), (1, w), (1, -w), (w, -w), (w, -1), (-w, -1), (-w, -w), (-1, -w), (-1, w), (-w, w)]]
    elif shape == 'arrow':
        rings = [[(-1, -0.22), (0.25, -0.22), (0.25, -0.55), (1, 0), (0.25, 0.55), (0.25, 0.22), (-1, 0.22)]]
    elif shape == 'drop':
        pts = []
        for k in range(120):
            t = 2 * math.pi * k / 120
            pts.append((0.7 * math.sin(t) * math.sin(t / 2) ** 1.0, -math.cos(t)))
        rings = [pts]
    elif shape == 'ring':
        rings = [_circle(), _circle(rx=0.55, ry=0.55)[::-1]]
    elif shape == 'crown':
        rings = [[(-0.85, -0.55), (-1.0, 0.45), (-0.45, -0.05), (0.0, 0.65),
                  (0.45, -0.05), (1.0, 0.45), (0.85, -0.55)]]
    elif shape == 'butterfly':
        pts = []
        for k in range(180):
            t = 2 * math.pi * k / 180
            pts.append((math.sin(t) * (1.1 - 0.35 * math.cos(2 * t)),
                        0.85 * math.cos(t) - 0.35 * math.cos(3 * t)))
        rings = [pts]
    else:
        rings = [_circle()]
    return normalize(rings)


def normalize(rings, target=1.0):
    x0, y0, x1, y1 = eng.rings_bbox(rings)
    s = target / max(x1 - x0, y1 - y0, 1e-9)
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    return [[((x - cx) * s, (y - cy) * s) for x, y in r] for r in rings]


def transform(rings, scale, dx, dy):
    return [[(x * scale + dx, y * scale + dy) for x, y in r] for r in rings]


# ============================================================================
# 5) النص: يُؤخذ شكل الحروف من خطوط ويندوز (يدعم العربية)
# ============================================================================
def text_rings(text, font='Arial', bold=True):
    if sys.platform != 'win32':
        raise RuntimeError('النص يحتاج ويندوز')
    import ctypes
    from ctypes import wintypes, c_void_p, c_int
    g = ctypes.windll.gdi32
    g.CreateCompatibleDC.argtypes = [c_void_p]; g.CreateCompatibleDC.restype = c_void_p
    g.CreateFontW.argtypes = [c_int] * 5 + [wintypes.DWORD] * 8 + [ctypes.c_wchar_p]; g.CreateFontW.restype = c_void_p
    g.SelectObject.argtypes = [c_void_p, c_void_p]; g.SelectObject.restype = c_void_p
    g.SetBkMode.argtypes = [c_void_p, c_int]
    for fn in (g.BeginPath, g.EndPath, g.FlattenPath):
        fn.argtypes = [c_void_p]
    g.TextOutW.argtypes = [c_void_p, c_int, c_int, ctypes.c_wchar_p, c_int]
    g.GetPath.argtypes = [c_void_p, c_void_p, c_void_p, c_int]; g.GetPath.restype = c_int
    g.DeleteObject.argtypes = [c_void_p]; g.DeleteDC.argtypes = [c_void_p]

    hdc = g.CreateCompatibleDC(None)
    hf = g.CreateFontW(-400, 0, 0, 0, 700 if bold else 400, 0, 0, 0, 1, 0, 0, 4, 0, font)
    old = g.SelectObject(hdc, hf)
    try:
        g.SetBkMode(hdc, 1)
        g.BeginPath(hdc)
        g.TextOutW(hdc, 0, 0, text, len(text))
        g.EndPath(hdc)
        g.FlattenPath(hdc)
        n = g.GetPath(hdc, None, None, 0)
        if n <= 0:
            raise RuntimeError('تعذر رسم النص')
        P = (wintypes.POINT * n)()
        T = (ctypes.c_ubyte * n)()
        g.GetPath(hdc, P, T, n)
    finally:
        g.SelectObject(hdc, old)
        g.DeleteObject(hf)
        g.DeleteDC(hdc)
    rings, cur = [], []
    for k in range(n):
        if (T[k] & 0xFE) == 6:  # MOVETO
            if len(cur) > 2:
                rings.append(cur)
            cur = []
        cur.append((float(P[k].x), -float(P[k].y)))
    if len(cur) > 2:
        rings.append(cur)
    if not rings:
        raise RuntimeError('النص فارغ')
    # النسبة: ارتفاع الحرف = 1
    x0, y0, x1, y1 = eng.rings_bbox(rings)
    s = 1.0 / max(y1 - y0, 1e-9)
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    return [[((x - cx) * s, (y - cy) * s) for x, y in r] for r in rings]


# ============================================================================
# 6) التخطيط: من المواصفات إلى كائنات بالمليمتر
# ============================================================================
def layout(spec, font='Arial'):
    items = []   # (rings_unit, element)
    for e in spec['elements']:
        if e['type'] == 'shape':
            r = shape_rings(e['shape'], e.get('points', 5))
            for _ in range(e.get('count', 1)):
                items.append((r, e))
    texts = [e for e in spec['elements'] if e['type'] == 'text']
    placed = []   # (rings, element)

    if spec['layout'] == 'nested' and items:
        s = 1.0
        for r, e in items:
            placed.append((transform(r, s, 0, 0), e))
            s *= 0.5 if e['shape'] in ('star', 'heart', 'triangle', 'crescent', 'flower', 'arrow', 'cross') else 0.6
    elif spec['layout'] == 'column':
        y = 0
        for r, e in items:
            x0, y0, x1, y1 = eng.rings_bbox(r)
            placed.append((transform(r, 1, 0, y - y1), e))
            y -= (y1 - y0) + 0.15
    else:
        x = 0
        for r, e in items:
            x0, y0, x1, y1 = eng.rings_bbox(r)
            placed.append((transform(r, 1, x - x0, 0), e))
            x += (x1 - x0) + 0.15

    warnings = []
    if texts:
        if placed:
            gx0, gy0, gx1, gy1 = eng.rings_bbox([p for r, _ in placed for p in r])
        tblocks = []
        for e in texts:
            try:
                tr = text_rings(e['text'], font)
            except Exception as ex:
                warnings.append('تعذر رسم النص: %s' % ex)
                continue
            tblocks.append((tr, e))
        put_inside = spec['layout'] == 'nested' and placed and spec.get('text_pos') is None
        if put_inside:
            inner = placed[-1][0]
            ix0, iy0, ix1, iy1 = eng.rings_bbox(inner)
            bw, bh = (ix1 - ix0) * 0.6, (iy1 - iy0) * 0.32
            cy = (iy0 + iy1) / 2 + (len(tblocks) - 1) * bh * 0.6
            for tr, e in tblocks:
                x0, y0, x1, y1 = eng.rings_bbox(tr)
                s = min(bw / (x1 - x0), bh / (y1 - y0))
                placed.append((transform(tr, s, (ix0 + ix1) / 2, cy), e))
                cy -= bh * 1.25
        elif placed:
            gw, gh = gx1 - gx0, gy1 - gy0
            above = spec.get('text_pos') == 'above'
            y = gy1 + 0.12 * gh if above else gy0 - 0.12 * gh
            for tr, e in tblocks:
                x0, y0, x1, y1 = eng.rings_bbox(tr)
                h = 0.26 * gh
                s = min(h / (y1 - y0), gw * 1.1 / (x1 - x0))
                th = (y1 - y0) * s
                cy = y + th / 2 if above else y - th / 2
                placed.append((transform(tr, s, (gx0 + gx1) / 2, cy), e))
                y = y + th + 0.08 * gh if above else y - th - 0.08 * gh
        else:
            y = 0
            for tr, e in tblocks:
                placed.append((transform(tr, 1, 0, y), e))
                y -= 1.3
    if not placed:
        return [], warnings

    # التحجيم للمقاس المطلوب
    x0, y0, x1, y1 = eng.rings_bbox([p for r, _ in placed for p in r])
    s = spec['size_mm'] / max(x1 - x0, y1 - y0)
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    objs = []
    for k, (r, e) in enumerate(placed):
        rr = [[((x - cx) * s, (y - cy) * s) for x, y in ring] for ring in r]
        objs.append((rr, e))
        if e['type'] == 'text':
            _, ty0, _, ty1 = eng.rings_bbox(rr)
            e['_height_mm'] = ty1 - ty0
    return objs, warnings


# ============================================================================
# 7) توليد الغرز
# ============================================================================
DENSITY = {'light': 0.5, 'normal': 0.4, 'dense': 0.33}


DENS_FACTOR = {'light': 1.15, 'normal': 1.0, 'dense': 0.85}


def fabric_params(fabric='woven', density='normal'):
    from dst_ai.engine import rules
    f = rules.FABRICS.get(fabric, rules.FABRICS['woven'])
    return f['spacing'] * DENS_FACTOR.get(density, 1.0), f['stitch'], f['pull'], f['underlay']


def build_pattern(spec, font='Arial', density='normal', fabric='woven'):
    objs, warnings = layout(spec, font)
    pat = eng.Pattern()
    sp, slen, pull, ul = fabric_params(fabric, density)
    size = spec['size_mm']
    for k, (rings, e) in enumerate(objs):
        col = COLORS[e['color']][0]
        is_text = e['type'] == 'text'
        fill = is_text or e.get('fill', True)
        angle = 60 if is_text else (45 if k % 2 == 0 else 135)
        style = e.get('outline_style', 'satin')
        width = min(10.0, max(1.2, min(4.0, size * 0.025)) * (1.8 if style == 'thick' else 1) + 2 * pull)  # Wilcom: ساتان ≤ 10 مم
        if fill:
            pat.set_color(col)
            eng.fill_rings(pat, rings, angle=angle, spacing=sp, stitch_len=slen, underlay=ul, pull=pull)
        if (not fill) or e.get('outline'):
            ocol = COLORS[e.get('outline_color') or ('black' if fill else e['color'])][0]
            if fill and not e.get('outline_color') and ocol == col:
                ocol = COLORS['white'][0]
            pat.set_color(ocol)
            for ring in rings:
                if style == 'run':
                    eng.run_ring(pat, ring)
                else:
                    eng.satin_ring(pat, ring, width=width)
    pat.finish()
    return pat, warnings


# ============================================================================
# 8) تحويل صورة (PNG/GIF) إلى تطريز
# ============================================================================
def image_pattern(pixels_rgb, width_mm, ncolors=3, density='normal', fabric='woven', outline=False):
    """تحويل صورة إلى تطريز — التنفيذ الكامل في digitize.py"""
    from dst_ai.design import digitize
    return digitize.image_to_pattern(pixels_rgb, width_mm, ncolors, fabric=fabric, density=density, outline=outline)
