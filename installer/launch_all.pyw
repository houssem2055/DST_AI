# -*- coding: utf-8 -*-
"""مشغّل DST_AI الشامل من سطح المكتب: يشغّل خادم LM Studio في الخلفية ثم يفتح الاستوديو مباشرة."""
import os
import shutil
import subprocess
import sys
import threading

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)
os.chdir(ROOT)


def _start_ai_server_bg():
    try:
        from dst_ai.ai import brain
        if brain.planner_backend(timeout=0.8):
            return
        lms = shutil.which('lms') or os.path.join(os.path.expanduser('~'), '.lmstudio', 'bin', 'lms.EXE')
        if not os.path.exists(lms):
            return
        flags = getattr(subprocess, 'CREATE_NO_WINDOW', 0)
        subprocess.run([lms, 'server', 'start'], capture_output=True, timeout=25, creationflags=flags)
        subprocess.run([lms, 'load', 'local/dst-ai-planner@q4_k_m', '-y'], capture_output=True, timeout=60, creationflags=flags)
    except Exception:
        pass


def main(smoke=False):
    if smoke:
        from dst_ai.ui import app as ui_app
        return hasattr(ui_app, 'main')
    threading.Thread(target=_start_ai_server_bg, daemon=True).start()
    from dst_ai.ui.app import main as ui_main
    ui_main()


if __name__ == '__main__':
    main()
