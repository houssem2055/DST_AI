# DST_AI — Offline AI Embroidery Designer

DST_AI is a desktop program for Windows that turns a short description into a ready-to-stitch
machine-embroidery file (**Tajima DST**, plus PES / JEF / EXP / VP3), **entirely offline**.

It has two "brains":

1. **Shapes & lettering** — understands simple requests in **Arabic, Algerian/Maghrebi darija, French,
   English, Spanish, Turkish, German and Italian** such as
   *"red heart inside a blue circle"* or *«دائرة سوداء فارغة بداخلها كلمة "محمد" باللون الأحمر»*
   and digitizes them (fill, satin, running stitch, real Windows fonts including Arabic).
2. **Karakou generator that learns from your own library** — reads a folder of professional
   DST files (Algerian *karakou* embroidery: neck, sleeve, braid, back, trousers), cuts every
   design into reusable motifs (flowers, leaves, curls, dots, large clusters) **with their original
   stitches**, and composes brand-new symmetric pieces from them on garment templates sized from
   your own files.

A single router (`brain.py`) decides which brain handles a request, so any request works in any tab,
in the CLI, and through the **MCP server** (`mcp_server.py`) that exposes the program to Claude Desktop,
Claude Code or any other MCP client. Every design passes a **machine-safety check** (`rules.py`, based on
official Wilcom / Brother / Madeira guidance) and an automatic fix before it is saved. Images of **any
resolution** (JPG, PNG, BMP, GIF, WEBP, TIFF) can be converted to vector-traced embroidery
(`digitize.py`).

No cloud service, no account, no GPU. After the Python packages are installed once, the program
never touches the internet. Your design files never leave your computer and are never committed
to this repository.

---

## Table of contents

1. [Features at a glance](#1-features-at-a-glance)
2. [Requirements and installation](#2-requirements-and-installation)
3. [Quick start](#3-quick-start)
4. [The desktop application](#4-the-desktop-application)
5. [Writing requests (the language it understands)](#5-writing-requests-the-language-it-understands)
6. [Command-line interface (`dst_cli.py`)](#6-command-line-interface-dst_clipy)
7. [Claude skill (optional, online)](#7-claude-skill-optional-online)
8. [How it works — architecture](#8-how-it-works--architecture)
9. [How it works — the stitch engine](#9-how-it-works--the-stitch-engine)
10. [How it works — learning from your library](#10-how-it-works--learning-from-your-library)
11. [How it works — the karakou composer](#11-how-it-works--the-karakou-composer)
12. [The DST file format as written by DST_AI](#12-the-dst-file-format-as-written-by-dst_ai)
13. [Optional local language model (Ollama)](#13-optional-local-language-model-ollama)
14. [Configuration, files and folders](#14-configuration-files-and-folders)
15. [Tuning parameters](#15-tuning-parameters)
16. [Limitations and honest expectations](#16-limitations-and-honest-expectations)
17. [Troubleshooting](#17-troubleshooting)
18. [Roadmap / ideas](#18-roadmap--ideas)
19. [Project layout](#19-project-layout)
20. [Machine-safety rules and fabric profiles](#20-machine-safety-rules-and-fabric-profiles)
21. [Image to design (`digitize.py`)](#21-image-to-design-digitizepy)
22. [Multilingual understanding and the router (`brain.py`)](#22-multilingual-understanding-and-the-router-brainpy)
23. [MCP server (`mcp_server.py`)](#23-mcp-server-mcp_serverpy)
24. [About the EMB format](#24-about-the-emb-format)

---

## 1. Features at a glance

| Area | What you get |
|---|---|
| Input | Free text in **Arabic** (with or without diacritics), Algerian/Maghrebi darija, **French, English, Spanish, Turkish, German, Italian**; images of any resolution (JPG/PNG/BMP/GIF/WEBP/TIFF) |
| Shapes | circle, oval, square, rectangle, triangle, star (any number of points), heart, hexagon, pentagon, octagon, diamond, flower, crescent, cross, arrow, drop, ring |
| Layout | side by side, nested (one inside another), stacked; repeated shapes ("three hearts") |
| Styles | filled (tatami with underlay), outline only (satin), filled + outline in another colour, thin running-stitch outline, thick satin |
| Text | Any Windows font (Arial, Tahoma, Sakkal Majalla, Traditional Arabic…) — Arabic shaping and right-to-left handled by Windows; text below, above or inside shapes |
| Images | Automatic thread-colour count, colour clustering, mask cleanup, vector contour tracing, tatami fill with underlay + pull compensation, optional satin outline; small images are upscaled smoothly |
| Machine safety | Auto-fix (short / over-long stitches) and a check report: density, satin width, trims, tie-ins, floating jumps, needles vs colours, hoop size, lettering height, metallic thread, estimated time |
| Fabrics | woven, velvet (karakou), knit, light, heavy, towel — row spacing, stitch length, pull compensation and underlay per fabric |
| Integration | CLI (JSON), Claude skill, **MCP server** |
| Karakou | New **neck (رقبة)**, **sleeve (كم)**, **braid (ضفيرة)**, **back (ظهر)**, **trousers (سروال)** pieces composed from motifs extracted from *your* DST files |
| Variation | Every click on "Another design" gives a new layout; every design has a **seed number** so it can be reproduced exactly |
| Library | Browse, filter and preview all your designs; open the file in Explorer |
| Output | DST (Tajima) with a correct 512-byte header, trims and colour changes; PES / JEF / EXP / VP3 / PEC through `pyembroidery`; PNG preview; a thread-colour order `.txt` next to every DST |
| Preview | On-screen stitch preview and an animated "stitch-out" simulation; size, stitch count, colour count, estimated machine time |
| Automation | JSON command-line interface; a Claude skill that drives it |

---

## 2. Requirements and installation

* Windows 10 or 11 (text rendering uses the Windows GDI font engine).
* Python 3.10 or newer (tested with 3.12). Tkinter is included with the standard Windows installer.
* Python packages:

```powershell
pip install numpy scipy pyembroidery
```

`pyembroidery` is used to **read** your library and to **export** non-DST formats. DST writing is
implemented natively in `embroidery_engine.py` and does not depend on it.

Clone the repository (it is private; you must be signed in to GitHub):

```powershell
gh repo clone houssem2055/DST_AI
```

---

## 3. Quick start

```powershell
cd DST_AI
python app.py
```

or double-click **`تشغيل.bat`** (runs `pythonw app.py` without a console window).

On first start the program indexes the design library (by default the **parent folder** of
`DST_AI`). For ~430 files this takes a few minutes once; afterwards the cache makes it start in a
few seconds. New or changed files are analysed incrementally.

Then:

1. Tab **«كاراكو من مكتبتي»** → type `رقبة 38 سم بورود ولفات كثيفة` → **✨ صمّم**.
2. Not happy? Press **🎲 تصميم آخر** for another layout.
3. **💾 حفظ ملف DST** → copy the file to the machine's USB stick.

---

## 4. The desktop application

The window has three tabs. Each tab has a control panel on the right and a preview on the left.

### 4.1 «كاراكو من مكتبتي» — Karakou from my library

* **Request box** — describe the piece (see §5.2). `Ctrl+Enter` designs.
* **✨ صمّم (Design)** — parses the request and composes a new piece.
* **🎲 تصميم آخر (Another design)** — same request, new random seed.
* **Examples** — click to try.
* **Library box** — shows the folder, number of designs, number of extracted motifs (and how many
  are "clean", i.e. whole motifs), and the count per garment part.
  * **📁 Change folder** — point to another library folder (saved in `cache/settings.json`).
  * **🔄 Re-index** — rescan after adding files.
* **Add frame and centre line** — adds a yellow guide frame and vertical centre line as the first
  colour, exactly like the files in the user's library (used for placement on the machine).
  Untick for a design without guides.
* The message under the preview tells you what was understood, the motif mix, the density and
  coverage, and the **design number (seed)**.

### 4.2 «مكتبتي» — My library

* Filter by part (neck / sleeve / braid / back / trousers / other) and search by file name.
* Click a row to preview the original design (colours are assigned for display only).
* **📂 Show file in folder** opens Explorer with the file selected.
* The message shows how many motifs were extracted from that file.

### 4.3 «أشكال وكتابة» — Shapes and lettering

* Request box for simple designs (see §5.1).
* Settings:
  * **Size (cm)** — overrides the size in the text; empty = use the text or default 8 cm.
  * **Stitch density** — light (0.5 mm row spacing), normal (0.4 mm), dense (0.33 mm).
  * **Font** — any installed Windows font name.
  * **Local AI model (Ollama)** — optional, see §13.
* **📂 Convert image (PNG/GIF) to embroidery** — asks for width (cm) and number of thread colours.

### 4.4 Preview, simulation and saving (all tabs)

* The info line shows **size in cm, stitch count, colours, and estimated time** (at 650 stitches/min).
* **▶ Stitch simulation** animates the stitching order — useful to check jumps and order.
* **💾 Save DST** writes the `.dst` and a `<name>_الألوان.txt` listing the thread order
  (DST files do not store colours).
* **Save as another format** — PES (Brother), JEF (Janome), EXP (Melco), VP3 (Husqvarna/Pfaff), PEC.
* **🖼 Save PNG preview** — a rendered image for sharing with customers.

---

## 5. Writing requests (the language it understands)

All parsing is rule-based and runs locally. Arabic text is normalised before matching:
diacritics and tatweel removed, `أ إ آ → ا`, `ة → ه`, `ى → ي`, `ؤ → و`, `ئ → ي`, `ء` dropped,
Arabic-Indic digits converted. Prefixes `و ف ب ل ك ال بال لل` and dual endings `ين / تين / ان` are
handled, so «والنجمة», «بالأحمر», «قلبين» all work.

### 5.1 Shapes and lettering

| You write | Meaning |
|---|---|
| `قلب أحمر` / `red heart` | one filled red heart |
| `قلب أحمر داخل دائرة زرقاء` / `red heart inside a blue circle` | nested; the circle is the outer shape |
| `دائرة بداخلها نجمة` | nested; the circle is outer (pronoun form) |
| `هلال أخضر ونجمة صفراء` | side by side |
| `ثلاث قلوب وردية` / `قلبين` | repeated shapes in a row |
| `نجمة 6 رؤوس` / `نجمة سداسية` | six-pointed star |
| `مقاس 7 سم`, `10cm`, `80 مم`, `صغير / متوسط / كبير` | overall size (largest dimension) |
| `فارغ`, `إطار`, `حدود` | outline only (satin) |
| `مربع أزرق بإطار أسود` | filled blue + black satin border |
| `رفيع` / `عريض` | running-stitch outline / thick satin |
| `كلمة "محمد"`, `اكتب اسم Sara`, `text "LOVE"` | lettering (quotes recommended) |
| `... وتحتها كلمة ...`, `... فوق ...` | text position (default: below the shapes, or inside when nested) |

Colours: أحمر، أزرق، أخضر، أصفر، أسود، أبيض، برتقالي، بنفسجي/موف، وردي/زهري، ذهبي، فضي، بني، رمادي، سماوي،
كحلي، فيروزي، بيج — and their English names. In Arabic a colour applies to the shape before it
(«قلب أحمر»); in English to the shape after it ("red heart"). When no colour is given a palette is
used, and an inner shape that would vanish on a same-colour fill is switched to white or black.

### 5.2 Karakou pieces

A request is treated as karakou when it names a garment part:

| Part | Words recognised (text and file names) |
|---|---|
| neck | رقبة، ياقة، neck, col, rakaba, rakba, rakapa, rqkqbq |
| sleeve | كم، أكمام، منش، sleeve, monche, manche, monch, manvhe, mnch |
| braid | ضفيرة، ظفيرة، حاشية، شريط، braid, border, dfara, dafara |
| back | ظهر، ضهر، دوس، back, dos, dhare, dhar, dehar, dahr |
| trousers | سروال، srwal, srwale, srwle, pantalon |

Modifiers:

| You write | Effect |
|---|---|
| `38 سم` | width 38 cm (height follows the typical proportion learned from your files) |
| `90x40 سم` | width × height |
| `بورود`, `أوراق`, `نقاط`/`لؤلؤ`, `لفات`/`حلزوني` | triple the weight of flowers / leaves / dots / curls |
| `بدون نقاط` | weight 0 for that motif kind |
| `بسيط` / `متوسط` / `كثيف`, `مزخرف`, `معمر` | target coverage 30 % / 42 % / 55 % (default 45 %) |
| `أحمر وورود ذهبية` | first colour = main thread, second colour = flowers |
| `مثل 1-rakba` (any file name) | use only motifs extracted from that file |
| `بدون إطار` | no guide frame / centre line |

Examples:

```
رقبة 38 سم بورود ولفات كثيفة
كم بسيط بدون نقاط
ضفيرة 90 سم بأوراق كثيرة
ظهر 45 سم أحمر وورود ذهبية
رقبة مثل 1-rakba
```

---

## 6. Command-line interface (`dst_cli.py`)

Every command prints **JSON** (UTF-8). In Git Bash set `PYTHONIOENCODING=utf-8`.

```powershell
python dst_cli.py design "رقبة 38 سم بورود كثيفة" -o neck.dst --png neck.png
python dst_cli.py design "قلب أحمر داخل دائرة زرقاء" -o heart.dst --png heart.png
python dst_cli.py design "كم بسيط" -o sleeve.pes --seed 1234
python dst_cli.py library --part neck --limit 20
python dst_cli.py preview "C:\path\to\1-rakba.dst" -o rakba.png
python dst_cli.py index
```

| Command | Options |
|---|---|
| `design TEXT -o OUT` | `--png FILE`, `--seed N`, `--width CM`, `--height CM`, `--simple` (force shapes mode), `--no-guides`, `--font NAME`, `--density light/normal/dense`. Output format follows the extension of `-o`. |
| `library` | `--part neck/sleeve/dfara/back/trousers/other`, `--search TEXT`, `--limit N` |
| `preview FILE -o PNG` | renders any DST/PES/... readable by pyembroidery |
| `index` | rebuilds/updates the cache, progress on stderr |
| global | `--library FOLDER` overrides the library folder |

Example `design` output:

```json
{
 "mode": "karakou",
 "part": "neck",
 "seed": 7,
 "summary": "فهمت: رقبة مقاس 38 × 47 سم ...",
 "ok": true,
 "file": "C:\\...\\neck.dst",
 "width_cm": 37.7,
 "height_cm": 46.6,
 "stitches": 28244,
 "colors": ["#c9a227", "#b91c1c"],
 "preview": "C:\\...\\neck.png"
}
```

---

## 7. Claude skill (optional, online)

`skill/dst-designer/SKILL.md` teaches Claude (Claude Code / Claude desktop) to drive the CLI:
translate a conversational request into the program's vocabulary, generate, **look at the PNG
preview**, try a few seeds, keep the best, save into `تصاميم_جديدة/`, and report size, stitch
count and thread order. Useful for complex, iterative requests ("more flowers on the sides, keep
the same layout").

Install for your user:

```powershell
New-Item -ItemType Directory -Force "$env:USERPROFILE\.claude\skills\dst-designer"
```

```powershell
Copy-Item skill\dst-designer\SKILL.md "$env:USERPROFILE\.claude\skills\dst-designer\"
```

The skill needs Claude (online). The program itself stays fully offline; the skill only calls it.
Edit the paths at the top of `SKILL.md` if you move the project.

---

## 8. How it works — architecture

```
            ┌──────────── app.py (Tkinter GUI, 3 tabs) ────────────┐
            │                                                      │
 text ──►  karakou.py ──► composer.py ──► embroidery_engine.py ──► DST / PES / PNG
  │             ▲              ▲
  │             │              │ motifs + learned sizes
  │             │         library.py  ◄── your folder of .dst files (cache/library.pkl)
  │
  └──────►  designer.py (shapes, text, images) ──► embroidery_engine.py
                 │
                 └─ optional: Ollama on 127.0.0.1 (local LLM)

 dst_cli.py: same pipeline, JSON in/out (used by the Claude skill)
```

| Module | Responsibility |
|---|---|
| `embroidery_engine.py` | Geometry helpers, the `Pattern` stitch list, tatami fill, satin, running stitch, DST writer, other formats, PNG renderer |
| `designer.py` | Arabic/English parser for shapes, colours, sizes, layout; shape generators; Windows font outlines; layout; image digitizing; Ollama bridge |
| `library.py` | Library scan, de-duplication, part classification, guide removal, motif segmentation, cache |
| `composer.py` | Garment templates, satin vines and curls, collision grid, motif placement with mirror symmetry, stitch ordering |
| `karakou.py` | Parser for karakou requests, summary text, `generate()` wrapper |
| `app.py` | GUI |
| `dst_cli.py` | Command line |

Internal units are **millimetres**, Y axis **up**. Conversion to 0.1 mm machine units happens only
when writing files.

---

## 9. How it works — the stitch engine

### 9.1 The `Pattern` object
A list of commands: `('S', x, y)` stitch, `('J', x, y)` jump, `('T',)` trim, `('C',)` colour change,
`('E',)` end. Helpers keep production rules automatically:

* **Tie-in / tie-off (lock stitches)** — 4 tiny back-and-forth stitches of 0.5 mm at the start of
  every stitched section and before every trim, so threads do not unravel.
* **Travel vs. trim** — moving ≤ 3 mm is done with stitches; farther moves trigger
  tie-off → trim → jump → tie-in.
* **Long stitches** are split so that no stitch exceeds 7 mm.

### 9.2 Tatami fill
1. Rotate the polygon by `−angle`.
2. Cast horizontal scan lines every *row spacing* (0.4 mm normal).
3. Intersections are sorted and classified with the **non-zero winding rule** (vectorised with
   numpy), which handles holes in letters and rings correctly.
4. Segments are ordered by a **nearest-neighbour walk that prefers adjacent rows**, producing
   serpentine rows inside each region and few jumps between regions.
5. Needle points inside each row are placed on a global grid of 3.5 mm with a **1/3 offset per row**
   (classic tatami brick pattern, no visible lines).
6. **Underlay**: a sparse perpendicular fill (2 mm rows, inset 0.5 mm) for areas > 30 mm².

### 9.3 Satin
The outline is resampled every 0.4 mm; at each point the normal is computed from neighbours and
the needle alternates ±width/2. A running-stitch underlay (2 mm) is sewn first. Default width scales
with the design (1.2–4 mm, ×1.8 for "thick"). Composer vines use **tapered satin** (width shrinks
towards the curl tip).

### 9.4 Text
`TextOutW` is drawn inside a GDI *path bracket* at 400 px, flattened with `FlattenPath`, read with
`GetPath`, converted to polygons (Y flipped), normalised to letter height = 1, and filled with tatami
at 60°. Because Windows does the shaping, Arabic letters connect correctly and RTL is respected.
A warning appears when text is smaller than 6 mm.

### 9.5 Images
See [section 21](#21-image-to-design-digitizepy).

### 9.6 PNG preview
A tiny dependency-free renderer draws every stitch with a darker shadow line on a fabric-coloured
background and writes a PNG with `zlib`.

---

## 10. How it works — learning from your library

`library.py` turns a folder of finished designs into a reusable motif bank.

1. **Scan** every `.dst` under the library folder (skipping `DST_AI/`, `cache/`, `تصاميم_جديدة/`).
2. **De-duplicate** by MD5 hash (the same file often exists in several USB backup folders).
3. **Classify** the garment part from the file name tokens (see table in §5.2) and detect style
   tags (`ftla/fetla`, `karako/karakou`).
4. **Read stitches** with pyembroidery into runs, split at jumps, trims, colour changes and
   unusually long moves.
5. **Remove guides** — for each colour, components that span > 80 % of the design with very low
   fill (the frame) or are < 4 mm thick and > 40 mm long (the centre line) are discarded.
6. **Rasterise** the remaining stitches on a 0.6 mm grid.
7. **Cut travel threads** — Wilcom connects objects with thin running stitches. A morphological
   *closing* then *opening* (3×3, 2 iterations) keeps only "thick" stitched areas, which separates
   motifs.
8. **Adaptive refinement** — any component still larger than `min(90 mm, 40 % of the design)`
   is opened again with stronger iterations (up to 5), only inside that component, so lace-like
   necks split into elements while simple sleeves keep whole motifs.
9. **Re-attach detail** — thin parts within 3.6 mm of a component (veins, outlines) are assigned to
   the nearest component with a distance transform.
10. **Split the stitch sequence** wherever consecutive stitches fall in different components, so
    each motif keeps its **original stitch order and stitch types**.
11. **Symmetry** — the design is compared with its mirror image; for symmetric designs only motifs
    on the right half are kept (the left ones are mirror copies). Motifs straddling the axis are
    flagged `center` (self-symmetric, usable on the axis of a new design).
12. **Classify each motif**:
    * `dot` — largest side < 10 mm
    * `cluster` — largest side ≥ 60 mm
    * `swirl` — fill ratio < 0.33 (open, curly shapes)
    * `flower` — principal-axis aspect ratio < 1.4
    * `leaf` — otherwise
    * `clean` — found at the first cutting level (a whole motif, not a fragment). The composer uses
      only clean motifs with ≥ 40 stitches.
13. **Learn sizes** — median width, height and stitch count per part (`Library.part_stats`), used
    as the default size of new pieces.
14. **Cache** — results are pickled per file hash in `cache/library.pkl`; re-indexing only analyses
    new files.

On the reference library (429 files → 335 unique designs) this yields ~11,700 motifs of which
~4,600 are clean.

---

## 11. How it works — the karakou composer

`composer.compose(lib, part, width, height, seed, density, weights, only_src, color, accent, guides)`

1. **Size** — explicit width/height, or the learned median for the part (aspect ratio preserved).
2. **Template** for the part (normalised to width = 1, origin at top centre, right half only):
   * **neck** — bib-shaped outline with a U neck opening (a hole); satin neckline border; an outer
     vine following the edge with curls at both ends; an inner vine parallel to the neckline;
     two hanging side branches; anchors for a centre motif at the bottom, a smaller one under the
     neckline, and flowers along the band.
   * **sleeve** — arch/triangle outline; a solid satin **base bar**; a central satin **teardrop frame**
     with a centre motif; vines rising from the bar with curls; a flower at the apex.
   * **back** — rounded shield; satin inner ring; top and bottom vines with curls; large centre motif.
   * **braid (dfara)** — a unit cell (width ≈ 0.75 × height) composed once, then **repeated**
     across the width.
   * **trousers** — uses the sleeve template.
3. **Collision canvas** — a 1 mm occupancy grid plus an "inside" mask (the outline eroded by 2 mm).
   Every element is rasterised (with 1–3 mm padding) before it is accepted.
4. **Fixed structures** — neckline/ring satin and base bars are placed first.
5. **Vines** — Catmull-Rom splines through the template control points with random jitter (seeded),
   a decaying **spiral curl** (1.3 turns, radius shrinking to 25 %), tapered satin. If a vine leaves
   the outline it is pulled towards the axis and its curl shrunk (up to 6 attempts). 1–3 leaf motifs
   are attached along each vine, rotated to the vine's normal using each motif's principal axis.
6. **Anchors** — centre motifs on the axis (self-symmetric motifs preferred) and flowers at
   template positions; each tries up to 12 candidates, shrinking the target size.
7. **Fill the empty space** — up to 3,000 random attempts: pick a motif kind by weight, a target
   size (large first: 8–16 % of the width, then 5–11 %, then 2.5–6 %), a random position in the right
   half and a random rotation; accept only if the motif **and its mirror image** fit without
   overlapping and stay inside. Stops at the target coverage.
8. **Mirror** every right-half element to the left → perfect bilateral symmetry.
9. **Repeat** the unit for braids.
10. **Stitch order** — optional guide frame + centre line (yellow, first colour, like the source
    files), then per colour a nearest-neighbour tour from the top; each element keeps its internal
    stitch order. Motifs are scaled only between 0.75× and 1.3× so stitch density stays realistic.

The seed controls every random choice: same request + same seed = same file.

---

## 12. The DST file format as written by DST_AI

* **Header** — 512 bytes: `LA:` label (16 ASCII chars), `ST:` record count, `CO:` colour changes,
  `+X -X +Y -Y` extents in 0.1 mm, `AX AY` final position, `MX MY`, `PD:******`, then `0x1A`
  and space padding.
* **Records** — 3 bytes each, relative moves in **balanced ternary** (±1, ±3, ±9, ±27, ±81) with a
  maximum of ±121 units (12.1 mm) per record; longer moves are split.
* **Jump** — flag `0x80` in byte 3. **Colour change** — `0xC3` with zero move.
* **Trim** — three small jumps `(+2,+2) (−4,−4) (+2,+2)`, the convention recognised by Tajima-compatible machines.
* **End** — `00 00 F3`.
* The design is centred on (0, 0).
* Thread colours are not part of DST → a `_الألوان.txt` file is saved alongside.

Files are verified by re-reading them with pyembroidery (stitch count and extents match).

---

## 13. Optional local language model (Ollama)

The router (`brain.py`) uses a local LLM **automatically** when Ollama is installed and running
(preferred models: `gemma3:4b`, `qwen2.5:3b`, `qwen2.5:7b`…); otherwise the built-in multilingual parser is used.
The LLM lets it understand free-form requests in almost any language or dialect, for both karakou pieces
and shapes/lettering:

1. Install Ollama from <https://ollama.com> (one-time download).
2. Pull a small multilingual model once:

```powershell
ollama pull qwen2.5:3b
```

3. Restart the program — the header shows «النموذج المحلي: … ✔». Use `--no-llm` in the CLI to disable it.

The program talks to `http://127.0.0.1:11434` only — still offline. If Ollama is not running it
falls back to the built-in parser and says so.

---

## 14. Configuration, files and folders

```
2026/                         ← your library (default = parent of DST_AI)
├── *.dst / *.emb / *.dgt     ← your designs (read-only for DST_AI)
├── USBMACHINE (Z)/ ...       ← backups (duplicates are ignored)
├── تصاميم_جديدة/             ← suggested output folder (used by the Claude skill)
└── DST_AI/
    ├── app.py, *.py
    ├── تشغيل.bat
    ├── skill/dst-designer/SKILL.md
    └── cache/                ← not in git
        ├── library.pkl       ← motif cache (per file hash)
        └── settings.json     ← {"library": "C:\\...\\2026"}
```

The original `.emb` (Wilcom) and `.dgt` files are not read; only `.dst`.

---

## 15. Tuning parameters

| Where | Constant | Default | Effect |
|---|---|---|---|
| `library.py` | `CELL` | 0.6 mm | segmentation grid resolution |
| `library.py` | `OPEN_IT` | 2 | first cutting strength (higher = smaller pieces) |
| `library.py` | `VERSION` | — | bump to force a full re-analysis |
| `composer.py` | `GRID` | 1.0 mm | collision grid |
| `composer.py` | `VINE_W` | 1.5 | vine thickness multiplier |
| `composer.py` | `template()` | — | outline, vines (control points, width, curl radius/direction), anchors per part |
| `designer.py` | `DENSITY` | 0.5 / 0.4 / 0.33 mm | fill row spacing |
| `embroidery_engine.py` | `Pattern(travel_max, max_stitch)` | 3 mm / 7 mm | travel vs. trim, stitch splitting |

---

## 16. Limitations and honest expectations

* The karakou generator **recombines** your motifs on templates; it does not draw new motifs
  freehand and it is not a trained neural network. Training a generative model would require
  thousands of captioned designs and a dedicated NVIDIA GPU, and automatic digitizing of generated
  images would still be far below the quality of hand-digitized files.
* Templates are approximations of classic karakou layouts; some seeds look sparse or unbalanced —
  generate a few and keep the best.
* Lace-like necks are split into elements rather than whole motifs; their fragments are not used
  (only "clean" motifs are).
* Overlap is avoided, so the dense interlocking look of hand-made designs is not reproduced.
* Text is tatami-filled; small text (< 6 mm) and satin lettering are not supported yet.
* Image conversion suits flat logos, drawings and clip-art, not photos (photos need
  hand digitizing or Wilcom PhotoStitch-type tools).
* EMB (Wilcom) cannot be written — see section 24.
* **Always test-stitch on fabric before production.**

---

## 17. Troubleshooting

| Problem | Fix |
|---|---|
| `ModuleNotFoundError: scipy / pyembroidery / numpy` | `pip install numpy scipy pyembroidery` |
| Arabic text shows as boxes in the preview | choose a font with Arabic glyphs (Arial, Tahoma, Sakkal Majalla) |
| "Library is still indexing" | wait for the status line to show ✔; the first run takes minutes |
| Too few designs listed | file names must contain a part keyword; others appear as "other" but still contribute motifs |
| New files ignored | press **🔄 Re-index** |
| Composer feels repetitive | use `مثل <file>` to limit motifs to one file, or change motif words |
| Machine does not cut threads | check that your machine treats 3 consecutive jumps as a trim (most Tajima-compatible machines do) |
| Wrong folder | **📁 Change folder** or edit `cache/settings.json` |

---

## 18. Roadmap / ideas

* Learn templates (outlines and vine skeletons) directly from the library instead of hand-written ones.
* "Variation of file X": keep the structure of an existing design and swap its motifs.
* Satin column lettering and monogram frames.
* Motif search by sketch; tag motifs manually in the library tab.
* Export a production sheet (PDF) with thread order and preview.
* Packaging as a single `.exe` with PyInstaller.

## 19. Project layout

```
DST_AI/
├── app.py  dst_cli.py  mcp_server.py   launchers only (run these; the code is in dst_ai/)
├── تشغيل.bat                           double-click to open the app
├── dst_ai/                             the program (a Python package)
│   ├── __init__.py                     shared paths: ROOT, CACHE, MODELS, DATA, OUTPUT
│   ├── engine/                         stitches and machine safety
│   ├── design/                         composing designs
│   ├── ai/                             understanding requests, motif generator
│   ├── data/                           the user's design library
│   ├── ui/                             desktop app and languages
│   └── cli/                            command line and MCP server
├── data/garment_rules.json             sizes/colours per garment × piece (numbers only)
├── tests/                              engine and real-window UI tests
├── training/                           dataset builders and Colab notebooks
├── docs/                               machine guide and notes
├── agents/  skill/                     Claude / other agents skill and installer
├── cache/  models/                     local only, never uploaded (index, settings, trained models)
└── README.md
```

| Module | Responsibility |
|---|---|
| `engine/embroidery_engine.py` | `Pattern`, fills, satin, run, `write_dst()`, `write_other_format()`, PNG preview |
| `engine/rules.py` | machine and fabric rules, `check()`, `autofix()` |
| `engine/precision.py` | round-trip precision check of written files |
| `engine/quality.py` | the judge (score 0–100 and reasons) |
| `engine/wilcom.py` | EMB ↔ DST through the locally installed Wilcom (`python -m dst_ai.engine.wilcom in out`) |
| `design/composer.py` | karakou composer: templates, vines, curls, `satin_path()` |
| `design/karakou.py` | karakou requests → pieces |
| `design/garments.py`, `design/geometric.py` | 13 Algerian garments catalogue, geometric bands |
| `design/designer.py` | shapes and lettering |
| `design/digitize.py` | image → embroidery |
| `design/remix.py`, `design/generative.py` | library remixes, fully new designs |
| `design/manual.py` | manual design engine (objects, transforms, stitch output, projects) |
| `ai/brain.py`, `ai/lexicon.py` | request router and multilingual vocabulary |
| `ai/motifgen.py`, `ai/motif_judge.py` | trained motif generator and its judge |
| `data/library.py` | library index, snapshot, motif extraction |
| `ui/app.py`, `ui/manual_ui.py`, `ui/i18n.py` | desktop app, manual design tab, Arabic/French/English |
| `cli/dst_cli.py`, `cli/mcp_server.py` | command line (JSON) and MCP stdio server |

Inside the package, modules import each other by full path, e.g. `from dst_ai.engine import rules as R`.
Scripts in `training/` and `tests/` add the project folder to `sys.path` and import the same way.

---|---|
| `app.py` | `App`, `KarakouTab`, `LibraryTab`, `SimpleTab`, shared `Preview` |
| `dst_cli.py` | `design`, `image`, `library`, `preview`, `index` |
| `brain.py` | `understand()`, `make()` — the router + optional Ollama |
| `lexicon.py` | multilingual / dialect vocabulary merged into both parsers |
| `rules.py` | machine and fabric rules, `check()`, `autofix()`, `report_text()` |
| `digitize.py` | `load_image()`, `auto_colors()`, `quantize()`, `clean_mask()`, `trace()`, `image_to_pattern()` |
| `mcp_server.py` | MCP stdio server (no extra dependencies) |
| `docs/MACHINE_GUIDE.md` | how an embroidery machine works, part by part, and the design rules each part imposes (Arabic) |
| `karakou.py` | `understand()`, `generate()`, `describe()` |
| `composer.py` | `compose()`, `template()`, `Canvas`, `Pool`, `vine()`, `curl()`, `satin_path()`, `build()` |
| `library.py` | `Library.build()`, `analyze()`, `read_dst()`, `part_of()` |
| `designer.py` | `understand()`, `finalize()`, `describe()`, `shape_rings()`, `text_rings()`, `layout()`, `build_pattern()`, `image_pattern()`, Ollama helpers |
| `embroidery_engine.py` | `Pattern`, `scan_segments()`, `order_segments()`, `fill_rings()`, `satin_ring()`, `run_ring()`, `write_dst()`, `write_other_format()`, `render_png()` |
| `skill/dst-designer/SKILL.md` | Claude skill |
| `تشغيل.bat` | launcher |

---

*Built with Python, numpy, scipy, Tkinter and pyembroidery. Your designs stay on your machine.*


---

## 20. Machine-safety rules and fabric profiles

`rules.py` encodes the rules from official sources (Wilcom docs, Hatch, Brother support and manuals,
Madeira, Amann, Embird). A full explanation of *why* each rule exists — part by part of the machine —
is in **[docs/MACHINE_GUIDE.md](docs/MACHINE_GUIDE.md)**.

| Rule | Value | Reason |
|---|---|---|
| Minimum stitch | 0.3 mm | shorter stitches cut the thread / break needles; Brother deletes them |
| Maximum record | 12.1 mm | DST record limit (±121 × 0.1 mm) |
| Satin auto-split | ≈ 7 mm | long floats snag and loosen |
| Satin max width | 10 mm (lettering 7 mm) | wider satin is loose |
| No trim below | 2 mm | a travel stitch is better than a trim |
| Trim | 3 consecutive jumps | factory default *jump code* on Brother PR / Tajima |
| Floating jump | > 8 mm without trim → warning | catches the presser foot |
| Tie-in / tie-off | short lock stitches after / before every trim | prevents thread pull-out and bird-nests |
| Density | > 12 penetrations per mm² → warning | layer build-up tears fabric |
| Lettering | ≥ 6 mm with #40, ≥ 3 mm with #60 | legibility |
| Metallic | 650–750 spm, stitches ≥ 2 mm | metallic thread breaks easily |
| Needles | > 12 distinct colours → warning | manual thread changes |
| Hoop | design + 10 mm margin per side must fit a common hoop | presser foot / hoop collision |

`check()` returns `{'ok', 'issues': [(level, message)], 'stats'}`; `autofix()` drops too-short stitches
and splits too-long ones. Every save path (GUI, CLI, MCP) runs both.

Fabric profiles (`rules.FABRICS`), picked from words in the request or from the selector:

| Key | Row spacing | Stitch | Pull comp. | Underlay |
|---|---|---|---|---|
| woven | 0.40 | 4.0 | 0.15 | normal |
| velvet (karakou) | 0.40 | 3.5 | 0.25 | heavy + topping |
| knit | 0.42 | 3.5 | 0.35 | heavy + cut-away |
| light | 0.50 | 3.5 | 0.10 | light |
| heavy | 0.38 | 4.0 | 0.20 | normal |
| towel | 0.38 | 3.5 | 0.30 | heavy + topping |

## 21. Image to design (`digitize.py`)

1. **Load any format and resolution** — PNG/GIF through Tk; JPG/BMP/WEBP/TIFF are converted to PNG by
   Windows' own `System.Drawing` (PowerShell, offline). Large images are reduced to ≤ 700 px; small
   images (< 500 px) are upscaled with bicubic interpolation so edges stay smooth.
2. **Thread colours** — automatic (`colors=0`): 8 k-means clusters, then near-identical colours are merged,
   rare ones dropped and *edge-blend* colours (lying between two main colours or a colour and the
   background) removed; every pixel is then assigned to the nearest main colour.
3. **Mask cleanup** — morphological opening/closing sized in millimetres; regions < 4 mm² dropped.
4. **Vector tracing** — pixel-edge contour tracing with consistent orientation (holes preserved), then smoothing.
5. **Stitching** — tatami with the fabric's spacing, underlay and pull compensation, a different fill
   angle per colour, light colours first; optional satin outline in the darkest colour.
6. **Check + auto-fix.**

```powershell
python dst_cli.py image logo.jpg -o logo.dst --width 8 --colors 0 --outline --fabric knit --png logo.png
```

## 22. Multilingual understanding and the router (`brain.py`)

* `lexicon.py` adds vocabulary for darija (e.g. *نوارة، دايرة، كحلة، جوا، حدا، تحتو، كتبلي، سونتي*), French,
  Spanish, Turkish, German (including inflected colours *roter, grünen…*) and Italian, merged into both
  parsers at import time. Post-noun colour order (French / Spanish / Italian) is handled.
* `brain.understand(text)` → `{'mode': 'karakou'|'simple', 'req'|'spec', 'fabric', 'metallic', 'how'}`.
  With Ollama available it asks the local model for a strict JSON plan (both modes) and falls back to
  the parsers on any error.
* `brain.make(text, lib, seed, …)` → `(pattern, summary, name, info)` — understands, generates,
  auto-fixes and checks. Used by both GUI tabs, the CLI and the MCP server.

## 23. MCP server (`mcp_server.py`)

A dependency-free Model Context Protocol server over stdio (JSON-RPC 2.0). Tools:

| Tool | Purpose |
|---|---|
| `design` | any request → saved DST + check report + PNG preview |
| `image_to_design` | image → saved DST + check report + PNG preview |
| `search_library` | search the DST library by part / name |
| `preview` | PNG preview of any embroidery file |
| `check_design` | machine-safety check of any embroidery file |
| `fabrics` | fabric profiles |

**Claude Code** — the repository ships a `.mcp.json`; open the folder in Claude Code and approve the
`dst-ai` server. Or register it globally:

```powershell
claude mcp add -s user dst-ai -- python "C:\path\to\DST_AI\mcp_server.py"
```

**Claude Desktop** — add to `%APPDATA%\Claude\claude_desktop_config.json`:

```json
{ "mcpServers": { "dst-ai": { "command": "python", "args": ["C:\\path\\to\\DST_AI\\mcp_server.py"] } } }
```

Outputs default to the `تصاميم_جديدة` folder next to the library.

## 24. About the EMB format

Wilcom `.emb` files are encrypted, proprietary OLE containers that store *objects* (not just stitches).
No program outside Wilcom can write a valid EMB. Workflow: save **DST** (or EXP) from DST_AI → open it in
Wilcom EmbroideryStudio → *Save As* EMB. Requests to save `.emb` are refused with this explanation.

## 25. Other agents: Codex, Antigravity, opencode, Hermes Agent (low-token)

`agents/skills/dst-designer/` is a portable skill in the open **SKILL.md** format (agentskills.io) that
Claude Code, OpenAI Codex, Google Antigravity, opencode and Hermes Agent all read. It is deliberately
short (~40 lines); the details live in `references/REFERENCE.md`, which agents load only when needed.

```powershell
python agents/install_agents.py          # copy the skill into every agent found on this PC
python agents/install_agents.py --mcp    # + register the dst-ai MCP server (a .bak copy is kept of every edited file)
python agents/install_agents.py --print  # only show what would be written
```

| Agent | Skill folder | MCP registration |
|---|---|---|
| Claude Code | `~/.claude/skills/` | `claude mcp add -s user dst-ai -- python mcp_server.py` (or the repo `.mcp.json`) |
| Codex | `~/.codex/skills/` | `[mcp_servers.dst-ai]` in `~/.codex/config.toml` |
| Antigravity | `~/.gemini/config/skills/` | `mcpServers.dst-ai` in `~/.gemini/config/mcp_config.json` |
| opencode | `~/.config/opencode/skills/` | `mcp.dst-ai` (`type: local`) in `~/.config/opencode/opencode.json` |
| Hermes Agent | `$HERMES_HOME/skills/creative/` | `hermes mcp add dst-ai --command python --args mcp_server.py` |

**Token economy of the MCP server**
* 5 tools with one-line descriptions (~500 tokens for the whole tool list).
* Results are compact JSON (~150 tokens): `file`, `png` path, `verdict.score`, warn/error `issues` only.
* The preview image is **not** attached unless the call passes `preview: true` — the PNG is written next to
  the DST instead, so the agent can mention the path without paying for an image.
* Set `DSTAI_MCP_VERBOSE=1` to get the full report.

## 26. Learned templates, the automatic judge and large designs

**Learned templates (`remix.py`)** — the default for karakou pieces. A real design of the requested part is
picked from your library (weighted by a *base quality*: the share of stitches that belong to standalone
motifs rather than lattices), analysed with `library.analyze(keep_all=True)`, and:
* structure (stems, swirls, lattices, thin lines, fragments) is kept **with its original stitches**;
* flowers, leaves and dots are replaced by motifs from *other* files, the same replacement for every
  repeated element (rotation-invariant signature), oriented along the original element;
* symmetric designs are rebuilt from the right half and mirrored, so symmetry is exact;
* guide frames/centre lines of the base are removed; collisions fall back to the original element.
Analyses and base qualities are cached in `cache/remix/`. Say «من الصفر» / "classic" for the old composer.

**Automatic judge (`quality.py`)** — every generated design gets a score out of 100 from machine errors,
warnings, symmetry, coverage, isolated fragments and trims per 1000 stitches; *pass* = ≥ 65 and no
machine error. `karakou.generate` tries up to 4 layouts and keeps the best; the verdict is shown in the
app and returned by the CLI (`verdict`) and MCP.

**Large designs** — DST writing/reading, preview rasterising, the machine check and the judge are vectorised
with numpy. Measured with 3,000,000 stitches: write 0.6 s, read 1.1 s, PNG 1.5 s, check 1.4 s, in-app
preview 2 s. DST itself allows up to 9,999,999 records.

## 27. Algerian traditional garments catalogue (`garments.py`, `geometric.py`)

| Garment | Region | Embroidery | Pieces |
|---|---|---|---|
| Constantinois gandoura (fergani) | East | gold fetla/majboud on velvet (learned templates) | chest, sleeve, hem |
| Annabi gandoura | East | gold + stones (more dots) | chest, sleeve, dlala |
| Chaoui melhfa | Aurès | Amazigh geometric | border, shoulder |
| Algiers karakou | Centre | fetla/majboud | neck, sleeve, back, braid, trousers |
| Bedroun | Centre | fetla | chest, trousers |
| Haik & ajar | Centre | fine white thread | ajar |
| Tlemcen chedda | West | gold fetla on velvet | caftan front, sleeve, border |
| Oran blouza | West | light fabric, beads/sequins → sparse dots & small flowers | chest, sleeve |
| Kabyle dress | Kabylie | bright Amazigh geometric bands | chest, sleeve, hem, fouta |
| Saharan melhfa | South | simple coloured geometric | border |
| Tuareg dress | Hoggar/Tassili | silver geometric on indigo (Agadez cross, tisghnas) | chest panel, border |
| Naili melhfa | Ouled Naïl | geometric border | border |
| Algerian caftan | all | fetla / majboud / brochman | front, sleeve, border |

`geometric.py` builds bands and panels from traditional public-domain symbols (diamond, eye diamond,
double diamond, hourglass, chevron, comb, Agadez cross, tisghnas, triangle teeth, zigzag) with regional
palettes; narrow shapes become satin, wide ones tatami with the fabric's underlay and pull compensation.

```powershell
python dst_cli.py design "صدر القندورة القسنطينية" -o fergani.dst
python dst_cli.py garment                                  # list the catalogue
python dst_cli.py garment "جبة قبائلية" -o kabyle_set      # every piece of a garment, DST + PNG each
```

## 28. Training the "planner" model (`training/`)

The built-in parser understands ~35% of free-form requests *exactly* (all fields right) on the validation set,
weakest on Latin-letter darija (arabizi). A small LLM fine-tuned for this one job fixes that and stays offline.

* **Model:** `Qwen3-4B-Instruct-2507` (good Arabic/French, runs on CPU after 4-bit GGUF ≈ 2.5 GB).
  For a weaker PC use `Qwen3-1.7B` (change `MODEL` in the notebook).
* **Data:** `training/make_dataset.py` generates 8,000 + 400 (request → JSON plan) pairs in 12 languages/dialects
  (MSA, Algerian darija in Arabic and Latin letters, Arabic–French mix, Egyptian, Gulf, FR, EN, ES, TR, DE, IT),
  with typos. Each sentence is built *from* its plan, so every label is correct. No internet images or texts are used.
* **Training:** `training/train_planner_colab.ipynb` — Google Colab, free T4 GPU, LoRA with Unsloth, ~30–45 min,
  exports `q4_k_m` GGUF. (This PC has an AMD iGPU and no CUDA, so local training is not practical.)
* **Kaggle instead of Colab:** `training/train_all_kaggle.ipynb` trains both models from a private Kaggle
  dataset of extracted features (`python training/prepare_kaggle_dataset.py`); Arabic steps in `docs/KAGGLE_AR.md`.
* **Use:** import the GGUF into LM Studio (`lms import`) or Ollama (`ollama create dst-ai-planner -f training/Modelfile`).
  `brain.py` detects a model whose name contains `dst-ai-planner` (or `planner_model` in `cache/settings.json`)
  and uses it first; the built-in parser remains the fallback. LM Studio needs `LM_API_TOKEN` if auth is on.
* **Measure:** `python training/evaluate.py --backend rules` (baseline) vs `--backend planner`.

## 29. Motif generator trained on your effective designs (`motifgen.py`, `training/`)

A second model, separate from the planner: a small GPT (~6M parameters) that writes the **stitches** of one
motif (flower, leaf, swirl, pearl, cluster) at a time. Whole pieces are still built by the learned template
(structure from a real design), so the machine-safe layout is kept while the motifs become new.

1. **Select effective designs:** `python training/select_designs.py <folder> [<folder> ...]`.
   It drops byte-identical and stitch-identical copies, any design with a machine error, and designs with
   too many warnings per 1000 stitches (short stitches, untrimmed jumps, long diagonal stitches, unlocked
   starts, trims). On 4,704 files: **1,075 effective designs**.
2. **Extract motifs:** `python training/extract_motifs.py` → `training/motif_data/motifs.npz` (clean motifs
   only, real stitches, near-duplicates and mirrored halves removed).
3. **Train in Colab:** `training/train_motifgen_colab.ipynb` (T4, ~40–60 min). Stitches are tokens of
   (dx, dy) on a 0.25 mm grid (max 7.5 mm per token, longer moves split), plus JUMP / COLOR / kind / size tokens.
   Training augments every motif (random rotation, mirror, ±12 % scale). The notebook then generates a
   **motif bank** on the GPU and keeps only motifs that pass the checks (stitch lengths, size, coherence).
4. **Use:** put `motifgen.npz` and `motif_bank.npz` in `models/`. The learned template then takes about half
   of its flowers/leaves/swirls from the bank (instant); the numpy model can also generate fresh motifs on the
   CPU (slow: tens of seconds each). Every design is still checked by the machine rules and the judge.

`training/motif_data/` and `models/` stay local and are never committed — they come from your design files.

**Machine rule fix:** the DST limit of 12.1 mm applies to each axis of a record, so a diagonal stitch can be up
to 17.1 mm. Such stitches are now a warning (long float) instead of an error.

## 30. Garment patterns, sizes 36–54 and workshop tools (`dst_ai/patterns/`, `engine/production.py`)

- **Sizes** (`sizing_table.py`): the women's grading table 36–54 in mm (shoulders, chest, neck, V depth, bodice,
  sleeve top, wrist, caftan placket) and a 12 mm seam allowance that the needle never enters.
- **Pattern pieces** (`pattern_masks.py`): V / square / round / U neck, back, trapezoid sleeve, short bell sleeve
  (blouza), caftan front placket (20 mm left empty for sfifa/aqqad), fergani bodice with darts, Kabyle square/round
  yoke, hem, sarouel hem, straight band. Each piece has its cut outline, forbidden zones and a **safe zone**.
- **Grading without stretching**: `adaptive_layout` keeps the motif the same size and adds more repeats on a larger
  size (38 → 48 neck: 14 → 18 roses, each still 24 mm).
- **No mixing** (`compatibility_matrix.py`): allowed pieces/techniques/fabrics/density per garment. Kabyle zigzag on a
  karakou neck, a fouta on a caftan or a 60 cm sleeve on size 38 are refused, with the traditional alternative.
- **Full set from your library** (`--style library`, the default in the CLI and the manual designer): the main flower, leaves and buds are picked from your own clean motifs of the same garment family (round, filled flowers; scale kept 0.75–1.35 so density stays right), then laid on the vine below.
- **Rich full set**: one seed for all pieces — a wavy vine along the edge, main flowers facing inward, leaf pairs and buds on sprigs between them, a small second row; Amazigh garments get a triangle zigzag band with diamonds/hexagons instead (`--style simple` keeps plain repeats).
- **Workshop**: full matching set in one click, splitting by hoop with shared `+` registration marks, basting box +
  centre cross, price/time/thread quote, a realistic mockup on velvet colours, and local workshop feedback
  (`cache/workshop_feedback.jsonl`; the judge favours what the workshop approved).

```
python dst_cli.py fullset karakou --size 44 --technique fetla --fabric velvet
python dst_cli.py split big.dst --hoop 200x300
python dst_cli.py baste neck.dst
python dst_cli.py quote neck.dst --price 60 --mockup mockup.png
python dst_cli.py compat karakou --piece neck --technique zigzag
python tests/test_heritage_patterns.py
```
In the manual designer: section «الفصالة والمقاس» (add pattern, lay the selected motif on it, full set), toolbar
«تقسيم حسب الطارة» and «السعر والعرض», and the «غرزة تثبيت» option.
