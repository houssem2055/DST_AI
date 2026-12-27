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

__version__ = '2.0.0'

PKG_DIR = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(PKG_DIR)                       # مجلد البرنامج DST_AI
CACHE = os.path.join(ROOT, 'cache')
MODELS = os.path.join(ROOT, 'models')
DATA = os.path.join(ROOT, 'data')
TRAINING = os.path.join(ROOT, 'training')


def library_root():
    """مجلد مكتبة التصاميم: من DST_AI_LIBRARY أو cache/settings.json («library»)، وإلا المجلد الأب."""
    env_lib = os.environ.get('DST_AI_LIBRARY')
    if env_lib and os.path.isdir(env_lib):
        return os.path.abspath(env_lib)
    try:
        import json
        with open(os.path.join(CACHE, 'settings.json'), encoding='utf-8') as f:
            lib = json.load(f).get('library')
        if lib and os.path.isdir(lib):
            return lib
    except Exception:
        pass
    return os.path.dirname(ROOT)


def output_dir():
    """مجلد التصاميم الجديدة يتحدث تلقائياً عند تغيير مجلد المكتبة في الإعدادات أو البيئة."""
    global OUTPUT
    OUTPUT = os.path.join(library_root(), 'تصاميم_جديدة')
    return OUTPUT


OUTPUT = output_dir()                                 # للتوافق الخلفي مع الاستيراد المباشر
