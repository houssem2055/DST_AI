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

## Fabrics (`fabric`)
woven, velvet (karakou default), knit, light, heavy, towel.

## Verdict
`quality.py` scores symmetry, coverage, isolated fragments, trims per 1000 stitches and machine errors.
Pass = score ≥ 65 and no machine error. Generation already tries up to 4 layouts and keeps the best.

## Machine rules (rules.py)
Min stitch 0.3 mm, max record 12.1 mm, satin split ≈ 7 mm, satin ≤ 10 mm, trim = 3 jumps,
tie-in after every trim, lettering ≥ 6 mm (#40) / ≥ 3 mm (#60), metallic 650–750 spm.
Full explanation: docs/MACHINE_GUIDE.md in the DST_AI repository.
