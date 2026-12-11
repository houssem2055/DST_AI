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
OUTPUT = os.path.join(os.path.dirname(ROOT), 'تصاميم_جديدة')   # مجلد التصاميم الجديدة بجانب المكتبة
