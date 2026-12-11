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
    'run': {'len': 2.5, 'triple': False, 'smooth': False},
    'satin': {'width': 3.0, 'width_end': None, 'density': 0.42, 'underlay': True, 'smooth': True},
    'fill': {'angle': 45.0, 'spacing': 0.42, 'len': 3.5, 'underlay': True, 'pull': 0.0,
             'outline': None, 'outline_color': None, 'outline_width': 2.0},
    'stitches': {},
}
TYPE_AR = {'run': 'جري', 'satin': 'ساتان', 'fill': 'تعبئة', 'stitches': 'غرز جاهزة'}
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
    if style == 'fill':
        return new_obj('fill', rings, color, name='نص: ' + t, angle=p.pop('angle', 60.0), **p)
    rings = [list(r) + [r[0]] for r in rings]
    return new_obj(style, rings, color, name='نص: ' + t, **p)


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
        for r in o['rings']:
            pts = _path(r, p.get('smooth'))
            if len(pts) < 2:
                continue
            segs = composer.satin_path(np.array(pts), min(w0, 10.0), min(w1, 10.0), density=p['density'])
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
        if rings:
            eng.fill_rings(pat, rings, angle=p['angle'], spacing=p['spacing'], stitch_len=p['len'],
                           underlay=p['underlay'], pull=p.get('pull', 0.0) + fabric_pull)
            if p.get('outline'):
                if p.get('outline_color') and p['outline_color'] != o['color']:
                    pat.set_color(p['outline_color'])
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


def build(objs, merge_colors=False, fabric_pull=0.0, travel_max=3.0, hop_max=0.0):
    """كل الكائنات الظاهرة ← Pattern. merge_colors: تجميع الكائنات حسب اللون (قص وتغيير ألوان أقل)."""
    vis = [o for o in objs if not o.get('hidden')]
    if merge_colors:
        order = []
        for o in vis:
            if o['color'] not in order:
                order.append(o['color'])
        vis = sorted(vis, key=lambda o: order.index(o['color']))
    pat = eng.Pattern(travel_max=travel_max)
    pat.hop_max = hop_max
    for o in vis:
        pat.set_color(o['color'])
        emit(pat, o, fabric_pull)
    pat.finish()
    return pat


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
