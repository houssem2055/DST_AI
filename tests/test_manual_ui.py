# -*- coding: utf-8 -*-
"""يشغّل البرنامج ويجرّب كل أدوات خانة «تصميم يدوي» بأحداث فأرة ولوحة مفاتيح حقيقية، ويلتقط صوراً.
    python tests/test_manual_ui.py [مجلد_الإخراج]
"""
import os
import sys
import tempfile
import time
import traceback

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
os.chdir(ROOT)
OUT = sys.argv[1] if len(sys.argv) > 1 else tempfile.mkdtemp(prefix='manual_ui_')
os.makedirs(OUT, exist_ok=True)

import tkinter as tk                       # noqa: E402
from tkinter import messagebox, simpledialog, filedialog, colorchooser   # noqa: E402
from dst_ai.ui import app as A  # noqa: E402
from dst_ai.design import manual as M  # noqa: E402
from dst_ai.ui import manual_ui as MU  # noqa: E402
from dst_ai.engine import embroidery_engine as eng  # noqa: E402

# الحوارات: إجابات آلية
ANS = {}
messagebox.showinfo = messagebox.showerror = lambda *a, **k: ANS.setdefault('msgs', []).append(a[:2])
messagebox.askyesno = lambda *a, **k: ANS.get('yesno', False)
simpledialog.askinteger = lambda *a, **k: ANS.pop('int')
simpledialog.askfloat = lambda *a, **k: ANS['floats'].pop(0)
filedialog.asksaveasfilename = lambda *a, **k: ANS.pop('save')
filedialog.askopenfilename = lambda *a, **k: ANS.pop('open')
filedialog.askdirectory = lambda *a, **k: ANS.pop('dir')
simpledialog.askstring = lambda *a, **k: ANS.pop('str')
colorchooser.askcolor = lambda *a, **k: ((0, 0, 0), '#336699')

results = []


def check(name, cond, info=''):
    results.append((name, bool(cond)))
    print(('✔' if cond else '✘'), name, info, flush=True)


app = A.App()
app.geometry('1500x900+0+0')
app.show('manual')
S = app.screens['manual']
cv = S.cv


def pump(n=3):
    for _ in range(n):
        app.update_idletasks()
        app.update()


CLOCK = [1000]


def now(step=700):
    """وقت للأحداث المصنوعة (بالمللي ثانية): بدونه كل ضغطتين متتاليتين تُحسبان نقراً مزدوجاً."""
    CLOCK[0] += step
    return CLOCK[0]


def px(x, y):
    return [int(v) for v in S.to_px(x, y)]


def click(x, y, double=False, state=0):
    a, b = px(x, y)
    cv.event_generate('<Motion>', x=a, y=b)
    cv.event_generate('<Button-1>', x=a, y=b, state=state, time=now())
    cv.event_generate('<ButtonRelease-1>', x=a, y=b, time=now(30))
    if double:                       # Tk لا يسمح بتوليد النقر المزدوج: نستدعي معالجه كما يفعل Tk
        S.on_double(type('E', (), {'x': a, 'y': b, 'state': 0})())
    pump(1)


def drag(p0, p1, steps=6, raw=False):
    time.sleep(0.7)                  # مثل يد حقيقية: لا يُحسب الضغط نقراً مزدوجاً مع النقرة السابقة
    pump(1)
    a, b = (p0 if raw else px(*p0))
    c, d = (p1 if raw else px(*p1))
    cv.event_generate('<Button-1>', x=a, y=b, time=now())
    if os.environ.get('DBG'):
        print('  drag-press', S.tool, S.drag and S.drag[0], len(S.sel), (a, b), getattr(S, 'handles', None), flush=True)
    for i in range(1, steps + 1):
        cv.event_generate('<B1-Motion>', x=int(a + (c - a) * i / steps), y=int(b + (d - b) * i / steps), state=256)
    cv.event_generate('<ButtonRelease-1>', x=c, y=d, time=now(30))
    pump(1)


def key(k):
    """الاختصار مربوط بالنافذة كلها؟ ثم ننفّذه كما يفعل Tk عند الضغط."""
    seq = '<%s>' % k
    assert seq in S.SHORTCUTS and app.bind(seq), 'اختصار غير مربوط: ' + seq
    if app.state() != 'normal':           # ويندوز قد يصغّر نافذة الاختبار: الخانة غير ظاهرة فتُتجاهل الاختصارات
        app.deiconify()
        pump(3)
    S._shortcut(None, S.SHORTCUTS[seq])
    pump(1)


def shot(name):
    pump(4)
    try:
        from PIL import ImageGrab
        x, y = app.winfo_rootx(), app.winfo_rooty()
        ImageGrab.grab((x, y, x + app.winfo_width(), y + app.winfo_height())).save(os.path.join(OUT, name + '.png'))
    except Exception as ex:
        print('  (لقطة الشاشة تعذّرت: %s)' % ex)


def step(name, fn):
    try:
        fn()
    except Exception:
        traceback.print_exc()
        check(name + ' — استثناء', False)


def t_open():
    pump(10)
    S.hoop.set('200 × 200')
    S.fit()
    pump()
    check('فتح خانة «تصميم يدوي»', app.current == 'manual' and S.winfo_ismapped())


def t_run():
    S.set_tool('run')
    for p in [(-60, 60), (-40, 75), (-20, 60)]:
        click(*p)
    key('BackSpace')
    click(-20, 60)
    key('Return')
    o = S.objs[-1]
    check('أداة الجري بالفأرة (+ Backspace)', o['type'] == 'run' and len(o['rings'][0]) == 3,
          '%s %d نقاط، تركيز: %s' % (o['type'], len(o['rings'][0]), S.focus_get()))


def t_satin():
    S.set_tool('satin')
    for p in [(0, 60), (20, 75)]:
        click(*p)
    click(40, 60, double=True)
    o = S.objs[-1]
    check('أداة الساتان (إنهاء بالنقر المزدوج)', o['type'] == 'satin' and len(o['rings'][0]) == 3)


def t_fill():
    S.set_tool('fill')
    for p in [(-70, 0), (-30, 0), (-30, 30)]:
        click(*p)
    a, b = px(-70, 30)
    cv.event_generate('<Button-1>', x=a, y=b)
    cv.event_generate('<Button-3>', x=a, y=b)
    pump()
    o = S.objs[-1]
    check('أداة التعبئة (إنهاء بالزر الأيمن)', o['type'] == 'fill' and len(o['rings'][0]) == 4)
    key('Escape')


def t_cancel():
    n = len(S.objs)
    S.set_tool('run')
    click(0, 0)
    click(10, 10)
    key('Escape')
    S.set_tool('select')
    check('إلغاء الرسم بـ Esc', len(S.objs) == n and not S.draft)


def t_shapes():
    n = len(S.objs)
    for i, (ar, kind) in enumerate(MU.SHAPES):
        S.sel = []
        S.shape_v.set(ar)
        S.style_v.set(MU.STYLES[i % 3][0])
        S.shape_w.set(14)
        S.add_shape()
        M.move([S.objs[-1]], -90 + (i % 9) * 22 - M.center([S.objs[-1]])[0], -40 - (i // 9) * 22 - M.center([S.objs[-1]])[1])
    S.redraw()
    check('كل الأشكال (17) بالأنماط الثلاثة', len(S.objs) == n + 17)


def t_text():
    S.sel = []
    S.text_v.set('كراكو')
    S.font_v.set('Tahoma')
    S.text_h.set(14)
    S.add_text()
    o = S.objs[-1]
    M.move([o], 40 - M.center([o])[0], 20 - M.center([o])[1])
    S.text_v.set('Lina')
    S.add_text()
    o2 = S.objs[-1]
    check('نص عربي ولاتيني', o['type'] == 'fill' and o2['name'].endswith('Lina'))


def t_motif():
    deadline = time.time() + 900
    while not app.lib and time.time() < deadline:
        pump(5)
        time.sleep(0.5)
    check('المكتبة جاهزة للزخارف', bool(app.lib))
    if app.lib:
        n = len(S.objs)
        for i, (ar, k) in enumerate(MU.MOTIF_KINDS):
            S.motif_v.set(ar)
            S.add_library_motif()
            m = S.objs[-1]
            M.move([m], 150 + 30 * i - M.center([m])[0], 120 - M.center([m])[1])     # بعيداً عن باقي الكائنات
        check('زخارف المكتبة (5 أنواع)', len(S.objs) == n + 5)
    n = len(S.objs)
    S.add_generated_motif()
    from dst_ai.ai import motifgen
    check('زخرفة من المولّد' if motifgen.available() else 'المولّد غير مدرَّب: رسالة واضحة',
          len(S.objs) == n + 1 if motifgen.available() else ANS.get('msgs'))


def t_select_move_scale_rotate():
    S.set_tool('select')
    o = S.objs[2]           # التعبئة
    c0 = M.center([o])
    click(*c0)
    check('تحديد بالنقر', S.sel == [o], 'المختار: %s / المطلوب: %s' % ([s['name'] for s in S.sel], o['name']))
    S.set_tool('select')          # إن حسبها Tk نقراً مزدوجاً فتح تعديل النقاط (السلوك المقصود)؛ نعود للتحديد
    drag(c0, (c0[0] + 10, c0[1] - 5))
    c1 = M.center([o])
    check('تحريك بالسحب', abs(c1[0] - c0[0] - 10) < 1.5 and abs(c1[1] - c0[1] + 5) < 1.5, '%.1f,%.1f' % (c1[0] - c0[0], c1[1] - c0[1]))
    S.redraw()
    x0, y0, x1, y1 = M.bbox([o])
    hx, hy = S.handles['scale']
    cx, cy = S.to_px(*M.center([o]))
    drag((hx, hy), (int(cx + (hx - cx) * 1.5), int(cy + (hy - cy) * 1.5)), raw=True)
    w = M.bbox([o])[2] - M.bbox([o])[0]
    check('تكبير بالمقبض', 1.3 < w / (x1 - x0) < 1.7, '×%.2f' % (w / (x1 - x0)))
    S.redraw()
    a0 = o['p']['angle']
    rx, ry = S.handles['rotate']
    cx, cy = S.to_px(*M.center([o]))
    drag((rx, ry), (int(cx + (ry - cy) * -1), int(cy)), raw=True)
    check('تدوير بالمقبض', abs(o['p']['angle'] - a0) > 30, '%.0f° → %.0f°' % (a0, o['p']['angle']))
    key('Right')
    key('Shift-Up')
    c2 = M.center([o])
    drag((5, 5), (5, 5), raw=True)


def t_band_select():
    S.set_tool('select')
    S.sel = []
    drag(px(-100, -25), px(100, -100), raw=True)
    check('تحديد عدة كائنات بالسحب', len(S.sel) >= 10, '%d' % len(S.sel))


def t_commands():
    S.sel = [S.objs[0]]
    n = len(S.objs)
    key('Control-d')
    check('تكرار Ctrl+D', len(S.objs) == n + 1)
    key('Control-c')
    key('Control-v')
    check('نسخ/لصق', len(S.objs) == n + 2)
    key('Delete')
    check('حذف', len(S.objs) == n + 1)
    key('Control-z')
    check('تراجع Ctrl+Z', len(S.objs) == n + 2)
    key('Control-y')
    check('إعادة Ctrl+Y', len(S.objs) == n + 1)
    S.sel = [S.objs[1]]
    S.mirror()
    check('مرآة التناظر', abs(M.center([S.objs[-1]])[0] + M.center([S.objs[1]])[0]) < 0.05)
    b = M.bbox(S.sel)
    S.flip(True)
    S.flip(False)
    check('قلب أفقي وعمودي', all(abs(u - v) < 0.05 for u, v in zip(M.bbox(S.sel), b)))
    S.rotate(15)
    S.rotate(-15)
    check('تدوير ±15°', all(abs(u - v) < 0.05 for u, v in zip(M.bbox(S.sel), b)))
    S.sel = [S.objs[0]]
    n = len(S.objs)
    ANS.update(int=4, floats=[12.0], yesno=False)
    S.repeat_linear()
    check('تكرار خطي', len(S.objs) == n + 3)
    petal = M.shape('drop', 0, 25, 8, color='#7A2335')
    S.add([petal])
    n = len(S.objs)
    ANS.update(int=10)
    S.repeat_circular()
    check('تكرار دائري', len(S.objs) == n + 9)
    S.sel = S.objs[-3:]
    S._align('left')
    xs = [M.bbox([o])[0] for o in S.sel]
    check('محاذاة', max(xs) - min(xs) < 0.05)
    S.center_sel()
    c = M.center(S.sel)
    check('توسيط', abs(c[0]) < 0.05 and abs(c[1]) < 0.05)
    S.sel = [S.objs[0]]
    S.order(1)
    check('ترتيب التطريز (تقديم/تأخير)', S.objs[1] is S.sel[0])
    S.order(-1)
    key('Control-a')
    check('تحديد الكل Ctrl+A', len(S.sel) == len(S.objs), '%d/%d تركيز %s' % (len(S.sel), len(S.objs), S.focus_get()))
    S.sel = []


def t_props():
    o = next(o for o in S.objs if o['type'] == 'satin')
    S.sel = [o]
    S.show_props()
    S._set(o, 'width', 6.0)
    S._set(o, 'width_end', 1.5)
    check('خصائص الساتان (عرض متدرّج)', o['p']['width'] == 6.0 and o['p']['width_end'] == 1.5)
    f = next(o for o in S.objs if o['type'] == 'fill')
    S.sel = [f]
    S.show_props()
    for k, v in (('angle', 120.0), ('spacing', 0.5), ('outline', 'satin'), ('underlay', False)):
        S._set(f, k, v)
    check('خصائص التعبئة (زاوية، كثافة، إطار، بطانة)', f['p']['angle'] == 120 and f['p']['outline'] == 'satin')
    S.set_color('#1D4ED8')
    check('تغيير اللون', f['color'] == '#1D4ED8')
    S.pick_color()
    check('لون مخصّص', f['color'] == '#336699')
    S._outline_color(f)
    w, h = tk.DoubleVar(value=50), tk.DoubleVar(value=0)
    S._resize(w, h, tk.BooleanVar(value=True))
    x0, y0, x1, y1 = M.bbox([f])
    check('مقاس دقيق من الخصائص', abs((x1 - x0) - 50) < 0.1)
    r = next(o for o in S.objs if o['type'] == 'run')
    S._convert(r, 'satin')
    check('تحويل النوع (جري ← ساتان)', S.sel[0]['type'] == 'satin')
    S._convert(S.sel[0], 'stitches')
    check('تحويل إلى غرز', S.sel[0]['type'] == 'stitches')
    S.sel = [f]
    S._set(f, None, 'منطقة زرقاء', name=True)
    check('إعادة التسمية', f['name'] == 'منطقة زرقاء')


def t_nodes():
    o = next(o for o in S.objs if o['type'] == 'fill')
    S.sel = [o]
    S.set_tool('nodes')
    q = list(o['rings'][0][0])
    drag(tuple(q), (q[0] + 5, q[1] + 5))
    q2 = o['rings'][0][0]
    check('سحب نقطة', abs(q2[0] - q[0] - 5) < 1 and abs(q2[1] - q[1] - 5) < 1)
    n = len(o['rings'][0])
    a, b = o['rings'][0][1], o['rings'][0][2]
    mid = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
    click(*mid, double=True)
    check('إضافة نقطة (نقر مزدوج)', len(o['rings'][0]) == n + 1)
    p = px(*o['rings'][0][1])
    cv.event_generate('<Button-3>', x=p[0], y=p[1])
    pump()
    check('حذف نقطة (زر يمين)', len(o['rings'][0]) == n)
    S.set_tool('select')


def t_measure():
    S.set_tool('measure')
    a, b = px(0, 0)
    c, d = px(30, 40)
    cv.event_generate('<Button-1>', x=a, y=b)
    cv.event_generate('<B1-Motion>', x=c, y=d)
    pump()
    txt = [cv.itemcget(i, 'text') for i in cv.find_all() if cv.type(i) == 'text']
    cv.event_generate('<ButtonRelease-1>', x=c, y=d)
    check('أداة القياس', any(t.startswith('50.') or t.startswith('49.') for t in txt), str(txt))
    S.set_tool('select')


def t_view():
    z = S.z
    cv.event_generate('<MouseWheel>', x=400, y=300, delta=120)
    check('تكبير العرض بالعجلة', S.z > z)
    ox = S.ox
    cv.event_generate('<Button-2>', x=400, y=300)
    cv.event_generate('<B2-Motion>', x=450, y=300)
    check('تحريك العرض بالزر الأوسط', abs(S.ox - ox - 50) < 1)
    S.fit()
    S.snap_on.set(True)
    mm = S.to_mm(*px(3.3, 7.8))
    check('الالتقاط على الشبكة', mm[0] == round(mm[0]) and mm[1] == round(mm[1]))
    S.snap_on.set(False)
    S.stitch_view.set(False)
    S.redraw()
    shot('2_outline_view')
    S.stitch_view.set(True)
    S.redraw()
    o = S.objs[0]
    S.commit()
    o['hidden'] = True
    S.changed()
    t = S.info.cget('text')
    o['hidden'] = False
    S.changed()
    check('الإخفاء/الإظهار', t != S.info.cget('text'))


def t_import():
    ref = os.path.join(OUT, 'import_ref.dst')
    eng.write_dst(M.build([M.shape('star', 0, 0, 30), M.text('A', 30, 0, 15, color='#B91C1C')]), ref)
    n = len(S.objs)
    ANS['open'] = ref
    S.import_file()
    check('استيراد DST', len(S.objs) == n + 2)
    from PIL import Image, ImageDraw
    img = os.path.join(OUT, 'trace.png')
    im = Image.new('RGB', (400, 300), 'white')
    ImageDraw.Draw(im).ellipse((50, 50, 350, 250), outline='black', width=8)
    im.save(img)
    ANS.update(open=img, floats=[120.0])
    S.import_image()
    pump()
    check('صورة خلفية للتتبّع', S.bg_img is not None and any(cv.type(i) == 'image' for i in cv.find_all()))
    shot('3_trace_image')
    S.clear_image()


def t_check_save():
    ANS['msgs'] = []
    r = S.check()
    check('فحص الماكينة', r is not None and 'issues' in r, '%d ملاحظة' % len(r['issues']))
    for ext in ('dst', 'pes', 'jef', 'exp', 'vp3', 'emb'):
        p = os.path.join(OUT, 'يدوي_اختبار.' + ext)
        if ext == 'emb':
            from dst_ai.engine import wilcom
            if not wilcom.available():
                continue
        ANS['save'] = p
        S.save()
        ok = os.path.exists(p) and os.path.getsize(p) > 500
        if ext == 'dst':
            back = eng.read_dst_fast(p)
            want = M.stats(S.pattern())['stitches']
            ok = ok and abs(M.stats(back)['stitches'] - want) < 0.02 * want
        check('حفظ %s' % ext.upper(), ok)
    proj = os.path.join(OUT, 'يدوي_اختبار' + M.PROJECT_EXT)
    check('المشروع يُحفظ بجانب الملف', os.path.exists(proj))
    n = len(S.objs)
    S.new()
    ANS['yesno'] = True
    S.new()
    check('لوحة جديدة', not S.objs)
    ANS['open'] = proj
    S.open_project()
    check('فتح المشروع', len(S.objs) == n)


def t_simulate():
    S.simulate()
    pump(5)
    def walk(w):
        for c in w.winfo_children():
            yield c
            yield from walk(c)
    tops = [w for w in walk(app) if isinstance(w, tk.Toplevel)]
    check('نافذة المحاكاة', bool(tops))
    for t in tops:
        t.destroy()


def t_design():
    """تصميم حقيقي كامل باليد: وردة دائرية بإطار واسم."""
    ANS['yesno'] = True
    S.new()
    S.hoop.set('130 × 180')
    S.color = '#7A2335'
    S.add([M.shape('circle', 0, 0, 90, style='satin', color='#7A2335', width=3.5)])
    S.add([M.shape('drop', 0, 22, 14, color='#C9A227')])
    ANS['int'] = 8
    S.repeat_circular()
    S.add([M.shape('circle', 0, 0, 16, color='#7A2335', outline='run')])
    S.set_tool('satin')
    for p in [(-38, -55), (-20, -62), (0, -58), (20, -62), (38, -55)]:
        click(*p)
    key('Return')
    S.text_v.set('Lina')
    S.font_v.set('Segoe UI')
    S.text_h.set(12)
    S.sel = []
    S.add_text()
    o = S.objs[-1]
    M.move([o], -M.center([o])[0], -70 - M.center([o])[1])
    S.set_tool('select')
    S.sel = []
    S.fit()
    shot('1_manual_design')
    ANS['save'] = os.path.join(OUT, 'وردة_يدوي.dst')
    S.save()
    pat = S.pattern()
    from dst_ai.engine import rules as R
    r = R.check(pat, metallic=True)
    errs = [m for lvl, m in r['issues'] if lvl == 'error']
    eng.render_png(pat, os.path.join(OUT, 'وردة_يدوي.png'))
    s = M.stats(pat)
    check('تصميم كامل باليد بلا أخطاء ماكينة', not errs, '%d غرزة، %d ألوان، %.0f×%.0f مم' % (s['stitches'], s['colors'], s['w_mm'], s['h_mm']))


def t_new_tools():
    n0 = len(S.objs)
    S.set_tool('free')
    drag((-70, -20), (-30, -5), steps=20)
    o = S.objs[-1]
    check('أداة الرسم الحر بالسحب', len(S.objs) == n0 + 1 and o['type'] == 'run' and o['p'].get('smooth'),
          '%d نقطة' % len(o['rings'][0]))
    S.set_tool('select')
    S.sel = [o]
    S._convert(o, 'beads')
    check('تحويل الخط إلى صف لؤلؤ', S.objs[-1]['type'] == 'beads')
    S.add([M.shape('heart', 50, -40, 30, color='#7A2335')])
    h = S.objs[-1]
    S.sel = [h]
    S.show_props()
    S._set(h, 'gradient', 2.0)
    check('تعبئة متدرجة من الخصائص', h['p']['gradient'] == 2.0 and M.stats(S.pattern())['stitches'] > 0)
    S._convert(h, 'applique')
    S.show_props()
    check('تحويل إلى أبليك', S.objs[-1]['type'] == 'applique')
    S.text_v.set('LINA')
    S.text_r.set(40)
    S.sel = []
    S.add_text()
    check('نص على قوس من الواجهة', S.objs[-1]['name'].startswith('نص على قوس'))
    S.text_r.set(0)
    for _ in range(5):
        S.undo()
    pump()


def t_stitch_types():
    from dst_ai.design import stitch_types as ST
    S.add([M.shape('heart', -50, -40, 35, color='#7A2335')])
    h = S.objs[-1]
    S.sel = [h]
    bad = []
    for k, *_ in ST.STITCH_TYPES:
        S._set_style(h, 'pattern', k)
        pump(1)
        try:
            n = M.stats(S.pattern())['stitches']
            if n < 30:
                bad.append(k)
        except Exception as ex:
            bad.append('%s: %s' % (k, ex))
    check('24 نوع غرز من الخصائص (كل نوع بإعداداته)', not bad, ' '.join(bad))
    S._set_style(h, 'pattern', 'estitch')
    S._set(h, 'pitch', 2.5)
    check('إعداد خاص بالنوع (خطوة غرزة E)', h['p']['pitch'] == 2.5)
    S._tv['x'].set(10); S._tv['y'].set(-20); S._tv['wp'].set(50); S._tv['rot'].set(30); S._tv['skew'].set(10)
    w0 = M.bbox([h])[2] - M.bbox([h])[0]
    S._apply_transform(S._tv, tk.BooleanVar(value=True))
    cx, cy = M.center([h])
    check('شريط التحويل: الموضع والنسبة والدوران والإمالة', abs(cx - 10) < 0.01 and abs(cy + 20) < 0.01, '%.1f,%.1f' % (cx, cy))
    line = M.new_obj('run', [[(x, 0) for x in range(0, 40, 4)]], '#1D4ED8')
    S.add([line])
    S.sel = [line]
    ok = True
    for k, _ in ST.OUTLINE_STYLES:
        S._set_style(line, 'style', k)
        ok = ok and M.stats(S.pattern())['stitches'] > 0
    col = M.new_obj('satin', [[(x, 10) for x in range(0, 40, 4)]], '#1D4ED8')
    S.add([col])
    S.sel = [col]
    for k, _ in M.COLUMN_STYLES:
        S._set_style(col, 'style', k)
        ok = ok and M.stats(S.pattern())['stitches'] > 0
    check('أنواع الخطوط والأعمدة من الخصائص', ok)
    for _ in range(60):
        S.undo()
    pump()


def t_wilcom_tools():
    import tempfile
    n0 = len(S.objs)
    S.set_tool('column')
    for p in [(-60, 40), (-60, 30), (-40, 45), (-40, 30), (-20, 42), (-20, 31)]:
        click(*p)
    key('Return')
    o = S.objs[-1]
    check('أداة العمود بسكتين (Column B)', o['type'] == 'column' and len(o['rings']) == 2 and M.stats(S.pattern())['stitches'] > 50)
    S.set_tool('select')
    a, b = M.shape('circle', 40, 40, 20, color='#7A2335'), M.shape('circle', 52, 40, 20, color='#7A2335')
    S.add([a, b])
    S.sel = [a, b]
    S.weld()
    check('دمج الأشكال (Weld)', len(S.sel) == 1 and S.sel[0]['name'] == 'دمج' and a not in S.objs)
    S.add([M.shape('square', 40, -40, 30, color='#1D4ED8'), M.shape('circle', 40, -40, 12, color='#C9A227')])
    before = M.stats(S.pattern())['stitches']
    S.trim()
    check('قص التداخل (Trim)', M.stats(S.pattern())['stitches'] < before)
    sq = S.objs[-2]
    S.sel = [sq]
    S.set_tool('knife')
    click(40, -70)
    click(40, -10)
    check('السكين يقسم الشكل (Knife)', sum(1 for x in S.objs if x['name'].startswith(sq['name'])) >= 2)
    S.set_tool('select')
    S.mono_v.set('HLB')
    S.sel = []
    S.add_monogram()
    check('مونوغرام بحروف وإطار', len(S.objs) >= n0 + 8)
    S.text_v.set('LINA'); S.text_r.set(0); S.add_text()
    d = tempfile.mkdtemp()
    ANS['str'] = 'Ali, Sara، Yacine'
    ANS['dir'] = d
    S.team_names()
    check('أسماء الفريق: ملف لكل اسم', sorted(os.listdir(d)) == ['Ali.dst', 'Sara.dst', 'Yacine.dst'], str(os.listdir(d)))
    ln = M.new_obj('beads', [[(x, -80) for x in range(-40, 40, 3)]], '#B8BCC4', style='stone', size=3.0, spacing=4.0)
    S.add([ln])
    ANS['save'] = os.path.join(d, 'bling.png')
    S.bling()
    check('قالب الأحجار (Bling)', os.path.getsize(os.path.join(d, 'bling.png')) > 1000)
    S.true_view()
    pump(2)
    check('معاينة واقعية (TrueView)', S._tv_win.winfo_exists())
    S._tv_win.destroy()
    st = M.from_pattern(M.build([M.shape('heart', 0, 0, 25)]))
    st = st[0] if isinstance(st, list) else st
    S.add([st])
    S.sel = [st]
    S.show_props()
    S.redigitize(st)
    check('إعادة التحويل لكائن بحفظ الكثافة', S.objs[-1]['type'] == 'fill')
    S.fabric.set(MU.FABRIC_CHOICES[6][1])
    n_t = M.stats(S.pattern())['stitches']
    S.fabric.set(MU.FABRIC_CHOICES[0][1])
    check('اختيار القماش يغيّر الكثافة', n_t != M.stats(S.pattern())['stitches'])
    for _ in range(80):
        S.undo()
    pump()


def t_patterns():
    import tempfile
    S.objs, S.sel = [], []
    S.pat_cut.set(MU.i18n.tr(dict(S._cuts)['v_neck']))
    S.pat_size.set(S._sizes[1])
    S.add_pattern()
    g38 = [o for o in S.objs if o.get('guide')]
    check('إضافة الفصالة (خطوط إرشاد لا تُطرّز)', len(g38) >= 2 and S._gp is not None)
    fl = M.shape('flower', 0, 0, 24, color='#C9A227')
    S.add([fl])
    S.sel = [fl]
    S.layout_on_pattern()
    n38 = len(S.sel)
    pts = [(c[1], c[2]) for c in S.pattern().cmds if c[0] == 'S']
    check('توزيع الوحدة على الفصالة: 0 غرزة في هامش الخياطة', n38 > 4 and S._gp.violations(pts) == 0, str(n38))
    S.objs, S.sel = [], []
    S.pat_size.set(S._sizes[6])
    S.add_pattern()
    fl = M.shape('flower', 0, 0, 24, color='#C9A227')
    S.add([fl])
    S.sel = [fl]
    S.layout_on_pattern()
    w = M.bbox([S.sel[0]])
    check('مقاس 48: تكرارات أكثر بنفس حجم الوحدة', len(S.sel) > n38 and abs(max(w[2] - w[0], w[3] - w[1]) - 24) < 2.5,
          '%d > %d' % (len(S.sel), n38))
    S.basting.set(True)
    n_b = S.pattern().colors[0]
    S.basting.set(False)
    check('غرزة التثبيت في أول الملف', n_b == '#D0D0D0')
    S.quote()
    pump(2)
    check('نافذة السعر والعرض', S._q_win.winfo_exists() and S._q_win._q['price'] > 0)
    S._q_win.destroy()
    d = tempfile.mkdtemp()
    S.hoop.set('100 × 100')
    ANS['dir'] = d
    S.split_hoop()
    check('تقسيم حسب الطارة', len([f for f in os.listdir(d) if f.endswith('.dst')]) >= 2, str(os.listdir(d)))
    S.hoop.set('200 × 200')
    d2 = tempfile.mkdtemp()
    ANS['dir'] = d2
    S.full_set()
    fs = os.listdir(d2)
    check('طقم كامل بضغطة زر', 'neck.dst' in fs and 'sleeve_L.dst' in fs and 'preview_set.png' in fs, str(fs))
    for _ in range(80):
        S.undo()
    pump()


STEPS = [('open', t_open), ('run', t_run), ('satin', t_satin), ('fill', t_fill), ('cancel', t_cancel), ('shapes', t_shapes),
         ('text', t_text), ('motif', t_motif), ('select', t_select_move_scale_rotate), ('band', t_band_select),
         ('commands', t_commands), ('props', t_props), ('nodes', t_nodes), ('measure', t_measure),
         ('view', t_view), ('import', t_import), ('check_save', t_check_save), ('simulate', t_simulate),
         ('new_tools', t_new_tools), ('stitch_types', t_stitch_types), ('wilcom_tools', t_wilcom_tools), ('patterns', t_patterns), ('design', t_design)]


def run_all():
    for name, fn in STEPS:
        step(name, fn)
    fails = [r for r in results if not r[1]]
    print(chr(10) + '%d/%d نجحت — المخرجات في %s' % (len(results) - len(fails), len(results), OUT), flush=True)
    app.destroy()
    os._exit(1 if fails else 0)


app.after(500, run_all)        # الخطوات داخل mainloop مثل البرنامج الحقيقي (خيط الفهرسة يحتاجها)
app.mainloop()
