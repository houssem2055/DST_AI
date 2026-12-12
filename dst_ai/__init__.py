# -*- coding: utf-8 -*-
"""
DST_AI — مصمم تطريز ذكي يعمل دون إنترنت.

    dst_ai/engine   محرك الغرز (DST/PES/EMB…)، قواعد الماكينة، الدقة، الحَكَم
    dst_ai/design   تركيب القطع، الأشكال، الأزياء، التصميم اليدوي، الصور
    dst_ai/ai       فهم الطلب ومولّد الزخارف
    dst_ai/data     مكتبة تصاميم المستخدم
    dst_ai/ui       الواجهة واللغات
    dst_ai/cli      سطر الأوامر وخادم MCP

المسارات المشتركة هنا حتى لا يحسبها كل ملف من مكانه.
"""
import os

PKG_DIR = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(PKG_DIR)                       # مجلد البرنامج DST_AI
CACHE = os.path.join(ROOT, 'cache')
MODELS = os.path.join(ROOT, 'models')
DATA = os.path.join(ROOT, 'data')
TRAINING = os.path.join(ROOT, 'training')


def library_root():
    """مجلد مكتبة التصاميم: من cache/settings.json (الإعداد «library»)، وإلا المجلد الأب للبرنامج.
    البرنامج قد يكون في مكان والمكتبة في مكان آخر (مثلاً Desktop\\DST-AI والمكتبة Desktop\\2026)."""
    try:
        import json
        with open(os.path.join(CACHE, 'settings.json'), encoding='utf-8') as f:
            lib = json.load(f).get('library')
        if lib and os.path.isdir(lib):
            return lib
    except Exception:
        pass
    return os.path.dirname(ROOT)


OUTPUT = os.path.join(library_root(), 'تصاميم_جديدة')   # مجلد التصاميم الجديدة بجانب المكتبة
