# -*- coding: utf-8 -*-
"""
دفتر Colab واحد يدرّب النموذجين معاً:  python training/build_combined_notebook.py
  → training/train_all_colab.ipynb

الترتيب: تثبيت (مرة واحدة) ← رفع الملفات الأربعة (مرة واحدة) ← مولّد الزخارف (ويُنزَّل فوراً)
← تحرير ذاكرة الـ GPU ← «عقل الفهم» ← تنزيل GGUF.
يُبنى من الدفترين المنفصلين (build_notebook.py و build_motif_notebook.py) حتى يبقى الكود واحداً.
"""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))


def load(name):
    return json.load(open(os.path.join(HERE, name), encoding='utf-8'))['cells']


def src(c):
    return ''.join(c['source'])


def cell(kind, text):
    c = {'cell_type': kind, 'metadata': {}, 'source': text.strip('\n').splitlines(True)}
    if kind == 'code':
        c.update(outputs=[], execution_count=None)
    return c


def main():
    P = load('train_planner_colab.ipynb')
    Mo = load('train_motifgen_colab.ipynb')
    # المواضع معروفة من الدفترين: نتحقق منها حتى لا يُبنى دفتر خاطئ بصمت
    assert 'pip install' in src(P[1]) and 'FastLanguageModel.from_pretrained' in src(P[4])
    assert 'save_pretrained_gguf' in src(P[9]) and 'files.upload' in src(Mo[2]) and 'MJ.acceptable' in src(Mo[6]) and 'motifgen.npz' in src(Mo[7])
    planner_settings = src(P[2]).split('\n', 1)[1]
    motif_settings = src(Mo[1]).split('\n', 1)[1].replace('MAX_ITERS, EVAL_EVERY = 24, 8e-4, 8000, 500',
                                                          'MAX_ITERS, EVAL_EVERY = 24, 8e-4, 15000, 500')
    motif_load = src(Mo[2])
    motif_load = motif_load[motif_load.index('import numpy as np, motifgen as M'):]
    cells = [cell('markdown', '''
# DST_AI — train both models in one go

1. **Motif generator** (~6M parameters, learns to draw motifs from your effective designs) → `motifgen.npz` + `motif_bank.npz`
2. **Planner / «عقل الفهم»** (Qwen3-4B-Instruct-2507 + LoRA, understands requests in any language or dialect) → `.gguf`

**Before you start:** `Runtime → Change runtime type → T4 GPU`, then `Runtime → Run all`.

Put the folder **تدريب_موحد** (with `motifs.npz`, `motifgen.py`, `motif_judge.py`, `motif_ref.npz`, `train.jsonl`,
`val.jsonl`) in your Google Drive; the notebook copies the files from there (works in the browser and in VS Code).

What is new in this version: the motif bank keeps only motifs that the **shape judge** accepts (they must look like
your real library motifs, not scribbles), sampling is calmer (temperature 0.75), and the planner data teaches the
**technique** (فتلة / مجبود / طرز / قبائلي) and the **woman's size** (مقاس 38, taille 40, ta9 42).

The motif files download as soon as part 1 finishes, so even if the session stops later you keep them.
Every result is **also saved to your Google Drive** in `MyDrive/DST_AI_models/<date_time>/` (you approve Drive access
once at the start).
Total time on a free T4: roughly 1.5–2 hours. Keep this tab open and the PC awake.
'''),
             cell('code', '# 0) Install (once, 2-3 min) — before anything imports torch\n' + src(P[1]).split('\n', 1)[1]),
             cell('code', '# Settings — motif generator\n' + motif_settings + '\n\n# Settings — planner\n' + planner_settings),
             cell('code', '''
# 1) Google Drive + the six files. Works in the browser AND in VS Code (Colab extension).
#    Put the folder تدريب_موحد in your Google Drive (any place): the files are copied from there.
#    Every result is also saved to MyDrive/DST_AI_models/<date_time>/ so nothing is lost.
import os, shutil, glob, datetime
from google.colab import drive
drive.mount("/content/drive")
need = ["motifs.npz", "motifgen.py", "motif_judge.py", "motif_ref.npz", "train.jsonl", "val.jsonl"]
src_dirs = [d for d in glob.glob("/content/drive/MyDrive/**/", recursive=True)
            if os.path.basename(d.rstrip("/")) == "تدريب_موحد"]
for d in src_dirs:
    for f in need:
        if not os.path.exists(f) and os.path.exists(d + f):
            shutil.copy(d + f, f); print("from Drive:", d + f)
missing = [f for f in need if not os.path.exists(f)]
if missing:                     # fallback: upload by hand (browser only)
    from google.colab import files
    while missing:
        print("missing:", missing); files.upload()
        missing = [f for f in need if not os.path.exists(f)]
print("all files ready")
SAVE_DIR = "/content/drive/MyDrive/DST_AI_models/" + datetime.datetime.now().strftime("%Y-%m-%d_%H%M")
os.makedirs(SAVE_DIR, exist_ok=True)
def save_to_drive(*patterns):
    for pat in patterns:
        for f in glob.glob(pat):
            shutil.copy(f, SAVE_DIR)
            print("saved to Drive:", SAVE_DIR + "/" + os.path.basename(f), "(%.1f MB)" % (os.path.getsize(f) / 1e6))
def download(path):             # browser download when possible; in VS Code the copy in Drive is enough
    save_to_drive(path)
    try:
        from google.colab import files
        files.download(path)
    except Exception as e:
        print("(browser download not available here — use the copy in Drive)", type(e).__name__)
print("Drive folder:", SAVE_DIR)
'''),
             cell('markdown', '## Part 1 — motif generator')]
    cells.append(cell('code', '# load the motifs (tokenizing ~200k motifs takes a few minutes)\n' + motif_load))
    cells += [cell('code', src(c).replace('files.download(', 'download(')) for c in Mo[3:8]]
    cells.append(cell('code', '''
# save the motif generator to Drive
save_to_drive("motifgen.npz", "motif_bank.npz")
'''))
    cells.append(cell('code', '''
# free the GPU for part 2
import gc
del model, opt, sched, scaler
gc.collect(); torch.cuda.empty_cache()
print("motif generator done — motifgen.npz and motif_bank.npz downloaded")
'''))
    cells.append(cell('markdown', '## Part 2 — planner («عقل الفهم»)'))
    cells += [cell('code', src(c).replace('files.download(', 'download(')) for c in P[4:10]]
    cells.append(cell('code', '''
# save the planner (GGUF) to Drive — the browser download of a 2.5 GB file often fails
save_to_drive(OUT_NAME + "*/*.gguf", OUT_NAME + "*.gguf", "*.gguf")
print("done. On your PC: open Google Drive → DST_AI_models → newest folder, download the files into DST_AI/models/")
'''))
    cells.append(cell('markdown', '''
### After download (on your PC)
* Put `motifgen.npz` and `motif_bank.npz` in `DST_AI/models/`.
* Planner: **LM Studio** → `lms import <file>.gguf`, load it, start the server (set `"planner_model"` in
  `cache/settings.json` and `LM_API_TOKEN`), or **Ollama** → `ollama create dst-ai-planner -f training/Modelfile`.
* Open DST_AI: the sidebar shows «مولّد الزخارف: جاهز» and «عقل الفهم: dst-ai-planner».
'''))
    nb = {'cells': cells, 'nbformat': 4, 'nbformat_minor': 0,
          'metadata': {'accelerator': 'GPU', 'colab': {'provenance': [], 'gpuType': 'T4'},
                       'kernelspec': {'name': 'python3', 'display_name': 'Python 3'}, 'language_info': {'name': 'python'}}}
    out = os.path.join(HERE, 'train_all_colab.ipynb')
    with open(out, 'w', encoding='utf-8') as f:
        json.dump(nb, f, ensure_ascii=False, indent=1)
    print('wrote', out, len(cells), 'cells')


if __name__ == '__main__':
    main()
