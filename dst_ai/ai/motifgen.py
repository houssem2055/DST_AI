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
MODEL_DIR = __import__('dst_ai').MODELS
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
               safe_zone=None, origin=(0.0, 0.0)):
        """يولّد n تسلسلات معاً (دفعة واحدة) مع ذاكرة K/V + حماية القفزات المتتالية + قيد الفصالة (safe_zone)."""
        rng = rng or np.random.default_rng()
        w, H, d = self.w, self.n_head, self.d
        hd = d // H
        L = self.n_layer
        T = min(len(prompt) + max_new, self.n_ctx)
        K = np.zeros((L, n, H, T, hd), np.float32)
        V = np.zeros((L, n, H, T, hd), np.float32)
        seqs = [list(prompt) for _ in range(n)]
        done = np.zeros(n, bool)
        cur_xy = np.tile(np.asarray(origin, np.float32), (n, 1))
        prev_tok = np.full(n, -1, np.int32)
        zone_fn = getattr(safe_zone, 'contains_points', safe_zone) if safe_zone is not None else None
        pos = 0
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
            logits[:, BOS] = logits[:, PAD] = -1e9
            logits[:, KIND0:] = -1e9
            # منع تكرار JUMP مرتين متتاليتين (قفزات فارغة)
            for i in range(n):
                if prev_tok[i] == JUMP:
                    logits[i, JUMP] = -1e9
                if zone_fn is not None and not done[i]:
                    inside = zone_fn(cur_xy[i] + _DELTA_XY)
                    if inside.any():
                        logits[i, :N_DELTA] = np.where(inside, logits[i, :N_DELTA], -1e9)
                    else:
                        logits[i, :N_DELTA] = -1e9
                        logits[i, EOS] = 0.0
            pos += t
            if top_k:
                kth = np.partition(logits, -top_k, axis=-1)[:, -top_k][:, None]
                logits = np.where(logits < kth, -1e9, logits)
            pr = np.exp(logits - logits.max(-1, keepdims=True))
            pr /= pr.sum(-1, keepdims=True)
            if top_p and 0.0 < top_p < 1.0:
                for i in range(n):
                    order = np.argsort(pr[i])[::-1]
                    csum = np.cumsum(pr[i, order])
                    cut = int(np.searchsorted(csum, top_p)) + 1
                    pr[i, order[cut:]] = 0.0
                    s = pr[i].sum()
                    if s > 0:
                        pr[i] /= s
            nxt = np.array([rng.choice(VOCAB, p=pr[i]) for i in range(n)])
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


def score_motif(pieces, size_mm):
    """فحص زخرفة مولَّدة: صلاحية للماكينة + حجم قريب من المطلوب + شكل متماسك. يعيد (score, reason)."""
    if not pieces:
        return 0, 'empty'
    pts = np.vstack([p for _, p in pieces])
    n = len(pts)
    if n < 20:
        return 0, 'too few stitches'
    seg = np.concatenate([np.hypot(*np.diff(p, axis=0).T) for _, p in pieces])
    short = float((seg < 0.3).mean())
    longs = float((seg > 7.5).mean())
    span = float(max(np.ptp(pts[:, 0]), np.ptp(pts[:, 1])))
    if span < 2:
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
            from dst_ai.ai import motif_judge as MJ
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


def generate(kind='flower', size_mm=20, n=4, seed=None, temperature=0.75, fresh=False,
             safe_zone=None, origin=(0.0, 0.0)):
    """زخرفة جديدة بصيغة زخارف المكتبة: من البنك (فوري) أو من النموذج (بطيء على المعالج). None إن لم يتوفر."""
    rng = np.random.default_rng(seed)
    bank = _load_bank().get(kind) or []
    if bank and not fresh and safe_zone is None:
        fit = [m for m in bank if 0.6 * size_mm <= max(m['w'], m['h']) <= 1.6 * size_mm] or bank
        m = fit[int(rng.integers(len(fit)))]
        return dict(m, pieces=[(c, p.copy()) for c, p in m['pieces']])
    model = _load_model()
    if model is None:
        return None
    prompt = [BOS, KIND0 + KINDS.index(kind), size_token(size_mm)]
    best = None
    from dst_ai.ai import motif_judge as MJ
    for toks in model.sample(prompt, n=n, temperature=temperature, rng=rng, safe_zone=safe_zone, origin=origin):
        pcs = detokenize(toks, clean=True)
        sc, _ = score_motif(pcs, size_mm)
        if sc >= 60 and not MJ.acceptable(pcs, kind):
            sc = 0                                   # صالحة للماكينة لكن شكلها غريب عن زخارفك
        if best is None or sc > best[0]:
            best = (sc, pcs)
    if not best or best[0] < 60:
        return None
    return _as_motif(best[1], kind, best[0])
