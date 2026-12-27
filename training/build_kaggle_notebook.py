# -*- coding: utf-8 -*-
"""
دفتر Kaggle يدرّب النموذجين معاً:  python training/build_kaggle_notebook.py
  → training/train_all_kaggle.ipynb

يُبنى من دفتر Colab الموحد (train_all_colab.ipynb) حتى يبقى كود التدريب واحداً؛ يتغيّر فقط:
  * المدخلات من مجموعة بيانات Kaggle تحت /kaggle/input/... (لا Google Drive، لا رفع يدوي)
  * المخرجات تُنسخ إلى /kaggle/working/DST_AI_models/ (تظهر في تبويب Output وتُنزَّل من هناك)
  * الملفات الوسيطة الكبيرة (best.pt، النموذج المدمج قبل GGUF) في /tmp حتى لا تملأ حد 20 GB لـ /kaggle/working
  * GPU واحدة فقط (Kaggle تعطي T4 ×2، و Unsloth يعمل على واحدة)
خطوات الاستعمال بالعربية: docs/KAGGLE_AR.md
"""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))


def src(c):
    return ''.join(c['source'])


# توليد سريع بذاكرة K/V: كل غرزة جديدة تمرّ وحدها في النموذج بدل إعادة حساب السلسلة كاملة (أسرع بكثير على الطويلة)
FAST_SAMPLER = '''
# 5a) Fast sampling with a key/value cache (each new token is computed once, not the whole sequence again)
import time
@torch.no_grad()
def gen_batch(k, size_mm, B=128, temp=0.75, top_k=40, top_p=0.92, max_new=1600):
    model.eval()
    x = torch.tensor([[M.BOS, M.KIND0 + M.KINDS.index(k), M.size_token(size_mm)]] * B, device=dev)
    max_new = min(max_new, N_CTX - x.shape[1])
    cache, pos, inp = [None] * len(model.h), 0, x
    done = torch.zeros(B, dtype=torch.bool, device=dev)
    prev_jump = torch.zeros(B, dtype=torch.bool, device=dev)
    for step in range(max_new):
        with torch.autocast("cuda", dtype=torch.float16, enabled=dev == "cuda"):
            lg = step_logits(inp, pos, cache)
        pos += inp.shape[1]
        lg = lg.float() / temp
        lg[:, [M.BOS, M.PAD]] = -1e9; lg[:, M.KIND0:] = -1e9
        lg[prev_jump, M.JUMP] = -1e9
        lg[~prev_jump, M.R * M.SIDE + M.R] = -1e9
        if step < (6 if k == "dot" else 24):
            lg[:, M.EOS] = -1e9
        v, _ = torch.topk(lg, top_k); lg[lg < v[:, [-1]]] = -1e9
        probs = F.softmax(lg, -1)
        if 0.0 < top_p < 1.0:
            sp, si = torch.sort(probs, descending=True, dim=-1)
            csum = torch.cumsum(sp, dim=-1)
            drop = (csum - sp) > top_p
            sp[drop] = 0.0
            probs = torch.zeros_like(probs).scatter(-1, si, sp)
            probs = probs / probs.sum(-1, keepdim=True).clamp_min(1e-9)
        t = torch.multinomial(probs, 1)[:, 0]
        t[done] = M.PAD
        prev_jump = (t == M.JUMP)
        x = torch.cat([x, t[:, None]], 1); done |= t == M.EOS
        inp = t[:, None]
        if done.all(): break
    return [M.detokenize(r, clean=True) for r in x.tolist()]
def step_logits(inp, pos, cache):
    """Logits of the last position for the new tokens inp, appending their keys/values to cache."""
    B, T = inp.shape
    h = model.wte(inp) + model.wpe(torch.arange(pos, pos + T, device=inp.device))
    for l, b in enumerate(model.h):
        C = h.shape[-1]
        q, kk, vv = b.attn(b.ln1(h)).split(C, dim=2)
        q, kk, vv = [a.view(B, T, N_HEAD, C // N_HEAD).transpose(1, 2) for a in (q, kk, vv)]
        if cache[l] is not None:
            kk, vv = torch.cat([cache[l][0], kk], 2), torch.cat([cache[l][1], vv], 2)
        cache[l] = (kk, vv)
        y = F.scaled_dot_product_attention(q, kk, vv, is_causal=T > 1).transpose(1, 2).reshape(B, T, C)
        h = h + b.proj(y)
        h = h + b.out(b.gelu(b.fc(b.ln2(h))))
    return model.lnf(h[:, -1]) @ model.wte.weight.T
# self-check: cached logits == full model logits on a real motif
model.eval()
with torch.no_grad():
    i0 = int(val_idx[np.argmax(lens[val_idx] >= 50)])
    s = torch.tensor([M.tokenize(motif(i0), M.KINDS[kind[i0]], float(size[i0].max()))[:200]], device=dev)
    full = model(s)[0, -1].float()
    cache = [None] * len(model.h)
    step_logits(s[:, :3], 0, cache)
    for p in range(3, s.shape[1]):
        last = step_logits(s[:, p:p + 1], p, cache)[0].float()
    err = (last - full).abs().max().item()
print("cache check: max difference %.2e (should be < 1e-2)" % err)
assert err < 1e-2, "cached sampling disagrees with the model"
'''

FAST_BANK = '''
# 5b) Motif bank: generate many motifs on the GPU, keep only those that pass the checks
#     One progress line per batch; each kind has a time budget so the run never nears Kaggle's 12-hour limit.
BANK_MINUTES = 90            # total time for the whole bank (weighted so flower & cluster get more budget)
BANK_WEIGHTS = {"flower": 2.2, "cluster": 2.2, "leaf": 1.0, "swirl": 1.0, "dot": 0.6}
SIZES = {"flower": [10, 15, 20, 28, 38], "leaf": [10, 15, 20, 28], "swirl": [15, 20, 28, 38], "dot": [4, 6, 8], "cluster": [50, 60]}
bank, t_bank = [], time.time()
tot_w = sum(BANK_WEIGHTS[k] for k in M.KINDS)
cum_w = 0.0
for j, k in enumerate(M.KINDS):
    cum_w += BANK_WEIGHTS[k]
    # generation can stop at the length of the longest real motifs of this kind (dots are short)
    max_new = int(min(1600, 1.2 * np.percentile(lens[kind == j], 99) + 10))
    deadline = t_bank + BANK_MINUTES * 60 * (cum_w / tot_w)
    got, tries, shape_rejected, t0 = 0, 0, 0, time.time()
    while got < BANK_PER_KIND and tries < 150 and time.time() < deadline:
        tries += 1
        s_mm = SIZES[k][tries % len(SIZES[k])]
        for pcs in gen_batch(k, s_mm, max_new=max_new):
            q = MJ.composite_quality(pcs, k, s_mm) if hasattr(MJ, "composite_quality") else None
            if q is not None:
                if not q["acceptable"] or got >= BANK_PER_KIND:
                    if not q["acceptable"]:
                        shape_rejected += 1
                    continue
                sc = q["total"]
            else:
                sc, why = M.score_motif(pcs, s_mm)
                if sc < 70 or got >= BANK_PER_KIND:
                    continue
                if not MJ.acceptable(pcs, k):        # صالحة للماكينة لكن لا تشبه زخارف مكتبتك (خربشة)
                    shape_rejected += 1
                    continue
            bank.append((k, pcs, sc)); got += 1
        print("  %s batch %d: %d/%d kept, %d rejected by shape, %.0fs" % (k, tries, got, BANK_PER_KIND,
                                                                       shape_rejected, time.time() - t0), flush=True)
    print(k, got, "kept after", tries, "batches;", shape_rejected, "rejected by the shape judge", flush=True)
print("bank: %d motifs in %.0f min" % (len(bank), (time.time() - t_bank) / 60))
if bank:
    M.save_bank("motif_bank.npz", bank); download("motif_bank.npz")
else:
    print("no motif passed the checks — motif_bank.npz not written (DST_AI then generates motifs with motifgen.npz)")
'''


def cell(kind, text):
    c = {'cell_type': kind, 'metadata': {}, 'source': text.strip('\n').splitlines(True)}
    if kind == 'code':
        c.update(outputs=[], execution_count=None)
    return c


def main():
    C = json.load(open(os.path.join(HERE, 'train_all_colab.ipynb'), encoding='utf-8'))['cells']
    # المواضع معروفة من دفتر Colab: نتحقق منها حتى لا يُبنى دفتر خاطئ بصمت
    assert 'pip install' in src(C[1]) and 'N_LAYER' in src(C[2]) and 'drive.mount' in src(C[3])
    assert 'np.load("motifs.npz")' in src(C[5]) and 'motif_bank.npz' in src(C[9]) and 'motifgen.npz' in src(C[10])
    assert 'save_to_drive' in src(C[11]) and 'del model, opt' in src(C[12])
    assert 'FastLanguageModel.from_pretrained' in src(C[14]) and 'save_pretrained_gguf' in src(C[19])
    for c in C:
        assert 'google.colab' not in src(c) or c is C[3], 'new Colab-only call in the Colab notebook'

    def body(c):                                  # بلا سطر التعليق الأول
        return src(c).split('\n', 1)[1]

    def kaggle(c):
        t = src(c).replace('files.download(', 'download(')
        assert 'google.colab' not in t and 'drive' not in t.lower(), t[:80]
        return t

    cells = [cell('markdown', '''
# DST_AI — train both models on Kaggle

1. **Motif generator** (~6M parameters, learns to draw motifs from your effective designs) → `motifgen.npz` + `motif_bank.npz`
2. **Planner / «عقل الفهم»** (Qwen3-4B-Instruct-2507 + LoRA, understands requests in any language or dialect) → `.gguf`

**Before you start** (right-hand panel → *Settings*):
* **Accelerator → GPU T4 x2** (not P100: recent PyTorch no longer supports it).
* **Internet → On** (needed to install Unsloth and download Qwen3; requires a phone-verified Kaggle account).
* **Add Input** → your *private* dataset with the six files made by `python training/prepare_kaggle_dataset.py`
  (`motifs.npz`, `motif_ref.npz`, `train.jsonl`, `val.jsonl`, `motifgen.py`, `motif_judge.py`).
  These are extracted training features only — never upload your DST files.

Then **Save Version → Save & Run All (Commit)**: it runs in the background (you can close the tab, max 12 h).
Results are written to `/kaggle/working/DST_AI_models/` → open the finished version → **Output** → download.
Total time on a T4: roughly 1.5–2 hours. Arabic steps: `docs/KAGGLE_AR.md` in DST_AI.
'''),
             cell('code', '''
# 0) Install (once, 2-3 min) — before anything imports torch
import os
os.environ["CUDA_VISIBLE_DEVICES"] = "0"     # Kaggle gives two T4s; train on one (Unsloth is single-GPU)
os.environ["WANDB_DISABLED"] = "true"         # Kaggle images ship wandb; never ask for a login
''' + body(C[1])),
             cell('code', '# Settings — motif generator\n' + body(C[2]).replace(
                 'change runtime type!', 'Settings → Accelerator → GPU T4 x2')),
             cell('code', '''
# 1) Find the six files in the Kaggle dataset (any dataset name), prepare a work folder
import os, sys, glob, shutil
need = ["motifs.npz", "motif_ref.npz", "train.jsonl", "val.jsonl", "motifgen.py", "motif_judge.py"]
found = {}
for f in need:
    hits = sorted(glob.glob("/kaggle/input/**/" + f, recursive=True))
    if hits:
        found[f] = hits[0]
missing = [f for f in need if f not in found]
if missing:
    raise SystemExit("Missing in /kaggle/input: %s — use 'Add Input' to attach your DST_AI dataset "
                     "(made by training/prepare_kaggle_dataset.py)" % missing)
raw = [p for p in glob.glob("/kaggle/input/**/*", recursive=True)
       if p.lower().endswith((".dst", ".emb", ".dgt", ".pes", ".jef", ".exp", ".vp3")) or p.endswith("designs.json")]
if raw:
    print("WARNING: design files are attached as input — they are not needed; delete them from the dataset:", raw[:5])
for f, p in found.items():
    print("input:", p, "(%.1f MB)" % (os.path.getsize(p) / 1e6))

# Work folder in /tmp (big temporary files stay out of /kaggle/working, which is limited to 20 GB)
WORK = "/tmp/dst_ai_run"
os.makedirs(WORK + "/cache", exist_ok=True)
for f in ["motifgen.py", "motif_judge.py", "motif_ref.npz", "train.jsonl", "val.jsonl"]:
    shutil.copy(found[f], WORK + "/" + f)
shutil.copy(found["motif_ref.npz"], WORK + "/cache/motif_ref.npz")
if not os.path.exists(WORK + "/motifs.npz"):     # 170 MB: read it in place, no copy
    os.symlink(found["motifs.npz"], WORK + "/motifs.npz")
# motifgen.py / motif_judge.py import the DST_AI package ("from dst_ai import ROOT", "from dst_ai.ai import ...");
# a tiny stand-in package points those imports at the two files here.
os.makedirs(WORK + "/dst_ai/ai", exist_ok=True)
open(WORK + "/dst_ai/__init__.py", "w").write(
    "import os\\nPKG_DIR = os.path.dirname(os.path.abspath(__file__))\\nROOT = os.path.dirname(PKG_DIR)\\n"
    "CACHE, MODELS, DATA = [os.path.join(ROOT, d) for d in ('cache', 'models', 'data')]\\n")
open(WORK + "/dst_ai/ai/__init__.py", "w").write("")
for m in ["motifgen", "motif_judge"]:
    open(WORK + "/dst_ai/ai/%s.py" % m, "w").write("import sys, %s\\nsys.modules[__name__] = %s\\n" % (m, m))
os.chdir(WORK)
sys.path.insert(0, WORK)

# Results: everything in /kaggle/working is kept with the notebook version (Output tab)
OUT_DIR = "/kaggle/working/DST_AI_models"
os.makedirs(OUT_DIR, exist_ok=True)
def download(path):
    for f in sorted(glob.glob(path)):
        shutil.copy(f, OUT_DIR)
        print("saved:", OUT_DIR + "/" + os.path.basename(f), "(%.1f MB)" % (os.path.getsize(f) / 1e6), flush=True)
print("work folder:", WORK, "| results:", OUT_DIR)
'''),
             cell('markdown', '## Part 1 — motif generator')]
    cells.append(cell('code', kaggle(C[5])))
    cells += [cell('code', kaggle(c)) for c in C[6:8]]
    # التصدير قبل البنك: يُحفظ motifgen.npz فور انتهاء التدريب، فلا يضيع إن توقفت الجلسة أثناء البنك
    export = kaggle(C[10])
    assert export.count('download("motifgen.npz"); download("motif_bank.npz")') == 1
    cells.append(cell('code', export.replace('download("motifgen.npz"); download("motif_bank.npz")',
                                             'download("motifgen.npz")          # saved now; the bank follows')))
    cells.append(cell('code', FAST_SAMPLER))
    preview = kaggle(C[8])
    assert 'plt.show()' in preview and 'def gen(' in preview
    cells.append(cell('code', preview.replace('fig, axs = plt.subplots', '''def gen(k, size_mm, temp=0.75, top_k=40, max_new=1500):     # same sampling, with the fast cache
    return gen_batch(k, size_mm, B=1, temp=temp, top_k=top_k, max_new=max_new)[0]
fig, axs = plt.subplots''', 1)))
    assert 'SIZES = {' in src(C[9]) and 'MJ.acceptable' in src(C[9])
    cells.append(cell('code', FAST_BANK))
    cells.append(cell('code', kaggle(C[12]).replace('downloaded', 'saved to ' + '" + OUT_DIR + "')))
    cells.append(cell('markdown', '## Part 2 — planner («عقل الفهم»)'))
    # Qwen3 يبدأ ردّه أحياناً بـ <think></think> فارغة: نقرأ الـ JSON فقط، كما يفعل brain.py في البرنامج
    old_ret = 'return tokenizer.decode(out[0][ids.shape[1]:], skip_special_tokens=True).strip()'
    assert src(C[17]).count(old_ret) == 1
    test = kaggle(C[17]).replace(old_ret, '''t = tokenizer.decode(out[0][ids.shape[1]:], skip_special_tokens=True).strip()
    return t[t.find("{"): t.rfind("}") + 1] or t        # drop an empty <think></think> before the JSON''')
    cells += [cell('code', kaggle(c)) for c in C[14:17]] + [cell('code', test), cell('code', kaggle(C[18]))]
    # احتياط: يُحفظ محوّل LoRA (صغير) قبل تصدير GGUF، فإن فشل التصدير لا يضيع التدريب ويمكن تحويله لاحقاً
    cells.append(cell('code', '''
# 4b) Save the LoRA adapter first (small) — if the GGUF export fails, the training is not lost
import shutil
model.save_pretrained(OUT_NAME + "-lora"); tokenizer.save_pretrained(OUT_NAME + "-lora")
shutil.make_archive(OUT_NAME + "-lora", "zip", OUT_NAME + "-lora")
download(OUT_NAME + "-lora.zip")
'''))
    cells.append(cell('code', kaggle(C[19])))
    cells.append(cell('code', '''
# Results ready
import os
for f in sorted(os.listdir(OUT_DIR)):
    print(f, "%.1f MB" % (os.path.getsize(os.path.join(OUT_DIR, f)) / 1e6))
print("done. After the run: open this notebook version → Output → DST_AI_models → download the files.")
'''))
    cells.append(cell('markdown', '''
### After download (on your PC)
* Put `motifgen.npz` and `motif_bank.npz` in `DST_AI/models/`.
* Planner: **LM Studio** → `lms import <file>.gguf`, load it, start the server (set `"planner_model"` in
  `cache/settings.json` and `LM_API_TOKEN`), or **Ollama** → `ollama create dst-ai-planner -f training/Modelfile`.
* Open DST_AI: the sidebar shows «مولّد الزخارف: جاهز» and «عقل الفهم: dst-ai-planner».
'''))
    for c in cells:
        assert 'google.colab' not in src(c) and '/content' not in src(c), src(c)[:80]
    nb = {'cells': cells, 'nbformat': 4, 'nbformat_minor': 4,
          'metadata': {'kernelspec': {'name': 'python3', 'display_name': 'Python 3', 'language': 'python'},
                       'language_info': {'name': 'python'},
                       'kaggle': {'accelerator': 'nvidiaTeslaT4', 'isInternetEnabled': True,
                                  'isGpuEnabled': True, 'language': 'python', 'sourceType': 'notebook'}}}
    out = os.path.join(HERE, 'train_all_kaggle.ipynb')
    with open(out, 'w', encoding='utf-8') as f:
        json.dump(nb, f, ensure_ascii=False, indent=1)
    print('wrote', out, len(cells), 'cells')


if __name__ == '__main__':
    main()
