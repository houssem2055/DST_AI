# 👗 الأزياء الجزائرية الـ 15 والتصاميم والأنماط (`dst_ai/design/` & `dst_ai/patterns/`)

> شرح تفصيلي لنظام توليد الأزياء التراثية، مصفوفة التوافق التراثي، قوالب الفصالة والمقاسات، والأشكال الهندسية.

---

## 1. توحيد الكتالوج عبر 3 طبقات (`15/15`)

تم توحيد جميع الأزياء الوطنية الجزائرية الـ **15** عبر ثلاث وحدات مترابطة:
1. **`dst_ai/design/garments.py` (`G`):** تعريف كل زيّ (الاسم، المنطقة، الكلمات المفتاحية بالعربية والدارجة والفرنسية، القماش، القطع المسموحة، وطريقة البناء).
2. **`dst_ai/patterns/compatibility_matrix.py` (`MATRIX`):** قواعد منع الخلط التراثي (ما التقنيات المسموحة والممنوعة لكل زي، مثل عدم خلط الرقبة التقليدية بالضفيرة القسنطينية أو تقنية لا تنتمي للزي).
3. **`dst_ai/patterns/full_set.py` (`PIECE_CUTS`):** أبعاد الفصالة والقصّات لكل قطعة حسب المقاس (`36–54`) لضمان عدم سقوط أي غرزة داخل هامش الخياطة.

---

## 2. مصفوفة الأزياء والقطع والأقمشة

| المعرّف | الزي | المنطقة | القطع الرئيسية | التقنية / الأسلوب |
|---|---|---|---|---|
| `karakou` | الكاراكو العاصمي | الجزائر العاصمة | `neck`, `sleeve`, `dfara`, `back`, `trousers` | فتلة / مجبود / طرز عاصمي |
| `kabyle` | الجبة القبائلية | القبائل | `chest`, `sleeve`, `hem`, `belt` | هندسي ملوّن (`traditional` / `modern`) |
| `caftan` | القفطان الجزائري | وطني / تلمسان | `front`, `chest`, `hem`, `sleeve` | فتلة / مجبود / طرز ملكي |
| `fergani` | الفرقاني القسنطيني | قسنطينة | `front`, `chest`, `sleeve` | مجبود قسنطيني |
| `blouza` | البلوزة الوهرانية | وهران | `yoke`, `sleeve`, `hem` | طرز وهراني / خرز |
| `chedda` | الشدة التلمسانية | تلمسان | `front`, `collar`, `cuff` | مجبود وخرز تلمساني |
| `annabi` | القندورة العنابية | عنابة | `bodice`, `sleeve`, `hem` | فتلة عنابية / لؤلؤ |
| `tuareg` | اللباس التارقي | الهقار والطاسيلي | `chest`, `trim`, `medallion` | رموز هندسية تارقية |
| `melhfa_chaouia` | الملحفة الشاوية | الأوراس | `bodice`, `border`, `brooch` | رموز أمازيغية شاوية |
| `melhfa_nailia` | الملحفة / الفستان النايلي | أولاد نايل | `bodice`, `trim`, `sleeve` | زخارف نايلية متناظرة |
| `qachabiya` | القشابية الجزائرية | الهضاب والأطلس | `placket`, `hood_trim`, `cuff` | ضفيرة وزخرفة صوفية |
| `burnous` | البرنوس الجزائري | وطني تقليدي | `front_trim`, `hood_trim`, `border` | فتلة / ضفيرة تقليدية |
| `bedroun` | البدرون العاصمي | الجزائر العاصمة | `bodice`, `jacket`, `trousers` | فتلة / طرز عاصمي |
| `melhfa_sahara` | الملحفة الصحراوية | الجنوب الكبير | `bodice`, `border` | تطريز صحراوي خفيف |
| `haik` | الحايك الجزائري | تقليدي عريق | `bodice`, `border` | تطريز حريري/معدني رقيق |

---

## 3. محرّكات التوليد داخل `dst_ai/design/`

| الملف | الوظيفة |
|---|---|
| `couture.py` | مولّدات الكوتور الجديدة 100% الخالية من التداخل (`karakou_jacket_new`, `kabyle_bodice_rich`, `caftan_front_new`, `fergani_bodice_new`, `blouza_yoke_new`, `chedda_front_new`, `annabi_bodice_new`, `tuareg_chest_new`, `chaoui_melhfa_new`, `nailia_dress_new`, `qachabiya_burnous_new`, `couture_full_garment_set`) |
| `karakou.py` | محلّل ومولّد قطع الكاراكو بالاعتماد على المكتبة المفهرسة أو المحرّك الإجرائي |
| `designer.py` | محلّل ومولّد **19 شكلاً هندسياً** (`circle`, `oval`, `square`, `rectangle`, `triangle`, `star`, `heart`, `hexagon`, `pentagon`, `octagon`, `diamond`, `flower`, `crescent`, `cross`, `arrow`, `drop`, `ring`, `crown`, `butterfly`) + تداخل الأشكال والنصوص بخطوط ويندوز |
| `digitize.py` | رقمنة الصور (`image_to_pattern_exact`) إلى غرز تعبئة وساتان بحدود خارجية مع حساب نسبة المطابقة الشكلية `fidelity_pct` |
| `generative.py` & `composer.py` | تركيب الأغصان والوحدات الزخرفية مع اتباع الجينات المتعلّمة من `self_improve` |
| `manual.py` & `stitch_types.py` | بنية الكائنات اليدوية (`Satin`, `Fill`, `Run`, `Motif`) وتوليد غرزها بدقة |
