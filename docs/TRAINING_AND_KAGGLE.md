# 🚀 دليل التدريب وإعداد البيانات على **Kaggle** (`training/`)

> دليل عملي خطوة بخطوة لتجهيز البيانات من ملفاتك المحلية (بما فيها `Telegram Desktop`)، التحقق من عدم تسريب أي ملف خام، وتشغيل التدريب على **Kaggle T4 x2**.

---

## 1. مسار تجهيز البيانات محلياً (Pipeline)

```mermaid
flowchart LR
    RAW["ملفات التطريز والصور (.dst, .emb, .pes, .jef, .jpg, .mp4)"] --> CONV["convert_extra_formats.py"]
    CONV --> SEL["select_designs.py -> designs.json"]
    SEL --> EXT["extract_motifs.py -> motifs.npz + motif_ref.npz"]
    RAW --> MEDIA["build_media_dataset.py -> vision_chat_sft.jsonl + media_planner_*.jsonl"]
    MK["make_dataset.py -> train.jsonl + val.jsonl"] --> PKG["prepare_kaggle_dataset.py"]
    EXT --> PKG
    PKG --> UP["training/motif_data/kaggle_upload/ (6 ملفات آمنة للرفع)"]
```

### الأوامر بالترتيب (PowerShell)

```powershell
# 1) تحويل الصيغ الإضافية (.emb/.pes/.jef/.vp3/.xxx) إلى .dst
python -u training/convert_extra_formats.py

# 2) ربط الصور والفيديوهات مع ملفات .dst (بيانات الرؤية + المخطط)
python -u training/build_media_dataset.py

# 3) فرز التصاميم السليمة بدون تكرار (ينتج designs.json محلياً)
python -u training/select_designs.py "C:\Users\djall\Desktop\2026"

# 4) استخراج إحداثيات الزخارف ومرجع الحَكَم (motifs.npz + cache/motif_ref.npz)
python -u training/extract_motifs.py

# 5) توليد بيانات تدريب عقل الفهم (8000 تدريب + 400 تقييم بـ 12 لغة/لهجة)
python -u training/make_dataset.py

# 6) تجميع مجلد الرفع النظيف لـ Kaggle والتحقق الأمني منه
python -u training/prepare_kaggle_dataset.py

# 7) تحديث فهرس البحث البصري المحلي (Visual RAG)
python -u dst_cli.py index
```

---

## 2. محتويات مجلد الرفع `training/motif_data/kaggle_upload/`

يتحقق سكربت `prepare_kaggle_dataset.py` بصرامة من وجود **6 ملفات فقط** (دون أي `.dst`/`.emb` خام ودون أي مسارات ملفات شخصية):
1. `motifs.npz` — مصفوفات إحداثيات الزخارف المستخرجة (`allow_pickle=False`).
2. `motif_ref.npz` — المرجع الإحصائي لحَكَم الشكل (`flower`, `leaf`, `swirl`, `dot`, `cluster`).
3. `train.jsonl` — `8,000` مثال محادثة لتدريب المخطط (`dst-ai-planner`).
4. `val.jsonl` — `400` مثال للتحقق من الدقة.
5. `motifgen.py` و`motif_judge.py` — كود النموذج والحَكَم.

---

## 3. دفاتر Kaggle الجاهزة للتشغيل

### أ. دفتر تدريب المخطط ومولّد الزخارف: [`training/train_all_kaggle.ipynb`](../training/train_all_kaggle.ipynb)
يُبنى عبر `python training/build_kaggle_notebook.py`:
1. ارفع محتويات `training/motif_data/kaggle_upload/` كـ **Private Dataset** على Kaggle.
2. أنشئ Notebook جديد على Kaggle، ارفع `training/train_all_kaggle.ipynb`، اختر **Accelerator: GPU T4 x2** وفعّل **Internet**.
3. أضف الـ Dataset من تبويب **Add Input** ثم شغّل الخلايا بالترتيب (**Run All**).
4. بعد الانتهاء، نزّل الملفات من **Output → `/kaggle/working/DST_AI_models/`**:
   - ضع `motifgen.npz` و`motif_bank.npz` داخل `DST-AI/models/`.
   - استورد ملف `.gguf` في **LM Studio** أو **Ollama** (`ollama create dst-ai-planner -f training/Modelfile`).

### ب. دفتر تدريب نموذج الرؤية (`Qwen2.5-VL-3B`): [`training/train_vision_kaggle.ipynb`](../training/train_vision_kaggle.ipynb)
يُبنى عبر `python training/build_vision_notebook.py`:
- يربط `training/vision_data/vision_chat_sft.jsonl` مع صور الموديلات (يدعم مطابقة اسم الملف تلقائياً داخل `/kaggle/input/**/*` حتى لو كانت المسارات الأصلية من Windows).
- يدرّب محوّل **LoRA** على `unsloth/Qwen2.5-VL-3B-Instruct-bnb-4bit` ويحفظ الناتج في `/kaggle/working/DST_AI_vision_model/`.

---

## 4. التحقق من دقة القواعد قبل وبعد التدريب
```powershell
python -u training/evaluate.py --backend rules
python -u training/evaluate.py --backend planner
```
