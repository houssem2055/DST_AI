# -*- coding: utf-8 -*-
"""
فحص التطابق والتفكير العميق والتعلّم من السجل (Design Audit, Scan, Auto-Fix & Learning):
  1. مستويات التفكير (Low / Medium / High / Extra High) للتحكم في عمق التخطيط وعدد المحاولات.
  2. مسح التصميم المُنشأ للتحقق من تطابقه مع طلب المستخدم (النوع، القطعة، المقاس، الهامش، الكثافة، التناظر، الرؤية).
  3. اقتراح وتطبيق التصحيح التلقائي عند وجود عدم تطابق.
  4. حفظ سجل كامل في cache/design_audit_log.jsonl والتعلّم منه في self_improve_state.json.
"""
import datetime
import json
import os

import numpy as np

from dst_ai import ROOT

AUDIT_LOG_PATH = os.path.join(ROOT, 'cache', 'design_audit_log.jsonl')

THINKING_LEVELS = {
    'low': {
        'label': 'Low',
        'ar': 'منخفض (سريع)',
        'max_tries': 1,
        'min_score': 65,
        'planner_think': False,
        'vision_check': False,
        'timeout_mult': 0.75,
        'max_tokens': 200,
    },
    'medium': {
        'label': 'Medium',
        'ar': 'متوسط (متوازن)',
        'max_tries': 2,
        'min_score': 74,
        'planner_think': False,
        'vision_check': False,
        'timeout_mult': 1.0,
        'max_tokens': 220,
    },
    'high': {
        'label': 'High',
        'ar': 'عالٍ (تفكير + فحص)',
        'max_tries': 3,
        'min_score': 82,
        'planner_think': True,
        'vision_check': True,
        'timeout_mult': 1.5,
        'max_tokens': 420,
    },
    'extra_high': {
        'label': 'Extra High',
        'ar': 'فائق (أقصى دقة وتصحيح)',
        'max_tries': 5,
        'min_score': 88,
        'planner_think': True,
        'vision_check': True,
        'timeout_mult': 2.0,
        'max_tokens': 600,
    },
}

_LABEL_TO_KEY = {
    'low': 'low', 'منخفض': 'low',
    'medium': 'medium', 'متوسط': 'medium',
    'high': 'high', 'عال': 'high', 'عالٍ': 'high',
    'extra high': 'extra_high', 'extra_high': 'extra_high', 'فائق': 'extra_high',
}


def normalize_thinking(level):
    if not level:
        return 'medium'
    k = str(level).strip().lower()
    return _LABEL_TO_KEY.get(k, 'medium')


def thinking_config(level):
    return dict(THINKING_LEVELS[normalize_thinking(level)])


def _stitch_count(pat):
    return sum(1 for c in getattr(pat, 'cmds', ()) if c[0] == 'S')


def scan_design_match(text, u, pat, meta, ev, size_cm=None, density='normal',
                      fabric=None, min_score=74, use_vision=False):
    """يمسح التصميم المُنشأ ويتحقق من تطابقه مع الطلب وجودة الماكينة.
    يعيد: {'matched': bool, 'match_score': int, 'issues': [...], 'fixes': [...], 'details': {...}}
    """
    issues = []
    fixes = []
    details = {}
    score = 100

    n_st = _stitch_count(pat)
    details['stitches'] = n_st
    if n_st < 40:
        issues.append('عدد الغرز قليل جداً (%d)' % n_st)
        fixes.append('regenerate_denser')
        score -= 40

    # 1. فحص هامش الخياطة وسلامة الماكينة
    seam_v = int((meta or {}).get('seam_violations', 0) or 0) if isinstance(meta, dict) else 0
    details['seam_violations'] = seam_v
    if seam_v > 0:
        issues.append('تجاوز هامش الخياطة (%d غرزة)' % seam_v)
        fixes.append('regenerate_new_seed')
        score -= min(35, seam_v * 5)

    ev_score = int((ev or {}).get('score', 0))
    details['quality_score'] = ev_score
    if not (ev or {}).get('ok', False):
        issues.append('فشل فحص الجودة (%d/100)' % ev_score)
        fixes.append('auto_repair_all')
        score -= 25
    elif ev_score < min_score:
        issues.append('درجة الجودة (%d) أقل من المطلوب (%d)' % (ev_score, min_score))
        fixes.append('regenerate_new_seed')
        score -= min(20, (min_score - ev_score))

    # 2. فحص تطابق نوع اللباس والقطعة
    mode = (u or {}).get('mode')
    details['mode'] = mode
    if mode == 'garment':
        req_g = (u or {}).get('garment')
        eng = str((meta or {}).get('engine', '') if isinstance(meta, dict) else '')
        details['requested_garment'] = req_g
        details['engine'] = eng
        if req_g and eng:
            alias = {
                'melhfa_chaouia': 'chaoui', 'melhfa_nailia': 'nailia',
                'melhfa_sahara': 'chaoui', 'haik': 'annabi', 'bedroun': 'karakou',
            }.get(req_g, req_g)
            if alias not in eng and req_g not in eng:
                issues.append('عدم تطابق المحرك (%s) مع اللباس (%s)' % (eng, req_g))
                score -= 25

        # فحص الطقم الكامل إذا طُلب
        nt = (text or '').lower()
        if any(w in nt for w in ('طقم', 'كامل', 'كاملة', 'كل الاجزاء', 'كل أجزاء', 'full set')):
            pieces = (u or {}).get('full_set_pieces') or []
            details['full_set_pieces'] = len(pieces)
            if len(pieces) < 2 and req_g in ('kabyle', 'karakou', 'caftan', 'fergani', 'blouza', 'chedda', 'annabi'):
                issues.append('الطقم الكامل يحتوي على أقل من قطعتين')
                score -= 20

    elif mode == 'karakou':
        req = (u or {}).get('req') or {}
        if ('سحاب' in (text or '') or 'zip' in (text or '').lower()) and req.get('part') == 'back':
            if isinstance(meta, dict) and not meta.get('zipper'):
                issues.append('لم يُفعّل مسار السحاب الخلفي المطلوب')
                score -= 15

    # 3. فحص المقاس المطلوب (إن حُدد بالسنتيمتر)
    try:
        x0, y0, x1, y1 = pat.bounds()
        w_mm, h_mm = (x1 - x0), (y1 - y0)
    except Exception:
        w_mm, h_mm = 0.0, 0.0
    details['bounds_mm'] = [round(w_mm, 1), round(h_mm, 1)]
    if size_cm and mode == 'simple':
        target_mm = float(size_cm) * 10.0
        actual_mm = max(w_mm, h_mm)
        if actual_mm > 0 and abs(actual_mm - target_mm) > max(12.0, target_mm * 0.25):
            issues.append('المقاس الناتج (%.1f سم) يختلف عن المطلوب (%.1f سم)' % (actual_mm / 10.0, size_cm))
            fixes.append('rescale_to_target')
            score -= 15

    # 4. فحص بصري سريع عبر مصنّف الرؤية (عند تفعيل التفكير العالي/الفائق)
    if use_vision and mode in ('garment', 'karakou'):
        try:
            from dst_ai.ai import embroidery_vision_ai as VAI
            from dst_ai.ui.app import pattern_photo
            # فحص توفر المصنّف المحلي الخفيف فقط لتجنب تأخير الشبكة
            if hasattr(VAI, 'predict_pattern_style'):
                vis = VAI.predict_pattern_style(pat)
                if isinstance(vis, dict):
                    details['vision_check'] = vis
        except Exception:
            pass

    score = max(0, min(100, int(round(score))))
    matched = (len(issues) == 0) and (score >= 75)
    return {
        'matched': matched,
        'match_score': score,
        'issues': issues,
        'fixes': list(dict.fromkeys(fixes)),
        'details': details,
    }


def apply_auto_fix(pat, scan_res, fabric='velvet', metallic=False, size_cm=None):
    """يطبق إصلاحات هندسية مباشرة على التصميم إن أمكن (إصلاح الغرز/الهامش/المقاس)."""
    from dst_ai.engine import rules as R
    applied = []
    fixes = (scan_res or {}).get('fixes') or []
    if 'auto_repair_all' in fixes:
        try:
            R.auto_repair_all(pat, fabric=fabric or 'velvet')
            applied.append('auto_repair_all')
        except Exception:
            pass
    if 'rescale_to_target' in fixes and size_cm:
        try:
            x0, y0, x1, y1 = pat.bounds()
            cur = max(x1 - x0, y1 - y0)
            target = float(size_cm) * 10.0
            if cur > 1.0 and target > 5.0:
                sc = target / cur
                cx, cy = (x0 + x1) / 2.0, (y0 + y1) / 2.0
                new_cmds = []
                for c in pat.cmds:
                    if c[0] in ('S', 'J', 'T'):
                        new_cmds.append((c[0], cx + (c[1] - cx) * sc, cy + (c[2] - cy) * sc))
                    else:
                        new_cmds.append(c)
                pat.cmds = new_cmds
                R.autofix(pat, min_stitch=0.6 if metallic else R.MIN_STITCH)
                applied.append('rescale_to_target(%.2fx)' % sc)
        except Exception:
            pass
    return applied


def log_and_learn(text, thinking, u, scan_before, fixes_applied, scan_after, meta, ev):
    """يحفظ سجل التدقيق والتصحيح في cache/design_audit_log.jsonl ويتعلم في self_improve_state.json."""
    entry = {
        'ts': datetime.datetime.now().isoformat(timespec='seconds'),
        'prompt': text,
        'thinking': normalize_thinking(thinking),
        'mode': (u or {}).get('mode'),
        'garment': (u or {}).get('garment') or ((u or {}).get('req') or {}).get('family'),
        'arch': (u or {}).get('arch') or ((meta or {}).get('arch') if isinstance(meta, dict) else None),
        'seed': (u or {}).get('seed'),
        'quality_score': int((ev or {}).get('score', 0)),
        'match_before': (scan_before or {}).get('match_score'),
        'matched_before': (scan_before or {}).get('matched'),
        'issues_before': (scan_before or {}).get('issues') or [],
        'fixes_applied': fixes_applied or [],
        'match_after': (scan_after or {}).get('match_score'),
        'matched_after': (scan_after or {}).get('matched'),
        'stitches': _stitch_count_from_details(scan_after),
    }
    try:
        os.makedirs(os.path.dirname(AUDIT_LOG_PATH), exist_ok=True)
        with open(AUDIT_LOG_PATH, 'a', encoding='utf-8') as f:
            f.write(json.dumps(entry, ensure_ascii=False) + '\n')
    except Exception:
        pass

    # التعلّم الذاتي من نتائج المسح والتصحيح (تحديث أوزان الأساليب المعمارية في self_improve_state.json)
    try:
        from dst_ai.ai import self_improve as SI
        st = SI.load_state()
        priors = st.setdefault('learned_priors', {})
        audit_stats = priors.setdefault('audit_stats', {'total': 0, 'matched': 0, 'fixed': 0})
        audit_stats['total'] += 1
        if entry['matched_after']:
            audit_stats['matched'] += 1
        if fixes_applied:
            audit_stats['fixed'] += 1

        gk = entry.get('garment')
        arch = entry.get('arch')
        if gk and arch:
            arch_scores = priors.setdefault('arch_scores', {}).setdefault(gk, {})
            cur = arch_scores.get(arch, {'n': 0, 'avg_score': 0.0, 'avg_match': 0.0})
            n = cur['n'] + 1
            cur['avg_score'] = round((cur['avg_score'] * cur['n'] + entry['quality_score']) / n, 2)
            cur['avg_match'] = round((cur['avg_match'] * cur['n'] + (entry['match_after'] or 0)) / n, 2)
            cur['n'] = n
            arch_scores[arch] = cur
        SI.save_state(st)
    except Exception:
        pass
    return entry


def _stitch_count_from_details(scan_res):
    return ((scan_res or {}).get('details') or {}).get('stitches', 0)
