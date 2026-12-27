# -*- coding: utf-8 -*-
"""اختبارات الترقية الكاملة لأنظمة الذكاء الاصطناعي (Visual RAG، MotifJudge الإدراكي، MotifGen المتجهي،
UCB1 Bandit للتعلّم الذاتي، Brain v2 + تعدد الوسائط، دفاتر التدريب، و CLI/MCP).

    python tests/test_ai_upgrade.py
"""
import json
import os
import subprocess
import sys
import tempfile
import time

import numpy as np
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8')

results = []
TMP = tempfile.mkdtemp(prefix='dst_aiup_')


def check(name, cond, info=''):
    results.append((name, bool(cond)))
    print(('✔' if cond else '✘'), name, info, flush=True)


def _sample_photo():
    p = os.path.join(TMP, 'sample_garment.png')
    if not os.path.exists(p):
        rgb = np.full((220, 220, 3), 24, np.uint8)
        yy, xx = np.ogrid[:220, :220]
        ring = ((xx - 110) ** 2 + (yy - 110) ** 2 <= 65 ** 2) & ~((xx - 110) ** 2 + (yy - 110) ** 2 <= 28 ** 2)
        rgb[ring] = [212, 175, 55]
        Image.fromarray(rgb).save(p)
    return p


def test_visual_retriever():
    from dst_ai.ai import retriever as RET
    from dst_ai.design import couture as CT

    t0 = time.time()
    ret = RET.VisualDesignRetriever()
    elapsed = time.time() - t0
    st = ret.status()
    pat, _ = CT.karakou_jacket_new(size=42, seed=42)
    g_pat = RET.pattern_grid24(pat)
    rgb = np.asarray(Image.open(_sample_photo()))
    g_img = RET.image_grid24(rgb)

    hits_p = ret.search_by_pattern(pat, top_k=5, family='karakou')
    hits_i = ret.search_by_image(rgb, top_k=5)
    hits_s = ret.search_by_spec(family='karakou', piece='neck', technique='fetla', width_mm=360, top_k=5)
    ok_sims = all(0.0 <= h['similarity'] <= 1.001 for h in (hits_p + hits_i + hits_s))
    check('VisualDesignRetriever: تحميل <1.5ث وبحث بصري/هيكلي بدقة 0..1',
          elapsed < 1.5 and st['ready'] and g_pat.shape == (24, 24) and g_pat.dtype == np.float32
          and g_img.shape == (24, 24) and g_img.dtype == np.float32 and len(hits_p) == 5 and len(hits_i) == 5
          and len(hits_s) == 5 and ok_sims,
          'load=%.3fs indexed=%d top_pat=%.3f top_img=%.3f' % (
              elapsed, st['indexed_designs'], hits_p[0]['similarity'], hits_i[0]['similarity']))


def test_judge_and_motifgen():
    from dst_ai.ai import motif_judge as MJ, motifgen as MG

    rng = np.random.default_rng(7)
    z = np.load(os.path.join(ROOT, 'training', 'motif_data', 'motifs.npz'))
    i0 = int(np.where(z['kind'] == 0)[0][0])
    po, pc, mo, co = z['piece_off'], z['piece_col'], z['motif_off'], z['coords']
    clean_pcs = [(int(pc[j]), co[po[j]:po[j + 1]].astype(np.float64)) for j in range(mo[i0], mo[i0 + 1])]
    sz_mm = float(z['size'][i0].max())
    scribble = [(0, np.cumsum(rng.normal(0, 1.5, (100, 2)), axis=0))]

    q_clean = MJ.composite_quality(clean_pcs, 'flower', size_mm=sz_mm)
    q_bad = MJ.composite_quality(scribble, 'flower', size_mm=sz_mm)
    top = MJ.select_diverse_top([clean_pcs, clean_pcs, scribble], 'flower', k=3, size_mm=sz_mm)
    check('motif_judge الإدراكي: smoothness + composite_quality + select_diverse_top',
          q_clean['acceptable'] and not q_bad['acceptable'] and q_clean['total'] > q_bad['total']
          and 0.0 <= MJ.smoothness(clean_pcs) <= 1.0 and len(top) == 1,
          'clean=%.1f bad=%.1f diverse=%d' % (q_clean['total'], q_bad['total'], len(top)))

    bs = MG.bank_stats()
    sample_ok = True
    sample_info = 'no_model'
    if os.path.exists(MG.MODEL_PATH):
        model = MG.MotifModel()
        prompt = [MG.BOS, MG.KIND0 + MG.KINDS.index('flower'), MG.size_token(20)]
        t0 = time.time()
        seqs = model.sample(prompt, n=2, temperature=0.8, top_k=40, top_p=0.92, max_new=80, rng=np.random.default_rng(11))
        dt = time.time() - t0
        consec_jumps = sum(
            1 for sq in seqs for a, b in zip(sq, sq[1:]) if a == MG.JUMP and b == MG.JUMP
        )
        sample_ok = all(len(sq) >= 24 for sq in seqs) and consec_jumps == 0
        sample_info = 'lens=%s time=%.2fs consec_jumps=%d' % ([len(s) for s in seqs], dt, consec_jumps)
    check('motifgen المتجهي: sample() دون انهيار طول أو قفزات متتالية + bank_stats()',
          isinstance(bs.get('counts'), dict) and sample_ok, sample_info)

    fresh_ok = {}
    for k in MG.KINDS:
        m = MG.generate(k, size_mm=20.0, n=4, seed=42, fresh=True)
        fresh_ok[k] = (m is not None and m.get('n', 0) >= 6 and m.get('score', 0) >= 45)
    r_st = subprocess.run([sys.executable, 'dst_ai/ai/motif_judge.py', 'selftest'],
                          cwd=ROOT, capture_output=True, text=True, encoding='utf-8', timeout=180)
    check('motifgen.generate(fresh=True) ينجح لجميع الأنواع الـ 5 + motif_judge selftest يعمل مباشرة',
          all(fresh_ok.values()) and r_st.returncode == 0,
          'kinds=%s rc=%d' % (fresh_ok, r_st.returncode))


class _IsolatedState:
    """يشغّل التعلّم الذاتي على نسخة من cache/self_improve_state.json (وملف تقييم الورشة) في مجلد مؤقت:
    الاختبار لا يغيّر الجينات الحقيقية التي يستعملها البرنامج ولا يضيف دورات وهمية لسجلها."""

    def __init__(self, tag):
        self.tag = tag

    def __enter__(self):
        import shutil
        from dst_ai.ai import self_improve as SI
        from dst_ai.engine import production as P
        from dst_ai.design import generative as GEN
        self.SI, self.P, self.GEN = SI, P, GEN
        self.real_state, self.real_fb = SI.STATE_PATH, P.FEEDBACK_PATH
        d = os.path.join(TMP, 'si_' + self.tag)
        os.makedirs(d, exist_ok=True)
        self.state = os.path.join(d, 'self_improve_state.json')
        self.fb = os.path.join(d, 'workshop_feedback.jsonl')
        if os.path.exists(self.real_state):
            shutil.copyfile(self.real_state, self.state)
        if os.path.exists(self.real_fb):
            shutil.copyfile(self.real_fb, self.fb)
        SI.STATE_PATH, P.FEEDBACK_PATH = self.state, self.fb
        GEN._PRIORS_CACHE = None
        return self

    def __exit__(self, *exc):
        self.SI.STATE_PATH, self.P.FEEDBACK_PATH = self.real_state, self.real_fb
        self.GEN._PRIORS_CACHE = None
        return False


def _file_sig(path):
    import hashlib
    if not os.path.exists(path):
        return None
    with open(path, 'rb') as fh:
        return hashlib.md5(fh.read()).hexdigest()


def test_self_improve_v2():
    from dst_ai.ai import self_improve as SI
    real_sig = _file_sig(SI.STATE_PATH)
    with _IsolatedState('v2'):
        st = SI.run_cycles(cycles=250, couture_probes=16, seed=2026)
        champs = st.get('champions', {})
        priors = st.get('learned_priors', {})
        check('self_improve v2: UCB1 يغطي الـ 16 قطعة كوتور ويحفظ الجينات للأنواع الـ 5',
              len(champs) >= 16 and len(priors) >= 5 and bool(SI.learned_prior('flower')) and bool(SI.learned_prior('cluster')),
              'champions=%d priors=%s' % (len(champs), sorted(priors.keys())))
    check('self_improve v2: الاختبار لا يغيّر ملف الحالة الحقيقي (cache/self_improve_state.json)',
          _file_sig(SI.STATE_PATH) == real_sig)


# حدود الطفرة في self_improve._mutate_motif_and_score: كل جين محفوظ يجب أن يبقى داخلها
PRIOR_RANGES = {
    'flower': {'r_mm': (7.5, 17.5), 'petals': (5, 9), 'layers': (1, 2)},
    'leaf': {'r_mm': (10.0, 26.0), 'aspect': (0.28, 0.48), 'bend': (-0.25, 0.25)},
    'swirl': {'r_mm': (10.0, 24.0), 'turns': (1.0, 1.8)},
    'dot': {'r_mm': (2.0, 4.5), 'dot_r': (2.0, 4.5)},
    'cluster': {'r_mm': (28.0, 42.0), 'petals': (5, 8)},
}


def test_priors_valid():
    """الجينات المتعلّمة الحالية (بعد التحديث) سليمة: كل الأنواع الخمسة، كل جين داخل حدوده، ودرجة موجبة."""
    from dst_ai.ai import self_improve as SI, motifgen as MG
    st = SI.load_state()
    pri = st.get('learned_priors', {})
    bad = []
    for kind in MG.KINDS:
        p = pri.get(kind)
        if not p:
            bad.append((kind, 'missing'))
            continue
        for g, (lo, hi) in PRIOR_RANGES.get(kind, {}).items():
            v = p.get(g)
            if v is None or not (lo - 1e-6 <= float(v) <= hi + 1e-6):
                bad.append((kind, g, v))
        bt = p.get('best_total')
        if bt is None or not np.isfinite(bt) or bt <= 0:
            bad.append((kind, 'best_total', bt))
    check('learned_priors: الأنواع الخمسة موجودة وكل جين داخل حدود الطفرة', not bad,
          str(bad) if bad else ', '.join('%s=%.1f' % (k, pri[k]['best_total']) for k in MG.KINDS))
    last = st.get('last_run') or {}
    check('learned_priors: آخر تحديث مسجّل (دورات، نسبة نجاح، سجل)',
          last.get('cycles', 0) > 0 and 0 <= last.get('pass_rate_pct', -1) <= 100 and len(st.get('history', [])) >= 1
          and st.get('total_cycles', 0) >= last.get('cycles', 0), str(last))


def test_priors_refresh_semantics():
    """تحديث الجينات: لا تنخفض أبداً، العدادات تزيد بالضبط، نفس البذرة = نفس النتيجة، والحالة تُحفظ."""
    from dst_ai.ai import self_improve as SI, motifgen as MG
    runs = []
    for tag in ('a', 'b'):
        with _IsolatedState('refresh_' + tag) as iso:
            before = SI.load_state()
            b_pri = {k: float((before.get('learned_priors', {}).get(k) or {}).get('best_total', 0.0)) for k in MG.KINDS}
            b_cyc, b_hist = int(before.get('total_cycles', 0)), len(before.get('history', []))
            st = SI.run_cycles(cycles=40, couture_probes=0, seed=777)
            after = SI.load_state()
            runs.append((b_pri, b_cyc, b_hist, st, after, iso))
    b_pri, b_cyc, b_hist, st, after, iso = runs[0]
    a_pri = {k: float((after.get('learned_priors', {}).get(k) or {}).get('best_total', 0.0)) for k in MG.KINDS}
    drops = {k: (b_pri[k], a_pri[k]) for k in MG.KINDS if a_pri[k] + 1e-9 < b_pri[k]}
    check('تحديث الجينات: best_total لا ينخفض لأي نوع', not drops, str(drops or a_pri))
    check('تحديث الجينات: total_cycles +40 والسجل محفوظ على القرص (حد 20)',
          after.get('total_cycles') == b_cyc + 40 and len(after.get('history', [])) == min(20, b_hist + 1)
          and st.get('total_cycles') == after.get('total_cycles') and (after.get('last_run') or {}).get('cycles') == 40,
          'cycles %d→%s hist %d→%d' % (b_cyc, after.get('total_cycles'), b_hist, len(after.get('history', []))))
    p1, p2 = runs[0][4].get('learned_priors'), runs[1][4].get('learned_priors')
    check('تحديث الجينات: نفس البذرة ونفس الحالة = نفس الجينات (قابل للتكرار)', p1 == p2)
    with open(iso.fb, encoding='utf-8') as fh:
        last_fb = [json.loads(l) for l in fh if l.strip()][-1]
    check('تحديث الجينات: أفضل زخرفة لكل نوع تُسجَّل في تقييم الورشة كمقبولة',
          last_fb.get('source') == 'self_improve' and last_fb.get('verdict') == 'approve' and len(last_fb.get('motifs', [])) >= 1,
          '%d زخرفة' % len(last_fb.get('motifs', [])))


def test_fast_mode_exact_rescoring():
    """الوضع السريع (> 1000 دورة): المرشّح الذي قد يتفوّق تُعاد درجته بالنعومة الحقيقية، فالدرجة المحفوظة دقيقة
    ويمكن لتشغيل طويل أن يتجاوز أفضل درجة محفوظة (قبل الإصلاح: 10,000 دورة حسّنت نوعاً واحداً من 5)."""
    from dst_ai.ai import self_improve as SI, motif_judge as MJ, motifgen as MG
    ref_ready = os.path.exists(MJ.REF_PATH)
    diffs = []
    for kind in MG.KINDS:
        prior = SI.learned_prior(kind)
        for sd in (3, 11):
            full = SI._mutate_motif_and_score(np.random.default_rng(sd), prior, kind, ref_ready, fast=False)
            fast = SI._mutate_motif_and_score(np.random.default_rng(sd), prior, kind, ref_ready, fast=True)
            diffs.append(abs(SI.exact_total(fast[0], fast[5]) - full[0]))
    check('الوضع السريع: exact_total يساوي درجة الوضع الكامل لنفس الزخرفة', max(diffs) < 1e-6,
          'أكبر فرق %.2e على %d زخرفة' % (max(diffs), len(diffs)))

    with _IsolatedState('fast') as iso:
        st = SI.load_state()
        for k in MG.KINDS:                       # أفضل درجات منخفضة عمداً: كل نوع يجب أن يتحسّن
            st['learned_priors'].setdefault(k, {})['best_total'] = 1.0
        SI.save_state(st)
        passed0 = {k: (st.get('motif_stats', {}).get(k) or {}).get('passed', 0) for k in MG.KINDS}
        t0 = time.time()
        res = SI.run_cycles(cycles=1001, couture_probes=0, seed=31)
        dt = time.time() - t0
        last = res['last_run']
        pri = res['learned_priors']
        # كل نوع نجحت له زخرفة واحدة على الأقل في هذا التشغيل يجب أن يتحسّن (الورقة قد لا تنجح أي منها:
        # واقعيتها حول الجينات الحالية 2–5 والحد 10 — مشكلة منفصلة عن الوضع السريع)
        had_pass = {k for k in MG.KINDS if res['motif_stats'][k]['passed'] > passed0[k]}
        imp = set(last.get('priors_improved', {}))
        ok = (last.get('fast_mode') and last.get('rescored_exact', 0) > 0 and len(had_pass) >= 3 and had_pass <= imp
              and all(1.0 < pri[k]['best_total'] <= 100.0 for k in imp))
        check('الوضع السريع: تشغيل طويل يتجاوز الدرجات المحفوظة ويحفظ درجات دقيقة', ok,
              'أُعيد تقييم %s · نجح %s · تحسّن %s · %.0f ث' % (last.get('rescored_exact'), sorted(had_pass), sorted(imp), dt))


def test_generative_follows_priors():
    """generative.motif يستعمل الجينات المتعلّمة: وردة 5 بتلات وطبقة واحدة تظهر أكثر بكثير حين تكون هي المتعلّمة."""
    import random as _r
    from dst_ai.design import generative as GEN

    def share(prior):
        GEN._PRIORS_CACHE = {'flower': prior} if prior else {}
        hits = 0
        for sd in range(80):
            segs = GEN.motif('flower', 20.0, _r.Random(sd))
            hits += len(segs) == 5 * 2 + len(GEN.dot(min(3.0, max(0.9, 10.0 * 0.24))))
        return hits / 80.0
    try:
        with_p = share({'r_mm': 10.0, 'petals': 5, 'layers': 1, 'best_total': 99.0})
        without = share(None)
    finally:
        GEN._PRIORS_CACHE = None
    check('generative.motif يتبع الجينات المتعلّمة (وردة 5 بتلات/طبقة واحدة)', with_p >= 0.4 and with_p > without + 0.2,
          'مع الجينات %.0f%% · بدونها %.0f%%' % (with_p * 100, without * 100))


def test_brain_v2_and_photo_ai():
    from dst_ai.ai import brain

    rep = brain.ai_report()
    rep_ok = all(k in rep for k in ('planner', 'motifgen', 'self_improve', 'retriever')) and rep['retriever']['indexed_designs'] > 0

    prompts = [
        'قندورة عنابية جديد كلياً',
        'ملحفة شاوية جديد كلياً',
        'لباس تارقي جديد كلياً',
        'كم كاراكو جديد كلياً',
    ]
    outs = []
    for pr in prompts:
        pat, summary, name, info = brain.make(pr, lib=None, seed=None, use_llm=False, auto_refine=True, max_tries=2)
        outs.append((pr, pat is not None and pat.stitch_count() >= 1500, info.get('ai_attempts', 0)))
    routing_ok = all(ok for _, ok, _ in outs)

    img_p = _sample_photo()
    p_ct, s_ct, _, i_ct = brain.make_from_photo(img_p, text='مقاس 42', mode='couture')
    p_dg, s_dg, _, i_dg = brain.make_from_photo(img_p, mode='digitize', width_cm=8.0)
    photo_ok = (
        p_ct is not None and p_ct.stitch_count() >= 3000 and len(i_ct.get('similar_designs', [])) >= 1
        and p_dg is not None and p_dg.stitch_count() >= 300 and i_dg['fidelity']['fidelity_pct'] >= 75.0
    )

    sugg = brain.suggest_prompts('كاراكو')
    sugg_ok = isinstance(sugg, list) and len(sugg) >= 1 and any('كاراكو' in s for s in sugg)
    vars3 = brain.make_variations('سترة كاراكو جديد كلياً', lib=None, count=3, use_llm=False)
    scores = [v.get('score', 0) for v in vars3]
    seeds = {v.get('info', {}).get('seed') for v in vars3}
    vars_ok = (
        len(vars3) == 3
        and all(v.get('pattern') is not None and v['pattern'].stitch_count() >= 1500 for v in vars3)
        and scores == sorted(scores, reverse=True)
        and len(seeds) == 3 and None not in seeds
    )
    _, rep_opt = brain.repair_and_optimize(p_ct, fabric='velvet')
    rep_opt_ok = rep_opt.get('ok') and rep_opt.get('verdict', {}).get('score', 0) >= 60
    check('brain v2: ai_report + تغطية الكوتور الجديد + Critic loop + make_from_photo + variations + repair',
          rep_ok and routing_ok and photo_ok and sugg_ok and vars_ok and rep_opt_ok,
          str([(p, a) for p, _, a in outs]) + ' | dig_fid=%.1f%% | vars=%s' % (
              i_dg['fidelity']['fidelity_pct'], [round(s, 1) for s in scores]))


def test_notebooks_cli_and_mcp():
    from dst_ai.cli import mcp_server as MCP

    nbs = ['train_all_kaggle.ipynb', 'train_all_colab.ipynb', 'train_vision_kaggle.ipynb']
    nb_ok = True
    for n in nbs:
        nb = json.load(open(os.path.join(ROOT, 'training', n), encoding='utf-8'))
        if not nb.get('cells') or len(nb['cells']) < 8:
            nb_ok = False
    check('دفاتر التدريب (Kaggle / Colab / Vision Qwen2.5-VL) صالحة ومكتملة', nb_ok, str(nbs))

    names = {t['name'] for t in MCP.tools_list()}
    mcp_ok = {'ai_status', 'find_similar', 'design_from_photo'}.issubset(names)

    r1 = subprocess.run([sys.executable, 'dst_cli.py', 'ai-status'], cwd=ROOT, capture_output=True, text=True, encoding='utf-8', timeout=30)
    j1 = json.loads(r1.stdout)
    img_p = _sample_photo()
    r2 = subprocess.run([sys.executable, 'dst_cli.py', 'similar', img_p, '--top', '3'], cwd=ROOT, capture_output=True, text=True, encoding='utf-8', timeout=30)
    j2 = json.loads(r2.stdout)
    sp_dst = os.path.join(TMP, 'smart_photo_out.dst')
    r3 = subprocess.run([sys.executable, 'dst_cli.py', 'smart-photo', img_p, '--mode', 'couture', '-o', sp_dst],
                        cwd=ROOT, capture_output=True, text=True, encoding='utf-8', timeout=60)
    j3 = json.loads(r3.stdout)
    r4 = subprocess.run([sys.executable, '-u', 'dst_cli.py', 'ai-test'], cwd=ROOT, capture_output=True, text=True, encoding='utf-8', timeout=180)
    j4 = json.loads(r4.stdout)
    p_qch, _, _, _ = __import__('dst_ai.ai.brain', fromlist=['make_from_photo']).make_from_photo(img_p, text='قشابية مقاس 42', mode='couture')
    check('CLI (ai-status / similar / smart-photo / ai-test) و MCP تعمل بنسبة 100%',
          mcp_ok and j1.get('ok') and j2.get('ok') and j2.get('count') == 3 and j3.get('ok') and os.path.exists(sp_dst)
          and r4.returncode == 0 and j4.get('ok') and p_qch is not None and p_qch.stitch_count() >= 1000,
          str((j2.get('count'), j3.get('stitches'), j4.get('checks', {}).get('nlu_passed'), sorted({'ai_status', 'find_similar', 'design_from_photo'}))))


def main():
    test_visual_retriever()
    test_judge_and_motifgen()
    test_self_improve_v2()
    test_priors_valid()
    test_priors_refresh_semantics()
    test_fast_mode_exact_rescoring()
    test_generative_follows_priors()
    test_brain_v2_and_photo_ai()
    test_notebooks_cli_and_mcp()
    ok = sum(1 for _, c in results if c)
    print('\n%d/%d نجحت' % (ok, len(results)))
    sys.exit(0 if ok == len(results) else 1)


if __name__ == '__main__':
    main()
