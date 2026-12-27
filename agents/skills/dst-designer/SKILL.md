---
name: dst-designer
description: Design, check and fix machine-embroidery files (DST/PES/JEF/EXP/VP3, and Wilcom EMB through the locally installed Wilcom engine) offline with the user's local DST_AI program - Algerian karakou pieces (neck/رقبة, sleeve/كم, braid/ضفيرة, back/ظهر, trousers/سروال) built from the user's own DST library, collision-free brand-new couture pieces across all 15 Algerian traditional garments (karakou, caftan, fergani, annabi, kabyle, chedda, blouza, chaoui, nailia, tuareg, qachabiya, burnous...), mega panels up to 3M stitches, shapes and lettering, high-fidelity image/logo to embroidery (with shape_fidelity %), trim optimization, garment comparison, EMB↔DST conversion, autonomous 10,000-cycle self-improvement, and machine-safety checks. Use for any embroidery / تطريز / طرز / brodage / broderie / DST / EMB / Wilcom / كاراكو / قندورة request, in any language or dialect.
---

# DST designer (DST_AI)

The user's program is at `C:\Users\djall\Desktop\DST-AI` (offline, git repo; the old copy in `Desktop\2026\DST_AI`
is no longer the working folder). Their design library is `C:\Users\djall\Desktop\2026` (set in `cache\settings.json`). Always use the program; never hand-write stitch data.

**Tools:** prefer the `dst-ai` MCP server when connected. Otherwise run the CLI from the DST_AI folder:
`PYTHONIOENCODING=utf-8 python dst_cli.py <command> ...` (prints one JSON object).

## 1. Pick the job

| The user wants | MCP | CLI |
|---|---|---|
| A karakou piece / any free request | `design {text}` | `design "<text>" -o <out.dst> --png <out.png>` |
| Brand-new collision-free couture (0 seam/overlap) | `couture {kind, size, density, zipper?}` | `couture <kind> --size 42 -o <out.dst> --png <out.png>` |
| Full multi-piece couture set + worksheets | `couture_full_set {garment, size, basting?}` | `couture <garment> --full-set --size 42 -o <dir>` |
| An Algerian garment (all pieces, or one) | `garment {name, piece?}` | `garment "<name>"` (no name = catalogue) |
| Full size-graded set (36–54) + basting | — | `fullset <garment> --size 42 --basting -o <dir>` |
| Compare two garments (parts/tech/diffs) | `compare_garments {garment1, garment2?}` | `compare <garment1> [<garment2>]` |
| Shapes, hearts, stars, names, short text | `design {text}` (auto) | `design "<text>" ... [--simple] [--font "Sakkal Majalla"]` |
| Picture / logo → embroidery (with `shape_fidelity`) | `image_to_design {image_path, width_cm, colors:0}` | `image "<img>" -o <out.dst> --width 8 --colors 0 --outline --png <out.png>` |
| Analyze garment photo (type/technique/palette) | `analyze_photo {image_path}` | `analyze-photo "<img>"` |
| Multimodal smart photo → couture/library/digitized | `design_from_photo {image_path, text?, mode?}` | `smart-photo "<img>" -o <out.dst> [--mode auto] [--text "..."]` |
| Find visually similar designs (Visual RAG) | `find_similar {file, top_k?, family?, piece?}` | `similar "<file_or_img>" [--top 5] [--family karakou]` |
| Full AI status (Planner, MotifGen, RAG, Bandit) & self-test | `ai_status {start_llm?, run_self_test?}` | `ai-status [--start-llm]` / `ai-test` |
| Check (and deep auto-repair) an existing file | `check_design {file, fabric, metallic}` | `check "<file>" [--fabric velvet] [--metallic] [--fix --deep -o <new.dst>]` |
| Optimize trims/jumps & detect needle hotspots | `optimize_design {file}` | `optimize "<file>" -o <opt.dst>` |
| Workshop HTML tech-sheet + vector SVG | `production_worksheet {file, fabric?, hoop?}` | `worksheet "<file>" -o <out.html> --svg <out.svg>` |
| Split oversized design for hoop (+ marks) | `split_hoop {file, hoop?}` | `split "<file>" --hoop 200x300 -o <dir>` |
| Quote (price/time/thread) + customer mockup | — | `quote "<file>" --mockup <out.png> --fabric-color "قطيفة عنابية"` |
| Batch/single convert formats (DST/PES/JEF/EXP/VP3/EMB/SVG/PNG/HTML) | `convert_format {input_path, formats, output_dir?}` | `convert "<in>" -o <dir> --to dst,pes,svg,png [--recursive] [--repair]` |
| Scale/rotate/mirror/recolor + Madeira/Isacord charts | `transform_design {file, scale?, rotate_deg?, mirror_x?, recolor?}` | `transform "<file>" -o <out.dst> --scale 1.2 --rotate 90 --threads` |
| System, dependencies, Wilcom, 15-garment & AI check | `doctor {}` | `doctor` |
| Autonomous AI self-improvement (10,000 cycles) | `self_improve {cycles:10000}` | `self-improve --cycles 10000` |
| Find their own designs | `search_library {part, search}` | `library --part neck --search rakba` |
| See an existing file | `preview {file, preview:true}` | `preview "<file>" -o <out.png>` |
| Convert EMB ↔ DST/PES | — | `python -m dst_ai.engine.wilcom "<in.emb>" "<out.dst>"` (or the reverse; §5) |

**Template or entirely new?** By default a karakou piece is built on one of the user's own files (the summary says
«قالب متعلَّم من تصميمك «…»»). When the user wants something that is *not* from their files / not from what was
trained («ليس من التدريب», «بدون قالب», "original", "from scratch"), add «جديد كلياً» to the text → `dst_ai/design/generative.py`
(summary: «تصميم جديد كلياً»). Edits on a generated piece: same seed + «كثيف» (denser), «بدون نقاط», another colour.

Pass the request **verbatim** (Arabic, darija in Arabic or Latin letters, French, English, Spanish, Turkish, German,
Italian, mixed). Only add a flag when the user gave a value the text does not already contain (e.g. a width from a
previous message).

## 2. Workflow

1. **Make it.** Save to `C:\Users\djall\Desktop\2026\تصاميم_جديدة\` (the default) unless the user gives a path.
   Never overwrite or edit the user's original library files; `check --fix` always writes a new file.
2. **Look at it.** Read the PNG before answering — **the picture wins over the score** (a broken design has scored 100).
   Good: symmetric where the piece is symmetric, nothing outside the piece outline, no big empty holes, no motif much
   smaller than the others. Defects seen before, each means "make it again" (and, if it repeats, a code bug):
   - the two halves differ although the template is symmetric (side columns/flowers not mirror images);
   - a straight rectangle or vertical centre line **in the design colour** (the template's guide frame left in);
   - white gaps cutting across satin columns; satin stitches split in the middle (satin wider than 7 mm);
   - many tiny scattered dots/crumbs, or bare thin lines with no leaves;
   - huge empty areas inside the piece.
   Not a defect: a **half-neck** template (one front side) is asymmetric on purpose; the judge does not penalise it.
   Compare with the template when in doubt: `preview "<template>.dst" -o <t.png>` (template name is in the summary).
3. **Judge it.** `verdict.score` 0–100 and `check` / `issues`:
   - `error` = machine danger (stitch longer than 12.1 mm on an axis, broken file): never hand it over as ready.
   - score < 65, `ok:false`, or it looks wrong → make it again **without** a seed (up to 3 tries), keep the best.
   - still weak → say so honestly and explain why (from `verdict.reasons`).
   - Reading `reasons`: «قص كثير» is not counted for lettering (cuts between letters are needed); «غرز أقصر من 2 مم …
     المعدني» on curved satin comes from leaf/stem tips — mention it for metallic thread, not a reason to redo;
     «التناظر ضعيف» on a symmetric piece is real — redo.
   - `--width` / `--height` (cm) = the box the design must fit; the proportions are kept (no squashing).
   - **Shape fits the garment?** Sleeve = horizontal band ≈ 30 × 17 cm (kabyle ≈ 31 × 11); gandoura chest tall
     ≈ 41 × 55; caftan front edge vertical ≈ 15 × 57; style matches the family (§4). Wrong shape/style → make it
     again; if it keeps failing, the garment needs more templates (§4).
   - **File precision** (`precision`, also the last line of `summary`): every saved file is read back from disk and
     each stitch compared with its intended place. `ok:true` = 0 errors, max deviation ≤ 0.071 mm (the 0.1 mm grid
     of DST/PES/JEF/EXP — no format is finer). `ok:false` → the file is damaged: save again; never hand it over.
     Precision of the *file* only: the machine itself drifts 0.1–0.3 mm and fabric pulls 0.5–2 mm.
4. **Report** in the user's language, short (see template). Do not paste JSON.
5. **Edits.** "another one / واحد آخر" = same text, no seed. "same but …" = same seed + changed words
   ("أكثر ورود", "بدون نقاط", "أصغر 30 سم", "بدون إطار" → `--no-guides`).

Report template (Arabic example):
```
✅ رقبة كاراكو 38 × 24 سم — 105,669 غرزة — لونان (الأول: إطار الإرشاد الأصفر، الثاني: ذهبي)
الحَكَم: 81/100 · فحص الماكينة: لا أخطاء · تحذير: 6 قفزات طويلة بدون قص
دقة الملف: 0 خطأ (أقصى انحراف 0.07 مم، حد الصيغة 0.1 مم)
الشكل: يوافق رقبة الكاراكو (لون واحد ذهبي، منحني متناظر)
📁 C:\...\تصاميم_جديدة\neck_315218.dst   (رقم التصميم 315218 لإعادته)
جرّب التطريز على قطعة قماش أولاً.
```

## 3. Techniques and threads
- Technique words go **into the text** as the user said them: فتلة/ftla (gold cord, lines only), مجبود/medjboud
  (raised metallic satin), طرز/satin, قبائلي/هندسي/kabyle (multicolour geometric). The summary line «التقنية: …» says
  which was used. Karakou without a technique = terz or fetla, never geometric.
- One piece = one technique. If the picture shows broken bits or mixed satin + bare lines, make it again.
- Thread: metallic gold/silver for karakou; rayon/polyester #40 normally, #60 for small lettering
  (smaller number = thicker). Details: `references/REFERENCE.md` → Techniques, Threads.

- **Woman's size:** "مقاس 38" / "taille 40" / "size 42" / "T44" / "ta9 46" sets the width automatically (neck/chest
  ≈ 40 cm for 38, 48 cm for 46; sleeve and back too). An explicit width in cm wins over the size. Braid/trousers
  follow the edge length, so size does not change them. Table and sewing-pattern notes: `docs/PATTERNS_AR.md`.

## 4. Garments and pieces
Each catalogue garment belongs to a **family** (`garments.py` 'family', names in `library.FAMILY_AR`):
- **karakou** (also fergani-style velvet: karakou, bedroun, haik, chedda): velvet, **one colour gold/silver**, curved
  floral satin, symmetric.
- **gandoura** (fergani, annabi): like karakou but the **chest is a big plastron, taller than a karakou neck**, long hem.
- **kabyle**: **geometric** lozenges/zigzag bands, **3–4 colours**, few curves.
- **robe** (blouza, coloured robes): **multicolour, curved** satin.
- **caftan**: open front; embroidery on the **two front edges** (vertical strip) + front/neck + sleeve.
- **chaoui** (Chaoui/Saharan/Naili melhfa, Tuareg): geometric bands on the edges.

The program takes templates **of the same garment only** (no kabyle or robe template in a karakou) and with the piece's
usual proportions: **sleeve always a horizontal band**, gandoura chest taller, default width = that piece's usual width
in that garment (`garment_rules.json`). Piece `strip` = **حافة الأمام** of the caftan: a vertical strip, embroidered
**twice** (left and right of the opening) — tell the user to stitch the file twice (mirror the second if needed).
Sizes per garment × piece: `references/REFERENCE.md` → Garment families.
«سترة كاراكو» / «كاراكو بالورود» with no piece named → `design` makes the **jacket front** (neck piece, gold, karakou
templates only). For the whole jacket (front, back, sleeve, braid, trousers) use `garment "كاراكو"`.
**Entirely new design** (not from the user's files or any trained model): add «جديد كلياً» / «من الصفر» / «مبتكر» /
"from scratch" to a karakou piece request, e.g. `design "رقبة كاراكو ذهبي جديد كلياً"`. `generative.py`: a border vine
parallel to the piece edge, random branching satin stems (≈ 4–5 mm, tapering) grown inside the piece shape, new stems
started in the largest empty areas, leaves along every stem, sprigs carrying flowers, carnations, pomegranates (رمانة),
tulips, boteh, buds and curls — all drawn mathematically — then the right half is mirrored. Coverage ≈ 35–45 %, about
30–50 s per piece. Each seed gives a different design; same seed = same design. Second colour (`أحمر وذهبي`) = flowers.

**"It came out like a karakou" / wrong style for the garment** = the library has too few files of that garment. Add the
user's own files: `python training/import_garment_files.py <family>` (e.g. `gandoura caftan`; copies only, into
`Desktop/2026/<family>/` as `<family>-<piece>-<name>`), then `python training/classify_styles.py --new` (labels the
technique of new files only; unlabelled files are never used as templates), then `python dst_cli.py index`, then make it again.
Details: `docs/GARMENTS_AR.md`.

## 5. Production advice to add when relevant
- Velvet (karakou, fergani): water-soluble topping + firm backing. Metallic thread: 650–750 stitches/min, lighter top tension.
- Design wider than the user's hoop (`warn` about size): needs a border/large frame or splitting.
- Lettering under ~6 mm high embroiders poorly; suggest larger text or #60 thread.
- EMB (Wilcom) works through `dst_ai/engine/wilcom.py`, which drives the Wilcom engine installed on this PC (ES e4.2 Shell Extension)
  locally — no upload, no window: `-o x.emb` writes a real EMB; `check`/`preview` open .emb; convert any file with
  `python -m dst_ai.engine.wilcom in.emb out.dst` (or the reverse). Verified identical to Wilcom's own DST export (0.00 mm). Without
  Wilcom (or another version) it falls back to DST with the same name + a note. New EMB-only designs in the library:
  convert them to DST next to the EMB, then `classify_styles.py --new` and `index` (§4).
- First colour in karakou files is the yellow guide frame + centre line (like the user's own files).

## 6. Trained local models (automatic)
- Check before claiming they are used: `motifgen.available()` is False when `DST_AI/models/` is missing (then every
  motif comes from the user's library, or from `generative.py` with «جديد كلياً»).
- **Motif generator** (`models/motifgen.npz` + `models/motif_bank.npz`, trained on the user's effective designs): about
  half the motifs of a terz karakou/garment design are newly drawn. Each must pass machine checks **and** the shape
  judge (`motif_judge.py`: k-NN against the library's real motifs of the same kind; scribbles are rejected), else a
  library motif is used. Filter a fresh Colab bank: `python motif_judge.py filter <motif_bank.npz>`.
- **Planner «عقل الفهم»** (Qwen3-4B + LoRA `dst-ai-planner`, LM Studio or Ollama) understands the request first;
  without it the built-in multilingual parser achieves **99.5% EXACT** across 12 languages (`evaluate.py --backend rules`). `understood_by` in the result says which one.
- **Autonomous Self-Improvement** (`dst_ai/ai/self_improve.py`): runs 10,000+ cycles offline to evolve and cache the highest-scoring champion seeds per garment (`cache/self_improve_state.json`), automatically used by `couture.py`.
- **Mega Designs (up to 3,000,000 stitches):** `couture.mega_heritage_panel(target_stitches=...)` + `rules.check_mega()` + `production.split_hoop()`.
- Status: `python -c "from dst_ai.ai import brain, motifgen; print(brain.status()); print(motifgen.available())"`.
- Retrain on **Kaggle** with `training/train_all_kaggle.ipynb` (built by `training/build_kaggle_notebook.py`, dataset staged via `training/prepare_kaggle_dataset.py` — do not train unless asked).

## 7. Limits — say them honestly
- By default whole pieces are composed on templates from the user's library; «جديد كلياً» makes an entirely generated
  piece (original but simpler than the user's dense hand-digitised work: coverage ≈ 35–45 %, no fetla/cord technique).
- Image → embroidery is good for flat logos/drawings, poor for photographs.
- The MEGA, Telegram and DST_Files folders hold the user's own designs (shared under pseudonyms): they may be used as
  templates, but design files are never uploaded to GitHub or anywhere else.

## 8. If something fails
Read the error. Common: library still indexing (wait / run `index`), missing packages
(`pip install numpy scipy pyembroidery`), unknown garment (call `garment` with no name for the catalogue).
- `{"ok": false, "error": "الملف غير موجود: …"}` → wrong path; find the file with `library --search`.
- **Very slow first request** (minutes) after `dst_ai/data/library.py` or `dst_ai/design/remix.py` changed or new files were added: the index and the
  template-analysis cache (`cache/remix3`) are rebuilt once. Run long jobs in the background; the next requests are fast
  (≈ 20 s for a piece).
- Python `SyntaxError` after editing the code: run `python -m compileall -q dst_ai`. When editing code, never write `\n`
  inside a string through a shell heredoc (it becomes a real line break) — use the Edit tool.
- EMB: Wilcom not installed / other version → the file is saved as DST with the same name and `note` says so.
Fix real bugs in the DST_AI code and commit there. Details: `references/REFERENCE.md` (read only when needed).

## 9. Editing an existing file (learned on a 48 × 128 cm border panel)
- «رشمة» (darija) = the design/pattern itself («رشمة 10F» = file 10F). If a name sounds odd, confirm which file is meant.
- `check --fix` (autofix) removes short stitches. Always read `precision.ok` on the saved file; never hand over `ok:false`.
  (Fixed bug: a DST whose first stitch is far from the centre was saved with real long stitches from the centre.)
- Lengthen a repeating border: add whole repeat units, never stretch. Measure each part's period by self-matching
  (inner scrolls and outer teeth can differ), split long satin lines by stitch midpoint, then look at the seam zoomed in.
- Change only the width/height: scale that axis into a new file (pyembroidery units are 0.1 mm: 48 cm = 4800), then
  remove the short stitches the shrink creates and re-check.
- Remove overlap between colour blocks: compare the blocks as raster masks, then pull the offending motif away with a
  smooth local warp so satin stays continuous; say that mirrored motifs are no longer identical. Joints where borders
  meet are usually intended: do not change them unasked.
- Always write a new file; keep the user's original.

## 10. Splitting a design for a smaller frame (two hoopings, same fabric)
- Cut through the empty gap between motifs first. **Never cut a single piece (leaf, scroll, lattice tile) unless nothing
  else works**; only lines that run the whole length may be cut. A straight geometric cut is not accepted.
- One stitch run often chains several leaves: separate them at travel stitches and thin tips, then give each whole
  piece to one part. Check each part drawn alone and zoomed; the two-colour overlay hides cuts.
- The user may circle pieces on the preview to say which part they belong to: follow that exactly.
- Both files start at the centre of the same registration cross (two crosses, a known distance apart, sewn in their own
  colour blocks); add lock stitches at every new start; verify no source stitch is missing from the two parts together.
- Explain the re-hooping: one backing kept throughout, auto-centre off, needle on cross 1, check cross 2, then start.
- Report size per part, needed room around cross 1, and the number of trims. Say it was not tried on a machine.
