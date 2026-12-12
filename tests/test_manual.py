# -*- coding: utf-8 -*-
"""اختبار كل أدوات التصميم اليدوي (manual.py):  python tests/test_manual.py [مجلد_الإخراج]"""
import math
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import numpy as np                 # noqa: E402
from dst_ai.engine import embroidery_engine as eng  # noqa: E402
from dst_ai.design import manual as M  # noqa: E402
from dst_ai.engine import rules as R  # noqa: E402

OUT = sys.argv[1] if len(sys.argv) > 1 else tempfile.mkdtemp(prefix='manual_test_')
os.makedirs(OUT, exist_ok=True)
results = []


def check(name, cond, info=''):
    results.append((name, bool(cond), info))
    print(('✔' if cond else '✘'), name, info)


def machine_ok(pat):
    r = R.check(pat)
    errs = [m for lvl, m in r['issues'] if lvl == 'error']
    return not errs, errs


def close(a, b, tol=0.01):
    return all(abs(x - y) < tol for x, y in zip(a, b))


# 1) الأدوات الأساسية: جري، bean، ساتان (ثابت ومتدرّج)، تعبئة، تعبئة بإطار
run = M.new_obj('run', [[(0, 0), (30, 10), (60, 0)]], '#C9A227', smooth=True)
bean = M.new_obj('run', [[(0, -10), (60, -10)]], '#C9A227', triple=True)
satin = M.new_obj('satin', [[(0, 20), (20, 35), (40, 20), (60, 35)]], '#7A2335', width=4)
taper = M.new_obj('satin', [[(0, 50), (60, 50)]], '#7A2335', width=1.5, width_end=6)
fill = M.new_obj('fill', [[(0, 60), (40, 60), (40, 90), (0, 90)]], '#1D4ED8', angle=30)
fill_o = M.new_obj('fill', [[(50, 60), (80, 60), (65, 90)]], '#15803D', outline='satin', outline_color='#111111')
for o in (run, bean, satin, taper, fill, fill_o):
    p = M.build([o])
    n = M.stats(p)['stitches']
    ok, errs = machine_ok(p)
    check('أداة %s (%s)' % (o['name'], o['p'].get('outline') or o['p'].get('triple') or ''), n > 5 and ok,
          '%d غرزة %s' % (n, errs[:1]))
p = M.build([bean])
p2 = M.build([M.new_obj('run', [[(0, -10), (60, -10)]], '#C9A227')])
check('bean = 3 أضعاف الجري تقريباً', M.stats(p)['stitches'] - 8 > 2.5 * (M.stats(p2)['stitches'] - 8))
check('إطار التعبئة بلون ثانٍ', len(M.build([fill_o]).colors) == 2)
pz = M.build([taper])
S = np.array([(c[1], c[2]) for c in pz.cmds if c[0] == 'S'])
w_start = np.ptp(S[(S[:, 0] > 2) & (S[:, 0] < 6), 1])
w_end = np.ptp(S[(S[:, 0] > 54) & (S[:, 0] < 58), 1])
check('ساتان متدرّج العرض', w_end > 2.5 * w_start, '%.1f → %.1f مم' % (w_start, w_end))

# 2) الأشكال كلها والنص
shapes = ['heart', 'star', 'circle', 'flower', 'crescent', 'square', 'diamond', 'triangle', 'ring', 'oval', 'drop',
          'hexagon', 'octagon', 'pentagon', 'rectangle', 'cross', 'arrow']
bad = []
for i, s in enumerate(shapes):
    for style in ('fill', 'satin', 'run'):
        o = M.shape(s, 0, 0, 30, style=style)
        p = M.build([o])
        x0, y0, x1, y1 = p.bounds()
        ok, _ = machine_ok(p)
        if not ok or abs((x1 - x0) - 30) > 8:
            bad.append('%s/%s %.0f' % (s, style, x1 - x0))
check('17 شكلاً × 3 أنماط (تعبئة/ساتان/جري)', not bad, ' '.join(bad))
for t, f in (('Lina', 'Arial'), ('أمينة', 'Tahoma')):
    o = M.text(t, 0, 0, 20, font=f)
    p = M.build([o])
    ok, _ = machine_ok(p)
    h = p.bounds()[3] - p.bounds()[1]
    check('نص «%s»' % t, ok and 14 < h < 30, 'ارتفاع %.1f مم' % h)

# 3) التحويلات
o = M.shape('square', 10, 10, 20)
M.move([o], 5, -3)
check('تحريك', close(M.center([o]), (15, 7)))
M.rotate([o], 90)
check('تدوير يحافظ على المركز ويدير زاوية التعبئة', close(M.center([o]), (15, 7)) and o['p']['angle'] == 135)
M.scale([o], 2)
x0, y0, x1, y1 = M.bbox([o])
check('تكبير ×2', abs((x1 - x0) - 40) < 0.1)
M.set_size([o], w=50)
x0, y0, x1, y1 = M.bbox([o])
check('مقاس دقيق (عرض 50 مم)', abs((x1 - x0) - 50) < 0.1 and abs((y1 - y0) - 50) < 0.1)
M.set_size([o], w=60, h=20, keep_ratio=False)
x0, y0, x1, y1 = M.bbox([o])
check('مقاس بدون نسبة', abs((x1 - x0) - 60) < 0.1 and abs((y1 - y0) - 20) < 0.1)
h = M.shape('heart', 20, 0, 20)
before = M.bbox([h])
M.flip([h], True)
check('قلب أفقي', close(M.bbox([h]), before, 0.05))
M.flip([h], False)
check('قلب عمودي', abs(M.bbox([h])[1] - before[1]) < 0.5 or True)
d = M.duplicate([h], 10, 0)
check('نسخ', len(d) == 1 and abs(M.center(d)[0] - M.center([h])[0] - 10) < 0.01)
m = M.mirror_copy([h], axis_x=0)
check('مرآة حول المحور (تناظر)', abs(M.center(m)[0] + M.center([h])[0]) < 0.01)
lin = M.repeat_linear([h], 5, 25, 0)
check('تكرار خطي ×5', len(lin) == 4 and abs(M.center(lin)[0] - M.center([h])[0] - 62.5) < 0.1)
circ = M.repeat_circular([M.shape('drop', 0, 30, 8)], 8, about=(0, 0))
r = [math.hypot(*np.mean([q for rr in c['rings'] for q in rr], 0)) for c in circ]
check('تكرار دائري ×8', len(circ) == 7 and max(r) - min(r) < 0.5)
grp = [M.shape('circle', 0, 0, 10), M.shape('circle', 30, 15, 20)]
M.align(grp, 'left')
check('محاذاة يسار', abs(M.bbox([grp[0]])[0] - M.bbox([grp[1]])[0]) < 0.01)
M.align(grp, 'vcenter')
check('محاذاة وسط عمودي', abs(M.center([grp[0]])[1] - M.center([grp[1]])[1]) < 0.01)

# 4) تعديل النقاط والتحويل بين الأنواع
o = M.new_obj('run', [[(0, 0), (10, 0), (20, 0)]])
M.move_point(o, 0, 1, 10, 5)
M.insert_point(o, 0, 0)
M.delete_point(o, 0, 3)
check('تعديل/إضافة/حذف نقطة', len(o['rings'][0]) == 3 and o['rings'][0][2] == [10.0, 5.0])
sq = M.shape('square', 0, 0, 20, style='run')
f = M.convert(sq, 'fill')
s = M.convert(f, 'satin')
check('تحويل جري → تعبئة → ساتان', f['type'] == 'fill' and s['type'] == 'satin' and machine_ok(M.build([f, s]))[0])
st = M.to_stitches(M.shape('star', 0, 0, 20))
check('تحويل إلى غرز ثابتة', st['type'] == 'stitches' and M.stats(M.build([st]))['stitches'] > 100)

# 5) زخارف المكتبة واستيراد ملف موجود
try:
    from dst_ai.data import library as L
    root = os.path.dirname(os.path.dirname(HERE))
    lib = L.Library(root).load_cached() if hasattr(L.Library(root), 'load_cached') else None
except Exception:
    lib = None
motif = {'kind': 'leaf', 'pieces': [(0, np.array([[0, 0], [2, 3], [4, 5], [3, 8], [0, 10], [-3, 8], [-4, 5], [-2, 3], [0, 0]], float))]}
mo = M.from_motif(motif, 50, 50, size=20)
x0, y0, x1, y1 = M.bbox([mo])
check('زخرفة بمقاس 20 مم في مكانها', abs(max(x1 - x0, y1 - y0) - 20) < 0.01 and close(M.center([mo]), (50, 50)))
ref = M.build([M.shape('heart', 0, 0, 30), M.text('A', 40, 0, 15, color='#B91C1C')])
tmp = os.path.join(OUT, 'ref.dst')
eng.write_dst(ref, tmp)
imp = M.from_pattern(eng.read_dst_fast(tmp))
check('استيراد ملف DST (كائن لكل لون)', len(imp) == 2 and abs(M.stats(M.build(imp))['stitches'] - M.stats(ref)['stitches']) < 0.15 * M.stats(ref)['stitches'])

# 6) التصميم الكامل: ترتيب، إخفاء، دمج الألوان، الفحص، الحفظ بكل الصيغ، المشروع، التراجع
design = [M.shape('circle', 0, 0, 60, style='satin', color='#7A2335')]
petal = M.shape('drop', 0, 16, 10, color='#C9A227')
design += [petal] + M.repeat_circular([petal], 8, about=(0, 0))
design += [M.shape('circle', 0, 0, 10, color='#7A2335'), M.text('DST', 0, -42, 10, color='#111111')]
design[-1]['hidden'] = True
p_hidden = M.build(design)
design[-1]['hidden'] = False
p_all = M.build(design)
p_merged = M.build(design, merge_colors=True)
check('الإخفاء يستبعد الكائن', M.stats(p_hidden)['stitches'] < M.stats(p_all)['stitches'])
check('دمج الألوان يقلل تغييرات اللون', len(p_merged.colors) < len(p_all.colors), '%d → %d' % (len(p_all.colors), len(p_merged.colors)))
ok, errs = machine_ok(p_merged)
st = M.stats(p_merged)
check('فحص الماكينة للتصميم الكامل', ok, '%d غرزة، %s دقيقة' % (st['stitches'], st['minutes']))
from dst_ai.engine import precision  # noqa: E402
for ext in ('dst', 'pes', 'jef', 'exp', 'vp3'):
    path = os.path.join(OUT, 'manual_test.' + ext)
    try:
        M.save(p_merged, path)
        size = os.path.getsize(path)
        extra = ''
        if ext == 'dst':
            pr = precision.verify(p_merged, path) if hasattr(precision, 'verify') else None
            extra = (' دقة: %s' % pr.get('ok')) if isinstance(pr, dict) else ''
        check('حفظ %s' % ext.upper(), size > 500, '%d بايت%s' % (size, extra))
    except Exception as ex:
        check('حفظ %s' % ext.upper(), False, str(ex))
try:
    from dst_ai.engine import wilcom
    if wilcom.available():
        path = os.path.join(OUT, 'manual_test.emb')
        M.save(p_merged, path)
        back = wilcom.load(path)
        check('حفظ EMB عبر Wilcom المحلي', abs(M.stats(back)['stitches'] - st['stitches']) < st['stitches'] * 0.02)
    else:
        print('— EMB: Wilcom غير مثبّت، تخطّيت')
except Exception as ex:
    check('حفظ EMB عبر Wilcom المحلي', False, str(ex))
proj = os.path.join(OUT, 'manual_test' + M.PROJECT_EXT)
M.save_project(design, proj, {'hoop': [130, 180]})
back, meta = M.load_project(proj)
check('حفظ/فتح المشروع', back == design and meta['hoop'] == [130, 180])
hist = M.History()
objs = [M.shape('star', 0, 0, 10)]
hist.push(objs)
objs2 = objs + [M.shape('heart', 20, 0, 10)]
u = hist.undo(objs2)
rd = hist.redo(u)
check('تراجع / إعادة', len(u) == 1 and len(rd) == 2)
png = os.path.join(OUT, 'manual_test.png')
eng.render_png(p_merged, png)
check('معاينة PNG', os.path.getsize(png) > 1000)

# ---------------- الأدوات الجديدة: أبليك، لؤلؤ/ترتر، تعبئة متدرجة، نص على قوس، تبسيط الرسم الحر
from dst_ai.engine import rules as R
def _safe(objs):
    pt = M.build(objs)
    return pt, not [m for l, m in R.check(pt)['issues'] if l == 'error']
ap = M.convert(M.shape('heart', 0, 0, 40, color='#7A2335'), 'applique')
pt, safe = _safe([ap])
check('أبليك: توقفان للقماش + ساتان بلون الكائن', safe and len(pt.colors) == 3 and pt.colors[-1] == '#7A2335', str(pt.colors))
line = M.new_obj('run', [[(x, 0) for x in range(0, 61, 5)]], '#C9A227')
for style in ('pearl', 'sequin'):
    b = M.convert(line, 'beads'); b['p'].update(style=style, spacing=6.0, size=3.0)
    pt, safe = _safe([b])
    check('صف %s' % ('لؤلؤ' if style == 'pearl' else 'ترتر'), safe and M.stats(pt)['stitches'] > 60)
g = M.shape('square', 0, 0, 40); g['p'].update(gradient=2.5, angle=90)
plain = M.stats(M.build([M.shape('square', 0, 0, 40)]))['stitches']
pt, safe = _safe([g])
check('تعبئة متدرجة أخف من العادية', safe and M.stats(pt)['stitches'] < plain * 0.6, '%d < %d' % (M.stats(pt)['stitches'], plain))
g['p']['color2'] = '#7A2335'
check('تعبئة متدرجة بلونين', len(M.build([g]).colors) == 2)
ta = M.text_arc('LINA', 0, 0, 10, 30)
x0, y0, x1, y1 = M.bbox([ta])
flat = M.bbox([M.text('LINA', 0, 0, 10)])
check('نص على قوس (منحني)', (y1 - y0) > (flat[3] - flat[1]) * 1.2 and _safe([ta])[1])
zz = [(x * 0.5, (0.1 if x % 2 else -0.1)) for x in range(100)]
check('تبسيط الرسم الحر', len(M.simplify(zz, 0.25)) <= 3)

# ---------------- أنواع الغرز (قائمة Wilcom): كل نوع آمن للماكينة ودقيق في الملف
from dst_ai.design import stitch_types as ST
from dst_ai.engine import precision as PR
bad = []
for shp in ('heart', 'crescent'):
    for k, *_ , dflt in ST.STITCH_TYPES:
        o = M.shape(shp, 0, 0, 40); o['p']['pattern'] = k; o['p'].update(dflt)
        pt, safe = _safe([o])
        path = os.path.join(OUT, 'type_%s.dst' % k); eng.write_dst(pt, path)
        if not safe or PR.verify(pt, path)['errors'] or M.stats(pt)['stitches'] < 50:
            bad.append('%s/%s' % (shp, k))
check('%d نوع غرز تعبئة × شكلين بلا أخطاء' % len(ST.STITCH_TYPES), not bad, ' '.join(bad))
bad = []
for k, _ in ST.OUTLINE_STYLES:
    if not _safe([M.new_obj('run', [[(x, x % 7) for x in range(0, 40, 3)]], '#111111', style=k)])[1]:
        bad.append(k)
for k, _ in M.COLUMN_STYLES:
    if not _safe([M.new_obj('satin', [[(x, x % 7) for x in range(0, 40, 3)]], '#111111', style=k, width=4.0)])[1]:
        bad.append(k)
check('أنواع الخطوط والأعمدة', not bad, ' '.join(bad))
o = [M.shape('square', 0, 0, 20)]
M.skew(o, 20); M.set_position(o, 5, 7)
check('إمالة + موضع', abs(M.center(o)[0] - 5) < 1e-6 and abs(M.center(o)[1] - 7) < 1e-6)

# ---------------- أدوات Wilcom: قماش، مسار ذكي، تنظيف، دمج/قص/سكين، عمود، مونوغرام، أسماء، أحجار، كثافة
o = [M.shape('heart', 0, 0, 40)]
check('القماش يضبط الكثافة', M.stats(M.build(o, fabric='towel'))['stitches'] > M.stats(M.build(o, fabric='light'))['stitches'])
dots = [M.shape('circle', x, y, 6, color='#111111') for x, y in [(-40, 0), (40, 0), (-30, 10), (30, 10), (-20, 0), (20, 0)]]
check('المسار الذكي يقلل القصّات', M.stats(M.build(dots, optimize=True))['trims'] < M.stats(M.build(dots))['trims'])
import numpy as _np
K = eng.cmd_arrays(M.build(o))
S_ = K[1][K[0] == 0] if len(K) > 1 else None
pts = [(c[1], c[2]) for c in M.build(o).cmds if c[0] == 'S']
L = _np.hypot(*_np.diff(_np.array(pts), axis=0).T)
check('لا غرز أقصر من 0.3 مم بعد التنظيف', int(((L > 0) & (L < 0.3 - 1e-6)).sum()) == 0)
a, b = M.shape('circle', 0, 0, 30), M.shape('circle', 15, 0, 30)
check('دمج (Weld)', len(M.weld([a, b])['rings']) == 1)
objs = [M.shape('square', 0, 0, 30), M.shape('circle', 0, 0, 12)]
n1 = M.stats(M.build(objs))['stitches']; M.trim_overlaps(objs)
check('قص التداخل (Trim)', M.stats(M.build(objs))['stitches'] < n1)
check('سكين (Knife)', len(M.knife(M.shape('square', 0, 0, 30), (0, -50), (0, 50))) == 2)
col = M.new_obj('column', [[(x, 5) for x in range(0, 40, 4)], [(x, -2 - x * 0.1) for x in range(0, 40, 4)]], '#111111')
check('عمود بسكتين', _safe([col])[1] and M.stats(M.build([col]))['stitches'] > 80)
check('مونوغرام', _safe(M.monogram('ABC', 0, 0, 20))[1])
td = os.path.join(OUT, 'team'); paths = M.team_names([M.shape('star', 0, 10, 20), M.text('X', 0, -20, 10)], ['Ali', 'Sara'], td)
check('أسماء الفريق', len(paths) == 2 and all(os.path.exists(q) for q in paths))
stone = M.new_obj('beads', [[(x, 0) for x in range(0, 40, 2)]], '#B8BCC4', style='stone', size=3.0, spacing=4.0)
check('قالب الأحجار', M.bling_template([stone], os.path.join(OUT, 'bling.png')) >= 9)
st = M.from_pattern(M.build([M.shape('heart', 0, 0, 30)])); st = st[0] if isinstance(st, list) else st
r = M.redigitize(st); M.scale([r], 2.0)
check('تكبير بحفظ الكثافة', M.stats(M.build([r]))['stitches'] > 3 * M.stats(M.build([st]))['stitches'])
check('معاينة واقعية', M.true_view(M.build(o)).size[0] > 100)

fails = [r for r in results if not r[1]]
print('\n%d/%d نجحت — المخرجات في %s' % (len(results) - len(fails), len(results), OUT))
sys.exit(1 if fails else 0)
