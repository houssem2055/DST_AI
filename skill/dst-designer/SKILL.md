---
name: dst-designer
description: Design, check and fix machine-embroidery files (DST/PES/JEF/EXP/VP3) offline with the user's local DST_AI program - Algerian karakou pieces (neck/رقبة, sleeve/كم, braid/ضفيرة, back/ظهر, trousers/سروال) built from the user's own DST library and trained motif generator, the 13 Algerian traditional garments (fergani, annabi, kabyle, chedda, caftan...), shapes and lettering, image/logo to embroidery, and machine-safety checks of existing files. Use for any embroidery / تطريز / طرز / brodage / broderie / DST / Wilcom / كاراكو / قندورة request, in any language or dialect.
---

# DST designer (DST_AI)

The user's program is at `C:\Users\djall\Desktop\2026\DST_AI` (offline, git repo). Their design library is the parent
folder `C:\Users\djall\Desktop\2026`. Always use the program; never hand-write stitch data.

**Tools:** prefer the `dst-ai` MCP server when connected. Otherwise run the CLI from the DST_AI folder:
`PYTHONIOENCODING=utf-8 python dst_cli.py <command> ...` (prints one JSON object).

## 1. Pick the job

| The user wants | MCP | CLI |
|---|---|---|
| A karakou piece / any free request | `design {text}` | `design "<text>" -o <out.dst> --png <out.png>` |
| An Algerian garment (all pieces, or one) | `garment {name, piece?}` | `garment "<name>"` (no name = catalogue) |
| Shapes, hearts, stars, names, short text | `design {text}` (auto) | `design "<text>" ... [--simple] [--font "Sakkal Majalla"]` |
| Picture / logo → embroidery | `image_to_design {image_path, width_cm, colors:0}` | `image "<img>" -o <out.dst> --width 8 --colors 0 --outline --png <out.png>` |
| Check (and fix) an existing file | `check_design {file, fabric, metallic}` | `check "<file>" [--fabric velvet] [--metallic] [--fix -o <new.dst>]` |
| Find their own designs | `search_library {part, search}` | `library --part neck --search rakba` |
| See an existing file | `preview {file, preview:true}` | `preview "<file>" -o <out.png>` |

Pass the request **verbatim** (Arabic, darija in Arabic or Latin letters, French, English, Spanish, Turkish, German,
Italian, mixed). Only add a flag when the user gave a value the text does not already contain (e.g. a width from a
previous message).

## 2. Workflow

1. **Make it.** Save to `C:\Users\djall\Desktop\2026\تصاميم_جديدة\` (the default) unless the user gives a path.
   Never overwrite or edit the user's original library files; `check --fix` always writes a new file.
2. **Look at it.** Read the PNG before answering. Good: symmetric where the piece is symmetric, nothing outside the
   piece outline, no big empty holes, no motif much smaller than the others.
3. **Judge it.** `verdict.score` 0–100 and `check` / `issues`:
   - `error` = machine danger (stitch longer than 12.1 mm on an axis, broken file): never hand it over as ready.
   - score < 65, `ok:false`, or it looks wrong → make it again **without** a seed (up to 3 tries), keep the best.
   - still weak → say so honestly and explain why (from `verdict.reasons`).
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
"from scratch" to a karakou piece request, e.g. `design "رقبة كاراكو ذهبي جديد كلياً"`. `generative.py` grows random
branching stems inside the piece shape and draws flowers, leaves, boteh, buds and curls mathematically as curved satin,
then mirrors the right half. Each seed gives a different design; same seed = same design.

**"It came out like a karakou" / wrong style for the garment** = the library has too few files of that garment. Add the
user's own files: `python training/import_garment_files.py <family>` (e.g. `gandoura caftan`; copies only, into
`Desktop/2026/<family>/` as `<family>-<piece>-<name>`), then `python training/classify_styles.py --new` (labels the
technique of new files only; unlabelled files are never used as templates), then `python dst_cli.py index`, then make it again.
Details: `docs/GARMENTS_AR.md`.

## 5. Production advice to add when relevant
- Velvet (karakou, fergani): water-soluble topping + firm backing. Metallic thread: 650–750 stitches/min, lighter top tension.
- Design wider than the user's hoop (`warn` about size): needs a border/large frame or splitting.
- Lettering under ~6 mm high embroiders poorly; suggest larger text or #60 thread.
- EMB (Wilcom) works through `wilcom.py`, which drives the Wilcom engine installed on this PC (ES e4.2 Shell Extension)
  locally — no upload, no window: `-o x.emb` writes a real EMB; `check`/`preview` open .emb; convert any file with
  `python wilcom.py in.emb out.dst` (or the reverse). Verified identical to Wilcom's own DST export (0.00 mm). Without
  Wilcom (or another version) it falls back to DST with the same name + a note. New EMB-only designs in the library:
  convert them to DST next to the EMB, then `classify_styles.py --new` and `index` (§4).
- First colour in karakou files is the yellow guide frame + centre line (like the user's own files).

## 6. Trained local models (automatic)
- **Motif generator** (`models/motifgen.npz` + `models/motif_bank.npz`, trained on the user's effective designs): about
  half the motifs of a terz karakou/garment design are newly drawn. Each must pass machine checks **and** the shape
  judge (`motif_judge.py`: k-NN against the library's real motifs of the same kind; scribbles are rejected), else a
  library motif is used. Filter a fresh Colab bank: `python motif_judge.py filter <motif_bank.npz>`.
- **Planner «عقل الفهم»** (Qwen3-4B + LoRA `dst-ai-planner`, LM Studio or Ollama) understands the request first;
  without it the built-in multilingual parser is used. `understood_by` in the result says which one.
- Status: `python -c "import brain, motifgen; print(brain.status()); print(motifgen.available())"`.
- Retrain both with `training/train_all_colab.ipynb` (README §28–29) after re-running `training/select_designs.py` and
  `training/extract_motifs.py` (both use all CPU cores).

## 7. Limits — say them honestly
- By default whole pieces are composed on templates from the user's library; «جديد كلياً» makes an entirely generated
  piece (simpler and lighter than the user's dense work: coverage ≈ 20–40 %).
- Image → embroidery is good for flat logos/drawings, poor for photographs.
- The MEGA, Telegram and DST_Files folders hold the user's own designs (shared under pseudonyms): they may be used as
  templates, but design files are never uploaded to GitHub or anywhere else.

## 8. If something fails
Read the error. Common: library still indexing (wait / run `index`), missing packages
(`pip install numpy scipy pyembroidery`), unknown garment (call `garment` with no name for the catalogue).
Fix real bugs in the DST_AI code and commit there. Details: `references/REFERENCE.md` (read only when needed).
