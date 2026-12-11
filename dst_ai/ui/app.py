# -*- coding: utf-8 -*-
"""
مصمم التطريز الذكي — يعمل على حاسوبك بالكامل وبدون إنترنت.

الواجهة (من اليمين لليسار، مطابقة لتصميم Figma «DST_AI — UI/UX redesign»):
  * صمّم بالكلام: طلب بأي لغة ← «فهمت طلبك هكذا» ← معاينة على القماش ← الحَكَم وفحص الماكينة والحفظ.
  * الأزياء الجزائرية: 13 زيّاً بمعاينات، اختيار القطعة أو توليد الطقم كاملاً.
  * من صورة إلى تطريز: 3 خطوات.
  * مكتبتي، أشكال وكتابة، الإعدادات.
التشغيل:  python app.py
"""
import base64
import json
import os
import subprocess
import sys
import threading
import tkinter as tk
import tkinter.font as tkfont
from tkinter import ttk, filedialog, messagebox

from dst_ai import ROOT as HERE   # noqa: E402  (مجلد البرنامج)
sys.path.insert(0, HERE)
import numpy as np                  # noqa: E402
from dst_ai.design import designer as dz  # noqa: E402
from dst_ai.engine import embroidery_engine as eng  # noqa: E402
from dst_ai.ai import brain  # noqa: E402
from dst_ai.design import digitize as DG  # noqa: E402
from dst_ai.design import garments as GM  # noqa: E402
from dst_ai.data import library as L  # noqa: E402
from dst_ai.engine import rules as R  # noqa: E402
from dst_ai.ui import i18n  # noqa: E402

try:
    import pyembroidery  # noqa
    HAS_PE = True
except Exception:
    HAS_PE = False

SETTINGS = os.path.join(HERE, 'cache', 'settings.json')
PREVIEW_CACHE = os.path.join(HERE, 'cache', 'garment_previews2')   # 2: تتجدد بعد تغيير المولّد (الأولى كانت قديمة)

# ----------------------------------------------------------------------------
# نظام التصميم (نفس متغيرات Figma)
# ----------------------------------------------------------------------------
C = dict(canvas='#F6F2EA', surface='#FFFFFF', sunken='#EFE9DD', velvet='#2B1520', velvet2='#3A1C2B',
         text='#1F1A24', text2='#5F5867', muted='#8C8494', on_accent='#FFFFFF', on_velvet='#F3E6C8',
         border='#E4DCCB', border2='#CFC4AE', gold='#A8781F', gold_dark='#8E6418', gold_soft='#F3E6C8',
         burg='#7A2335', burg_soft='#F5E3E6', ok='#2F7A55', ok_soft='#E2F1E8', warn='#A86412',
         warn_soft='#FBEBD5', err='#B42318', err_soft='#FCE4E2')
FAB_BG = {'velvet': '#2B1520', 'woven': '#ECE6DA', 'knit': '#E3E7EC', 'light': '#F4EEF2', 'heavy': '#5B4A3A',
          'towel': '#F1F1EC'}
GARMENT_BG = {'fergani': '#2B1520', 'annabi': '#14213D', 'karakou': '#101010', 'chedda': '#3B0A14', 'blouza': '#F1E7D8',
              'kabyle': '#F7F3EA', 'tuareg': '#1A237E', 'melhfa_chaouia': '#111111', 'bedroun': '#0F2A1D',
              'haik': '#E9E4DA', 'melhfa_sahara': '#1B4D6B', 'melhfa_nailia': '#5A1A1A', 'caftan': '#1F1035'}
F = {}            # الخطوط (تُهيأ بعد إنشاء النافذة)

DESIGN_EXAMPLES = ['ديرلي رقبة كاراكو 38 سونتي بالنوار، دهبي على قطيفة', 'كمام ساهل بلا جوهر', 'ضفيرة 90 سم بأوراق كثيرة',
                   'صدر القندورة القسنطينية', 'robe kabyle manche', 'ظهر 45 سم أحمر وورود ذهبية']
SHAPE_EXAMPLES = ['قلب أحمر داخل دائرة زرقاء', 'نجمة ذهبية 6 رؤوس مقاس 7 سم', 'ثلاث قلوب وردية بجانب بعض',
                  'قلب أحمر وتحته "Lina"', 'هلال أخضر ونجمة صفراء 10 سم', 'red heart with text "LOVE" below']
FABRIC_KEYS = list(R.FABRICS)
FABRIC_AR = [R.FABRICS[k]['ar'] for k in FABRIC_KEYS]
AUTO_FABRIC = 'تلقائي (من الطلب)'
FONTS = ['Arial', 'Tahoma', 'Segoe UI', 'Times New Roman', 'Sakkal Majalla', 'Traditional Arabic',
         'Arabic Typesetting', 'Simplified Arabic', 'Calibri', 'Impact']
SHAPE_AR = {'heart': 'قلب', 'star': 'نجمة', 'circle': 'دائرة', 'flower': 'وردة', 'crescent': 'هلال', 'square': 'مربع',
            'diamond': 'معيّن', 'triangle': 'مثلث', 'ring': 'حلقة', 'oval': 'بيضوي', 'drop': 'قطرة', 'hexagon': 'سداسي',
            'octagon': 'ثماني', 'pentagon': 'خماسي', 'rectangle': 'مستطيل', 'cross': 'صليب', 'arrow': 'سهم'}
MOTIF_AR = {'flower': 'ورود', 'leaf': 'أوراق', 'dot': 'لؤلؤ', 'swirl': 'لفّات'}
MOTIF_BASE = {'flower': 3, 'leaf': 4, 'dot': 2, 'swirl': 1}


def fabric_key(ar):
    return FABRIC_KEYS[FABRIC_AR.index(ar)] if ar in FABRIC_AR else None


def fabric_short(key):
    return R.FABRICS.get(key, {}).get('ar', key or '').split(' (')[0]


def color_ar(c):
    return dz.COLORS[c][1] if c in dz.COLORS else (c or '')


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
    """قراءة ملف تطريز للمعاينة: DST بالقارئ السريع، EMB عبر محرك Wilcom المحلي، والصيغ الأخرى عبر pyembroidery."""
    if path.lower().endswith('.emb'):
        from dst_ai.engine import wilcom
        return wilcom.load(path)
    if path.lower().endswith('.dst'):
        try:
            return eng.read_dst_fast(path)
        except Exception:
            pass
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
        elif c == pe.TRIM:
            p.cmds.append(('T',))
        elif c == pe.COLOR_CHANGE:
            ci += 1
            p.cmds.append(('C',))
            p.colors.append(pal[ci % len(pal)])
    p.cmds.append(('E',))
    return p


def hex_rgb(h):
    h = h.lstrip('#')
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def is_dark(h):
    r, g, b = hex_rgb(h)
    return (0.299 * r + 0.587 * g + 0.114 * b) < 110


def pattern_photo(pat, W, H, bg, pad=12):
    """صورة PhotoImage للتصميم بمقاس محدد (للبطاقات والمعاينات الصغيرة)."""
    x0, y0, x1, y1 = pat.bounds()
    s = min((W - 2 * pad) / max(x1 - x0, 1), (H - 2 * pad) / max(y1 - y0, 1))
    ox = W / 2 - (x0 + x1) / 2 * s
    oy = H / 2 + (y0 + y1) / 2 * s
    img = eng.rasterize(pat, W, H, s, ox, oy, bg=hex_rgb(bg), width=1)
    return eng.png_bytes(img)


# ----------------------------------------------------------------------------
# مكونات الواجهة
# ----------------------------------------------------------------------------
def rrect(cv, x0, y0, x1, y1, r, **kw):
    r = max(0, min(r, (x1 - x0) / 2, (y1 - y0) / 2))
    pts = [x0 + r, y0, x1 - r, y0, x1, y0, x1, y0 + r, x1, y1 - r, x1, y1, x1 - r, y1, x0 + r, y1, x0, y1, x0, y1 - r,
           x0, y0 + r, x0, y0]
    return cv.create_polygon(pts, smooth=True, **kw)


class Pill(tk.Canvas):
    """زر / شارة بزوايا مستديرة (primary · secondary · ghost · chip · chip_on · tag · dark)."""
    STY = {'primary': ('gold', 'on_accent', None, 'gold_dark'), 'secondary': ('surface', 'text', 'border2', 'sunken'),
           'ghost': (None, 'burg', None, 'sunken'), 'chip': ('sunken', 'text2', 'border', 'border'),
           'chip_on': ('text', 'on_accent', None, 'text'), 'tag': ('gold_soft', 'text', None, 'gold_soft'),
           'dark': ('velvet2', 'on_velvet', None, 'velvet')}

    def __init__(self, master, text, command=None, kind='secondary', icon=None, font=None, padx=16, pady=7,
                 radius=8, minwidth=0):
        self.pbg = master.cget('bg')
        self.kind, self.text, self.icon, self.command = kind, i18n.tr(text), icon, command
        self.font = font or (F['small'] if kind in ('chip', 'chip_on', 'tag') else F['btn'])
        self.radius, self.padx, self.pady = radius, padx, pady
        self.enabled, self.hover = True, False
        w, h = self._size()
        super().__init__(master, width=max(w, minwidth), height=h, bg=self.pbg, highlightthickness=0, bd=0,
                         cursor='hand2' if command else '')
        self.bind('<Configure>', lambda e: self.draw())
        self.bind('<Enter>', lambda e: self._hov(True))
        self.bind('<Leave>', lambda e: self._hov(False))
        self.bind('<Button-1>', self._click)
        self.draw()

    def _size(self):
        f = tkfont.Font(font=self.font)
        w = f.measure(self.text) + 2 * self.padx + (f.measure(self.icon) + 8 if self.icon else 0)
        return w, f.metrics('linespace') + 2 * self.pady

    def _hov(self, on):
        self.hover = on
        self.draw()

    def _click(self, e):
        if self.enabled and self.command:
            self.command()

    def set(self, text=None, kind=None, enabled=None):
        if text is not None:
            self.text = i18n.tr(text)
            w, _ = self._size()
            self.configure(width=w)
        if kind:
            self.kind = kind
        if enabled is not None:
            self.enabled = enabled
            self.configure(cursor='hand2' if enabled and self.command else '')
        self.draw()

    def draw(self):
        self.delete('all')
        W = max(self.winfo_width(), int(self.cget('width')))
        H = max(self.winfo_height(), int(self.cget('height')))
        if self.winfo_width() > 1:
            W, H = self.winfo_width(), self.winfo_height()
        bg, fg, stroke, hov = self.STY[self.kind]
        fill = C[hov] if (self.hover and self.enabled and self.command) else (C[bg] if bg else self.pbg)
        rrect(self, 1, 1, W - 1, H - 1, self.radius, fill=fill, outline=C[stroke] if stroke else fill)
        col = C[fg] if self.enabled else C['muted']
        f = tkfont.Font(font=self.font)
        tw = f.measure(self.text)
        iw = f.measure(self.icon) + 8 if self.icon else 0
        x = W / 2 - (tw + iw) / 2
        self.create_text(x + tw / 2, H / 2, text=self.text, font=self.font, fill=col)
        if self.icon:
            self.create_text(x + tw + 8 + (iw - 8) / 2, H / 2, text=self.icon, font=self.font, fill=col)


class Flow(tk.Frame):
    """عناصر تلتف من اليمين لليسار (للشارات والأمثلة)."""

    def __init__(self, master, gap=6, **kw):
        super().__init__(master, bg=master.cget('bg'), **kw)
        self.gap, self.items = gap, []
        self.bind('<Configure>', lambda e: self.layout())

    def add(self, w):
        self.items.append(w)
        self.after_idle(self.layout)
        return w

    def clear(self):
        for w in self.items:
            w.destroy()
        self.items = []
        self.configure(height=1)

    def layout(self):
        W = self.winfo_width()
        if W < 20:
            return
        x, y, rh = W, 0, 0
        ltr = not i18n.rtl()                  # الفرنسية/الإنجليزية: من اليسار لليمين
        for w in self.items:
            ww, hh = w.winfo_reqwidth(), w.winfo_reqheight()
            if x - ww < 0 and x != W:
                x, y, rh = W, y + rh + self.gap, 0
            w.place(x=(W - x) if ltr else (x - ww), y=y)
            x -= ww + self.gap
            rh = max(rh, hh)
        self.configure(height=max(1, y + rh))


class Scroll(tk.Frame):
    """إطار قابل للتمرير بعجلة الفأرة (المحتوى في .inner)."""

    def __init__(self, master, bg):
        super().__init__(master, bg=bg)
        self.cv = tk.Canvas(self, bg=bg, highlightthickness=0, bd=0)
        sb = ttk.Scrollbar(self, orient='vertical', command=self.cv.yview, style='Thin.Vertical.TScrollbar')
        self.inner = tk.Frame(self.cv, bg=bg)
        self.win = self.cv.create_window(0, 0, window=self.inner, anchor='nw')
        self.cv.configure(yscrollcommand=sb.set)
        sb.pack(side='left', fill='y')
        self.cv.pack(side='right', fill='both', expand=True)
        self.inner.bind('<Configure>', lambda e: self.cv.configure(scrollregion=self.cv.bbox('all')))
        self.cv.bind('<Configure>', lambda e: self.cv.itemconfigure(self.win, width=e.width))
        self.bind('<Enter>', lambda e: self.bind_all('<MouseWheel>', self._wheel))
        self.bind('<Leave>', lambda e: self.unbind_all('<MouseWheel>'))

    def _wheel(self, e):
        if self.inner.winfo_height() > self.cv.winfo_height():
            self.cv.yview_scroll(int(-e.delta / 120) * 3, 'units')


def label(parent, text, font='body', fg='text', **kw):
    kw.setdefault('anchor', 'e')
    kw.setdefault('justify', 'right')
    return tk.Label(parent, text=text, font=F[font], fg=C[fg], bg=parent.cget('bg'), **kw)


def card(parent, bg='surface', border='border', pad=14):
    f = tk.Frame(parent, bg=C[bg], highlightthickness=1 if border else 0,
                 highlightbackground=C[border] if border else C[bg], padx=pad, pady=pad)
    return f


def text_box(parent, initial=''):
    wrap = tk.Frame(parent, bg=C['surface'], highlightthickness=2, highlightbackground=C['border2'],
                    highlightcolor=C['gold'], padx=10, pady=8)
    t = tk.Text(wrap, height=4, font=F['body'], wrap='word', relief='flat', bd=0, bg=C['surface'], fg=C['text'],
                insertbackground=C['gold'])
    t.tag_configure('rtl', justify='right' if i18n.rtl() else 'left')
    t.insert('1.0', i18n.tr(initial), 'rtl')
    t.bind('<KeyRelease>', lambda e: t.tag_add('rtl', '1.0', 'end'))
    t.bind('<FocusIn>', lambda e: wrap.configure(highlightbackground=C['gold']))
    t.bind('<FocusOut>', lambda e: wrap.configure(highlightbackground=C['border2']))
    t.pack(fill='both', expand=True)
    return wrap, t


def field(parent, text, widget_factory):
    r = tk.Frame(parent, bg=C['sunken'], padx=10, pady=6)
    r.pack(fill='x', pady=3)
    tk.Label(r, text=text, font=F['small'], fg=C['text2'], bg=C['sunken']).pack(side='right')
    w = widget_factory(r)
    w.pack(side='left')
    return w


def step_title(parent, n, title):
    r = tk.Frame(parent, bg=parent.cget('bg'))
    r.pack(fill='x', pady=(0, 10))
    b = tk.Canvas(r, width=26, height=26, bg=parent.cget('bg'), highlightthickness=0)
    b.create_oval(1, 1, 25, 25, fill=C['gold'], outline=C['gold'])
    b.create_text(13, 13, text=str(n), font=F['btn'], fill='white')
    b.pack(side='right')
    label(r, title, 'h3').pack(side='right', padx=8)
    return r


# ============================================================================
# المعاينة (قماش + محاكاة)
# ============================================================================
class Preview(tk.Frame):
    def __init__(self, master, empty_text='اكتب طلبك ثم اضغط «صمّم»'):
        super().__init__(master, bg=C['velvet'])
        self.pattern, self.name, self._anim, self.fabric = None, 'design', None, 'velvet'
        self.empty_text = empty_text
        tb = tk.Frame(self, bg=C['velvet2'], padx=14, pady=8)
        tb.pack(fill='x')
        self.sim_btn = Pill(tb, 'محاكاة التطريز', self.simulate, kind='dark', icon='▶')
        self.sim_btn.pack(side='right')
        self.fab_lbl = tk.Label(tb, text='', font=F['small'], fg=C['on_velvet'], bg=C['velvet2'])
        self.fab_lbl.pack(side='right', padx=24)
        self.size_lbl = tk.Label(tb, text='', font=F['small'], fg=C['on_velvet'], bg=C['velvet2'])
        self.size_lbl.pack(side='left')
        self.cv = tk.Canvas(self, bg=C['velvet'], highlightthickness=0)
        self.cv.pack(fill='both', expand=True)
        self.cv.bind('<Configure>', lambda e: self.draw())
        bot = tk.Frame(self, bg=C['velvet'], padx=20, pady=10)
        bot.pack(fill='x')
        self.bar = tk.Canvas(bot, height=4, bg=C['velvet2'], highlightthickness=0)
        self.bar.pack(fill='x')
        self.prog = tk.Label(bot, text='', font=F['small'], fg=C['on_velvet'], bg=C['velvet'], anchor='e')
        self.prog.pack(fill='x', pady=(6, 0))

    def bg(self):
        return getattr(self.pattern, 'bg', None) or FAB_BG.get(self.fabric, C['velvet'])

    def show(self, pattern, name=None, fabric=None):
        self.pattern = pattern
        if name:
            self.name = name
        if fabric:
            self.fabric = fabric
        self.fab_lbl.config(text='القماش: ' + fabric_short(self.fabric))
        self.draw()

    def clear(self):
        self.pattern = None
        self.draw()

    def draw(self, upto=None):
        self.cv.delete('all')
        W, H = max(self.cv.winfo_width(), 50), max(self.cv.winfo_height(), 50)
        bg = self.bg() if self.pattern else C['velvet']
        self.cv.configure(bg=bg)
        if not self.pattern:
            self.cv.create_text(W / 2, H / 2 - 14, text='✦', font=(F['title'][0], 28), fill=C['on_velvet'])
            self.cv.create_text(W / 2, H / 2 + 24, text=self.empty_text, font=F['bodym'], fill=C['on_velvet'])
            self.size_lbl.config(text='')
            self.prog.config(text='')
            self._bar(0)
            return
        x0, y0, x1, y1 = self.pattern.bounds()
        s = min((W - 40) / max(x1 - x0, 1), (H - 40) / max(y1 - y0, 1))
        ox = W / 2 - (x0 + x1) / 2 * s
        oy = H / 2 + (y0 + y1) / 2 * s
        img = eng.rasterize(self.pattern, W, H, s, ox, oy, upto=upto, bg=hex_rgb(bg), width=2 if s > 2 else 1)
        self._img = tk.PhotoImage(data=base64.b64encode(eng.png_bytes(img)))
        self.cv.create_image(0, 0, image=self._img, anchor='nw')
        n = self.pattern.stitch_count()
        self.size_lbl.config(text='%.1f × %.1f سم' % ((x1 - x0) / 10, (y1 - y0) / 10))
        if upto is None:
            self.prog.config(text='%s غرزة · %d لون' % (format(n, ','), len(self.pattern.colors)))
            self._bar(1)

    def _bar(self, frac):
        self.bar.delete('all')
        w = self.bar.winfo_width()
        if frac > 0:
            self.bar.create_rectangle(w - w * frac, 0, w, 4, fill=C['gold'], width=0)

    def simulate(self):
        if not self.pattern:
            return
        if self._anim:
            self.after_cancel(self._anim)
        total = len(eng.segment_arrays(self.pattern)[0])
        step = max(40, total // 150)

        def tick(k):
            k = min(k, total)
            self.draw(upto=k)
            self._bar(k / max(total, 1))
            self.prog.config(text='المحاكاة: %d%%' % round(100 * k / max(total, 1)))
            if k < total:
                self._anim = self.after(35, tick, k + step)
            else:
                self._anim = None
                self.draw()
        tick(step)

    # -------------------------------------------------------------- الحفظ
    def _ask(self, ext, types):
        if not self.pattern:
            messagebox.showinfo('تنبيه', 'صمّم شيئاً أولاً.')
            return None
        return filedialog.asksaveasfilename(defaultextension=ext, initialfile=self.name + ext, filetypes=types)

    def _write(self, p):
        """نفس حفظ سطر الأوامر: فحص الدقة بعد القراءة من القرص + EMB حقيقي عبر Wilcom المحلي."""
        from dst_ai.cli import dst_cli
        p = dst_cli.save(self.pattern, p)
        msg = dst_cli.PRECISION.get(p, {}).get('message', '')
        if p in dst_cli.EMB_NOTE:
            msg += '\n⚠ ' + dst_cli.EMB_NOTE[p]
        return p, msg

    def save_dst(self):
        from dst_ai.engine import wilcom
        types = [('Tajima DST', '*.dst')] + ([('Wilcom EMB', '*.emb')] if wilcom.available() else [])
        p = self._ask('.dst', types)
        if not p:
            return
        try:
            p, msg = self._write(p)
        except Exception as ex:
            messagebox.showerror('خطأ', str(ex))
            return
        names = {v[0]: v[1] for v in dz.COLORS.values()}
        with open(os.path.splitext(p)[0] + '_الألوان.txt', 'w', encoding='utf-8') as f:
            f.write('ترتيب ألوان الخيوط لهذا التصميم:\n')
            for i, c in enumerate(self.pattern.colors, 1):
                f.write('%d) %s  %s\n' % (i, names.get(c, 'خيط الإرشاد' if c == '#c9a227' else ''), c))
        messagebox.showinfo('تم الحفظ', 'تم حفظ الملف:\n%s\n\nوحفظت معه ملف ترتيب ألوان الخيوط.\n\n%s' % (p, msg))

    def save_other(self):
        if not HAS_PE:
            messagebox.showinfo('تنبيه', 'الصيغ الأخرى تحتاج مكتبة pyembroidery.')
            return
        p = self._ask('.pes', [('Brother PES', '*.pes'), ('Janome JEF', '*.jef'), ('Melco EXP', '*.exp'),
                               ('Husqvarna VP3', '*.vp3'), ('Pfaff PEC', '*.pec')])
        if p:
            try:
                p, msg = self._write(p)
                messagebox.showinfo('تم الحفظ', 'تم حفظ الملف:\n' + p + '\n\n' + msg)
            except Exception as ex:
                messagebox.showerror('خطأ', str(ex))

    def save_png(self):
        p = self._ask('.png', [('PNG', '*.png')])
        if p:
            x0, y0, x1, y1 = self.pattern.bounds()
            if not getattr(self.pattern, 'bg', None):
                self.pattern.bg = self.bg()
            eng.render_png(self.pattern, p, px_per_mm=min(8, 2500 / max(x1 - x0, y1 - y0, 1)))
            messagebox.showinfo('تم الحفظ', 'تم حفظ صورة المعاينة:\n' + p)


# ============================================================================
# لوحة النتيجة (الحَكَم + الأرقام + فحص الماكينة + الحفظ)
# ============================================================================
class Inspector(tk.Frame):
    def __init__(self, master, pv, width=330):
        super().__init__(master, bg=C['surface'], width=width, highlightthickness=1, highlightbackground=C['border'])
        self.pack_propagate(False)
        self.pv = pv
        sc = Scroll(self, C['surface'])
        sc.pack(fill='both', expand=True)
        body = tk.Frame(sc.inner, bg=C['surface'], padx=18, pady=18)
        body.pack(fill='both', expand=True)
        self.v = tk.Frame(body, bg=C['sunken'], padx=14, pady=12)
        self.v.pack(fill='x')
        vr = tk.Frame(self.v, bg=C['sunken'])
        vr.pack(fill='x')
        self.score = tk.Label(vr, text='—', font=F['score'], bg=C['sunken'], fg=C['muted'])
        self.score.pack(side='left')
        self.of = tk.Label(vr, text='/100', font=F['small'], bg=C['sunken'], fg=C['muted'])
        self.of.pack(side='left', anchor='s', pady=(0, 8))
        self.v_title = tk.Label(vr, text='لا تصميم بعد', font=F['h3'], bg=C['sunken'], fg=C['text2'], anchor='e')
        self.v_title.pack(side='right', anchor='n')
        self.v_sub = tk.Label(self.v, text='الحَكَم يقيّم كل تصميم تلقائياً', font=F['small'], bg=C['sunken'],
                              fg=C['muted'], anchor='e', justify='right')
        self.v_sub.pack(fill='x')
        grid = tk.Frame(body, bg=C['surface'])
        grid.pack(fill='x', pady=12)
        self.tiles = {}
        for i, key in enumerate(('size', 'stitches', 'colors', 'time')):
            t = tk.Frame(grid, bg=C['sunken'], padx=12, pady=8)
            t.grid(row=i // 2, column=1 - i % 2, sticky='nsew', padx=3, pady=3)
            val = tk.Label(t, text='—', font=F['num'], bg=C['sunken'], fg=C['text'], anchor='e')
            val.pack(fill='x')
            tk.Label(t, text={'size': 'المقاس', 'stitches': 'الغرز', 'colors': 'الألوان', 'time': 'وقت التطريز'}[key],
                     font=F['small'], bg=C['sunken'], fg=C['muted'], anchor='e').pack(fill='x')
            self.tiles[key] = val
        grid.columnconfigure(0, weight=1)
        grid.columnconfigure(1, weight=1)
        label(body, 'فحص الماكينة', 'h3').pack(fill='x', pady=(4, 6))
        self.checks = tk.Frame(body, bg=C['surface'])
        self.checks.pack(fill='x')
        self.m = tk.Frame(body, bg=C['sunken'], padx=12, pady=10)
        self.m.pack(fill='x', pady=12)
        tk.Label(self.m, text='كيف صُمّم؟', font=F['bodym'], bg=C['sunken'], fg=C['text'], anchor='e').pack(fill='x')
        self.m_txt = tk.Label(self.m, text='—', font=F['small'], bg=C['sunken'], fg=C['text2'], anchor='e',
                              justify='right', wraplength=width - 70)
        self.m_txt.pack(fill='x')
        save = tk.Frame(self, bg=C['surface'], padx=18, pady=14)
        save.pack(fill='x', side='bottom')
        Pill(save, 'حفظ ملف DST', self.save, kind='secondary', icon='⤓').pack(fill='x')
        r = tk.Frame(save, bg=C['surface'])
        r.pack(fill='x', pady=(8, 0))
        Pill(r, 'PES · JEF · EXP', pv.save_other, kind='ghost', padx=8).pack(side='left')
        Pill(r, 'صورة PNG', pv.save_png, kind='ghost', padx=8).pack(side='right')
        self.check = None
        self._row('info', 'سيظهر هنا فحص الماكينة بعد التصميم')

    def _row(self, level, text):
        bg, fg, ic = {'ok': ('ok_soft', 'ok', '✓'), 'warn': ('warn_soft', 'warn', '⚠'), 'error': ('err_soft', 'err', '✕'),
                      'info': ('sunken', 'muted', '•')}[level]
        r = tk.Frame(self.checks, bg=C[bg], padx=10, pady=6)
        r.pack(fill='x', pady=2)
        tk.Label(r, text=ic, font=F['bodym'], bg=C[bg], fg=C[fg]).pack(side='right')
        tk.Label(r, text=text, font=F['small'], bg=C[bg], fg=C['text'], anchor='e', justify='right',
                 wraplength=250).pack(side='right', fill='x', expand=True, padx=(0, 6))

    def clear(self):
        for w in self.checks.winfo_children():
            w.destroy()

    def update_result(self, pat, info, method=''):
        self.clear()
        verdict = (info or {}).get('verdict') or {}
        chk = (info or {}).get('check') or R.check(pat)
        self.check = chk
        errors = [m for lv, m in chk['issues'] if lv == 'error']
        warns = [m for lv, m in chk['issues'] if lv == 'warn']
        score = verdict.get('score')
        if errors:
            st, title = 'err', 'خطأ ماكينة — لا تطرّزه'
        elif verdict.get('ok', not warns):
            st, title = 'ok', 'ناجح — جاهز للماكينة'
        else:
            st, title = 'warn', 'يحتاج مراجعة'
        soft = {'ok': 'ok_soft', 'warn': 'warn_soft', 'err': 'err_soft'}[st]
        for w in (self.v, self.v.winfo_children()[0], self.score, self.of, self.v_title, self.v_sub):
            w.configure(bg=C[soft])
        self.score.configure(text=str(score) if score is not None else '—', fg=C[st])
        self.v_title.configure(text=title, fg=C[st])
        reasons = verdict.get('reasons') or []
        self.v_sub.configure(text=('الحَكَم: ' + reasons[0]) if reasons else 'الحَكَم: لا ملاحظات', wraplength=270)
        x0, y0, x1, y1 = pat.bounds()
        n = pat.stitch_count()
        self.tiles['size'].configure(text='%.0f × %.0f سم' % ((x1 - x0) / 10, (y1 - y0) / 10))
        self.tiles['stitches'].configure(text=format(n, ','))
        self.tiles['colors'].configure(text=str(len(pat.colors)))
        self.tiles['time'].configure(text='≈ %d د' % round(chk['stats'].get('minutes', n / 750)))
        if not errors:
            self._row('ok', 'لا أخطاء ماكينة · كل الغرز ضمن حدود DST')
        for m in errors[:4]:
            self._row('error', m)
        for m in warns[:5]:
            self._row('warn', m)
        if len(warns) > 5:
            self._row('info', 'و %d تحذيرات أخرى' % (len(warns) - 5))
        self.m_txt.configure(text=method or '—')

    def save(self):
        if self.check and any(lv == 'error' for lv, _ in self.check['issues']):
            if not messagebox.askyesno('خطأ ماكينة', 'في هذا التصميم خطأ ماكينة قد يكسر الإبرة أو الخيط.\nهل تريد الحفظ رغم ذلك؟'):
                return
        self.pv.save_dst()


# ============================================================================
# 1) صمّم بالكلام
# ============================================================================
def plan_tags(u):
    tags = []
    if not u:
        return tags
    if u['mode'] == 'garment':
        g = GM.G[u['garment']]
        tags.append(g['ar'])
        if u.get('piece') in g['pieces']:
            tags.append(g['pieces'][u['piece']]['ar'])
        elif u.get('set'):
            tags.append('الطقم كاملاً')
        tags.append(fabric_short(g['fabric']))
    elif u['mode'] == 'karakou':
        r = u['req']
        tags.append('%s كاراكو' % L.PART_AR.get(r['part'], r['part']))
        if r.get('technique'):
            tags.append(L.TECHNIQUE_AR.get(r['technique'], r['technique']))
        if r.get('size'):
            tags.append('مقاس %d' % r['size'])
        if r.get('width'):
            tags.append('%g سم' % round(r['width'] / 10, 1))
        for k, base in MOTIF_BASE.items():
            v = r['weights'].get(k, base)
            if v == 0:
                tags.append('بلا ' + MOTIF_AR[k])
            elif v > base:
                tags.append(MOTIF_AR[k] + ' كثيرة')
        d = {0.30: 'بسيط', 0.55: 'كثيف'}.get(r.get('density'))
        if d:
            tags.append(d)
        if r.get('color'):
            tags.append(color_ar(r['color']))
        if r.get('accent'):
            tags.append('الورود ' + color_ar(r['accent']))
        tags.append(fabric_short(u.get('fabric') or 'velvet'))
    else:
        s = u['spec']
        for e in s['elements']:
            if e['type'] == 'text':
                tags.append('«%s» %s' % (e.get('text', ''), color_ar(e.get('color'))))
            else:
                n = e.get('count', 1)
                tags.append(('%d × ' % n if n > 1 else '') + SHAPE_AR.get(e.get('shape'), e.get('shape', '')) + ' ' +
                            color_ar(e.get('color')))
        if s.get('size_mm'):
            tags.append('%g سم' % round(s['size_mm'] / 10, 1))
        if u.get('fabric') and u['fabric'] != 'woven':
            tags.append(fabric_short(u['fabric']))
    return [t.strip() for t in tags if t and t.strip()]


class DesignScreen(tk.Frame):
    def __init__(self, master, app):
        super().__init__(master, bg=C['canvas'])
        self.app, self.seed, self.text, self.busy = app, None, '', False
        # الطلب (يمين)
        req = tk.Frame(self, bg=C['canvas'], width=370)
        req.pack(side='right', fill='y')
        req.pack_propagate(False)
        sc = Scroll(req, C['canvas'])
        sc.pack(fill='both', expand=True)
        b = tk.Frame(sc.inner, bg=C['canvas'], padx=22, pady=22)
        b.pack(fill='both', expand=True)
        self.title = label(b, 'ماذا تريد أن نطرّز؟', 'h2')
        self.title.pack(fill='x')
        box, self.txt = text_box(b, DESIGN_EXAMPLES[0])
        box.pack(fill='x', pady=(10, 4))
        self.txt.bind('<Control-Return>', lambda e: (self.design(), 'break')[1])
        label(b, 'أي لغة أو لهجة · Ctrl+Enter للتصميم', 'small', 'muted').pack(fill='x')
        self.und_lbl = label(b, 'فهمت طلبك هكذا:', 'small', 'text2')
        self.und_lbl.pack(fill='x', pady=(14, 6))
        self.tags = Flow(b)
        self.tags.pack(fill='x')
        self.how = label(b, 'سيظهر هنا ما فهمته من طلبك', 'small', 'muted')
        self.how.pack(fill='x', pady=(4, 0))
        acts = tk.Frame(b, bg=C['canvas'])
        acts.pack(fill='x', pady=14)
        self.go = Pill(acts, 'صمّم', self.design, kind='primary', icon='✦', pady=9)
        self.go.pack(side='right', fill='x', expand=True)
        Pill(acts, 'تصميم آخر', self.another, kind='secondary', icon='⟳', pady=9).pack(side='left', padx=(0, 8))
        label(b, 'جرّب مثلاً', 'small', 'text2').pack(fill='x', pady=(4, 6))
        self.ex = Flow(b)
        self.ex.pack(fill='x')
        self.set_examples(DESIGN_EXAMPLES)
        opt = card(b)
        opt.pack(fill='x', pady=16)
        tk.Label(opt, text='الإعدادات', font=F['bodym'], bg=C['surface'], fg=C['text'], anchor='e').pack(fill='x', pady=(0, 6))
        self.fab = tk.StringVar(value=AUTO_FABRIC)
        self.dens = tk.StringVar(value='عادية')
        self.size = tk.StringVar(value='')
        self.font = tk.StringVar(value='Arial')
        self.guides = tk.BooleanVar(value=True)
        field(opt, 'القماش', lambda p: ttk.Combobox(p, textvariable=self.fab, values=[AUTO_FABRIC] + FABRIC_AR, width=22,
                                                     state='readonly', justify='right'))
        field(opt, 'المقاس (سم)', lambda p: ttk.Entry(p, textvariable=self.size, width=8, justify='center'))
        field(opt, 'كثافة الأشكال', lambda p: ttk.Combobox(p, textvariable=self.dens, values=['خفيفة', 'عادية', 'كثيفة'],
                                                           width=8, state='readonly', justify='center'))
        field(opt, 'خط الكتابة', lambda p: ttk.Combobox(p, textvariable=self.font, values=FONTS, width=16, justify='center'))
        field(opt, 'إطار وخط وسط (مثل ملفاتك)', lambda p: ttk.Checkbutton(p, variable=self.guides, style='Sunken.TCheckbutton'))
        # النتيجة (يسار) + المعاينة (وسط)
        self.pv = Preview(self)
        self.insp = Inspector(self, self.pv)
        self.insp.pack(side='left', fill='y')
        self.pv.pack(side='left', fill='both', expand=True)

    def set_examples(self, items):
        self.ex.clear()
        for e in items:
            self.ex.add(Pill(self.ex, e, lambda s=e: self.use(s), kind='chip', radius=14, padx=12, pady=4))

    def mode(self, shapes=False):
        self.title.config(text='أشكال وكتابة' if shapes else 'ماذا تريد أن نطرّز؟')
        self.set_examples(SHAPE_EXAMPLES if shapes else DESIGN_EXAMPLES)

    def use(self, s):
        self.txt.delete('1.0', 'end')
        self.txt.insert('1.0', s, 'rtl')
        self.design()

    def design(self):
        self.text = self.txt.get('1.0', 'end').strip()
        if self.text:
            self.seed = None
            self._run()

    def another(self):
        if not self.text:
            return self.design()
        self.seed = None
        self._run()

    def _run(self):
        if self.busy:
            return
        self.busy = True
        self.go.set(text='أصمّم...', enabled=False)
        self.app.set_status('⏳ أفهم الطلب وأركّب التصميم...')
        text, lib, guides = self.text, self.app.lib, self.guides.get()
        fab = fabric_key(self.fab.get())
        dens = {'خفيفة': 'light', 'عادية': 'normal', 'كثيفة': 'dense'}[self.dens.get()]
        font = self.font.get().strip() or 'Arial'
        try:
            size_cm = float(self.size.get().replace(',', '.')) if self.size.get().strip() else None
        except ValueError:
            size_cm = None
        use_llm = bool(self.app.settings.get('use_llm', True))

        def work():
            try:
                res = brain.make(text, lib, self.seed, font=font, density=dens, fabric=fab, guides=guides,
                                 use_llm=use_llm, size_cm=size_cm, model=self.app.settings.get('model') or None)
            except Exception as ex:
                res = (None, 'حدث خطأ: %s' % ex, None, None)
            self.after(0, done, res)

        def done(res):
            self.busy = False
            self.go.set(text='صمّم', enabled=True)
            pat, msg, name, u = res
            self.tags.clear()
            if pat is None:
                self.how.config(text=msg, fg=C['err'], wraplength=320)
                self.app.set_status('لم يكتمل التصميم')
                return
            for t in plan_tags(u):
                self.tags.add(Pill(self.tags, t, kind='tag', radius=14, padx=12, pady=4))
            self.how.config(text='عبر: %s%s' % (u.get('how', ''), ('\n' + u['note']) if u.get('note') else ''),
                            fg=C['muted'], wraplength=320)
            fabric = fab or u.get('fabric') or 'velvet'
            if u['mode'] == 'garment' and not getattr(pat, 'bg', None):
                pat.bg = GARMENT_BG.get(u['garment'])
            self.pv.show(pat, name, fabric)
            summary = (u.get('summary') or '').split('\n')
            method = '\n'.join(l for l in summary if l.strip() and not l.startswith('الحَكَم'))[:600]
            self.insp.update_result(pat, u, method)
            self.app.set_status('✔ التصميم جاهز: %s' % name)
        threading.Thread(target=work, daemon=True).start()

    def run_text(self, text):
        self.txt.delete('1.0', 'end')
        self.txt.insert('1.0', text, 'rtl')
        self.design()


# ============================================================================
# 2) الأزياء الجزائرية
# ============================================================================
class GarmentsScreen(tk.Frame):
    CARD_W, SW_H = 250, 130

    def __init__(self, master, app):
        super().__init__(master, bg=C['canvas'])
        self.app, self.region, self.sel, self.photos, self.cards = app, 'الكل', None, {}, {}
        head = tk.Frame(self, bg=C['canvas'], padx=30, pady=24)
        head.pack(fill='x')
        self.set_btn = Pill(head, 'ولّد كل قطع الزي المختار', self.make_set, kind='secondary', icon='✦')
        self.set_btn.pack(side='left', anchor='n')
        self.set_btn.set(enabled=False)
        self.new = tk.BooleanVar(value=bool(app.settings.get('garment_new', True)))
        ttk.Checkbutton(head, text='تصميم جديد كلياً (ليس من ملفاتي)', variable=self.new, command=self._mode,
                        style='Canvas.TCheckbutton').pack(side='left', anchor='n', padx=14, pady=8)
        t = tk.Frame(head, bg=C['canvas'])
        t.pack(side='right')
        label(t, 'الأزياء التقليدية الجزائرية', 'title').pack(fill='x')
        label(t, '13 زيّاً من كل الجهات — اختر زيّاً ثم قطعة، أو ولّد الطقم كاملاً (DST + معاينة لكل قطعة)', 'body',
              'text2').pack(fill='x')
        self.filt = tk.Frame(self, bg=C['canvas'], padx=30)
        self.filt.pack(fill='x')
        regions = ['الكل']
        for g in GM.G.values():
            if g['region'] not in regions:
                regions.append(g['region'])
        self.rbtns = {}
        for r in regions:
            p = Pill(self.filt, r, lambda r=r: self.filter(r), kind='chip_on' if r == 'الكل' else 'chip', radius=14,
                     padx=14, pady=5)
            p.pack(side='right', padx=3)
            self.rbtns[r] = p
        self.selbar = tk.Frame(self, bg=C['gold_soft'], padx=16, pady=10)
        self.sel_lbl = tk.Label(self.selbar, text='', font=F['bodym'], bg=C['gold_soft'], fg=C['text'])
        self.sel_lbl.pack(side='right')
        self.pieces = tk.Frame(self.selbar, bg=C['gold_soft'])
        self.pieces.pack(side='right', padx=12)
        self.sc = Scroll(self, C['canvas'])
        self.sc.pack(fill='both', expand=True, padx=(16, 30), pady=(14, 0))
        self.grid_f = self.sc.inner
        self.grid_f.bind('<Configure>', lambda e: self._layout(), add='+')
        for gk, g in GM.G.items():
            self.cards[gk] = self._card(gk, g)
        self._cols = 0
        self.after(200, self._layout)

    def _card(self, gk, g):
        c = tk.Frame(self.grid_f, bg=C['surface'], highlightthickness=1, highlightbackground=C['border'], cursor='hand2')
        sw = tk.Label(c, bg=GARMENT_BG.get(gk, C['velvet']), width=self.CARD_W, height=self.SW_H, bd=0,
                      text='⏳', fg=C['on_velvet'], font=F['small'], compound='center')
        sw.configure(image=self._blank())
        sw.pack(fill='x')
        b = tk.Frame(c, bg=C['surface'], padx=12, pady=10)
        b.pack(fill='x')
        tk.Label(b, text=g['ar'], font=F['h3'], bg=C['surface'], fg=C['text'], anchor='e', justify='right',
                 wraplength=self.CARD_W - 20).pack(fill='x')
        tk.Label(b, text='%s · %s' % (g['region'], g.get('note', '').split('،')[0][:40]), font=F['small'],
                 bg=C['surface'], fg=C['muted'], anchor='e', justify='right', wraplength=self.CARD_W - 20).pack(fill='x')
        tk.Label(b, text=' · '.join(p['ar'] for p in g['pieces'].values()), font=F['small'], bg=C['surface'],
                 fg=C['burg'], anchor='e', justify='right', wraplength=self.CARD_W - 20).pack(fill='x')
        for w in [c, sw, b] + b.winfo_children():
            w.bind('<Button-1>', lambda e, k=gk: self.select(k))
        c.sw = sw
        return c

    def _blank(self):
        if not hasattr(self, '_bl'):
            self._bl = tk.PhotoImage(width=self.CARD_W, height=self.SW_H)
        return self._bl

    def _layout(self):
        W = self.sc.cv.winfo_width()
        cols = max(1, W // (self.CARD_W + 16))
        vis = [k for k, g in GM.G.items() if self.region == 'الكل' or g['region'] == self.region]
        for k, c in self.cards.items():
            c.grid_forget()
        for i, k in enumerate(vis):
            self.cards[k].grid(row=i // cols, column=cols - 1 - i % cols, padx=8, pady=8, sticky='n')
        self._cols = cols

    def filter(self, r):
        self.region = r
        for k, p in self.rbtns.items():
            p.set(kind='chip_on' if k == r else 'chip')
        self._layout()

    def select(self, gk):
        if self.sel in self.cards:
            self.cards[self.sel].configure(highlightthickness=1, highlightbackground=C['border'])
        self.sel = gk
        self.cards[gk].configure(highlightthickness=2, highlightbackground=C['gold'])
        g = GM.G[gk]
        self.sel_lbl.config(text='%s — صمّم قطعة:' % g['ar'])
        for w in self.pieces.winfo_children():
            w.destroy()
        for pk, p in g['pieces'].items():
            Pill(self.pieces, p['ar'], lambda pk=pk: self.design_piece(pk), kind='secondary', radius=14, padx=12,
                 pady=4, font=F['small']).pack(side='right', padx=3)
        self.selbar.pack(fill='x', padx=30, pady=(12, 0), before=self.sc)
        self.set_btn.set(enabled=True)

    def _mode(self):
        self.app.settings['garment_new'] = bool(self.new.get())
        save_settings(self.app.settings)
        if self.app.lib is not None:
            self.library_ready(self.app.lib)             # معاينات البطاقات بنفس الطريقة

    def design_piece(self, pk):
        g = GM.G[self.sel]
        self.app.show('design')
        self.app.screens['design'].run_text('%s %s%s' % (g['pieces'][pk]['ar'], g['ar'],
                                                       ' جديد كلياً' if self.new.get() else ''))

    def make_set(self):
        if not self.sel:
            return
        if self.app.lib is None:
            messagebox.showinfo('انتظر', 'المكتبة ما زالت تُفهرس، انتظر قليلاً...')
            return
        d = filedialog.askdirectory(title='اختر مجلداً لحفظ قطع الزي')
        if not d:
            return
        gk, lib = self.sel, self.app.lib
        self.set_btn.set(text='أولّد القطع...', enabled=False)

        def work():
            done, err = [], None
            try:
                sid = GM.pick_set(lib, gk)
                new = bool(self.new.get())
                for i, pk in enumerate(GM.G[gk]['pieces']):
                    self.after(0, self.app.set_status, '⏳ %s: القطعة %d من %d' % (GM.G[gk]['ar'], i + 1, len(GM.G[gk]['pieces'])))
                    pat, s, name, meta = GM.make_piece(lib, gk, pk, None, GM.G[gk]['ar'], set_id=sid, new=new)
                    R.autofix(pat)
                    from dst_ai.cli import dst_cli
                    path = dst_cli.save(pat, os.path.join(d, name + '.dst'))   # مع فحص الدقة
                    if dst_cli.PRECISION.get(path, {}).get('ok') is False:
                        raise IOError(dst_cli.PRECISION[path]['message'])
                    pat.bg = GARMENT_BG.get(gk)
                    eng.render_png(pat, os.path.splitext(path)[0] + '.png', px_per_mm=4)
                    done.append(name)
            except Exception as ex:
                err = ex
            self.after(0, fin, done, err)

        def fin(done, err):
            self.set_btn.set(text='ولّد كل قطع الزي المختار', enabled=True)
            self.app.set_status('✔ حُفظت %d قطعة' % len(done))
            if err:
                messagebox.showerror('خطأ', str(err))
            else:
                messagebox.showinfo('تم', 'حُفظت %d قطعة (DST + PNG) في:\n%s' % (len(done), d))
        threading.Thread(target=work, daemon=True).start()

    def library_ready(self, lib):
        """معاينات البطاقات: من الذاكرة إن وُجدت، وإلا تُولَّد في الخلفية مرة واحدة."""
        new = bool(self.new.get())
        cdir = PREVIEW_CACHE + ('_new' if new else '')
        os.makedirs(cdir, exist_ok=True)

        def work():
            for gk in GM.G:
                path = os.path.join(cdir, gk + '.png')
                if not os.path.exists(path):
                    try:
                        pk = next(iter(GM.G[gk]['pieces']))
                        pat, s, n, meta = GM.make_piece(lib, gk, pk, 11, GM.G[gk]['ar'], new=new)
                        R.autofix(pat)
                        data = pattern_photo(pat, self.CARD_W, self.SW_H, GARMENT_BG.get(gk, C['velvet']), pad=8)
                        with open(path, 'wb') as f:
                            f.write(data)
                    except Exception:
                        continue
                self.after(0, self._set_photo, gk, path)
        threading.Thread(target=work, daemon=True).start()

    def _set_photo(self, gk, path):
        try:
            ph = tk.PhotoImage(file=path)
        except Exception:
            return
        self.photos[gk] = ph
        self.cards[gk].sw.configure(image=ph, text='')


# ============================================================================
# 3) من صورة إلى تطريز
# ============================================================================
class ImageScreen(tk.Frame):
    def __init__(self, master, app):
        super().__init__(master, bg=C['canvas'])
        self.app, self.rgb, self.path = app, None, None
        head = tk.Frame(self, bg=C['canvas'], padx=30, pady=24)
        head.pack(fill='x')
        label(head, 'من صورة إلى تطريز', 'title').pack(fill='x')
        label(head, 'ثلاث خطوات: اختر صورة ← اضبط المقاس والألوان ← احفظ DST. كل شيء على جهازك.', 'body', 'text2').pack(fill='x')
        cols = tk.Frame(self, bg=C['canvas'], padx=30)
        cols.pack(fill='both', expand=True, pady=(0, 24))
        right = tk.Frame(cols, bg=C['canvas'], width=400)
        right.pack(side='right', fill='y')
        right.pack_propagate(False)
        s1 = card(right, pad=18)
        s1.pack(fill='x')
        step_title(s1, 1, 'اختر الصورة')
        self.drop = tk.Canvas(s1, height=150, bg=C['sunken'], highlightthickness=0, cursor='hand2')
        self.drop.pack(fill='x')
        self.drop.bind('<Configure>', lambda e: self._draw_drop())
        self.drop.bind('<Button-1>', lambda e: self.choose())
        tip = tk.Frame(s1, bg=C['warn_soft'], padx=10, pady=8)
        tip.pack(fill='x', pady=(10, 0))
        tk.Label(tip, text='أفضل نتيجة: رسم أو شعار بألوان مسطحة وخلفية واحدة. الصور الفوتوغرافية لا تعطي تطريزاً جيداً.',
                 font=F['small'], bg=C['warn_soft'], fg=C['text'], justify='right', anchor='e', wraplength=330).pack(fill='x')
        s2 = card(right, pad=18)
        s2.pack(fill='x', pady=16)
        step_title(s2, 2, 'المقاس والألوان')
        self.w = tk.StringVar(value='10')
        self.nc = tk.StringVar(value='تلقائي')
        self.fab = tk.StringVar(value=FABRIC_AR[0])
        self.ol = tk.BooleanVar(value=True)
        field(s2, 'العرض (سم)', lambda p: ttk.Entry(p, textvariable=self.w, width=8, justify='center'))
        field(s2, 'عدد الألوان', lambda p: ttk.Combobox(p, textvariable=self.nc, values=['تلقائي'] + [str(i) for i in range(1, 13)],
                                                        width=8, state='readonly', justify='center'))
        field(s2, 'القماش', lambda p: ttk.Combobox(p, textvariable=self.fab, values=FABRIC_AR, width=22, state='readonly',
                                                   justify='right'))
        field(s2, 'إطار ساتان حول المناطق', lambda p: ttk.Checkbutton(p, variable=self.ol, style='Sunken.TCheckbutton'))
        self.conv = Pill(s2, 'حوّل إلى تطريز', self.convert, kind='primary', icon='✦', pady=9)
        self.conv.pack(fill='x', pady=(10, 0))
        left = card(cols, pad=18)
        left.pack(side='left', fill='both', expand=True, padx=(0, 18))
        step_title(left, 3, 'المعاينة والحفظ')
        self.pv = Preview(left, empty_text='ستظهر هنا معاينة الغرز على قماشك')
        self.pv.pack(fill='both', expand=True)
        bot = tk.Frame(left, bg=C['surface'])
        bot.pack(fill='x', pady=(10, 0))
        self.pal = tk.Canvas(bot, height=22, width=200, bg=C['surface'], highlightthickness=0)
        self.pal.pack(side='left')
        self.res = tk.Label(bot, text='الألوان: تُكتشف تلقائياً', font=F['small'], bg=C['surface'], fg=C['muted'],
                            anchor='e', justify='right', wraplength=420)
        self.res.pack(side='right', fill='x', expand=True)
        sv = tk.Frame(left, bg=C['surface'])
        sv.pack(fill='x', pady=(10, 0))
        Pill(sv, 'حفظ ملف DST', self.pv.save_dst, kind='secondary', icon='⤓').pack(side='right', fill='x', expand=True)
        Pill(sv, 'PES · JEF', self.pv.save_other, kind='ghost').pack(side='left')
        Pill(sv, 'PNG', self.pv.save_png, kind='ghost').pack(side='left')
        self._thumb = None

    def _draw_drop(self):
        cv = self.drop
        cv.delete('all')
        W, H = cv.winfo_width(), cv.winfo_height()
        cv.create_rectangle(3, 3, W - 3, H - 3, outline=C['border2'], dash=(6, 4), width=2)
        if self._thumb:
            cv.create_image(W / 2, H / 2 - 10, image=self._thumb)
            cv.create_text(W / 2, H - 16, text=os.path.basename(self.path) + ' — اضغط للتغيير', font=F['small'], fill=C['text2'])
        else:
            cv.create_text(W / 2, H / 2 - 30, text='⤒', font=(F['title'][0], 22), fill=C['gold'])
            cv.create_text(W / 2, H / 2 + 4, text='اضغط لاختيار صورة', font=F['bodym'], fill=C['text'])
            cv.create_text(W / 2, H / 2 + 30, text='JPG · PNG · WebP · BMP — أي دقة', font=F['small'], fill=C['muted'])

    def choose(self):
        p = filedialog.askopenfilename(filetypes=[('صور', '*.png *.jpg *.jpeg *.gif *.bmp *.webp *.tif *.tiff'), ('الكل', '*.*')])
        if not p:
            return
        try:
            self.rgb = DG.load_image(p)
        except Exception as ex:
            messagebox.showerror('خطأ', 'لم أستطع فتح الصورة:\n%s' % ex)
            return
        self.path = p
        h, w = self.rgb.shape[:2]
        k = max(1, int(np.ceil(max(w / 300, h / 110))))
        small = np.ascontiguousarray(self.rgb[::k, ::k, :3]).astype(np.uint8)
        self._thumb = tk.PhotoImage(data=base64.b64encode(eng.png_bytes(small)))
        self._draw_drop()

    def convert(self):
        if self.rgb is None:
            return self.choose()
        try:
            width = float(self.w.get().replace(',', '.')) * 10
        except ValueError:
            messagebox.showinfo('تنبيه', 'اكتب العرض بالأرقام (سم).')
            return
        nc = 0 if self.nc.get() == 'تلقائي' else int(self.nc.get())
        fab = fabric_key(self.fab.get()) or 'woven'
        self.conv.set(text='أحوّل...', enabled=False)
        rgb, outline = self.rgb, self.ol.get()

        def work():
            try:
                pat = DG.image_to_pattern(rgb, width, nc, fabric=fab, density='normal', outline=outline)
                R.autofix(pat)
                chk = R.check(pat, fabric=fab)
                res = (pat, chk, None)
            except Exception as ex:
                res = (None, None, ex)
            self.after(0, done, res)

        def done(res):
            self.conv.set(text='حوّل إلى تطريز', enabled=True)
            pat, chk, err = res
            if err:
                self.res.config(text='تعذر التحويل: %s' % err, fg=C['err'])
                return
            self.pv.show(pat, os.path.splitext(os.path.basename(self.path))[0], fab)
            self.pal.delete('all')
            for i, c in enumerate(dict.fromkeys(pat.colors)):
                self.pal.create_oval(4 + i * 24, 2, 22 + i * 24, 20, fill=c, outline=C['border2'])
            errs = sum(1 for lv, _ in chk['issues'] if lv == 'error')
            warns = sum(1 for lv, _ in chk['issues'] if lv == 'warn')
            self.res.config(text='%d لون · %s غرزة · ≈ %d دقيقة · %s' % (
                len(set(pat.colors)), format(pat.stitch_count(), ','), round(chk['stats'].get('minutes', 0)),
                'خطأ ماكينة!' if errs else ('%d تحذير' % warns if warns else 'جاهز للماكينة')),
                fg=C['err'] if errs else C['text2'])
        threading.Thread(target=work, daemon=True).start()


# ============================================================================
# 4) مكتبتي
# ============================================================================
class LibraryScreen(tk.Frame):
    def __init__(self, master, app):
        super().__init__(master, bg=C['canvas'])
        self.app, self.items = app, {}
        side = tk.Frame(self, bg=C['canvas'], width=430, padx=22, pady=22)
        side.pack(side='right', fill='y')
        side.pack_propagate(False)
        label(side, 'مكتبتي', 'title').pack(fill='x')
        self.info = label(side, '', 'small', 'muted', wraplength=380)
        self.info.pack(fill='x', pady=(0, 10))
        self.part = tk.StringVar(value='الكل')
        self.q = tk.StringVar()
        field(side, 'القطعة', lambda p: ttk.Combobox(p, textvariable=self.part, state='readonly', width=12, justify='center',
                                                     values=['الكل'] + [L.PART_AR[k] for k in ('neck', 'sleeve', 'dfara', 'back', 'trousers', 'other')]))
        field(side, 'بحث بالاسم', lambda p: ttk.Entry(p, textvariable=self.q, width=20))
        self.part.trace_add('write', lambda *a: self.refresh())
        self.q.trace_add('write', lambda *a: self.refresh())
        cols = ('n', 'size', 'part', 'name')
        self.tree = ttk.Treeview(side, columns=cols, show='headings', height=20)
        for c, t, w in zip(cols, ('الغرز', 'المقاس (سم)', 'القطعة', 'الملف'), (70, 90, 60, 160)):
            self.tree.heading(c, text=t)
            self.tree.column(c, width=w, anchor='center')
        self.tree.pack(fill='both', expand=True, pady=10)
        self.tree.bind('<<TreeviewSelect>>', self.select)
        Pill(side, 'إظهار الملف في المجلد', self.reveal, kind='secondary', icon='▤').pack(fill='x')
        self.pv = Preview(self, empty_text='اختر تصميماً من القائمة لمعاينته')
        self.pv.pack(side='left', fill='both', expand=True)

    def refresh(self):
        lib = self.app.lib
        if not lib:
            return
        self.tree.delete(*self.tree.get_children())
        inv = {v: k for k, v in L.PART_AR.items()}
        part = inv.get(self.part.get())
        self.items = {}
        for d in lib.search(part=part, text=self.q.get().strip() or None):
            iid = self.tree.insert('', 'end', values=(format(d['n'], ','), '%.0f × %.0f' % (d['w'] / 10, d['h'] / 10),
                                                      L.PART_AR.get(d['part']), d['name']))
            self.items[iid] = d
        self.info.config(text='%d تصميم في %s' % (len(self.items), lib.root))

    def select(self, _=None):
        sel = self.tree.selection()
        if not sel:
            return
        d = self.items[sel[0]]
        try:
            self.pv.show(pattern_from_dst(d['path']), d['name'], 'velvet')
            self.app.set_status('%s — %s — زخارف مستخرجة: %d' % (d['name'], L.PART_AR.get(d['part']), d['n_motifs']))
        except Exception as ex:
            self.app.set_status('تعذر فتح الملف: %s' % ex)

    def reveal(self):
        sel = self.tree.selection()
        if sel:
            subprocess.Popen(['explorer', '/select,', os.path.normpath(self.items[sel[0]]['path'])])


# ============================================================================
# 5) الإعدادات
# ============================================================================
class SettingsScreen(tk.Frame):
    def __init__(self, master, app):
        super().__init__(master, bg=C['canvas'], padx=30, pady=24)
        self.app = app
        label(self, 'الإعدادات', 'title').pack(fill='x')
        c0 = card(self, pad=18)
        c0.pack(fill='x', pady=(16, 0))
        tk.Label(c0, text='لغة الواجهة', font=F['h3'], bg=C['surface'], fg=C['text'], anchor='e').pack(fill='x')
        r0 = tk.Frame(c0, bg=C['surface'])
        r0.pack(fill='x', pady=(8, 0))
        for code, name in i18n.LANGS.items():
            Pill(r0, name, lambda c=code: app.set_language(c), kind='chip_on' if code == i18n.LANG else 'chip',
                 padx=14, pady=6).pack(side='right', padx=3)
        c1 = card(self, pad=18)
        c1.pack(fill='x', pady=(16, 0))
        tk.Label(c1, text='مكتبة التصاميم', font=F['h3'], bg=C['surface'], fg=C['text'], anchor='e').pack(fill='x')
        self.lib_lbl = tk.Label(c1, text='', font=F['small'], bg=C['surface'], fg=C['text2'], anchor='e', justify='right',
                                wraplength=700)
        self.lib_lbl.pack(fill='x', pady=6)
        r = tk.Frame(c1, bg=C['surface'])
        r.pack(fill='x')
        Pill(r, 'تغيير المجلد', self.choose, kind='secondary', icon='▤').pack(side='right')
        Pill(r, 'إعادة الفهرسة', app.load_library, kind='ghost', icon='⟳').pack(side='right', padx=8)
        c2 = card(self, pad=18)
        c2.pack(fill='x', pady=16)
        tk.Label(c2, text='الذكاء المحلي', font=F['h3'], bg=C['surface'], fg=C['text'], anchor='e').pack(fill='x')
        self.ai_lbl = tk.Label(c2, text='', font=F['small'], bg=C['surface'], fg=C['text2'], anchor='e', justify='right',
                               wraplength=700)
        self.ai_lbl.pack(fill='x', pady=6)
        self.llm = tk.BooleanVar(value=bool(app.settings.get('use_llm', True)))
        self.model = tk.StringVar(value=app.settings.get('model', ''))
        field(c2, 'استعمال نموذج لغة محلي إن وُجد (Ollama / LM Studio)',
              lambda p: ttk.Checkbutton(p, variable=self.llm, style='Sunken.TCheckbutton', command=self.store))
        e = field(c2, 'اسم النموذج (فارغ = تلقائي)', lambda p: ttk.Entry(p, textvariable=self.model, width=24))
        e.bind('<FocusOut>', lambda ev: self.store())

    def choose(self):
        d = filedialog.askdirectory(initialdir=self.app.settings.get('library'))
        if d:
            self.app.settings['library'] = d
            save_settings(self.app.settings)
            self.app.load_library()

    def store(self):
        self.app.settings['use_llm'] = self.llm.get()
        self.app.settings['model'] = self.model.get().strip()
        save_settings(self.app.settings)

    def refresh(self):
        lib = self.app.lib
        self.lib_lbl.config(text=('المجلد: %s\n%d تصميم، %d زخرفة مستخرجة' % (lib.root, len(lib.designs), len(lib.motifs)))
                            if lib else 'لم تُفهرس بعد')
        from dst_ai.ai import motifgen
        lines = [brain.status(), 'مولّد الزخارف: %s' % ('جاهز' if motifgen.available() else
                                                        'غير مثبت — درّبه في Colab ثم ضع الملفات في models/')]
        self.ai_lbl.config(text='\n'.join(lines))


# ============================================================================
# الشريط الجانبي + النافذة
# ============================================================================
NAV = [('design', 'صمّم بالكلام', '✦'), ('garments', 'الأزياء الجزائرية', '⚜'), ('image', 'من صورة إلى تطريز', '▣'),
       ('manual', 'تصميم يدوي', '✎'), ('library', 'مكتبتي', '▤'), ('shapes', 'أشكال وكتابة', '◆')]


class Sidebar(tk.Frame):
    def __init__(self, master, app):
        super().__init__(master, bg=C['surface'], width=236, highlightthickness=1, highlightbackground=C['border'])
        self.pack_propagate(False)
        self.app, self.items = app, {}
        b = tk.Frame(self, bg=C['surface'], padx=18, pady=20)
        b.pack(fill='x')
        label(b, 'مصمم التطريز الذكي', 'h2').pack(fill='x')
        label(b, 'DST_AI · يعمل دون إنترنت', 'small', 'muted').pack(fill='x')
        lr = tk.Frame(b, bg=C['surface'])
        lr.pack(fill='x', pady=(8, 0))
        for code, short in (('ar', 'ع'), ('fr', 'FR'), ('en', 'EN')):
            Pill(lr, short, lambda c=code: app.set_language(c), kind='chip_on' if code == i18n.LANG else 'chip',
                 padx=8, pady=2, radius=6).pack(side='right', padx=2)
        for key, text, ic in NAV:
            self.items[key] = self._item(key, text, ic)
        bottom = tk.Frame(self, bg=C['surface'], padx=10, pady=14)
        bottom.pack(side='bottom', fill='x')
        self.items['settings'] = self._item('settings', 'الإعدادات', '⚙', parent=bottom)
        st = tk.Frame(bottom, bg=C['sunken'], padx=12, pady=10)
        st.pack(fill='x', pady=(0, 8), before=self.items['settings'])
        self.dots = {}
        for k in ('lib', 'brain', 'gen'):
            r = tk.Frame(st, bg=C['sunken'])
            r.pack(fill='x', pady=1)
            d = tk.Canvas(r, width=10, height=10, bg=C['sunken'], highlightthickness=0)
            d.pack(side='right', padx=(6, 0))
            lb = tk.Label(r, text='', font=F['small'], bg=C['sunken'], fg=C['text2'], anchor='e', justify='right',
                          wraplength=180)
            lb.pack(side='right', fill='x', expand=True)
            self.dots[k] = (d, lb)

    def _item(self, key, text, ic, parent=None):
        f = tk.Frame(parent or self, bg=C['surface'], padx=12, pady=9, cursor='hand2')
        f.pack(fill='x', padx=10 if parent is None else 0, pady=1)
        i = tk.Label(f, text=ic, font=F['bodym'], bg=C['surface'], fg=C['text2'], width=2)
        i.pack(side='right')
        t = tk.Label(f, text=text, font=F['body'], bg=C['surface'], fg=C['text2'], anchor='e')
        t.pack(side='right', fill='x', expand=True, padx=(0, 8))
        for w in (f, i, t):
            w.bind('<Button-1>', lambda e, k=key: self.app.show(k))
            w.bind('<Enter>', lambda e, k=key: self._hover(k, True))
            w.bind('<Leave>', lambda e, k=key: self._hover(k, False))
        f.parts = (i, t)
        f.active = False
        return f

    def _paint(self, key):
        f = self.items[key]
        bg = C['gold_soft'] if f.active else C['surface']
        f.configure(bg=bg)
        f.parts[0].configure(bg=bg, fg=C['gold'] if f.active else C['text2'])
        f.parts[1].configure(bg=bg, fg=C['text'] if f.active else C['text2'], font=F['bodym'] if f.active else F['body'])

    def _hover(self, key, on):
        f = self.items[key]
        if not f.active:
            bg = C['sunken'] if on else C['surface']
            for w in (f,) + f.parts:
                w.configure(bg=bg)

    def activate(self, key):
        for k, f in self.items.items():
            f.active = (k == key)
            self._paint(k)

    def set_status(self, key, text, ok=True):
        d, lb = self.dots[key]
        d.delete('all')
        d.create_oval(1, 1, 9, 9, fill=C['ok'] if ok else C['warn'], outline='')
        lb.configure(text=text)


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title('مصمم التطريز الذكي — DST_AI')
        self.geometry('1440x880')
        self.minsize(1200, 720)
        self.configure(bg=C['canvas'])
        self.settings = load_settings()
        self.lib = None
        self._fonts()
        self._style()
        self.side = Sidebar(self, self)
        self.side.pack(side='right', fill='y')
        body = tk.Frame(self, bg=C['canvas'])
        body.pack(side='right', fill='both', expand=True)
        self.statusbar = tk.Label(body, text='', font=F['small'], bg=C['sunken'], fg=C['text2'], anchor='e', padx=14, pady=3)
        self.statusbar.pack(side='bottom', fill='x')
        self.stack = tk.Frame(body, bg=C['canvas'])
        self.stack.pack(fill='both', expand=True)
        self.screens = {'design': DesignScreen(self.stack, self), 'garments': GarmentsScreen(self.stack, self),
                        'image': ImageScreen(self.stack, self), 'library': LibraryScreen(self.stack, self),
                        'settings': SettingsScreen(self.stack, self)}
        from dst_ai.ui import manual_ui
        self.screens['manual'] = manual_ui.screen_class(globals())(self.stack, self)
        self.current = None
        self.show('design')
        self.side.set_status('lib', 'المكتبة: أفهرس...', False)
        self.side.set_status('brain', 'عقل الفهم: ...', True)
        from dst_ai.ai import motifgen
        self.side.set_status('gen', 'مولّد الزخارف: %s' % ('جاهز' if motifgen.available() else 'غير مدرَّب بعد'),
                             motifgen.available())
        threading.Thread(target=self._brain_status, daemon=True).start()
        self.bind('<Control-Return>', lambda e: self.screens['design'].design() if self.current == 'design' else None)
        self.after(100, self.load_library)

    def _fonts(self):
        fam = set(tkfont.families(self))
        base = next((f for f in ('Noto Sans Arabic', 'Segoe UI', 'Tahoma') if f in fam), 'TkDefaultFont')
        F.update(title=(base, 19, 'bold'), h2=(base, 14, 'bold'), h3=(base, 11, 'bold'), body=(base, 10),
                 bodym=(base, 10, 'bold'), small=(base, 9), btn=(base, 10, 'bold'), num=(base, 14, 'bold'),
                 score=(base, 24, 'bold'))

    def _style(self):
        st = ttk.Style(self)
        try:
            st.theme_use('clam')
        except tk.TclError:
            pass
        st.configure('.', font=F['body'], background=C['canvas'])
        st.configure('TCombobox', fieldbackground=C['surface'], background=C['surface'], bordercolor=C['border2'],
                     arrowcolor=C['burg'], padding=4)
        st.configure('TEntry', fieldbackground=C['surface'], bordercolor=C['border2'], padding=4)
        st.configure('Sunken.TCheckbutton', background=C['sunken'])
        st.configure('Canvas.TCheckbutton', background=C['canvas'], font=F['body'])
        st.map('Canvas.TCheckbutton', background=[('active', C['canvas'])])
        st.map('Sunken.TCheckbutton', background=[('active', C['sunken'])])
        st.configure('Treeview', background=C['surface'], fieldbackground=C['surface'], rowheight=28, font=F['small'],
                     bordercolor=C['border'])
        st.configure('Treeview.Heading', background=C['sunken'], foreground=C['text2'], font=F['small'], relief='flat')
        st.map('Treeview', background=[('selected', C['gold_soft'])], foreground=[('selected', C['text'])])
        st.configure('Thin.Vertical.TScrollbar', gripcount=0, background=C['border'], troughcolor=C['canvas'],
                     bordercolor=C['canvas'], arrowsize=0, width=8)
        self.option_add('*TCombobox*Listbox.font', F['body'])
        self.option_add('*TCombobox*Listbox.justify', 'right')

    def set_language(self, code):
        """حفظ اللغة ثم إعادة تشغيل البرنامج بها (النصوص تُبنى عند الإنشاء)."""
        if code == i18n.LANG:
            return
        self.settings['lang'] = code
        save_settings(self.settings)
        msg = {'ar': 'تُطبَّق اللغة بعد إعادة تشغيل البرنامج. أعيد تشغيله الآن؟',
               'fr': 'La langue s’applique au redémarrage. Redémarrer maintenant ?',
               'en': 'The language applies after a restart. Restart now?'}[code]
        if messagebox.askyesno(i18n.LANGS[code], msg, parent=self):
            exe = sys.executable
            if os.path.basename(exe).lower() == 'python.exe' and os.path.exists(exe[:-10] + 'pythonw.exe'):
                exe = exe[:-10] + 'pythonw.exe'
            subprocess.Popen([exe, os.path.join(HERE, 'app.py')], cwd=HERE)
            self.destroy()

    def _brain_status(self):
        s = brain.status()
        self.after(0, self.side.set_status, 'brain', s.replace('النموذج المحلي:', 'عقل الفهم:'), True)

    def show(self, key):
        shapes = key == 'shapes'
        target = 'design' if shapes else key
        if key in ('design', 'shapes'):
            self.screens['design'].mode(shapes)
        if self.current != target:
            if self.current:
                self.screens[self.current].pack_forget()
            self.screens[target].pack(fill='both', expand=True)
            self.current = target
        if target == 'settings':
            self.screens['settings'].refresh()
        self.side.activate(key)

    def set_status(self, text):
        self.statusbar.config(text=text)

    def load_library(self):
        root = self.settings.get('library') or os.path.dirname(HERE)
        self.side.set_status('lib', 'المكتبة: أفهرس...', False)

        def prog(i, n, f):
            self.after(0, self.set_status, '⏳ أفهرس مكتبتك: %d / %d  %s' % (i, n, f))

        def work():
            try:
                lib = L.Library(root).build(prog)
                self.after(0, done, lib, None)
            except Exception as ex:
                self.after(0, done, None, ex)

        def done(lib, err):
            if err:
                self.set_status('تعذرت الفهرسة: %s' % err)
                self.side.set_status('lib', 'المكتبة: خطأ', False)
                return
            self.lib = lib
            self.set_status('✔ المكتبة جاهزة: %d تصميم، %d زخرفة' % (len(lib.designs), len(lib.motifs)))
            self.side.set_status('lib', 'المكتبة: %d تصميم' % len(lib.designs), True)
            self.screens['library'].refresh()
            self.screens['garments'].library_ready(lib)
            if self.current == 'settings':
                self.screens['settings'].refresh()
        threading.Thread(target=work, daemon=True).start()


def main():
    i18n.install(load_settings().get('lang', 'ar'))   # اللغة قبل بناء أي نافذة
    App().mainloop()


if __name__ == '__main__':
    main()
