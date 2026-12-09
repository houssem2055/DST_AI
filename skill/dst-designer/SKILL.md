---
name: dst-designer
description: Design machine-embroidery files (DST/PES/JEF) from a short Arabic or English description using the local DST_AI program, including new Algerian karakou pieces (neck/رقبة, sleeve/كم, braid/ضفيرة, back/ظهر, trousers/سروال) composed from motifs learned from the user's own DST library. Use whenever the user asks to design, generate, vary, preview, or search embroidery / تطريز / DST / كاراكو designs.
---

# DST designer (DST_AI)

The user has a local, offline program at `C:\Users\djall\Desktop\2026\DST_AI` and a design library
(~430 karakou DST files) in `C:\Users\djall\Desktop\2026`. Always drive it through its CLI;
never hand-write stitch data.

```
python "C:\Users\djall\Desktop\2026\DST_AI\dst_cli.py" <command> ...
```
All commands print JSON (UTF-8). Run with `PYTHONIOENCODING=utf-8` in Bash.

## Commands

| Goal | Command |
|---|---|
| New design from a description | `design "<text>" -o <out.dst> --png <out.png> [--seed N] [--width CM] [--height CM] [--no-guides]` |
| Simple shapes / text / logos | same `design` (auto-detected), add `--simple` to force; `--font "Sakkal Majalla"`; `--density light|normal|dense` |
| Search the user's library | `library [--part neck|sleeve|dfara|back|trousers|other] [--search name] [--limit 50]` |
| Preview an existing DST | `preview "<file.dst>" -o <out.png>` |
| Re-index after the user adds files | `index` (slow the first time; cached afterwards) |

`design` returns `mode` (`karakou` or `simple`), `summary` (Arabic), `seed`, `width_cm`, `height_cm`,
`stitches`, `colors`, `file`, `preview`.

## How to work with the user

1. Translate the request into the program's vocabulary (it understands Arabic directly):
   - Piece: رقبة / كم / ضفيرة / ظهر / سروال.
   - Size: `40 سم`, or `90x40 سم`, or `--width/--height`.
   - Motifs: ورود، أوراق، نقاط، لفات — prefix بدون to exclude one.
   - Density: بسيط / متوسط / كثيف.
   - Colours: first colour = main thread, second = flowers (e.g. `أحمر وورود ذهبية`).
   - Style of one file: `مثل 1-rakba` uses motifs from that file only.
2. Save outputs in `C:\Users\djall\Desktop\2026\تصاميم_جديدة\` (create it if missing) with a clear name,
   e.g. `rakaba_38cm_s4821.dst`. Never overwrite the user's original library files.
3. Always generate the PNG preview and look at it (Read the image) before answering. Judge it:
   balanced symmetry, nothing outside the piece outline, no large empty areas, motifs not too small.
4. If it looks weak, try 2–4 other seeds (or adjust density/motif words) and show the best,
   telling the user the seed so they can reproduce it.
5. Report: file path, size in cm, stitch count, thread colour order (the first colour is the
   yellow guide frame + centre line, like the user's own files, unless `--no-guides`).
6. For edits ("أكثر ورود", "أصغر", "بدون إطار") re-run with the same seed and changed words
   so the layout stays close.
7. Remind the user to test-stitch on fabric before production.

## Trained local models (used automatically, no flag needed)
- **Motif generator** (`models/motifgen.npz` + `models/motif_bank.npz`, ~6M params, trained on the user's own effective designs):
  about half the motifs in a karakou/garment design are newly drawn; each is checked and weak ones are replaced by library motifs.
  The summary then says how many motifs are new.
- **Planner «عقل الفهم»** (Qwen3-4B + LoRA `dst-ai-planner`, via LM Studio or Ollama): understands the request first; if it is
  not running, the built-in multilingual parser is used.
- Check: `python -c "import brain, motifgen; print(brain.status()); print(motifgen.available())"`.
- Training both: Colab notebook `training/train_all_colab.ipynb` (README sections 28–29). Never upload the user's designs anywhere else.

## Limits (say so honestly when relevant)
- New karakou designs are built on templates (neck, sleeve, back, braid) from the user's own motifs and,
  once the motif generator is installed, newly generated motifs in the same style; whole pieces are not drawn freehand.
- Text uses Windows fonts filled with tatami; letters under ~6 mm high embroider poorly.
- Image → embroidery works best for simple flat logos on a white background (PNG/GIF).

If the CLI fails, read the error, check `pip install numpy scipy pyembroidery`, and fix the code in
`C:\Users\djall\Desktop\2026\DST_AI` (it is a git repo: commit fixes there).

## Image to design
For "convert this picture/logo to embroidery" requests (any resolution, JPG/PNG/BMP/GIF/WEBP/TIFF):
```
python dst_cli.py image "<image>" -o "<out>.dst" --width <cm> --colors 0 --outline [--fabric woven|velvet|knit|light|heavy|towel] --png "<out>.png"
```
`--colors 0` = automatic thread count. Look at the PNG, report the `check` block (issues with level warn/error) to the user.

## Languages, fabrics, machine check
- Requests may be in any language/dialect (Arabic, darija, French, English, Spanish, Turkish, German, Italian); pass them verbatim.
- `design` accepts `--fabric`; every JSON result contains `check` (machine-safety report). Always tell the user about `warn`/`error` issues.
- EMB cannot be written (Wilcom proprietary): save DST and open it in Wilcom.
- If the `dst-ai` MCP server is connected, prefer its `design` / `image_to_design` tools over the CLI.
