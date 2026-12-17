# -*- coding: utf-8 -*-
"""
محرّك التعلّم الذاتي والتحسين التلقائي المستمر (Autonomous Self-Improvement Engine):
يتعلّم النموذج ويحسّن أداءه تلقائياً عبر آلاف الدورات المتتالية (10,000 دورة افتراضياً) دون تدخل بشري:

  1. يختبر ويطوّر أرقام التصميم (Seeds) عبر قطع الكوتور الجزائري الـ 9 (كاراكو، قفطان، فرقاني، بلوزة، شدة، قبائلي...)
     ويقيس: سلامة الماكينة + 0 غرز في هامش الخياطة + بؤر التكدّس + تقليل القصّات.
  2. يولّد ويقيّم آلاف الزخارف عبر دورات متتالية (10,000 دورة) باستخدام motif_judge + motifgen،
     ويرقّي الزخارف الناجحة تلقائياً إلى ذاكرة التعلم الذاتي (cache/self_improve_state.json)
     وبنك الورشة (cache/workshop_feedback.jsonl).
  3. في كل تصميم مستقبلي، يختار البرنامج تلقائياً أفضل Seed متعلَّم لكل لباس!

التشغيل:
    python -m dst_ai.ai.self_improve --cycles 10000
"""
import argparse
import json
import math
import os
import random
import time

import numpy as np

from dst_ai import ROOT
from dst_ai.ai import motif_judge as MJ
from dst_ai.ai import motifgen as MG
from dst_ai.engine import rules as R

STATE_PATH = os.path.join(ROOT, 'cache', 'self_improve_state.json')


GARMENT_KINDS = [
    'karakou', 'karakou_sleeve', 'karakou_back', 'karakou_sarouel',
    'caftan', 'fergani', 'annabi', 'blouza', 'chedda',
    'kabyle_modern', 'kabyle_traditional', 'chaoui', 'nailia',
    'tuareg', 'qachabiya', 'burnous',
]

FABRIC_BY_KIND = {
    'kabyle_traditional': 'woven',
    'blouza': 'light',
    'chaoui': 'light',
    'nailia': 'light',
    'tuareg': 'light',
    'qachabiya': 'heavy',
    'burnous': 'heavy',
}


def load_state():
    try:
        with open(STATE_PATH, encoding='utf-8') as f:
            st = json.load(f)
            st.setdefault('garment_pulls', {})
            st.setdefault('learned_priors', {})
            return st
    except Exception:
        return {'total_cycles': 0, 'champions': {}, 'garment_pulls': {}, 'learned_priors': {}, 'motif_stats': {}, 'history': []}


def save_state(st):
    os.makedirs(os.path.dirname(STATE_PATH), exist_ok=True)
    with open(STATE_PATH, 'w', encoding='utf-8') as f:
        json.dump(st, f, ensure_ascii=False, indent=2)


def top_seeds(garment_key):
    """يعيد قائمة بأفضل بذور التصميم المتعلّمة لهذا اللباس للاستكشاف متعدد المحاولات."""
    st = load_state()
    champs = st.get('champions', {}).get(garment_key) or []
    return [int(c['seed']) for c in champs if 'seed' in c]


def best_seed(garment_key, fallback=None):
    """يعيد أفضل رقم تصميم (seed) تعلّمه النظام ذاتياً لهذا اللباس."""
    seeds = top_seeds(garment_key)
    return seeds[0] if seeds else fallback


def learned_prior(kind):
    """يعيد أفضل جينات زخرفية (الحجم، البتلات، الطبقات، الانحناء...) المتعلّمة لهذا النوع."""
    st = load_state()
    return dict(st.get('learned_priors', {}).get(kind) or {})


def _score_couture_candidate(kind, size, seed):
    from dst_ai.design import couture as CT
    fn_map = {
        'karakou': lambda: CT.karakou_jacket_new(size=size, seed=seed),
        'karakou_sleeve': lambda: CT.karakou_sleeve_new(size=size, seed=seed),
        'karakou_back': lambda: CT.karakou_back_new(size=size, seed=seed),
        'karakou_sarouel': lambda: CT.karakou_sarouel_new(size=size, seed=seed),
        'caftan': lambda: CT.caftan_front_new(size=size, seed=seed),
        'fergani': lambda: CT.fergani_bodice_new(size=size, seed=seed),
        'annabi': lambda: CT.annabi_bodice_new(size=size, seed=seed),
        'blouza': lambda: CT.blouza_yoke_new(size=size, seed=seed),
        'chedda': lambda: CT.chedda_front_new(size=size, seed=seed),
        'kabyle_modern': lambda: CT.kabyle_bodice_rich(size=size, seed=seed, style='modern'),
        'kabyle_traditional': lambda: CT.kabyle_bodice_rich(size=size, seed=seed, style='traditional'),
        'chaoui': lambda: CT.chaoui_melhfa_new(size=size, seed=seed),
        'nailia': lambda: CT.nailia_dress_new(size=size, seed=seed),
        'tuareg': lambda: CT.tuareg_chest_new(size=size, seed=seed),
        'qachabiya': lambda: CT.qachabiya_burnous_new(size=size, seed=seed, kind='qachabiya'),
        'burnous': lambda: CT.qachabiya_burnous_new(size=size, seed=seed, kind='burnous'),
    }
    pat, meta = fn_map[kind]()
    fab = FABRIC_BY_KIND.get(kind, 'velvet')
    chk = R.check(pat, fabric=fab)
    hot = R.density_hotspots(pat)
    stats = chk['stats']
    n = max(1, stats['stitches'])
    trim_rate = stats['trims'] / (n / 1000.0)
    # معادلة تقييم صارمة: لا أخطاء ماكينة + 0 هامش خياطة + 0 بؤر تكدس + أقل قصات
    score = 100.0
    if not chk['ok']:
        score -= 40.0
    if meta.get('seam_violations', 0) > 0:
        score -= 50.0
    if not hot['ok']:
        score -= 15.0
    score -= min(25.0, trim_rate * 1.5)
    return round(score, 2), {'seed': int(seed), 'size': int(size), 'stitches': int(n),
                             'trims': int(stats['trims']), 'trim_rate': round(trim_rate, 2),
                             'hotspots': int(hot['hotspot_cells']), 'seam_violations': int(meta.get('seam_violations', 0))}


def _pick_ucb1_garment(champs, pulls):
    """اختيار القطعة التالية بخوارزمية UCB1 Bandit: غير المختبرة أولاً، ثم الأضعف درجةً مع استكشاف متوازن."""
    for gk in GARMENT_KINDS:
        if pulls.get(gk, 0) == 0 or not champs.get(gk):
            return gk
    tot = sum(max(1, pulls.get(gk, 0)) for gk in GARMENT_KINDS)
    best_gk, best_u = GARMENT_KINDS[0], -1e9
    for gk in GARMENT_KINDS:
        bscore = float((champs.get(gk) or [{'score': 50.0}])[0].get('score', 50.0))
        n_i = max(1, pulls.get(gk, 1))
        u = (100.0 - bscore) / 25.0 + 1.4 * math.sqrt(math.log(tot + 1.0) / n_i)
        if u > best_u:
            best_u = u
            best_gk = gk
    return best_gk


def _connect_segs(segs, bridge_mm=8.0, step_mm=2.5, max_step=6.5):
    """تجميع المقاطع الهندسية في مسارات متصلة (كما في ملفات التطريز الحقيقية) مع تقسيم الغرز الطويلة وتنظيف المجهرية."""
    arrs = [np.asarray(s, float) for s in segs if len(s) >= 2]
    if not arrs:
        return []
    pcs = []
    cur = arrs[0].copy()
    for nxt in arrs[1:]:
        d0 = float(math.hypot(nxt[0, 0] - cur[-1, 0], nxt[0, 1] - cur[-1, 1]))
        d1 = float(math.hypot(nxt[-1, 0] - cur[-1, 0], nxt[-1, 1] - cur[-1, 1]))
        if d1 < d0:
            nxt = nxt[::-1]
            d0 = d1
        if d0 <= bridge_mm:
            if d0 > step_mm:
                k = max(2, int(math.ceil(d0 / step_mm)))
                br = np.linspace(cur[-1], nxt[0], k + 1)[1:]
                cur = np.vstack([cur, br, nxt[1:]])
            else:
                cur = np.vstack([cur, nxt])
        else:
            pcs.append((0, cur))
            cur = nxt.copy()
    pcs.append((0, cur))
    sub_pcs = []
    for col, p in pcs:
        out_p = [p[0]]
        for q in p[1:]:
            d = float(math.hypot(q[0] - out_p[-1][0], q[1] - out_p[-1][1]))
            if d > max_step:
                k = int(math.ceil(d / max_step))
                prev = out_p[-1]
                for si in range(1, k):
                    out_p.append(prev + (q - prev) * (si / k))
            out_p.append(q)
        sub_pcs.append((col, np.asarray(out_p, float)))
    return MG.clean_pieces(sub_pcs, min_step=0.25)


# الوضع السريع (> 1000 دورة) يقدّر النعومة بـ 0.8 بدل قياسها. النعومة بين 0 و1 ووزنها 10 نقاط، فالدرجة السريعة
# قد تزيد عن الحقيقية حتى 8 نقاط أو تنقص حتى 2. لذلك لا تُقارن درجة سريعة بأفضل درجة محفوظة (مقيسة بدقة):
# كل مرشّح قد يتفوّق تُعاد درجته بالنعومة الحقيقية قبل المقارنة والحفظ.
FAST_SMOOTHNESS = 0.8
SMOOTH_WEIGHT = 10.0
FAST_MAX_GAIN = SMOOTH_WEIGHT * (1.0 - FAST_SMOOTHNESS)     # أقصى ما قد ترتفعه الدرجة عند القياس الدقيق


def exact_total(fast_total, pcs):
    """الدرجة الدقيقة لمرشّح قُيِّم بالوضع السريع: نستبدل النعومة التقديرية بالمقيسة."""
    return fast_total - SMOOTH_WEIGHT * FAST_SMOOTHNESS + SMOOTH_WEIGHT * float(MJ.smoothness(pcs))


def _mutate_motif_and_score(rng, prior, kind, ref_ready, fast=False):
    """دورة تحسين تطوّري لزخرفة: 50% طفرة حول أفضل الجينات المتعلمة + 50% استكشاف."""
    from dst_ai.design import generative as GEN
    exploit = bool(prior) and (rng.random() < 0.5)
    if kind == 'dot':
        dr = float(np.clip(prior.get('dot_r', 3.0) + rng.normal(0.0, 0.45), 2.0, 4.5)) if exploit else float(rng.uniform(2.1, 4.4))
        genes = {'r_mm': round(dr, 2), 'dot_r': round(dr, 2)}
        target_mm = dr * 2.0
        line = np.array([(-dr, 0.0), (dr, 0.0)])
        segs = GEN.satin(line, lambda t: 2 * dr * math.sqrt(max(0.0, 1.0 - (2 * t - 1) ** 2)), density=0.22)
        pcs = _connect_segs(segs, bridge_mm=8.0, step_mm=1.8)
    elif kind == 'leaf':
        r_mm = float(np.clip(prior.get('r_mm', 15.0) + rng.normal(0.0, 2.0), 10.0, 26.0)) if exploit else float(rng.uniform(12.0, 25.0))
        aspect = float(np.clip(prior.get('aspect', 0.38) + rng.normal(0.0, 0.05), 0.28, 0.48)) if exploit else float(rng.uniform(0.28, 0.48))
        bend = float(np.clip(prior.get('bend', 0.0) + rng.normal(0.0, 0.07), -0.25, 0.25)) if exploit else float(rng.uniform(-0.22, 0.22))
        genes = {'r_mm': round(r_mm, 2), 'aspect': round(aspect, 3), 'bend': round(bend, 3)}
        target_mm = r_mm
        segs = GEN.leaf(r_mm, r_mm * aspect, bend=bend)
        pcs = _connect_segs(segs, bridge_mm=12.0, step_mm=2.5)
    elif kind == 'swirl':
        r_mm = float(np.clip(prior.get('r_mm', 14.0) + rng.normal(0.0, 2.0), 10.0, 24.0)) if exploit else float(rng.uniform(11.0, 22.0))
        turns = float(np.clip(prior.get('turns', 1.35) + rng.normal(0.0, 0.15), 1.0, 1.8)) if exploit else float(rng.uniform(1.05, 1.75))
        genes = {'r_mm': round(r_mm, 2), 'turns': round(turns, 3)}
        target_mm = r_mm * 2.0
        t = np.linspace(0.0, 2.0 * math.pi * turns, 48)
        rad = r_mm * (0.2 + 0.8 * t / t[-1])
        sd = int(rng.choice([-1, 1]))
        stem = np.c_[rad * np.cos(sd * t), rad * np.sin(sd * t)]
        curl = stem * 0.55 + np.array([r_mm * 0.35 * sd, -r_mm * 0.25])
        leaf_seg = GEN.leaf(r_mm * 0.75, r_mm * 0.26, bend=0.15 * sd)
        pcs = MG.clean_pieces([(0, stem), (0, curl)] + [(0, np.asarray(s, float) + (r_mm * 0.1 * sd, r_mm * 0.2)) for s in leaf_seg if len(s) >= 2], min_step=0.25)
    elif kind == 'cluster':
        r_mm = float(np.clip(prior.get('r_mm', 34.0) + rng.normal(0.0, 2.5), 28.0, 42.0)) if exploit else float(rng.uniform(30.0, 40.0))
        petals = int(np.clip(round(prior.get('petals', 6)), 5, 8)) if exploit else int(rng.integers(5, 8))
        genes = {'r_mm': round(r_mm, 2), 'petals': petals}
        target_mm = r_mm * 1.38
        segs = GEN.flower(r_mm * 0.42, petals, rng, layers=2)
        for sgn in (-1.0, 1.0):
            segs += GEN.rot(GEN.flower(r_mm * 0.28, 5, rng, layers=1), 0.0, sgn * r_mm * 0.42, r_mm * 0.18)
            segs += GEN.rot(GEN.leaf(r_mm * 0.44, r_mm * 0.14, bend=0.12 * sgn), sgn * 0.5, sgn * r_mm * 0.28, -r_mm * 0.22)
        raw_arrs = [np.asarray(s, float) for s in segs if len(s) >= 2]
        # ترتيب المسارات بأقرب جار ثم ربط كل بضعة مقاطع لتكوين ~10 قطع قريبة
        ordered = [raw_arrs.pop(0)]
        while raw_arrs:
            end_pt = ordered[-1][-1]
            bi = min(range(len(raw_arrs)), key=lambda idx: min(
                float(np.hypot(*(raw_arrs[idx][0] - end_pt))),
                float(np.hypot(*(raw_arrs[idx][-1] - end_pt))),
            ))
            nxt = raw_arrs.pop(bi)
            if float(np.hypot(*(nxt[-1] - end_pt))) < float(np.hypot(*(nxt[0] - end_pt))):
                nxt = nxt[::-1]
            ordered.append(nxt)
        pcs = _connect_segs(ordered, bridge_mm=1.2, step_mm=1.5, max_step=6.0)
        # إن زاد عدد القطع عن 10 ندمج أقرب زوجين فقط دون محو بقية الانتقالات القصيرة (يحافظ على متوسط gaps)
        while len(pcs) > 12:
            best_k = min(range(len(pcs) - 1), key=lambda idx: float(np.hypot(*(pcs[idx + 1][1][0] - pcs[idx][1][-1]))))
            a_col, a_pts = pcs[best_k]
            _, b_pts = pcs[best_k + 1]
            d_gap = float(math.hypot(b_pts[0, 0] - a_pts[-1, 0], b_pts[0, 1] - a_pts[-1, 1]))
            mid = [a_pts]
            if d_gap > 1.8:
                k_br = max(2, int(math.ceil(d_gap / 1.8)))
                mid.append(np.linspace(a_pts[-1], b_pts[0], k_br + 1)[1:-1])
            mid.append(b_pts)
            pcs[best_k:best_k + 2] = [(a_col, np.vstack(mid))]
    else:
        r_mm = float(np.clip(prior.get('r_mm', 12.0) + rng.normal(0.0, 1.8), 7.5, 17.5)) if exploit else float(rng.uniform(8.0, 16.5))
        petals = int(np.clip(round(prior.get('petals', 6) + rng.integers(-1, 2)), 5, 9)) if exploit else int(rng.integers(5, 9))
        layers = int(np.clip(round(prior.get('layers', 2)), 1, 2)) if exploit else int(rng.integers(1, 3))
        genes = {'r_mm': round(r_mm, 2), 'petals': petals, 'layers': layers}
        target_mm = r_mm * 2.0
        segs = GEN.flower(r_mm, petals, rng, layers=layers)
        pcs = _connect_segs(segs, bridge_mm=10.0, step_mm=2.5)
    sc, _ = MG.score_motif(pcs, target_mm, kind=kind)
    real = MJ.realism(pcs, kind) if ref_ready else 50.0
    sym = MJ.bilateral_symmetry(pcs)
    rad = MJ.radial_symmetry(pcs)
    sm = FAST_SMOOTHNESS if fast else MJ.smoothness(pcs)
    total = 0.38 * sc + 0.37 * real + 15.0 * (0.6 * sym + 0.4 * rad) + SMOOTH_WEIGHT * sm
    return total, sc, real, sym, rad, pcs, genes


def run_cycles(cycles=10000, couture_probes=18, seed=2026, progress_cb=None):
    """
    يشغّل N دورة متتالية من التعلّم الذاتي والتحسين التلقائي:
      - UCB1 Multi-Armed Bandit لاختيار الأزياء الأكثر حاجة للتحسين عبر كل الألبسة الـ 16
      - Evolutionary Hill-Climbing لتعلّم وحفظ أفضل الجينات الزخرفية (learned_priors)
      - تحديث cache/self_improve_state.json و cache/workshop_feedback.jsonl
    """
    t0 = time.time()
    rng = np.random.default_rng(seed)
    st = load_state()
    champs = st.setdefault('champions', {})
    pulls = st.setdefault('garment_pulls', {})
    priors = st.setdefault('learned_priors', {})
    mstats = st.setdefault('motif_stats', {k: {'tested': 0, 'passed': 0, 'best_score': 0.0, 'avg_sym': 0.0} for k in MG.KINDS})

    # المرحلة 1: اختيار القطع بخوارزمية UCB1 Bandit عبر الـ 16 قطعة كوتور
    for _ in range(couture_probes):
        gk = _pick_ucb1_garment(champs, pulls)
        pulls[gk] = int(pulls.get(gk, 0)) + 1
        cand_seed = int(rng.integers(1, 999999))
        sc, info = _score_couture_candidate(gk, 42, cand_seed)
        info['score'] = sc
        lst = champs.setdefault(gk, [])
        if all(x['seed'] != cand_seed for x in lst):
            lst.append(info)
        lst.sort(key=lambda x: (-x['score'], x['trims']))
        champs[gk] = lst[:5]

    # المرحلة 2: N دورة تطوّرية لتحسين الزخارف وحفظ أفضل الجينات المتعلّمة
    ref_ready = os.path.exists(MJ.REF_PATH)
    passed_total = 0
    best_per_kind = {k: (0.0, None) for k in MG.KINDS}

    # إن وُجد motifgen.npz، نختبر أيضاً دفعة حقيقية من النموذج العصبي ونرقّي الناجح منها
    neural_promoted = 0
    if MG.available() and os.path.exists(MG.MODEL_PATH):
        for k in MG.KINDS:
            m = MG.generate(k, size_mm=20, n=4, seed=int(rng.integers(10000)), fresh=True)
            if m and m.get('score', 0) >= 60:
                neural_promoted += 1

    fast_mode = cycles > 1000
    rescored = 0
    improved = {}
    for c in range(1, cycles + 1):
        kind = MG.KINDS[c % len(MG.KINDS)]
        prior = priors.get(kind)
        tot, sc, real, sym, rad, pcs, genes = _mutate_motif_and_score(rng, prior, kind, ref_ready, fast=fast_mode)
        ms = mstats.setdefault(kind, {'tested': 0, 'passed': 0, 'best_score': 0.0, 'avg_sym': 0.0})
        ms['tested'] += 1
        ms['avg_sym'] = round((ms['avg_sym'] * (ms['tested'] - 1) + sym) / ms['tested'], 4)
        ok = (sc >= 60) and (real >= MJ.min_real_for(kind) if ref_ready else True)
        if ok:
            ms['passed'] += 1
            passed_total += 1
        best_known = float((prior or {}).get('best_total', 0.0))
        if fast_mode and ok and tot + FAST_MAX_GAIN > best_known:
            tot = exact_total(tot, pcs)                  # مرشّح قد يتفوّق: درجة دقيقة قبل المقارنة
            rescored += 1
        if ok and tot > best_known:
            priors[kind] = {**genes, 'best_total': round(float(tot), 2)}
            improved[kind] = round(float(tot), 2)
        if tot > ms['best_score']:
            ms['best_score'] = round(tot, 2)
        if tot > best_per_kind[kind][0] and ok:
            best_per_kind[kind] = (tot, pcs)
        if progress_cb and c % 1000 == 0:
            progress_cb(c, cycles, passed_total)

    # حفظ أفضل تقييم تلقائي في ذاكرة الورشة إذا كان ملف التغذية الراجعة متاحاً
    try:
        from dst_ai.engine import production as P
        best_feats = []
        for k, (tot, pcs) in best_per_kind.items():
            if pcs is not None:
                f = MJ.features(pcs)
                if f is not None and np.isfinite(f).all():
                    best_feats.append({'kind': k, 'f': [round(float(v), 4) for v in f]})
        if best_feats:
            os.makedirs(os.path.dirname(P.FEEDBACK_PATH), exist_ok=True)
            rec = {'ts': time.strftime('%Y-%m-%d %H:%M'), 'verdict': 'approve', 'source': 'self_improve',
                   'cycles': cycles, 'motifs': best_feats}
            with open(P.FEEDBACK_PATH, 'a', encoding='utf-8') as f:
                f.write(json.dumps(rec, ensure_ascii=False) + '\n')
            MJ.reload_feedback()
    except Exception:
        pass

    elapsed = round(time.time() - t0, 2)
    st['total_cycles'] = int(st.get('total_cycles', 0)) + int(cycles)
    st['last_run'] = {
        'cycles': int(cycles),
        'elapsed_sec': elapsed,
        'cycles_per_sec': round(cycles / max(elapsed, 1e-3), 1),
        'passed_motifs': passed_total,
        'pass_rate_pct': round(100.0 * passed_total / max(cycles, 1), 1),
        'neural_promoted': neural_promoted,
        'couture_probed': couture_probes,
        'fast_mode': bool(fast_mode),
        'rescored_exact': int(rescored),
        'priors_improved': improved,
    }
    hist = st.setdefault('history', [])
    hist.append(st['last_run'])
    st['history'] = hist[-20:]
    save_state(st)
    return st


def main():
    ap = argparse.ArgumentParser(description='DST_AI Autonomous Self-Improvement Loop')
    ap.add_argument('--cycles', type=int, default=10000)
    ap.add_argument('--probes', type=int, default=18)
    ap.add_argument('--seed', type=int, default=2026)
    a = ap.parse_args()
    res = run_cycles(cycles=a.cycles, couture_probes=a.probes, seed=a.seed)
    print(json.dumps(res['last_run'], ensure_ascii=False, indent=2))
    print('Champions learned:', {k: v[0]['seed'] for k, v in res['champions'].items() if v})


if __name__ == '__main__':
    main()
