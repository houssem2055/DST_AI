---
name: dst-designer
description: Design machine-embroidery files (DST/PES/JEF) offline with the local DST_AI program - Algerian karakou pieces (neck, sleeve, braid/dfara, back, trousers) learned from the user's own DST library, shapes and lettering, or image-to-embroidery. Use for any embroidery / تطريز / DST / كاراكو request.
---

# DST designer

Prefer the `dst-ai` MCP tools when connected; otherwise use the CLI. Keep calls minimal.

## MCP (preferred)
- `design {text}`: pass the user's request verbatim (any language or dialect). Optional: `width_cm`, `fabric`, `seed`, `output_path`.
- `image_to_design {image_path, width_cm, colors:0}`: picture/logo to embroidery.
- `check_design {file}`: machine-safety check of an existing file.
- `search_library {part}`: find the user's designs.
- Results are compact JSON: `file`, `png`, `verdict.score` (0-100), `issues`. Ask for `preview:true` only when you must see the image yourself.

## CLI fallback (run in the DST_AI folder)
```
python dst_cli.py design "<request>" -o "<out>.dst" [--fabric velvet] [--seed N]
python dst_cli.py image "<image>" -o "<out>.dst" --width 8 --colors 0 --outline
```
Output is one JSON object; read `ok`, `file`, `verdict`, `check.issues`.

## Trained local models (used automatically, no flag needed)
- **Motif generator** (`models/motifgen.npz` + `models/motif_bank.npz`, ~6M params, trained on the user's own effective designs):
  about half the motifs in a karakou/garment design are newly drawn; each is checked and weak ones are replaced by library motifs.
  The summary then says how many motifs are new.
- **Planner «عقل الفهم»** (Qwen3-4B + LoRA `dst-ai-planner`, via LM Studio or Ollama): understands the request first; if it is
  not running, the built-in multilingual parser is used.
- Check: `python -c "import brain, motifgen; print(brain.status()); print(motifgen.available())"`.
- Training both: Colab notebook `training/train_all_colab.ipynb` (README sections 28–29). Never upload the user's designs anywhere else.

## Rules
1. Save new designs in the `تصاميم_جديدة` folder next to the library unless the user gives a path.
2. Tell the user the file path, the score, and every warn/error issue in one short message. Do not paste the whole JSON.
3. Score below 65 or `ok:false`: call `design` again without `seed` (it auto-retries several layouts) or explain the issue.
4. EMB cannot be written (Wilcom proprietary): save DST and tell the user to open it in Wilcom.
5. "Another one" = same text, no seed. "Same again" = same seed.

More detail (parts, fabrics, request words): see `references/REFERENCE.md`. Read it only if needed.
