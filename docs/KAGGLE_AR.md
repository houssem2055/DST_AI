# تدريب النموذجين على Kaggle (بدل Google Colab)

الدفتر: `training/train_all_kaggle.ipynb` — يدرّب **مولّد الزخارف** (`motifgen.npz` + `motif_bank.npz`)
و**عقل الفهم** (`dst-ai-planner`، ملف `.gguf`) في تشغيل واحد، على GPU مجانية (T4)، نحو ساعة ونصف إلى ساعتين.

ميزة Kaggle: تشغيل «Save & Run All» يكمل في الخلفية حتى لو أغلقت المتصفح أو أطفأت الحاسوب (حتى 12 ساعة).

> **خصوصية:** لا تُرفع ملفات DST ولا أي تصميم خام. يُرفع فقط ستة ملفات فيها خصائص تدريب مستخرجة (أرقام)
> وكود، وتكون مجموعة البيانات **خاصة (Private)**.

## 1) تجهيز الملفات على حاسوبك (مرة لكل تدريب)

إن لم تكن بنيت بيانات التدريب من قبل:

```powershell
python training/select_designs.py "C:\مجلد\التصاميم"
```
```powershell
python training/extract_motifs.py
```
```powershell
python training/make_dataset.py
```

ثم اجمع الملفات الستة في مجلد واحد (الأمر يتحقق أنه لا يوجد فيها أي تصميم خام ولا مسارات ملفاتك):

```powershell
python training/prepare_kaggle_dataset.py
```

النتيجة: المجلد `training/motif_data/kaggle_upload/` وفيه فقط:
`motifs.npz` (≈170 MB)، `motif_ref.npz`، `train.jsonl`، `val.jsonl`، `motifgen.py`، `motif_judge.py`.
(لا ترفع `designs.json` ولا ملفات `_prev`: الأول فيه مسارات تصاميمك وغير لازم للتدريب.)

## 2) رفع مجموعة البيانات إلى Kaggle

1. ادخل [kaggle.com](https://www.kaggle.com) ← حسابك ← **Settings** ← وثّق رقم الهاتف (Phone verification).
   بدونه لا يُفتح الإنترنت ولا الـ GPU في الدفتر.
2. **Create** ← **New Dataset**.
3. اسحب **الملفات الستة** من `kaggle_upload` (الملفات نفسها، لا المجلد كاملاً مضغوطاً).
4. اسم مقترح: `dst-ai-training`. اترك الإعداد **Private** ← **Create**.

عند كل تدريب جديد: افتح نفس المجموعة ← **New Version** ← ارفع الملفات المحدّثة.

## 3) فتح الدفتر وتشغيل الـ GPU

1. **Create** ← **New Notebook** ← **File** ← **Import Notebook** ← اختر `training/train_all_kaggle.ipynb`.
2. في اللوحة اليمنى (**Settings** / Session options):
   * **Accelerator** ← **GPU T4 x2** (لا تختر P100: الإصدارات الحديثة من PyTorch لم تعد تدعمها).
   * **Internet** ← **On** (لتثبيت Unsloth وتنزيل Qwen3).
3. **Add Input** ← **Your Work / Datasets** ← اختر `dst-ai-training`.
   الدفتر يبحث عن الملفات الستة تحت `/kaggle/input/` بأي اسم كانت المجموعة.

## 4) التشغيل

* الأفضل: **Save Version** ← **Save & Run All (Commit)** ← **Save**. يعمل في الخلفية؛ تتابعه من صفحة الدفتر.
* أو للتجربة: **Run All** داخل المحرر (يجب أن تبقى الصفحة مفتوحة).

ماذا تتوقع:
* الخلية 1 تطبع مسار كل ملف من الستة. إن ظهر `Missing in /kaggle/input` ← لم تُضف المجموعة (الخطوة 3.3).
* الجزء 1 (مولّد الزخارف) ≈ 40–60 دقيقة، ويُحفظ ملفاه فوراً عند انتهائه.
* الجزء 2 (عقل الفهم) ≈ 30–45 دقيقة + تصدير GGUF ≈ 10 دقائق.
* حصة Kaggle المجانية ≈ 30 ساعة GPU في الأسبوع، وأقصى مدة للجلسة 12 ساعة.

## 5) تنزيل النتائج ونسخها إلى DST_AI/models

1. بعد انتهاء التشغيل: افتح الدفتر ← آخر Version ← تبويب **Output** ← المجلد `DST_AI_models`.
2. نزّل:
   * `motifgen.npz` و `motif_bank.npz`
   * ملف `dst-ai-planner…Q4_K_M.gguf` (≈2.5 GB)
3. على حاسوبك:
   * ضع `motifgen.npz` و `motif_bank.npz` في `DST_AI\models\` (أنشئ المجلد إن لم يوجد).
   * ملف `.gguf`: **LM Studio** ← `lms import <الملف>.gguf`، أو **Ollama** ← ضعه في `DST_AI\training\`
     بجانب `Modelfile` باسم `dst-ai-planner.Q4_K_M.gguf` (هذا ما يقرؤه سطر `FROM`) ثم:

```powershell
ollama create dst-ai-planner -f training/Modelfile
```

4. افتح DST_AI: في الشريط الجانبي يظهر «مولّد الزخارف: جاهز» و «عقل الفهم: dst-ai-planner».

## مشاكل شائعة

| المشكلة | الحل |
|---|---|
| `NO GPU` في خلية الإعدادات | Settings ← Accelerator ← GPU T4 x2، ثم أعد التشغيل |
| فشل `pip install unsloth` | Internet غير مفعّل أو الهاتف غير موثّق |
| `CUDA out of memory` في الجزء 2 | أعد التشغيل كاملاً (الجزء 1 يحرّر الذاكرة)، أو خفّض `per_device_train_batch_size` إلى 4 |
| لا يظهر ملف `.gguf` في Output | التصدير فشل: ابحث عن الخطأ في سجل الخلية «Export to GGUF» |
| تحذير `design files are attached` | أضفت ملفات تصميم للمجموعة بالخطأ: احذفها من Kaggle (لا حاجة لها) |
