# 🧪 دليل مجلد التدريب والبيانات (`training/`)

> شرح تفصيلي لجميع سكربتات تحضير البيانات، التقييم، وبناء دفاتر **Kaggle** و**Colab**.

---

## 1. سكربتات تجهيز البيانات

| السكربت | الوظيفة | المدخلات → المخرجات |
|---|---|---|
| `convert_extra_formats.py` | تحويل `.emb/.pes/.jef/.dsb/.vp3/.xxx` إلى `.dst` عبر `pyembroidery` أو `Wilcom` | مجلدات `Desktop\2026` و`Telegram Desktop` → `.dst` |
| `select_designs.py` | فرز التصاميم الفعّالة (≥ 1000 غرزة، بدون تكرار، بلا أخطاء ماكينة، تحذيرات منخفضة) | مسارات المجلدات → `motif_data/designs.json` |
| `extract_motifs.py` | استخراج الزخارف المتجهية وبناء المرجع الإحصائي للحَكَم | `designs.json` → `motif_data/motifs.npz` + `cache/motif_ref.npz` |
| `make_dataset.py` | توليد بيانات محادثة متعددة اللغات (12 لغة/لهجة، 19 شكلاً، 15 زيّاً) | → `data/train.jsonl` (`8000`) + `data/val.jsonl` (`400`) |
| `build_media_dataset.py` | ربط الصور والفيديوهات بملفات `.dst` لبناء بيانات الرؤية والمخطط | تصديرات Telegram → `vision_data/*.jsonl` + `data/media_planner_*.jsonl` |
| `prepare_kaggle_dataset.py` | تجميع وفحص 6 ملفات آمنة للرفع إلى Kaggle (بلا ملفات خام أو مسارات) | → `motif_data/kaggle_upload/` |

---

## 2. سكربتات التقييم وبناء الدفاتر

| الملف | الوظيفة |
|---|---|
| `evaluate.py` | قياس دقة الفهم (`--backend rules` أو `--backend planner`) لكل حقل وكل لغة |
| `build_kaggle_notebook.py` | يبني `train_all_kaggle.ipynb` (تدريب `MotifGen` + بنك الزخارف + `Qwen` Planner + تصدير `GGUF`) |
| `build_vision_notebook.py` | يبني `train_vision_kaggle.ipynb` (تدريب `Qwen2.5-VL-3B` LoRA على صور الموديلات مع مطابقة تلقائية لمسارات Kaggle) |
| `Modelfile` | تعريف استيراد نموذج `dst-ai-planner` في **Ollama** |
