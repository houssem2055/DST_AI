# 🧠 معمارية الذكاء الاصطناعي في **DST_AI** (`dst_ai/ai/`)

> شرح تفصيلي لجميع وحدات الذكاء الاصطناعي، تدفّق البيانات، نماذج التوليد والتمييز، ونظام التعلّم الذاتي.

---

## 1. خريطة التدفق الكامل (`brain.py`)

```mermaid
flowchart LR
    P["طلب المستخدم (نص / صورة)"] --> U["understand()"]
    U -->|قواعد لغوية + معجم 8 لغات| INT["صيغة داخلية موحّدة"]
    U -->|اختياري: LM Studio / Ollama| GGUF["dst-ai-planner.gguf"]
    GGUF --> P2I["plan_to_internal()"]
    INT & P2I --> BC["_build_candidate()"]
    BC -->|karakou / garment| CT["couture.py / karakou.py / garments.py"]
    BC -->|simple| DZ["designer.py (19 شكلاً + نصوص)"]
    CT & DZ --> AF["R.autofix() + quality.evaluate()"]
    AF -->|Critic Best-of-N| OUT["أفضل تصميم مفحوص + info"]
```

---

## 2. الوحدات الست في `dst_ai/ai/`

### أ. المنسّق المركزي (`dst_ai/ai/brain.py`)
| الدالة | الوظيفة | المخرجات |
|---|---|---|
| `understand(text, use_llm=True)` | تحليل الطلب متعدد اللغات وتحديد الوضع (`karakou`, `garment`, `simple`) | قاموس موحّد للحقول |
| `make(text, lib=None, seed=None, ...)` | توليد تصميم مع حلقة **Critic Best-of-N** واختيار أعلى درجة | `(pat, summary, name, info)` |
| `make_variations(text, count=3, ...)` | توليد عدة بدائل متمايزة ومرتبة تنازلياً حسب درجة الحَكَم | قائمة قواميس مرتّبة |
| `make_from_photo(image_path, text='', mode='auto')` | تحليل صورة موديل، استرجاع مشابهات RAG، ثم كوتور أو رقمنة + تحسين القفزات | `(pat, summary, name, info)` |
| `suggest_prompts(query='')` | اقتراحات ذكية جاهزة حسب الكلمة المفتاحية | قائمة نصوص |
| `repair_and_optimize(pat, fabric='velvet')` | تشغيل `auto_repair_all` مع إعادة تقييم الحَكَم | `(pat, report)` |
| `ai_report()` و`ai_self_test()` | فحص حالة جميع النماذج وتشغيل اختبار ذاتي شامل | تقرير JSON |

### ب. المعجم متعدد اللغات (`dst_ai/ai/lexicon.py`)
- يغطي **8 لغات** + الدارجة الجزائرية والأرابيزي: العربية الفصحى، الدارجة (`dz`)، الفرنسية، الإنجليزية، الإسبانية، التركية، الألمانية، الإيطالية.
- يغذّي قواميس الأشكال (`SHAPES` — تشمل `crown`/`تاج` و`butterfly`/`فراشة`) والألوان (`COLORS`) والأقمشة والزخارف تلقائياً.

### ج. مولّد الزخارف المتجهي (`dst_ai/ai/motifgen.py`)
- يعتمد على شبكة عصبية **ONNX** (`models/motifgen.onnx` أو `motifgen.npz`) مع **بنك زخارف جاهز** (`models/motif_bank.npz`).
- يولّد 5 أنواع أساسية: `flower`, `leaf`, `swirl`, `dot`, `cluster`.
- يفرض قيود الماكينة أثناء التوليد: منع القفزات المتتالية، منع الخروج المبكر قبل حد الطول، وضبط `EOS`.

### د. الحَكَم الإدراكي للزخارف (`dst_ai/ai/motif_judge.py`)
- يحسب بصمة شكلية متعددة الأبعاد لكل زخرفة ويقارنها بمرجع **`cache/motif_ref.npz`** (أكثر من **190,000** وحدة مستخلصة من مكتبة المستخدم).
- يتحقق من النعومة (`smoothness`)، التوازن، وجودة التكوين (`composite_quality`) مع دالة `select_diverse_top` لاختيار أفضل الزخارف المتنوعة.

### هـ. الاسترجاع البصري والهيكلي (`dst_ai/ai/retriever.py`)
- `VisualDesignRetriever`: يفهرس التصاميم بالصورة المصغرة والخصائص الهندسية في `cache/retriever.npz` (**3,769+ تصميماً**).
- يتيح البحث عن أقرب تصاميم من مكتبتك خلال `< 0.2` ثانية مع تصفية اختيارية حسب العائلة (`family`) أو القطعة (`piece`).

### و. التعلّم الذاتي المستمر (`dst_ai/ai/self_improve.py`)
- يستخدم خوارزمية **UCB1** لاستكشاف البذور والجينات الزخرفية المثلى عبر **16 قطعة كوتور** و**5 أنواع زخرفية**.
- يحفظ أفضل النتائج في `cache/self_improve_state.json` (`learned_priors` + `champions`) لتستخدمها `generative.py` و`brain.py` تلقائياً.
