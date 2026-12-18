# 🖥️ واجهة الاستوديو، سطر الأوامر، وخادم MCP (`dst_ai/ui/` & `dst_ai/cli/`)

> دليل عملي لجميع شاشات التطبيق الرسومي، الترجمة الثلاثية، أوامر CLI، وأدوات خادم MCP الـ 21.

---

## 1. واجهة الاستوديو (`dst_ai/ui/app.py` + `manual_ui.py` + `i18n.py`)

### الشاشات الرئيسية في `App`
| الشاشة | الوظيفة |
|---|---|
| **`DesignScreen`** | كتابة الطلب بأي لغة، توليد التصميم، زر **`3 اقتراحات`** للمقارنة الفورية بين 3 بدائل، وشريط سجل الطلبات السابقة |
| **`CoutureScreen`** | تصفّح الأزياء الـ **15**، اختيار القطعة والمقاس (`36–54`)، أو توليد الطقم كاملاً بملفات `.dst` وورقات الإنتاج |
| **`GarmentsScreen`** | توليد قطع الكتالوج التراثي من المكتبة أو المحرك الإجرائي |
| **`ImageScreen`** | رفع صورة موديل/زخرفة، تحليلها تلقائياً، وتوليد كوتور مشابه بالذكاء أو رقمنة مطابقة |
| **`ManualScreen` (`manual_ui.py`)** | محرر رسم يدوي متكامل: أدوات الرسم، الساتان، التعبئة، التماثل، التدوير، والطبقات |
| **`LibraryScreen`** | البحث السريع في مكتبة التصاميم المفهرسة والمعاينة الفورية |
| **`SettingsScreen`** | إعداد مسار المكتبة، اللغة (`ar` / `fr` / `en`)، نموذج المخطط، وتشغيل خادم LM Studio |

### شريط المعاينة التفاعلي (`Preview`)
- **`▶ محاكاة التطريز` (`simulate`):** تشغيل حي لمسار الإبرة مع شريط تمرير للنسبة المئوية.
- **`3D واقعي` (`toggle_trueview`):** معاينة ملمس الخيط والإضاءة الثلاثية الأبعاد.
- **`خريطة الكثافة` (`toggle_heatmap`):** تلوين مناطق ضغط الإبرة (`1–3` سماوي، `4–6` ذهبي، `≥7` أحمر).
- **`تخفيف الكثافة` (`relieve_density_now`):** تخفيف الغرز المكدّسة في الخلايا الحمراء بضغطة واحدة.
- **`🎨 ألوان` (`palette_menu`):** تطبيق فوري لـ 5 لوحات ألوان جزائرية تقليدية (`ذهبي ملكي`, `فتلة فضي`, `كاراكو ذهبي وعنابي`, `قبائلي أصيل`, `تارقي نيلي وفضي`).
- **`↻ تحويل`:** تكبير/تصغير آمن، تدوير `90°`، ومرآة أفقية/رأسية.

---

## 2. واجهة سطر الأوامر (`dst_ai/cli/dst_cli.py`)

| الأمر | الوصف المختصر | مثال سريع |
|---|---|---|
| `design` | تصميم من وصف نصي | `python -u dst_cli.py design "قلب أحمر 8 سم" -o heart.dst` |
| `variations` | توليد K اقتراحات مرتّبة بالجودة | `python -u dst_cli.py variations "سترة كاراكو جديد كلياً" --count 3 -o vars/` |
| `smart-photo` | كوتور أو رقمنة من صورة + نص | `python -u dst_cli.py smart-photo img.jpg -o out.dst --mode auto` |
| `couture` | توليد قطعة كوتور أو طقم كامل `--full-set` | `python -u dst_cli.py couture --kind karakou --full-set -o set42/` |
| `garment` | عرض الكتالوج أو توليد زيّ من الكتالوج | `python -u dst_cli.py garment caftan -o out/` |
| `optimize` | تقليل القصّات + تخفيف التكدّس | `python -u dst_cli.py optimize in.dst -o opt.dst` |
| `check` | فحص الماكينة + `--fix --deep` للإصلاح الشامل | `python -u dst_cli.py check in.dst --fix --deep -o fixed.dst` |
| `convert` | تحويل جماعي بين 9 صيغ (`dst,pes,jef,exp,vp3,emb,svg,png,html`) | `python -u dst_cli.py convert in.dst -o conv/ --to pes,svg,png` |
| `transform` | تحجيم/تدوير/مرآة/إعادة تلوين + جدول خيوط `--threads` | `python -u dst_cli.py transform in.dst -o tr.dst --scale 1.2 --threads` |
| `worksheet` | توليد ورقة عمل الورشة HTML + SVG | `python -u dst_cli.py worksheet in.dst -o sheet.html --svg out.svg` |
| `split` | تقسيم تصميم أكبر من الطارة مع علامات `+` | `python -u dst_cli.py split big.dst --hoop 200x300 -o parts/` |
| `similar` | البحث عن أقرب تصاميم في المكتبة | `python -u dst_cli.py similar img.jpg --top 5` |
| `ai-status` / `ai-test` / `doctor` | تقارير الحالة والفحص الشامل | `python -u dst_cli.py doctor` |

---

## 3. خادم MCP (`dst_ai/cli/mcp_server.py` — 21 أداة)

يدعم بروتوكول JSON-RPC عبر `stdin/stdout` لتشغيل جميع قدرات الاستوديو من أي وكيل ذكي:
- **التصميم:** `design`, `generate_variations`, `image_to_design`, `design_from_photo`, `couture`, `couture_full_set`, `garment`, `compare_garments`
- **الفحص والإنتاج:** `check_design`, `optimize_design`, `transform_design`, `convert_format`, `production_worksheet`, `split_hoop`, `preview`
- **الذكاء والبحث:** `analyze_photo`, `find_similar`, `search_library`, `self_improve`, `ai_status`, `doctor`
