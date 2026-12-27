# DST_AI — hand-over for AI agents

Read this first if you are an AI agent (Claude, Codex, Gemini, opencode…) continuing work on DST_AI.
Last updated: 2026-12-12. Per-part details (Arabic, for the user): `dst_ai/*/NOTES_AR.md`, `training/NOTES_AR.md`.

## 1. What the program is
Offline Windows desktop program (Python 3.12, Tkinter, numpy) that **designs machine-embroidery files**
(DST, plus PES/JEF/EXP/VP3 via pyembroidery and Wilcom EMB via the locally installed Wilcom engine) for
**Algerian traditional garments**: karakou pieces (neck رقبة, sleeve كم, braid ضفيرة/dfara, back ظهر, sarouel),
13 garments (fergani, annabi, kabyle, chedda, caftan, gandoura…), shapes and lettering, image → embroidery,
manual (Wilcom-like) designer. It learns from the user's own DST library. Everything runs locally.

The user writes in Algerian Arabic (darija), sometimes French/English. **Reply in Arabic**, short, concrete.

## 2. Hard rules from the user
1. **Design files are private.** The repo `houssem2055/DST_AI` was made **private** on 2026-12-12 and the user then
   asked to upload the designs and models too (branch `designs-models-2026-12-12-1214`). Still: never upload
   designs anywhere else (no public sites, no other repos, no Kaggle except the extracted-features dataset).
2. **Never commit secrets.** `cache/settings.json` holds the LM Studio API token (`lmstudio_token`). It stays out of git.
   Never type tokens/keys yourself — the user saves them (see §7).
3. **Each finished version → new dated branch + PR**, e.g. branch `kaggle-training-2026-12-12-1207`,
   title "Kaggle training — 2026-12-12 12:07". Do not push to `main`, never merge yourself.
4. Several sessions may share the checkout `C:\Users\djall\Desktop\DST-AI`: **do not switch branches, stash or
   reset**. To publish without switching, use a temporary index (`GIT_INDEX_FILE` + `commit-tree`) or a separate
   `git worktree` outside `Desktop/2026` (that folder is the design library and is scanned).
5. The user's design files (MEGA/Telegram/DST_Files and `Desktop/2026`) are their own work; usable as templates.

## 3. Layout
```
DST_AI/
  app.py, dst_cli.py, mcp_server.py, تشغيل.bat   thin launchers
  dst_ai/
    ai/       brain.py (router + planner LLM client), lexicon.py, motifgen.py (motif GPT, numpy runtime), motif_judge.py
    design/   karakou.py (request → piece), composer.py, remix.py (learned template), generative.py («جديد كلياً»),
              garments.py, geometric.py, designer.py (shapes/text), digitize.py (image), manual.py + stitch_types.py
    engine/   embroidery_engine.py (stitches, DST writer), rules.py (machine safety), quality.py (judge),
              precision.py (read-back check), production.py (hoop split, basting, quote, mockup), wilcom.py (EMB)
    patterns/ sizing_table.py (36–54), pattern_masks.py (safe zones), compatibility_matrix.py, full_set.py
    data/     library.py (index of the user's DST library, cut into motifs; cache/library.pkl)
    ui/       app.py (main window), manual_ui.py (manual designer tab), i18n.py (ar/fr/en)
    cli/      dst_cli.py (JSON CLI), mcp_server.py (MCP stdio server)
  training/   datasets, Colab + Kaggle notebooks, evaluate.py          (see training/NOTES_AR.md)
  agents/, skill/   the "dst-designer" skill for Claude and other agents (two copies, keep in sync)
  docs/       Arabic guides (GARMENTS, PATTERNS, TECHNIQUES, MACHINE_GUIDE, KAGGLE)
  tests/      test_heritage_patterns.py, test_manual.py, test_manual_ui.py (plain scripts: python tests/x.py)
  cache/      (ignored) library.pkl, remix caches, settings.json (token!), motif_ref.npz
  models/     (ignored) motifgen.npz, motif_bank.npz, dst-ai-planner.Q4_K_M.gguf
```
Library folder (setting `library`): `C:\Users\djall\Desktop\2026` (≈1,600 design files: karakou/, USBMACHINE/,
ESD-USB/, gandoura/, caftan/, root). Generated outputs go to `Desktop/2026/تصاميم_جديدة/`.

## 4. Run / test
```powershell
python app.py                                   # GUI
python dst_cli.py design "رقبة كاراكو بالورود" -o out.dst --png out.png
python tests/test_heritage_patterns.py          # prints N/N نجحت ; exit 1 on failure
python tests/test_manual.py
python training/evaluate.py --backend rules     # parser accuracy (val.jsonl)
python training/evaluate.py --backend planner   # needs LM Studio running with dst-ai-planner
```
No pytest installed; tests are plain scripts.
Last run 2026-12-12: test_heritage_patterns **30/30**, test_manual **64/64** (test_manual_ui needs a display, not run).

## 5. The two trained models (state 2026-12-12)
| model | file | trained | result |
|---|---|---|---|
| Motif generator (6.2M GPT) | `models/motifgen.npz` + `models/motif_bank.npz` | Kaggle T4, 15k steps | best val loss 2.208; bank 2,065 motifs (leaf/swirl/dot 600, **flower 176, cluster 89**) |
| Planner «عقل الفهم» (Qwen3-4B-Instruct-2507 + LoRA) | `models/dst-ai-planner.Q4_K_M.gguf` (2.5 GB) | Kaggle T4, 2 epochs | **100 % exact on 100 val sentences, all 12 languages** (`evaluate.py --backend planner`, via LM Studio) vs rules parser 33 % |

- Training: `training/train_all_kaggle.ipynb` (built by `training/build_kaggle_notebook.py` from `train_all_colab.ipynb`).
  Dataset prepared by `python training/prepare_kaggle_dataset.py` (6 files, extracted features only), uploaded as the
  private Kaggle dataset `berkanehaithem/dst-ai-training`; notebook `berkanehaithem/dst-ai-train-all`.
  Kaggle CLI is installed; the token lives in `~/.kaggle/access_token` (user-managed).
- Planner serving: LM Studio (`lms`), model imported as `dst-ai-planner` (hard link to `models/`). Server
  `http://127.0.0.1:1234` requires auth; `brain.py` sends `cache/settings.json → lmstudio_token` (or env `LM_API_TOKEN`).
  `lms server start` + `lms load dst-ai-planner -y` before use. Ollama is not installed (brain tries it first).
- Qwen3 prefixes an empty `<think></think>`; `brain.ask_planner` already slices `{…}`.

## 6. Known problems / resolved status (updated 2026-12-17)
1. **Upgraded AI stack (`dst_ai/ai/`):**
   - `retriever.py`: Visual & structural 580-D RAG index over `cache/garment_vision.npz` + `garment_labels.json` (**3,769** indexed designs, `<30 ms` lookup via `search_by_pattern`, `search_by_image`, `search_by_spec`).
   - `motifgen.py` & `motif_judge.py`: Standalone + repo-root bootstrap, `NATIVE_SIZE_RANGE`, `MAX_NEW_BY_KIND` (`10-20x` faster fresh neural sampling), density-safe `_scale_pieces_to_size()`, and `min_pts` dot/cluster support so `MG.generate(fresh=True)` succeeds across **all 5 kinds** (`flower`, `leaf`, `swirl`, `dot`, `cluster`) and `python dst_ai/ai/motif_judge.py selftest` passes cleanly.
   - `self_improve.py`: UCB1 Multi-Armed Bandit across all **16 couture garments**, `top_seeds()` multi-seed exploration, `_connect_segs()` continuous stitch chaining so genetic `learned_priors` learn **all 5 motif kinds** (`flower`, `leaf`, `swirl`, `dot`, `cluster`) and feed `generative.motif()`.
   - `brain.py` & NLU (`designer.py`, `karakou.py`): Fixed `'sans'` negation, 2-word shapes (`"media luna"`), explicit color preservation in nested layouts, `kabyle` family/technique disambiguation, garment size extraction, all-15 multimodal `make_from_photo`, and `ai_self_test()` (`dst_cli.py ai-test` / MCP `ai_status {run_self_test:true}`).
   - Offline rule NLU = **100.0%** (`400/400`) on `val.jsonl` and **100.0%** (`994/994`) on `media_planner_val.jsonl`; training notebooks (`train_motifgen_colab.ipynb`, `train_all_colab.ipynb`, `train_all_kaggle.ipynb`, `train_vision_kaggle.ipynb`) and `kaggle_upload/` (`86 MB`, `126,017` motifs) ready.
2. **Production, Software v2.0 & UI/Couture upgrades:**
   - **Packaging & GitHub Dependency Graph:** `pyproject.toml` v2.0.0 (`dst-ai`, `dst-ai-cli`, `dst-ai-mcp`), `setup.cfg`, `requirements.txt` + `requirements-training.txt`, `.github/dependabot.yml`, `.github/workflows/ci.yml`, dynamic `dst_ai.output_dir()` / `DST_AI_LIBRARY` env support, resilient `تشغيل.bat`.
   - **Engine & Production:** 2-opt trim optimizer, satin auto-split, hotspot relief, `auto_repair_all`, TrueView 3D rasterizer with jump/hoop overlays (`rasterize_trueview`), `THREAD_CHARTS` (`madeira_40`, `isacord_40`) + `match_thread` + HTML workshop tech-sheet (`production_worksheet`) + SVG, density-safe `transform_pattern`, universal `load_any_pattern` + `batch_convert`, unified **15-garment** catalog across `garments.py`, `compatibility_matrix.py`, and `full_set.py` (including `qachabiya` and `burnous`), couture full sets (`couture_full_garment_set`), Pro Manual tools + `ManualScreen.load_pattern`.
   - **Studio UI/UX & Trilingual i18n:** Interactive `Preview` (mouse-wheel zoom, pan, fit 1:1, TrueView 3D toggle, hoop/jump overlays, stitch scrubber, transform popup, Open-in-Manual, Madeira/Isacord `_الألوان.txt` + `Inspector` thread table), `LibraryScreen` (family filter, Visual Similarity search, Open in Manual, Batch Convert dialog), global shortcuts (`Ctrl+S`, `F5`, `Ctrl+0`), full `ar`/`fr`/`en` translations in `i18n.py`.
   - **CLI & 20 MCP Tools:** CLI commands (`ai-status`, `similar`, `smart-photo`, `worksheet`, `analyze-photo`, `convert`, `transform`, `doctor`) & MCP tools (`ai_status`, `find_similar`, `design_from_photo`, `couture_full_set`, `production_worksheet`, `split_hoop`, `analyze_photo`, `convert_format`, `transform_design`, `doctor`).
3. From design sessions: verify visually via PNG (`preview`). GitHub LFS max file size is 2 GB: on the data branch the GGUF is split into `.part00/.part01`.

## 7. Things only the user can do
Create/paste API tokens (Kaggle, LM Studio), phone-verify Kaggle, change LM Studio security settings, merge PRs.
Give them a PowerShell command to run (e.g. `getpass` into `cache/settings.json`) instead of handling secrets.

## 8. Open PRs (2026-12-12)
#6 garments new design · #7 develop (UI/manual/image) · #8 garment patterns 36–54 · #9 Kaggle training (stacked on #8)
· data branch `designs-models-2026-12-12-1214` (designs + models, LFS).
