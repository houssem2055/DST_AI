# -*- coding: utf-8 -*-
"""
خانة «تصميم يدوي» في app.py — لوحة رسم احترافية فوق manual.py.

الأدوات: تحديد/تحريك/تكبير/تدوير بالمقابض، جري، bean، ساتان (ثابت/متدرّج)، تعبئة تاتامي (زاوية، كثافة، بطانة، إطار)،
تعديل النقاط (سحب، إضافة، حذف)، قياس، 17 شكلاً، نص بخطوط ويندوز (عربي/لاتيني)، زخارف مكتبتك ومولّد الزخارف،
استيراد ملف تطريز (DST/PES/EMB…)، صورة خلفية للتتبّع، نسخ/لصق/تكرار، مرآة التناظر، قلب، تكرار خطي ودائري، محاذاة،
ترتيب التطريز، إخفاء، دمج الألوان، الطارة والشبكة والالتقاط، تكبير/تحريك العرض، محاكاة التطريز، فحص الماكينة
وإصلاحه، الإحصاءات والوقت، الحفظ بكل الصيغ (و EMB عبر Wilcom المحلي)، حفظ/فتح المشروع، تراجع/إعادة.

اختصارات: Del حذف · Ctrl+Z/Y تراجع/إعادة · Ctrl+C/V/D نسخ/لصق/تكرار · Ctrl+A الكل · الأسهم تحريك 0.5 مم
(Shift: 5 مم) · Enter إنهاء الرسم · Esc إلغاء · Backspace حذف آخر نقطة · عجلة الفأرة تكبير · الزر الأوسط تحريك العرض.
"""
import copy
import math
import os
import random
import tkinter as tk
from tkinter import ttk, filedialog, messagebox, colorchooser, simpledialog

import numpy as np

from dst_ai.engine import embroidery_engine as eng
from dst_ai.design import manual as M
from dst_ai.ui import i18n

HOOPS = {'100 × 100': (100, 100), '130 × 180': (130, 180), '200 × 200': (200, 200), '200 × 300': (200, 300),
         '300 × 200': (300, 200), '360 × 200': (360, 200), '400 × 300': (400, 300), '500 × 400': (500, 400),
         '1200 × 600 (كبيرة)': (1200, 600)}
PALETTE = [('ذهبي', '#C9A227'), ('فضي', '#B8BCC4'), ('عنابي', '#7A2335'), ('أحمر', '#B91C1C'), ('وردي', '#DB5A8C'),
           ('أزرق', '#1D4ED8'), ('أخضر', '#15803D'), ('بنفسجي', '#7E22CE'), ('أسود', '#111111'), ('أبيض', '#F5F5F5')]
SHAPES = [('قلب', 'heart'), ('نجمة', 'star'), ('دائرة', 'circle'), ('وردة', 'flower'), ('هلال', 'crescent'),
          ('مربع', 'square'), ('معيّن', 'diamond'), ('مثلث', 'triangle'), ('حلقة', 'ring'), ('بيضوي', 'oval'),
          ('قطرة', 'drop'), ('سداسي', 'hexagon'), ('ثماني', 'octagon'), ('خماسي', 'pentagon'), ('مستطيل', 'rectangle'),
          ('صليب', 'cross'), ('سهم', 'arrow')]
STYLES = [('تعبئة', 'fill'), ('إطار ساتان', 'satin'), ('إطار جري', 'run')]
MOTIF_KINDS = [('وردة', 'flower'), ('ورقة', 'leaf'), ('لفّة', 'swirl'), ('لؤلؤة', 'dot'), ('عنقود', 'cluster')]
TOOLS = [('select', 'تحديد', '⬚'), ('run', 'جري', '〰'), ('satin', 'ساتان', '▬'), ('fill', 'تعبئة', '▦'),
         ('free', 'رسم حر', '✎'), ('column', 'عمود بسكتين', '⫴'), ('nodes', 'النقاط', '◆'), ('knife', 'سكين', '✂'),
         ('measure', 'قياس', '📏')]
DRAW_TOOLS = ('run', 'satin', 'fill', 'column', 'knife')
FABRIC_CHOICES = [('', 'بدون ضبط'), ('woven', 'قطن / منسوج'), ('velvet', 'قطيفة / مخمل'), ('heavy', 'جينز / ثقيل / جلد'),
                  ('light', 'قماش خفيف'), ('knit', 'مطاطي (تريكو)'), ('towel', 'منشفة / فوطة')]
TOOL_HINT = {'select': 'انقر لاختيار كائن · اسحب للتحريك · المقبض المربع للتكبير والدائري للتدوير · اسحب في الفراغ لتحديد عدة كائنات',
             'run': 'انقر لإضافة نقاط الخط · Enter أو نقر مزدوج للإنهاء · Backspace حذف آخر نقطة · Esc إلغاء',
             'satin': 'ارسم خط وسط العمود نقطة نقطة · Enter أو نقر مزدوج للإنهاء (العرض من الخصائص)',
             'fill': 'ارسم حدود المنطقة نقطة نقطة · Enter أو نقر مزدوج لإغلاقها وتعبئتها',
             'column': 'عمود بسكتين (Column B): انقر نقطة على الحافة اليمنى ثم المقابلة لها على اليسرى، وهكذا · Enter للإنهاء',
             'knife': 'سكين: انقر نقطتين لخط القص — يقسم الكائنات المحددة (أو التي يعبرها الخط)',
             'free': 'اسحب بالفأرة لترسم خطاً حراً (جري ناعم) — حوّله بعدها إلى ساتان أو لؤلؤ من الخصائص',
             'nodes': 'اسحب نقطة لتحريكها · نقر مزدوج على الخط لإضافة نقطة · زر يمين على النقطة لحذفها',
             'measure': 'اسحب لقياس المسافة بالمليمتر'}


def screen_class(ns):
    """يبني الصنف بمكوّنات واجهة app.py (نفس الألوان والخطوط والأزرار)."""
    C, F, Pill, label, card, field, Scroll = (ns[k] for k in ('C', 'F', 'Pill', 'label', 'card', 'field', 'Scroll'))
    pattern_from_dst, pattern_photo, R = ns['pattern_from_dst'], ns['pattern_photo'], ns['R']

    class ManualScreen(tk.Frame):
        def __init__(self, master, app):
            super().__init__(master, bg=C['canvas'])
            self.app = app
            self.objs, self.sel, self.clip = [], [], []
            self.hist = M.History()
            self.tool = 'select'
            self.draft = []                 # نقاط الرسم الجاري
            self.drag = None
            self.z, self.ox, self.oy = 2.0, 0.0, 0.0
            self.cache = {}                 # id(كائن) ← (مفتاح، أسطر الغرز)
            self.bg_img = None              # صورة التتبّع
            self.path = None
            self.color = PALETTE[0][1]
            self.hoop = tk.StringVar(value='200 × 200')
            self.grid_on = tk.BooleanVar(value=True)
            self.snap_on = tk.BooleanVar(value=False)
            self.stitch_view = tk.BooleanVar(value=True)
            self.merge = tk.BooleanVar(value=True)
            self.fabric = tk.StringVar(value=FABRIC_CHOICES[0][1])
            self.optimize = tk.BooleanVar(value=True)
            self.basting = tk.BooleanVar(value=False)
            self._gp = None
            self._build()
            self.after(150, self.fit)

        # ------------------------------------------------------------------ الواجهة
        def _build(self):
            right = tk.Frame(self, bg=C['surface'], width=250, highlightthickness=1, highlightbackground=C['border'])
            right.pack(side='right', fill='y')
            right.pack_propagate(False)
            sc = Scroll(right, C['surface'])
            sc.pack(fill='both', expand=True)
            self._toolbox(sc.inner)

            left = tk.Frame(self, bg=C['surface'], width=280, highlightthickness=1, highlightbackground=C['border'])
            left.pack(side='left', fill='y')
            left.pack_propagate(False)
            self._props_panel(left)

            mid = tk.Frame(self, bg=C['canvas'])
            mid.pack(side='right', fill='both', expand=True)
            self._topbar(mid)
            self.cv = tk.Canvas(mid, bg=C['paper'], highlightthickness=0, cursor='crosshair')
            self.cv.pack(fill='both', expand=True, padx=8)
            self.info = tk.Label(mid, text='', font=F['small'], bg=C['sunken'], fg=C['text2'], anchor='e', padx=10, pady=4)
            self.info.pack(fill='x', padx=8, pady=(0, 8))
            self.hint = tk.Label(mid, text=TOOL_HINT['select'], font=F['small'], bg=C['canvas'], fg=C['muted'], anchor='e')
            self.hint.pack(fill='x', padx=10, before=self.cv)
            cv = self.cv
            cv.bind('<Configure>', lambda e: self.redraw())
            cv.bind('<Button-1>', self.on_down)
            cv.bind('<B1-Motion>', self.on_drag)
            cv.bind('<ButtonRelease-1>', self.on_up)
            cv.bind('<Double-Button-1>', self.on_double)
            cv.bind('<Button-3>', self.on_right)
            cv.bind('<Motion>', self.on_move)
            cv.bind('<MouseWheel>', self.on_wheel)
            cv.bind('<Button-2>', lambda e: setattr(self, 'pan', (e.x, e.y, self.ox, self.oy)))
            cv.bind('<B2-Motion>', self.on_pan)
            self.SHORTCUTS = {'<Delete>': self.delete, '<Control-z>': self.undo, '<Control-y>': self.redo,
                              '<Control-c>': self.copy, '<Control-v>': self.paste, '<Control-d>': self.duplicate,
                              '<Control-a>': self.select_all, '<Return>': self.finish_draft, '<Escape>': self.cancel,
                              '<BackSpace>': self.back_point, '<Control-s>': self.save}
            for key, d in (('Left', (-1, 0)), ('Right', (1, 0)), ('Up', (0, 1)), ('Down', (0, -1))):
                self.SHORTCUTS['<%s>' % key] = lambda d=d: self.nudge(d, 0.5)
                self.SHORTCUTS['<Shift-%s>' % key] = lambda d=d: self.nudge(d, 5.0)
            top = self.winfo_toplevel()
            for seq, fn in self.SHORTCUTS.items():
                top.bind(seq, lambda e, f=fn: self._shortcut(e, f), add='+')

        def _shortcut(self, e, fn):
            """اختصارات لوحة المفاتيح تعمل في كل النافذة ما دامت هذه الخانة ظاهرة — إلا أثناء الكتابة في حقل."""
            if not self.winfo_ismapped():
                return None
            w = self.focus_get()
            if isinstance(w, (tk.Entry, tk.Text, tk.Spinbox, ttk.Entry, ttk.Spinbox, ttk.Combobox)):
                return None
            fn()
            return 'break'

        def _section(self, parent, title):
            f = tk.Frame(parent, bg=C['surface'], padx=12, pady=8)
            f.pack(fill='x')
            label(f, title, 'h3').pack(fill='x', pady=(0, 6))
            return f

        def _grid_buttons(self, parent, items, cols=3):
            g = tk.Frame(parent, bg=C['surface'])
            g.pack(fill='x')
            out = {}
            for i, (key, text, ic, cmd) in enumerate(items):
                b = Pill(g, text, cmd, kind='chip', icon=ic, padx=6, pady=5, radius=6)
                rtl = getattr(ns.get('i18n'), 'rtl', lambda: True)()
                b.grid(row=i // cols, column=(cols - 1 - i % cols) if rtl else i % cols, sticky='ew', padx=2, pady=2)
                out[key] = b
            for c in range(cols):
                g.grid_columnconfigure(c, weight=1)
            return out

        def _toolbox(self, p):
            s = self._section(p, 'أدوات الرسم')
            self.tool_btns = self._grid_buttons(s, [(k, t, ic, lambda k=k: self.set_tool(k)) for k, t, ic in TOOLS], cols=2)
            self.set_tool('select')

            s = self._section(p, 'اللون')
            g = tk.Frame(s, bg=C['surface'])
            g.pack(fill='x')
            self.swatches = []
            for i, (name, hx) in enumerate(PALETTE):
                b = tk.Canvas(g, width=34, height=24, bg=C['surface'], highlightthickness=0, cursor='hand2')
                b.grid(row=i // 5, column=4 - i % 5, padx=2, pady=2)
                b.bind('<Button-1>', lambda e, h=hx: self.set_color(h))
                self.swatches.append((b, hx))
            Pill(s, 'لون آخر…', self.pick_color, kind='ghost', padx=6, pady=3).pack(fill='x', pady=(4, 0))
            self._paint_swatches()

            s = self._section(p, 'أشكال جاهزة')
            self.shape_v = tk.StringVar(value=SHAPES[0][0])
            self.style_v = tk.StringVar(value=STYLES[0][0])
            self.shape_w = tk.DoubleVar(value=40)
            ttk.Combobox(s, textvariable=self.shape_v, values=[a for a, _ in SHAPES], state='readonly', justify='center').pack(fill='x', pady=2)
            ttk.Combobox(s, textvariable=self.style_v, values=[a for a, _ in STYLES], state='readonly', justify='center').pack(fill='x', pady=2)
            r = tk.Frame(s, bg=C['surface'])
            r.pack(fill='x', pady=2)
            tk.Label(r, text='العرض (مم)', font=F['small'], bg=C['surface'], fg=C['text2']).pack(side='right')
            ttk.Spinbox(r, from_=3, to=1000, textvariable=self.shape_w, width=7, justify='center').pack(side='left')
            Pill(s, 'أضف الشكل', self.add_shape, kind='secondary', icon='＋').pack(fill='x', pady=(4, 0))

            s = self._section(p, 'نص')
            self.text_v = tk.StringVar(value='')
            self.font_v = tk.StringVar(value='Arial')
            self.text_h = tk.DoubleVar(value=15)
            ttk.Entry(s, textvariable=self.text_v, justify='right').pack(fill='x', pady=2)
            ttk.Combobox(s, textvariable=self.font_v, values=ns.get('FONTS', ['Arial']), justify='center').pack(fill='x', pady=2)
            r = tk.Frame(s, bg=C['surface'])
            r.pack(fill='x', pady=2)
            tk.Label(r, text='ارتفاع الحرف (مم)', font=F['small'], bg=C['surface'], fg=C['text2']).pack(side='right')
            ttk.Spinbox(r, from_=4, to=300, textvariable=self.text_h, width=7, justify='center').pack(side='left')
            self.text_r = tk.DoubleVar(value=0)
            r = tk.Frame(s, bg=C['surface'])
            r.pack(fill='x', pady=2)
            tk.Label(r, text='نصف قطر القوس (0 = مستقيم، سالب = تحت)', font=F['small'], bg=C['surface'], fg=C['text2'],
                     wraplength=150, justify='right').pack(side='right')
            ttk.Spinbox(r, from_=-500, to=500, increment=5, textvariable=self.text_r, width=7, justify='center').pack(side='left')
            Pill(s, 'أضف النص', self.add_text, kind='secondary', icon='＋').pack(fill='x', pady=(4, 0))

            s = self._section(p, 'مونوغرام')
            self.mono_v = tk.StringVar(value='')
            self.mono_frame = tk.StringVar(value=i18n.tr(M.MONO_FRAMES[0][1]))
            self.mono_h = tk.DoubleVar(value=20)
            ttk.Entry(s, textvariable=self.mono_v, justify='center').pack(fill='x', pady=2)
            ttk.Combobox(s, textvariable=self.mono_frame, values=[i18n.tr(b) for _, b in M.MONO_FRAMES], state='readonly',
                         justify='center').pack(fill='x', pady=2)
            r = tk.Frame(s, bg=C['surface'])
            r.pack(fill='x', pady=2)
            tk.Label(r, text='ارتفاع الحرف (مم)', font=F['small'], bg=C['surface'], fg=C['text2']).pack(side='right')
            ttk.Spinbox(r, from_=6, to=200, textvariable=self.mono_h, width=7, justify='center').pack(side='left')
            Pill(s, 'أضف المونوغرام', self.add_monogram, kind='secondary', icon='❦').pack(fill='x', pady=(4, 0))

            s = self._section(p, 'الفصالة والمقاس')
            from dst_ai.patterns import pattern_masks as PM, sizing_table as SZ
            from dst_ai.patterns import full_set as FS
            from dst_ai.design import garments as GM
            self._garments = [(k, GM.G[k].get('ar', k)) for k in FS.PIECE_CUTS if k in GM.G]
            self._cuts = list(PM.CUTS.items())
            self._sizes = ['%d (%s)' % (z, SZ.LABELS[z]) for z in SZ.SIZES]
            self.pat_g = tk.StringVar(value=i18n.tr(self._garments[0][1]) if self._garments else '')
            self.pat_cut = tk.StringVar(value=i18n.tr(self._cuts[0][1]))
            self.pat_size = tk.StringVar(value=self._sizes[2])
            self.pat_motif = tk.DoubleVar(value=24)
            ttk.Combobox(s, textvariable=self.pat_g, values=[i18n.tr(b) for _, b in self._garments], state='readonly',
                         justify='center').pack(fill='x', pady=2)
            ttk.Combobox(s, textvariable=self.pat_cut, values=[i18n.tr(b) for _, b in self._cuts], state='readonly',
                         justify='center').pack(fill='x', pady=2)
            r = tk.Frame(s, bg=C['surface'])
            r.pack(fill='x', pady=2)
            tk.Label(r, text='المقاس', font=F['small'], bg=C['surface'], fg=C['text2']).pack(side='right')
            ttk.Combobox(r, textvariable=self.pat_size, values=self._sizes, state='readonly', width=9,
                         justify='center').pack(side='left')
            r = tk.Frame(s, bg=C['surface'])
            r.pack(fill='x', pady=2)
            tk.Label(r, text='حجم الوحدة (مم)', font=F['small'], bg=C['surface'], fg=C['text2']).pack(side='right')
            ttk.Spinbox(r, from_=6, to=120, textvariable=self.pat_motif, width=7, justify='center').pack(side='left')
            Pill(s, 'أضف الفصالة', self.add_pattern, kind='secondary', icon='⌗').pack(fill='x', pady=(4, 2))
            Pill(s, 'وزّع المحدد على الفصالة', self.layout_on_pattern, kind='secondary', icon='❀').pack(fill='x', pady=2)
            Pill(s, 'طقم كامل', self.full_set, kind='secondary', icon='▦').pack(fill='x', pady=2)
            tk.Label(s, text='الفصالة خطوط إرشاد لا تُطرّز. المقاس الأكبر = تكرارات أكثر بنفس حجم الوحدة (لا تمطيط).',
                     font=F['small'], bg=C['surface'], fg=C['text2'], wraplength=180, justify='right').pack(fill='x', pady=(2, 0))

            s = self._section(p, 'زخارف')
            self.motif_v = tk.StringVar(value=MOTIF_KINDS[0][0])
            self.motif_s = tk.DoubleVar(value=25)
            ttk.Combobox(s, textvariable=self.motif_v, values=[a for a, _ in MOTIF_KINDS], state='readonly', justify='center').pack(fill='x', pady=2)
            r = tk.Frame(s, bg=C['surface'])
            r.pack(fill='x', pady=2)
            tk.Label(r, text='المقاس (مم)', font=F['small'], bg=C['surface'], fg=C['text2']).pack(side='right')
            ttk.Spinbox(r, from_=3, to=300, textvariable=self.motif_s, width=7, justify='center').pack(side='left')
            Pill(s, 'زخرفة من مكتبتي', self.add_library_motif, kind='secondary', icon='❀').pack(fill='x', pady=2)
            Pill(s, 'زخرفة جديدة (المولّد)', self.add_generated_motif, kind='secondary', icon='✦').pack(fill='x', pady=2)

            s = self._section(p, 'استيراد')
            Pill(s, 'ملف تطريز (DST/PES/EMB…)', self.import_file, kind='secondary', icon='⇩').pack(fill='x', pady=2)
            Pill(s, 'صورة للتتبّع (خلفية)', self.import_image, kind='secondary', icon='▣').pack(fill='x', pady=2)
            Pill(s, 'إزالة الصورة', self.clear_image, kind='ghost', padx=6, pady=3).pack(fill='x')

        def _topbar(self, mid):
            bar = tk.Frame(mid, bg=C['canvas'], pady=8)
            bar.pack(fill='x', padx=8)
            row1 = ns['Flow'](bar, gap=4)              # يلتف إن ضاق العرض
            row1.pack(fill='x')
            row0 = tk.Frame(bar, bg=C['canvas'])          # خيارات العرض والطارة في سطر مستقل
            row0.pack(fill='x', pady=(6, 0))
            row2 = ns['Flow'](bar, gap=3)
            row2.pack(fill='x', pady=(6, 0))
            for text, ic, cmd, kind in (('حفظ', '💾', self.save, 'primary'), ('فحص الماكينة', '✔', self.check, 'secondary'),
                                        ('محاكاة', '▶', self.simulate, 'secondary'), ('فتح مشروع', '📂', self.open_project, 'ghost'),
                                        ('جديد', '🗋', self.new, 'ghost')):
                row1.add(Pill(row1, text, cmd, kind=kind, icon=ic, padx=10, pady=5))
            for text, var in (('غرز', self.stitch_view), ('شبكة', self.grid_on), ('التقاط', self.snap_on),
                              ('دمج الألوان', self.merge), ('مسار ذكي', self.optimize), ('غرزة تثبيت', self.basting)):
                ttk.Checkbutton(row0, text=text, variable=var, command=self.redraw).pack(side='right', padx=4)
            tk.Label(row0, text='القماش', font=F['small'], bg=C['canvas'], fg=C['text2']).pack(side='right', padx=(8, 2))
            fb = ttk.Combobox(row0, textvariable=self.fabric, values=[i18n.tr(b) for _, b in FABRIC_CHOICES], state='readonly',
                              width=14, justify='center')
            fb.pack(side='right')
            fb.bind('<<ComboboxSelected>>', lambda e: self.redraw())
            tk.Label(row0, text='الطارة (مم)', font=F['small'], bg=C['canvas'], fg=C['text2']).pack(side='right', padx=(8, 2))
            cb = ttk.Combobox(row0, textvariable=self.hoop, values=list(HOOPS), state='readonly', width=16, justify='center')
            cb.pack(side='right')
            cb.bind('<<ComboboxSelected>>', lambda e: self.fit())
            acts = [('↶', 'تراجع', self.undo), ('↷', 'إعادة', self.redo), ('⧉', 'تكرار', self.duplicate),
                    ('🗑', 'حذف', self.delete), ('⇋', 'مرآة', self.mirror), ('↔', 'قلب أفقي', lambda: self.flip(True)),
                    ('↕', 'قلب عمودي', lambda: self.flip(False)), ('⟲', '-15°', lambda: self.rotate(15)),
                    ('⟳', '+15°', lambda: self.rotate(-15)), ('⋯', 'تكرار خطي', self.repeat_linear),
                    ('✺', 'تكرار دائري', self.repeat_circular), ('⊞', 'توسيط', self.center_sel),
                    ('⫷', 'محاذاة', self.align_menu), ('▲', 'تقديم', lambda: self.order(1)),
                    ('▼', 'تأخير', lambda: self.order(-1)), ('⤢', 'ملاءمة العرض', self.fit),
                    ('⊕', 'دمج الأشكال', self.weld), ('◩', 'قص التداخل', self.trim),
                    ('⌾', 'إطار موازٍ', self.offset_sel), ('✿', 'كاليدوسكوب', self.kaleidoscope_sel),
                    ('⊖', 'تفريغ ثقب', self.punch_hole_sel), ('◎', 'معاينة واقعية', self.true_view),
                    ('👥', 'أسماء الفريق', self.team_names), ('◇', 'قالب الأحجار', self.bling),
                    ('⊟', 'تقسيم حسب الطارة', self.split_hoop), ('💰', 'السعر والعرض', self.quote)]
            for ic, text, cmd in acts:          # تلتف على سطرين في الشاشات الضيقة
                row2.add(Pill(row2, text, cmd, kind='chip', icon=ic, padx=6, pady=3, radius=6))

        def _props_panel(self, left):
            top = tk.Frame(left, bg=C['surface'], padx=12, pady=10)
            top.pack(fill='x')
            label(top, 'الخصائص', 'h3').pack(fill='x')
            self.props = tk.Frame(left, bg=C['surface'], padx=12)
            self.props.pack(fill='x')
            tk.Frame(left, bg=C['border'], height=1).pack(fill='x', pady=8)
            lt = tk.Frame(left, bg=C['surface'], padx=12)
            lt.pack(fill='both', expand=True)
            label(lt, 'ترتيب التطريز (الأول يُطرَّز أولاً)', 'h3').pack(fill='x')
            self.tree = ttk.Treeview(lt, columns=('vis', 'type', 'name'), show='headings', height=14, selectmode='extended')
            for c, t, w in (('vis', '👁', 30), ('type', 'النوع', 60), ('name', 'الاسم', 150)):
                self.tree.heading(c, text=t)
                self.tree.column(c, width=w, anchor='center')
            self.tree.pack(fill='both', expand=True, pady=6)
            self.tree.bind('<<TreeviewSelect>>', self._tree_select)
            self.tree.bind('<Double-Button-1>', self._tree_toggle)
            self.show_props()

        # ------------------------------------------------------------------ تحويل الإحداثيات
        def to_mm(self, x, y):
            mx, my = (x - self.ox) / self.z, (self.oy - y) / self.z
            if self.snap_on.get():
                step = self._grid_step()
                mx, my = round(mx / step) * step, round(my / step) * step
            return mx, my

        def to_px(self, x, y):
            return self.ox + x * self.z, self.oy - y * self.z

        def _grid_step(self):
            return 1.0 if self.z > 8 else 5.0 if self.z > 2.5 else 10.0 if self.z > 0.8 else 50.0

        def fit(self):
            W, H = max(self.cv.winfo_width(), 200), max(self.cv.winfo_height(), 200)
            hw, hh = HOOPS[self.hoop.get()]
            x0, y0, x1, y1 = -hw / 2, -hh / 2, hw / 2, hh / 2
            if self.objs:
                a, b, c, d = M.bbox(self.objs)
                x0, y0, x1, y1 = min(x0, a), min(y0, b), max(x1, c), max(y1, d)
            self.z = min((W - 40) / max(x1 - x0, 1), (H - 40) / max(y1 - y0, 1))
            self.ox = W / 2 - (x0 + x1) / 2 * self.z
            self.oy = H / 2 + (y0 + y1) / 2 * self.z
            self.redraw()

        # ------------------------------------------------------------------ الرسم على اللوحة
        def _stitch_lines(self, o):
            key = (o['type'], o['color'], str(o['rings']), str(sorted(o['p'].items())))
            hit = self.cache.get(id(o))
            if hit and hit[0] == key:
                return hit[1]
            pat = eng.Pattern()
            pat.set_color(o['color'])
            try:
                M.emit(pat, o)
            except Exception:
                pass
            pat.finish()
            lines = [(col, run) for col, runs in pat.blocks() for run in runs]
            self.cache[id(o)] = (key, lines)
            return lines

        def redraw(self):
            cv = self.cv
            cv.delete('all')
            W, H = cv.winfo_width(), cv.winfo_height()
            if self.bg_img is not None:
                self._draw_bg()
            if self.grid_on.get():
                step = self._grid_step()
                x0, y1 = self.to_mm(0, 0) if not self.snap_on.get() else ((0 - self.ox) / self.z, self.oy / self.z)
                x1, y0 = (W - self.ox) / self.z, (self.oy - H) / self.z
                k = math.floor(x0 / step)
                while k * step <= x1:
                    px = self.to_px(k * step, 0)[0]
                    cv.create_line(px, 0, px, H, fill=C['grid'] if k % 5 else C['grid2'])
                    k += 1
                k = math.floor(y0 / step)
                while k * step <= y1:
                    py = self.to_px(0, k * step)[1]
                    cv.create_line(0, py, W, py, fill=C['grid'] if k % 5 else C['grid2'])
                    k += 1
            hw, hh = HOOPS[self.hoop.get()]
            a, b = self.to_px(-hw / 2, hh / 2)
            c, d = self.to_px(hw / 2, -hh / 2)
            cv.create_rectangle(a, b, c, d, outline=C['gold'], width=2, dash=(6, 4))
            cx, cy = self.to_px(0, 0)
            cv.create_line(cx, b, cx, d, fill=C['gold_soft'], dash=(2, 4))
            cv.create_line(a, cy, c, cy, fill=C['gold_soft'], dash=(2, 4))
            for o in self.objs:
                if o.get('hidden'):
                    continue
                if self.stitch_view.get():
                    w = 1 if self.z < 4 else 2
                    for col, run in self._stitch_lines(o):
                        pts = [v for q in run for v in self.to_px(*q)]
                        if len(pts) >= 4:
                            cv.create_line(*pts, fill=col, width=w)
                else:
                    for r in o['rings']:
                        pts = [v for q in r for v in self.to_px(*q)]
                        if len(pts) >= 4:
                            if o['type'] == 'fill':
                                cv.create_polygon(*pts, fill=o['color'], outline=o['color'], stipple='gray50')
                            else:
                                cv.create_line(*pts, fill=o['color'], width=max(1, o['p'].get('width', 1) * self.z) if o['type'] == 'satin' else 2)
            self._draw_selection()
            if self.draft:
                pts = [v for q in self.draft for v in self.to_px(*q)]
                if getattr(self, 'mouse_mm', None):
                    pts += list(self.to_px(*self.mouse_mm))
                if len(pts) >= 4:
                    cv.create_line(*pts, fill=C['burg'], width=2, dash=(4, 2))
                for q in self.draft:
                    x, y = self.to_px(*q)
                    cv.create_rectangle(x - 3, y - 3, x + 3, y + 3, fill='white', outline=C['burg'])
            if self.drag and self.drag[0] in ('measure', 'band'):
                x0, y0, x1, y1 = self.drag[1]
                if self.drag[0] == 'measure':
                    cv.create_line(x0, y0, x1, y1, fill=C['burg'], width=2, arrow='both')
                    a, b = self.to_mm(x0, y0), self.to_mm(x1, y1)
                    cv.create_text((x0 + x1) / 2, (y0 + y1) / 2 - 12, text='%.1f مم' % math.dist(a, b),
                                   font=F['bodym'], fill=C['burg'])
                else:
                    cv.create_rectangle(x0, y0, x1, y1, outline=C['gold'], dash=(3, 3))
            self.update_info()

        def _draw_selection(self):
            if not self.sel:
                return
            cv = self.cv
            x0, y0, x1, y1 = M.bbox(self.sel)
            a, b = self.to_px(x0, y1)
            c, d = self.to_px(x1, y0)
            cv.create_rectangle(a - 4, b - 4, c + 4, d + 4, outline=C['burg'], dash=(4, 3))
            if self.tool == 'nodes':
                for o in self.sel:
                    for r in o['rings']:
                        for q in r[:: max(1, len(r) // 200)]:
                            x, y = self.to_px(*q)
                            cv.create_rectangle(x - 3, y - 3, x + 3, y + 3, fill='white', outline=C['burg'])
            elif self.tool == 'select':
                self.handles = {'scale': (c + 4, d + 4), 'rotate': ((a + c) / 2, b - 22)}
                x, y = self.handles['scale']
                cv.create_rectangle(x - 5, y - 5, x + 5, y + 5, fill=C['burg'], outline='white')
                x, y = self.handles['rotate']
                cv.create_line(x, y, x, b - 4, fill=C['burg'])
                cv.create_oval(x - 6, y - 6, x + 6, y + 6, fill='white', outline=C['burg'], width=2)

        def _draw_bg(self):
            from PIL import ImageTk
            im, wmm, (cx, cy) = self.bg_img
            w = max(1, int(wmm * self.z))
            h = max(1, int(w * im.height / im.width))
            if w > 6000 or h > 6000:
                return
            self._bg_tk = ImageTk.PhotoImage(im.resize((w, h)))
            x, y = self.to_px(cx, cy)
            self.cv.create_image(x, y, image=self._bg_tk)

        def update_info(self):
            if not self.objs:
                self.info.config(text='لوحة فارغة — اختر أداة من اليمين وابدأ الرسم')
                return
            try:
                pat = self.pattern()
                s = M.stats(pat)
                txt = '%s غرزة · %d لون · %.0f × %.0f مم · قص %d · حوالي %s دقيقة على 700 غرزة/د' % (
                    format(s['stitches'], ','), s['colors'], s['w_mm'], s['h_mm'], s['trims'], s['minutes'])
                hw, hh = HOOPS[self.hoop.get()]
                if s['w_mm'] > hw or s['h_mm'] > hh:
                    txt += '   ⚠ أكبر من الطارة'
            except Exception as ex:
                txt = 'خطأ: %s' % ex
            if self.sel:
                x0, y0, x1, y1 = M.bbox(self.sel)
                txt = 'المحدد: %d · %.1f × %.1f مم   |   ' % (len(self.sel), x1 - x0, y1 - y0) + txt
            self.info.config(text=txt)

        # ------------------------------------------------------------------ الأدوات
        def set_tool(self, key):
            if self.draft and key != self.tool:
                self.finish_draft()
            self.tool = key
            for k, b in self.tool_btns.items():
                b.set(kind='chip_on' if k == key else 'chip')
            if hasattr(self, 'hint'):
                self.hint.config(text=TOOL_HINT[key])
                self.redraw()

        def _paint_swatches(self):
            for b, hx in self.swatches:
                b.delete('all')
                on = hx.lower() == self.color.lower()
                b.create_rectangle(2, 2, 32, 22, fill=hx, outline=C['text'] if on else C['border2'], width=3 if on else 1)

        def set_color(self, hx):
            self.color = hx
            self._paint_swatches()
            if self.sel:
                self.commit()
                for o in self.sel:
                    o['color'] = hx
                self.changed()

        def pick_color(self):
            c = colorchooser.askcolor(self.color, parent=self)[1]
            if c:
                self.set_color(c)

        def commit(self):
            """لقطة قبل أي تعديل (للتراجع)."""
            self.hist.push(self.objs)

        def changed(self, refit=False):
            self.refresh_tree()
            self.show_props()
            self.fit() if refit else self.redraw()

        def add(self, objs, select=True):
            self.commit()
            self.objs += objs
            if select:
                self.sel = list(objs)
            self.changed()

        def _place(self):
            """مكان الإضافة: مركز الطارة أو بجانب المحدد."""
            if self.sel:
                x0, y0, x1, y1 = M.bbox(self.sel)
                return x1 + 10, (y0 + y1) / 2
            return 0.0, 0.0

        def add_shape(self):
            kind = dict(SHAPES)[self.shape_v.get()]
            style = dict(STYLES)[self.style_v.get()]
            x, y = self._place()
            o = M.shape(kind, x, y, float(self.shape_w.get()), style=style, color=self.color)
            o['name'] = self.shape_v.get()
            self.add([o])

        def add_text(self):
            t = self.text_v.get().strip()
            if not t:
                messagebox.showinfo('نص', 'اكتب النص أولاً', parent=self)
                return
            x, y = self._place()
            try:
                rad = float(self.text_r.get() or 0)
                fn = self.font_v.get() or 'Arial'
                if abs(rad) >= 1:
                    self.add([M.text_arc(t, x, y, float(self.text_h.get()), rad, font=fn, color=self.color)])
                else:
                    self.add([M.text(t, x, y, float(self.text_h.get()), font=fn, color=self.color)])
            except Exception as ex:
                messagebox.showerror('نص', str(ex), parent=self)

        def add_library_motif(self):
            lib = self.app.lib
            if not lib or not lib.motifs:
                messagebox.showinfo('زخارف', 'المكتبة ما زالت تُفهرس، انتظر قليلاً', parent=self)
                return
            kind = dict(MOTIF_KINDS)[self.motif_v.get()]
            ms = [m for m in lib.motifs if m.get('kind') == kind] or lib.motifs
            m = random.choice(ms)
            x, y = self._place()
            o = M.from_motif(m, x, y, size=float(self.motif_s.get()), color=self.color)
            o['name'] = '%s (%s)' % (self.motif_v.get(), os.path.splitext(m.get('src', ''))[0][:18])
            self.add([o])

        def add_generated_motif(self):
            try:
                from dst_ai.ai import motifgen
                if not motifgen.available():
                    raise RuntimeError('مولّد الزخارف غير مدرَّب بعد: ضع motifgen.npz في models')
                kind = dict(MOTIF_KINDS)[self.motif_v.get()]
                m = motifgen.generate(kind, size_mm=float(self.motif_s.get()), n=4, fresh=True)
                if not m:
                    raise RuntimeError('لم يخرج المولّد زخرفة مقبولة هذه المرة، جرّب مرة أخرى')
            except Exception as ex:
                messagebox.showinfo('المولّد', str(ex), parent=self)
                return
            x, y = self._place()
            o = M.from_motif(m, x, y, size=float(self.motif_s.get()), color=self.color)
            o['name'] = '%s جديدة' % self.motif_v.get()
            self.add([o])

        def import_file(self):
            path = filedialog.askopenfilename(parent=self, title='ملف تطريز', filetypes=[
                ('ملفات تطريز', '*.dst *.pes *.jef *.exp *.vp3 *.xxx *.emb *.DST *.PES *.EMB'), ('الكل', '*.*')])
            if not path:
                return
            try:
                pat = pattern_from_dst(path)
                objs = M.from_pattern(pat, color=None, name=os.path.basename(path))
                M.move(objs, *[-v for v in M.center(objs)])
                self.add(objs)
                self.fit()
            except Exception as ex:
                messagebox.showerror('استيراد', 'تعذّر فتح الملف: %s' % ex, parent=self)

        def import_image(self):
            path = filedialog.askopenfilename(parent=self, title='صورة للتتبّع',
                                              filetypes=[('صور', '*.png *.jpg *.jpeg *.bmp *.gif *.webp'), ('الكل', '*.*')])
            if not path:
                return
            try:
                from PIL import Image
                im = Image.open(path).convert('RGB')
                im.thumbnail((2000, 2000))
                im = Image.blend(im, Image.new('RGB', im.size, (255, 255, 255)), 0.45)   # شفافية للتتبّع
                w = simpledialog.askfloat('عرض الصورة', 'عرض الصورة على القماش (مم):', parent=self, initialvalue=150,
                                          minvalue=5, maxvalue=2000)
                if not w:
                    return
                self.bg_img = (im, w, (0.0, 0.0))
                self._photo_sampler()
                self.fit()
            except Exception as ex:
                messagebox.showerror('صورة', str(ex), parent=self)

        def _photo_sampler(self):
            """عتمة صورة التتبّع عند (x, y) بالمم — تستعملها «الساتان الفوتوغرافي»."""
            from dst_ai.design import stitch_types as ST
            if self.bg_img is None:
                ST.PHOTO = None
                return
            im, wmm, (cx, cy) = self.bg_img
            L = (np.asarray(im.convert('L'), float) - 114.75) / 0.55        # نلغي تفتيح التتبّع
            H, W = L.shape
            hmm = wmm * H / W

            def dark(x, y):
                i, j = int((cy - y) / hmm * H + H / 2), int((x - cx) / wmm * W + W / 2)
                if 0 <= i < H and 0 <= j < W:
                    return 1.0 - max(0.0, min(255.0, L[i, j])) / 255.0
                return 0.0
            ST.PHOTO = dark

        def clear_image(self):
            self.bg_img = None
            self._photo_sampler()
            self.redraw()

        # ------------------------------------------------------------------ أوامر التعديل
        def _need_sel(self):
            if not self.sel:
                self.app.set_status('اختر كائناً أولاً (أداة التحديد)')
                return False
            return True

        def delete(self):
            if self.draft:
                return self.back_point()
            if not self._need_sel():
                return
            self.commit()
            ids = {id(o) for o in self.sel}
            self.objs = [o for o in self.objs if id(o) not in ids]
            self.sel = []
            self.changed()

        def _restore(self, objs):
            if objs is not None:
                self.objs, self.sel = objs, []
                self.cache.clear()
                self.changed()

        def undo(self):
            self._restore(self.hist.undo(self.objs))

        def redo(self):
            self._restore(self.hist.redo(self.objs))

        def copy(self):
            if self._need_sel():
                self.clip = copy.deepcopy(self.sel)

        def paste(self):
            if self.clip:
                self.add(M.duplicate(self.clip, 5, -5))

        def duplicate(self):
            if self._need_sel():
                self.add(M.duplicate(self.sel, 8, -8))

        def select_all(self):
            self.sel = list(self.objs)
            self.show_props()
            self.redraw()

        def nudge(self, d, step):
            if self.sel:
                self.commit()
                M.move(self.sel, d[0] * step, d[1] * step)
                self.redraw()

        def mirror(self):
            """نسخة معكوسة حول محور الطارة العمودي (تناظر يمين/يسار كما في الكاراكو)."""
            if self._need_sel():
                self.add(M.mirror_copy(self.sel, axis_x=0.0))

        def flip(self, horizontal):
            if self._need_sel():
                self.commit()
                M.flip(self.sel, horizontal)
                self.changed()

        def rotate(self, deg):
            if self._need_sel():
                self.commit()
                M.rotate(self.sel, deg)
                self.changed()

        def repeat_linear(self):
            if not self._need_sel():
                return
            n = simpledialog.askinteger('تكرار خطي', 'عدد النسخ الكلي:', parent=self, initialvalue=5, minvalue=2, maxvalue=200)
            if not n:
                return
            x0, y0, x1, y1 = M.bbox(self.sel)
            gap = simpledialog.askfloat('تكرار خطي', 'المسافة بين النسخ (مم)، موجبة يميناً:', parent=self,
                                        initialvalue=round(x1 - x0 + 5, 1))
            if gap is None:
                return
            vertical = messagebox.askyesno('تكرار خطي', 'تكرار عمودي؟ (لا = أفقي)', parent=self)
            self.add(M.repeat_linear(self.sel, n, 0 if vertical else gap, -gap if vertical else 0), select=False)
            self.fit()

        def repeat_circular(self):
            if not self._need_sel():
                return
            n = simpledialog.askinteger('تكرار دائري', 'عدد النسخ حول مركز الطارة:', parent=self, initialvalue=8,
                                        minvalue=2, maxvalue=120)
            if n:
                self.add(M.repeat_circular(self.sel, n, about=(0.0, 0.0)), select=False)

        def center_sel(self):
            if self._need_sel():
                self.commit()
                cx, cy = M.center(self.sel)
                M.move(self.sel, -cx, -cy)
                self.changed()

        def align_menu(self):
            if not self._need_sel():
                return
            m = tk.Menu(self, tearoff=0, font=F['body'])
            for text, how in (('يسار', 'left'), ('يمين', 'right'), ('أعلى', 'top'), ('أسفل', 'bottom'),
                              ('وسط أفقي', 'hcenter'), ('وسط عمودي', 'vcenter')):
                m.add_command(label=text, command=lambda h=how: self._align(h))
            m.tk_popup(self.winfo_pointerx(), self.winfo_pointery())

        def _align(self, how):
            self.commit()
            M.align(self.sel, how)
            self.changed()

        def order(self, d):
            if not self._need_sel():
                return
            self.commit()
            idx = sorted(self.objs.index(o) for o in self.sel)
            for i in (reversed(idx) if d > 0 else idx):
                j = i + d
                if 0 <= j < len(self.objs):
                    self.objs[i], self.objs[j] = self.objs[j], self.objs[i]
            self.changed()

        def new(self):
            if self.objs and not messagebox.askyesno('جديد', 'مسح اللوحة؟ (يمكن التراجع)', parent=self):
                return
            self.commit()
            self.objs, self.sel, self.path = [], [], None
            self.changed(refit=True)

        # ------------------------------------------------------------------ الفأرة
        def hit(self, x, y):
            """الكائن تحت المؤشر فعلاً: داخل التعبئة أو قرب خط الغرز (الأعلى في الترتيب يفوز عند التساوي)."""
            mx, my = (x - self.ox) / self.z, (self.oy - y) / self.z
            tol = 6 / self.z
            best = None
            for o in reversed(self.objs):
                if o.get('hidden'):
                    continue
                x0, y0, x1, y1 = M.bbox([o])
                if not (x0 - tol <= mx <= x1 + tol and y0 - tol <= my <= y1 + tol):
                    continue
                d = M.hit_distance(o, mx, my)
                if d <= tol and (best is None or d < best[0] - 1e-9):
                    best = (d, o)
            return best[1] if best else None

        def on_down(self, e):
            self.cv.focus_set()
            if self.tool == 'knife':
                self.draft.append(self.to_mm(e.x, e.y))
                if len(self.draft) >= 2:
                    self.knife_cut(self.draft[0], self.draft[1])
                self.redraw()
                return
            if self.tool in DRAW_TOOLS:
                self.draft.append(self.to_mm(e.x, e.y))
                self.redraw()
                return
            if self.tool == 'measure':
                self.drag = ('measure', [e.x, e.y, e.x, e.y])
                return
            if self.tool == 'free':
                self.draft = [self.to_mm(e.x, e.y)]
                self.drag = ('free',)
                return
            if self.tool == 'nodes':
                n = self._node_at(e.x, e.y)
                if n:
                    self.commit()
                    self.drag = ('node', n)
                    return
                if self.sel and self._edge_at(e.x, e.y):
                    return                       # على حافة الشكل المحدد: نبقيه (لإضافة نقطة بالنقر المزدوج)
                o = self.hit(e.x, e.y)
                self.sel = [o] if o else []
                self.show_props()
                self.redraw()
                return
            h = getattr(self, 'handles', {})
            if self.sel:
                for k, (hx, hy) in h.items():
                    if abs(e.x - hx) < 9 and abs(e.y - hy) < 9:
                        self.commit()
                        c = M.center(self.sel)
                        self.drag = (k, (e.x, e.y), c, copy.deepcopy(self.sel))
                        return
            o = self.hit(e.x, e.y)
            if o is None:
                if not (e.state & 1):
                    self.sel = []
                self.drag = ('band', [e.x, e.y, e.x, e.y])
            else:
                if e.state & 1:
                    self.sel = [s for s in self.sel if s is not o] if o in self.sel else self.sel + [o]
                elif o not in self.sel:
                    self.sel = [o]
                self.commit()
                self.drag = ('move', self.to_mm(e.x, e.y), False)
            self.show_props()
            self.redraw()

        def on_drag(self, e):
            if not self.drag:
                return
            k = self.drag[0]
            if k in ('measure', 'band'):
                self.drag[1][2:] = [e.x, e.y]
            elif k == 'free':
                p = self.to_mm(e.x, e.y)
                if math.dist(self.draft[-1], p) * self.z >= 4:      # نقطة كل 4 بكسل
                    self.draft.append(p)
            elif k == 'move':
                p = self.to_mm(e.x, e.y)
                M.move(self.sel, p[0] - self.drag[1][0], p[1] - self.drag[1][1])
                self.drag = ('move', p, True)
            elif k == 'scale':
                _, (sx, sy), (cx, cy), orig = self.drag
                px, py = self.to_px(cx, cy)
                f = max(0.02, math.dist((e.x, e.y), (px, py)) / max(1, math.dist((sx, sy), (px, py))))
                self._reset_sel(orig)
                M.scale(self.sel, f, about=(cx, cy))
            elif k == 'rotate':
                _, (sx, sy), (cx, cy), orig = self.drag
                px, py = self.to_px(cx, cy)
                a = math.degrees(math.atan2(-(e.y - py), e.x - px) - math.atan2(-(sy - py), sx - px))
                if e.state & 1:
                    a = round(a / 15) * 15
                self._reset_sel(orig)
                M.rotate(self.sel, a, about=(cx, cy))
            elif k == 'node':
                o, ri, pi = self.drag[1]
                M.move_point(o, ri, pi, *self.to_mm(e.x, e.y))
            self.redraw()

        def _reset_sel(self, orig):
            for o, src in zip(self.sel, orig):
                o['rings'] = copy.deepcopy(src['rings'])
                o['p'] = copy.deepcopy(src['p'])

        def on_up(self, e):
            d, self.drag = self.drag, None
            if not d:
                return
            if d[0] == 'free':
                pts, self.draft = self.draft, []
                if len(pts) >= 3:
                    pts = M.simplify(pts, 0.25)
                    o = M.new_obj('run', [pts], self.color, name='%s %d' % ('رسم حر', len(self.objs) + 1), smooth=True)
                    self.add([o])
                else:
                    self.redraw()
                return
            if d[0] == 'band':
                x0, y0, x1, y1 = d[1]
                if abs(x1 - x0) > 4 and abs(y1 - y0) > 4:
                    a, b = (min(x0, x1) - self.ox) / self.z, (self.oy - max(y0, y1)) / self.z
                    c, dd = (max(x0, x1) - self.ox) / self.z, (self.oy - min(y0, y1)) / self.z
                    for o in self.objs:
                        ox0, oy0, ox1, oy1 = M.bbox([o])
                        if a <= ox0 and ox1 <= c and b <= oy0 and oy1 <= dd and o not in self.sel and not o.get('hidden'):
                            self.sel.append(o)
            elif d[0] == 'move' and not d[2]:
                self.hist.undo_s.pop() if self.hist.undo_s else None      # نقرة بلا تحريك: لا لقطة
            if d[0] in ('scale', 'rotate', 'node', 'move'):
                self.show_props()
            self.redraw()

        def on_double(self, e):
            if self.tool in ('run', 'satin', 'fill', 'column'):
                # Tk يرسل النقر المزدوج بدل النقرة الثانية: نضيف النقطة إن لم تكن آخر نقطة ثم ننهي
                p = self.to_mm(e.x, e.y)
                if not self.draft or math.dist(self.draft[-1], p) > 3 / self.z:
                    self.draft.append(p)
                self.finish_draft()
            elif self.tool == 'nodes' and self.sel:
                seg = self._edge_at(e.x, e.y)
                if seg:
                    self.commit()
                    M.insert_point(*seg)
                    self.redraw()
            elif self.tool == 'select':
                o = self.hit(e.x, e.y)
                if o:
                    self.sel = [o]
                    self.set_tool('nodes')

        def on_right(self, e):
            if self.tool in ('run', 'satin', 'fill', 'column') and self.draft:
                self.finish_draft()
            elif self.tool == 'nodes':
                n = self._node_at(e.x, e.y)
                if n:
                    self.commit()
                    M.delete_point(*n)
                    self.redraw()

        def on_move(self, e):
            mm = self.to_mm(e.x, e.y)
            self.app.set_status('X %.1f   Y %.1f مم' % mm)
            if self.draft:
                self.mouse_mm = mm
                self.redraw()

        def on_wheel(self, e):
            f = 1.15 if e.delta > 0 else 1 / 1.15
            self.ox = e.x - (e.x - self.ox) * f
            self.oy = e.y - (e.y - self.oy) * f
            self.z *= f
            self.redraw()

        def on_pan(self, e):
            x0, y0, ox, oy = self.pan
            self.ox, self.oy = ox + e.x - x0, oy + e.y - y0
            self.redraw()

        def _node_at(self, x, y):
            for o in self.sel:
                for ri, r in enumerate(o['rings']):
                    for pi, q in enumerate(r):
                        px, py = self.to_px(*q)
                        if abs(px - x) < 6 and abs(py - y) < 6:
                            return o, ri, pi
            return None

        def _edge_at(self, x, y):
            best = None
            for o in self.sel:
                for ri, r in enumerate(o['rings']):
                    for pi in range(len(r) - (0 if o['type'] == 'fill' else 1)):
                        a, b = self.to_px(*r[pi]), self.to_px(*r[(pi + 1) % len(r)])
                        L2 = (b[0] - a[0]) ** 2 + (b[1] - a[1]) ** 2 or 1
                        t = max(0, min(1, ((x - a[0]) * (b[0] - a[0]) + (y - a[1]) * (b[1] - a[1])) / L2))
                        d = math.dist((x, y), (a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1])))
                        if d < 8 and (best is None or d < best[0]):
                            best = (d, (o, ri, pi))
            return best[1] if best else None

        # ------------------------------------------------------------------ الرسم الحر
        def finish_draft(self):
            pts, self.draft, self.mouse_mm = self.draft, [], None
            kind = self.tool
            need = {'fill': 3, 'column': 4}.get(kind, 2)
            if kind not in ('run', 'satin', 'fill', 'column') or len(pts) < need:
                self.redraw()
                return
            rings = [pts[0::2], pts[1::2]] if kind == 'column' else [pts]     # العمود: نقاط متناوبة على السكتين
            o = M.new_obj(kind, rings, self.color, name='%s %d' % (M.TYPE_AR[kind], len(self.objs) + 1))
            self.add([o])

        def cancel(self):
            if self.draft:
                self.draft = []
            else:
                self.sel = []
                self.show_props()
            self.redraw()

        def back_point(self):
            if self.draft:
                self.draft.pop()
                self.redraw()

        # ------------------------------------------------------------------ الخصائص وقائمة الكائنات
        def refresh_tree(self):
            self.tree.delete(*self.tree.get_children())
            self._tree_ids = {}
            for i, o in enumerate(self.objs):
                iid = self.tree.insert('', 'end', values=('—' if o.get('hidden') else '👁', M.TYPE_AR[o['type']],
                                                          '%d. %s' % (i + 1, o['name'])))
                self._tree_ids[iid] = o
            self._sync_tree()

        def _sync_tree(self):
            """قائمة الترتيب تتبع التحديد في اللوحة (بلا أن ترسل تحديدها القديم من جديد)."""
            ids = [i for i, o in getattr(self, '_tree_ids', {}).items() if any(o is s for s in self.sel)]
            if set(self.tree.selection()) == set(ids):
                return
            self._syncing = True
            self.tree.selection_set(ids)
            self.after_idle(lambda: setattr(self, '_syncing', False))

        def _tree_select(self, _=None):
            if getattr(self, '_syncing', False):
                return
            ids = self.tree.selection()
            sel = [self._tree_ids[i] for i in ids if i in getattr(self, '_tree_ids', {})]
            if [id(o) for o in sel] != [id(o) for o in self.sel]:
                self.sel = sel
                self.show_props()
                self.redraw()

        def _tree_toggle(self, e):
            iid = self.tree.identify_row(e.y)
            o = getattr(self, '_tree_ids', {}).get(iid)
            if o is not None:
                self.commit()
                o['hidden'] = not o.get('hidden')
                self.changed()

        def show_props(self):
            if hasattr(self, '_tree_ids'):
                self._sync_tree()
            for w in self.props.winfo_children():
                w.destroy()
            p = self.props
            if not self.sel:
                label(p, 'لا شيء محدد.\nارسم أو أضف كائناً ثم انقر عليه لتعديل خصائصه.', 'small', 'muted',
                      wraplength=240).pack(fill='x', pady=6)
                return
            self._transform_bar(p)
            if len(self.sel) != 1:
                label(p, '%d كائنات محددة — الأوامر والألوان تُطبَّق عليها كلها' % len(self.sel), 'small', 'muted',
                      wraplength=240).pack(fill='x', pady=6)
                return
            o = self.sel[0]
            nv = tk.StringVar(value=o['name'])
            e = ttk.Entry(p, textvariable=nv, justify='right')
            e.pack(fill='x', pady=4)
            e.bind('<Return>', lambda ev: self._set(o, None, nv.get(), name=True))
            tk.Label(p, text='النوع: %s' % M.TYPE_AR[o['type']], font=F['bodym'], bg=C['surface'], fg=C['burg'],
                     anchor='e').pack(fill='x')
            if o['type'] != 'stitches':
                conv = tk.Frame(p, bg=C['surface'])
                conv.pack(fill='x', pady=2)
                items = [(k, '← ' + M.TYPE_AR[k]) for k in ('fill', 'satin', 'run', 'applique', 'beads') if k != o['type']]
                items.append(('stitches', '← غرز'))
                nc = 3 if i18n.rtl() else 2                    # أزرار على صفوف حتى لا تُقص (الفرنسية أطول)
                for i, (k, t_) in enumerate(items):
                    b = Pill(conv, t_, lambda k=k: self._convert(o, k), kind='chip', padx=5, pady=2)
                    b.grid(row=i // nc, column=(nc - 1 - i % nc) if i18n.rtl() else i % nc, padx=1, pady=1, sticky='ew')
            specs = {'run': [('len', 'طول الغرزة (مم)', 1.0, 7.0, 0.1), ('triple', 'غرزة ثلاثية (bean)', None, None, None),
                             ('smooth', 'منحنى ناعم', None, None, None)],
                     'satin': [('width', 'العرض (مم)', 0.8, 10.0, 0.1), ('width_end', 'عرض النهاية (متدرّج)', 0.0, 10.0, 0.1),
                               ('density', 'المسافة بين الغرز (مم)', 0.2, 1.2, 0.02), ('underlay', 'بطانة', None, None, None),
                               ('smooth', 'منحنى ناعم', None, None, None)],
                     'fill': [('angle', 'زاوية الغرز°', 0, 179, 5), ('spacing', 'الكثافة: المسافة (مم)', 0.25, 1.5, 0.02),
                              ('len', 'طول الغرزة (مم)', 1.5, 7.0, 0.1), ('pull', 'تعويض الشد (مم)', 0.0, 1.0, 0.05),
                              ('underlay', 'بطانة', None, None, None), ('outline', 'إطار', ['', 'satin', 'run'], None, None),
                              ('outline_width', 'عرض الإطار (مم)', 0.8, 6.0, 0.1)],
                     'applique': [('width', 'عرض ساتان الحافة (مم)', 1.5, 8.0, 0.1),
                                  ('density', 'المسافة بين الغرز (مم)', 0.25, 1.0, 0.02),
                                  ('tack', 'التثبيت', {'zigzag': 'متعرج', 'run': 'جري'}, None, None)],
                     'column': [('density', 'المسافة بين الغرز (مم)', 0.2, 1.2, 0.02), ('underlay', 'بطانة', None, None, None),
                                ('smooth', 'منحنى ناعم', None, None, None)],
                     'beads': [('style', 'النوع', {'pearl': 'لؤلؤ', 'sequin': 'ترتر', 'stone': 'حجر (Bling)'}, None, None),
                               ('size', 'القطر (مم)', 1.0, 8.0, 0.5), ('spacing', 'المسافة بينها (مم)', 1.0, 30.0, 0.5)],
                     'stitches': []}[o['type']]
            from dst_ai.design import stitch_types as ST
            pick = {'fill': ('pattern', 'نوع الغرز', [(k, '%s — %s' % (i18n.tr(ar), en)) for k, ar, en, _, _ in ST.STITCH_TYPES], 'tatami'),
                    'run': ('style', 'نوع الخط', [(k, i18n.tr(ar)) for k, ar in ST.OUTLINE_STYLES], 'run'),
                    'satin': ('style', 'نوع العمود', [(k, i18n.tr(ar)) for k, ar in M.COLUMN_STYLES], 'satin')}.get(o['type'])
            if pick:
                key, text, opts, dflt = pick
                row = tk.Frame(p, bg=C['surface'])
                row.pack(fill='x', pady=(4, 2))
                tk.Label(row, text=text, font=F['bodym'], bg=C['surface'], fg=C['text']).pack(side='right')
                names = dict(opts)
                sv = tk.StringVar(value=names.get(o['p'].get(key) or dflt))
                cb = ttk.Combobox(row, textvariable=sv, values=list(names.values()), state='readonly', width=24, height=26,
                                  justify='center')
                cb.pack(side='left', fill='x', expand=True, padx=(0, 6))
                inv = {b: a for a, b in names.items()}
                cb.bind('<<ComboboxSelected>>', lambda ev, k=key: self._set_style(o, k, inv[sv.get()]))
            cur = o['p'].get('pattern', 'tatami')
            if o['type'] == 'fill' and cur != 'tatami':   # لكل نوع إعداداته الخاصة + الإطار
                specs = list(ST.TYPE_SPECS.get(cur, [])) + [s_ for s_ in specs if s_[0] in ('outline', 'outline_width')]
            elif o['type'] == 'fill':
                specs = specs + [('gradient', 'تدرّج: كثافة النهاية (0 = بدون)', 0.0, 4.0, 0.1)]
            if o['type'] == 'run' and o['p'].get('style', 'run') != 'run':
                specs = specs[:1] + [('width', 'عرض الزخرفة (مم)', 0.5, 10.0, 0.1), ('pitch', 'الخطوة (مم)', 0.3, 8.0, 0.1)] + specs[2:]
            if o['type'] == 'satin' and o['p'].get('style') == 'motif':
                specs = specs + [('motif', 'الزخرفة', {'diamond': 'معيّن', 'star': 'نجمة', 'heart': 'قلب', 'circle': 'دائرة',
                                                       'cross': 'صليب'}, None, None)]
            specs = [tuple(s_) + (None,) * (5 - len(s_)) for s_ in specs]
            for key, text, lo, hi, step in specs:
                row = tk.Frame(p, bg=C['surface'])
                row.pack(fill='x', pady=1)
                val = o['p'].get(key)
                if lo is None:
                    v = tk.BooleanVar(value=bool(val))
                    ttk.Checkbutton(row, text=text, variable=v, command=lambda k=key, v=v: self._set(o, k, v.get())).pack(side='right')
                elif isinstance(lo, (list, dict)):
                    tk.Label(row, text=text, font=F['small'], bg=C['surface'], fg=C['text2']).pack(side='right')
                    names = lo if isinstance(lo, dict) else {'': 'بدون', 'satin': 'ساتان', 'run': 'جري'}
                    names = {k_: i18n.tr(v_) for k_, v_ in names.items()}
                    v = tk.StringVar(value=names.get(val or '', next(iter(names.values()))))
                    cb = ttk.Combobox(row, textvariable=v, values=list(names.values()), state='readonly', width=8, justify='center')
                    cb.pack(side='left')
                    inv = {b: a for a, b in names.items()}
                    cb.bind('<<ComboboxSelected>>', lambda ev, k=key, v=v, inv=inv: self._set(o, k, inv[v.get()] or None))
                else:
                    tk.Label(row, text=text, font=F['small'], bg=C['surface'], fg=C['text2']).pack(side='right')
                    v = tk.DoubleVar(value=val or 0)
                    sb = ttk.Spinbox(row, from_=lo, to=hi, increment=step, textvariable=v, width=6, justify='center',
                                     command=lambda k=key, v=v: self._set(o, k, v.get()))
                    sb.pack(side='left')
                    sb.bind('<Return>', lambda ev, k=key, v=v: self._set(o, k, v.get()))
                    sb.bind('<FocusOut>', lambda ev, k=key, v=v: self._set(o, k, v.get()))
            if o['type'] == 'fill' and o['p'].get('outline'):
                Pill(p, 'لون الإطار…', lambda: self._outline_color(o), kind='ghost', padx=6, pady=3).pack(fill='x', pady=2)
            if o['type'] == 'fill' and o['p'].get('gradient'):
                Pill(p, 'لون ثانٍ للمزج…', lambda: self._pick_p(o, 'color2', '#7A2335'), kind='ghost', padx=6, pady=3).pack(fill='x', pady=2)
            if o['type'] == 'stitches':
                Pill(p, 'إعادة التحويل لكائن (حفظ الكثافة)', lambda: self.redigitize(o), kind='secondary', padx=6,
                     pady=3).pack(fill='x', pady=4)
                label(p, 'غرز الملفات المستوردة تتمدد عند التكبير؛ حوّلها لكائن تعبئة فتُحسب الغرز من جديد بنفس الكثافة.',
                      'small', 'muted', wraplength=240).pack(fill='x')
            if o['type'] == 'applique':
                Pill(p, 'لون قماش الأبليك…', lambda: self._pick_p(o, 'fabric_color', '#E8D9B5'), kind='ghost', padx=6, pady=3).pack(fill='x', pady=2)
                label(p, 'الماكينة تتوقف مرتين: ضع القماش ثم قصّه حول الخط.', 'small', 'muted', wraplength=240).pack(fill='x', pady=2)

        def _transform_bar(self, p):
            """شريط التحويل (مثل Wilcom): الموضع X/Y، العرض/الارتفاع بالمم وبالنسبة %، الدوران والإمالة — ثم «طبّق»."""
            x0, y0, x1, y1 = M.bbox(self.sel)
            cx, cy = M.center(self.sel)
            V = {k: tk.DoubleVar(value=round(v, 2)) for k, v in
                 (('x', cx), ('y', cy), ('w', x1 - x0), ('h', y1 - y0), ('wp', 100), ('hp', 100), ('rot', 0), ('skew', 0))}
            ratio = tk.BooleanVar(value=True)
            g = tk.Frame(p, bg=C['surface'])
            g.pack(fill='x', pady=2)
            tip = tk.Label(p, text='X/Y: الموضع · W/H: العرض/الارتفاع · ↻ دوران · ⫽ إمالة', font=F['small'], bg=C['surface'],
                           fg=C['muted'], anchor='e', wraplength=240, justify='right' if i18n.rtl() else 'left')
            rows = [(('x', 'X', -2000, 2000, 1), ('y', 'Y', -2000, 2000, 1)),         # رموز قصيرة تتسع بكل اللغات
                    (('w', 'W mm', 0.5, 2000, 1), ('h', 'H mm', 0.5, 2000, 1)),
                    (('wp', 'W %', 1, 1000, 5), ('hp', 'H %', 1, 1000, 5)),
                    (('rot', '↻ °', -360, 360, 15), ('skew', '⫽ °', -60, 60, 5))]
            for i, pair in enumerate(rows):
                for j, (k, text, lo, hi, step) in enumerate(pair):
                    col = (3 - 2 * j) if i18n.rtl() else 2 * j
                    tk.Label(g, text=text, font=F['small'], bg=C['surface'], fg=C['text2']).grid(row=i, column=col, sticky='e', padx=2)
                    sb = ttk.Spinbox(g, from_=lo, to=hi, increment=step, textvariable=V[k], width=7, justify='center')
                    sb.grid(row=i, column=col - 1 if i18n.rtl() else col + 1, padx=(0, 6), pady=1)
                    sb.bind('<Return>', lambda e: self._apply_transform(V, ratio))
            tip.pack(fill='x')
            r2 = tk.Frame(p, bg=C['surface'])
            r2.pack(fill='x')
            ttk.Checkbutton(r2, text='حفظ النسبة', variable=ratio).pack(side='right')
            Pill(r2, 'طبّق', lambda: self._apply_transform(V, ratio), kind='chip', padx=8, pady=3).pack(side='left')
            self._tv = V

        def _apply_transform(self, V, ratio):
            try:
                v = {k: float(x.get()) for k, x in V.items()}
            except (tk.TclError, ValueError):
                return
            x0, y0, x1, y1 = M.bbox(self.sel)
            w0, h0 = max(x1 - x0, 1e-6), max(y1 - y0, 1e-6)
            sx, sy = v['w'] / w0 * v['wp'] / 100, v['h'] / h0 * v['hp'] / 100
            if ratio.get():                               # النسبة محفوظة: نأخذ البعد الذي تغيّر
                f = sx if abs(sx - 1) >= abs(sy - 1) else sy
                sx = sy = f
            self.commit()
            c = M.center(self.sel)
            if abs(sx - 1) > 1e-6 or abs(sy - 1) > 1e-6:
                M.scale(self.sel, sx, sy, about=c)
            if v['skew']:
                M.skew(self.sel, v['skew'], about=c)
            if v['rot']:
                M.rotate(self.sel, v['rot'], about=c)
            M.set_position(self.sel, v['x'], v['y'])
            self.changed()
            self.show_props()

        def _set_style(self, o, key, val):
            """تغيير نوع الغرز: نطبّق قيمه الافتراضية ثم نعيد بناء لوحة الخصائص (لكل نوع إعداداته)."""
            from dst_ai.design import stitch_types as ST
            if o['p'].get(key) == val:
                return
            self.commit()
            o['p'][key] = val
            if key == 'pattern':
                o['p'].update(ST.TYPE_DEFAULTS.get(val, {}))
            self.redraw()
            self.show_props()

        def _set(self, o, key, val, name=False):
            try:
                if name:
                    if val != o['name']:
                        self.commit()
                        o['name'] = val
                        self.refresh_tree()
                    return
                if key in ('width_end', 'gradient') and not val:
                    val = None
                if o['p'].get(key) == val:
                    return
                self.commit()
                o['p'][key] = val
                self.redraw()
            except (tk.TclError, ValueError):
                pass

        def _pick_p(self, o, key, default):
            c = colorchooser.askcolor(o['p'].get(key) or default, parent=self)[1]
            if c:
                self._set(o, key, c)

        def _outline_color(self, o):
            c = colorchooser.askcolor(o['p'].get('outline_color') or '#111111', parent=self)[1]
            if c:
                self._set(o, 'outline_color', c)

        def _convert(self, o, kind):
            self.commit()
            try:
                n = M.to_stitches(o) if kind == 'stitches' else M.convert(o, kind)
            except ValueError as ex:
                messagebox.showinfo(M.TYPE_AR[kind], str(ex), parent=self)
                self.hist.undo_s.pop() if self.hist.undo_s else None
                return
            n['color'] = o['color']
            i = self.objs.index(o)
            self.objs[i] = n
            self.sel = [n]
            self.changed()

        def _resize(self, wv, hv, ratio):
            try:
                w, h = float(wv.get()), float(hv.get())
            except (tk.TclError, ValueError):
                return
            self.commit()
            x0, y0, x1, y1 = M.bbox(self.sel)
            if ratio.get():
                if abs(w - (x1 - x0)) > 0.05:
                    M.set_size(self.sel, w=w)
                else:
                    M.set_size(self.sel, h=h)
            else:
                M.set_size(self.sel, w=w, h=h, keep_ratio=False)
            self.changed()

        # ------------------------------------------------------------------ الإخراج
        def pattern(self):
            if not self.objs:
                raise RuntimeError('اللوحة فارغة')
            inv = self._fabric_key()
            pat = M.build(self.objs, merge_colors=self.merge.get(), fabric=inv or None,
                          optimize=self.optimize.get())
            if self.basting.get() and pat.stitch_count():
                from dst_ai.engine import production as P
                pat = P.add_basting(pat)
            return pat

        def _fabric_key(self):
            """مفتاح القماش المختار (القائمة تعرض الاسم مترجماً أو بالعربية)."""
            v = self.fabric.get()
            for a, b in FABRIC_CHOICES:
                if v in (b, i18n.tr(b)):
                    return a
            return ''

        # ------------------------------------------------------------------ أدوات Wilcom الإضافية
        def weld(self):
            fills = [o for o in self.sel if o['type'] in ('fill', 'satin', 'applique')]
            if len(fills) < 2:
                messagebox.showinfo('دمج الأشكال', 'حدد شكلين أو أكثر (Shift + نقر)', parent=self)
                return
            self.commit()
            n = M.weld(fills)
            i = min(self.objs.index(o) for o in fills)
            self.objs = [o for o in self.objs if not any(o is f for f in fills)]
            self.objs.insert(i, n)
            self.sel = [n]
            self.changed()

        def trim(self):
            self.commit()
            n = M.trim_overlaps(self.objs)
            if not n:
                self.hist.undo_s.pop() if self.hist.undo_s else None
            messagebox.showinfo('قص التداخل', 'قُصّ %d كائن تحت كائنات أخرى (غرز أقل، نفس الشكل الظاهر)' % n, parent=self)
            self.changed()

        def offset_sel(self):
            if not self.sel:
                messagebox.showinfo('إطار موازٍ', 'حدد كائناً واحداً على الأقل', parent=self)
                return
            d = simpledialog.askfloat('إطار موازٍ', 'المسافة بالمليمتر (مثال: 2.0):', initialvalue=2.0, minvalue=0.3, maxvalue=30.0, parent=self)
            if d is None:
                return
            try:
                out = M.offset_outline(self.sel, distance_mm=d, kind='satin' if d >= 1.5 else 'run')
            except Exception as ex:
                messagebox.showerror('إطار موازٍ', str(ex), parent=self)
                return
            self.commit()
            self.objs += out
            self.sel = out
            self.changed()

        def kaleidoscope_sel(self):
            if not self.sel:
                messagebox.showinfo('كاليدوسكوب', 'حدد كائناً أولاً', parent=self)
                return
            n = simpledialog.askinteger('كاليدوسكوب', 'عدد التكرارات الدائرية:', initialvalue=6, minvalue=2, maxvalue=24, parent=self)
            if not n:
                return
            cx, cy = M.center(self.sel)
            out = M.kaleidoscope(self.sel, n=n, cx=cx, cy=cy, radius_mm=18.0)
            self.commit()
            self.objs = [o for o in self.objs if not any(o is s for s in self.sel)] + out
            self.sel = out
            self.changed()

        def punch_hole_sel(self):
            if len(self.sel) < 2 or self.sel[0]['type'] not in ('fill', 'applique'):
                messagebox.showinfo('تفريغ ثقب', 'حدد كائن التعبئة أولاً ثم الشكل القاطع (Shift + نقر)', parent=self)
                return
            target, cutters = self.sel[0], self.sel[1:]
            try:
                punched = M.holes_punch(target, cutters)
            except Exception as ex:
                messagebox.showerror('تفريغ ثقب', str(ex), parent=self)
                return
            self.commit()
            idx = self.objs.index(target)
            self.objs[idx] = punched
            self.objs = [o for o in self.objs if not any(o is c for c in cutters)]
            self.sel = [punched]
            self.changed()

        def knife_cut(self, p0, p1):
            self.draft = []
            from shapely.geometry import LineString
            ln = LineString([p0, p1])
            targets = [o for o in self.sel] or [o for o in self.objs if not o.get('hidden') and o['type'] != 'stitches'
                                                and M._obj_geom(o).intersects(ln)]
            if not targets:
                return
            self.commit()
            new_sel, n = [], 0
            for o in targets:
                parts = M.knife(o, p0, p1)
                if len(parts) > 1:
                    i = self.objs.index(o)
                    self.objs[i:i + 1] = parts
                    new_sel += parts
                    n += 1
            if not n:
                self.hist.undo_s.pop() if self.hist.undo_s else None
            self.sel = new_sel
            self.changed()

        def true_view(self):
            try:
                im = M.true_view(self.pattern(), px_per_mm=10)
            except Exception as ex:
                messagebox.showerror('معاينة واقعية', str(ex), parent=self)
                return
            from PIL import ImageTk
            top = tk.Toplevel(self)
            top.title(i18n.tr('معاينة واقعية'))
            top.configure(bg=C['canvas'])
            k = min(1.0, 900 / im.width, 700 / im.height)
            im2 = im.resize((max(1, int(im.width * k)), max(1, int(im.height * k))))
            top._img = ImageTk.PhotoImage(im2)
            tk.Label(top, image=top._img, bg=C['canvas']).pack(padx=12, pady=12)
            s_ = M.stats(self.pattern())
            label(top, '%s غرزة · %d لون · قص %d · حوالي %s دقيقة' % (format(s_['stitches'], ','), s_['colors'], s_['trims'],
                                                                      s_['minutes']), 'body', 'text2').pack(pady=(0, 10))
            self._tv_win = top

        def team_names(self):
            names = simpledialog.askstring('أسماء الفريق', 'الأسماء مفصولة بفاصلة (يُستبدل بها أول نص في التصميم):',
                                           parent=self)
            if not names:
                return
            out = filedialog.askdirectory(title=i18n.tr('مجلد الحفظ'), parent=self)
            if not out:
                return
            inv = self._fabric_key()
            try:
                paths = M.team_names(self.objs, [n for n in names.replace('،', ',').split(',')], out,
                                     fabric=inv or None)
            except Exception as ex:
                messagebox.showerror('أسماء الفريق', str(ex), parent=self)
                return
            messagebox.showinfo('أسماء الفريق', 'حُفظ %d ملف في:\n%s' % (len(paths), out), parent=self)

        def bling(self):
            path = filedialog.asksaveasfilename(defaultextension='.png', filetypes=[('PNG', '*.png')], parent=self,
                                                initialfile='قالب_الأحجار.png')
            if not path:
                return
            try:
                n = M.bling_template(self.objs, path)
            except Exception as ex:
                messagebox.showinfo('قالب الأحجار', str(ex), parent=self)
                return
            messagebox.showinfo('قالب الأحجار', '%d حجرة — القالب بالمقاس الحقيقي في:\n%s' % (n, path), parent=self)

        # ------------------------------------------------------------------ الفصالة والورشة
        def _pat_choice(self):
            g = next((a for a, b in self._garments if self.pat_g.get() in (b, i18n.tr(b))), None)
            cut = next((a for a, b in self._cuts if self.pat_cut.get() in (b, i18n.tr(b))), 'v_neck')
            size = int(self.pat_size.get().split()[0])
            return g, cut, size

        def add_pattern(self):
            from dst_ai.patterns import pattern_masks as PM
            g, cut, size = self._pat_choice()
            self._gp = PM.build(cut, size, garment=g)
            self.objs = [o for o in self.objs if not o.get('guide')]
            self.add(self._gp.to_objs(), select=False)
            self.fit()

        def layout_on_pattern(self):
            from dst_ai.patterns import pattern_masks as PM
            unit = [o for o in self.sel if not o.get('guide')]
            if not unit:
                messagebox.showinfo('الفصالة والمقاس', 'حدد الوحدة الزخرفية أولاً (وردة، شكل...)', parent=self)
                return
            if self._gp is None:
                self.add_pattern()
            try:
                objs = PM.clip_to_safe(PM.adaptive_layout(unit, self._gp, size_mm=float(self.pat_motif.get())), self._gp)
            except Exception as ex:
                messagebox.showerror('الفصالة والمقاس', str(ex), parent=self)
                return
            if not objs:
                messagebox.showinfo('الفصالة والمقاس', 'لا مكان للوحدة بهذا الحجم داخل المنطقة الآمنة', parent=self)
                return
            self.commit()
            self.objs = [o for o in self.objs if not any(o is u for u in unit)] + objs
            self.sel = objs
            self.changed()

        def full_set(self):
            from dst_ai.patterns import full_set as FS
            g, cut, size = self._pat_choice()
            if not g:
                return
            out = filedialog.askdirectory(title=i18n.tr('مجلد الحفظ'), parent=self)
            if not out:
                return
            try:
                r = FS.generate_full_set(g, size, fabric=self._fabric_key() or None, out_dir=out,
                                         motif_mm=float(self.pat_motif.get()), basting=self.basting.get(), strict=False,
                                         style='library')
                FS.preview_sheet(r, os.path.join(r['dir'], 'preview_set.png'))
            except Exception as ex:
                messagebox.showerror('طقم كامل', str(ex), parent=self)
                return
            txt = '\n'.join('%s — %s غرزة' % (p['piece'], format(p['stitches'], ',')) for p in r['pieces'])
            notes = '\n'.join(i18n.tr(n) for n in r['notes'])
            messagebox.showinfo('طقم كامل', i18n.tr('الرقم %d · حُفظ في:\n%s') % (r['seed'], r['dir']) + '\n\n' + txt +
                                ('\n\n' + notes if notes else ''), parent=self)

        def split_hoop(self):
            from dst_ai.engine import production as P
            try:
                pat = self.pattern()
            except Exception as ex:
                messagebox.showinfo('تقسيم حسب الطارة', str(ex), parent=self)
                return
            hw, hh = HOOPS[self.hoop.get()]
            parts = P.split_hoop(pat, (hw, hh))
            if len(parts) == 1:
                messagebox.showinfo('تقسيم حسب الطارة', 'التصميم يدخل في الطارة: لا حاجة للتقسيم', parent=self)
                return
            out = filedialog.askdirectory(title=i18n.tr('مجلد الحفظ'), parent=self)
            if not out:
                return
            paths = P.save_parts(parts, out)
            messagebox.showinfo('تقسيم حسب الطارة', i18n.tr('%d أجزاء مع علامات مطابقة «+» (اللون الأول) في:\n%s')
                                % (len(paths), out), parent=self)

        def quote(self):
            from dst_ai.engine import production as P
            try:
                pat = self.pattern()
            except Exception as ex:
                messagebox.showinfo('السعر والعرض', str(ex), parent=self)
                return
            from PIL import ImageTk
            top = tk.Toplevel(self)
            top.title(i18n.tr('السعر والعرض'))
            top.configure(bg=C['canvas'])
            self._q_win = top
            price = tk.DoubleVar(value=60.0)
            fab = tk.StringVar(value=i18n.tr(list(P.FABRIC_COLORS)[0]))
            fabs = list(P.FABRIC_COLORS)
            img_l = tk.Label(top, bg=C['canvas'])
            img_l.pack(padx=12, pady=(12, 6))
            info = label(top, '', 'body', 'text2')
            info.pack(pady=4)
            row = tk.Frame(top, bg=C['canvas'])
            row.pack(pady=6)

            def fkey():
                return next((a for a in fabs if fab.get() in (a, i18n.tr(a))), fabs[0])

            def refresh(*_):
                try:
                    q = P.quote(pat, price_per_1k=float(price.get()))
                except (tk.TclError, ValueError):
                    return
                im = P.mockup(pat, fabric=fkey(), px_per_mm=6)
                k = min(1.0, 700 / im.width, 500 / im.height)
                top._img = ImageTk.PhotoImage(im.resize((max(1, int(im.width * k)), max(1, int(im.height * k)))))
                img_l.configure(image=top._img)
                info.configure(text=i18n.tr(P.quote_text(q)))
                top._q = q

            def save():
                path = filedialog.asksaveasfilename(defaultextension='.png', filetypes=[('PNG', '*.png')], parent=top,
                                                    initialfile='mockup.png')
                if path:
                    P.mockup(pat, path, fabric=fkey(), card=P.quote_text(top._q))

            tk.Label(row, text='سعر 1000 غرزة', font=F['small'], bg=C['canvas'], fg=C['text2']).pack(side='right', padx=4)
            sp = ttk.Spinbox(row, from_=1, to=10000, increment=5, textvariable=price, width=7, justify='center',
                             command=refresh)
            sp.pack(side='right')
            sp.bind('<Return>', refresh)
            cb = ttk.Combobox(row, textvariable=fab, values=[i18n.tr(a) for a in fabs], state='readonly', width=18,
                              justify='center')
            cb.pack(side='right', padx=8)
            cb.bind('<<ComboboxSelected>>', refresh)
            Pill(row, 'حفظ صورة العرض', save, kind='secondary', icon='⤓').pack(side='right', padx=4)
            fb = tk.Frame(top, bg=C['canvas'])
            fb.pack(pady=(0, 10))

            def vote(v):
                P.record_feedback(v, {'source': 'manual', 'stitches': pat.stitch_count(), 'colors': len(pat.colors),
                                      'names': [o['name'] for o in self.objs if not o.get('guide')][:30]})
                messagebox.showinfo('السعر والعرض', 'شكراً — حُفظ تقييم الورشة محلياً', parent=top)
            Pill(fb, 'أعجب الزبونة', lambda: vote('approve'), kind='chip', icon='👍').pack(side='right', padx=4)
            Pill(fb, 'لم يعجبها', lambda: vote('reject'), kind='chip', icon='👎').pack(side='right', padx=4)
            refresh()

        def add_monogram(self):
            t = self.mono_v.get().strip()
            if not t:
                messagebox.showinfo('مونوغرام', 'اكتب حرفاً أو ثلاثة', parent=self)
                return
            x, y = self._place()
            fr = dict((i18n.tr(b), a) for a, b in M.MONO_FRAMES).get(self.mono_frame.get(), 'circle')
            try:
                self.add(M.monogram(t, x, y, float(self.mono_h.get()), frame=fr, font=self.font_v.get() or 'Times New Roman',
                                    color=self.color))
            except Exception as ex:
                messagebox.showerror('مونوغرام', str(ex), parent=self)

        def redigitize(self, o):
            try:
                n = M.redigitize(o)
            except Exception as ex:
                messagebox.showinfo('إعادة التحويل', str(ex), parent=self)
                return
            self.commit()
            self.objs[self.objs.index(o)] = n
            self.sel = [n]
            self.changed()

        def check(self, fix_offer=True):
            try:
                pat = self.pattern()
            except Exception as ex:
                messagebox.showinfo('فحص', str(ex), parent=self)
                return None
            metallic = any(o['color'].upper() in ('#C9A227', '#B8BCC4') for o in self.objs)
            r = R.check(pat, metallic=metallic)
            errs = [m for lvl, m in r['issues'] if lvl == 'error']
            warns = [m for lvl, m in r['issues'] if lvl != 'error']
            msg = ('✔ لا أخطاء ماكينة' if not errs else '✘ أخطاء:\n• ' + '\n• '.join(errs))
            if warns:
                msg += '\n\nتحذيرات:\n• ' + '\n• '.join(warns[:8])
            if fix_offer:
                if errs and hasattr(R, 'autofix') and messagebox.askyesno('فحص الماكينة', msg + '\n\nأصلحها تلقائياً عند الحفظ؟', parent=self):
                    self._autofix = True
                elif not errs:
                    messagebox.showinfo('فحص الماكينة', msg, parent=self)
            return r

        def save(self):
            try:
                pat = self.pattern()
            except Exception as ex:
                messagebox.showinfo('حفظ', str(ex), parent=self)
                return
            out_dir = __import__('dst_ai').output_dir()
            os.makedirs(out_dir, exist_ok=True)
            types = [('Tajima DST', '*.dst'), ('Brother PES', '*.pes'), ('Janome JEF', '*.jef'), ('Melco EXP', '*.exp'),
                     ('Pfaff VP3', '*.vp3'), ('مشروع قابل للتعديل', '*' + M.PROJECT_EXT)]
            try:
                from dst_ai.engine import wilcom
                if wilcom.available():
                    types.insert(1, ('Wilcom EMB (عبر Wilcom المثبّت)', '*.emb'))
            except Exception:
                pass
            path = filedialog.asksaveasfilename(parent=self, initialdir=out_dir, initialfile='يدوي', defaultextension='.dst',
                                                filetypes=types)
            if not path:
                return
            try:
                if path.lower().endswith(M.PROJECT_EXT):
                    M.save_project(self.objs, path, {'hoop': self.hoop.get()})
                    self.app.set_status('✔ حُفظ المشروع: %s' % path)
                    return
                if getattr(self, '_autofix', False):
                    R.autofix(pat)             # يعدّل الغرز في مكانها
                M.save(pat, path)
                M.save_project(self.objs, os.path.splitext(path)[0] + M.PROJECT_EXT, {'hoop': self.hoop.get()})
                note = ''
                if path.lower().endswith('.dst'):
                    try:
                        from dst_ai.engine import precision
                        v = precision.verify(pat, path)
                        note = '  · دقة الملف: %s' % ('✔' if v.get('ok') else '✘')
                    except Exception:
                        pass
                self.path = path
                self.app.set_status('✔ حُفظ: %s (والمشروع بجانبه للتعديل لاحقاً)%s' % (path, note))
            except Exception as ex:
                messagebox.showerror('حفظ', 'تعذّر الحفظ: %s' % ex, parent=self)

        def open_project(self):
            path = filedialog.askopenfilename(parent=self, filetypes=[('مشروع DST_AI', '*' + M.PROJECT_EXT)])
            if not path:
                return
            try:
                objs, meta = M.load_project(path)
            except Exception as ex:
                messagebox.showerror('فتح', str(ex), parent=self)
                return
            self.commit()
            self.objs, self.sel = objs, []
            if meta.get('hoop') in HOOPS:
                self.hoop.set(meta['hoop'])
            self.cache.clear()
            self.changed(refit=True)

        def load_pattern(self, pat, name='تصميم', clear_existing=False):
            """استيراد Pattern من المعاينة أو المكتبة أو الكوتور إلى المحرر اليدوي مباشرة."""
            self.commit()
            if clear_existing:
                self.objs = []
            objs = M.from_pattern(pat, color=None, name=name or 'تصميم')
            if objs:
                M.move(objs, *[-v for v in M.center(objs)])
                self.objs.extend(objs)
                self.sel = list(objs)
            self.set_tool('select')
            self.changed(refit=True)
            return len(objs)

        def simulate(self):
            try:
                pat = self.pattern()
            except Exception as ex:
                messagebox.showinfo('محاكاة', str(ex), parent=self)
                return
            top = tk.Toplevel(self)
            top.title('محاكاة التطريز')
            top.configure(bg=C['velvet'])
            W, H = 760, 560
            cv = tk.Canvas(top, width=W, height=H, bg=C['velvet'], highlightthickness=0)
            cv.pack(padx=10, pady=10)
            A, _, _ = eng.segment_arrays(pat)
            n = len(A)
            v = tk.IntVar(value=n)
            x0, y0, x1, y1 = pat.bounds()
            s = min((W - 30) / max(x1 - x0, 1), (H - 30) / max(y1 - y0, 1))
            ox, oy = W / 2 - (x0 + x1) / 2 * s, H / 2 + (y0 + y1) / 2 * s

            def show(*_):
                img = eng.rasterize(pat, W, H, s, ox, oy, upto=v.get(), bg=(43, 21, 32), width=2 if s > 3 else 1)
                top._img = tk.PhotoImage(data=eng.png_bytes(img))
                cv.delete('all')
                cv.create_image(0, 0, image=top._img, anchor='nw')
                lab.config(text='%s / %s غرزة' % (format(v.get(), ','), format(n, ',')))

            ctl = tk.Frame(top, bg=C['velvet'])
            ctl.pack(fill='x', padx=10, pady=(0, 10))
            lab = tk.Label(ctl, text='', font=F['small'], bg=C['velvet'], fg=C['on_velvet'])
            lab.pack(side='right')
            sc = ttk.Scale(ctl, from_=0, to=n, variable=v, command=lambda *_: (v.set(int(float(sc.get()))), show()))
            sc.pack(side='right', fill='x', expand=True, padx=8)
            state = {'run': False}

            def play():
                state['run'] = not state['run']
                if state['run'] and v.get() >= n:
                    v.set(0)
                tick()

            def tick():
                if state['run'] and top.winfo_exists():
                    v.set(min(n, v.get() + max(50, n // 120)))
                    show()
                    if v.get() < n:
                        top.after(40, tick)
                    else:
                        state['run'] = False

            Pill(ctl, 'تشغيل / إيقاف', play, kind='primary', icon='▶').pack(side='left')
            show()

    return ManualScreen
