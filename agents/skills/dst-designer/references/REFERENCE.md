# DST designer — reference

## Karakou parts
| key | words the program understands |
|---|---|
| neck | رقبة، ياقة، col, encolure, yaka |
| sleeve | كم، كمام، manche, manga |
| dfara | ضفيرة، تحريجة، braid, galon, bordure |
| back | ظهر، dos, espalda |
| trousers | سروال، pantalon |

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
| key | name | region | pieces (`piece` key) | example words |
|---|---|---|---|---|
| `fergani` | القندورة القسنطينية (الفرقاني) | الشرق | الصدر (`chest`), الكم (`sleeve`), الحاشية (الذيل) (`hem`) | قندورة قسنطينية, القندورة القسنطينية, قسنطينية, قسنطيني |
| `annabi` | القندورة العنابية (الفتلة العنابية) | الشرق | الصدر (`chest`), الكم (`sleeve`), الدلالة (غطاء الرأس) (`dlala`) | عنابية, العنابية, قندورة عنابية, فتلة عنابية |
| `melhfa_chaouia` | الملحفة الشاوية | الأوراس | شريط الطرف (`border`), موضع الخلال (الكتف) (`shoulder`) | ملحفة شاوية, الملحفة الشاوية, شاوية, الشاوية |
| `karakou` | الكاراكو العاصمي | الوسط | الرقبة (`neck`), الكم (`sleeve`), الظهر (`back`), الضفيرة (`dfara`), السروال (`trousers`) | كاراكو, الكاراكو, karakou, karako |
| `bedroun` | البدرون العاصمي | الوسط | الصدرية (`chest`), السروال (`trousers`) | بدرون, البدرون, bedroun, badroun |
| `haik` | الحايك والعجار | الوسط | العجار (`ajar`) | حايك, الحايك, عجار, العجار |
| `chedda` | الشدة التلمسانية | الغرب | واجهة القفطان (`caftan_front`), الكم (`sleeve`), الحاشية (`border`) | شدة, الشدة, شدة تلمسانية, الشدة التلمسانية |
| `blouza` | البلوزة الوهرانية | الغرب | الصدر (`chest`), الكم (`sleeve`) | بلوزة, البلوزة, بلوزة وهرانية, وهرانية |
| `kabyle` | الجبة القبائلية | القبائل | شريط الصدر (`chest`), شريط الكم (`sleeve`), شريط الحاشية (`hem`), الفوطة (`fouta`) | جبة قبائلية, الجبة القبائلية, قبائلية, القبائلية |
| `melhfa_sahara` | الملحفة الصحراوية | الجنوب | شريط الطرف (`border`) | ملحفة صحراوية, الملحفة الصحراوية, صحراوية, تندوفية |
| `tuareg` | اللباس التارقي | الأهقار والطاسيلي | لوحة الصدر (`chest`), شريط الطرف (`border`) | تارقي, التارقي, تارقية, توارق |
| `melhfa_nailia` | الملحفة النايلية | أولاد نايل | شريط الطرف (`border`) | نايلية, النايلية, ملحفة نايلية, اولاد نايل |
| `caftan` | القفطان الجزائري | كل المناطق | الواجهة والرقبة (`front`), الكم (`sleeve`), الحاشية (`border`) | قفطان, القفطان, قفطان القاضي, قفطان الداي |

A single piece can also be asked through `design`, e.g. «صدر القندورة القسنطينية», «robe kabyle manche».
