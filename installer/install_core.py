# -*- coding: utf-8 -*-
"""محرّك التثبيت الشامل لبرنامج DST_AI: يثبّت الاعتماديات، الحزمة، النماذج، واختصار سطح المكتب."""
import json
import os
import shutil
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _run(cmd, cwd=ROOT, timeout=600):
    return subprocess.run(
        cmd, cwd=cwd, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=timeout
    )


def create_shortcuts(log=print):
    """إنشاء اختصار DST_AI على سطح المكتب وفي قائمة ابدأ بدون نافذة سوداء."""
    pyw = shutil.which('pythonw') or sys.executable
    if os.path.basename(pyw).lower() == 'python.exe':
        cand = os.path.join(os.path.dirname(pyw), 'pythonw.exe')
        if os.path.exists(cand):
            pyw = cand
    desktop = os.path.join(os.path.expanduser('~'), 'Desktop')
    start_menu = os.path.join(os.environ.get('APPDATA', ''), 'Microsoft', 'Windows', 'Start Menu', 'Programs')
    targets = [os.path.join(desktop, 'DST_AI.lnk')]
    if os.path.isdir(start_menu):
        targets.append(os.path.join(start_menu, 'DST_AI.lnk'))

    ico = os.path.join(ROOT, 'assets', 'logo.ico')
    ps_lines = ['$ws = New-Object -ComObject WScript.Shell']
    for lnk in targets:
        ps_lines.append(f'$s = $ws.CreateShortcut("{lnk}")')
        ps_lines.append(f'$s.TargetPath = "{pyw}"')
        ps_lines.append(' $s.Arguments = "installer\\launch_all.pyw"')
        ps_lines.append(f'$s.WorkingDirectory = "{ROOT}"')
        ps_lines.append('$s.Description = "DST_AI - مصمّم التطريز الجزائري الذكي (تشغيل كامل مع الذكاء)"')
        if os.path.exists(ico):
            ps_lines.append(f'$s.IconLocation = "{ico},0"')
        ps_lines.append('$s.Save()')
    r = _run(['powershell', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-Command', '; '.join(ps_lines)], timeout=30)
    ok = (r.returncode == 0) and os.path.exists(targets[0])
    if ok:
        log('✔ تم إنشاء اختصار DST_AI على سطح المكتب وقائمة ابدأ')
    else:
        log('⚠ تعذر إنشاء الاختصار: ' + (r.stderr or r.stdout)[:160])
    return ok


def import_local_llm(log=print):
    """استيراد نموذج dst-ai-planner.Q4_K_M.gguf تلقائياً إلى LM Studio أو Ollama إن وُجدا."""
    gguf = os.path.join(ROOT, 'models', 'dst-ai-planner.Q4_K_M.gguf')
    if not os.path.exists(gguf):
        log('ℹ ملف GGUF غير موجود في models/ (سيعمل النظام بالفهم المدمج 95%+).')
        return False
    lms = shutil.which('lms') or os.path.join(os.path.expanduser('~'), '.lmstudio', 'bin', 'lms.EXE')
    if os.path.exists(lms):
        r = _run([lms, 'import', '-y', '-c', '--user-repo', 'local/dst-ai-planner', gguf], timeout=180)
        if r.returncode == 0:
            log('✔ تم ربط نموذج dst-ai-planner داخل LM Studio بنجاح')
            return True
    ollama = shutil.which('ollama')
    mf = os.path.join(ROOT, 'training', 'Modelfile')
    if ollama and os.path.exists(mf):
        r = _run([ollama, 'create', 'dst-ai-planner', '-f', mf], timeout=180)
        if r.returncode == 0:
            log('✔ تم ربط نموذج dst-ai-planner داخل Ollama بنجاح')
            return True
    log('ℹ LM Studio / Ollama غير مفعّل — النموذج محفوظ في models/ والنظام جاهز بالوضع المدمج.')
    return False


def install_all(progress=None, log=None, skip_pip=False):
    """ينفّذ خطوات التثبيت الكاملة ويعيد {'ok': bool, 'doctor': dict}."""
    log = log or print
    prog = progress or (lambda pct, msg: None)

    prog(10, '1/6 — فحص إصدار Python والمجلدات...')
    os.makedirs(os.path.join(ROOT, 'cache'), exist_ok=True)
    os.makedirs(os.path.join(ROOT, 'models'), exist_ok=True)
    log('✔ Python %s في %s' % (sys.version.split()[0], ROOT))

    if not skip_pip:
        prog(25, '2/6 — تثبيت المكتبات الأساسية (numpy, Pillow, shapely, pyembroidery, scipy, onnxruntime)...')
        req = os.path.join(ROOT, 'requirements.txt')
        r1 = _run([sys.executable, '-m', 'pip', 'install', '--upgrade', '-r', req], timeout=600)
        if r1.returncode != 0:
            log('✘ فشل تثبيت المكتبات:\n' + (r1.stderr or r1.stdout)[-400:])
            return {'ok': False, 'step': 'requirements'}
        log('✔ تم تثبيت جميع مكتبات requirements.txt')

        prog(45, '3/6 — تسجيل حزمة dst-ai وأوامر dst-ai-cli / dst-ai-mcp...')
        r2 = _run([sys.executable, '-m', 'pip', 'install', '-e', '.', '--no-deps', '--no-build-isolation'], timeout=180)
        if r2.returncode == 0:
            log('✔ تم تثبيت حزمة dst-ai (editable)')
        else:
            log('⚠ تعذر pip install -e . (سيعمل التطبيق عبر app.py مباشرةً)')
    else:
        prog(45, '2-3/6 — التحقق من المكتبات المثبتة...')

    prog(60, '4/6 — تجهيز مرجع الزخارف والتحقق من النماذج...')
    ref_p = os.path.join(ROOT, 'cache', 'motif_ref.npz')
    if not os.path.exists(ref_p):
        _run([sys.executable, os.path.join(ROOT, 'dst_ai', 'ai', 'motif_judge.py'), 'selftest'], timeout=120)
    import_local_llm(log)

    prog(80, '5/6 — إنشاء اختصارات سطح المكتب وقائمة ابدأ...')
    create_shortcuts(log)

    prog(92, '6/6 — فحص الجاهزية النهائي (dst_cli.py doctor)...')
    r_doc = _run([sys.executable, '-u', os.path.join(ROOT, 'dst_cli.py'), 'doctor'], timeout=60)
    doc = {}
    try:
        doc = json.loads(r_doc.stdout)
    except Exception:
        pass
    ok = r_doc.returncode == 0 and bool(doc.get('ok'))
    prog(100, '✔ اكتمل التثبيت بنجاح!' if ok else '⚠ اكتمل مع ملاحظات')
    log('✔ فحص الجاهزية: ok=%s (v=%s)' % (doc.get('ok'), doc.get('version')))
    return {'ok': ok, 'doctor': doc}


if __name__ == '__main__':
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument('--silent', action='store_true')
    ap.add_argument('--skip-pip', action='store_true')
    args = ap.parse_args()
    res = install_all(progress=lambda p, m: print(f'[{p}%] {m}', flush=True), skip_pip=args.skip_pip)
    sys.exit(0 if res['ok'] else 1)
