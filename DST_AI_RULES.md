# قواعد وذاكرة مشروع DST-AI (لحفظ السياق ومنع فقدان التفاصيل)

> هذا الملف مرجع دائم للقواعد والقرارات والبنية المعتمدة في مشروع `DST-AI` (متطابق مع `.agent/rules/dst_ai_rules.md`) لحفظ كل شيء عند انتهاء أو ضغط السياق (Context).

---

## 1. القواعد الصارمة (Hard Rules)
1. **عدم الرفع التلقائي (`git push`):** لا تقم أبداً بـ `git push` إلا إذا طلب المستخدم ذلك صراحةً.
2. **عدم التدريب التلقائي:** لا تبدأ أي تدريب على Kaggle أو محلياً إلا بعد موافقة المستخدم الصريحة.
3. **حماية ملفات المستخدم الأصلية والأسرار:**
   - لا تعدّل ولا ترفع أبداً مجلدات التصاميم الخام (`C:\Users\djall\Desktop\2026`, `patrron/`, `رقبة كاراكو فتلة`) ولا ملف الإعدادات (`cache/settings.json`).
4. **البيئة والطرفية (Windows / PowerShell 5.1):**
   - استخدم `;` بدلاً من `&&` أو `||` في PowerShell 5.1.
5. **أسلوب الرد:**
   - الردود بالعربية المختصرة والواضحة، مع روابط ملفات قابلة للنقر (`file:///C:/Users/djall/Desktop/DST-AI/...`).
   - عدم ذكر أي نتيجة اختبار أو مسار أو سلوك إلا بعد التحقق الفعلي منه في الملفات أو المخرجات.

---

## 2. قواعد محرك التصميم والتطريز
1. **توليد تصاميم جديدة دائماً:**
   - الافتراضي في `dst_ai/ai/brain.py` هو توليد تصميم جديد كلياً (`seed=None`)، ولا يتم الرجوع للمكتبة القديمة إلا إذا طلب المستخدم صراحةً (`_wants_old_library(text)`: مثل `"من المكتبة"`، `"قديم"`، `"من عندي"`).
2. **الطقم الكامل لجميع الأجزاء:**
   - عند طلب `"كامل"` أو `"طقم"` أو `"كل الأجزاء"` يولّد `brain.py` + `couture.py` (`couture_full_garment_set`) جميع القطع المتناسقة معاً (مثل الجبة القبائلية: `bodice, back, sleeve_right, sleeve_left, belt, hem_border`).
3. **أساليب الجبة القبائلية (`kabyle_bodice_rich` في `dst_ai/design/couture.py`):**
   - `amazigh_meander` (الحلزون الأمازيغي المربع المستوحى من `photo_11`)
   - `diamond_tapestry` (شبكة المعينات الكاملة)
   - `trained_floral_u` و `trained_floral_v` (أغصان متموجة + زخارف من `motif_bank.npz`)
   - `v_chevron_wings` (رقبة V بأجنحة قبائلية)
   - `layered_bands_classic` (أشرطة قبائلية كثيفة متراصة)
4. **جودة الماكينة:**
   - الحفاظ على `R.autofix` و`R.ensure_tie_ins` و`R.optimize_trims` مع **0 غرز** في هامش الخياطة.

---

## 3. بنية الذكاء الاصطناعي الموحّدة (`DST-AI Unified`)
يُعرض الذكاء في الواجهة (`SettingsScreen`) كنموذج واحد موحّد **`DST-AI Unified`** (`brain.unified_status()` / `brain.ensure_planner_server()`), ويعمل في الخلفية عبر:
1. **المخطط النصي (`dst-ai-planner`):** `models/dst-ai-planner.Q4_K_M.gguf` (مدرَّب على 21,967 مثالاً تشمل 1,055 أسلوباً) — مستورد في LM Studio (`local/dst-ai-planner`).
2. **نموذج الرؤية واللغة (`dst-ai-vision`):** `models/dst-ai-vision.Q4_K_M.gguf` + `models/dst-ai-vision.F16-mmproj.gguf` (`Qwen2.5-VL-3B-Instruct`) — مستورد في LM Studio (`local/dst-ai-vision`) لتحليل الصور والفيديوهات وتحديد مربع التطريز (`bbox`).
3. **عزل التطريز ومصنّف الأساليب (`dst_ai/ai/embroidery_vision_ai.py`):**
   - `models/embroidery_vision_ai.npz` (`EmbroiderySegNet`) — عزل خيوط التطريز عن الخلفية والوجه.
   - `models/vision_style_clf.npz` (`VisionStyleClassifier`) — مدرَّب على **13,967** صورة وإطار فيديو عبر **1,055 أسلوباً** (`gandoura, blouza, kabyle, karakou, fergani, caftan`).
4. **مولّد وبنك الزخارف:** `models/motifgen.npz` + `models/motif_bank.npz`.
5. **تحويل الصور والفيديوهات الضعيفة (`dst_ai/design/digitize.py` + `ImageScreen`):**
   - استخراج أوضح إطار من الفيديو (`extract_best_video_image`) + تحسين الضبابية والتباين (`enhance_low_quality_image`) + عزل التطريز (`isolate_embroidery_rgb` / `EmbroiderySegNet`).

---

## 4. ملفات التدريب والاختبارات المرجعية
- **استخراج الأساليب من الصور والفيديوهات:** `training/extract_media_styles.py` ← ينتج `cache/all_media_features.npz`, `cache/media_styles_catalog.json`, `cache/media_styles_summary.md`, `training/data/styles_planner_train.jsonl`.
- **مولّد بيانات المخطط:** `training/make_dataset.py` ← `training/data/train.jsonl` + `val.jsonl`.
- **تدريب Kaggle الشامل:** `training/kaggle_kernel/dst-ai-train-all.ipynb` (Kernel: `berkanehaithem/dst-ai-train-all`, Dataset: `berkanehaithem/dst-ai-training`).
- **الاختبارات الأساسية:**
  - `python tests/test_software_upgrade.py` (14/14)
  - `python dst_cli.py ai-test`
  - معاينات ونتائج الـ 100 اختبار محفوظة في `cache/test_100_results/`.
