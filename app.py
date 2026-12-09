# -*- coding: utf-8 -*-
"""
مصمم التطريز الذكي — يعمل على حاسوبك بالكامل وبدون إنترنت.
تبويبات:
  1) كاراكو من مكتبتي: يصمم رقبة/كم/ضفيرة/ظهر من زخارف ملفاتك.
  2) مكتبتي: تصفح ملفاتك ومعاينتها.
  3) أشكال وكتابة: تصميم من وصف بسيط (قلب، نجمة، كلمة...) أو من صورة.
التشغيل:  python app.py
"""
import json
import os
import subprocess
import sys
import threading
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np
import designer as dz
import embroidery_engine as eng
import digitize as DG
import karakou as K
import library as L
import rules as R

try:
    import pyembroidery  # noqa
    HAS_PE = True
except Exception:
    HAS_PE = False

SETTINGS = os.path.join(HERE, 'cache', 'settings.json')
BG = '#f6f3ee'
FABRIC = '#e8e2d6'
ACCENT = '#0f766e'
UI_FONT = ('Segoe UI', 11)

SIMPLE_EXAMPLES = [
    'قلب أحمر داخل دائرة زرقاء',
    'نجمة ذهبية 6 رؤوس مقاس 7 سم',
    'ثلاث قلوب وردية بجانب بعض',
    'دائرة سوداء فارغة بداخلها كلمة "محمد" باللون الأحمر',
    'هلال أخضر ونجمة صفراء 10 سم',
    'red heart with text "LOVE" below',
]
KARAKOU_EXAMPLES = [
    'رقبة 38 سم بورود ولفات كثيفة',
    'كم بسيط بدون نقاط',
    'ضفيرة 90 سم بأوراق كثيرة',
    'ظهر 45 سم أحمر وورود ذهبية',
    'رقبة مثل 1-rakba',
]
FABRIC_KEYS = list(R.FABRICS)
FABRIC_AR = [R.FABRICS[k]['ar'] for k in FABRIC_KEYS]


def fabric_key(ar):
    return FABRIC_KEYS[FABRIC_AR.index(ar)] if ar in FABRIC_AR else 'woven'


FONTS = ['Arial', 'Tahoma', 'Segoe UI', 'Times New Roman', 'Sakkal Majalla', 'Traditional Arabic',
         'Arabic Typesetting', 'Simplified Arabic', 'Calibri', 'Impact']


def load_settings():
    try:
        with open(SETTINGS, encoding='utf-8') as f:
            return json.load(f)
    except Exception:
        return {'library': os.path.dirname(HERE)}


def save_settings(s):
    os.makedirs(os.path.dirname(SETTINGS), exist_ok=True)
    with open(SETTINGS, 'w', encoding='utf-8') as f:
        json.dump(s, f, ensure_ascii=False, indent=1)


def pattern_from_dst(path):
    """قراءة ملف DST للمعاينة."""
    pal = ['#c9a227', '#b91c1c', '#1d4ed8', '#15803d', '#7e22ce', '#111111', '#ea580c', '#0f766e']
    p = eng.Pattern()
    p.colors = [pal[0]]
    import pyembroidery as pe
    e = pe.read(path)
    ci = 0
    for x, y, c in e.stitches:
        c &= pe.COMMAND_MASK
        if c == pe.STITCH:
            p.cmds.append(('S', x / 10, -y / 10))
        elif c == pe.JUMP:
            p.cmds.append(('J', x / 10, -y / 10))
        elif c == pe.COLOR_CHANGE:
            ci += 1
            p.cmds.append(('C',))
            p.colors.append(pal[ci % len(pal)])
    p.cmds.append(('E',))
    return p


# ============================================================================
# لوحة المعاينة المشتركة
# ============================================================================
class Preview(tk.Frame):
    def __init__(self, master):
        super().__init__(master, bg=BG)
        self.pattern = None
        self.name = 'design'
        self._anim = None
        top = tk.Frame(self, bg=BG)
        top.pack(fill='x')
        ttk.Button(top, text='▶  محاكاة التطريز', command=self.simulate).pack(side='left')
        self.info = tk.Label(top, text='', bg=BG, fg='#333', font=('Segoe UI', 10, 'bold'))
        self.info.pack(side='right')
        self.cv = tk.Canvas(self, bg=FABRIC, highlightthickness=1, highlightbackground='#ccc')
        self.cv.pack(fill='both', expand=True, pady=6)
        self.cv.bind('<Configure>', lambda e: self.draw())
        self.msg = tk.Label(self, text='', bg=BG, fg='#0f172a', justify='right', anchor='e', font=('Segoe UI', 11))
        self.msg.pack(fill='x')

    def show(self, pattern, name=None):
        self.pattern = pattern
        if name:
            self.name = name
        self.draw()

    @staticmethod
    def verify(pattern, **kw):
        """قواعد الماكينة: إصلاح تلقائي ثم فحص (انظر rules.py)."""
        fixed = R.autofix(pattern)
        rep = R.report_text(R.check(pattern, **kw))
        if fixed:
            rep += '\n🔧 أُصلحت %d غرزة تلقائياً (قصيرة جداً أو طويلة جداً).' % fixed
        return rep

    def draw(self, upto=None):
        self.cv.delete('all')
        if not self.pattern:
            return
        x0, y0, x1, y1 = self.pattern.bounds()
        W, H = max(self.cv.winfo_width(), 50), max(self.cv.winfo_height(), 50)
        s = min((W - 30) / max(x1 - x0, 1), (H - 30) / max(y1 - y0, 1))
        ox = W / 2 - (x0 + x1) / 2 * s
        oy = H / 2 + (y0 + y1) / 2 * s
        width = max(1, min(3, s * 0.35))
        count = 0
        stop = False
        for color, runs in self.pattern.blocks():
            for run in runs:
                pts = []
                step = 1 if upto is not None or len(run) < 4000 else 2
                for x, y in run[::step]:
                    pts += (ox + x * s, oy - y * s)
                    count += step
                    if upto is not None and count >= upto:
                        stop = True
                        break
                if len(pts) >= 4:
                    self.cv.create_line(*pts, fill=color, width=width)
                if stop:
                    break
            if stop:
                break
        n = self.pattern.stitch_count()
        self.info.config(text='المقاس: %.1f × %.1f سم   |   الغرز: %d   |   الألوان: %d   |   الوقت ≈ %d دقيقة' %
                         ((x1 - x0) / 10, (y1 - y0) / 10, n, len(self.pattern.colors), max(1, round(n / 650))))

    def simulate(self):
        if not self.pattern:
            return
        if self._anim:
            self.after_cancel(self._anim)
        total = sum(len(r) for _, runs in self.pattern.blocks() for r in runs)
        step = max(40, total // 150)

        def tick(k):
            self.draw(upto=k)
            if k < total:
                self._anim = self.after(30, tick, k + step)
            else:
                self._anim = None
                self.draw()
        tick(step)

    def _ask(self, ext, types):
        if not self.pattern:
            messagebox.showinfo('تنبيه', 'صمّم شيئاً أولاً.')
            return None
        return filedialog.asksaveasfilename(defaultextension=ext, initialfile=self.name + ext, filetypes=types)

    def save_dst(self):
        p = self._ask('.dst', [('Tajima DST', '*.dst')])
        if not p:
            return
        eng.write_dst(self.pattern, p, label=self.name)
        names = {v[0]: v[1] for v in dz.COLORS.values()}
        with open(os.path.splitext(p)[0] + '_الألوان.txt', 'w', encoding='utf-8') as f:
            f.write('ترتيب ألوان الخيوط لهذا التصميم:\n')
            for i, c in enumerate(self.pattern.colors, 1):
                f.write('%d) %s  %s\n' % (i, names.get(c, 'خيط الإرشاد' if c == '#c9a227' else ''), c))
        messagebox.showinfo('تم الحفظ', 'تم حفظ الملف:\n%s\n\nوحفظت معه ملف ترتيب ألوان الخيوط.' % p)

    def save_other(self):
        p = self._ask('.pes', [('Brother PES', '*.pes'), ('Janome JEF', '*.jef'), ('Melco EXP', '*.exp'),
                               ('Husqvarna VP3', '*.vp3'), ('Pfaff PEC', '*.pec')])
        if p:
            try:
                eng.write_other_format(self.pattern, p)
                messagebox.showinfo('تم الحفظ', 'تم حفظ الملف:\n' + p)
            except Exception as ex:
                messagebox.showerror('خطأ', str(ex))

    def save_png(self):
        p = self._ask('.png', [('PNG', '*.png')])
        if p:
            x0, y0, x1, y1 = self.pattern.bounds()
            eng.render_png(self.pattern, p, px_per_mm=min(8, 2500 / max(x1 - x0, y1 - y0, 1)))
            messagebox.showinfo('تم الحفظ', 'تم حفظ صورة المعاينة:\n' + p)


def side_panel(master):
    f = tk.Frame(master, bg=BG, padx=14, pady=10, width=420)
    f.pack(side='right', fill='y')
    return f


def row(parent, label, widget):
    r = tk.Frame(parent, bg=BG)
    r.pack(fill='x', pady=2)
    tk.Label(r, text=label, bg=BG).pack(side='right')
    widget.pack(side='left')
    return r


def text_box(parent, initial):
    t = tk.Text(parent, height=3, width=42, font=('Segoe UI', 13), wrap='word', relief='solid', bd=1)
    t.tag_configure('rtl', justify='right')
    t.insert('1.0', initial, 'rtl')
    t.bind('<KeyRelease>', lambda e: t.tag_add('rtl', '1.0', 'end'))
    return t


def examples(parent, items, cb):
    tk.Label(parent, text='أمثلة (اضغط لتجربتها):', bg=BG, fg='#555').pack(anchor='e')
    for ex in items:
        lb = tk.Label(parent, text=ex, bg=BG, fg='#1d4ed8', cursor='hand2', anchor='e', font=('Segoe UI', 10))
        lb.pack(fill='x')
        lb.bind('<Button-1>', lambda e, s=ex: cb(s))


def save_box(parent, pv):
    sv = ttk.LabelFrame(parent, text=' حفظ ', padding=8)
    sv.pack(fill='x', pady=8)
    ttk.Button(sv, text='💾  حفظ ملف DST', command=pv.save_dst).pack(fill='x', pady=2)
    b = ttk.Button(sv, text='حفظ بصيغة أخرى (PES / JEF / EXP / VP3)', command=pv.save_other)
    b.pack(fill='x', pady=2)
    if not HAS_PE:
        b.state(['disabled'])
    ttk.Button(sv, text='🖼  حفظ صورة المعاينة PNG', command=pv.save_png).pack(fill='x', pady=2)
    return sv


# ============================================================================
# 1) كاراكو من مكتبتي
# ============================================================================
class KarakouTab(tk.Frame):
    def __init__(self, master, app):
        super().__init__(master, bg=BG)
        self.app = app
        self.req = None
        self.seed = None
        side = side_panel(self)
        tk.Label(side, text='اطلب قطعة كاراكو بكلماتك:', bg=BG).pack(anchor='e', pady=(4, 4))
        self.txt = text_box(side, KARAKOU_EXAMPLES[0])
        self.txt.pack(fill='x')
        self.txt.bind('<Control-Return>', lambda e: (self.design(), 'break')[1])
        b = tk.Frame(side, bg=BG)
        b.pack(fill='x', pady=8)
        ttk.Button(b, text='✨  صمّم', style='Accent.TButton', command=self.design).pack(side='right', fill='x', expand=True)
        ttk.Button(b, text='🎲  تصميم آخر', command=self.another).pack(side='left', padx=(0, 6))
        examples(side, KARAKOU_EXAMPLES, self._use)
        box = ttk.LabelFrame(side, text=' المكتبة ', padding=8)
        box.pack(fill='x', pady=8)
        self.lib_lbl = tk.Label(box, text='', bg=BG, justify='right', anchor='e', wraplength=360)
        self.lib_lbl.pack(fill='x')
        r = tk.Frame(box, bg=BG)
        r.pack(fill='x', pady=4)
        ttk.Button(r, text='📁 تغيير المجلد', command=self.choose).pack(side='right')
        ttk.Button(r, text='🔄 إعادة الفهرسة', command=lambda: app.load_library()).pack(side='left')
        self.guides = tk.BooleanVar(value=True)
        ttk.Checkbutton(side, text='إضافة إطار وخط وسط (مثل ملفاتك)', variable=self.guides).pack(anchor='e')
        self.pv = Preview(self)
        self.pv.pack(side='left', fill='both', expand=True, padx=12, pady=10)
        save_box(side, self.pv)

    def _use(self, s):
        self.txt.delete('1.0', 'end')
        self.txt.insert('1.0', s, 'rtl')
        self.design()

    def choose(self):
        d = filedialog.askdirectory(initialdir=self.app.settings.get('library'))
        if d:
            self.app.settings['library'] = d
            save_settings(self.app.settings)
            self.app.load_library()

    def design(self, new_seed=True):
        text = self.txt.get('1.0', 'end').strip()
        req = K.understand(text)
        if req is None:
            self.pv.msg.config(text='لم أجد اسم القطعة. اكتب مثلاً: رقبة، كم، ضفيرة، ظهر، سروال.\n'
                                    '(للأشكال البسيطة مثل القلب والنجمة استعمل تبويب «أشكال وكتابة»)')
            return
        if not self.app.lib:
            self.pv.msg.config(text='⏳ المكتبة ما زالت تُفهرس، انتظر قليلاً...')
            return
        req['guides'] = self.guides.get()
        self.req = req
        if new_seed or self.seed is None:
            self.seed = None
        self._run()

    def another(self):
        if self.req is None:
            self.design()
            return
        self.seed = None
        self._run()

    def _run(self):
        self.pv.msg.config(text='⏳ أركّب التصميم من زخارف مكتبتك...')
        req, lib = dict(self.req), self.app.lib

        def work():
            try:
                pat, meta, summary = K.generate(lib, req, self.seed)
                chk = Preview.verify(pat, fabric='velvet', metallic=req.get('color') in ('gold', 'silver'))
                res = (pat, summary + '\n(رقم التصميم: %d)\n' % meta['seed'] + chk, '%s_%d' % (req['part'], meta['seed']))
            except Exception as ex:
                res = (None, 'حدث خطأ: %s' % ex, None)
            self.after(0, done, res)

        def done(res):
            pat, msg, name = res
            if pat:
                self.pv.show(pat, name)
            self.pv.msg.config(text=msg)
        threading.Thread(target=work, daemon=True).start()

    def library_ready(self, lib):
        parts = {}
        for d in lib.designs:
            parts[d['part']] = parts.get(d['part'], 0) + 1
        clean = sum(1 for m in lib.motifs if m.get('clean'))
        txt = 'المجلد: %s\nالتصاميم: %d  —  الزخارف المستخرجة: %d (منها %d كاملة)\n' % (
            lib.root, len(lib.designs), len(lib.motifs), clean)
        txt += '  '.join('%s: %d' % (L.PART_AR.get(k, k), v) for k, v in sorted(parts.items(), key=lambda kv: -kv[1]))
        self.lib_lbl.config(text=txt)


# ============================================================================
# 2) مكتبتي
# ============================================================================
class LibraryTab(tk.Frame):
    def __init__(self, master, app):
        super().__init__(master, bg=BG)
        self.app = app
        side = side_panel(self)
        self.part = tk.StringVar(value='الكل')
        self.q = tk.StringVar()
        row(side, 'القطعة:', ttk.Combobox(side, textvariable=self.part, state='readonly', width=12, justify='center',
                                         values=['الكل'] + [L.PART_AR[k] for k in ('neck', 'sleeve', 'dfara', 'back', 'trousers', 'other')]))
        row(side, 'بحث بالاسم:', ttk.Entry(side, textvariable=self.q, width=16))
        self.part.trace_add('write', lambda *a: self.refresh())
        self.q.trace_add('write', lambda *a: self.refresh())
        cols = ('name', 'part', 'size', 'n')
        self.tree = ttk.Treeview(side, columns=cols, show='headings', height=22)
        for c, t, w in zip(cols, ('الملف', 'القطعة', 'المقاس (سم)', 'الغرز'), (150, 60, 90, 70)):
            self.tree.heading(c, text=t)
            self.tree.column(c, width=w, anchor='center')
        self.tree.pack(fill='both', expand=True, pady=6)
        self.tree.bind('<<TreeviewSelect>>', self.select)
        ttk.Button(side, text='📂 إظهار الملف في المجلد', command=self.reveal).pack(fill='x')
        self.pv = Preview(self)
        self.pv.pack(side='left', fill='both', expand=True, padx=12, pady=10)
        self.items = {}

    def refresh(self):
        lib = self.app.lib
        if not lib:
            return
        self.tree.delete(*self.tree.get_children())
        inv = {v: k for k, v in L.PART_AR.items()}
        part = inv.get(self.part.get())
        self.items = {}
        for d in lib.search(part=part, text=self.q.get().strip() or None):
            iid = self.tree.insert('', 'end', values=(d['name'], L.PART_AR.get(d['part']), '%.0f × %.0f' % (d['w'] / 10, d['h'] / 10),
                                                      d['n']))
            self.items[iid] = d

    def select(self, _=None):
        sel = self.tree.selection()
        if not sel:
            return
        d = self.items[sel[0]]
        try:
            self.pv.show(pattern_from_dst(d['path']), d['name'])
            self.pv.msg.config(text='%s — %s — زخارف مستخرجة: %d' % (d['name'], L.PART_AR.get(d['part']), d['n_motifs']))
        except Exception as ex:
            self.pv.msg.config(text='تعذر فتح الملف: %s' % ex)

    def reveal(self):
        sel = self.tree.selection()
        if sel:
            subprocess.Popen(['explorer', '/select,', os.path.normpath(self.items[sel[0]]['path'])])


# ============================================================================
# 3) أشكال وكتابة (التصميم من وصف بسيط أو من صورة)
# ============================================================================
class SimpleTab(tk.Frame):
    def __init__(self, master, app):
        super().__init__(master, bg=BG)
        side = side_panel(self)
        tk.Label(side, text='اكتب ما تريد تطريزه بكلمات بسيطة:', bg=BG).pack(anchor='e', pady=(4, 4))
        self.txt = text_box(side, SIMPLE_EXAMPLES[0])
        self.txt.pack(fill='x')
        self.txt.bind('<Control-Return>', lambda e: (self.design(), 'break')[1])
        ttk.Button(side, text='✨  صمّم  (Ctrl+Enter)', style='Accent.TButton', command=self.design).pack(fill='x', pady=8)
        examples(side, SIMPLE_EXAMPLES, self._use)
        box = ttk.LabelFrame(side, text=' الإعدادات ', padding=8)
        box.pack(fill='x', pady=8)
        self.size_var = tk.StringVar(value='')
        self.dens_var = tk.StringVar(value='عادية')
        self.font_var = tk.StringVar(value='Arial')
        self.ai_var = tk.BooleanVar(value=False)
        self.model_var = tk.StringVar(value='qwen2.5:3b')
        self.fab_var = tk.StringVar(value=FABRIC_AR[0])
        row(box, 'القماش:', ttk.Combobox(box, textvariable=self.fab_var, values=FABRIC_AR, width=30, state='readonly'))
        row(box, 'المقاس (سم) — فارغ = من الوصف:', ttk.Entry(box, textvariable=self.size_var, width=8, justify='center'))
        row(box, 'كثافة الغرز:', ttk.Combobox(box, textvariable=self.dens_var, values=['خفيفة', 'عادية', 'كثيفة'],
                                           width=8, state='readonly', justify='center'))
        row(box, 'خط الكتابة:', ttk.Combobox(box, textvariable=self.font_var, values=FONTS, width=16, justify='center'))
        r = tk.Frame(box, bg=BG)
        r.pack(fill='x', pady=2)
        ttk.Entry(r, textvariable=self.model_var, width=14).pack(side='left')
        ttk.Checkbutton(r, text='نموذج ذكاء محلي (Ollama)', variable=self.ai_var).pack(side='right')
        self.pv = Preview(self)
        self.pv.pack(side='left', fill='both', expand=True, padx=12, pady=10)
        sv = save_box(side, self.pv)
        ttk.Button(sv, text='📷  من صورة إلى تصميم (JPG / PNG ...)', command=self.import_image).pack(fill='x', pady=2)
        self.after(300, self.design)

    def _use(self, s):
        self.txt.delete('1.0', 'end')
        self.txt.insert('1.0', s, 'rtl')
        self.design()

    def _density(self):
        return {'خفيفة': 'light', 'عادية': 'normal', 'كثيفة': 'dense'}[self.dens_var.get()]

    def design(self):
        text = self.txt.get('1.0', 'end').strip()
        if not text:
            return
        self.pv.msg.config(text='⏳ أفكر في التصميم...')
        use_ai, model = self.ai_var.get(), self.model_var.get().strip()
        font, dens = self.font_var.get().strip() or 'Arial', self._density()
        fabric = R.fabric_from_text(text, fabric_key(self.fab_var.get()))
        metallic = R.metallic_from_text(text)
        size = self.size_var.get().strip().replace(',', '.')

        def work():
            how, spec, note = 'الفهم المدمج', None, ''
            if use_ai:
                if dz.ollama_available():
                    try:
                        spec = dz.understand_with_llm(text, model)
                        how = 'النموذج المحلي ' + model
                    except Exception as ex:
                        note = '(تعذر استعمال النموذج المحلي: %s — استعملت الفهم المدمج)\n' % ex
                else:
                    note = '(Ollama غير مشغّل على هذا الجهاز — استعملت الفهم المدمج)\n'
            if spec is None:
                spec = dz.understand(text)
            if size:
                try:
                    spec['size_mm'] = max(10.0, min(400.0, float(size) * 10))
                except ValueError:
                    pass
            if not spec['elements']:
                return None, note + 'لم أفهم ما الشكل المطلوب 🤔 جرّب مثلاً: «قلب أحمر داخل دائرة زرقاء».', None
            pat, warns = dz.build_pattern(spec, font=font, density=dens, fabric=fabric)
            heights = [e['_height_mm'] for e in spec['elements'] if e.get('_height_mm')]
            warns.append(Preview.verify(pat, text_heights=heights, metallic=metallic, fabric=fabric))
            words = [e.get('text') or e.get('shape') for e in spec['elements']]
            summary = note + 'فهمت (%s):\n%s' % (how, dz.describe(spec))
            if warns:
                summary += '\n' + '\n'.join(warns)
            return pat, summary, '_'.join(w for w in words if w)[:30] or 'design'

        def run():
            try:
                res = work()
            except Exception as ex:
                res = (None, 'حدث خطأ: %s' % ex, None)
            self.after(0, done, res)

        def done(res):
            pat, summary, name = res
            if pat is not None:
                self.pv.show(pat, name)
            self.pv.msg.config(text=summary)
        threading.Thread(target=run, daemon=True).start()

    def import_image(self):
        p = filedialog.askopenfilename(filetypes=[('صور', '*.png *.jpg *.jpeg *.gif *.bmp *.webp *.tif *.tiff'), ('الكل', '*.*')])
        if not p:
            return
        try:
            rgb = DG.load_image(p)
        except Exception as ex:
            messagebox.showerror('خطأ', 'لم أستطع فتح الصورة:\n%s' % ex)
            return
        dlg = tk.Toplevel(self, bg=BG, padx=16, pady=12)
        dlg.title('من صورة إلى تصميم')
        dlg.transient(self)
        wv, cv = tk.StringVar(value=self.size_var.get() or '8'), tk.StringVar(value='3')
        fv, ov = tk.StringVar(value=self.fab_var.get()), tk.BooleanVar(value=True)
        row(dlg, 'العرض (سم):', ttk.Entry(dlg, textvariable=wv, width=8, justify='center'))
        row(dlg, 'عدد ألوان الخيوط:', ttk.Spinbox(dlg, from_=1, to=12, textvariable=cv, width=6, justify='center'))
        row(dlg, 'القماش:', ttk.Combobox(dlg, textvariable=fv, values=FABRIC_AR, width=30, state='readonly'))
        ttk.Checkbutton(dlg, text='إطار ساتان بأغمق لون حول المناطق', variable=ov).pack(anchor='e')
        tk.Label(dlg, text='أفضل نتيجة: رسم أو شعار بألوان مسطحة وخلفية بلون واحد.\nالصور الفوتوغرافية لا تعطي تطريزاً جيداً.',
                 bg=BG, fg='#555', justify='right').pack(anchor='e', pady=6)

        def go():
            try:
                width, nc = float(wv.get().replace(',', '.')) * 10, int(cv.get())
            except ValueError:
                return
            fab = fabric_key(fv.get())
            dlg.destroy()
            self.pv.msg.config(text='⏳ أحوّل الصورة إلى غرز...')
            self.update_idletasks()
            try:
                pat = DG.image_to_pattern(rgb, width, nc, fabric=fab, density=self._density(), outline=ov.get())
                chk = Preview.verify(pat, fabric=fab)
                self.pv.show(pat, os.path.splitext(os.path.basename(p))[0])
                self.pv.msg.config(text='تم تحويل «%s» إلى تطريز بـ %d لون.\n%s' % (os.path.basename(p), len(set(pat.colors)), chk))
            except Exception as ex:
                self.pv.msg.config(text='تعذر التحويل: %s' % ex)
        ttk.Button(dlg, text='حوّل', style='Accent.TButton', command=go).pack(fill='x')


# ============================================================================
class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title('مصمم التطريز الذكي — DST_AI')
        self.geometry('1280x820')
        self.minsize(1050, 680)
        self.configure(bg=BG)
        self.settings = load_settings()
        self.lib = None
        st = ttk.Style(self)
        try:
            st.theme_use('clam')
        except tk.TclError:
            pass
        st.configure('.', font=UI_FONT, background=BG)
        st.configure('TLabel', background=BG)
        st.configure('TCheckbutton', background=BG)
        st.configure('TNotebook.Tab', padding=(16, 6), font=('Segoe UI', 11, 'bold'))
        st.configure('Accent.TButton', font=('Segoe UI', 12, 'bold'), foreground='white', background=ACCENT, padding=8)
        st.map('Accent.TButton', background=[('active', '#115e59')])
        head = tk.Frame(self, bg=BG, padx=14, pady=6)
        head.pack(fill='x')
        tk.Label(head, text='✂  مصمم التطريز الذكي', font=('Segoe UI', 17, 'bold'), bg=BG, fg=ACCENT).pack(side='right')
        self.status = tk.Label(head, text='', bg=BG, fg='#666')
        self.status.pack(side='left')
        nb = ttk.Notebook(self)
        nb.pack(fill='both', expand=True)
        self.k_tab = KarakouTab(nb, self)
        self.l_tab = LibraryTab(nb, self)
        self.s_tab = SimpleTab(nb, self)
        nb.add(self.k_tab, text='  كاراكو من مكتبتي  ')
        nb.add(self.l_tab, text='  مكتبتي  ')
        nb.add(self.s_tab, text='  أشكال وكتابة  ')
        self.after(100, self.load_library)

    def load_library(self):
        root = self.settings.get('library') or os.path.dirname(HERE)
        self.status.config(text='⏳ أفهرس مكتبتك...')

        def prog(i, n, f):
            self.after(0, self.status.config, {'text': '⏳ أفهرس مكتبتك: %d / %d  %s' % (i, n, f)})

        def work():
            try:
                lib = L.Library(root).build(prog)
                self.after(0, done, lib, None)
            except Exception as ex:
                self.after(0, done, None, ex)

        def done(lib, err):
            if err:
                self.status.config(text='تعذرت الفهرسة: %s' % err)
                return
            self.lib = lib
            self.status.config(text='✔ المكتبة جاهزة: %d تصميم، %d زخرفة' % (len(lib.designs), len(lib.motifs)))
            self.k_tab.library_ready(lib)
            self.l_tab.refresh()
        threading.Thread(target=work, daemon=True).start()


if __name__ == '__main__':
    App().mainloop()
