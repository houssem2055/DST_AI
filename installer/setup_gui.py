# -*- coding: utf-8 -*-
"""واجهة التثبيت بضغطة زر واحدة لبرنامج DST_AI."""
import os
import subprocess
import sys
import threading
import tkinter as tk
from tkinter import ttk

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import install_core as CORE


class InstallerApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title('مثبّت DST_AI v2.0 — التثبيت بضغطة زر')
        try:
            _ico = os.path.join(ROOT, 'assets', 'logo.ico')
            if os.path.exists(_ico):
                self.iconbitmap(_ico)
        except Exception:
            pass
        self.geometry('640x480')
        self.resizable(False, False)
        self.configure(bg='#2B1520')

        hdr = tk.Frame(self, bg='#3D1E2E', padx=20, pady=16)
        hdr.pack(fill='x')
        tk.Label(hdr, text='🧵 مثبّت برنامج DST_AI الشامل', font=('Segoe UI', 16, 'bold'),
                 fg='#E8C96D', bg='#3D1E2E', anchor='e').pack(fill='x')
        tk.Label(hdr, text='يثبّت المكتبات، الذكاء الاصطناعي، فحص الجاهزية، واختصار سطح المكتب بضغطة واحدة',
                 font=('Segoe UI', 10), fg='#F3E7EE', bg='#3D1E2E', anchor='e').pack(fill='x', pady=(4, 0))

        body = tk.Frame(self, bg='#2B1520', padx=20, pady=16)
        body.pack(fill='both', expand=True)

        self.status_lbl = tk.Label(body, text='جاهز للتثبيت — اضغط الزر بالأسفل للبدء',
                                   font=('Segoe UI', 10, 'bold'), fg='#FFFFFF', bg='#2B1520', anchor='e')
        self.status_lbl.pack(fill='x', pady=(0, 8))

        self.pb = ttk.Progressbar(body, mode='determinate', maximum=100)
        self.pb.pack(fill='x', pady=(0, 12))

        self.log_box = tk.Text(body, height=13, bg='#1A0C13', fg='#E9DCE3', font=('Consolas', 9),
                               relief='flat', padx=10, pady=8, state='disabled')
        self.log_box.pack(fill='both', expand=True, pady=(0, 14))

        btns = tk.Frame(body, bg='#2B1520')
        btns.pack(fill='x')
        self.install_btn = tk.Button(
            btns, text='⚡ تثبيت DST_AI بالكامل الآن', font=('Segoe UI', 12, 'bold'),
            bg='#C9A227', fg='#1E0D15', activebackground='#E8C96D', relief='flat',
            padx=20, pady=10, cursor='hand2', command=self.start_install,
        )
        self.install_btn.pack(side='right')

        self.launch_btn = tk.Button(
            btns, text='▶ تشغيل DST_AI الآن', font=('Segoe UI', 11, 'bold'),
            bg='#15803D', fg='#FFFFFF', relief='flat', padx=16, pady=10,
            cursor='hand2', state='disabled', command=self.launch_app,
        )
        self.launch_btn.pack(side='left')

    def append_log(self, msg):
        def _do():
            self.log_box.config(state='normal')
            self.log_box.insert('end', msg + '\n')
            self.log_box.see('end')
            self.log_box.config(state='disabled')
        self.after(0, _do)

    def set_progress(self, pct, msg):
        def _do():
            self.pb['value'] = pct
            self.status_lbl.config(text=msg)
        self.after(0, _do)

    def start_install(self):
        self.install_btn.config(state='disabled', text='⏳ جاري التثبيت...')
        threading.Thread(target=self._worker, daemon=True).start()

    def _worker(self):
        res = CORE.install_all(progress=self.set_progress, log=self.append_log)
        def _done():
            if res.get('ok'):
                self.install_btn.config(text='✔ تم التثبيت', bg='#15803D', fg='#FFFFFF')
                self.launch_btn.config(state='normal')
            else:
                self.install_btn.config(state='normal', text='↻ إعادة المحاولة')
        self.after(0, _done)

    def launch_app(self):
        pyw = os.path.join(os.path.dirname(sys.executable), 'pythonw.exe')
        exe = pyw if os.path.exists(pyw) else sys.executable
        subprocess.Popen([exe, os.path.join(ROOT, 'app.py')], cwd=ROOT)
        self.destroy()


if __name__ == '__main__':
    InstallerApp().mainloop()
