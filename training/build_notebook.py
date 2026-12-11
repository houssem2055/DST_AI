# -*- coding: utf-8 -*-
"""يبني training/train_planner_colab.ipynb (دفتر Google Colab لتدريب عقل الفهم)."""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))

cells = []


def md(s):
    cells.append({'cell_type': 'markdown', 'metadata': {}, 'source': s.strip('\n')})


def code(s):
    cells.append({'cell_type': 'code', 'metadata': {}, 'execution_count': None, 'outputs': [], 'source': s.strip('\n')})


md('''
# DST_AI — training the "planner" (understanding brain)

Fine-tunes **Qwen3-4B-Instruct-2507** with LoRA (Unsloth, 4-bit) to turn any embroidery request — Arabic, Algerian
darija (Arabic or Latin letters), French, English, Spanish, Turkish, German, Italian, mixed — into a DST_AI plan (JSON).

**Before you start:** `Runtime → Change runtime type → T4 GPU`. Total time on a free T4: about 30–45 minutes.

Steps: 1) install · 2) upload `train.jsonl` and `val.jsonl` (from `DST_AI/training/data/`) · 3) train ·
4) test · 5) export GGUF (q4_k_m) and download it.
''')
code('''
# 1) Install (2-3 min)
!pip install -q unsloth
!pip install -q --no-deps trl peft accelerate bitsandbytes
''')
code('''
# Settings — change MODEL for a faster/smaller model, e.g. "unsloth/Qwen3-1.7B"
MODEL = "unsloth/Qwen3-4B-Instruct-2507"
EPOCHS = 2
MAX_LEN = 512
OUT_NAME = "dst-ai-planner"
''')
code('''
# 2) Upload train.jsonl and val.jsonl
from google.colab import files
import os
if not (os.path.exists("train.jsonl") and os.path.exists("val.jsonl")):
    files.upload()
!wc -l train.jsonl val.jsonl
''')
code('''
# 3) Load the model in 4-bit and add LoRA adapters
from unsloth import FastLanguageModel
model, tokenizer = FastLanguageModel.from_pretrained(MODEL, max_seq_length=MAX_LEN, load_in_4bit=True)
model = FastLanguageModel.get_peft_model(
    model, r=16, lora_alpha=32, lora_dropout=0,
    target_modules=["q_proj", "k_proj", "v_proj", "o_proj", "gate_proj", "up_proj", "down_proj"],
    use_gradient_checkpointing="unsloth", random_state=7)
''')
code('''
from datasets import load_dataset
ds = load_dataset("json", data_files={"train": "train.jsonl", "val": "val.jsonl"})
def to_text(ex):
    return {"text": tokenizer.apply_chat_template(ex["messages"], tokenize=False)}
ds = ds.map(to_text, remove_columns=[c for c in ds["train"].column_names if c != "lang"])
print(ds["train"][0]["text"])
''')
code('''
from trl import SFTTrainer, SFTConfig
from unsloth.chat_templates import train_on_responses_only
cfg = dict(dataset_text_field="text", per_device_train_batch_size=8, gradient_accumulation_steps=2,
           num_train_epochs=EPOCHS, learning_rate=2e-4, lr_scheduler_type="cosine", warmup_ratio=0.03,
           logging_steps=25, optim="adamw_8bit", weight_decay=0.01, seed=7, output_dir="outputs", report_to="none")
try:                                   # أسماء المعاملات تغيّرت بين إصدارات TRL
    args = SFTConfig(max_seq_length=MAX_LEN, **cfg)
except TypeError:
    args = SFTConfig(max_length=MAX_LEN, **cfg)
try:
    trainer = SFTTrainer(model=model, tokenizer=tokenizer, train_dataset=ds["train"], args=args)
except TypeError:
    trainer = SFTTrainer(model=model, processing_class=tokenizer, train_dataset=ds["train"], args=args)
# learn only the answers (the JSON), not the questions
trainer = train_on_responses_only(trainer, instruction_part="<|im_start|>user\\n", response_part="<|im_start|>assistant\\n")
stats = trainer.train()
''')
code('''
# 4) Test on val.jsonl (exact JSON match)
import json, torch
FastLanguageModel.for_inference(model)
rows = [json.loads(l) for l in open("val.jsonl", encoding="utf-8")][:200]
def plan(text, system):
    msgs = [{"role": "system", "content": system}, {"role": "user", "content": text}]
    ids = tokenizer.apply_chat_template(msgs, add_generation_prompt=True, return_tensors="pt").to("cuda")
    out = model.generate(input_ids=ids, max_new_tokens=160, do_sample=False)
    return tokenizer.decode(out[0][ids.shape[1]:], skip_special_tokens=True).strip()
ok, bad = 0, []
for r in rows:
    gold = json.loads(r["messages"][2]["content"])
    pred = plan(r["messages"][1]["content"], r["messages"][0]["content"])
    try:
        good = json.loads(pred) == gold
    except Exception:
        good = False
    ok += good
    if not good and len(bad) < 10:
        bad.append((r["messages"][1]["content"], gold, pred))
print("EXACT: %.1f%%" % (100 * ok / len(rows)))
for b in bad: print(b)
''')
code('''
# Try your own sentences
for t in ["dirli rakba karakou b nwar bzaf dhabi", "نحب كمام ساهل بلا جوهر", "je veux un caftan complet doré",
          "قلب حمر جوا دويرة زرقا وتحتو كتبلي \\"Lina\\"", "robe kabyle manche",
          "ديرلي رقبة كاراكو بالفتلة مقاس 40", "rkba ta9 42 bla nwar majboud", "col karakou en satin taille 38",
          "ديرلي حافة القفطان مجبود دهبي", "nheb hafa ta3 roba b nwar", "fente de gandoura en fetla 60 cm",
          "كمام قندورة معمّر بالطرز", "bghit dfara ta3 roba sahel"]:
    print(t, "->", plan(t, rows[0]["messages"][0]["content"]))
''')
code('''
# 5) Export to GGUF (q4_k_m ≈ 2.5 GB for 4B) and download
model.save_pretrained_gguf(OUT_NAME, tokenizer, quantization_method="q4_k_m")
import glob
g = sorted(glob.glob(OUT_NAME + "*/*.gguf") + glob.glob(OUT_NAME + "*.gguf") + glob.glob("*.gguf"))
print(g)
files.download(g[-1])
''')
md('''
### After download (on your PC)
**LM Studio:** `lms import <file>.gguf`, load it, start the server, then in DST_AI set the model id in
`cache/settings.json` → `"planner_model": "<id shown by LM Studio>"` and your token in the environment variable `LM_API_TOKEN`.

**Ollama:** put the `.gguf` next to `training/Modelfile` and run `ollama create dst-ai-planner -f training/Modelfile`.

Then measure it: `python training/evaluate.py --backend planner`.
''')

nb = {'cells': cells, 'metadata': {'accelerator': 'GPU', 'colab': {'gpuType': 'T4', 'provenance': []},
                                   'kernelspec': {'display_name': 'Python 3', 'name': 'python3'},
                                   'language_info': {'name': 'python'}},
      'nbformat': 4, 'nbformat_minor': 0}
with open(os.path.join(HERE, 'train_planner_colab.ipynb'), 'w', encoding='utf-8') as f:
    json.dump(nb, f, ensure_ascii=False, indent=1)
print('ok')
