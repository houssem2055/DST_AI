"""حَكَم الشكل للزخارف المولَّدة: هل تشبه زخرفة حقيقية من مكتبتك من نفس النوع؟

score_motif في motifgen.py يفحص صلاحية الماكينة والحجم فقط، فيعطي خربشة 91/100.
هنا نصف كل زخرفة بخصائص شكلية لا تتأثر بالدوران والحجم (نسبة الساتان، فوضى الاتجاهات، التغطية،
عدد القطع، الاستطالة...)، ونقارنها بأقرب 10 زخارف حقيقية من نفس النوع (k-NN).
المرجع: مسافات زخارف المكتبة نفسها (مع إخفاء كل زخرفة عن نفسها) ← الدرجة = النسبة المئوية.
درجة 100 = تشبه زخارفك تماماً، أقل من PASS = مرفوضة.

    python motif_judge.py filter <bank.npz> [-o <out.npz>]   # تنقية بنك Colab قبل وضعه في models/
    python motif_judge.py selftest                            # زخارف حقيقية ضد خربشات مصطنعة
"""
import math
import os
import sys

_cand_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if os.path.exists(os.path.join(_cand_root, 'dst_ai', '__init__.py')) and _cand_root not in sys.path:
    sys.path.insert(0, _cand_root)

import numpy as np

try:
    from dst_ai import ROOT as HERE  # noqa: E402
except ImportError:
    HERE = os.path.dirname(os.path.abspath(__file__))
REF_PATH = os.path.join(HERE, 'cache', 'motif_ref.npz')
KINDS = ['flower', 'leaf', 'swirl', 'dot', 'cluster']
K_NN = 10
NAMES = ['log_n', 'satin', 'stitch_len', 'log_pieces', 'cover', 'aspect', 'path', 'dir_entropy',
         'main_piece', 'gaps', 'turn']


def features(pieces):
    """pieces: [(color, Nx2 array)] بالمم. يعيد متجه خصائص (لا يتأثر بالدوران ولا بالحجم)."""
    ps = [np.asarray(p, float) for _, p in pieces if len(p) >= 2]
    if not ps:
        return None
    P = np.vstack(ps)
    n = len(P)
    c = P - P.mean(0)
    ev, evec = np.linalg.eigh(np.cov(c.T) + 1e-9 * np.eye(2))
    size = max(float(np.ptp(P[:, 0])), float(np.ptp(P[:, 1])), 1e-3)
    D = [np.diff(p, axis=0) for p in ps]
    D = np.vstack([d for d in D if len(d)])
    L = np.hypot(D[:, 0], D[:, 1])
    ok = L > 1e-6
    D, L = D[ok], L[ok]
    if len(L) < 3:
        return None
    u = D / L[:, None]
    cosn = (u[1:] * u[:-1]).sum(1)
    satin = float((cosn < -0.5).mean())                  # ذهاب وإياب = ساتان
    turn = float(np.mean(np.arccos(np.clip(cosn[cosn >= -0.5], -1, 1)))) if (cosn >= -0.5).any() else 0.0
    ang = np.mod(np.arctan2(D[:, 1], D[:, 0]), math.pi)
    h, _ = np.histogram(ang, bins=12, range=(0, math.pi), weights=L)
    h = h / max(h.sum(), 1e-9)
    ent = float(-(h[h > 0] * np.log(h[h > 0])).sum() / math.log(12))   # 1 = اتجاهات في كل مكان
    # تغطية: نسبة خلايا الشبكة (16×16 داخل الإطار) التي تمر بها الغرز
    g = 16
    q = ((P - P.min(0)) / size * (g - 1e-6)).astype(int)
    cover = len(np.unique(q[:, 0] * g + q[:, 1])) / float(g * g)
    lens = np.array([len(p) for p in ps], float)
    gaps = [np.hypot(*(ps[i + 1][0] - ps[i][-1])) for i in range(len(ps) - 1)]
    return np.array([
        math.log(n),
        satin,
        float(np.median(L)) / size,
        math.log(len(ps)),
        cover,
        0.5 * math.log(max(ev[1], 1e-9) / max(ev[0], 1e-9)),
        float(L.sum()) / size,
        ent,
        float(lens.max() / lens.sum()),
        float(np.mean(gaps)) / size if gaps else 0.0,
        turn,
    ])


def _library_motifs():
    from dst_ai.data import library as L
    from dst_ai import library_root
    return L.Library(library_root()).build().motifs


def build_reference(motifs=None, per_kind=3000, seed=0):
    motifs = motifs if motifs is not None else _library_motifs()
    rng = np.random.default_rng(seed)
    out = {}
    for k in KINDS:
        ms = [m for m in motifs if m['kind'] == k]
        if len(ms) > per_kind:
            ms = [ms[i] for i in rng.choice(len(ms), per_kind, replace=False)]
        F = [features(m['pieces']) for m in ms]
        F = np.array([f for f in F if f is not None and np.isfinite(f).all()])
        mu, sd = F.mean(0), F.std(0) + 1e-6
        Z = (F - mu) / sd
        # مسافة كل زخرفة حقيقية إلى أقرب جيرانها (بدون نفسها) = توزيع «الطبيعي»
        d = np.sqrt(((Z[:, None, :] - Z[None, :, :]) ** 2).sum(-1))
        np.fill_diagonal(d, np.inf)
        self_d = np.sort(d, 1)[:, :K_NN].mean(1)
        out[k + '_Z'], out[k + '_mu'], out[k + '_sd'], out[k + '_self'] = Z, mu, sd, np.sort(self_d)
    os.makedirs(os.path.dirname(REF_PATH), exist_ok=True)
    np.savez_compressed(REF_PATH, **out)
    return out


_ref = None


def _reference():
    global _ref
    if _ref is None:
        alt = os.path.join(HERE, 'motif_ref.npz')          # في Colab: الملف المرفوع بجانب السكربت
        path = REF_PATH if os.path.exists(REF_PATH) else alt
        _ref = dict(np.load(path)) if os.path.exists(path) else build_reference()
    return _ref


def realism(pieces, kind):
    """0–100: نسبة زخارف المكتبة الحقيقية (من نفس النوع) التي تبعد عن جيرانها أكثر من هذه الزخرفة.
    زخرفة عادية من مكتبتك ≈ 50، غريبة جداً ≈ 0."""
    ref = _reference()
    if kind + '_Z' not in ref:
        return 0.0
    f = features(pieces)
    if f is None or not np.isfinite(f).all():
        return 0.0
    z = (f - ref[kind + '_mu']) / ref[kind + '_sd']
    d = np.sqrt(((ref[kind + '_Z'] - z) ** 2).sum(1))
    d = d[d > 1e-9]                     # زخرفة من المرجع نفسه لا تُقارن بنفسها
    dk = float(np.sort(d)[:K_NN].mean())
    self_d = ref[kind + '_self']
    return 100.0 * (1.0 - np.searchsorted(self_d, dk) / len(self_d))


MIN_REAL = 10      # الحد الافتراضي: أقل من هذا = أغرب من 90% من زخارفك الحقيقية ← مرفوضة
# عتبة مخصصة لكل نوع: الورود والعناقيد أكثر تنوعاً هندسياً فعتبتها أخف قليلاً لرفع التغطية في البنك
MIN_REAL_BY_KIND = {'flower': 6.0, 'cluster': 6.0, 'leaf': 10.0, 'swirl': 10.0, 'dot': 10.0}


def min_real_for(kind):
    return MIN_REAL_BY_KIND.get(kind, MIN_REAL)


def bilateral_symmetry(pieces, bins=17):
    """0–1: درجة التناظر المحوري للزخرفة حول محورها الرئيسي (بعد محاذاة PCA)."""
    ps = [np.asarray(p, float) for _, p in pieces if len(p) >= 2]
    if not ps:
        return 0.0
    P = np.vstack(ps)
    c = P - P.mean(0)
    _, evec = np.linalg.eigh(np.cov(c.T) + 1e-9 * np.eye(2))
    R = c @ evec
    half = max(float(np.abs(R[:, 0]).max()), float(np.abs(R[:, 1]).max()), 1e-3)
    mid = (bins - 1) / 2.0
    qx = np.clip(np.round(R[:, 0] / half * mid + mid).astype(int), 0, bins - 1)
    qy = np.clip(np.round(R[:, 1] / half * mid + mid).astype(int), 0, bins - 1)
    grid = np.zeros((bins, bins), float)
    grid[qx, qy] = 1.0
    sym_x = float((grid * grid[::-1, :]).sum() / max(grid.sum(), 1.0))
    sym_y = float((grid * grid[:, ::-1]).sum() / max(grid.sum(), 1.0))
    return max(sym_x, sym_y)


def radial_symmetry(pieces, sectors=8):
    """0–1: توازن توزيع الغرز حول المركز (مفيد لتمييز الوردة عن الخربشة الأحادية الجانب)."""
    ps = [np.asarray(p, float) for _, p in pieces if len(p) >= 2]
    if not ps:
        return 0.0
    P = np.vstack(ps)
    c = P - P.mean(0)
    ang = np.mod(np.arctan2(c[:, 1], c[:, 0]), 2 * math.pi)
    h, _ = np.histogram(ang, bins=sectors, range=(0, 2 * math.pi))
    h = h / max(h.sum(), 1e-9)
    return float(-(h[h > 0] * np.log(h[h > 0])).sum() / math.log(sectors))


def diagnose(pieces, kind):
    """تقرير تشخيصي للزخرفة: الدرجة، التناظر، وأكثر 3 خصائص شذوذاً (z-score) عن مكتبتك."""
    ref = _reference()
    f = features(pieces)
    if f is None or not np.isfinite(f).all() or kind + '_mu' not in ref:
        return {'realism': 0.0, 'threshold': min_real_for(kind), 'ok': False, 'outliers': []}
    z = (f - ref[kind + '_mu']) / ref[kind + '_sd']
    r = realism(pieces, kind)
    th = min_real_for(kind)
    outliers = sorted([(NAMES[i], round(float(z[i]), 2)) for i in range(len(NAMES))], key=lambda t: -abs(t[1]))[:3]
    return {
        'realism': round(float(r), 1),
        'threshold': float(th),
        'ok': bool(r + workshop_bias(pieces, kind) >= th),
        'bilateral_sym': round(float(bilateral_symmetry(pieces)), 2),
        'radial_sym': round(float(radial_symmetry(pieces)), 2),
        'outliers': outliers,
    }


_fb = None


def workshop_bias(pieces, kind):
    """تعديل من ذوق الورشة (cache/workshop_feedback.jsonl): +15 لزخرفة أقرب للمقبول، −15 للأقرب للمرفوض.
    0 بلا تقييمات. لا يغيّر realism (التدريب والتنقية لا يتأثران)."""
    global _fb
    if _fb is None:
        _fb = {}
        try:
            try:
                from dst_ai.engine import production as P
            except ImportError:
                P = None
            if P is not None:
                for r in P.feedback():
                    for m in r.get('motifs', []):
                        _fb.setdefault(m['kind'], []).append((1.0 if r['verdict'] == 'approve' else -1.0, np.array(m['f'])))
        except Exception:
            _fb = {}
    items = _fb.get(kind)
    if not items:
        return 0.0
    ref = _reference()
    f = features(pieces)
    if f is None or not np.isfinite(f).all() or kind + '_sd' not in ref:
        return 0.0
    sd = ref[kind + '_sd']
    d = [(np.sqrt((((f - g) / sd) ** 2).sum()), v) for v, g in items]
    dist, v = min(d, key=lambda t: t[0])
    return 15.0 * v * math.exp(-dist / 2.0)


def reload_feedback():
    global _fb
    _fb = None


def acceptable(pieces, kind):
    return realism(pieces, kind) + workshop_bias(pieces, kind) >= min_real_for(kind)


def smoothness(pieces):
    """0–1: نعومة انتظام الغرز وتدفّق المنحنيات (يميز الزخرفة النظيفة عن الخربشة العشوائية)."""
    ps = [np.asarray(p, float) for _, p in pieces if len(p) >= 2]
    if not ps:
        return 0.0
    Ds = [np.diff(p, axis=0) for p in ps]
    D = np.vstack([d for d in Ds if len(d)])
    L = np.hypot(D[:, 0], D[:, 1])
    ok = L > 1e-6
    D, L = D[ok], L[ok]
    if len(L) < 3:
        return 0.5
    step_cv = float(np.std(L) / max(float(np.mean(L)), 1e-6))
    step_reg = float(np.clip(1.0 - step_cv * 0.6, 0.0, 1.0))
    u = D / L[:, None]
    cosn = (u[1:] * u[:-1]).sum(1)
    # الساتان المتناوب (cos < -0.5) مقبول بشرط انتظامه؛ نكافئ الانسيابية في الخطوط الجارية ونعاقب الفوضى العشوائية
    non_satin = cosn[cosn >= -0.5]
    if len(non_satin) >= 2:
        flow_reg = float(np.clip(np.mean((non_satin + 1.0) * 0.5), 0.0, 1.0))
    else:
        flow_reg = 0.85
    return round(float(np.clip(0.5 * step_reg + 0.5 * flow_reg, 0.0, 1.0)), 4)


def composite_quality(pieces, kind, size_mm=20.0):
    """تقييم إدراكي شامل للزخرفة: الماكينة + الواقعية + ذوق الورشة + التناظر + النعومة."""
    try:
        from dst_ai.ai import motifgen as MG
    except ImportError:
        import motifgen as MG
    sc, reason = MG.score_motif(pieces, size_mm, kind=kind)
    if sc <= 0:
        return {
            'total': 0.0, 'machine': 0.0, 'realism': 0.0, 'workshop_bias': 0.0,
            'symmetry': 0.0, 'smoothness': 0.0, 'acceptable': False, 'reason': reason,
        }
    alt_ref = os.path.join(HERE, 'motif_ref.npz')
    has_ref = os.path.exists(REF_PATH) or os.path.exists(alt_ref) or (_ref is not None)
    r = float(realism(pieces, kind)) if has_ref else 50.0
    wb = float(workshop_bias(pieces, kind)) if has_ref else 0.0
    bs = float(bilateral_symmetry(pieces))
    rs = float(radial_symmetry(pieces))
    sm = float(smoothness(pieces))
    if kind in ('flower', 'dot'):
        sym_q = 0.65 * rs + 0.35 * bs
    elif kind in ('leaf', 'cluster'):
        sym_q = 0.75 * bs + 0.25 * rs
    else:
        sym_q = 0.5 * sm + 0.5 * max(bs, rs)
    ok = (sc >= 60) and ((r + wb) >= min_real_for(kind))
    adj_real = min(100.0, max(0.0, r + wb))
    total = round((0.38 * float(sc) + 0.37 * adj_real + 15.0 * sym_q + 10.0 * sm) * (1.0 if ok else 0.5), 2)
    return {
        'total': total,
        'machine': round(float(sc), 1),
        'realism': round(r, 1),
        'workshop_bias': round(wb, 2),
        'symmetry': round(sym_q, 3),
        'smoothness': round(sm, 3),
        'acceptable': bool(ok),
        'reason': reason,
    }


def _motif_grid12(pieces, bins=12):
    ps = [np.asarray(p, float) for _, p in pieces if len(p) >= 2]
    g = np.zeros((bins, bins), dtype=bool)
    if not ps:
        return g
    P = np.vstack(ps)
    c = P - P.mean(0)
    span = max(float(np.ptp(c[:, 0])), float(np.ptp(c[:, 1])), 1e-3)
    qx = np.clip(np.floor((c[:, 0] / span + 0.5) * (bins - 1e-6)).astype(int), 0, bins - 1)
    qy = np.clip(np.floor((c[:, 1] / span + 0.5) * (bins - 1e-6)).astype(int), 0, bins - 1)
    g[qx, qy] = True
    return g


def select_diverse_top(candidates, kind, k=10, size_mm=20.0, max_iou=0.85):
    """ينتقي أفضل K زخرفة متقبلة ومتنوعة شكلياً مع استبعاد المتشابهات (IoU > max_iou)."""
    scored = []
    for pcs in candidates:
        q = composite_quality(pcs, kind, size_mm=size_mm)
        if q['acceptable']:
            scored.append((q['total'], pcs, q))
    scored.sort(key=lambda t: -t[0])
    chosen = []
    grids = []
    for _, pcs, q in scored:
        g = _motif_grid12(pcs)
        dup = False
        for pg in grids:
            inter = float((g & pg).sum())
            union = float((g | pg).sum())
            if union > 0 and (inter / union) > max_iou:
                dup = True
                break
        if not dup:
            chosen.append((pcs, q))
            grids.append(g)
            if len(chosen) >= int(k):
                break
    return chosen


# ----------------------------------------------------------------------------
def _scribble(rng, kind):
    """زخارف مصطنعة سيئة تشبه ما ظهر في Colab: خربشة، تهشير عشوائي، خطوط متفرقة."""
    t = rng.integers(3)
    if t == 0:          # خربشة دوائر متداخلة
        s = np.cumsum(rng.normal(0, 1.2, (rng.integers(60, 200), 2)), 0)
        return [(1, s)]
    if t == 1:          # تهشير بخطوط طويلة متوازية متقطعة (مثل dot 13)
        a = rng.uniform(0, math.pi)
        out = []
        for i in range(rng.integers(6, 14)):
            o = np.array([math.cos(a + 1.57), math.sin(a + 1.57)]) * i * 1.5
            L = rng.uniform(8, 20)
            p = np.array([o, o + L * np.array([math.cos(a), math.sin(a)])])
            out.append((1, np.vstack([p[0] + (p[1] - p[0]) * x for x in np.linspace(0, 1, 6)])))
        return out
    out = []             # خطوط منحنية متفرقة بلا علاقة
    for i in range(rng.integers(3, 7)):
        st = rng.uniform(-10, 10, 2)
        ang = np.cumsum(rng.normal(0, 0.25, 15))
        out.append((1, st + np.cumsum(np.c_[np.cos(ang), np.sin(ang)] * 1.2, 0)))
    return out


def selftest():
    motifs = _library_motifs()
    rng = np.random.default_rng(1)
    build_reference(motifs, seed=0)
    for k in KINDS:
        ms = [m for m in motifs if m['kind'] == k]
        real = [realism(ms[i]['pieces'], k) for i in rng.choice(len(ms), min(200, len(ms)), replace=False)]
        fake = [realism(_scribble(rng, k), k) for _ in range(200)]
        print('%-8s real pass %3.0f%%  median %3.0f | scribbles pass %3.0f%%  median %3.0f' % (
            k, 100 * np.mean(np.array(real) >= MIN_REAL), np.median(real),
            100 * np.mean(np.array(fake) >= MIN_REAL), np.median(fake)))


def filter_bank(src, dst=None):
    try:
        from dst_ai.ai import motifgen as MG
    except ImportError:
        import motifgen as MG
    z = np.load(src)
    co, po, pc, mo = z['coords'], z['piece_off'], z['piece_col'], z['motif_off']
    keep, stats = [], {k: [0, 0] for k in KINDS}
    for i, ki in enumerate(z['kind']):
        k = KINDS[int(ki)]
        pcs = [(int(pc[j]), co[po[j]:po[j + 1]].astype(np.float64)) for j in range(mo[i], mo[i + 1])]
        r = realism(pcs, k)
        stats[k][1] += 1
        if r >= min_real_for(k):
            stats[k][0] += 1
            keep.append((k, pcs, min(float(z['score'][i]), r)))
    dst = dst or src.replace('.npz', '_filtered.npz')
    if keep:
        MG.save_bank(dst, keep)
    for k, (a, b) in stats.items():
        print('%-8s kept %5d / %5d' % (k, a, b))
    print('-> %s' % dst)
    return dst


if __name__ == '__main__':
    if len(sys.argv) > 1 and sys.argv[1] == 'selftest':
        selftest()
    elif len(sys.argv) > 2 and sys.argv[1] == 'filter':
        out = sys.argv[sys.argv.index('-o') + 1] if '-o' in sys.argv else None
        filter_bank(sys.argv[2], out)
    else:
        print(__doc__)
