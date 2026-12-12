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
    cells += [cell('code', kaggle(c)) for c in C[6:11]]
    cells.append(cell('code', kaggle(C[12]).replace('downloaded', 'saved to ' + '" + OUT_DIR + "')))
    cells.append(cell('markdown', '## Part 2 — planner («عقل الفهم»)'))
    cells += [cell('code', kaggle(c)) for c in C[14:20]]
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
