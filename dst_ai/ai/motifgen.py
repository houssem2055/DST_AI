# -*- coding: utf-8 -*-
"""
مولّد الزخارف — نموذج صغير (GPT) يتعلم كتابة غرز زخرفة (وردة، ورقة، لفّة...) غرزةً غرزة.

* tokenize / detokenize: تحويل غرز الزخرفة إلى رموز والعكس (نفس الكود في Colab وعلى الجهاز).
* MotifModel: تشغيل النموذج المدرَّب بـ numpy فقط (بدون PyTorch وبدون إنترنت).
* generate(kind, size_mm): يولّد عدة محاولات، يفحص كل واحدة (rules) ويعيد الأفضل بصيغة زخارف المكتبة.

النموذج المدرَّب يوضع في models/motifgen.npz (يُنتجه دفتر training/train_motifgen_colab.ipynb).
"""
import math
import os
import sys

_cand_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if os.path.exists(os.path.join(_cand_root, 'dst_ai', '__init__.py')) and _cand_root not in sys.path:
    sys.path.insert(0, _cand_root)

import numpy as np

UNIT = 0.25                    # مم لكل وحدة
R = 30                         # أقصى إزاحة لكل رمز = 30 وحدة = 7.5 مم (الأطول تُقسَّم)
SIDE = 2 * R + 1
N_DELTA = SIDE * SIDE          # 3721
JUMP, COLOR, EOS, BOS, PAD = N_DELTA, N_DELTA + 1, N_DELTA + 2, N_DELTA + 3, N_DELTA + 4
KINDS = ['flower', 'leaf', 'swirl', 'dot', 'cluster']
KIND0 = N_DELTA + 5
SIZE_EDGES = [6, 10, 15, 20, 28, 38, 50]          # مم (أكبر بُعد)
SIZE0 = KIND0 + len(KINDS)
VOCAB = SIZE0 + len(SIZE_EDGES) + 1               # 3739
try:
    MODEL_DIR = __import__('dst_ai').MODELS
except ImportError:
    MODEL_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'models')
MODEL_PATH = os.path.join(MODEL_DIR, 'motifgen.npz')
BANK_PATH = os.path.join(MODEL_DIR, 'motif_bank.npz')


def size_token(size_mm):
    return SIZE0 + int(np.searchsorted(SIZE_EDGES, size_mm))


def _moves(dx, dy):
    """إزاحة بالوحدات → قائمة رموز (تقسَّم إن تجاوزت 10 مم)."""
    k = max(1, int(math.ceil(max(abs(dx), abs(dy)) / R)))
    out, px, py = [], 0, 0
    for i in range(1, k + 1):
        x, y = int(round(dx * i / k)), int(round(dy * i / k))
        out.append((x - px + R) * SIDE + (y - py + R))
        px, py = x, y
    return out


def tokenize(pieces, kind, size_mm):
    """pieces: [(color_index, Nx2 mm حول المركز)] → قائمة رموز."""
    toks = [BOS, KIND0 + KINDS.index(kind), size_token(size_mm)]
    cur = (0, 0)
    prev_c = pieces[0][0] if pieces else 0
    for c, pts in pieces:
        q = np.round(np.asarray(pts, float) / UNIT).astype(int)
        if c != prev_c:
            toks.append(COLOR)
            prev_c = c
        for t in _moves(q[0, 0] - cur[0], q[0, 1] - cur[1]):
            toks += [JUMP, t]
        d = np.diff(q, axis=0)
        for dx, dy in d:
            if dx == 0 and dy == 0:
                continue
            toks += _moves(dx, dy)
        cur = (q[-1, 0], q[-1, 1])
    toks.append(EOS)
    return toks


def clean_pieces(pieces, min_step=0.25):
    """تنظيف الغرز المكررة والمجهرية (< min_step مم) مع الحفاظ على نقطة البداية والنهاية."""
    out = []
    for c, pts in pieces:
        p = np.asarray(pts, float)
        if len(p) < 2:
            continue
        keep = [p[0]]
        for q in p[1:-1]:
            if math.hypot(q[0] - keep[-1][0], q[1] - keep[-1][1]) >= min_step:
                keep.append(q)
        if math.hypot(p[-1][0] - keep[-1][0], p[-1][1] - keep[-1][1]) >= 1e-4:
            keep.append(p[-1])
        if len(keep) >= 2:
            out.append((c, np.asarray(keep, float)))
    return out


_DELTA_XY = np.stack([(np.arange(N_DELTA) // SIDE - R) * UNIT,
                      (np.arange(N_DELTA) % SIDE - R) * UNIT], axis=1).astype(np.float32)


def detokenize(toks, clean=False):
    """رموز → [(color_index, Nx2 mm)]."""
    pieces, cur, pts, color, jump = [], np.zeros(2), [], 0, False
    for t in toks:
        t = int(t)
        if t in (BOS, PAD) or t >= KIND0:
            continue
        if t == EOS:
            break
        if t == COLOR:
            if len(pts) > 1:
                pieces.append((color, np.array(pts)))
            pts = []
            color += 1
            continue
        if t == JUMP:
            jump = True
            continue
        dx, dy = t // SIDE - R, t % SIDE - R
        cur = cur + (dx * UNIT, dy * UNIT)
        if jump:
            if len(pts) > 1:
                pieces.append((color, np.array(pts)))
            pts = [cur.copy()]
            jump = False
        else:
            if not pts:
                pts = [cur - (dx * UNIT, dy * UNIT)]
            pts.append(cur.copy())
    if len(pts) > 1:
        pieces.append((color, np.array(pts)))
    return clean_pieces(pieces) if clean else pieces


def augment(pieces, rng):
    """تدوير بزاوية عشوائية + عكس + تكبير/تصغير بسيط (للتدريب)."""
    a = rng.uniform(0, 2 * np.pi)
    s = rng.uniform(0.88, 1.12)
    m = np.array([[np.cos(a), -np.sin(a)], [np.sin(a), np.cos(a)]]) * s
    if rng.random() < 0.5:
        m = m @ np.diag([-1, 1])
    return [(c, p @ m.T) for c, p in pieces]


# ----------------------------------------------------------------------------
# تشغيل النموذج بـ numpy (نفس معمارية الدفتر: GPT صغير، pre-LN، GELU، أوزان رأس مربوطة)
# ----------------------------------------------------------------------------
def _ln(x, g, b):
    m = x.mean(-1, keepdims=True)
    v = ((x - m) ** 2).mean(-1, keepdims=True)
    return (x - m) / np.sqrt(v + 1e-5) * g + b


def _gelu(x):
    return 0.5 * x * (1 + np.tanh(0.7978845608 * (x + 0.044715 * x ** 3)))


class MotifModel:
    def __init__(self, path=MODEL_PATH):
        z = np.load(path)
        self.w = {k: z[k].astype(np.float32) for k in z.files if k != 'config'}
        cfg = z['config'].tolist()
        self.n_layer, self.n_head, self.n_ctx = int(cfg[0]), int(cfg[1]), int(cfg[2])
        self.d = self.w['wte'].shape[1]
        self.head = np.ascontiguousarray(self.w['wte'].T)

    def sample(self, prompt, n=4, temperature=0.9, top_k=40, top_p=0.92, max_new=2000, rng=None,
               safe_zone=None, origin=(0.0, 0.0), min_new=None):
        """يولّد n تسلسلات معاً (دفعة واحدة) مع ذاكرة K/V + حماية القفزات + أخذ عينات متجهي سريع + قيد الفصالة."""
        rng = rng or np.random.default_rng()
        w, H, d = self.w, self.n_head, self.d
        hd = d // H
        L = self.n_layer
        T = min(len(prompt) + max_new, self.n_ctx)
        if min_new is None:
            if max_new >= 40 and temperature > 1e-2 and top_k != 1 and len(prompt) >= 2 and KIND0 <= prompt[1] < SIZE0:
                kind_name = KINDS[int(prompt[1]) - KIND0]
                min_new = {'dot': 6, 'flower': 24, 'leaf': 24, 'swirl': 24, 'cluster': 32}.get(kind_name, 16)
            else:
                min_new = 0
        ZERO_TOK = R * SIDE + R
        K = np.zeros((L, n, H, T, hd), np.float32)
        V = np.zeros((L, n, H, T, hd), np.float32)
        seqs = [list(prompt) for _ in range(n)]
        done = np.zeros(n, bool)
        cur_xy = np.tile(np.asarray(origin, np.float32), (n, 1))
        prev_tok = np.full(n, -1, np.int32)
        zone_fn = getattr(safe_zone, 'contains_points', safe_zone) if safe_zone is not None else None
        pos = 0
        steps_gen = 0
        feed = np.array([prompt] * n)                 # (n, t)
        while pos < T:
            t = feed.shape[1]
            x = w['wte'][feed] + w['wpe'][pos:pos + t]
            for l in range(L):
                p = 'h%d.' % l
                h = _ln(x, w[p + 'ln1.g'], w[p + 'ln1.b'])
                qkv = h @ w[p + 'attn.w'] + w[p + 'attn.b']
                q, k, v = np.split(qkv, 3, axis=-1)
                q = q.reshape(n, t, H, hd).transpose(0, 2, 1, 3)
                K[l, :, :, pos:pos + t] = k.reshape(n, t, H, hd).transpose(0, 2, 1, 3)
                V[l, :, :, pos:pos + t] = v.reshape(n, t, H, hd).transpose(0, 2, 1, 3)
                kk, vv = K[l, :, :, :pos + t], V[l, :, :, :pos + t]
                att = q @ kk.transpose(0, 1, 3, 2) / math.sqrt(hd)
                if t > 1:
                    mask = np.triu(np.ones((t, pos + t), bool), k=pos + 1)
                    att = np.where(mask, -1e9, att)
                att = np.exp(att - att.max(-1, keepdims=True))
                att /= att.sum(-1, keepdims=True)
                y = (att @ vv).transpose(0, 2, 1, 3).reshape(n, t, d)
                x = x + y @ w[p + 'proj.w'] + w[p + 'proj.b']
                h = _ln(x, w[p + 'ln2.g'], w[p + 'ln2.b'])
                x = x + _gelu(h @ w[p + 'fc.w'] + w[p + 'fc.b']) @ w[p + 'out.w'] + w[p + 'out.b']
            x = _ln(x[:, -1], w['lnf.g'], w['lnf.b'])
            logits = x @ self.head / max(temperature, 1e-3)
            logits[:, BOS] = -1e9
            logits[:, PAD] = -1e9
            logits[:, KIND0:] = -1e9
            logits[prev_tok == JUMP, JUMP] = -1e9
            logits[prev_tok != JUMP, ZERO_TOK] = -1e9
            forced_eos = np.zeros(n, dtype=bool)
            if zone_fn is not None:
                for i in range(n):
                    if not done[i]:
                        inside = zone_fn(cur_xy[i] + _DELTA_XY)
                        if inside.any():
                            logits[i, :N_DELTA] = np.where(inside, logits[i, :N_DELTA], -1e9)
                        else:
                            logits[i, :N_DELTA] = -1e9
                            logits[i, EOS] = 0.0
                            forced_eos[i] = True
            if steps_gen < min_new:
                logits[~forced_eos, EOS] = -1e9
            pos += t
            steps_gen += 1
            if top_k:
                kth = np.partition(logits, -top_k, axis=-1)[:, -top_k][:, None]
                logits = np.where(logits < kth, -1e9, logits)
            pr = np.exp(logits - logits.max(-1, keepdims=True))
            pr /= np.maximum(pr.sum(-1, keepdims=True), 1e-12)
            if top_p and 0.0 < top_p < 1.0:
                order = np.argsort(-pr, axis=-1)
                sorted_pr = np.take_along_axis(pr, order, axis=-1)
                csum = np.cumsum(sorted_pr, axis=-1)
                keep = (csum - sorted_pr) < top_p
                keep[:, 0] = True
                sorted_pr = np.where(keep, sorted_pr, 0.0)
                pr = np.zeros_like(pr)
                np.put_along_axis(pr, order, sorted_pr, axis=-1)
                s = pr.sum(axis=-1, keepdims=True)
                pr = np.divide(pr, np.maximum(s, 1e-12))
            u = rng.random((n, 1))
            nxt = (np.cumsum(pr, axis=-1) < u).sum(axis=-1).clip(0, VOCAB - 1)
            for i in range(n):
                if not done[i]:
                    tok = int(nxt[i])
                    seqs[i].append(tok)
                    prev_tok[i] = tok
                    if tok < N_DELTA:
                        cur_xy[i] += _DELTA_XY[tok]
                    done[i] = tok == EOS
            if done.all():
                break
            feed = nxt[:, None]
        return seqs


def score_motif(pieces, size_mm, kind=None):
    """فحص زخرفة مولَّدة: صلاحية للماكينة + حجم قريب من المطلوب + شكل متماسك. يعيد (score, reason)."""
    if not pieces:
        return 0, 'empty'
    pts = np.vstack([p for _, p in pieces])
    n = len(pts)
    min_pts = 6 if kind == 'dot' else 20
    if n < min_pts:
        return 0, 'too few stitches'
    seg = np.concatenate([np.hypot(*np.diff(p, axis=0).T) for _, p in pieces])
    short = float((seg < 0.3).mean())
    longs = float((seg > 7.5).mean())
    span = float(max(np.ptp(pts[:, 0]), np.ptp(pts[:, 1])))
    min_span = 1.2 if kind == 'dot' else 2.0
    if span < min_span:
        return 0, 'collapsed'
    ratio = span / max(size_mm, 1)
    s = 100.0
    s -= 300 * max(0.0, short - 0.02)
    s -= 400 * longs
    s -= 60 * abs(math.log(ratio))
    s -= 4 * max(0, len(pieces) - 6)
    return s, 'ok' if s >= 60 else 'weak'


# ----------------------------------------------------------------------------
# بنك الزخارف: زخارف مولَّدة مسبقاً (في Colab على كرت الشاشة) ومفحوصة ← استعمال فوري
# ----------------------------------------------------------------------------
def save_bank(path, motifs):
    """motifs: [(kind, pieces, score)]"""
    coords, poff, pcol, moff, kinds, scores = [], [0], [], [0], [], []
    for k, pcs, sc in motifs:
        for c, p in pcs:
            coords.append(np.asarray(p, np.float32))
            poff.append(poff[-1] + len(p))
            pcol.append(c)
        moff.append(len(pcol))
        kinds.append(KINDS.index(k))
        scores.append(sc)
    np.savez_compressed(path, coords=np.vstack(coords), piece_off=np.array(poff), piece_col=np.array(pcol, np.int16),
                        motif_off=np.array(moff), kind=np.array(kinds, np.int8), score=np.array(scores, np.float32))


_bank = None
_model = None


def _load_bank():
    global _bank
    if _bank is None:
        _bank = {k: [] for k in KINDS}
        if os.path.exists(BANK_PATH):
            z = np.load(BANK_PATH)
            co, po, pc, mo = z['coords'], z['piece_off'], z['piece_col'], z['motif_off']
            try:
                from dst_ai.ai import motif_judge as MJ
            except ImportError:
                import motif_judge as MJ
            dropped = 0
            for i, k in enumerate(z['kind']):
                pcs = [(int(pc[j]), co[po[j]:po[j + 1]].astype(np.float64)) for j in range(mo[i], mo[i + 1])]
                kind = KINDS[int(k)]
                if not MJ.acceptable(pcs, kind):     # حَكَم الشكل: لا تشبه زخارف المكتبة ← لا تُستعمل
                    dropped += 1
                    continue
                _bank[kind].append(_as_motif(pcs, kind, float(z['score'][i])))
            _bank['_dropped'] = dropped
    return _bank


def _load_model():
    global _model
    if _model is None and os.path.exists(MODEL_PATH):
        _model = MotifModel()
    return _model


def available():
    return os.path.exists(BANK_PATH) or os.path.exists(MODEL_PATH)


def _as_motif(pcs, kind, score):
    pts = np.vstack([p for _, p in pcs])
    c = (pts.min(0) + pts.max(0)) / 2
    w, h = np.ptp(pts[:, 0]), np.ptp(pts[:, 1])
    return {'pieces': [(ci, p - c) for ci, p in pcs], 'w': float(w), 'h': float(h), 'n': int(len(pts)), 'kind': kind,
            'clean': True, 'fill': 0.5, 'cx': 0.0, 'cy': 0.0, 'generated': True, 'score': round(score)}


def bank_stats():
    """إحصاءات بنك الزخارف وحالة النموذج العصبي للعرض والتشخيص."""
    b = _load_bank()
    return {
        'available': available(),
        'model_exists': os.path.exists(MODEL_PATH),
        'bank_exists': os.path.exists(BANK_PATH),
        'counts': {k: len(b.get(k, [])) for k in KINDS},
        'dropped': int(b.get('_dropped', 0)),
    }


NATIVE_SIZE_RANGE = {
    'dot': (3.5, 9.5),
    'flower': (12.0, 32.0),
    'leaf': (10.0, 34.0),
    'swirl': (12.0, 42.0),
    'cluster': (58.0, 95.0),
}
MAX_NEW_BY_KIND = {
    'dot': 120,
    'leaf': 280,
    'swirl': 280,
    'flower': 400,
    'cluster': 650,
}


def _scale_pieces_to_size(pieces, target_mm, max_step=6.5):
    """تغيير حجم الزخرفة للمقاس المطلوب مع تقسيم الغرز الطويلة وحذف المجهرية لحماية الماكينة."""
    if not pieces or not target_mm or target_mm <= 0:
        return pieces
    pts = np.vstack([p for _, p in pieces])
    c = (pts.min(0) + pts.max(0)) / 2.0
    span = float(max(np.ptp(pts[:, 0]), np.ptp(pts[:, 1]), 1e-3))
    if 0.65 * target_mm <= span <= 1.55 * target_mm:
        return pieces
    scale = float(target_mm) / span
    out = []
    for col, arr in pieces:
        p = (np.asarray(arr, float) - c) * scale
        sub = [p[0]]
        for q in p[1:]:
            d = float(math.hypot(q[0] - sub[-1][0], q[1] - sub[-1][1]))
            if d > max_step:
                k = int(math.ceil(d / max_step))
                prev = sub[-1]
                for step_i in range(1, k):
                    sub.append(prev + (q - prev) * (step_i / k))
            sub.append(q)
        out.append((col, np.asarray(sub, float)))
    return clean_pieces(out, min_step=0.22)


def generate(kind='flower', size_mm=20, n=4, seed=None, temperature=0.75, fresh=False,
             safe_zone=None, origin=(0.0, 0.0)):
    """زخرفة جديدة بصيغة زخارف المكتبة: من البنك (فوري) أو من النموذج بترتيب الحَكَم الإدراكي."""
    rng = np.random.default_rng(seed)
    bank = _load_bank().get(kind) or []
    if bank and not fresh and safe_zone is None:
        fit = [m for m in bank if 0.6 * size_mm <= max(m['w'], m['h']) <= 1.6 * size_mm] or bank
        m = fit[int(rng.integers(len(fit)))]
        pcs = _scale_pieces_to_size([(c, p.copy()) for c, p in m['pieces']], size_mm)
        return _as_motif(pcs, kind, m.get('score', 80))
    model = _load_model()
    try:
        from dst_ai.ai import motif_judge as MJ
    except ImportError:
        import motif_judge as MJ
    lo, hi = NATIVE_SIZE_RANGE.get(kind, (10.0, 35.0))
    gen_mm = float(size_mm) if safe_zone is not None else float(np.clip(size_mm, lo, hi))
    best = None
    if model is not None:
        prompt = [BOS, KIND0 + KINDS.index(kind), size_token(gen_mm)]
        rounds = [
            (float(temperature), max(int(n), 6)),
            (max(0.55, float(temperature) * 0.85), max(int(n), 8)),
            (min(0.95, float(temperature) * 1.12), max(int(n), 8)),
        ]
        max_toks = MAX_NEW_BY_KIND.get(kind, 450)
        for temp_r, batch_r in rounds:
            for toks in model.sample(prompt, n=batch_r, temperature=temp_r, max_new=max_toks,
                                     rng=rng, safe_zone=safe_zone, origin=origin):
                pcs = detokenize(toks, clean=True)
                q = MJ.composite_quality(pcs, kind, gen_mm)
                sc = q['total'] if q['acceptable'] else 0.0
                if sc > 0 and (best is None or sc > best[0]):
                    best = (sc, pcs)
            if best is not None:
                break
    if (best is None or best[0] <= 0) and safe_zone is None and bank:
        m = bank[int(rng.integers(len(bank)))]
        aug_pcs = augment(m['pieces'], rng)
        best = (float(m.get('score', 75.0)), aug_pcs)
    if not best or best[0] <= 0:
        return None
    best_pcs = best[1]
    if safe_zone is None and size_mm:
        best_pcs = _scale_pieces_to_size(best_pcs, float(size_mm))
    return _as_motif(best_pcs, kind, best[0])
