# -*- coding: utf-8 -*-
"""يبني training/train_motifgen_colab.ipynb — تدريب مولّد الزخارف (GPT صغير على الغرز) في Google Colab."""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
cells = []


def md(s):
    cells.append({'cell_type': 'markdown', 'metadata': {}, 'source': s.strip('\n')})


def code(s):
    cells.append({'cell_type': 'code', 'metadata': {}, 'execution_count': None, 'outputs': [], 'source': s.strip('\n')})


md('''
# DST_AI — motif generator (trained on your effective designs)

A small GPT (~6M parameters) learns to write the stitches of a motif (flower, leaf, swirl, pearl, cluster)
one stitch at a time, from the motifs extracted from **your** effective designs.

**Before you start:** `Runtime → Change runtime type → T4 GPU`. Time: ~40–60 min.

Upload four files from `DST_AI`: `training/motif_data/motifs.npz`, `motifgen.py`, `motif_judge.py` and `cache/motif_ref.npz`.
At the end you download `motifgen.npz` (the model) and `motif_bank.npz` (thousands of checked generated motifs)
and put both in `DST_AI/models/`.
''')
code('''
# Settings
N_LAYER, N_HEAD, N_EMBD, N_CTX = 6, 8, 256, 2048
BATCH, LR, MAX_ITERS, EVAL_EVERY = 24, 8e-4, 8000, 500
BANK_PER_KIND = 600          # زخارف مولَّدة مسبقاً لكل نوع (بنك الاستعمال الفوري)
import torch; print(torch.cuda.get_device_name(0) if torch.cuda.is_available() else "NO GPU — change runtime type!")
''')
code('''
# 1) Upload motifs.npz and motifgen.py
import os
from google.colab import files
while not all(os.path.exists(f) for f in ("motifs.npz", "motifgen.py", "motif_judge.py", "motif_ref.npz")):
    files.upload()
import numpy as np, motifgen as M
z = np.load("motifs.npz")
coords, poff, pcol, moff, kind, size, src = (z[k] for k in ["coords", "piece_off", "piece_col", "motif_off", "kind", "size", "src"])
def motif(i):
    out = []
    for p in range(moff[i], moff[i + 1]):
        out.append((int(pcol[p]), coords[poff[p]:poff[p + 1]].astype(np.float64)))
    return out
N = len(kind)
print(N, "motifs", {M.KINDS[k]: int((kind == k).sum()) for k in range(len(M.KINDS))})
# validation = motifs from 5% of the designs (never seen in training)
rng = np.random.default_rng(0)
val_src = set(rng.choice(np.unique(src), max(1, len(np.unique(src)) // 20), replace=False).tolist())
is_val = np.array([s in val_src for s in src])
train_idx, val_idx = np.where(~is_val)[0], np.where(is_val)[0]
lens = np.array([len(M.tokenize(motif(i), M.KINDS[kind[i]], float(size[i].max()))) for i in range(N)])
print("train", len(train_idx), "val", len(val_idx), "tokens median", int(np.median(lens)), "p95", int(np.percentile(lens, 95)))
train_idx = train_idx[lens[train_idx] <= N_CTX]; val_idx = val_idx[lens[val_idx] <= N_CTX]
''')
code('''
# 2) Model (the same architecture is run with numpy inside DST_AI)
import math, torch, torch.nn as nn, torch.nn.functional as F
class Block(nn.Module):
    def __init__(s):
        super().__init__()
        s.ln1, s.ln2 = nn.LayerNorm(N_EMBD), nn.LayerNorm(N_EMBD)
        s.attn, s.proj = nn.Linear(N_EMBD, 3 * N_EMBD), nn.Linear(N_EMBD, N_EMBD)
        s.fc, s.out = nn.Linear(N_EMBD, 4 * N_EMBD), nn.Linear(4 * N_EMBD, N_EMBD)
        s.gelu = nn.GELU(approximate="tanh")
    def forward(s, x):
        B, T, C = x.shape
        q, k, v = s.attn(s.ln1(x)).split(C, dim=2)
        q, k, v = [a.view(B, T, N_HEAD, C // N_HEAD).transpose(1, 2) for a in (q, k, v)]
        y = F.scaled_dot_product_attention(q, k, v, is_causal=True).transpose(1, 2).reshape(B, T, C)
        x = x + s.proj(y)
        return x + s.out(s.gelu(s.fc(s.ln2(x))))
class GPT(nn.Module):
    def __init__(s):
        super().__init__()
        s.wte, s.wpe = nn.Embedding(M.VOCAB, N_EMBD), nn.Embedding(N_CTX, N_EMBD)
        s.h = nn.ModuleList([Block() for _ in range(N_LAYER)]); s.lnf = nn.LayerNorm(N_EMBD)
        s.apply(lambda m: nn.init.normal_(m.weight, 0, 0.02) if isinstance(m, (nn.Linear, nn.Embedding)) else None)
    def forward(s, idx):
        x = s.wte(idx) + s.wpe(torch.arange(idx.shape[1], device=idx.device))
        for b in s.h: x = b(x)
        return s.lnf(x) @ s.wte.weight.T
dev = "cuda"
model = GPT().to(dev)
print(sum(p.numel() for p in model.parameters()) / 1e6, "M params")
''')
code('''
# 3) Train (augmented: random rotation, mirror, ±12% scale every time a motif is used)
# balanced by kind: flowers are only ~9% of the library and clusters ~1%, so pick each kind with a fixed share
KIND_SHARE = {"flower": 0.30, "leaf": 0.22, "swirl": 0.25, "dot": 0.15, "cluster": 0.08}
def kind_probs(idx_pool):
    cnt = np.bincount(kind[idx_pool], minlength=len(M.KINDS)).astype(float)
    share = np.array([KIND_SHARE[k] if cnt[j] else 0.0 for j, k in enumerate(M.KINDS)])
    w = share[kind[idx_pool]] / np.maximum(cnt[kind[idx_pool]], 1)
    return w / w.sum()
train_p = kind_probs(train_idx)
print("training share per kind:", {k: round(float(train_p[kind[train_idx] == j].sum()), 2) for j, k in enumerate(M.KINDS)})
def batch(idx_pool, aug=True, p=None):
    seqs = []
    for i in rng.choice(idx_pool, BATCH, p=p):
        pcs = motif(i)
        if aug: pcs = M.augment(pcs, rng)
        t = M.tokenize(pcs, M.KINDS[kind[i]], float(size[i].max()))[:N_CTX + 1]
        seqs.append(t)
    T = max(len(s) for s in seqs)
    x = np.full((BATCH, T), M.PAD); x[:] = M.PAD
    for j, s in enumerate(seqs): x[j, :len(s)] = s
    x = torch.tensor(x, device=dev)
    return x[:, :-1], x[:, 1:]
opt = torch.optim.AdamW(model.parameters(), lr=LR, betas=(0.9, 0.95), weight_decay=0.1)
sched = torch.optim.lr_scheduler.OneCycleLR(opt, LR, total_steps=MAX_ITERS, pct_start=0.05)
scaler = torch.cuda.amp.GradScaler()
def loss_of(x, y):
    with torch.autocast("cuda", dtype=torch.float16):
        lg = model(x)
    return F.cross_entropy(lg.float().reshape(-1, M.VOCAB), y.reshape(-1), ignore_index=M.PAD)
best = 1e9
for it in range(1, MAX_ITERS + 1):
    model.train(); x, y = batch(train_idx, p=train_p)
    loss = loss_of(x, y)
    opt.zero_grad(set_to_none=True); scaler.scale(loss).backward()
    scaler.unscale_(opt); torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
    scaler.step(opt); scaler.update(); sched.step()
    if it % EVAL_EVERY == 0 or it == MAX_ITERS:
        model.eval()
        with torch.no_grad():
            vl = float(np.mean([loss_of(*batch(val_idx, aug=False)).item() for _ in range(20)]))
        print("step %d  train %.3f  val %.3f" % (it, loss.item(), vl), flush=True)
        if vl < best:
            best = vl; torch.save(model.state_dict(), "best.pt")
model.load_state_dict(torch.load("best.pt"))
''')
code('''
# 4) Look at generated motifs (gray = jumps; each colour = one thread colour)
import matplotlib.pyplot as plt
import motif_judge as MJ
@torch.no_grad()
def gen(k, size_mm, temp=0.75, top_k=40, max_new=1500):
    model.eval()
    x = torch.tensor([[M.BOS, M.KIND0 + M.KINDS.index(k), M.size_token(size_mm)]], device=dev)
    for _ in range(max_new):
        lg = model(x[:, -N_CTX:])[:, -1].float() / temp
        lg[:, [M.BOS, M.PAD]] = -1e9; lg[:, M.KIND0:] = -1e9
        v, _ = torch.topk(lg, top_k); lg[lg < v[:, [-1]]] = -1e9
        t = torch.multinomial(F.softmax(lg, -1), 1)
        x = torch.cat([x, t], 1)
        if t.item() == M.EOS: break
    return M.detokenize(x[0].tolist())
fig, axs = plt.subplots(3, 5, figsize=(15, 9))
for j, k in enumerate(M.KINDS):
    for r in range(3):
        pcs = gen(k, [8, 20, 30][r] if k != "dot" else 6); sc, why = M.score_motif(pcs, 20)
        real = MJ.realism(pcs, k)       # حَكَم الشكل: هل تشبه زخارف مكتبتك؟ (أقل من 10 = مرفوضة)
        ax = axs[r, j]; ax.set_aspect("equal"); ax.axis("off")
        ax.set_title("%s  machine %d  shape %d%s" % (k, sc, real, "" if real >= MJ.MIN_REAL else "  REJECTED"), fontsize=8)
        for c, p in pcs: ax.plot(p[:, 0], p[:, 1], lw=0.5, color=["#b8860b", "#8b0000", "#1f4e79", "#2e7d32"][c % 4])
plt.show()
''')
code('''
# 5) Motif bank: generate many motifs on the GPU, keep only those that pass the checks
@torch.no_grad()
def gen_batch(k, size_mm, B=64, temp=0.75, top_k=40, max_new=1600):
    model.eval()
    x = torch.tensor([[M.BOS, M.KIND0 + M.KINDS.index(k), M.size_token(size_mm)]] * B, device=dev)
    done = torch.zeros(B, dtype=torch.bool, device=dev)
    for _ in range(max_new):
        with torch.autocast("cuda", dtype=torch.float16):
            lg = model(x[:, -N_CTX:])[:, -1].float() / temp
        lg[:, [M.BOS, M.PAD]] = -1e9; lg[:, M.KIND0:] = -1e9
        v, _ = torch.topk(lg, top_k); lg[lg < v[:, [-1]]] = -1e9
        t = torch.multinomial(F.softmax(lg, -1), 1)[:, 0]
        t[done] = M.PAD
        x = torch.cat([x, t[:, None]], 1); done |= t == M.EOS
        if done.all(): break
    return [M.detokenize(r) for r in x.tolist()]
SIZES = {"flower": [10, 15, 20, 28, 38], "leaf": [10, 15, 20, 28], "swirl": [15, 20, 28, 38], "dot": [4, 6, 8], "cluster": [50, 60]}
bank = []
for k in M.KINDS:
    got, tries, shape_rejected = 0, 0, 0
    while got < BANK_PER_KIND and tries < 60:
        tries += 1
        s_mm = SIZES[k][tries % len(SIZES[k])]
        for pcs in gen_batch(k, s_mm):
            sc, why = M.score_motif(pcs, s_mm)
            if sc < 70 or got >= BANK_PER_KIND:
                continue
            if not MJ.acceptable(pcs, k):        # صالحة للماكينة لكن لا تشبه زخارف مكتبتك (خربشة)
                shape_rejected += 1
                continue
            bank.append((k, pcs, sc)); got += 1
    print(k, got, "kept after", tries, "batches;", shape_rejected, "rejected by the shape judge", flush=True)
M.save_bank("motif_bank.npz", bank)
''')
code('''
# 6) Export for DST_AI (numpy, float16) and download
sd = {k: v.detach().float().cpu().numpy() for k, v in model.state_dict().items()}
out = {"wte": sd["wte.weight"], "wpe": sd["wpe.weight"], "lnf.g": sd["lnf.weight"], "lnf.b": sd["lnf.bias"]}
for l in range(N_LAYER):
    p = "h.%d." % l; q = "h%d." % l
    out.update({q + "ln1.g": sd[p + "ln1.weight"], q + "ln1.b": sd[p + "ln1.bias"], q + "ln2.g": sd[p + "ln2.weight"], q + "ln2.b": sd[p + "ln2.bias"],
                q + "attn.w": sd[p + "attn.weight"].T, q + "attn.b": sd[p + "attn.bias"], q + "proj.w": sd[p + "proj.weight"].T, q + "proj.b": sd[p + "proj.bias"],
                q + "fc.w": sd[p + "fc.weight"].T, q + "fc.b": sd[p + "fc.bias"], q + "out.w": sd[p + "out.weight"].T, q + "out.b": sd[p + "out.bias"]})
np.savez_compressed("motifgen.npz", config=np.array([N_LAYER, N_HEAD, N_CTX]), **{k: v.astype(np.float16) for k, v in out.items()})
# self-check: numpy model == torch model on one sequence
nm = M.MotifModel("motifgen.npz")
s = nm.sample([M.BOS, M.KIND0, M.size_token(20)], n=1, temperature=1e-4, top_k=1, max_new=40)[0]
with torch.no_grad():
    lg = model(torch.tensor([s[:-1]], device=dev))[0].float()
lg[:, [M.BOS, M.PAD]] = -1e9; lg[:, M.KIND0:] = -1e9
agree = (lg.argmax(-1)[2:].cpu().numpy() == np.array(s[3:])).mean()
print("numpy/torch agreement: %.0f%%" % (100 * agree), "(should be ≥ 95%)")
files.download("motifgen.npz"); files.download("motif_bank.npz")
''')
md('''
### After download
Put `motifgen.npz` and `motif_bank.npz` in `DST_AI/models/`. The program then uses generated motifs automatically (each one is
checked by the machine rules and the judge; weak ones are thrown away and a library motif is used instead).
Check: `python -c "import motifgen; print(motifgen.generate('flower', 20))"`
''')

nb = {'cells': cells, 'metadata': {'accelerator': 'GPU', 'colab': {'gpuType': 'T4', 'provenance': []},
                                   'kernelspec': {'display_name': 'Python 3', 'name': 'python3'},
                                   'language_info': {'name': 'python'}},
      'nbformat': 4, 'nbformat_minor': 0}
with open(os.path.join(HERE, 'train_motifgen_colab.ipynb'), 'w', encoding='utf-8') as f:
    json.dump(nb, f, ensure_ascii=False, indent=1)
print('ok')
