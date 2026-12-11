# DST designer — reference

## Karakou parts
| key | words the program understands |
|---|---|
| neck | رقبة، ياقة، col, encolure, yaka |
| sleeve | كم، كمام، manche, manga |
| dfara | ضفيرة، تحريجة، braid, galon, bordure |
| back | ظهر، dos, espalda |
| trousers | سروال، pantalon |
| strip | حافة، حافة الأمام، فتحة، جنب، hafa, fente, bord, parmenture, placket (caftan front edge, vertical) |

Motif words: flowers (ورود/نوار/fleurs), leaves (أوراق/feuilles), dots (لؤلؤ/perles), swirls (توريق/arabesques).
Negation: بدون / بلا / sans / without. Density: بسيط/simple, كثيف/معمر/chargé.
Colours: any common colour in Arabic/darija/French/English/Spanish/Turkish/German/Italian; first = main, second = flowers.
"مثل <file>" / "like <file>" = use that library file as the base.
"من الصفر" / "classic" = procedural composer instead of the learned template.

## Techniques (never mix two in one piece)
| key | words | what it is | in the DST |
|---|---|---|---|
| `fetla` | فتلة، ftla، fetla | gold/silver cord couched on the fabric | running lines only |
| `majboud` | مجبود، medjboud | metallic thread over padding (raised) | wide satin (built from terz templates) |
| `terz` | طرز، satin | machine satin/fill (karakou default) | dense zigzag satin, one colour |
| `geometric` | قبائلي، هندسي، kabyle | Kabyle/Berber lozenges, many colours | satin at 0/45/90°, 3+ colours |
Karakou with no technique named = terz or fetla templates, never geometric/Chaoui/Kabyle files.
Replacement motifs always come from the template's own technique. Full guide: `docs/TECHNIQUES_AR.md`.

## Woman's size → width (approximate, `karakou.width_for_size`)
| size | bust | neck/chest | back | sleeve end |
|---|---|---|---|---|
| 36 | 84 | 38 cm | 32 cm | 24 cm |
| 38 | 88 | 40 cm | 34 cm | 25 cm |
| 40 | 92 | 42 cm | 36 cm | 26 cm |
| 42 | 96 | 44 cm | 38 cm | 27 cm |
| 44 | 100 | 46 cm | 40 cm | 28 cm |
| 46 | 104 | 48 cm | 42 cm | 29 cm |
Embroidery is stitched on the fabric before the piece is cut and sewn: keep 1.5–2 cm from seam lines.

## Threads
| thread | use | weight / needle |
|---|---|---|
| Rayon (Madeira Classic) | shine, normal embroidery | #40 standard (65/9–75/11), #60 small lettering, #30 bold |
| Polyester (Polyneon) | strong, bleach-safe | #40; #60 lettering ≥ 3 mm; #75 ≥ 2.5 mm |
| Metallic (gold/silver) | karakou, fergani, chedda | 75/11 needle, 650–750 spm, lighter top tension, no tiny stitches |
| Bobbin | under everything | white/black, #60 or finer |
Smaller number = thicker thread (#30 > #40 > #60).

## Common darija / mixed requests → meaning
| The user writes | Means |
|---|---|
| ديرلي / dirli / نحب / بغيت | make me / I want |
| رقبة، rakba، col | neck piece |
| كمام، كم، monche, manche | sleeve |
| ضفيرة، dfara، تحريجة | braid / border strip |
| نوار، ورد، fleurs | flowers |
| جوهر، لؤلؤ، perles | pearls / dots |
| توريق، لفات | swirls / arabesques |
| بزاف، معمر، chargé | dense / many |
| ساهل، بسيط، خفيف | simple / light |
| بلا، بدون، sans | without |
| دهبي، ذهبي، doré | gold (metallic thread) |
| سونتي، سم، cm | centimetres |
| قطيفة، مخمل، velours | velvet |

## Fabrics (`fabric`)
| key | fabric |
|---|---|
| `woven` | قماش منسوج ثابت (قطن، كتان، جينز) |
| `velvet` | قطيفة / مخمل (كاراكو) |
| `knit` | قماش مطاطي (تريكو، جيرسي، بولو) |
| `light` | قماش خفيف (حرير، ساتان، شيفون) |
| `heavy` | قماش ثقيل (جلد صناعي، كانفاس، صوف) |
| `towel` | منشفة / قماش بوبر طويل |

## Verdict (quality.py)
Scores symmetry, coverage, broken pieces (small isolated fragments: originals have 0–2, more than 3 costs points),
trims per 1000 stitches and machine errors.
Pass = score ≥ 65 and no machine error. Generation already tries up to 4 layouts and keeps the best.

## Machine rules (rules.py)
Min stitch 0.3 mm; DST limit 12.1 mm **per axis** (diagonals up to 17.1 mm are legal but warned); satin split ≈ 7 mm;
trim = 3 jumps; tie-in after every trim; lettering ≥ 6 mm (#40) / ≥ 3 mm (#60); metallic 650–750 spm.
`check --fix` removes too-short stitches and splits too-long ones into a new file.
Full explanation: `docs/MACHINE_GUIDE.md`.

## Algerian garments (`garment` tool / CLI)
| key | family | name | region | pieces (`piece` key) | example words |
|---|---|---|---|---|---|
| `fergani` | gandoura | القندورة القسنطينية (الفرقاني) | الشرق | الصدر (`chest`), الكم (`sleeve`), الحاشية (الذيل) (`hem`) | قندورة قسنطينية, القندورة القسنطينية, قسنطينية, قسنطيني |
| `annabi` | gandoura | القندورة العنابية (الفتلة العنابية) | الشرق | الصدر (`chest`), الكم (`sleeve`), الدلالة (غطاء الرأس) (`dlala`) | عنابية, العنابية, قندورة عنابية, فتلة عنابية |
| `melhfa_chaouia` | chaoui | الملحفة الشاوية | الأوراس | شريط الطرف (`border`), موضع الخلال (الكتف) (`shoulder`) | ملحفة شاوية, الملحفة الشاوية, شاوية, الشاوية |
| `karakou` | karakou | الكاراكو العاصمي | الوسط | الرقبة (`neck`), الكم (`sleeve`), الظهر (`back`), الضفيرة (`dfara`), السروال (`trousers`) | كاراكو, الكاراكو, karakou, karako |
| `bedroun` | karakou | البدرون العاصمي | الوسط | الصدرية (`chest`), السروال (`trousers`) | بدرون, البدرون, bedroun, badroun |
| `haik` | karakou | الحايك والعجار | الوسط | العجار (`ajar`) | حايك, الحايك, عجار, العجار |
| `chedda` | karakou | الشدة التلمسانية | الغرب | واجهة القفطان (`caftan_front`), الكم (`sleeve`), الحاشية (`border`) | شدة, الشدة, شدة تلمسانية, الشدة التلمسانية |
| `blouza` | robe | البلوزة الوهرانية | الغرب | الصدر (`chest`), الكم (`sleeve`) | بلوزة, البلوزة, بلوزة وهرانية, وهرانية |
| `kabyle` | kabyle | الجبة القبائلية | القبائل | شريط الصدر (`chest`), شريط الكم (`sleeve`), شريط الحاشية (`hem`), الفوطة (`fouta`) | جبة قبائلية, الجبة القبائلية, قبائلية, القبائلية |
| `melhfa_sahara` | chaoui | الملحفة الصحراوية | الجنوب | شريط الطرف (`border`) | ملحفة صحراوية, الملحفة الصحراوية, صحراوية, تندوفية |
| `tuareg` | chaoui | اللباس التارقي | الأهقار والطاسيلي | لوحة الصدر (`chest`), شريط الطرف (`border`) | تارقي, التارقي, تارقية, توارق |
| `melhfa_nailia` | chaoui | الملحفة النايلية | أولاد نايل | شريط الطرف (`border`) | نايلية, النايلية, ملحفة نايلية, اولاد نايل |
| `caftan` | caftan | القفطان الجزائري | كل المناطق | الواجهة والرقبة (`front`), الكم (`sleeve`), حافة الأمام ×2 (`border` → part `strip`) | قفطان, القفطان, قفطان القاضي, قفطان الداي |

A single piece can also be asked through `design`, e.g. «صدر القندورة القسنطينية», «robe kabyle manche».

## Garment families (`library.FAMILY_AR`, `garment_rules.json`)
| family | Arabic | look | template rule |
|---|---|---|---|
| `karakou` | كاراكو / فرقاني | velvet, 1 colour gold/silver, curved floral satin, ~98% symmetric | karakou/fergani templates only |
| `gandoura` | قندورة | like karakou; chest = big plastron **taller** than a karakou neck (curv 0.63–0.71); long hem | taller neck/chest templates; `Desktop/2026/gandoura` |
| `kabyle` | قبائلي | **geometric** (geo ≈ 0.25–0.34), **3–4 colours**, zigzag/lozenge bands, few curves | never in karakou |
| `robe` | روب ملوّن | multicolour (≈3), curved satin | never in karakou |
| `caftan` | قفطان | open front, embroidery on the two front edges (vertical `strip`) + front/neck + sleeve | `Desktop/2026/caftan` (few files: hem still weak) |
| `chaoui` | شاوي | geometric bands on edges (melhfa, Tuareg) | — |
| `logo` | شعار | small logos/animals: never used as templates | — |

Rules applied by the program: same-garment templates first (named by piece, or piece recognised from the picture);
**sleeve always horizontal**; gandoura neck/chest picked from the tallest templates; default width (no size, no cm) =
the piece's median width in that garment.

### Usual size per garment × piece (from the user's files)
Median width × height in cm, (1st–3rd quartile); colours = median number of thread colours (0 = one colour + guide);
geo = geometric score; curv = curvature; n = files. `panel` = neck/back/chest not told apart.

| family | piece | width cm | height cm | colours | geo | curv | n |
|---|---|---|---|---|---|---|---|
| karakou | `neck` | 40 (34–46) | 46 (34–58) | 0 | 0.15 | 0.59 | 236 |
|  | `chest` | 41 (31–47) | 43 (36–56) | 0 | 0.14 | 0.55 | 67 |
|  | `panel` | 39 (32–55) | 46 (36–63) | 0 | 0.14 | 0.56 | 1050 |
|  | `back` | 47 (37–62) | 44 (32–54) | 0 | 0.15 | 0.60 | 205 |
|  | `sleeve` | 30 (25–35) | 17 (12–27) | 0 | 0.16 | 0.58 | 366 |
|  | `dfara` | 91 (50–105) | 49 (42–75) | 0 | 0.15 | 0.65 | 125 |
|  | `bottom` | 76 (44–99) | 47 (29–66) | 0 | 0.15 | 0.60 | 23 |
|  | `band` | 40 (31–52) | 7 (5–9) | 0 | 0.17 | 0.57 | 133 |
|  | `belt` | 47 (28–85) | 7 (6–11) | 0 | 0.16 | 0.55 | 21 |
|  | `strip` | 10 (7–12) | 50 (36–67) | 0 | 0.17 | 0.54 | 80 |
|  | `trousers` | 47 (12–49) | 64 (60–68) | 1 | 0.14 | 0.65 | 14 |
| kabyle | `neck` | 40 (35–42) | 35 (33–46) | 3.5 | 0.24 | 0.33 | 20 |
|  | `panel` | 39 (31–52) | 41 (31–48) | 3 | 0.25 | 0.29 | 70 |
|  | `back` | 49 (45–52) | 36 (21–47) | 2 | 0.21 | 0.49 | 8 |
|  | `sleeve` | 31 (28–36) | 11 (9–20) | 2 | 0.29 | 0.34 | 54 |
|  | `dfara` | 103 (58–108) | 46 (43–50) | 4 | 0.22 | 0.35 | 17 |
|  | `band` | 37 (30–83) | 7 (5–10) | 3 | 0.34 | 0.30 | 49 |
|  | `belt` | 87 (82–94) | 13 (12–14) | 4 | 0.30 | 0.29 | 8 |
|  | `strip` | 7 (6–10) | 47 (36–76) | 2.5 | 0.32 | 0.18 | 16 |
| robe | `neck` | 42 (32–58) | 42 (32–49) | 3 | 0.15 | 0.48 | 27 |
|  | `chest` | 43 (36–58) | 43 (38–49) | 3 | 0.14 | 0.39 | 17 |
|  | `panel` | 37 (30–51) | 40 (32–61) | 3 | 0.14 | 0.48 | 179 |
|  | `back` | 54 (46–97) | 51 (43–83) | 3 | 0.15 | 0.45 | 24 |
|  | `sleeve` | 30 (24–32) | 16 (11–20) | 3 | 0.15 | 0.45 | 37 |
|  | `dfara` | 105 (97–116) | 49 (41–76) | 3 | 0.15 | 0.58 | 27 |
|  | `band` | 39 (30–47) | 7 (6–9) | 3 | 0.14 | 0.50 | 22 |
|  | `strip` | 9 (8–12) | 45 (38–55) | 3 | 0.15 | 0.55 | 14 |
| gandoura | `chest` | 47 (43–52) | 44 (43–55) | 0 | 0.14 | 0.64 | 6 |
|  | `panel` | 41 (37–57) | 55 (36–57) | 0 | 0.14 | 0.63 | 9 |
|  | `back` | 43 (33–56) | 58 (43–82) | 0 | 0.13 | 0.70 | 9 |
|  | `sleeve` | 29 (21–34) | 16 (15–18) | 0 | 0.16 | 0.66 | 7 |
|  | `dfara` | 97 (58–176) | 76 (60–105) | 0 | 0.14 | 0.71 | 10 |

Caftan (no rules yet in `garment_rules.json`, too few files): front edge `strip` ≈ **15 × 57 cm vertical**,
embroidered twice (left + right of the opening).

### Shape check (judge step)
| piece | must look like | regenerate if |
|---|---|---|
| sleeve (any garment) | horizontal band ≈ 30 × 17 (kabyle ≈ 31 × 11) | taller than wide |
| gandoura chest/neck | tall plastron ≈ 41 × 55 | squat like a karakou neck (≈ 40 × 46 or lower) |
| caftan front edge (`strip`) | vertical strip ≈ 15 × 57 | wider than tall |
| karakou any piece | 1 colour, curved floral | geometric or multicolour |
| kabyle any piece | geometric, 3–4 colours | curved floral one colour |

### Adding the user's files for a garment
```
python training/import_garment_files.py gandoura caftan   # copy only (never move/overwrite) → Desktop/2026/<family>/<family>-<piece>-<name>.dst
python training/classify_styles.py --new                   # label technique of the new files only (else never used)
python dst_cli.py index                                    # re-index the library
```
Pieces come from `cache/garment_labels.json` (chest/neck → rakba, back → dhar, sleeve → monche, hem → dfara,
symmetric vertical strip → hafa). Whole-garment layouts (> 1.5 m) and single motifs are skipped.
Rebuild the rules: `training/garment_analysis.py`, `garment_vision.py build`, `garment_classify.py`, `garment_rules.py`.
Full Arabic guide: `docs/GARMENTS_AR.md`.
