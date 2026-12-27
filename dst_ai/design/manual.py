# -*- coding: utf-8 -*-
"""
التصميم اليدوي: محرك الكائنات (بلا واجهة) — تستعمله خانة «تصميم يدوي» في app.py ويُختبر وحده.

كل كائن = dict:
  type   : 'run' (جري / bean) · 'satin' (عمود ساتان) · 'fill' (تعبئة تاتامي) · 'stitches' (غرز جاهزة: زخرفة/ملف)
  rings  : قائمة مسارات [[x,y],...] بالمليمتر (Y للأعلى مثل DST). fill = حلقات مغلقة (الثقوب مسموحة).
  color  : '#rrggbb'
  p      : إعدادات النوع (طول الغرزة، العرض، الكثافة، الزاوية، البطانة، الإطار…)
  name, hidden

الأدوات: رسم جري/ساتان/تعبئة، أشكال، نص، زخارف المكتبة، استيراد ملف، تحريك، تدوير، تكبير، قلب، نسخ،
مرآة (تناظر الكاراكو)، تكرار خطي ودائري، محاذاة، ترتيب، دمج الألوان، تعديل النقاط، تراجع/إعادة،
فحص الماكينة، حفظ DST/PES/JEF/EXP/VP3 (و EMB عبر Wilcom المحلي إن وُجد)، حفظ/فتح المشروع.
"""
import copy
import json
import math

import numpy as np

from dst_ai.engine import embroidery_engine as eng

PROJECT_EXT = '.dstai'
DEFAULTS = {
    'run': {'len': 2.5, 'triple': False, 'smooth': False, 'style': 'run', 'width': 2.0, 'pitch': 1.0},
    'satin': {'width': 3.0, 'width_end': None, 'density': 0.42, 'underlay': True, 'smooth': True, 'style': 'satin',
              'motif': 'diamond'},
    'fill': {'angle': 45.0, 'spacing': 0.42, 'len': 3.5, 'underlay': True, 'pull': 0.0,
             'outline': None, 'outline_color': None, 'outline_width': 2.0,
             'gradient': None, 'color2': None, 'pattern': 'tatami'},          # gradient: كثافة النهاية (مم) — تعبئة متدرجة للتظليل
    'stitches': {},
    # أبليك: خط وضع القماش ← توقف (ضع القماش) ← تثبيت متعرج ← توقف (قص القماش) ← ساتان يغطي الحافة
    'applique': {'width': 3.5, 'density': 0.4, 'fabric_color': '#E8D9B5', 'tack': 'zigzag'},
    # صف لؤلؤ (نقاط ساتان) أو ترتر (دائرة تثبيت + نجمة) على طول المسار
    'beads': {'spacing': 5.0, 'size': 3.0, 'style': 'pearl'},
    # عمود بسكتين (Column B / Digitize Blocks): rings = [السكة أ، السكة ب] — عرض متغير حسب الرسم
    'column': {'density': 0.4, 'underlay': True, 'smooth': True},
}
TYPE_AR = {'run': 'جري', 'satin': 'ساتان', 'fill': 'تعبئة', 'stitches': 'غرز جاهزة', 'applique': 'أبليك',
           'beads': 'لؤلؤ / ترتر', 'column': 'عمود بسكتين'}
CLOSED = ('fill',)                   # الأنواع التي حلقاتها مغلقة بلا تكرار النقطة الأولى
SHAPE_AR = {'heart': 'قلب', 'star': 'نجمة', 'circle': 'دائرة', 'flower': 'وردة', 'crescent': 'هلال', 'square': 'مربع',
            'diamond': 'معيّن', 'triangle': 'مثلث', 'ring': 'حلقة', 'oval': 'بيضوي', 'drop': 'قطرة', 'hexagon': 'سداسي',
            'octagon': 'ثماني', 'pentagon': 'خماسي', 'rectangle': 'مستطيل', 'cross': 'صليب', 'arrow': 'سهم'}


def new_obj(kind, rings, color='#C9A227', name=None, **p):
    pp = copy.deepcopy(DEFAULTS[kind])
    pp.update(p)
    return {'type': kind, 'rings': [[[float(x), float(y)] for x, y in r] for r in rings], 'color': color,
            'p': pp, 'name': name or TYPE_AR[kind], 'hidden': False}


# ----------------------------------------------------------------------------
# مولّدات الكائنات
# ----------------------------------------------------------------------------
def shape(kind, cx, cy, w, h=None, style='fill', color='#C9A227', points=5, **p):
    """شكل جاهز (قلب، نجمة، دائرة…) — style: fill | satin (إطار ساتان) | run (إطار جري)."""
    from dst_ai.design import designer as dz
    rings = dz.shape_rings(kind, points=points)
    x0, y0, x1, y1 = eng.rings_bbox(rings)
    h = h or w * (y1 - y0) / max(x1 - x0, 1e-9)
    sx, sy = w / max(x1 - x0, 1e-9), h / max(y1 - y0, 1e-9)
    rings = [[(cx + x * sx, cy + y * sy) for x, y in r] for r in rings]
    if style == 'fill':
        return new_obj('fill', rings, color, name=SHAPE_AR.get(kind, kind), **p)
    rings = [list(r) + [r[0]] for r in rings]
    return new_obj(style, rings, color, name=SHAPE_AR.get(kind, kind), **({'smooth': False} if style == 'satin' else {}), **p)


def text(t, cx, cy, height, font='Arial', bold=True, color='#C9A227', style='fill', **p):
    from dst_ai.design import designer as dz
    rings = dz.text_rings(t, font=font, bold=bold)
    rings = [[(cx + x * height, cy + y * height) for x, y in r] for r in rings]
    meta = {'t': t, 'font': font, 'bold': bold, 'height': height, 'radius': 0.0, 'style': style}
    if style == 'fill':
        o = new_obj('fill', rings, color, name='نص: ' + t, angle=p.pop('angle', 60.0), **p)
    else:
        o = new_obj(style, [list(r) + [r[0]] for r in rings], color, name='نص: ' + t, **p)
    o['text'] = meta                                  # لإعادة كتابة النص (أسماء الفريق)
    return o


def text_arc(t, cx, cy, height, radius, font='Arial', bold=True, color='#C9A227', style='fill', **p):
    """نص على قوس: radius > 0 قوس فوق (مثل الشعارات)، radius < 0 قوس تحت (ابتسامة). مركز النص عند (cx, cy)."""
    from dst_ai.design import designer as dz
    rings = dz.text_rings(t, font=font, bold=bold)
    rings = [np.array(eng.resample([(x * height, y * height) for x, y in r], 0.25, closed=True)) for r in rings]
    allp = np.vstack(rings)
    mx, my = (allp[:, 0].min() + allp[:, 0].max()) / 2, (allp[:, 1].min() + allp[:, 1].max()) / 2
    R = float(radius)
    out = []
    for r in rings:
        x, y = r[:, 0] - mx, r[:, 1] - my
        if abs(R) < 1e-6:
            X, Y = x, y
        elif R > 0:
            th, rr = x / R, R + y
            X, Y = rr * np.sin(th), rr * np.cos(th) - R
        else:
            th, rr = x / -R, -R - y
            X, Y = rr * np.sin(th), -rr * np.cos(th) - R
        pts = list(zip(cx + X, cy + Y))
        if len(pts) > 1 and pts[0] == pts[-1]:
            pts = pts[:-1]
        out.append(pts)
    name = 'نص على قوس: ' + t
    if style == 'fill':
        o = new_obj('fill', out, color, name=name, angle=p.pop('angle', 60.0), **p)
    else:
        o = new_obj(style, [list(r) + [r[0]] for r in out], color, name=name, **p)
    o['text'] = {'t': t, 'font': font, 'bold': bold, 'height': height, 'radius': float(radius), 'style': style}
    return o


def simplify(pts, eps=0.25):
    """تبسيط خط مرسوم بالفأرة (Douglas–Peucker) — يزيل الاهتزاز ويبقي الشكل."""
    P = np.asarray(pts, float)
    if len(P) < 3:
        return [tuple(p) for p in P]
    keep = np.zeros(len(P), bool)
    keep[0] = keep[-1] = True
    st = [(0, len(P) - 1)]
    while st:
        a, b = st.pop()
        if b <= a + 1:
            continue
        d = P[b] - P[a]
        n = np.hypot(*d)
        seg = P[a + 1:b] - P[a]
        dist = np.abs(seg[:, 0] * d[1] - seg[:, 1] * d[0]) / n if n > 1e-9 else np.hypot(seg[:, 0], seg[:, 1])
        i = int(np.argmax(dist))
        if dist[i] > eps:
            keep[a + 1 + i] = True
            st += [(a, a + 1 + i), (a + 1 + i, b)]
    return [tuple(map(float, p)) for p in P[keep]]


def from_motif(m, cx, cy, size=None, color='#C9A227'):
    """زخرفة من المكتبة/المولّد: m['pieces'] = [(لون، نقاط)] حول المركز."""
    pcs = [np.asarray(p, float) for _, p in m['pieces']]
    allp = np.vstack(pcs)
    span = max(np.ptp(allp[:, 0]), np.ptp(allp[:, 1]), 1e-6)
    s = (size / span) if size else 1.0
    c = (allp.min(0) + allp.max(0)) / 2
    rings = [((p - c) * s + (cx, cy)).tolist() for p in pcs]
    return new_obj('stitches', rings, color, name='زخرفة ' + str(m.get('kind', '')))


def from_pattern(pat, color=None, name='ملف مستورد'):
    """ملف تطريز موجود ← كائن غرز لكل لون (للتعديل والتركيب)."""
    out = []
    for i, (col, runs) in enumerate(pat.blocks()):
        if runs:
            out.append(new_obj('stitches', runs, color or col, name='%s — لون %d' % (name, i + 1)))
    return out


# ----------------------------------------------------------------------------
# التحويلات (تعمل على قائمة كائنات وتعدّلها في مكانها)
# ----------------------------------------------------------------------------
def bbox(objs):
    pts = [pt for o in objs for r in o['rings'] for pt in r]
    if not pts:
        return 0.0, 0.0, 0.0, 0.0
    a = np.array(pts)
    return float(a[:, 0].min()), float(a[:, 1].min()), float(a[:, 0].max()), float(a[:, 1].max())


def center(objs):
    x0, y0, x1, y1 = bbox(objs)
    return (x0 + x1) / 2, (y0 + y1) / 2


def pivot(objs):
    """مركز الدوران: متوسط النقاط — لا يتحرك مع الدوران (‎+15° ثم ‎-15° يعيد الشكل بالضبط)."""
    pts = [pt for o in objs for r in o['rings'] for pt in r]
    if not pts:
        return 0.0, 0.0
    a = np.asarray(pts, float).mean(0)
    return float(a[0]), float(a[1])


def _point_in(rings, x, y):
    inside = False
    for r in rings:
        n = len(r)
        for i in range(n):
            (x1, y1), (x2, y2) = r[i], r[(i + 1) % n]
            if (y1 > y) != (y2 > y) and x < x1 + (y - y1) * (x2 - x1) / (y2 - y1):
                inside = not inside
    return inside


def _dist_to_path(r, x, y):
    a = np.asarray(r, float)
    if len(a) < 2:
        return float('inf') if not len(a) else float(np.hypot(*(a[0] - (x, y))))
    p, q = a[:-1], a[1:]
    d = q - p
    L2 = (d ** 2).sum(1)
    L2[L2 == 0] = 1e-9
    t = np.clip(((x - p[:, 0]) * d[:, 0] + (y - p[:, 1]) * d[:, 1]) / L2, 0, 1)
    proj = p + d * t[:, None]
    return float(np.hypot(proj[:, 0] - x, proj[:, 1] - y).min())


def hit_distance(o, x, y):
    """بعد النقطة عن الكائن بالمم (0 = داخل تعبئة)؛ للاختيار بالنقر."""
    if o['type'] == 'fill' and _point_in(o['rings'], x, y):
        return 0.0
    d = min((_dist_to_path(list(r) + ([r[0]] if o['type'] == 'fill' else []), x, y) for r in o['rings']),
            default=float('inf'))
    if o['type'] == 'satin':
        d -= o['p'].get('width', 2) / 2
    return max(0.0, d)


def _apply(objs, fn):
    for o in objs:
        o['rings'] = [[list(fn(x, y)) for x, y in r] for r in o['rings']]


def move(objs, dx, dy):
    _apply(objs, lambda x, y: (x + dx, y + dy))


def rotate(objs, deg, about=None):
    cx, cy = about or pivot(objs)
    a = math.radians(deg)
    c, s = math.cos(a), math.sin(a)
    _apply(objs, lambda x, y: (cx + (x - cx) * c - (y - cy) * s, cy + (x - cx) * s + (y - cy) * c))
    for o in objs:
        if o['type'] == 'fill':
            o['p']['angle'] = (o['p']['angle'] + deg) % 180


def scale(objs, sx, sy=None, about=None):
    sy = sx if sy is None else sy
    cx, cy = about or center(objs)
    _apply(objs, lambda x, y: (cx + (x - cx) * sx, cy + (y - cy) * sy))
    k = math.sqrt(abs(sx * sy))
    for o in objs:
        if o['type'] == 'satin':
            o['p']['width'] = max(0.8, min(10.0, o['p']['width'] * k))
            if o['p'].get('width_end'):
                o['p']['width_end'] = max(0.8, min(10.0, o['p']['width_end'] * k))


def skew(objs, deg, about=None):
    """إمالة أفقية (Slant) حول مركز المجموعة: x' = x + (y - cy)·tan(deg)."""
    cx, cy = about or center(objs)
    t = math.tan(math.radians(max(-75.0, min(75.0, deg))))
    _apply(objs, lambda x, y: (x + (y - cy) * t, y))


def set_position(objs, x=None, y=None):
    """وضع مركز المجموعة عند (x, y) بالمم (مركز الطارة = 0، 0)."""
    cx, cy = center(objs)
    move(objs, 0 if x is None else x - cx, 0 if y is None else y - cy)


def flip(objs, horizontal=True, about=None):
    cx, cy = about or center(objs)
    if horizontal:
        _apply(objs, lambda x, y: (2 * cx - x, y))
    else:
        _apply(objs, lambda x, y: (x, 2 * cy - y))
    for o in objs:
        if o['type'] == 'fill':
            o['p']['angle'] = (180 - o['p']['angle']) % 180


def duplicate(objs, dx=5.0, dy=-5.0):
    out = copy.deepcopy(objs)
    move(out, dx, dy)
    return out


def mirror_copy(objs, axis_x=0.0):
    """نسخة معكوسة حول محور عمودي (تناظر الرقبة/الظهر يمين-يسار)."""
    out = copy.deepcopy(objs)
    flip(out, True, about=(axis_x, 0.0))
    for o in out:
        o['name'] += ' (مرآة)'
    return out


def repeat_linear(objs, n, dx, dy):
    out = []
    for i in range(1, n):
        out += duplicate(objs, dx * i, dy * i)
    return out


def repeat_circular(objs, n, about=(0.0, 0.0)):
    """تكرار دائري حول نقطة (وردة، إطار دائري، شمسة)."""
    out = []
    for i in range(1, n):
        c = copy.deepcopy(objs)
        rotate(c, 360.0 * i / n, about=about)
        out += c
    return out


def align(objs, how, ref=None):
    """محاذاة: left|right|top|bottom|hcenter|vcenter على مستوى إطار المجموعة (أو ref)."""
    X0, Y0, X1, Y1 = ref or bbox(objs)
    for o in objs:
        x0, y0, x1, y1 = bbox([o])
        dx = {'left': X0 - x0, 'right': X1 - x1, 'hcenter': (X0 + X1 - x0 - x1) / 2}.get(how, 0.0)
        dy = {'bottom': Y0 - y0, 'top': Y1 - y1, 'vcenter': (Y0 + Y1 - y0 - y1) / 2}.get(how, 0.0)
        move([o], dx, dy)


def set_size(objs, w=None, h=None, keep_ratio=True):
    x0, y0, x1, y1 = bbox(objs)
    cw, ch = max(x1 - x0, 1e-6), max(y1 - y0, 1e-6)
    sx = (w / cw) if w else None
    sy = (h / ch) if h else None
    if keep_ratio:
        sx = sy = sx or sy
    scale(objs, sx or 1.0, sy or 1.0)


def move_point(o, ri, pi, x, y):
    o['rings'][ri][pi] = [float(x), float(y)]


def insert_point(o, ri, pi):
    r = o['rings'][ri]
    a, b = r[pi], r[(pi + 1) % len(r)]
    r.insert(pi + 1, [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2])


def delete_point(o, ri, pi):
    r = o['rings'][ri]
    if len(r) > (3 if o['type'] == 'fill' else 2):
        r.pop(pi)


def convert(o, kind):
    """تحويل نوع الكائن (جري ↔ ساتان ↔ تعبئة) مع الحفاظ على الشكل."""
    rings = o['rings']
    if kind == 'fill':
        rings = [r[:-1] if len(r) > 3 and r[0] == r[-1] else r for r in rings if len(r) >= 3]
    elif o['type'] == 'fill':
        rings = [list(r) + [r[0]] for r in rings]
    if kind == 'applique':                      # الأبليك يحتاج حدوداً مغلقة
        rings = [r if (len(r) > 2 and r[0] == r[-1]) else list(r) + [r[0]] for r in rings if len(r) >= 3]
        if not rings:
            raise ValueError('الأبليك يحتاج شكلاً مغلقاً')
    n = new_obj(kind, rings, o['color'], name=o['name'])
    return n


def to_stitches(o):
    """تحويل كائن إلى غرز ثابتة (Wilcom: Convert to stitches) للتعديل الحر."""
    pat = eng.Pattern()
    pat.set_color(o['color'])
    emit(pat, o)
    pat.finish()
    runs = [r for _, rs in pat.blocks() for r in rs]
    return new_obj('stitches', runs, o['color'], name=o['name'] + ' (غرز)')


# ----------------------------------------------------------------------------
# من الكائنات إلى الغرز
# ----------------------------------------------------------------------------
def _path(r, smooth):
    pts = [tuple(p) for p in r]
    if smooth and len(pts) >= 3:
        from dst_ai.design import composer
        pts = [tuple(p) for p in composer.spline(pts, step=0.8)]
    return pts


def emit(pat, o, fabric_pull=0.0):
    t, p = o['type'], o['p']
    if t == 'run':
        for r in o['rings']:
            pts = _path(r, p.get('smooth'))
            if len(pts) < 2:
                continue
            if p.get('style', 'run') != 'run':           # حواف زخرفية (متعرج، E، معيّنات، موجة، ساق)
                from dst_ai.design import stitch_types as ST
                q = ST.outline(pts, p['style'], p.get('width', 2.0), p.get('pitch', 1.0), p['len'])
                pat.move_to(*q[0])
                for z in q[1:]:
                    pat.stitch(*z)
                continue
            pts = eng.resample(pts, p['len'], closed=False)
            pat.move_to(*pts[0])
            seq = pts[1:]
            if p.get('triple'):                  # bean: ذهاب-إياب-ذهاب لكل غرزة
                seq = [q for i in range(1, len(pts)) for q in (pts[i], pts[i - 1], pts[i])]
            for q in seq:
                pat.stitch(*q)
    elif t == 'satin':
        from dst_ai.design import composer
        w0 = p['width'] + 2 * fabric_pull
        w1 = (p.get('width_end') or p['width']) + 2 * fabric_pull
        style = p.get('style', 'satin')
        for r in o['rings']:
            pts = _path(r, p.get('smooth'))
            if len(pts) < 2:
                continue
            if style not in ('satin', 'raised') and _column(pat, pts, style, p, w0):
                continue
            dens = p['density'] if style != 'raised' else min(p['density'], 0.3)
            if style == 'raised':                        # ساتان بارز: طبقة رفع متعرجة واسعة تحت الساتان
                lift = composer.satin_path(np.array(pts), min(w0, 10.0) * 0.8, min(w1, 10.0) * 0.8, density=1.2)
                if lift:
                    pat.move_to(*lift[1][0])
                    for q in lift[1][1:]:
                        pat.stitch(*q)
            segs = composer.satin_path(np.array(pts), min(w0, 10.0), min(w1, 10.0), density=dens)
            if not segs:
                continue
            under, zz = segs
            if p.get('underlay'):
                pat.move_to(*under[0])
                for q in under[1:]:
                    pat.stitch(*q)
                start = zz[0] if np.linalg.norm(under[-1] - zz[-1]) > np.linalg.norm(under[-1] - zz[0]) else None
                seq = zz if start is not None else zz[::-1]
            else:
                seq = zz
            pat.move_to(*seq[0])
            for q in seq[1:]:
                pat.stitch(*q)
    elif t == 'fill':
        rings = [[tuple(q) for q in r] for r in o['rings'] if len(r) >= 3]
        if not rings:
            return
        pull = p.get('pull', 0.0) + fabric_pull
        if p.get('pattern', 'tatami') != 'tatami':       # أنماط تعبئة أخرى (ساتان، كنتور، حلزوني، شعاعي…)
            from dst_ai.design import stitch_types as ST
            ST.fill(pat, rings, p, fabric_pull)
        elif p.get('gradient'):                    # تعبئة متدرجة: من كثافة spacing إلى gradient
            gradient_fill(pat, rings, p['angle'], p['spacing'], p['gradient'], p['len'], pull)
            if p.get('color2'):                  # لون ثانٍ بتدرج معاكس: مزج لونين (تظليل)
                pat.set_color(p['color2'])
                gradient_fill(pat, rings, p['angle'], p['gradient'], p['spacing'], p['len'], pull)
        else:
            eng.fill_rings(pat, rings, angle=p['angle'], spacing=p['spacing'], stitch_len=p['len'],
                           underlay=p['underlay'], pull=pull)
        if p.get('outline'):
            oc = p.get('outline_color') or o['color']
            if oc != pat.colors[-1]:
                pat.set_color(oc)
            for r in rings:
                if p['outline'] == 'run':
                    eng.run_ring(pat, r)
                else:
                    eng.satin_ring(pat, r, width=p.get('outline_width', 2.0))
    elif t == 'stitches':
        for r in o['rings']:
            if len(r) < 2:
                continue
            pat.move_to(*r[0])
            for q in r[1:]:
                pat.stitch(*q)
    elif t == 'column':
        column2(pat, o, fabric_pull)
    elif t == 'applique':
        applique(pat, o, fabric_pull)
    elif t == 'beads':
        beads(pat, o)


COLUMN_STYLES = [('satin', 'ساتان'), ('raised', 'ساتان بارز (Satin Raised)'), ('zigzag', 'متعرج (Zigzag)'),
                 ('estitch', 'غرزة E'), ('motif', 'عمود زخرفي (Motif Column)'), ('sequin', 'عمود ترتر (Sequin Column)')]


def _column(pat, pts, style, p, w):
    """أعمدة بأنواع غير الساتان على خط الوسط بعرض العمود. يرجع True إن رسمها."""
    from dst_ai.design import stitch_types as ST
    if style == 'sequin':
        beads(pat, {'rings': [pts], 'p': {'style': 'sequin', 'size': max(2.0, w), 'spacing': max(2.0, w) * 1.05}})
        return True
    if style == 'motif':
        P = np.array(eng.resample(pts, max(1.5, w), closed=False))
        N = ST._normals(P, False)
        for i in range(len(P) - 1):                       # زخرفة (معيّن/نجمة/قلب…) في كل خطوة على طول العمود
            c = (P[i] + P[i + 1]) / 2
            m = ST._motif_shape(p.get('motif', 'diamond'), (0, 0), w)
            t = P[i + 1] - P[i]
            a = math.atan2(t[1], t[0]) - math.pi / 2
            m = ST._rot(np.array(m), a) + c
            q = eng.resample([tuple(z) for z in m], 1.2, closed=False)
            pat.move_to(*q[0])
            for z in q[1:]:
                pat.stitch(*z)
        return True
    q = ST.outline(pts, style, width=w, pitch=max(0.4, p.get('density', 0.42) * (3 if style == 'estitch' else 2)))
    pat.move_to(*q[0])
    for z in q[1:]:
        pat.stitch(*z)
    return True


def column2(pat, o, fabric_pull=0.0):
    """عمود ساتان بين سكتين مرسومتين (Column B): كل غرزة من السكة أ إلى ما يقابلها في ب — العرض يتبع الرسم."""
    p = o['p']
    if len(o['rings']) < 2:
        return
    A, B = (np.array(_path(r, p.get('smooth'))) for r in o['rings'][:2])
    if len(A) < 2 or len(B) < 2:
        return
    if np.linalg.norm(A[0] - B[0]) + np.linalg.norm(A[-1] - B[-1]) > np.linalg.norm(A[0] - B[-1]) + np.linalg.norm(A[-1] - B[0]):
        B = B[::-1]                                     # السكتان في نفس الاتجاه
    la = max(np.sum(np.linalg.norm(np.diff(A, axis=0), axis=1)), np.sum(np.linalg.norm(np.diff(B, axis=0), axis=1)))
    n = max(2, int(la / max(p.get('density', 0.4), 0.2)))
    Ar = np.array(eng.resample([tuple(q) for q in A], max(1e-3, np.sum(np.linalg.norm(np.diff(A, axis=0), axis=1)) / n), closed=False))
    Br = np.array(eng.resample([tuple(q) for q in B], max(1e-3, np.sum(np.linalg.norm(np.diff(B, axis=0), axis=1)) / n), closed=False))
    m = min(len(Ar), len(Br))
    ia, ib = np.linspace(0, len(Ar) - 1, m).astype(int), np.linspace(0, len(Br) - 1, m).astype(int)
    Ar, Br = Ar[ia], Br[ib]
    if fabric_pull:                                     # تعويض الشد: نوسع العمود قليلاً من الجهتين
        d = Br - Ar
        d /= np.linalg.norm(d, axis=1, keepdims=True) + 1e-9
        Ar, Br = Ar - d * fabric_pull, Br + d * fabric_pull
    if p.get('underlay', True):                         # بطانة: جري على خط الوسط ذهاباً
        C_ = (Ar + Br) / 2
        pat.move_to(*C_[0])
        for q in eng.resample([tuple(z) for z in C_], 2.0, closed=False)[1:]:
            pat.stitch(*q)
        Ar, Br = Ar[::-1], Br[::-1]
    pat.move_to(*Ar[0])
    for i in range(m):
        pat.stitch(*(Ar[i] if i % 2 == 0 else Br[i]))
        pat.stitch(*(Br[i] if i % 2 == 0 else Ar[i]))


# ----------------------------------------------------------------------------
# دمج / قص / سكين (Weld · Trim · Knife) — على كائنات التعبئة بـ shapely
# ----------------------------------------------------------------------------
def _geom_rings(g):
    from dst_ai.design import stitch_types as ST
    rings = []
    for poly in ST._polys(g):
        rings.append([tuple(q) for q in list(poly.exterior.coords)[:-1]])
        rings += [[tuple(q) for q in list(h.coords)[:-1]] for h in poly.interiors]
    return rings


def _obj_geom(o):
    from dst_ai.design import stitch_types as ST
    if o['type'] in ('fill', 'applique'):
        return ST.geom([r[:-1] if len(r) > 3 and tuple(r[0]) == tuple(r[-1]) else r for r in o['rings']])
    from shapely.geometry import LineString
    w = o['p'].get('width', 1.0) if o['type'] == 'satin' else 0.6
    return unary([LineString(r).buffer(w / 2) for r in o['rings'] if len(r) >= 2])


def unary(gs):
    from shapely.ops import unary_union
    return unary_union([g for g in gs if g is not None and not g.is_empty])


def weld(objs):
    """دمج الأشكال المتداخلة في تعبئة واحدة (Weld) بلون وإعدادات أول كائن."""
    if not objs:
        raise ValueError('حدد شكلين أو أكثر')
    g = unary([_obj_geom(o) for o in objs])
    rings = _geom_rings(g)
    if not rings:
        raise ValueError('لا يوجد شكل للدمج')
    first = next((o for o in objs if o['type'] == 'fill'), objs[0])
    n = new_obj('fill', rings, first['color'], name='دمج')
    if first['type'] == 'fill':
        n['p'] = copy.deepcopy(first['p'])
    return n


def trim_overlaps(objs):
    """قص الأجزاء المتداخلة (Trim / Remove overlaps): كل تعبئة تفقد ما تغطيه الكائنات المطرّزة بعدها —
    كثافة أقل وغرز أقل بلا تغيير في الشكل الظاهر. يعدّل الكائنات في مكانها ويرجع عدد ما تغيّر."""
    changed = 0
    for i, o in enumerate(objs):
        if o['type'] != 'fill' or o.get('hidden'):
            continue
        above = unary([_obj_geom(q) for q in objs[i + 1:] if not q.get('hidden') and q['type'] in ('fill', 'satin', 'applique')])
        if above.is_empty:
            continue
        g = _obj_geom(o)
        if not g.intersects(above):
            continue
        rest = g.difference(above.buffer(-0.3))          # نترك 0.3 مم تداخلاً تحت الحافة (لا فراغ بين الألوان)
        rings = _geom_rings(rest)
        if rings:
            o['rings'] = [[list(q) for q in r] for r in rings]
            changed += 1
    return changed


def knife(o, p0, p1):
    """سكين: يقسم الكائن بخط من p0 إلى p1 (يُمدّد عبر الشكل). يرجع قائمة الكائنات الناتجة."""
    from shapely.geometry import LineString
    from shapely.ops import split
    a, b = np.array(p0, float), np.array(p1, float)
    d = b - a
    if np.linalg.norm(d) < 1e-6:
        raise ValueError('ارسم خط القص')
    d /= np.linalg.norm(d)
    cut = LineString([tuple(a - d * 5000), tuple(b + d * 5000)])
    if o['type'] in ('fill', 'applique'):
        parts = list(split(_obj_geom(o), cut).geoms)
        out = []
        for g in parts:
            rings = _geom_rings(g)
            if rings:
                n = copy.deepcopy(o)
                n['rings'] = [[list(q) for q in r] for r in rings]
                n['name'] = o['name'] + ' %d' % (len(out) + 1)
                out.append(n)
        return out if len(out) > 1 else [o]


def offset_outline(objs, distance_mm=2.0, kind='run', color=None, count=1, width=2.2):
    """إنشاء حدود متوازية (Offset Outlines) حول الكائنات المحددة بمسافة distance_mm (مثل Wilcom Outlines & Offsets)."""
    if not objs:
        raise ValueError('حدد كائناً واحداً على الأقل')
    if kind not in ('run', 'satin', 'beads'):
        raise ValueError('النوع المدعوم للإطار الموازي: run | satin | beads')
    base = unary([_obj_geom(o) for o in objs])
    if base.is_empty:
        raise ValueError('لا توجد هندسة صالحة لإنشاء إطار موازٍ')
    col = color or objs[0]['color']
    out = []
    for k in range(1, max(1, int(count)) + 1):
        buf = base.buffer(float(distance_mm) * k, join_style=1)
        rings = _geom_rings(buf)
        for r in rings:
            if len(r) < 3:
                continue
            closed_r = list(r) + [r[0]]
            kw = {'width': float(width)} if kind == 'satin' else {}
            out.append(new_obj(kind, [closed_r], col, name='إطار موازٍ %d' % k, **kw))
    if not out:
        raise ValueError('لم يُنتج الإطار أي مسار (تحقق من المسافة)')
    return out


def holes_punch(target, cutters):
    """تفريغ ثقوب داخل كائن تعبئة/أبليك باستخدام كائنات قاطعة (Remove Interior / Punch Holes)."""
    if target['type'] not in ('fill', 'applique'):
        raise ValueError('الهدف يجب أن يكون تعبئة أو أبليك')
    if not cutters:
        raise ValueError('حدد كائناً قاطعاً واحداً على الأقل')
    tg = _obj_geom(target)
    cg = unary([_obj_geom(c) for c in cutters])
    diff = tg.difference(cg)
    rings = _geom_rings(diff)
    if not rings:
        raise ValueError('الشكل القاطع أزال الهدف بالكامل')
    out = copy.deepcopy(target)
    out['rings'] = [[list(q) for q in r] for r in rings]
    out['name'] = target['name'] + ' (مفرّغ)'
    return out


def kaleidoscope(objs, n=6, cx=0.0, cy=0.0, radius_mm=0.0, mirror_alternating=True):
    """كاليدوسكوب / نجمة متناظرة من N نسخ حول (cx, cy) مع خيار عكس النسخ الفردية لتشكيل ماندالا فورية."""
    if not objs:
        raise ValueError('حدد كائناً واحداً على الأقل')
    n = max(2, int(n))
    out = []
    for i in range(n):
        c = copy.deepcopy(objs)
        if radius_mm:
            move(c, float(radius_mm), 0.0)
        if mirror_alternating and (i % 2 == 1):
            flip(c, horizontal=False, about=(cx, cy))
        rotate(c, 360.0 * i / n, about=(cx, cy))
        for o in c:
            o['name'] = '%s (%d/%d)' % (o['name'], i + 1, n)
        out += c
    return out


def auto_branch(objs, travel_max=4.0):
    """تجميع وتفريع مسارات الكائنات (Wilcom Branching): يوحّد ترتيب الألوان ويقلّل القفزات بتخطيط المسار."""
    vis = [copy.deepcopy(o) for o in objs if not o.get('hidden')]
    if not vis:
        return []
    order = []
    for o in vis:
        if o['color'] not in order:
            order.append(o['color'])
    grouped = sorted(vis, key=lambda o: order.index(o['color']))
    return plan_path(grouped)
    out = []
    for r in o['rings']:                                 # خطوط/أعمدة: نقسم المسار عند تقاطعه مع السكين
        if len(r) < 2:
            continue
        for part in split(LineString(r), cut).geoms:
            n = copy.deepcopy(o)
            n['rings'] = [[list(q) for q in part.coords]]
            n['name'] = o['name'] + ' %d' % (len(out) + 1)
            out.append(n)
    return out if len(out) > 1 else [o]


def offset_outline(objs, distance_mm=2.0, kind='run', color=None, count=1, width=2.2):
    """إنشاء حدود متوازية (Offset Outlines) حول الكائنات المحددة بمسافة distance_mm (مثل Wilcom Outlines & Offsets)."""
    if not objs:
        raise ValueError('حدد كائناً واحداً على الأقل')
    if kind not in ('run', 'satin', 'beads'):
        raise ValueError('النوع المدعوم للإطار الموازي: run | satin | beads')
    base = unary([_obj_geom(o) for o in objs])
    if base.is_empty:
        raise ValueError('لا توجد هندسة صالحة لإنشاء إطار موازٍ')
    col = color or objs[0]['color']
    out = []
    for k in range(1, max(1, int(count)) + 1):
        buf = base.buffer(float(distance_mm) * k, join_style=1)
        rings = _geom_rings(buf)
        for r in rings:
            if len(r) < 3:
                continue
            closed_r = list(r) + [r[0]]
            kw = {'width': float(width)} if kind == 'satin' else {}
            out.append(new_obj(kind, [closed_r], col, name='إطار موازٍ %d' % k, **kw))
    if not out:
        raise ValueError('لم يُنتج الإطار أي مسار (تحقق من المسافة)')
    return out


def holes_punch(target, cutters):
    """تفريغ ثقوب داخل كائن تعبئة/أبليك باستخدام كائنات قاطعة (Remove Interior / Punch Holes)."""
    if target['type'] not in ('fill', 'applique'):
        raise ValueError('الهدف يجب أن يكون تعبئة أو أبليك')
    if not cutters:
        raise ValueError('حدد كائناً قاطعاً واحداً على الأقل')
    tg = _obj_geom(target)
    cg = unary([_obj_geom(c) for c in cutters])
    diff = tg.difference(cg)
    rings = _geom_rings(diff)
    if not rings:
        raise ValueError('الشكل القاطع أزال الهدف بالكامل')
    out = copy.deepcopy(target)
    out['rings'] = [[list(q) for q in r] for r in rings]
    out['name'] = target['name'] + ' (مفرّغ)'
    return out


def kaleidoscope(objs, n=6, cx=0.0, cy=0.0, radius_mm=0.0, mirror_alternating=True):
    """كاليدوسكوب / نجمة متناظرة من N نسخ حول (cx, cy) مع خيار عكس النسخ الفردية لتشكيل ماندالا فورية."""
    if not objs:
        raise ValueError('حدد كائناً واحداً على الأقل')
    n = max(2, int(n))
    out = []
    for i in range(n):
        c = copy.deepcopy(objs)
        if radius_mm:
            move(c, float(radius_mm), 0.0)
        if mirror_alternating and (i % 2 == 1):
            flip(c, horizontal=False, about=(cx, cy))
        rotate(c, 360.0 * i / n, about=(cx, cy))
        for o in c:
            o['name'] = '%s (%d/%d)' % (o['name'], i + 1, n)
        out += c
    return out


def auto_branch(objs, travel_max=4.0):
    """تجميع وتفريع مسارات الكائنات (Wilcom Branching): يوحّد ترتيب الألوان ويقلّل القفزات بتخطيط المسار."""
    vis = [copy.deepcopy(o) for o in objs if not o.get('hidden')]
    if not vis:
        return []
    order = []
    for o in vis:
        if o['color'] not in order:
            order.append(o['color'])
    grouped = sorted(vis, key=lambda o: order.index(o['color']))
    return plan_path(grouped)


# ----------------------------------------------------------------------------
# مونوغرام · أسماء الفريق · قالب الأحجار · إعادة التحويل بحفظ الكثافة
# ----------------------------------------------------------------------------
MONO_FRAMES = [('circle', 'دائرة'), ('diamond', 'معيّن'), ('shield', 'درع'), ('oval', 'بيضوي'), ('none', 'بدون')]


def monogram(letters, cx, cy, height, frame='circle', font='Times New Roman', color='#7A2335', color2='#C9A227'):
    """مونوغرام: حرف أوسط كبير وحرفان جانبيان أصغر (أو حرف/حرفان) + إطار ساتان وزخارف صغيرة بلون ثانٍ."""
    L = [c for c in str(letters).strip() if not c.isspace()][:3]
    if not L:
        raise ValueError('اكتب حرفاً واحداً على الأقل')
    objs = []
    if len(L) == 3:
        mid = text(L[1], 0, 0, height * 1.35, font=font, color=color)
        set_position([mid], cx, cy)
        objs.append(mid)
        w = bbox([mid])[2] - bbox([mid])[0]
        for ch, side in ((L[0], -1), (L[2], 1)):
            o = text(ch, 0, 0, height * 0.8, font=font, color=color)
            ow = bbox([o])[2] - bbox([o])[0]
            set_position([o], cx + side * (w / 2 + ow / 2 + height * 0.12), cy)
            objs.append(o)
    else:
        o = text(''.join(L), 0, 0, height * 1.2, font=font, color=color)
        set_position([o], cx, cy)
        objs.append(o)
    x0, y0, x1, y1 = bbox(objs)
    R = max(x1 - x0, y1 - y0) / 2 + height * 0.35
    if frame != 'none':
        if frame == 'diamond':
            ring = [(cx, cy + R * 1.25), (cx + R * 1.25, cy), (cx, cy - R * 1.25), (cx - R * 1.25, cy)]
        elif frame == 'shield':
            ring = [(cx - R, cy + R), (cx + R, cy + R), (cx + R, cy - R * 0.2), (cx, cy - R * 1.25), (cx - R, cy - R * 0.2)]
        else:
            k = 1.0 if frame == 'circle' else 0.72
            ring = [(cx + R * math.cos(t), cy + R * k * math.sin(t)) for t in np.linspace(0, 2 * math.pi, 72, endpoint=False)]
        fr = new_obj('satin', [ring + [ring[0]]], color2, name='إطار المونوغرام', width=max(1.6, height * 0.09),
                     smooth=frame in ('circle', 'oval'))
        objs.append(fr)
        orn = []                                       # 4 معيّنات صغيرة على الإطار
        for a in (math.pi / 2, -math.pi / 2, 0, math.pi):
            k = 1.25 if frame == 'diamond' else (0.72 if frame == 'oval' and abs(math.sin(a)) > 0.5 else 1.0)
            px, py = cx + R * k * math.cos(a), cy + R * k * math.sin(a)
            s_ = max(2.5, height * 0.18)
            orn.append(shape('diamond', px, py, s_, color=color2))
        objs += orn
    return objs


def team_names(objs, names, out_dir, ext='.dst', fabric=None):
    """أسماء الفريق: نفس التصميم بنسخة لكل اسم — أول كائن نص يُستبدل بالاسم (نفس الخط والارتفاع والمكان واللون).
    يرجع قائمة المسارات المحفوظة."""
    import os
    import re
    idx = next((i for i, o in enumerate(objs) if o.get('text')), None)
    if idx is None:
        raise ValueError('أضف نصاً في التصميم أولاً (هو الذي يُستبدل بكل اسم)')
    os.makedirs(out_dir, exist_ok=True)
    src = objs[idx]
    meta = src['text']
    c = center([src])
    paths = []
    for nm in [n.strip() for n in names if n and n.strip()]:
        if meta.get('radius'):
            t = text_arc(nm, c[0], c[1], meta['height'], meta['radius'], font=meta['font'], bold=meta['bold'],
                         color=src['color'], style=meta.get('style', 'fill'))
        else:
            t = text(nm, 0, 0, meta['height'], font=meta['font'], bold=meta['bold'], color=src['color'],
                     style=meta.get('style', 'fill'))
        set_position([t], *c)
        if src['type'] == t['type']:
            keep = {k: v for k, v in src['p'].items()}
            t['p'].update(keep)
        cp = [copy.deepcopy(o) for o in objs]
        cp[idx] = t
        pat = build(cp, merge_colors=True, fabric=fabric)
        safe = re.sub(r'[\\/:*?"<>|]+', '_', nm)[:60]
        path = os.path.join(out_dir, safe + ext)
        save(pat, path)
        paths.append(path)
    if not paths:
        raise ValueError('لا أسماء')
    return paths


def bling_template(objs, path, px_per_mm=10):
    """قالب الأحجار (Rhinestone template): صورة PNG بدوائر بمقاس كل حجرة في مكانها — لقص القالب أو طباعته."""
    from PIL import Image, ImageDraw
    stones = []
    for o in objs:
        if o['type'] == 'beads' and o['p'].get('style') == 'stone' and not o.get('hidden'):
            p = o['p']
            for r in o['rings']:
                closed = len(r) > 2 and tuple(r[0]) == tuple(r[-1])
                pos = eng.resample([tuple(q) for q in r], max(p.get('spacing', 4.0), p.get('size', 3.0)), closed=closed)
                stones += [(q, p.get('size', 3.0)) for q in (pos[:-1] if closed else pos)]
    if not stones:
        raise ValueError('لا أحجار: حوّل خطاً إلى «لؤلؤ / ترتر» واختر النوع «حجر»')
    xs = [q[0] for q, _ in stones]
    ys = [q[1] for q, _ in stones]
    m = 10
    x0, y0 = min(xs) - m, min(ys) - m
    W, H = int((max(xs) - x0 + m) * px_per_mm), int((max(ys) - y0 + m) * px_per_mm)
    im = Image.new('RGB', (W, H), 'white')
    d = ImageDraw.Draw(im)
    for (x, y), s_ in stones:
        X, Y, R = (x - x0) * px_per_mm, H - (y - y0) * px_per_mm, s_ / 2 * px_per_mm
        d.ellipse((X - R, Y - R, X + R, Y + R), outline='black', width=2)
    d.line((10, H - 10, 10 + 10 * px_per_mm, H - 10), fill='red', width=3)
    d.text((12, H - 28), '10 mm', fill='red')
    im.save(path)
    return len(stones)


def redigitize(o):
    """غرز جاهزة (ملف مستورد) ← كائن تعبئة بنفس الشكل والكثافة والاتجاه: التكبير/التصغير بعدها يحافظ على الكثافة
    (Wilcom: Density-preserving scaling) لأن الغرز تُحسب من جديد بدل تمديدها."""
    from shapely.geometry import LineString
    segs = [(np.array(a), np.array(b)) for r in o['rings'] for a, b in zip(r, r[1:])
            if 0.3 < math.dist(a, b) < 12.1]
    if len(segs) < 10:
        raise ValueError('غرز قليلة جداً لإعادة التحويل')
    V = np.array([b - a for a, b in segs])
    L = np.linalg.norm(V, axis=1)
    ang = np.degrees(np.arctan2(V[:, 1], V[:, 0])) % 180
    h = np.histogram(ang, bins=36, range=(0, 180), weights=L)[0]          # الاتجاه الغالب للغرز
    angle = float((np.argmax(h) + 0.5) * 5.0)
    g = unary([LineString([tuple(a), tuple(b)]).buffer(0.35) for a, b in segs]).buffer(0.4).buffer(-0.4)
    area = g.area
    spacing = float(np.clip(area / max(L.sum(), 1e-6), 0.3, 1.2))       # المسافة بين الصفوف ≈ المساحة ÷ طول الخيط
    rings = _geom_rings(g.simplify(0.15))
    n = new_obj('fill', rings, o['color'], name=o['name'].replace(' (غرز)', '') + ' (كائن)', angle=angle,
                spacing=round(spacing, 2), len=float(np.clip(np.median(L), 2.0, 5.0)))
    return n


def _stop(pat, color):
    """توقف إجباري للماكينة (تغيير لون حتى لو بنفس الخيط) — لوضع القماش أو قصه."""
    pat._tie_off()
    pat.cmds.append(('T',))
    pat.cmds.append(('C',))
    pat.need_tie_in = True
    pat.colors.append(color)


def applique(pat, o, fabric_pull=0.0):
    """أبليك احترافي (Wilcom: Applique): 1) خط الوضع 2) توقف: ضع القماش 3) تثبيت متعرج 4) توقف: قص القماش
    حول الخط 5) ساتان يغطي الحافة المقصوصة. الخطوات 1–4 بلون القماش (للمعاينة) و5 بلون الكائن."""
    from dst_ai.design import composer
    p = o['p']
    rings = [[tuple(q) for q in r] for r in o['rings'] if len(r) >= 3]
    fab = p.get('fabric_color') or '#E8D9B5'
    if pat.colors and pat.colors[-1] != fab:
        pat.set_color(fab)
    elif not pat.colors:
        pat.set_color(fab)
    for r in rings:                                     # 1) خط وضع القماش
        eng.run_ring(pat, r, stitch_len=2.5, triple=False)
    _stop(pat, fab)                                     # 2) ضع القماش
    for r in rings:                                     # 3) تثبيت
        pts = np.array(eng.resample(r, 1.2, closed=True))
        if p.get('tack') == 'run' or len(pts) < 4:
            eng.run_ring(pat, r, stitch_len=2.0, triple=False)
            continue
        n = len(pts)
        for i in range(n):
            a, b = pts[(i - 1) % n], pts[(i + 1) % n]
            tg = (b - a) / (np.linalg.norm(b - a) + 1e-9)
            nr = np.array([-tg[1], tg[0]]) * (0.75 if i % 2 else -0.75)
            q = pts[i] + nr
            if i == 0:
                pat.move_to(*q)
            else:
                pat.stitch(*q)
    _stop(pat, fab)                                     # 4) قص القماش
    pat.colors[-1] = o['color']                         # 5) الساتان بلون الكائن
    w = min(p.get('width', 3.5) + 2 * fabric_pull, 8.0)
    for r in rings:
        pts = np.array(list(r) + [r[0]])
        segs = composer.satin_path(pts, w, w, density=p.get('density', 0.4))
        if not segs:
            continue
        under, zz = segs
        pat.move_to(*under[0])
        for q in under[1:]:
            pat.stitch(*q)
        for q in zz[::-1]:
            pat.stitch(*q)


def beads(pat, o):
    """لؤلؤ (نقطة ساتان) أو ترتر (دائرة تثبيت + نجمة) كل spacing مم على المسار، متصلة بغرزة جري تحتها."""
    p = o['p']
    sp, size = max(p.get('spacing', 5.0), p.get('size', 3.0) * 0.8), max(p.get('size', 3.0), 1.0)
    for r in o['rings']:
        if len(r) < 2:
            continue
        closed = len(r) > 2 and tuple(r[0]) == tuple(r[-1])
        pos = eng.resample([tuple(q) for q in r], sp, closed=closed)
        if closed and len(pos) > 1:
            pos = pos[:-1]
        path = eng.resample([tuple(q) for q in r], 1.5, closed=closed)
        pi = 0
        for k, c in enumerate(pos):
            c = np.array(c)
            if k == 0:
                pat.move_to(*c)
            else:                                       # جري على المسار حتى اللؤلؤة التالية (يُخفى تحتها)
                while pi < len(path) - 1 and np.linalg.norm(np.array(path[pi]) - c) > 0.8:
                    pat.stitch(*path[pi])
                    pi += 1
                pat.stitch(*c)
            j = min(len(path) - 1, pi + 1)
            tg = np.array(path[j]) - np.array(path[max(0, pi - 1)])
            tg = tg / (np.linalg.norm(tg) + 1e-9)
            nr = np.array([-tg[1], tg[0]])
            rad = size / 2
            if p.get('style') == 'stone':                # حجر/كريستال (Bling): غرزة تحديد صغيرة لمكان الحجرة
                for d in ((rad * 0.5, 0), (-rad * 0.5, 0), (0, 0), (0, rad * 0.5), (0, -rad * 0.5), (0, 0)):
                    pat.stitch(*(c + np.array(d)))
            elif p.get('style') == 'sequin':
                ring = [c + rad * np.array([math.cos(a), math.sin(a)]) for a in np.linspace(0, 2 * math.pi, 13)]
                for q in ring:
                    pat.stitch(*q)
                for a in (0, 2, 4):                     # نجمة تثبيت عبر المركز
                    d = rad * np.array([math.cos(a * math.pi / 3), math.sin(a * math.pi / 3)])
                    pat.stitch(*(c + d))
                    pat.stitch(*(c - d))
                pat.stitch(*c)
            else:
                for i, t_ in enumerate(np.arange(-rad + 0.15, rad - 0.1, 0.22)):  # غرز ساتان متوازية عبر الدائرة
                    h = math.sqrt(max(rad * rad - t_ * t_, 0.0))
                    s_ = 1 if i % 2 == 0 else -1
                    pat.stitch(*(c + tg * t_ + nr * h * s_))
                pat.stitch(*c)


def gradient_fill(pat, rings, angle, s0, s1, stitch_len=3.5, pull=0.0):
    """تعبئة متدرجة: المسافة بين الصفوف تتغير من s0 إلى s1 عبر الشكل (تظليل/تلاشي مثل Wilcom Gradient fill)."""
    fine = eng.scan_segments(rings, angle, 0.05)
    if not fine:
        return
    ys = sorted({round(sg[1], 4) for sg in fine})
    lo, hi = ys[0], ys[-1]
    keep, y = [], lo
    while y <= hi:
        keep.append(y)
        f = (y - lo) / max(hi - lo, 1e-9)
        y += max(0.25, s0 + (s1 - s0) * f)
    ks = np.array(keep)
    rows = {}
    for row, yy, xa, xb in fine:
        i = int(np.argmin(np.abs(ks - yy)))
        if abs(ks[i] - yy) < 0.026:
            rows.setdefault(i, []).append((yy, xa, xb))
    segs = [(i, yy, xa, xb) for i in sorted(rows) for yy, xa, xb in rows[i]]
    eng.emit_segments(pat, segs, angle, stitch_len, pull=pull)


def _ends(o):
    """نقاط يمكن أن يبدأ منها الكائن (للتخطيط الذكي للمسار)."""
    pts = [q for r in o['rings'] for q in r]
    if o['type'] in ('run', 'satin', 'beads', 'column', 'stitches') and o['rings'] and len(o['rings'][0]) > 1:
        return [o['rings'][0][0], o['rings'][-1][-1]]
    return pts[::max(1, len(pts) // 40)] or [(0, 0)]


def plan_path(vis):
    """تخطيط المسار (Branching / Path planning): داخل كل مجموعة متتالية من نفس اللون نطرّز الكائن الأقرب
    لنهاية السابق، ونعكس اتجاه الخطوط عند الحاجة — قصّات وقفزات أقل. الألوان وترتيبها لا يتغيّران."""
    out, i = [], 0
    pos = None
    while i < len(vis):
        j = i
        while j < len(vis) and vis[j]['color'] == vis[i]['color'] and vis[j]['type'] != 'applique':
            j += 1
        grp = vis[i:max(j, i + 1)]
        while grp:
            if pos is None:
                o = grp.pop(0)
            else:
                k = min(range(len(grp)), key=lambda t: min(math.dist(pos, q) for q in _ends(grp[t])))
                o = grp.pop(k)
                if o['type'] in ('run', 'satin', 'beads') and len(o['rings']) == 1 and len(o['rings'][0]) > 1 \
                        and math.dist(pos, o['rings'][0][-1]) < math.dist(pos, o['rings'][0][0]):
                    o = dict(o, rings=[list(reversed(o['rings'][0]))])      # نبدأ من الطرف الأقرب (نسخة، الأصل لا يتغيّر)
            out.append(o)
            pts = [q for r in o['rings'] for q in r]
            pos = pts[-1] if pts else pos
        i = max(j, i + 1)
    return out


def fabric_objs(objs, fabric):
    """ضبط تلقائي حسب القماش (Auto Fabric): كثافة التعبئة والساتان حسب جدول الأقمشة. يرجع (نسخ الكائنات، تعويض الشد)."""
    from dst_ai.engine import rules as R
    f = R.FABRICS.get(fabric)
    if not f:
        return objs, 0.0
    k = f['spacing'] / 0.40                               # 0.40 = كثافة القماش المنسوج المرجعية
    out = []
    for o in objs:
        n = dict(o, p=dict(o['p']))
        if o['type'] == 'fill':
            n['p']['spacing'] = round(o['p'].get('spacing', 0.42) * k, 3)
            if f['underlay'] == 'heavy':
                n['p']['underlay'] = 'heavy' if o['p'].get('underlay') else False
        elif o['type'] in ('satin', 'column', 'applique'):
            n['p']['density'] = round(o['p'].get('density', 0.42) * k, 3)
        out.append(n)
    return out, f['pull']


def build(objs, merge_colors=False, fabric_pull=0.0, travel_max=3.0, hop_max=0.0, fabric=None, optimize=False,
          cleanup=True):
    """كل الكائنات الظاهرة ← Pattern. merge_colors: تجميع الكائنات حسب اللون (قص وتغيير ألوان أقل).
    fabric: نوع القماش (يضبط الكثافة وتعويض الشد) · optimize: تخطيط المسار لقصّات أقل ·
    cleanup: حذف الغرز الأقصر من 0.3 مم وتقسيم الأطول من الحد (سلامة الماكينة)."""
    vis = [o for o in objs if not o.get('hidden') and not o.get('guide')]     # خطوط الإرشاد (الفصالة) لا تُطرّز
    if merge_colors:
        order = []
        for o in vis:
            if o['color'] not in order:
                order.append(o['color'])
        vis = sorted(vis, key=lambda o: order.index(o['color']))
    if fabric:
        vis, fp = fabric_objs(vis, fabric)
        fabric_pull += fp
    if optimize:
        vis = plan_path(vis)
    pat = eng.Pattern(travel_max=travel_max)
    pat.hop_max = hop_max
    for o in vis:
        if o['type'] != 'applique':              # الأبليك يبدأ بلون القماش ويضبط ألوانه بنفسه
            pat.set_color(o['color'])
        emit(pat, o, fabric_pull)
    pat.finish()
    if cleanup:
        from dst_ai.engine import rules as R
        R.autofix(pat)
    return pat


def true_view(pat, path=None, px_per_mm=10, fabric_rgb=(236, 230, 218), max_px=4000):
    """معاينة واقعية (TrueView): كل غرزة خيط له سماكة وظل وبريق، على قماش بنسيج خفيف. يرجع صورة PIL (ويحفظها إن أُعطي path)."""
    from PIL import Image, ImageDraw, ImageFilter
    x0, y0, x1, y1 = pat.bounds()
    m = 4
    k = min(px_per_mm, max_px / max(x1 - x0 + 2 * m, y1 - y0 + 2 * m, 1))
    W, H = int((x1 - x0 + 2 * m) * k) + 1, int((y1 - y0 + 2 * m) * k) + 1
    rng = np.random.default_rng(0)
    base = np.array(fabric_rgb, float)[None, None, :] + rng.normal(0, 4, (H, W, 1))
    base[::3, :, :] -= 6                                  # خطوط نسيج القماش
    base[:, ::3, :] -= 4
    im = Image.fromarray(np.clip(base, 0, 255).astype('uint8'))
    shadow = Image.new('L', (W, H), 0)
    sd = ImageDraw.Draw(shadow)
    th = max(1, int(0.42 * k))                            # سماكة خيط 40 تقريباً
    to = lambda q: ((q[0] - x0 + m) * k, (y1 + m - q[1]) * k)   # noqa: E731
    blocks = pat.blocks()
    for _, runs in blocks:                                # الظل تحت الخيوط
        for r in runs:
            if len(r) > 1:
                sd.line([(a + 1.5, b + 1.5) for a, b in map(to, r)], fill=110, width=th + 1)
    shadow = shadow.filter(ImageFilter.GaussianBlur(max(1, k * 0.15)))
    im = Image.composite(Image.new('RGB', (W, H), (60, 50, 40)), im, shadow.point(lambda v: v * 0.55))
    d = ImageDraw.Draw(im)
    for col, runs in blocks:
        c = np.array(eng._hex(col), float)
        dark = tuple(int(v) for v in c * 0.62)
        mid = tuple(int(v) for v in c)
        hi = tuple(int(v) for v in np.minimum(255, c * 0.55 + 255 * 0.45))
        for r in runs:
            P = [to(q) for q in r]
            for a, b in zip(P, P[1:]):                    # كل غرزة: حافة داكنة ثم اللون ثم خط بريق رفيع
                d.line([a, b], fill=dark, width=th)
                d.line([a, b], fill=mid, width=max(1, th - 2))
                if th >= 4:
                    d.line([a, b], fill=hi, width=max(1, th // 4))
    if path:
        im.save(path)
    return im


def stats(pat, speed=700):
    K = eng.cmd_arrays(pat)[0]
    n = int((K == 0).sum())
    x0, y0, x1, y1 = pat.bounds()
    return {'stitches': n, 'colors': len(pat.colors), 'trims': int((K == 2).sum()), 'jumps': int((K == 1).sum()),
            'w_mm': round(x1 - x0, 1), 'h_mm': round(y1 - y0, 1),
            'minutes': round(n / speed + len(pat.colors) * 0.5, 1)}


def save(pat, path):
    low = path.lower()
    if low.endswith('.dst'):
        eng.write_dst(pat, path)
    elif low.endswith('.emb'):
        from dst_ai.engine import wilcom
        wilcom.save_emb(pat, path)
    else:
        eng.write_other_format(pat, path)


# ----------------------------------------------------------------------------
# المشروع (قابل للتعديل لاحقاً) + سجل التراجع
# ----------------------------------------------------------------------------
def save_project(objs, path, meta=None):
    with open(path, 'w', encoding='utf-8') as fh:
        json.dump({'version': 1, 'meta': meta or {}, 'objects': objs}, fh, ensure_ascii=False)


def load_project(path):
    with open(path, encoding='utf-8') as fh:
        d = json.load(fh)
    return d['objects'], d.get('meta', {})


class History:
    def __init__(self, limit=80):
        self.undo_s, self.redo_s, self.limit = [], [], limit

    def push(self, objs):
        self.undo_s.append(json.dumps(objs))
        self.undo_s = self.undo_s[-self.limit:]
        self.redo_s.clear()

    def undo(self, objs):
        if not self.undo_s:
            return None
        self.redo_s.append(json.dumps(objs))
        return json.loads(self.undo_s.pop())

    def redo(self, objs):
        if not self.redo_s:
            return None
        self.undo_s.append(json.dumps(objs))
        return json.loads(self.redo_s.pop())
