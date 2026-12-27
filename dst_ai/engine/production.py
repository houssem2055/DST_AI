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


# ----------------------------------------------------------------------------
# تصدير متجهي SVG + ورقة العمل للورشة (HTML جاهز للطباعة)
# ----------------------------------------------------------------------------
def export_svg(pat, path=None, show_jumps=False, fabric_bg='#2B1520', stroke_mm=0.35):
    """تصدير متجهي نظيف (SVG) لكل كتلة لونية بأبعاد المليمتر الحقيقية."""
    x0, y0, x1, y1 = pat.bounds()
    m = 5.0
    W = max(10.0, (x1 - x0) + 2 * m)
    H = max(10.0, (y1 - y0) + 2 * m)
    vy = lambda y: y1 + m - y

    groups = []
    jumps = []
    by_col = {}
    for ci, run in _paths(pat):
        col = _color(pat, ci)
        d = ' '.join(('M %.2f %.2f' if k == 0 else 'L %.2f %.2f') % (x - x0 + m, vy(y)) for k, (x, y) in enumerate(run))
        by_col.setdefault((ci, col), []).append(d)

    if show_jumps:
        prev = None
        for c in pat.cmds:
            if c[0] == 'J':
                if prev is not None:
                    jumps.append('M %.2f %.2f L %.2f %.2f' % (prev[0] - x0 + m, vy(prev[1]), c[1] - x0 + m, vy(c[2])))
                prev = (c[1], c[2])
            elif c[0] == 'S':
                prev = (c[1], c[2])

    for (ci, col), ds in sorted(by_col.items()):
        groups.append('  <g id="color_%d" fill="none" stroke="%s" stroke-width="%.2f" stroke-linecap="round" stroke-linejoin="round">\n'
                      '    <path d="%s"/>\n  </g>' % (ci + 1, col, stroke_mm, ' '.join(ds)))
    jump_el = ('  <g id="jumps" fill="none" stroke="#888888" stroke-width="0.2" stroke-dasharray="1.2,1.2">\n'
               '    <path d="%s"/>\n  </g>\n' % ' '.join(jumps)) if (show_jumps and jumps) else ''
    svg = ('<svg xmlns="http://www.w3.org/2000/svg" width="%.1fmm" height="%.1fmm" viewBox="0 0 %.2f %.2f">\n'
           '  <rect width="100%%" height="100%%" fill="%s"/>\n%s%s\n</svg>\n'
           % (W, H, W, H, fabric_bg, jump_el, '\n'.join(groups)))
    if path:
        os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
        with open(path, 'w', encoding='utf-8') as f:
            f.write(svg)
    return svg


def production_worksheet(pat, path, title='DST_AI Couture Design', fabric='velvet', hoop=(200, 300),
                         price_per_1k=60.0, currency='دج'):
    """إنشاء بطاقة/ورقة إنتاج للورشة (HTML جاهزة للطباعة: المعاينة، تسلسل الخيوط، التسعير، الطارة، وفحص الماكينة)."""
    import base64
    import html as _html
    from dst_ai.engine import rules as R
    q = quote(pat, price_per_1k=price_per_1k, currency=currency)
    chk = R.check(pat, fabric=fabric)
    hot = R.density_hotspots(pat)
    fab = R.FABRICS.get(fabric, R.FABRICS['woven'])
    parts = split_hoop(pat, hoop=hoop)
    n_parts = len(parts)

    x0, y0, x1, y1 = pat.bounds()
    W_px = 760
    s = min((W_px - 40) / max(x1 - x0, 1.0), 560 / max(y1 - y0, 1.0))
    H_px = max(240, int((y1 - y0) * s + 40))
    bg_rgb = (43, 21, 32) if fabric == 'velvet' else (244, 240, 232)
    img = eng.rasterize(pat, W_px, H_px, s, W_px / 2 - (x0 + x1) / 2 * s, H_px / 2 + (y0 + y1) / 2 * s, bg=bg_rgb, width=2)
    b64 = base64.b64encode(eng.png_bytes(img)).decode('ascii')

    # جدول ترتيب الألوان مع عدد غرز كل كتلة
    block_counts = []
    ci, cur_cnt = 0, 0
    for c in pat.cmds:
        if c[0] == 'S':
            cur_cnt += 1
        elif c[0] == 'C':
            block_counts.append((_color(pat, ci), cur_cnt))
            ci += 1
            cur_cnt = 0
    if cur_cnt or not block_counts:
        block_counts.append((_color(pat, ci), cur_cnt))

    try:
        from dst_ai.design import designer as dz
        color_names = {v[0].lower(): v[1] for v in dz.COLORS.values()}
    except Exception:
        color_names = {}

    rows_html = []
    for idx, (hex_c, st_c) in enumerate(block_counts, 1):
        cname = color_names.get(hex_c.lower(), hex_c)
        mad = match_thread(hex_c, 'madeira_40')
        isa = match_thread(hex_c, 'isacord_40')
        rows_html.append(
            f'<tr><td>{idx}</td><td><span style="display:inline-block;width:16px;height:16px;border-radius:4px;'
            f'background:{_html.escape(hex_c)};border:1px solid #999;vertical-align:middle"></span></td>'
            f'<td>{_html.escape(cname)} (<code>{_html.escape(hex_c)}</code>)</td>'
            f'<td>Madeira <b>{_html.escape(mad["code"])}</b> ({_html.escape(mad["name_ar"])})</td>'
            f'<td>Isacord <b>{_html.escape(isa["code"])}</b> ({_html.escape(isa["name"])})</td>'
            f'<td>{st_c:,}</td></tr>'
        )
    issues_html = ''.join(f'<li>[{lv}] {_html.escape(msg)}</li>' for lv, msg in chk['issues'])

    doc = f"""<!DOCTYPE html>
<html lang="ar" dir="rtl">
<head>
<meta charset="utf-8">
<title>{_html.escape(title)} — ورقة الإنتاج</title>
<style>
  body {{ font-family: 'Segoe UI', Tahoma, sans-serif; background:#f8f5ef; color:#1f1a24; margin:24px; }}
  .card {{ background:#fff; border:1px solid #dfd6c5; border-radius:12px; padding:18px; margin-bottom:16px; }}
  h1,h2 {{ margin:0 0 8px 0; color:#3a1c2b; }}
  .grid {{ display:grid; grid-template-columns:repeat(4,1fr); gap:10px; margin-top:10px; }}
  .stat {{ background:#f3ede2; padding:10px; border-radius:8px; text-align:center; }}
  .stat b {{ display:block; font-size:18px; color:#7a2335; }}
  table {{ width:100%; border-collapse:collapse; margin-top:8px; }}
  th,td {{ border-bottom:1px solid #e6dfd2; padding:8px; text-align:right; }}
  th {{ background:#efe9dd; }}
  img {{ max-width:100%; border-radius:8px; border:1px solid #cfc4ae; }}
  @media print {{ body {{ background:#fff; margin:0; }} }}
</style>
</head>
<body>
  <div class="card">
    <h1>{_html.escape(title)}</h1>
    <div>ورقة تقنية للورشة — DST_AI (Fiche Technique Atelier)</div>
    <div class="grid">
      <div class="stat"><span>الأبعاد</span><b>{q['size_mm'][0] / 10:.1f} × {q['size_mm'][1] / 10:.1f} سم</b></div>
      <div class="stat"><span>عدد الغرز</span><b>{q['stitches']:,}</b></div>
      <div class="stat"><span>الوقت التقديري</span><b>{q['minutes']} د ({q['spm']} spm)</b></div>
      <div class="stat"><span>التكلفة التقديرية</span><b>{q['price']:,} {currency}</b></div>
    </div>
    <div style="margin-top:10px;font-size:13px;color:#555;">
      الخيط العلوي ≈ {q['thread_m']} م | البكرة ≈ {q['bobbin_m']} م | القصّات: {q['trims']} |
      أجزاء الطارة ({hoop[0]}×{hoop[1]} مم): <b>{n_parts}</b> | بؤر التكدّس: <b>{hot['hotspot_cells']}</b> |
      الحالة: <b>{'سليم ✔' if chk['ok'] else 'توجد أخطاء ⛔'}</b>
    </div>
  </div>
  <div class="card">
    <h2>المعاينة على القماش ({_html.escape(fab['ar'])})</h2>
    <img src="data:image/png;base64,{b64}" alt="preview">
    <p style="font-size:13px;color:#5f5867;">نصيحة الفازلين والإبرة: {_html.escape(fab['tip'])}</p>
  </div>
  <div class="card">
    <h2>تسلسل الخيوط ({len(block_counts)} مراحل)</h2>
    <table><thead><tr><th>#</th><th>اللون</th><th>الاسم / الرمز</th><th>Madeira 40</th><th>Isacord 40</th><th>الغرز</th></tr></thead>
    <tbody>{''.join(rows_html)}</tbody></table>
  </div>
  <div class="card">
    <h2>ملاحظات فحص الماكينة</h2>
    <ul>{issues_html}</ul>
  </div>
</body>
</html>"""
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, 'w', encoding='utf-8') as f:
        f.write(doc)
    return {'path': path, 'quote': q, 'hoop_parts': n_parts, 'hotspots': hot['hotspot_cells'], 'ok': chk['ok']}


# ----------------------------------------------------------------------------
# مطابقة خيوط المصانع العالمية (Madeira Classic 40 & Isacord 40)
# ----------------------------------------------------------------------------
THREAD_CHARTS = {
    'madeira_40': [
        ('1001', 'Super White', 'أبيض ناصع', (250, 250, 248)),
        ('1071', 'Cream', 'كريمي / عاجي', (243, 232, 200)),
        ('1000', 'Black', 'أسود فاحم', (18, 18, 22)),
        ('1010', 'Silver Pearl', 'فضي معدني', (184, 188, 196)),
        ('1011', 'Pewter Grey', 'رمادي رصاصي', (115, 120, 130)),
        ('1024', 'Canary Gold', 'ذهبي مشرق', (230, 188, 45)),
        ('1025', 'Gold Amber', 'ذهبي ملكي', (201, 162, 39)),
        ('1070', 'Antique Gold', 'ذهبي عتيق (مجبود)', (175, 134, 34)),
        ('1128', 'Copper Bronze', 'نحاسي برونزي', (178, 102, 52)),
        ('1137', 'Saffron Orange', 'برتقالي زعفراني', (234, 88, 12)),
        ('1147', 'Christmas Red', 'أحمر قاني', (185, 28, 28)),
        ('1181', 'Deep Burgundy', 'عنابي داكن', (122, 35, 53)),
        ('1119', 'Coral Rose', 'وردي مرجاني', (219, 90, 140)),
        ('1309', 'Fuchsia Bloom', 'فوشيا', (190, 24, 93)),
        ('1311', 'Royal Purple', 'بنفسجي ملكي', (126, 34, 206)),
        ('1043', 'Midnight Navy', 'كحلي ليلي', (25, 38, 92)),
        ('1169', 'Sapphire Blue', 'أزرق ياقوتي', (29, 78, 216)),
        ('1094', 'Turquoise', 'فيروزي', (14, 165, 233)),
        ('1251', 'Emerald Green', 'أخضر زمردي', (21, 128, 61)),
        ('1082', 'Olive Leaf', 'أخضر زيتوني', (101, 128, 46)),
        ('1129', 'Chocolate Velvet', 'بني شوكولاتة', (84, 52, 36)),
    ],
    'isacord_40': [
        ('0015', 'White', 'أبيض', (250, 250, 248)),
        ('0101', 'Ivory Champagne', 'شامبانيا عاجي', (240, 228, 198)),
        ('0020', 'Black', 'أسود', (18, 18, 22)),
        ('0150', 'Mystic Silver', 'فضي معدني', (184, 188, 196)),
        ('0131', 'Smoke Grey', 'رمادي دخاني', (115, 120, 130)),
        ('0600', 'Citrus Gold', 'ذهبي فاتح', (230, 188, 45)),
        ('0704', 'Gold', 'ذهبي أصيل', (201, 162, 39)),
        ('0811', 'Harvest Gold', 'ذهبي عتيق', (175, 134, 34)),
        ('1102', 'Bronze Copper', 'نحاسي', (178, 102, 52)),
        ('1300', 'Tangerine', 'برتقالي', (234, 88, 12)),
        ('1902', 'Poinsettia Red', 'أحمر كلاسيكي', (185, 28, 28)),
        ('2222', 'Garnet Bordeaux', 'عنابي عاصمي', (122, 35, 53)),
        ('2530', 'Rose Pink', 'وردي', (219, 90, 140)),
        ('2520', 'Magenta', 'فوشيا', (190, 24, 93)),
        ('2900', 'Grape Violet', 'بنفسجي', (126, 34, 206)),
        ('3554', 'Navy Dark', 'كحلي', (25, 38, 92)),
        ('3641', 'Royal Blue', 'أزرق ملكي', (29, 78, 216)),
        ('4116', 'Turquoise Sea', 'تركواز', (14, 165, 233)),
        ('5324', 'Emerald Pine', 'أخضر زمردي', (21, 128, 61)),
        ('5822', 'Olive Sage', 'أخضر زيتوني', (101, 128, 46)),
        ('1366', 'Espresso', 'بني داكن', (84, 52, 36)),
    ],
}


def _parse_hex(hex_color):
    h = str(hex_color or '#000000').strip().lstrip('#')
    if len(h) == 3:
        h = ''.join(ch * 2 for ch in h)
    if len(h) != 6:
        return (0, 0, 0)
    try:
        return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))
    except ValueError:
        return (0, 0, 0)


def match_thread(hex_color, chart='madeira_40'):
    """مطابقة لون مع أقرب خيط صناعي من جدول Madeira Classic 40 أو Isacord 40."""
    entries = THREAD_CHARTS.get(chart, THREAD_CHARTS['madeira_40'])
    r, g, b = _parse_hex(hex_color)
    best, best_d = entries[0], float('inf')
    for entry in entries:
        tr, tg, tb = entry[3]
        d = math.sqrt(2.0 * (r - tr) ** 2 + 4.0 * (g - tg) ** 2 + 3.0 * (b - tb) ** 2)
        if d < best_d:
            best_d, best = d, entry
    code, name_en, name_ar, rgb = best
    return {
        'chart': chart,
        'code': code,
        'name': name_en,
        'name_ar': name_ar,
        'thread_hex': '#%02X%02X%02X' % rgb,
        'input_hex': hex_color,
        'distance': round(best_d, 2),
    }


def palette_thread_table(pat):
    """جدول مراحل الألوان مع عدد الغرز ومطابقة Madeira 40 و Isacord 40."""
    stops = []
    ci, cnt = 0, 0
    for c in pat.cmds:
        if c[0] == 'S':
            cnt += 1
        elif c[0] == 'C':
            stops.append((ci, _color(pat, ci), cnt))
            ci += 1
            cnt = 0
    if cnt or not stops:
        stops.append((ci, _color(pat, ci), cnt))
    out = []
    for idx, (_, hx, st) in enumerate(stops, 1):
        out.append({
            'stop': idx,
            'hex': hx,
            'stitches': st,
            'madeira_40': match_thread(hx, 'madeira_40'),
            'isacord_40': match_thread(hx, 'isacord_40'),
        })
    return out


# ----------------------------------------------------------------------------
# تحويل التصميم مع حماية كثافة الغرز (Transform + Recolor)
# ----------------------------------------------------------------------------
def transform_pattern(pat, scale=1.0, rotate_deg=0.0, mirror_x=False, mirror_y=False,
                      center=True, recolor=None, fabric='velvet'):
    """تحويل هندسي للتصميم (تكبير/تصغير/تدوير/مرآة/إعادة تلوين) مع تقسيم الغرز الطويلة وحذف المجهرية."""
    from dst_ai.engine import rules as R
    x0, y0, x1, y1 = pat.bounds()
    cx, cy = (x0 + x1) / 2.0, (y0 + y1) / 2.0
    ang = math.radians(rotate_deg)
    ca, sa = math.cos(ang), math.sin(ang)
    sx_sgn = -1.0 if mirror_x else 1.0
    sy_sgn = -1.0 if mirror_y else 1.0

    def _pt(x, y):
        dx = (x - cx) * sx_sgn * scale
        dy = (y - cy) * sy_sgn * scale
        rx = dx * ca - dy * sa
        ry = dx * sa + dy * ca
        return (rx, ry) if center else (rx + cx, ry + cy)

    colors = list(pat.colors or ['#C9A227'])
    if isinstance(recolor, dict):
        rmap = {k.lower(): v for k, v in recolor.items()}
        colors = [rmap.get(c.lower(), c) for c in colors]
    elif isinstance(recolor, (list, tuple)) and recolor:
        colors = [recolor[i % len(recolor)] for i in range(max(len(colors), 1))]

    max_st = min(getattr(pat, 'max_stitch', 7.0), 7.0)
    out = eng.Pattern(travel_max=getattr(pat, 'travel_max', 7.0), max_stitch=max_st)
    out.colors = colors
    if getattr(pat, 'bg', None):
        out.bg = pat.bg
    out.hop_max = getattr(pat, 'hop_max', 3.5)

    ci = 0
    for cmd in pat.cmds:
        k = cmd[0]
        if k == 'S':
            nx, ny = _pt(cmd[1], cmd[2])
            if out.pos is None:
                out._raw('S', nx, ny)
            else:
                out.stitch(nx, ny)
        elif k == 'J':
            nx, ny = _pt(cmd[1], cmd[2])
            out.cmds.append(('J', nx, ny))
            out.pos = (nx, ny)
            out.need_tie_in = True
        elif k == 'T':
            out.cmds.append(('T',))
        elif k == 'C':
            ci += 1
            out.cmds.append(('C',))
            out.need_tie_in = True
        elif k == 'E':
            break
    out.finish()

    fixed = R.autofix(out, min_stitch=0.35)
    splits = 0
    if scale > 1.15:
        splits = R.satin_auto_split(out, max_satin_mm=7.5)
        fixed += R.autofix(out, min_stitch=0.35)
    chk = R.check(out, fabric=fabric)
    nx0, ny0, nx1, ny1 = out.bounds()
    return out, {
        'scale': scale,
        'rotate_deg': rotate_deg,
        'mirror_x': bool(mirror_x),
        'mirror_y': bool(mirror_y),
        'stitches_before': pat.stitch_count(),
        'stitches_after': out.stitch_count(),
        'autofixed': fixed,
        'satin_splits': splits,
        'size_mm': (round(nx1 - nx0, 1), round(ny1 - ny0, 1)),
        'machine_ok': chk['ok'],
    }


# ----------------------------------------------------------------------------
# قارئ موحّد + محوّل دفعات الصيغ (DST / PES / JEF / EXP / VP3 / EMB / SVG / PNG / HTML)
# ----------------------------------------------------------------------------
SUPPORTED_INPUT_EXTS = ('.dst', '.pes', '.jef', '.exp', '.vp3', '.pec', '.xxx', '.dsb', '.emb')


def load_any_pattern(path):
    """قراءة أي ملف تطريز مدعوم (DST, PES, JEF, EXP, VP3, PEC, XXX, DSB, EMB) وإرجاع Pattern موحّد."""
    ext = os.path.splitext(path)[1].lower()
    if ext == '.dst':
        return eng.read_dst_fast(path)
    if ext == '.emb':
        from dst_ai.engine import wilcom
        if not wilcom.available():
            raise RuntimeError('قراءة EMB تتطلب محرك Wilcom المثبّت محلياً على ويندوز')
        return wilcom.load(path)
    import pyembroidery as pe
    ep = pe.read(path)
    if ep is None:
        raise IOError('تعذّرت قراءة ملف التطريز: %s' % path)
    p = eng.Pattern()
    pal = ['#C9A227', '#B91C1C', '#1D4ED8', '#15803D', '#7E22CE', '#111111']
    cols = []
    for th in getattr(ep, 'threadlist', None) or []:
        hx = None
        if hasattr(th, 'hex_color'):
            try:
                hx = th.hex_color()
            except Exception:
                hx = None
        if not hx and getattr(th, 'color', None) is not None:
            try:
                hx = '#%06X' % (int(th.color) & 0xFFFFFF)
            except Exception:
                hx = None
        cols.append(hx or pal[len(cols) % len(pal)])
    cmds = []
    ci = 0
    for s in ep.stitches:
        x, y, cmd = float(s[0]) / 10.0, -float(s[1]) / 10.0, int(s[2]) & pe.COMMAND_MASK
        if cmd == pe.END:
            break
        elif cmd == pe.COLOR_CHANGE:
            cmds.append(('C',))
            ci += 1
        elif cmd == pe.TRIM:
            cmds.append(('T',))
        elif cmd == pe.JUMP:
            cmds.append(('J', x, y))
        elif cmd in (pe.STITCH, pe.SEQUIN_EJECT):
            cmds.append(('S', x, y))
    cmds.append(('E',))
    p.cmds = cmds
    while len(cols) < ci + 1:
        cols.append(pal[len(cols) % len(pal)])
    p.colors = cols or ['#C9A227']
    return p


def batch_convert(inputs, out_dir, formats=('dst',), recursive=False, auto_repair=False,
                  fabric='velvet', overwrite=False):
    """تحويل دفعة ملفات تطريز من أي صيغة مدعومة إلى الصيغ المطلوبة (dst, pes, jef, exp, vp3, pec, emb, svg, png, html)."""
    from dst_ai.engine import precision, rules as R, wilcom
    if isinstance(inputs, (str, bytes, os.PathLike)):
        in_list = [str(inputs)]
    else:
        in_list = [str(p) for p in inputs]
    files = []
    for item in in_list:
        if os.path.isfile(item):
            files.append(item)
        elif os.path.isdir(item):
            if recursive:
                for root, _, fns in os.walk(item):
                    for fn in sorted(fns):
                        if os.path.splitext(fn)[1].lower() in SUPPORTED_INPUT_EXTS:
                            files.append(os.path.join(root, fn))
            else:
                for fn in sorted(os.listdir(item)):
                    fp = os.path.join(item, fn)
                    if os.path.isfile(fp) and os.path.splitext(fn)[1].lower() in SUPPORTED_INPUT_EXTS:
                        files.append(fp)

    os.makedirs(out_dir, exist_ok=True)
    fmts = [f.lower().lstrip('.') for f in formats]
    converted, errors = [], []
    for src in files:
        stem = os.path.splitext(os.path.basename(src))[0]
        try:
            pat = load_any_pattern(src)
            if auto_repair:
                R.auto_repair_all(pat, fabric=fabric)
            outputs = {}
            for fmt in fmts:
                dest = os.path.join(out_dir, '%s.%s' % (stem, fmt))
                if os.path.exists(dest) and not overwrite:
                    idx = 1
                    while os.path.exists(os.path.join(out_dir, '%s_%d.%s' % (stem, idx, fmt))):
                        idx += 1
                    dest = os.path.join(out_dir, '%s_%d.%s' % (stem, idx, fmt))
                if fmt == 'dst':
                    eng.write_dst(pat, dest, label=stem[:16].upper())
                    pr = precision.verify_safe(pat, dest)
                    if pr.get('ok') is False:
                        raise IOError(pr.get('message', 'DST precision verification failed'))
                elif fmt in ('pes', 'jef', 'exp', 'vp3', 'pec'):
                    eng.write_other_format(pat, dest)
                    pr = precision.verify_safe(pat, dest)
                    if pr.get('ok') is False:
                        raise IOError(pr.get('message', 'Format precision verification failed'))
                elif fmt == 'emb':
                    if not wilcom.available():
                        errors.append({'file': src, 'format': fmt, 'error': 'Wilcom not available on this host'})
                        continue
                    r = wilcom.save_emb(pat, dest, label=stem[:16].upper())
                    if not r.get('ok'):
                        raise IOError(r.get('error') or 'Wilcom save_emb failed')
                elif fmt == 'svg':
                    export_svg(pat, dest)
                elif fmt == 'png':
                    x0, y0, x1, y1 = pat.bounds()
                    eng.render_png(pat, dest, px_per_mm=min(6, 1600 / max(x1 - x0, y1 - y0, 1)))
                elif fmt == 'html':
                    production_worksheet(pat, dest, title=stem, fabric=fabric)
                else:
                    raise ValueError('صيغة تصدير غير مدعومة: %s' % fmt)
                outputs[fmt] = os.path.abspath(dest)
            converted.append({'source': os.path.abspath(src), 'stitches': pat.stitch_count(), 'outputs': outputs})
        except Exception as ex:
            errors.append({'file': src, 'error': str(ex)})
    return {
        'ok': len(errors) == 0 and (len(converted) > 0 or len(files) == 0),
        'total_inputs': len(files),
        'converted_count': len(converted),
        'error_count': len(errors),
        'out_dir': os.path.abspath(out_dir),
        'converted': converted,
        'errors': errors,
    }
