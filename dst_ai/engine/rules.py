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
# ---- حدود الماكينة (انظر docs/MACHINE_GUIDE.md) ----
NEEDLES = 12                 # عدد الإبر في ماكينة صناعية شائعة (Tajima/Brother/SWF: 6–15)
HOOPS = [(100, 100), (130, 180), (200, 200), (300, 300), (360, 360), (400, 450), (500, 360)]  # أطر شائعة (مم)
MAX_HOOP = (500, 400)        # أكبر مجال تطريز شائع في رأس صناعي (تقريبي)
UNTRIMMED_JUMP = 8.0         # قفزة أطول من هذا بدون قص = خيط معلّق يجب قصه يدوياً
LOCK_MAX = 1.5               # غرز الربط (tie-in) بعد القص يجب أن تكون قصيرة
LOCK_COUNT = 2
SPM = 750                    # سرعة متوسطة واقعية لحساب الوقت (القصوى 1000–1200)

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
    from dst_ai.engine import embroidery_engine as eng
    K, X, Y = eng.cmd_arrays(pat)
    A, B, _ = eng.segment_arrays(pat)
    n = int((K == 0).sum())
    L = np.hypot(*(B - A).T) if len(A) else np.zeros(0)
    short = int(((L > 0) & (L < MIN_STITCH - 1e-6)).sum())     # 0.30 مم بالضبط مسموحة (خطأ الفاصلة العائمة)
    D = np.abs(B - A) if len(A) else np.zeros((0, 2))
    long_ = int((D.max(1) > MAX_STITCH + 0.05).sum()) if len(D) else 0     # مستحيل في سجل DST واحد
    float_ = int(((L > MAX_STITCH + 0.05) & (D.max(1) <= MAX_STITCH + 0.05)).sum()) if len(D) else 0
    over_split = int((L > SATIN_SPLIT + 0.01).sum())
    trims = int((K == 2).sum())
    if not trims:      # قص مشفر كقفزات متتالية (DST خام)
        isj = (K == 1).astype(np.int64)
        run = np.cumsum(isj) - np.maximum.accumulate(np.where(isj == 0, np.cumsum(isj), 0))
        trims = int((run == TRIM_JUMPS).sum())
    changes = int((K == 3).sum())
    colors = len(pat.colors)
    distinct = len(set(pat.colors))

    if short:
        issues.append(('warn', '%d غرزة أقصر من %.1f مم — قد تكسر الخيط أو الإبرة (Brother تحذفها تلقائياً). استعمل «إصلاح تلقائي».' % (short, MIN_STITCH)))
    if long_:
        issues.append(('error', '%d غرزة تتجاوز %.1f مم على محور واحد (حد سجل DST) — يجب تقسيمها.' % (long_, MAX_STITCH)))
    if float_:
        issues.append(('warn', '%d غرزة مائلة أطول من %.1f مم (مسموحة في DST حتى 17.1 مم) — خيط طويل قد يعلق.' % (float_, MAX_STITCH)))
    if over_split:
        issues.append(('info', '%d غرزة أطول من %.0f مم — معرضة للتعلق؛ Wilcom يوصي بتقسيم الساتان عند ≈7 مم.' % (over_split, SATIN_SPLIT)))
    if distinct < colors:
        issues.append(('warn', 'نفس لون الخيط يتكرر في %d كتلة منفصلة — دمج الكتل يقلل تغيير الخيوط.' % (colors - distinct)))

    # كثافة الإبرة: عدد الثقوب في كل 1 مم²
    if n:
        P = np.column_stack([X[K == 0], Y[K == 0]])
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

    # ---- حدود الماكينة ----
    if distinct > NEEDLES:
        issues.append(('warn', 'التصميم يستعمل %d لوناً مختلفاً وماكينتك فيها %d إبرة — ستحتاج تبديل خيوط يدوياً أثناء التطريز.' % (distinct, NEEDLES)))
    if n:
        x0, y0, x1, y1 = pat.bounds()
        w, h = x1 - x0, y1 - y0
        hoop = next(((a, b) for a, b in HOOPS if (w + 20 <= a and h + 20 <= b) or (w + 20 <= b and h + 20 <= a)), None)
        if hoop is None:
            issues.append(('warn',
                           'المقاس %.0f×%.0f مم أكبر من الأطر الشائعة — يلزم إطار كبير/ماكينة حدود (border) أو تقسيم التصميم.' % (w, h)))
        else:
            issues.append(('info', 'الإطار المناسب: %d×%d مم أو أكبر (مع هامش 10 مم من كل جهة).' % hoop))
    # قفزات طويلة بدون قص + غرز ربط بعد كل قص/تغيير لون
    floats, unlocked, pos, after_cut, jump_from, run, jn = 0, 0, None, True, None, [], 0
    for c in pat.cmds:
        k = c[0]
        if k == 'J':
            if jump_from is None:
                jump_from = pos
            jn += 1
            if jn >= TRIM_JUMPS:      # الماكينة تقص عند 3 قفزات متتالية (DST jump code)
                after_cut, run = True, []
            pos = (c[1], c[2])
        elif k in ('T', 'C'):
            after_cut, jump_from, run = True, None, []
        elif k == 'S':
            p = (c[1], c[2])
            if jump_from is not None and not after_cut and math.hypot(p[0] - jump_from[0], p[1] - jump_from[1]) > UNTRIMMED_JUMP:
                floats += 1
            jump_from, jn = None, 0
            if after_cut and pos is not None:
                run.append(math.hypot(p[0] - pos[0], p[1] - pos[1]))
                if len(run) >= LOCK_COUNT + 1:
                    if not any(d <= LOCK_MAX for d in run[1:]):
                        unlocked += 1
                    after_cut, run = False, []
            pos = p
    if floats:
        issues.append(('warn', '%d قفزة أطول من %.0f مم بدون قص — خيط معلّق فوق القماش (يُقص يدوياً أو قد يعلق بالقدم الضاغطة).' % (floats, UNTRIMMED_JUMP)))
    if unlocked > 2:
        issues.append(('warn', '%d بداية بعد قص بدون غرز ربط قصيرة — الخيط قد ينسلّ من الإبرة عند البدء.' % unlocked))

    f = FABRICS.get(fabric)
    if f:
        issues.append(('info', 'القماش: %s — %s' % (f['ar'], f['tip'])))
    issues.append(('info', 'القص: كل 3 قفزات متتالية = قص. تأكد أن إعداد الماكينة (DST jump code) على 3.'))

    stats = {'stitches': n, 'trims': trims, 'color_changes': changes, 'colors': colors,
             'short_stitches': short, 'long_stitches': long_, 'minutes': round(n / SPM + changes * 0.1 + trims * 0.07, 1)}
    ok = not any(l == 'error' for l, _ in issues)
    return {'ok': ok, 'issues': issues, 'stats': stats}


def report_text(res):
    icons = {'error': '⛔', 'warn': '⚠', 'info': 'ℹ'}
    s = res['stats']
    head = '✔ فحص الماكينة: سليم' if res['ok'] else '⛔ فحص الماكينة: توجد أخطاء'
    lines = [head + ' — %d غرزة، %d قص، %d تغيير لون، ≈ %.0f دقيقة' % (s['stitches'], s['trims'], s['color_changes'], s['minutes'])]
    for lvl, msg in res['issues']:
        if lvl != 'info':
            lines.append('%s %s' % (icons[lvl], msg))
    return '\n'.join(lines)


# ----------------------------------------------------------------------------
# الإصلاح التلقائي
# ----------------------------------------------------------------------------
def autofix(pat, min_stitch=MIN_STITCH):
    """يدمج الغرز الأقصر من min_stitch ويقسم الأطول من MAX_STITCH. يعيد عدد الإصلاحات."""
    out = []
    prev = None
    fixed = 0
    for c in pat.cmds:
        if c[0] == 'S':
            p = (c[1], c[2])
            if prev is not None:
                d = math.hypot(p[0] - prev[0], p[1] - prev[1])
                if out and out[-1][0] == 'J' and d < min_stitch:
                    out.append(c)         # نزول الإبرة عند نهاية القفزة: يثبّت الخيط (لا يُحذف)
                    prev = p
                    continue
                if d < min_stitch:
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


def ensure_tie_ins(pat, lock_len=0.8):
    """إضافة غرزة ربط قصيرة (0.8 مم) بعد كل قص/تغيير لون إن لم توجد غرزة ربط لمنع انسلال الخيط."""
    cmds = pat.cmds
    out = []
    after_cut = False
    jn = 0
    pos = None
    run_idx = []
    added = 0

    def _maybe_lock():
        nonlocal added
        if not after_cut or len(run_idx) < LOCK_COUNT + 1:
            return
        pts = [out[i] for i in run_idx]
        dists = [math.hypot(pts[j][1] - pts[j - 1][1], pts[j][2] - pts[j - 1][2]) for j in range(1, len(pts))]
        if not any(d <= LOCK_MAX for d in dists):
            p0, p1 = pts[0], pts[1]
            dx, dy = p1[1] - p0[1], p1[2] - p0[2]
            d = math.hypot(dx, dy)
            if d > lock_len + 0.3:
                ux, uy = dx / d, dy / d
                ins = ('S', p0[1] + ux * lock_len, p0[2] + uy * lock_len)
                out.insert(run_idx[0] + 1, ins)
                added += 1

    for c in cmds:
        k = c[0]
        if k == 'J':
            _maybe_lock()
            run_idx = []
            jn += 1
            if jn >= TRIM_JUMPS:
                after_cut = True
            pos = (c[1], c[2])
            out.append(c)
        elif k in ('T', 'C'):
            _maybe_lock()
            after_cut, run_idx, jn = True, [], 0
            out.append(c)
        elif k == 'S':
            jn = 0
            out.append(c)
            if after_cut:
                if pos is not None or len(run_idx) > 0:
                    run_idx.append(len(out) - 1)
                if len(run_idx) >= LOCK_COUNT + 1:
                    _maybe_lock()
                    after_cut, run_idx = False, []
            pos = (c[1], c[2])
        else:
            _maybe_lock()
            after_cut, run_idx, jn = False, [], 0
            out.append(c)
    pat.cmds = out
    return added


def satin_auto_split(pat, max_satin_mm=SATIN_SPLIT):
    """تقسيم تلقائي لغرز الساتان العريضة (>7 مم) بإزاحة متدرجة (Golden-ratio/brick) لمنع خط الانقسام الظاهر والتعلّق."""
    out = []
    prev = None
    splits = 0
    phase_idx = 0
    for c in pat.cmds:
        if c[0] == 'S':
            p = (c[1], c[2])
            if prev is not None:
                d = math.hypot(p[0] - prev[0], p[1] - prev[1])
                if d > max_satin_mm:
                    k = max(2, int(math.ceil(d / max_satin_mm)))
                    # إزاحة متبادلة للغرز المتتالية حتى لا يصطفّ خط الثقب في المنتصف
                    offset = 0.38 if (phase_idx % 2 == 0) else 0.62
                    for i in range(1, k):
                        if k == 2:
                            t = offset
                        else:
                            t = min(0.92, max(0.08, (i - 0.15 + 0.3 * (phase_idx % 2)) / k))
                        out.append(('S', prev[0] + (p[0] - prev[0]) * t, prev[1] + (p[1] - prev[1]) * t))
                    phase_idx += 1
                    splits += 1
            out.append(c)
            prev = p
        else:
            if c[0] == 'J':
                prev = (c[1], c[2])
            out.append(c)
    pat.cmds = out
    return splits


def relieve_hotspots(pat, cell_mm=2.0, max_stitches=45, thin_step_mm=0.8):
    """تخفيف بؤر التكدّس (>45 غرزة في 2×2 مم) بحذف الغرز الوسيطة المجهرية مع الحفاظ على أطراف المسار."""
    import collections
    counts = collections.Counter()
    for c in pat.cmds:
        if c[0] == 'S':
            counts[(int(math.floor(c[1] / cell_mm)), int(math.floor(c[2] / cell_mm)))] += 1
    hot_cells = {cell for cell, v in counts.items() if v > max_stitches}
    if not hot_cells:
        return 0
    cmds = pat.cmds
    n = len(cmds)
    out = []
    prev = None
    removed = 0
    for idx, c in enumerate(cmds):
        if c[0] == 'S':
            p = (c[1], c[2])
            cell = (int(math.floor(p[0] / cell_mm)), int(math.floor(p[1] / cell_mm)))
            nxt_is_s = (idx + 1 < n and cmds[idx + 1][0] == 'S')
            prev_is_s = (idx > 0 and cmds[idx - 1][0] == 'S')
            if (cell in hot_cells and prev_is_s and nxt_is_s and prev is not None
                    and counts[cell] > max_stitches and math.hypot(p[0] - prev[0], p[1] - prev[1]) < thin_step_mm):
                counts[cell] -= 1
                removed += 1
                continue
            out.append(c)
            prev = p
        else:
            if c[0] == 'J':
                prev = (c[1], c[2])
            elif c[0] in ('T', 'C'):
                prev = None
            out.append(c)
    pat.cmds = out
    return removed


def merge_duplicate_color_blocks(pat):
    """دمج كتل الألوان المتجاورة ذات نفس اللون لإزالة التوقفات الزائدة."""
    if not pat.cmds:
        return 0
    new_cmds = []
    new_colors = []
    ci = 0
    last_col = None
    merged = 0
    cur_col = pat.colors[0] if pat.colors else '#000000'
    new_colors.append(cur_col)
    last_col = cur_col
    for c in pat.cmds:
        if c[0] == 'C':
            ci += 1
            nxt_col = pat.colors[min(ci, len(pat.colors) - 1)] if pat.colors else '#000000'
            if nxt_col == last_col:
                merged += 1
                continue
            new_colors.append(nxt_col)
            last_col = nxt_col
            new_cmds.append(c)
        else:
            new_cmds.append(c)
    if merged:
        pat.cmds = new_cmds
        pat.colors = new_colors
    return merged


def density_hotspots(pat, cell_mm=2.0, max_stitches=45):
    """كشف بؤر التكدّس (خطر انكسار الإبرة): عدد الغرز في كل خلية 2×2 مم."""
    import collections
    counts = collections.Counter()
    for c in pat.cmds:
        if c[0] == 'S':
            counts[(int(math.floor(c[1] / cell_mm)), int(math.floor(c[2] / cell_mm)))] += 1
    if not counts:
        return {'hotspot_cells': 0, 'max_cell_stitches': 0, 'ok': True}
    mx = max(counts.values())
    hot = sum(1 for v in counts.values() if v > max_stitches)
    return {'hotspot_cells': hot, 'max_cell_stitches': mx, 'ok': hot == 0}


def check_mega(pat, max_stitches=3_000_000, hoop=(300, 400)):
    """فحص التصاميم العملاقة والطويلة (حتى 3 ملايين غرزة): سعة صيغة DST + الحاجة لتقسيم الطارة."""
    n = pat.stitch_count()
    x0, y0, x1, y1 = pat.bounds()
    w_mm, h_mm = round(x1 - x0, 1), round(y1 - y0, 1)
    need_split = (w_mm > hoop[0] - 20) or (h_mm > hoop[1] - 20)
    dst_ok = n <= 9_999_999
    return {
        'ok': dst_ok and n <= max_stitches,
        'stitches': n,
        'max_supported_stitches': max_stitches,
        'dst_format_limit': 9_999_999,
        'size_mm': (w_mm, h_mm),
        'needs_multi_hoop_split': need_split,
        'estimated_hours_800spm': round(n / 800.0 / 60.0, 2),
    }


def _two_opt_runs(ordered, passes=2):
    """تحسين ترتيب المسارات بخوارزمية 2-opt لتقليل إجمالي القفزات (مع إمكانية عكس المسارات)."""
    m = len(ordered)
    if m < 4 or m > 250 or passes <= 0:
        return ordered
    dist = lambda a, b: math.hypot(b[0] - a[0], b[1] - a[1])
    for _ in range(passes):
        improved = False
        for i in range(m - 2):
            a_end = ordered[i][-1]
            b_start = ordered[i + 1][0]
            for k in range(i + 2, m):
                c_end = ordered[k][-1]
                if k + 1 < m:
                    d_start = ordered[k + 1][0]
                    before = dist(a_end, b_start) + dist(c_end, d_start)
                    after = dist(a_end, c_end) + dist(b_start, d_start)
                else:
                    before = dist(a_end, b_start)
                    after = dist(a_end, c_end)
                if after + 1e-3 < before:
                    ordered[i + 1:k + 1] = [list(reversed(r)) for r in reversed(ordered[i + 1:k + 1])]
                    b_start = ordered[i + 1][0]
                    improved = True
        if not improved:
            break
    return ordered


def optimize_trims(pat, travel_max=None, two_opt_passes=2):
    """إعادة ترتيب المسارات المنفصلة داخل كل لون بأقرب جار + 2-opt (مع عكس المسار) لتقليل القصّات والقفزات."""
    from dst_ai.engine import embroidery_engine as eng
    # استخراج المسارات مجمّعة حسب ترتيب الألوان
    blocks = []  # [(color_hex, [run_points, ...])]
    ci = 0
    runs = []
    cur = []
    for c in pat.cmds:
        k = c[0]
        if k == 'S':
            cur.append((c[1], c[2]))
        else:
            if len(cur) > 1:
                runs.append(cur)
            cur = [(c[1], c[2])] if k == 'J' else []
            if k == 'C':
                col = pat.colors[min(ci, len(pat.colors) - 1)] if pat.colors else '#000000'
                if runs:
                    blocks.append((col, runs))
                runs = []
                ci += 1
    if len(cur) > 1:
        runs.append(cur)
    if runs:
        col = pat.colors[min(ci, len(pat.colors) - 1)] if pat.colors else '#000000'
        blocks.append((col, runs))
    if not blocks:
        return pat

    new_pat = eng.Pattern(travel_max=travel_max or pat.travel_max, max_stitch=pat.max_stitch)
    for col, col_runs in blocks:
        new_pat.set_color(col)
        pool = list(col_runs)
        if not pool:
            continue
        cur_run = pool.pop(0)
        ordered = [cur_run]
        while pool:
            ex, ey = cur_run[-1]
            best_i, best_d, best_rev = 0, 1e18, False
            for i, r in enumerate(pool):
                d0 = (r[0][0] - ex) ** 2 + (r[0][1] - ey) ** 2
                d1 = (r[-1][0] - ex) ** 2 + (r[-1][1] - ey) ** 2
                if d0 < best_d:
                    best_i, best_d, best_rev = i, d0, False
                if d1 < best_d:
                    best_i, best_d, best_rev = i, d1, True
            cur_run = pool.pop(best_i)
            if best_rev:
                cur_run = list(reversed(cur_run))
            ordered.append(cur_run)
        ordered = _two_opt_runs(ordered, passes=two_opt_passes)
        prev_end = None
        for r in ordered:
            sx, sy = r[0][0], r[0][1]
            d_gap = math.hypot(sx - prev_end[0], sy - prev_end[1]) if prev_end is not None else 1e9
            if prev_end is not None and d_gap <= NO_TRIM_BELOW:
                new_pat.stitch(sx, sy)
            elif prev_end is not None and d_gap <= UNTRIMMED_JUMP - 0.5:
                new_pat.cmds.append(('J', sx, sy))
            else:
                new_pat.move_to(sx, sy)
            for x, y in r[1:]:
                new_pat.stitch(x, y)
            prev_end = r[-1]
    new_pat.finish()
    return new_pat


def auto_repair_all(pat, fabric='woven', metallic=False):
    """إصلاح صناعي شامل في المكان: دمج الألوان المتكررة ← تقسيم الساتان ← 2-opt للقصّات ← تنظيف ← تخفيف التكدّس."""
    before = check(pat, metallic=metallic, fabric=fabric)['stats']
    hot_before = density_hotspots(pat)['hotspot_cells']
    colors_merged = merge_duplicate_color_blocks(pat)
    splits = satin_auto_split(pat, max_satin_mm=SATIN_SPLIT)
    opt = optimize_trims(pat, two_opt_passes=2)
    pat.cmds = opt.cmds
    pat.colors = opt.colors
    fixed = autofix(pat, min_stitch=0.6 if metallic else MIN_STITCH)
    ensure_tie_ins(pat)
    relieved = relieve_hotspots(pat)
    chk_after = check(pat, metallic=metallic, fabric=fabric)
    hot_after = density_hotspots(pat)['hotspot_cells']
    return {
        'ok': chk_after['ok'],
        'before': before,
        'after': chk_after['stats'],
        'trims_saved': before['trims'] - chk_after['stats']['trims'],
        'colors_merged': colors_merged,
        'satin_splits': splits,
        'autofixed': fixed,
        'hotspots_relieved': relieved,
        'hotspots_before': hot_before,
        'hotspots_after': hot_after,
        'pattern': pat,
    }
