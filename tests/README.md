# ✅ دليل حزم الاختبارات الآلية (`tests/`)

> يضمّ المشروع حزم اختبارات شاملة تغطي المحرك، الذكاء الاصطناعي، الواجهة، التراث الجزائري، وأدوات الإنتاج.

---

## الحزم المتوفرة

| الملف | ما يختبره | أمر التشغيل |
|---|---|---|
| `test_software_upgrade.py` | المسارات الديناميكية، `TrueView 3D`، `rasterize_heatmap`، `Madeira/Isacord`، التحويل والتكبير، الـ 15 زيّاً، `i18n`، CLI (`doctor/convert/transform/variations`)، MCP (21 أداة)، والواجهة | `python -u tests/test_software_upgrade.py` |
| `test_ai_upgrade.py` | `VisualDesignRetriever`، `motif_judge`، `motifgen`، `self_improve`، الجينات المتعلّمة، `brain` (`make_from_photo`, `make_variations`, `repair_and_optimize`)، الدفاتر، وCLI/MCP | `python -u tests/test_ai_upgrade.py` |
| `test_heritage_patterns.py` | توافق الأزياء التراثية والقطع والمقاسات بدون تداخل | `python -u tests/test_heritage_patterns.py` |
| `test_manual.py` & `test_manual_ui.py` | محرّر الرسم اليدوي، الساتان، التعبئة، والواجهة التفاعلية | `python -u tests/test_manual.py` |
| `test_worldclass.py` & `test_max_features.py` & `test_upgrades.py` | المزايا المتقدمة، تقسيم الطارة، الأداء، وسلامة الماكينة | `python -u tests/test_worldclass.py` |

## فحص سريع موحّد عبر CLI
```powershell
python -u dst_cli.py ai-test
python -u dst_cli.py doctor
```
