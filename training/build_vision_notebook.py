# -*- coding: utf-8 -*-
"""يبني دفتر تدريب نموذج الرؤية متعدد الوسائط (Image -> DST_AI Couture JSON):
    python training/build_vision_notebook.py
  -> training/train_vision_kaggle.ipynb
"""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))


def md(text):
    return {'cell_type': 'markdown', 'metadata': {}, 'source': text.strip('\n').splitlines(True)}


def code(text):
    return {'cell_type': 'code', 'metadata': {}, 'execution_count': None, 'outputs': [],
            'source': text.strip('\n').splitlines(True)}


def main():
    cells = [
        md('''
# DST_AI — Vision-Language Model Training (`Qwen2.5-VL-3B-Instruct` + LoRA)

Trains a local multimodal model on your private `vision_chat_sft.jsonl` + real garment photo pairs
so DST_AI can recognize Algerian embroidery garments (Karakou, Caftan, Fergani, Kabyle, Chedda, Blouza...),
piece layouts, techniques (Fetla / Majboud / Terz / Geometric), and dimensions directly from uploaded images.

- **Accelerator:** GPU T4 x2 (runs on GPU 0)
- **Output:** `/kaggle/working/DST_AI_vision_model/` (LoRA adapter + eval metrics)
'''),
        code('''
# 0) Environment setup
import os
os.environ["CUDA_VISIBLE_DEVICES"] = "0"
os.environ["WANDB_DISABLED"] = "true"
!pip install -q "unsloth[kaggle-new] @ git+https://github.com/unslothai/unsloth.git" "datasets>=2.18.0" "qwen-vl-utils"
'''),
        code('''
# 1) Hyperparameters & Private Dataset Discovery
MODEL_ID = "unsloth/Qwen2.5-VL-3B-Instruct-bnb-4bit"
EPOCHS = 3
LR = 2e-4
BATCH_SIZE = 2
GRAD_ACCUM = 4
MAX_SEQ_LEN = 1024
OUT_DIR = "/kaggle/working/DST_AI_vision_model"
os.makedirs(OUT_DIR, exist_ok=True)

import glob, json
hits = glob.glob("/kaggle/input/**/vision_chat_sft.jsonl", recursive=True)
DATA_PATH = hits[0] if hits else "vision_data/vision_chat_sft.jsonl"
print("Using vision dataset:", DATA_PATH)
rows = [json.loads(line) for line in open(DATA_PATH, encoding="utf-8")]
rows = [r for r in rows if r.get("messages") and len(r["messages"]) >= 3]
print("Total vision samples:", len(rows))
split = max(1, int(len(rows) * 0.9))
train_rows, val_rows = rows[:split], rows[split:]
print(f"Train={len(train_rows)}, Val={len(val_rows)}")
'''),
        code('''
# 2) Load Qwen2.5-VL-3B + LoRA Adapters (Vision + Language)
import torch
from unsloth import FastVisionModel

model, tokenizer = FastVisionModel.from_pretrained(
    MODEL_ID,
    load_in_4bit=True,
    use_gradient_checkpointing="unsloth",
)
model = FastVisionModel.get_peft_model(
    model,
    finetune_vision_layers=True,
    finetune_language_layers=True,
    finetune_attention_modules=True,
    finetune_mlp_modules=True,
    r=16,
    lora_alpha=16,
    lora_dropout=0,
    bias="none",
    random_state=42,
)
print("Model + LoRA ready on", torch.cuda.get_device_name(0) if torch.cuda.is_available() else "CPU")
'''),
        code('''
# 3) Prepare Multimodal Chat Samples (PIL Image loading with Kaggle/local path fallback)
import glob as _glob
from PIL import Image

_IMG_INDEX = {}
for _p in _glob.glob("/kaggle/input/**/*", recursive=True):
    if _p.lower().endswith((".jpg", ".jpeg", ".png", ".webp")):
        _IMG_INDEX.setdefault(os.path.basename(_p), _p)

def _resolve_img(p):
    if p and os.path.exists(p):
        return p
    if p:
        b = os.path.basename(p.replace("\\\\", "/").replace("\\", "/"))
        if b in _IMG_INDEX:
            return _IMG_INDEX[b]
    return None

def load_samples(items):
    out = []
    for r in items:
        msgs = r["messages"]
        user_content = msgs[1]["content"]
        raw_path = next((c.get("image") for c in user_content if isinstance(c, dict) and c.get("type") == "image"), None)
        img_path = _resolve_img(raw_path)
        if not img_path:
            continue
        try:
            im = Image.open(img_path).convert("RGB")
            im.thumbnail((512, 512))
        except Exception:
            continue
        out.append({
            "messages": [
                {"role": "system", "content": [{"type": "text", "text": msgs[0]["content"]}]},
                {"role": "user", "content": [{"type": "image", "image": im}, {"type": "text", "text": "حلّل صورة الموديل وأخرج خطة التطريز والقطع بصيغة JSON."}]},
                {"role": "assistant", "content": [{"type": "text", "text": msgs[2]["content"]}]},
            ]
        })
    return out

train_ds = load_samples(train_rows)
val_ds = load_samples(val_rows)
print(f"Loaded images: train={len(train_ds)}, val={len(val_ds)}")
assert len(train_ds) > 0, "No training images found! Attach the vision images dataset alongside vision_chat_sft.jsonl in /kaggle/input/."
'''),
        code('''
# 4) Train SFT Vision Trainer
from trl import SFTTrainer, SFTConfig
from unsloth.trainer import UnslothVisionDataCollator

FastVisionModel.for_training(model)
trainer = SFTTrainer(
    model=model,
    tokenizer=tokenizer,
    data_collator=UnslothVisionDataCollator(model, tokenizer),
    train_dataset=train_ds,
    args=SFTConfig(
        per_device_train_batch_size=BATCH_SIZE,
        gradient_accumulation_steps=GRAD_ACCUM,
        warmup_steps=10,
        num_train_epochs=EPOCHS,
        learning_rate=LR,
        fp16=not torch.cuda.is_bf16_supported(),
        bf16=torch.cuda.is_bf16_supported(),
        logging_steps=10,
        optim="adamw_8bit",
        weight_decay=0.01,
        lr_scheduler_type="cosine",
        output_dir="/tmp/vision_ckpt",
        remove_unused_columns=False,
        dataset_text_field="",
        dataset_kwargs={"skip_prepare_dataset": True},
        max_seq_length=MAX_SEQ_LEN,
        report_to="none",
    ),
)
stats = trainer.train()
print("Training metrics:", stats.metrics)
'''),
        code('''
# 5) Quick Validation Check on Held-Out Garment Images
FastVisionModel.for_inference(model)
exact_family, exact_tech, n_eval = 0, 0, min(20, len(val_ds))
for sample in val_ds[:n_eval]:
    gold = json.loads(sample["messages"][2]["content"][0]["text"])
    im = sample["messages"][1]["content"][0]["image"]
    prompt = tokenizer.apply_chat_template(sample["messages"][:2], add_generation_prompt=True)
    inputs = tokenizer(im, prompt, add_special_tokens=False, return_tensors="pt").to("cuda")
    with torch.no_grad():
        out = model.generate(**inputs, max_new_tokens=256, use_cache=True, do_sample=False)
    txt = tokenizer.decode(out[0][inputs["input_ids"].shape[1]:], skip_special_tokens=True)
    try:
        pred = json.loads(txt[txt.find("{"):txt.rfind("}") + 1])
        exact_family += int(pred.get("family") == gold.get("family"))
        exact_tech += int(pred.get("technique") == gold.get("technique"))
    except Exception:
        pass
eval_res = {"evaluated": n_eval, "family_acc": round(exact_family / max(n_eval, 1), 3),
            "technique_acc": round(exact_tech / max(n_eval, 1), 3)}
print("Validation:", eval_res)
json.dump(eval_res, open(os.path.join(OUT_DIR, "eval_results.json"), "w"), indent=2)
'''),
        code('''
# 6) Save LoRA Adapter to /kaggle/working/DST_AI_vision_model/
import shutil
lora_dir = os.path.join(OUT_DIR, "qwen25_vl_dstai_lora")
model.save_pretrained(lora_dir)
tokenizer.save_pretrained(lora_dir)
shutil.make_archive(os.path.join(OUT_DIR, "qwen25_vl_dstai_lora"), "zip", lora_dir)
for f in sorted(os.listdir(OUT_DIR)):
    p = os.path.join(OUT_DIR, f)
    if os.path.isfile(p):
        print(f, "%.1f MB" % (os.path.getsize(p) / 1e6))
'''),
    ]
    nb = {
        'cells': cells,
        'nbformat': 4,
        'nbformat_minor': 4,
        'metadata': {
            'kernelspec': {'name': 'python3', 'display_name': 'Python 3', 'language': 'python'},
            'language_info': {'name': 'python'},
            'kaggle': {'accelerator': 'nvidiaTeslaT4', 'isInternetEnabled': True,
                       'isGpuEnabled': True, 'language': 'python', 'sourceType': 'notebook'},
        },
    }
    out = os.path.join(HERE, 'train_vision_kaggle.ipynb')
    with open(out, 'w', encoding='utf-8') as f:
        json.dump(nb, f, ensure_ascii=False, indent=1)
    print('wrote', out, len(cells), 'cells')


if __name__ == '__main__':
    main()
