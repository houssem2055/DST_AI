# -*- coding: utf-8 -*-
"""
مصمم التطريز الذكي — اكتب وصفاً بسيطاً فيصمم لك ملف DST.
يعمل على حاسوبك بالكامل وبدون إنترنت.
التشغيل:  python app.py
"""
import os
import sys
import threading
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import designer as dz
import embroidery_engine as eng

try:
    import pyembroidery  # noqa
    HAS_PE = True
except Exception:
    HAS_PE = False

EXAMPLES = [
    'قلب أحمر داخل دائرة زرقاء',
    'نجمة ذهبية 6 رؤوس مقاس 7 سم',
    'ثلاث قلوب وردية بجانب بعض',
    'دائرة سوداء فارغة بداخلها كلمة "محمد" باللون الأحمر',
    'هلال أخضر ونجمة صفراء 10 سم',
    'وردة حمراء وتحتها كلمة "Sara" باللون الأخضر',
    'red heart with text "LOVE" below',
]
FONTS = ['Arial', 'Tahoma', 'Segoe UI', 'Times New Roman', 'Sakkal Majalla', 'Traditional Arabic',
         'Arabic Typesetting', 'Simplified Arabic', 'Calibri', 'Impact']
BG = '#f6f3ee'
FABRIC = '#e8e2d6'
ACCENT = '#0f766e'
UI_FONT = ('Segoe UI', 11)


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title('مصمم التطريز الذكي — DST')
        self.geometry('1180x760')
        self.minsize(980, 640)
        self.configure(bg=BG)
        self.pattern = None
        self.name = 'design'
        self._anim = None

        st = ttk.Style(self)
        try:
            st.theme_use('clam')
        except tk.TclError:
            pass
        st.configure('.', font=UI_FONT, background=BG)
        st.configure('TLabel', background=BG)
        st.configure('TCheckbutton', background=BG)
        st.configure('Accent.TButton', font=('Segoe UI', 12, 'bold'), foreground='white', background=ACCENT, padding=8)
        st.map('Accent.TButton', background=[('active', '#115e59')])
        st.configure('TButton', padding=6)

        # ---------- اللوحة اليمنى (التحكم) ----------
        right = tk.Frame(self, bg=BG, padx=14, pady=12)
        right.pack(side='right', fill='y')
        tk.Label(right, text='✂  مصمم التطريز الذكي', font=('Segoe UI', 17, 'bold'), bg=BG, fg=ACCENT).pack(anchor='e')
        tk.Label(right, text='اكتب ما تريد تطريزه بكلمات بسيطة:', bg=BG, font=UI_FONT).pack(anchor='e', pady=(10, 4))
        self.txt = tk.Text(right, height=4, width=44, font=('Segoe UI', 13), wrap='word', relief='solid', bd=1)
        self.txt.pack(fill='x')
        self.txt.tag_configure('rtl', justify='right')
        self.txt.insert('1.0', EXAMPLES[0], 'rtl')
        self.txt.bind('<KeyRelease>', lambda e: self.txt.tag_add('rtl', '1.0', 'end'))
        self.txt.bind('<Control-Return>', lambda e: (self.design(), 'break')[1])

        ttk.Button(right, text='✨  صمّم  (Ctrl+Enter)', style='Accent.TButton', command=self.design).pack(fill='x', pady=8)

        tk.Label(right, text='أمثلة (اضغط لتجربتها):', bg=BG, fg='#555').pack(anchor='e')
        exf = tk.Frame(right, bg=BG)
        exf.pack(fill='x')
        for ex in EXAMPLES:
            lb = tk.Label(exf, text=ex, bg=BG, fg='#1d4ed8', cursor='hand2', anchor='e', font=('Segoe UI', 10))
            lb.pack(fill='x')
            lb.bind('<Button-1>', lambda e, s=ex: self._use_example(s))

        # الإعدادات
        box = ttk.LabelFrame(right, text=' الإعدادات ', padding=8)
        box.pack(fill='x', pady=10)
        self.size_var = tk.StringVar(value='')
        self.dens_var = tk.StringVar(value='عادية')
        self.font_var = tk.StringVar(value='Arial')
        self.ai_var = tk.BooleanVar(value=False)
        self.model_var = tk.StringVar(value='qwen2.5:3b')
        self._row(box, 'المقاس (سم) — فارغ = من الوصف:', ttk.Entry(box, textvariable=self.size_var, width=8, justify='center'))
        self._row(box, 'كثافة الغرز:', ttk.Combobox(box, textvariable=self.dens_var, values=['خفيفة', 'عادية', 'كثيفة'],
                                                 width=8, state='readonly', justify='center'))
        self._row(box, 'خط الكتابة:', ttk.Combobox(box, textvariable=self.font_var, values=FONTS, width=16, justify='center'))
        r = tk.Frame(box, bg=BG)
        r.pack(fill='x', pady=2)
        ttk.Entry(r, textvariable=self.model_var, width=14).pack(side='left')
        ttk.Checkbutton(r, text='استعمل نموذج ذكاء محلي (Ollama)', variable=self.ai_var).pack(side='right')

        # الحفظ
        sv = ttk.LabelFrame(right, text=' حفظ / استيراد ', padding=8)
        sv.pack(fill='x')
        ttk.Button(sv, text='💾  حفظ ملف DST', command=self.save_dst).pack(fill='x', pady=2)
        b = ttk.Button(sv, text='حفظ بصيغة أخرى (PES / JEF / EXP / VP3)', command=self.save_other)
        b.pack(fill='x', pady=2)
        if not HAS_PE:
            b.state(['disabled'])
        ttk.Button(sv, text='🖼  حفظ صورة المعاينة PNG', command=self.save_png).pack(fill='x', pady=2)
        ttk.Button(sv, text='📂  تحويل صورة (PNG/GIF) إلى تطريز', command=self.import_image).pack(fill='x', pady=2)

        # ---------- اللوحة اليسرى (المعاينة) ----------
        left = tk.Frame(self, bg=BG, padx=12, pady=12)
        left.pack(side='left', fill='both', expand=True)
        top = tk.Frame(left, bg=BG)
        top.pack(fill='x')
        ttk.Button(top, text='▶  محاكاة التطريز', command=self.simulate).pack(side='left')
        self.info = tk.Label(top, text='', bg=BG, fg='#333', font=('Segoe UI', 10, 'bold'))
        self.info.pack(side='right')
        self.cv = tk.Canvas(left, bg=FABRIC, highlightthickness=1, highlightbackground='#ccc')
        self.cv.pack(fill='both', expand=True, pady=8)
        self.cv.bind('<Configure>', lambda e: self.draw())
        self.msg = tk.Label(left, text='', bg=BG, fg='#0f172a', justify='right', anchor='e', font=('Segoe UI', 11))
        self.msg.pack(fill='x')

        self.after(200, self.design)

    def _row(self, parent, label, widget):
        r = tk.Frame(parent, bg=BG)
        r.pack(fill='x', pady=2)
        tk.Label(r, text=label, bg=BG).pack(side='right')
        widget.pack(side='left')

    def _use_example(self, s):
        self.txt.delete('1.0', 'end')
        self.txt.insert('1.0', s, 'rtl')
        self.design()

    def _density(self):
        return {'خفيفة': 'light', 'عادية': 'normal', 'كثيفة': 'dense'}[self.dens_var.get()]

    # ------------------------------------------------------------------
    def design(self):
        text = self.txt.get('1.0', 'end').strip()
        if not text:
            return
        self.msg.config(text='⏳ أفكر في التصميم...')
        self.update_idletasks()
        use_ai = self.ai_var.get()
        model = self.model_var.get().strip()
        font = self.font_var.get().strip() or 'Arial'
        dens = self._density()
        size = self.size_var.get().strip().replace(',', '.')

        def work():
            how = 'الفهم المدمج'
            spec = None
            note = ''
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
                return None, note + 'لم أفهم ما الشكل المطلوب 🤔 جرّب مثلاً: «قلب أحمر داخل دائرة زرقاء» أو «كلمة "أحمد" باللون الذهبي».', None
            pat, warns = dz.build_pattern(spec, font=font, density=dens)
            words = [e.get('text') or e.get('shape') for e in spec['elements']]
            name = '_'.join(w for w in words if w)[:30] or 'design'
            summary = note + 'فهمت (%s):\n%s' % (how, dz.describe(spec))
            if warns:
                summary += '\n' + '\n'.join(warns)
            return pat, summary, name

        def done(res):
            pat, summary, name = res
            if pat is not None:
                self.pattern, self.name = pat, name
                self.draw()
            self.msg.config(text=summary)

        def run():
            try:
                res = work()
            except Exception as ex:
                res = (None, 'حدث خطأ: %s' % ex, None)
            self.after(0, done, res)
        threading.Thread(target=run, daemon=True).start()

    # ------------------------------------------------------------------
    def _transform(self):
        x0, y0, x1, y1 = self.pattern.bounds()
        W, H = max(self.cv.winfo_width(), 50), max(self.cv.winfo_height(), 50)
        s = min((W - 40) / max(x1 - x0, 1), (H - 40) / max(y1 - y0, 1))
        ox = W / 2 - (x0 + x1) / 2 * s
        oy = H / 2 + (y0 + y1) / 2 * s
        return lambda x, y: (ox + x * s, oy - y * s), s

    def draw(self, upto=None):
        self.cv.delete('all')
        if not self.pattern:
            return
        tf, s = self._transform()
        width = max(1, min(3, s * 0.35))
        count = 0
        for color, runs in self.pattern.blocks():
            for run in runs:
                pts = []
                for x, y in run:
                    pts.extend(tf(x, y))
                    count += 1
                    if upto is not None and count >= upto:
                        break
                if len(pts) >= 4:
                    self.cv.create_line(*pts, fill=color, width=width, capstyle='round', joinstyle='round')
                if upto is not None and count >= upto:
                    break
            if upto is not None and count >= upto:
                break
        # المسطرة
        x0, y0, x1, y1 = self.pattern.bounds()
        n = self.pattern.stitch_count()
        mins = n / 650.0
        self.info.config(text='المقاس: %.1f × %.1f سم   |   الغرز: %d   |   الألوان: %d   |   الوقت ≈ %d دقيقة' %
                         ((x1 - x0) / 10, (y1 - y0) / 10, n, len(self.pattern.colors), max(1, round(mins))))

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

    # ------------------------------------------------------------------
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
        # ملف الألوان (DST لا يحفظ الألوان)
        names = {v[0]: v[1] for v in dz.COLORS.values()}
        with open(os.path.splitext(p)[0] + '_الألوان.txt', 'w', encoding='utf-8') as f:
            f.write('ترتيب ألوان الخيوط لهذا التصميم:\n')
            for i, c in enumerate(self.pattern.colors, 1):
                f.write('%d) %s  %s\n' % (i, names.get(c, ''), c))
        messagebox.showinfo('تم الحفظ', 'تم حفظ الملف:\n%s\n\nوحفظت معه ملف ترتيب ألوان الخيوط.' % p)

    def save_other(self):
        p = self._ask('.pes', [('Brother PES', '*.pes'), ('Janome JEF', '*.jef'), ('Melco EXP', '*.exp'),
                               ('Husqvarna VP3', '*.vp3'), ('Pfaff PEC', '*.pec')])
        if not p:
            return
        try:
            eng.write_other_format(self.pattern, p)
            messagebox.showinfo('تم الحفظ', 'تم حفظ الملف:\n' + p)
        except Exception as ex:
            messagebox.showerror('خطأ', str(ex))

    def save_png(self):
        p = self._ask('.png', [('PNG', '*.png')])
        if p:
            eng.render_png(self.pattern, p, px_per_mm=8)
            messagebox.showinfo('تم الحفظ', 'تم حفظ صورة المعاينة:\n' + p)

    def import_image(self):
        p = filedialog.askopenfilename(filetypes=[('صور', '*.png *.gif *.ppm'), ('الكل', '*.*')])
        if not p:
            return
        try:
            img = tk.PhotoImage(file=p)
        except tk.TclError:
            messagebox.showerror('خطأ', 'لم أستطع فتح الصورة. استعمل PNG أو GIF.')
            return
        w, h = img.width(), img.height()
        k = max(1, int(max(w, h) / 450))
        if k > 1:
            img = img.subsample(k)
        rows = self.tk.splitlist(self.tk.call(img, 'data', '-background', 'white'))
        arr = np.array([[int(c[1:], 16) for c in r.split()] for r in rows], dtype=np.int64)
        rgb = np.stack([(arr >> 16) & 255, (arr >> 8) & 255, arr & 255], axis=2).astype(np.uint8)

        dlg = tk.Toplevel(self, bg=BG, padx=16, pady=12)
        dlg.title('تحويل صورة')
        dlg.transient(self)
        wv = tk.StringVar(value=self.size_var.get() or '8')
        cv = tk.StringVar(value='3')
        self._row(dlg, 'العرض (سم):', ttk.Entry(dlg, textvariable=wv, width=8, justify='center'))
        self._row(dlg, 'عدد ألوان الخيوط:', ttk.Spinbox(dlg, from_=1, to=8, textvariable=cv, width=6, justify='center'))
        tk.Label(dlg, text='أفضل نتيجة: شعار بسيط بألوان واضحة على خلفية بيضاء.', bg=BG, fg='#555').pack(anchor='e', pady=6)

        def go():
            try:
                width = float(wv.get().replace(',', '.')) * 10
                nc = int(cv.get())
            except ValueError:
                return
            dlg.destroy()
            self.msg.config(text='⏳ أحوّل الصورة إلى غرز...')
            self.update_idletasks()
            try:
                self.pattern = dz.image_pattern(rgb, width, nc, self._density())
                self.name = os.path.splitext(os.path.basename(p))[0]
                self.draw()
                self.msg.config(text='تم تحويل الصورة «%s» إلى تطريز بـ %d لون.' % (os.path.basename(p), len(self.pattern.colors)))
            except Exception as ex:
                self.msg.config(text='تعذر التحويل: %s' % ex)
        ttk.Button(dlg, text='حوّل', style='Accent.TButton', command=go).pack(fill='x')


if __name__ == '__main__':
    App().mainloop()
