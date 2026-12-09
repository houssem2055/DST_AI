# -*- coding: utf-8 -*-
"""
فهم طلبات الكاراكو: «رقبة 40 سم بورود ولفات كثيفة بالذهبي» → تصميم من مكتبتك.
"""
import random
import re

import composer
import designer as dz
import library as L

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
NO_WORDS = {dz.norm(w) for w in ['بدون', 'بلا', 'دون', 'without', 'no']}
DENSE = {dz.norm(w): v for v, ws in ((0.30, ['بسيط', 'بسيطة', 'خفيف', 'خفيفة', 'قليل', 'simple', 'light']),
                                      (0.42, ['متوسط', 'متوسطة', 'عادي', 'medium']),
                                      (0.55, ['كثيف', 'كثيفة', 'مزخرف', 'مزخرفة', 'معمر', 'معمرة', 'غني', 'غنية', 'مليان',
                                              'dense', 'rich', 'full'])) for w in ws}
GUIDE_WORDS = {dz.norm(w) for w in ['اطار', 'إطار', 'frame', 'guide', 'خط الوسط']}



def _merge_lexicon():
    import lexicon as LX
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


_merge_lexicon()

def understand(text):
    """يعيد dict للطلب، أو None إن لم يكن طلب قطعة كاراكو."""
    raw = re.findall(r'[a-zA-Z0-9]+(?:-[a-zA-Z0-9]+)+|\d+(?:[.,]\d+)?|[^\W\d_]+', text)
    toks = [dz.norm(t) for t in raw]
    req = {'part': None, 'width': None, 'height': None, 'density': 0.45,
           'weights': {'flower': 3, 'leaf': 4, 'dot': 2, 'swirl': 1, 'cluster': 0.5},
           'color': None, 'accent': None, 'only_src': None, 'guides': True}
    colors = []
    nums = []
    negate = False
    for i, t in enumerate(toks):
        if re.match(r'^\d+-', t) or re.match(r'^[a-z]+-[a-z0-9-]+$', t):
            req['only_src'] = raw[i]
            continue
        part, _ = dz._lookup(t, PART_LOOKUP)
        if part and req['part'] is None:
            req['part'] = part
            continue
        if t in NO_WORDS:
            negate = True
            continue
        kind, _ = dz._lookup(t, KIND_LOOKUP)
        if kind:
            req['weights'][kind] = 0 if negate else req['weights'][kind] * 3
            negate = False
            continue
        if t in GUIDE_WORDS and negate:
            req['guides'] = False
            negate = False
            continue
        if t in DENSE:
            req['density'] = DENSE[t]
            continue
        col, _ = dz._lookup(t, dz.COLOR_WORDS)
        if col:
            colors.append(col)
            continue
        if re.match(r'^\d', t):
            v = float(t.replace(',', '.'))
            nxt = toks[i + 1] if i + 1 < len(toks) else ''
            unit, _ = dz._lookup(nxt, dz.UNITS)
            nums.append(v * (unit or (10.0 if v <= 150 else 1.0)))
    if req['part'] is None:
        return None
    if nums:
        req['width'] = nums[0]
        if len(nums) > 1:
            req['height'] = nums[1]
    if colors:
        req['color'] = colors[0]
        if len(colors) > 1:
            req['accent'] = colors[1]
    return req


def describe(req, meta):
    ws = req['weights']
    tops = [L.KIND_AR[k] for k, v in sorted(ws.items(), key=lambda kv: -kv[1]) if v > 1 and k in L.KIND_AR][:3]
    no = [L.KIND_AR[k] for k, v in ws.items() if v == 0]
    s = 'فهمت: %s مقاس %.0f × %.0f سم' % (L.PART_AR.get(req['part'], ''), meta['W'] / 10, meta['H'] / 10)
    if meta.get('repeat', 1) > 1:
        s += ' (%d وحدات مكررة)' % meta['repeat']
    s += '\nالزخارف: ' + ('، '.join(tops) if tops else 'متنوعة') + (' — بدون ' + '، '.join(no) if no else '')
    dens = {0.30: 'بسيط', 0.42: 'متوسط', 0.45: 'عادي', 0.55: 'كثيف'}.get(req['density'], '')
    s += ' — الكثافة: %s (تغطية %d%%)' % (dens, round(meta['coverage'] * 100))
    if req.get('color'):
        s += '\nاللون: ' + dz.COLORS[req['color']][1]
        if req.get('accent'):
            s += ' — الورود: ' + dz.COLORS[req['accent']][1]
    if req.get('only_src'):
        s += '\nالزخارف من ملف: ' + req['only_src']
    return s


def generate(lib, req, seed=None, progress=None):
    if seed is None:
        seed = random.randrange(10 ** 6)
    col = dz.COLORS[req['color']][0] if req.get('color') else '#b91c1c'
    acc = dz.COLORS[req['accent']][0] if req.get('accent') else None
    pat, meta = composer.compose(lib, req['part'], width=req['width'], height=req['height'], seed=seed,
                                 density=req['density'], weights=req['weights'], only_src=req['only_src'],
                                 color=col, accent=acc, guides=req['guides'], progress=progress)
    meta['seed'] = seed
    return pat, meta, describe(req, meta)
