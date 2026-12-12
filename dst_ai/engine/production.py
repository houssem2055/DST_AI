# -*- coding: utf-8 -*-
"""
أدوات الورشة (الخطوة 7 من خطة المستخدم):

  split_hoop(pat, hoop)        تقسيم تصميم أكبر من الطارة إلى أجزاء + علامات مطابقة «+» مشتركة بين الأجزاء
  add_basting(pat)             غرزة تثبيت طويلة حول القطعة + علامة «+» في المركز، في أول الملف (لون مستقل)
  quote(pat, ...)              السعر والوقت وطول الخيط
  mockup(pat, path, fabric)    صورة عرض واقعية فوق لون القماش (قطيفة عنابية، كحلية، سوداء...)
  record_feedback / feedback   تقييم الورشة (قبول / رفض) محفوظ محلياً في cache/workshop_feedback.jsonl
"""
import datetime
import json
import math
import os

import numpy as np

from dst_ai import ROOT
from dst_ai.engine import embroidery_engine as eng

FEEDBACK_PATH = os.path.join(ROOT, 'cache', 'workshop_feedback.jsonl')
MARK_COLOR = '#FF00FF'
BASTE_COLOR = '#D0D0D0'
FABRIC_COLORS = {      # لون القماش للمعاينة
    'قطيفة عنابية': (104, 18, 38), 'قطيفة كحلية': (22, 30, 72), 'قطيفة سوداء': (20, 20, 22),
    'قطيفة خضراء زمردية': (8, 78, 60), 'قطيفة بنفسجية': (70, 28, 92), 'قطيفة حمراء': (150, 16, 28),
    'ساتان أبيض': (240, 236, 228), 'ساتان بيج': (222, 204, 170), 'قطن أبيض': (236, 230, 218),
}


# ----------------------------------------------------------------------------
# مسارات الغرز
# ----------------------------------------------------------------------------
def _paths(pat):
    """[(لون، [مسار غرز متصل])] بالترتيب: كل مسار = نقاط تُطرّز دون قفز/قص."""
    out = []
    ci = 0
    cur = []
    for c in pat.cmds:
        k = c[0]
        if k == 'S':
            cur.append((c[1], c[2]))
        else:
            if len(cur) > 1:
                out.append((ci, cur))
            cur = [(c[1], c[2])] if k == 'J' else []
            if k == 'C':
                ci += 1
    if len(cur) > 1:
        out.append((ci, cur))
    return out


def _color(pat, ci):
    return pat.colors[min(ci, len(pat.colors) - 1)] if pat.colors else '#000000'


def _cross(p, x, y, s=4.0):
    p.move_to(x - s, y)
    p.stitch(x + s, y)
    p.move_to(x, y - s, allow_travel=False)
    p.stitch(x, y + s)


# ----------------------------------------------------------------------------
# التقسيم حسب الطارة
# ----------------------------------------------------------------------------
def split_hoop(pat, hoop=(200, 300), margin=10.0, allow=25.0, marks=True):
    """يرجع [(Pattern, (cx, cy) مركز الجزء في التصميم الأصلي، (i, j))].
    الشبكة: خلية = الطارة − الهامش − السماحية. كل مسار غرز يذهب كاملاً للخلية التي فيها مركزه
    (لا تُقطع وردة) ما دام يتجاوزها بأقل من allow؛ المسارات الأطول (حاشية طويلة) فقط تُقطع عند حد الخلية.
    علامات «+» عند زوايا كل خلية بنفس الإحداثيات العامة → الأجزاء المتجاورة تتطابق بالمليمتر."""
    x0, y0, x1, y1 = pat.bounds()
    W, H = x1 - x0, y1 - y0
    hw, hh = hoop
    if (W > hw - 2 * margin or H > hh - 2 * margin) and (W <= hh - 2 * margin and H <= hw - 2 * margin):
        hw, hh = hh, hw                                   # الطارة مدارة تكفي
    cw, ch = hw - 2 * margin - 2 * allow, hh - 2 * margin - 2 * allow
    if cw <= 10 or ch <= 10:
        raise ValueError('الطارة صغيرة جداً')
    if W <= hw - 2 * margin and H <= hh - 2 * margin:
        return [(pat, ((x0 + x1) / 2, (y0 + y1) / 2), (0, 0))]
    nx, ny = max(1, math.ceil(W / cw)), max(1, math.ceil(H / ch))
    cw, ch = W / nx, H / ny                               # خلايا متساوية
    cells = {}
    for ci, path in _paths(pat):
        P = np.array(path)
        mx, my = P.mean(0)
        i = min(nx - 1, max(0, int((mx - x0) // cw)))
        j = min(ny - 1, max(0, int((my - y0) // ch)))
        lx, ly = x0 + i * cw - allow, y0 + j * ch - allow
        if P[:, 0].min() >= lx and P[:, 0].max() <= lx + cw + 2 * allow and \
                P[:, 1].min() >= ly and P[:, 1].max() <= ly + ch + 2 * allow:
            cells.setdefault((i, j), []).append((ci, path, False))
            continue
        run, key = [], None                              # مسار طويل: يُقطع عند حدود الخلايا
        for q in path:
            k = (min(nx - 1, max(0, int((q[0] - x0) // cw))), min(ny - 1, max(0, int((q[1] - y0) // ch))))
            if key is not None and k != key:
                run.append(q)                             # تداخل غرزة واحدة: لا فراغ عند الوصلة
                if len(run) > 1:
                    cells.setdefault(key, []).append((ci, run, True))
                run = [run[-2]] if len(run) > 1 else []
            key = k
            run.append(q)
        if len(run) > 1:
            cells.setdefault(key, []).append((ci, run, True))
    out = []
    for j in range(ny):
        for i in range(nx):
            items = cells.get((i, j))
            if not items:
                continue
            cx, cy = x0 + (i + 0.5) * cw, y0 + (j + 0.5) * ch
            p = eng.Pattern(travel_max=pat.travel_max, max_stitch=pat.max_stitch)
            if marks:
                p.set_color(MARK_COLOR)
                for ax in (x0 + i * cw, x0 + (i + 1) * cw):
                    for ay in (y0 + j * ch, y0 + (j + 1) * ch):
                        _cross(p, ax - cx, ay - cy)
            for ci, path, cut in items:
                p.set_color(_color(pat, ci))
                sx, sy = path[0][0] - cx, path[0][1] - cy
                if cut:                                   # مسار قُطع عند حد الخلية: غرز ربط جديدة
                    p.move_to(sx, sy)
                    for q in path[1:]:
                        p.stitch(q[0] - cx, q[1] - cy)
                    continue
                # مسار كامل: غرز الربط الأصلية موجودة فيه ← نسخه كما هو (قص + قفزة إن لزم)
                if p.pos is None or eng.dist(p.pos, (sx, sy)) > 0.05:
                    if p.pos is not None and p.cmds[-1][0] not in ('T', 'C'):
                        p.cmds.append(('T',))             # غرز الإغلاق الأصلية في آخر المسار السابق
                    p.cmds.append(('J', sx, sy))
                    p.pos = (sx, sy)
                for q in path[1:]:
                    p._raw('S', q[0] - cx, q[1] - cy)
                p.need_tie_in = False
            p.finish()
            out.append((p, (cx, cy), (i, j)))
    return out


def save_parts(parts, out_dir, stem='part', ext='.dst'):
    """يحفظ part_1.dst ... ويرجع المسارات. (الصيغ الأخرى عبر write_other_format)."""
    os.makedirs(out_dir, exist_ok=True)
    paths = []
    for n, (p, c, ij) in enumerate(parts, 1):
        path = os.path.join(out_dir, '%s_%d%s' % (stem, n, ext))
        if ext.lower() == '.dst':
            eng.write_dst(p, path, label='%s%d' % (stem[:5].upper(), n))
        else:
            eng.write_other_format(p, path)
        paths.append(path)
    return paths


# ----------------------------------------------------------------------------
# غرزة التثبيت وعلامة المركز
# ----------------------------------------------------------------------------
def add_basting(pat, margin=6.0, stitch=7.0, center=True):
    """نسخة جديدة من التصميم تبدأ بلون تثبيت: مستطيل غرز طويلة (6–8 مم) حول القطعة + «+» في المركز.
    تُنزع بعد التطريز. القطيفة والساتان لا تنزلق داخل الطارة."""
    x0, y0, x1, y1 = pat.bounds()
    b = eng.Pattern(travel_max=pat.travel_max, max_stitch=stitch)
    b.set_color(BASTE_COLOR)
    if center:
        _cross(b, (x0 + x1) / 2, (y0 + y1) / 2, 5.0)
    box = [(x0 - margin, y0 - margin), (x1 + margin, y0 - margin), (x1 + margin, y1 + margin), (x0 - margin, y1 + margin)]
    b.move_to(*box[0], allow_travel=False)
    for q in box[1:] + box[:1]:
        b.stitch(*q)
    b._tie_off()
    out = eng.Pattern(travel_max=pat.travel_max, max_stitch=pat.max_stitch)
    out.colors = [BASTE_COLOR] + list(pat.colors)
    out.cmds = b.cmds + [('T',), ('C',)] + list(pat.cmds)
    out.pos = pat.pos
    return out


# ----------------------------------------------------------------------------
# التسعير والمعاينة
# ----------------------------------------------------------------------------
def thread_length_m(pat):
    """طول الخيط العلوي التقريبي (م): طول الغرز × 1.25 (الخيط يلتف حول القماش) + 0.15 م لكل قص."""
    K, X, Y = eng.cmd_arrays(pat)
    mv = K <= 1
    Xs, Ys, Ks = X[mv], Y[mv], K[mv]
    seg = np.hypot(np.diff(Xs), np.diff(Ys))
    stitched = seg[Ks[1:] == 0].sum()
    trims = sum(1 for c in pat.cmds if c[0] == 'T')
    return float(stitched * 1.25 / 1000.0 + trims * 0.15)


def quote(pat, price_per_1k=60.0, thread_cost_m=0.5, spm=800, minute_cost=0.0, currency='دج'):
    """السعر = (الغرز ÷ 1000) × سعر الألف + الخيط (م) × سعر المتر + الدقائق × سعر الدقيقة."""
    n = pat.stitch_count()
    trims = sum(1 for c in pat.cmds if c[0] == 'T')
    changes = max(0, len(pat.colors) - 1)
    minutes = n / float(spm) + changes * 0.5 + trims * 0.07
    thread = thread_length_m(pat)
    price = n / 1000.0 * price_per_1k + thread * thread_cost_m + minutes * minute_cost
    x0, y0, x1, y1 = pat.bounds()
    return {'stitches': n, 'colors': len(pat.colors), 'trims': trims, 'minutes': round(minutes, 1),
            'thread_m': round(thread, 1), 'bobbin_m': round(thread / 3.0, 1), 'size_mm': (round(x1 - x0), round(y1 - y0)),
            'price': round(price), 'currency': currency, 'price_per_1k': price_per_1k, 'spm': spm}


def quote_text(q):
    return ('%s غرزة · %d لون · %d قص · %d×%d مم\nالوقت ≈ %s دقيقة بسرعة %d غرزة/د · الخيط ≈ %s م (+ %s م بكرة)\n'
            'السعر ≈ %s %s  (%s %s لكل 1000 غرزة)') % (
        format(q['stitches'], ','), q['colors'], q['trims'], q['size_mm'][0], q['size_mm'][1], q['minutes'], q['spm'],
        q['thread_m'], q['bobbin_m'], format(q['price'], ','), q['currency'], q['price_per_1k'], q['currency'])


def mockup(pat, path=None, fabric='قطيفة عنابية', px_per_mm=8, card=None):
    """صورة واقعية للزبونة فوق لون القماش. card: نص (مثلاً quote_text) يُكتب أسفل الصورة."""
    from dst_ai.design import manual as M
    rgb = FABRIC_COLORS.get(fabric, fabric if isinstance(fabric, tuple) else (104, 18, 38))
    im = M.true_view(pat, None, px_per_mm=px_per_mm, fabric_rgb=rgb)
    if card:
        from PIL import Image, ImageDraw, ImageFont
        lines = str(card).split('\n')
        try:
            font = ImageFont.truetype('arial.ttf', 18)
        except OSError:
            font = ImageFont.load_default()
        h = 16 + 26 * len(lines)
        out = Image.new('RGB', (im.width, im.height + h), (250, 248, 244))
        out.paste(im, (0, 0))
        d = ImageDraw.Draw(out)
        for k, ln in enumerate(lines):
            d.text((12, im.height + 8 + 26 * k), ln, fill=(40, 40, 40), font=font)
        im = out
    if path:
        im.save(path)
    return im


# ----------------------------------------------------------------------------
# تقييم الورشة (Human-in-the-Loop)
# ----------------------------------------------------------------------------
def record_feedback(verdict, meta=None, motifs=None, path=None):
    """verdict: 'approve' أو 'reject'. meta: (الطلب، اللباس، البذرة...). motifs: [(النوع، pieces)] لزخارف مولّدة
    تُحفظ خصائصها فيرجّح الحَكَم ما يشبه المقبول ويستبعد ما يشبه المرفوض (بدون إعادة تدريب)."""
    if verdict not in ('approve', 'reject'):
        raise ValueError(verdict)
    path = path or FEEDBACK_PATH
    os.makedirs(os.path.dirname(path), exist_ok=True)
    rec = {'t': datetime.datetime.now().isoformat(timespec='seconds'), 'verdict': verdict, 'meta': meta or {}}
    if motifs:
        from dst_ai.ai import motif_judge as J
        feats = []
        for kind, pieces in motifs:
            f = J.features(pieces)
            if f is not None and np.isfinite(f).all():
                feats.append({'kind': kind, 'f': [round(float(v), 5) for v in f]})
        rec['motifs'] = feats
    with open(path, 'a', encoding='utf-8') as fh:
        fh.write(json.dumps(rec, ensure_ascii=False) + '\n')
    return rec


def feedback(path=None):
    path = path or FEEDBACK_PATH
    if not os.path.exists(path):
        return []
    out = []
    with open(path, encoding='utf-8') as fh:
        for ln in fh:
            try:
                out.append(json.loads(ln))
            except ValueError:
                pass
    return out


def feedback_summary(path=None):
    fb = feedback(path)
    return {'approve': sum(1 for r in fb if r['verdict'] == 'approve'),
            'reject': sum(1 for r in fb if r['verdict'] == 'reject'), 'total': len(fb)}
