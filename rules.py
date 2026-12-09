# -*- coding: utf-8 -*-
"""
قواعد التصميم الآمن للماكينة — مأخوذة من مصادر رسمية (Wilcom / Hatch، Brother، Madeira، Amann).
التفاصيل والمراجع في docs/DESIGN_RULES.md

- check(pattern)   : يفحص التصميم ويعيد قائمة ملاحظات (خطأ / تحذير / معلومة).
- autofix(pattern) : يصلح تلقائياً ما يمكن إصلاحه بأمان (الغرز القصيرة جداً، الغرز الطويلة).
- FABRICS          : إعدادات حسب نوع القماش (الكثافة، البطانة، تعويض الشد).
"""
import math

import numpy as np

# ----------------------------------------------------------------------------
# الحدود (بالمليمتر) — انظر docs/DESIGN_RULES.md لكل رقم ومصدره
# ----------------------------------------------------------------------------
MIN_STITCH = 0.3          # Brother: الماكينة تحذف الغرز ≤ 0.3 مم افتراضياً لأنها تكسر الخيط/الإبرة
MAX_STITCH = 12.1         # حد صيغة DST لكل سجل
SATIN_SPLIT = 7.0         # Wilcom: Auto Split حوالي 7 مم يحافظ على شكل الساتان ويقلل التعلق
SATIN_MAX_W = 10.0        # Wilcom: أقصى عرض موصى به للساتان ≈ 10 مم (12 أحياناً، 15 خطر)
LETTER_SATIN_MAX_W = 7.0  # Wilcom: ساتان الحروف أفضل تحت 7 مم
NO_TRIM_BELOW = 2.0       # Wilcom: أقل من 2 مم بين عنصرين لا داعي للقص
TRIM_JUMPS = 3            # Brother PR: 3 قفزات متتالية = قص (القيمة الافتراضية للمصنع)
MIN_TEXT_40WT = 6.0       # Madeira: أصغر حروف كتلية بخيط #40 ≈ 6–7 مم
MIN_TEXT_60WT = 3.0       # Madeira / Amann: بخيط #60 ≈ 3 مم (إبرة 65/9)
MAX_PENETRATIONS = 12     # تقدير: أكثر من 12 غرزة في 1 مم² = تراكم طبقات (Brother: 3 طبقات أو أكثر تكسر الخيط)
METALLIC_MIN_STITCH = 2.0  # Wilcom: المعدني الناعم ≥ 2 مم، المجدول ≥ 3 مم
METALLIC_SPM = (650, 750)  # Madeira: سرعة الماكينة مع الخيط المعدني

# ----------------------------------------------------------------------------
# أنواع القماش (مثل فكرة Auto Fabric في Wilcom) — قيم بداية، جرّب دائماً على قطعة
# spacing: تباعد صفوف التعبئة (مم)، stitch: طول غرزة التعبئة، pull: تعويض الشد (مم لكل طرف)
# underlay: 'light' | 'normal' | 'heavy'
# ----------------------------------------------------------------------------
FABRICS = {
    'woven':   {'ar': 'قماش منسوج ثابت (قطن، كتان، جينز)', 'spacing': 0.40, 'stitch': 4.0, 'pull': 0.15, 'underlay': 'normal',
                'tip': 'مثبّت (backing) قابل للقص أو للنزع حسب الوزن.'},
    'velvet':  {'ar': 'قطيفة / مخمل (كاراكو)', 'spacing': 0.40, 'stitch': 4.0, 'pull': 0.20, 'underlay': 'heavy',
                'tip': 'ضع طبقة علوية ذائبة في الماء (topping) حتى لا تغوص الغرز في الوبر، وبطانة قوية.'},
    'knit':    {'ar': 'قماش مطاطي (تريكو، جيرسي، بولو)', 'spacing': 0.43, 'stitch': 3.5, 'pull': 0.35, 'underlay': 'heavy',
                'tip': 'مثبّت قابل للقص (cut-away) + إبرة ذات رأس كروي (ballpoint) 75/11.'},
    'light':   {'ar': 'قماش خفيف (حرير، ساتان، شيفون)', 'spacing': 0.45, 'stitch': 3.5, 'pull': 0.10, 'underlay': 'light',
                'tip': 'كثافة أخف وإبرة رفيعة 65/9 لتجنب التجعد.'},
    'heavy':   {'ar': 'قماش ثقيل (جلد صناعي، كانفاس، صوف)', 'spacing': 0.38, 'stitch': 4.0, 'pull': 0.15, 'underlay': 'normal',
                'tip': 'إبرة 80/12 أو أكبر، وسرعة أقل.'},
    'towel':   {'ar': 'منشفة / قماش بوبر طويل', 'spacing': 0.36, 'stitch': 4.0, 'pull': 0.25, 'underlay': 'heavy',
                'tip': 'طبقة علوية (topping) ضرورية.'},
}
FABRIC_WORDS = {
    'velvet': ['قطيفه', 'قطيفة', 'مخمل', 'velvet', 'velours'],
    'knit': ['تريكو', 'جيرسي', 'مطاطي', 'مطاط', 'بولو', 'knit', 'jersey', 'polo', 'tshirt', 'stretch'],
    'light': ['حرير', 'ساتان', 'شيفون', 'خفيف', 'silk', 'satin', 'chiffon', 'organza'],
    'heavy': ['جلد', 'كانفاس', 'صوف', 'leather', 'canvas', 'wool', 'denim', 'جينز'],
    'towel': ['منشفه', 'منشفة', 'فوطه', 'towel', 'terry'],
    'woven': ['قطن', 'كتان', 'cotton', 'linen', 'woven'],
}
METALLIC_WORDS = ['معدني', 'ميتاليك', 'لامع', 'متاليك', 'metallic', 'metal', 'lame']


def fabric_from_text(text, default='woven'):
    t = text.lower()
    for k, ws in FABRIC_WORDS.items():
        if any(w in t for w in ws):
            return k
    return default


def metallic_from_text(text):
    t = text.lower()
    return any(w in t for w in METALLIC_WORDS)


# ----------------------------------------------------------------------------
# الفحص
# ----------------------------------------------------------------------------
def _segments(pat):
    """قائمة الغرز (من، إلى) مع رقم اللون."""
    segs = []
    prev = None
    ci = 0
    for c in pat.cmds:
        k = c[0]
        if k == 'S':
            if prev is not None:
                segs.append((prev, (c[1], c[2]), ci))
            prev = (c[1], c[2])
        elif k == 'J':
            prev = (c[1], c[2])
        elif k == 'C':
            ci += 1
    return segs


def check(pat, text_heights=None, metallic=False, fabric='woven'):
    """يعيد dict: {'issues': [(level, ar_message)], 'stats': {...}, 'ok': bool}"""
    issues = []
    segs = _segments(pat)
    n = pat.stitch_count()
    L = np.array([math.hypot(b[0] - a[0], b[1] - a[1]) for a, b, _ in segs]) if segs else np.zeros(0)
    short = int(((L > 0) & (L < MIN_STITCH)).sum())
    long_ = int((L > MAX_STITCH).sum())
    over_split = int((L > SATIN_SPLIT + 0.01).sum())
    trims = sum(1 for c in pat.cmds if c[0] == 'T')
    changes = sum(1 for c in pat.cmds if c[0] == 'C')
    colors = len(pat.colors)
    distinct = len(set(pat.colors))

    if short:
        issues.append(('warn', '%d غرزة أقصر من %.1f مم — قد تكسر الخيط أو الإبرة (Brother تحذفها تلقائياً). استعمل «إصلاح تلقائي».' % (short, MIN_STITCH)))
    if long_:
        issues.append(('error', '%d غرزة أطول من %.1f مم (حد DST) — يجب تقسيمها.' % (long_, MAX_STITCH)))
    if over_split:
        issues.append(('info', '%d غرزة أطول من %.0f مم — معرضة للتعلق؛ Wilcom يوصي بتقسيم الساتان عند ≈7 مم.' % (over_split, SATIN_SPLIT)))
    if distinct < colors:
        issues.append(('warn', 'نفس لون الخيط يتكرر في %d كتلة منفصلة — دمج الكتل يقلل تغيير الخيوط.' % (colors - distinct)))

    # كثافة الإبرة: عدد الثقوب في كل 1 مم²
    if n:
        P = np.array([(c[1], c[2]) for c in pat.cmds if c[0] == 'S'])
        ij = np.floor(P).astype(np.int64)
        ij -= ij.min(0)
        key = ij[:, 0] * (ij[:, 1].max() + 1) + ij[:, 1]
        counts = np.bincount(key)
        hot = int((counts > MAX_PENETRATIONS).sum())
        if hot > max(5, 0.01 * len(counts[counts > 0])):
            issues.append(('warn', '%d منطقة (1 مم²) فيها أكثر من %d غرزة — تراكم طبقات قد يكسر الخيط أو يثقب القماش.' % (hot, MAX_PENETRATIONS)))

    for h in (text_heights or []):
        if h < MIN_TEXT_60WT:
            issues.append(('error', 'نص بارتفاع %.1f مم — أصغر من الحد الأدنى حتى بخيط #60 (≈3 مم).' % h))
        elif h < MIN_TEXT_40WT:
            issues.append(('warn', 'نص بارتفاع %.1f مم — صغير لخيط #40 (≥6 مم). استعمل خيط #60 وإبرة 65/9 أو كبّر النص.' % h))

    if metallic:
        mshort = int(((L > 0.6) & (L < METALLIC_MIN_STITCH)).sum())
        issues.append(('info', 'خيط معدني: خفّض السرعة إلى %d–%d غرزة/دقيقة، شد علوي أخف، وتجنّب الكثافة العالية (Madeira).' % METALLIC_SPM))
        if mshort > 0.2 * max(len(L), 1):
            issues.append(('warn', 'كثير من الغرز أقصر من %.0f مم — غير مناسب للخيط المعدني (Wilcom).' % METALLIC_MIN_STITCH))

    f = FABRICS.get(fabric)
    if f:
        issues.append(('info', 'القماش: %s — %s' % (f['ar'], f['tip'])))
    issues.append(('info', 'القص: كل 3 قفزات متتالية = قص. تأكد أن إعداد الماكينة (DST jump code) على 3.'))

    stats = {'stitches': n, 'trims': trims, 'color_changes': changes, 'colors': colors,
             'short_stitches': short, 'long_stitches': long_, 'minutes': round(n / 700.0, 1)}
    ok = not any(l == 'error' for l, _ in issues)
    return {'ok': ok, 'issues': issues, 'stats': stats}


def report_text(res):
    icons = {'error': '⛔', 'warn': '⚠', 'info': 'ℹ'}
    s = res['stats']
    head = '✔ فحص الماكينة: سليم' if res['ok'] else '⛔ فحص الماكينة: توجد أخطاء'
    lines = [head + ' — %d غرزة، %d قص، %d تغيير لون' % (s['stitches'], s['trims'], s['color_changes'])]
    for lvl, msg in res['issues']:
        if lvl != 'info':
            lines.append('%s %s' % (icons[lvl], msg))
    return '\n'.join(lines)


# ----------------------------------------------------------------------------
# الإصلاح التلقائي
# ----------------------------------------------------------------------------
def autofix(pat):
    """يدمج الغرز الأقصر من MIN_STITCH ويقسم الأطول من MAX_STITCH. يعيد عدد الإصلاحات."""
    out = []
    prev = None
    fixed = 0
    for c in pat.cmds:
        if c[0] == 'S':
            p = (c[1], c[2])
            if prev is not None:
                d = math.hypot(p[0] - prev[0], p[1] - prev[1])
                if d < MIN_STITCH:
                    fixed += 1
                    continue          # نتخطى الغرزة القصيرة جداً
                if d > MAX_STITCH:
                    k = int(math.ceil(d / 7.0))
                    for i in range(1, k):
                        out.append(('S', prev[0] + (p[0] - prev[0]) * i / k, prev[1] + (p[1] - prev[1]) * i / k))
                    fixed += 1
            out.append(c)
            prev = p
        else:
            if c[0] == 'J':
                prev = (c[1], c[2])
            out.append(c)
    pat.cmds = out
    return fixed
