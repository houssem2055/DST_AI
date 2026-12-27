# -*- coding: utf-8 -*-
"""
مولّد بيانات تدريب «عقل الفهم» لـ DST_AI.

الفكرة: نسحب خطة تصميم صحيحة عشوائياً (JSON)، ثم نكتبها جملةً بلغة/لهجة عشوائية.
بما أن الجملة تُبنى من الخطة، فكل تسمية (label) صحيحة 100%.

اللغات: فصحى، دارجة جزائرية (حروف عربية)، دارجة لاتينية (arabizi)، عربي-فرنسي مختلط، مصري، خليجي،
فرنسي، إنجليزي، إسباني، تركي، ألماني، إيطالي — مع أخطاء إملائية وتطبيع بسيط.

    python training/make_dataset.py --n 8000            ← training/data/train.jsonl + val.jsonl
"""
import argparse
import json
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

SYSTEM = 'Convert the embroidery request into a DST_AI plan. Reply with JSON only.'

LANGS = ['msa', 'dz', 'arabizi', 'mix', 'eg', 'gulf', 'fr', 'en', 'es', 'tr', 'de', 'it']
LANG_W = [12, 18, 10, 10, 4, 4, 14, 10, 5, 4, 4, 5]

# ---------------------------------------------------------------------------
# المفردات حسب اللغة
# ---------------------------------------------------------------------------
OPEN = {
    'msa': ['صمم لي', 'أريد', 'اصنع لي', 'من فضلك صمم', 'أحتاج تصميم', ''],
    'dz': ['ديرلي', 'دير لي', 'نحب', 'حابة', 'بغيت', 'اعملي', 'صممّلي', ''],
    'arabizi': ['dirli', 'nheb', 'bghit', '7abba', 'diri li', ''],
    'mix': ['ديرلي', 'نحب', 'بغيت', ''],
    'eg': ['عايزة', 'اعمليلي', 'محتاجة', ''],
    'gulf': ['أبي', 'ابغى', 'سوي لي', ''],
    'fr': ['je veux', 'fais-moi', 'crée', 'dessine-moi', "j'aimerais", ''],
    'en': ['make', 'design', 'I want', 'create', 'please make', ''],
    'es': ['quiero', 'diseña', 'hazme', ''],
    'tr': ['istiyorum', 'yap', 'tasarla', ''],
    'de': ['ich möchte', 'mach mir', 'entwirf', ''],
    'it': ['voglio', 'fammi', 'disegna', ''],
}

PARTS = {
    'neck': {'msa': ['رقبة', 'ياقة'], 'dz': ['رقبة', 'رقبتها', 'رڨبة'], 'arabizi': ['rakba', 'ra9ba', 'rkba'], 'mix': ['col', 'رقبة'],
             'eg': ['رقبة'], 'gulf': ['رقبة'], 'fr': ['col', 'encolure'], 'en': ['neck', 'neckline', 'collar'],
             'es': ['cuello'], 'tr': ['yaka'], 'de': ['kragen', 'ausschnitt'], 'it': ['collo', 'scollo']},
    'sleeve': {'msa': ['كم', 'أكمام'], 'dz': ['كمام', 'لكمام', 'كم'], 'arabizi': ['kmam', 'kom', 'monche'], 'mix': ['manche', 'كمام'],
               'eg': ['كم'], 'gulf': ['كم'], 'fr': ['manche', 'manches'], 'en': ['sleeve'], 'es': ['manga'], 'tr': ['kol'],
               'de': ['ärmel'], 'it': ['manica']},
    'dfara': {'msa': ['ضفيرة', 'شريط'], 'dz': ['ضفيرة', 'تحريجة', 'دفارة'], 'arabizi': ['dfara', 'dhfira'], 'mix': ['galon', 'ضفيرة'],
              'eg': ['شريط'], 'gulf': ['شريط'], 'fr': ['galon', 'bordure'], 'en': ['braid', 'border'], 'es': ['galón'],
              'tr': ['şerit'], 'de': ['bordüre'], 'it': ['bordo']},
    'back': {'msa': ['ظهر'], 'dz': ['ظهر', 'ضهر', 'الضهر'], 'arabizi': ['dhar', 'dos'], 'mix': ['dos', 'ظهر'], 'eg': ['ضهر'],
             'gulf': ['ظهر'], 'fr': ['dos'], 'en': ['back'], 'es': ['espalda'], 'tr': ['sırt'], 'de': ['rücken'], 'it': ['schiena']},
    'trousers': {'msa': ['سروال'], 'dz': ['سروال', 'السروال'], 'arabizi': ['sirwal', 'serwal'], 'mix': ['pantalon', 'سروال'],
                 'eg': ['بنطلون'], 'gulf': ['سروال'], 'fr': ['pantalon'], 'en': ['trousers', 'pants'], 'es': ['pantalón'],
                 'tr': ['pantolon'], 'de': ['hose'], 'it': ['pantaloni']},
    # حافة الأمام / فتحة القفطان أو الروب (تُطرَّز مرتين: يمين ويسار الفتحة)
    'strip': {'msa': ['حافة', 'حافة الأمام', 'فتحة'], 'dz': ['حافة', 'الحافة', 'الفتحة', 'جنب', 'حافة الفتحة'],
              'arabizi': ['hafa', '7afa', 'fat7a', 'l7afa'], 'mix': ['fente', 'حافة', 'الفتحة'], 'eg': ['حافة', 'فتحة'],
              'gulf': ['حافة', 'فتحة'], 'fr': ['fente', 'parmenture', 'bord devant'], 'en': ['placket', 'front opening', 'opening'],
              'es': ['abertura'], 'tr': ['pervaz'], 'de': ['vorderkante', 'schlitz'], 'it': ['apertura', 'spacco']},
}
KARAKOU = {'msa': ['كاراكو', 'للكاراكو'], 'dz': ['كاراكو', 'تاع كاراكو', 'للكاراكو'], 'arabizi': ['karakou', 'karako'],
           'mix': ['karakou', 'كاراكو'], 'eg': ['كاراكو'], 'gulf': ['كاراكو'], 'fr': ['karakou', 'de karakou'],
           'en': ['karakou'], 'es': ['karakou'], 'tr': ['karakou'], 'de': ['karakou'], 'it': ['karakou']}

# عائلة اللباس (library.FAMILY_AR): تختار قوالب نفس اللباس ومقاساته (garment_rules.json). الكاراكو هو الافتراضي (لا يُكتب).
# القفطان والقبائلي والشاوي يمرّون عبر كتالوج الأزياء (mode=garment) مع حقل family.
FAMILY = {
    'gandoura': {'msa': ['قندورة', 'للقندورة'], 'dz': ['قندورة', 'تاع قندورة', 'للقندورة', 'تاع القندورة'],
                 'arabizi': ['gandoura', 'ta3 gandoura', 'qandoura', 'gandoura ta3i'], 'mix': ['gandoura', 'قندورة'],
                 'eg': ['قندورة'], 'gulf': ['قندورة'], 'fr': ['de gandoura', 'gandoura', 'pour gandoura'],
                 'en': ['gandoura', 'for a gandoura'], 'es': ['gandoura'], 'tr': ['gandoura'], 'de': ['gandoura'], 'it': ['gandoura']},
    'robe': {'msa': ['فستان', 'روب'], 'dz': ['روبة', 'تاع روبة', 'روب', 'للروبة'], 'arabizi': ['roba', 'ta3 roba', 'robe'],
             'mix': ['robe', 'روبة'], 'eg': ['فستان'], 'gulf': ['فستان'], 'fr': ['de robe', 'robe', 'pour robe'],
             'en': ['dress', 'for a dress'], 'es': ['vestido'], 'tr': ['elbise'], 'de': ['kleid'], 'it': ['abito']},
}

# التقنية (docs/TECHNIQUES_AR.md): فتلة = خطوط فقط، مجبود = ساتان معدني فوق حشوة، طرز = ساتان، هندسي = قبائلي ملوّن
TECH = {
    'fetla': {'msa': ['بالفتلة', 'فتلة'], 'dz': ['بالفتلة', 'فتلة', 'تاع فتلة'], 'arabizi': ['ftla', 'b ftla', 'fetla'],
              'mix': ['fetla', 'بالفتلة'], 'eg': ['فتلة'], 'gulf': ['فتلة'], 'fr': ['en fetla', 'fetla'], 'en': ['fetla', 'in fetla'],
              'es': ['fetla'], 'tr': ['fetla'], 'de': ['fetla'], 'it': ['fetla']},
    'majboud': {'msa': ['مجبود', 'بالمجبود'], 'dz': ['مجبود', 'بالمجبود', 'تاع مجبود'], 'arabizi': ['majboud', 'mjboud', 'medjboud'],
                'mix': ['medjboud', 'مجبود'], 'eg': ['مجبود'], 'gulf': ['مجبود'], 'fr': ['en medjboud', 'medjboud'],
                'en': ['medjboud', 'majboud'], 'es': ['medjboud'], 'tr': ['medjboud'], 'de': ['medjboud'], 'it': ['medjboud']},
    'terz': {'msa': ['طرز', 'بالطرز'], 'dz': ['طرز', 'تاع طرز'], 'arabizi': ['terz', 'tarz'], 'mix': ['satin', 'طرز'],
             'eg': ['طرز'], 'gulf': ['طرز'], 'fr': ['en satin', 'terz'], 'en': ['satin', 'terz'], 'es': ['satén'],
             'tr': ['saten'], 'de': ['satin'], 'it': ['raso']},
    # «kabyle» وحدها = الجبة القبائلية في كتالوج الأزياء (garments.py)، لذا التقنية الهندسية بكلمات أخرى
    'geometric': {'msa': ['قبائلي', 'هندسي'], 'dz': ['قبايلي', 'قبائلي'], 'arabizi': ['kbayli', 'amazigh'], 'mix': ['amazigh', 'قبائلي'],
                  'eg': ['هندسي'], 'gulf': ['هندسي'], 'fr': ['berbère', 'géométrique'], 'en': ['amazigh', 'geometric'],
                  'es': ['geométrico'], 'tr': ['geometrik'], 'de': ['geometrisch'], 'it': ['geometrico']},
}

SIZE = {'msa': 'مقاس {}', 'dz': 'مقاس {}', 'arabizi': 'ta9 {}', 'mix': 'taille {}', 'eg': 'مقاس {}', 'gulf': 'مقاس {}',
        'fr': 'taille {}', 'en': 'size {}', 'es': 'talla {}', 'tr': 'beden {}', 'de': 'größe {}', 'it': 'taglia {}'}

MOTIF = {
    'flower': {'msa': 'ورود', 'dz': 'نوار', 'arabizi': 'nwar', 'mix': 'fleurs', 'eg': 'ورد', 'gulf': 'ورد', 'fr': 'fleurs',
               'en': 'flowers', 'es': 'flores', 'tr': 'çiçekler', 'de': 'blumen', 'it': 'fiori'},
    'leaf': {'msa': 'أوراق', 'dz': 'ورقات', 'arabizi': 'wra9', 'mix': 'feuilles', 'eg': 'ورق', 'gulf': 'أوراق', 'fr': 'feuilles',
             'en': 'leaves', 'es': 'hojas', 'tr': 'yapraklar', 'de': 'blätter', 'it': 'foglie'},
    'dot': {'msa': 'لؤلؤ', 'dz': 'جوهر', 'arabizi': 'perles', 'mix': 'perles', 'eg': 'لولي', 'gulf': 'لؤلؤ', 'fr': 'perles',
            'en': 'pearls', 'es': 'perlas', 'tr': 'inci', 'de': 'perlen', 'it': 'perle'},
    'swirl': {'msa': 'توريق', 'dz': 'لفّات', 'arabizi': 'twri9', 'mix': 'arabesques', 'eg': 'لفّات', 'gulf': 'نقوش', 'fr': 'arabesques',
              'en': 'swirls', 'es': 'espirales', 'tr': 'arabesk', 'de': 'ranken', 'it': 'volute'},
}
WITH = {'msa': 'مع', 'dz': 'ب', 'arabizi': 'b', 'mix': 'avec', 'eg': 'فيه', 'gulf': 'مع', 'fr': 'avec des', 'en': 'with',
        'es': 'con', 'tr': 'ile', 'de': 'mit', 'it': 'con'}
LOTS = {'msa': 'كثير من', 'dz': 'بزاف', 'arabizi': 'bzaf', 'mix': 'beaucoup de', 'eg': 'كتير', 'gulf': 'وايد', 'fr': 'beaucoup de',
        'en': 'lots of', 'es': 'muchas', 'tr': 'bol', 'de': 'viele', 'it': 'tanti'}
WITHOUT = {'msa': 'بدون', 'dz': 'بلا', 'arabizi': 'bla', 'mix': 'sans', 'eg': 'من غير', 'gulf': 'بدون', 'fr': 'sans', 'en': 'without',
           'es': 'sin', 'tr': 'olmadan', 'de': 'ohne', 'it': 'senza'}
DENS = {'simple': {'msa': 'بسيط', 'dz': 'ساهل', 'arabizi': 'sahel', 'mix': 'simple', 'eg': 'بسيط', 'gulf': 'بسيط', 'fr': 'simple',
                   'en': 'simple', 'es': 'sencillo', 'tr': 'basit', 'de': 'schlicht', 'it': 'semplice'},
        'dense': {'msa': 'كثيف', 'dz': 'معمّر', 'arabizi': 'm3amer', 'mix': 'chargé', 'eg': 'مليان', 'gulf': 'كثيف', 'fr': 'chargé',
                  'en': 'dense', 'es': 'cargado', 'tr': 'yoğun', 'de': 'dicht', 'it': 'ricco'}}

COLOR = {
    'red': {'msa': 'أحمر', 'dz': 'حمر', 'arabizi': '7mar', 'eg': 'أحمر', 'gulf': 'أحمر', 'fr': 'rouge', 'en': 'red', 'es': 'rojo', 'tr': 'kırmızı', 'de': 'rot', 'it': 'rosso'},
    'blue': {'msa': 'أزرق', 'dz': 'زرق', 'arabizi': 'zra9', 'eg': 'أزرق', 'gulf': 'أزرق', 'fr': 'bleu', 'en': 'blue', 'es': 'azul', 'tr': 'mavi', 'de': 'blau', 'it': 'blu'},
    'green': {'msa': 'أخضر', 'dz': 'خضر', 'arabizi': 'khdar', 'eg': 'أخضر', 'gulf': 'أخضر', 'fr': 'vert', 'en': 'green', 'es': 'verde', 'tr': 'yeşil', 'de': 'grün', 'it': 'verde'},
    'black': {'msa': 'أسود', 'dz': 'كحل', 'arabizi': 'k7al', 'eg': 'إسود', 'gulf': 'أسود', 'fr': 'noir', 'en': 'black', 'es': 'negro', 'tr': 'siyah', 'de': 'schwarz', 'it': 'nero'},
    'white': {'msa': 'أبيض', 'dz': 'بيض', 'arabizi': 'byad', 'eg': 'أبيض', 'gulf': 'أبيض', 'fr': 'blanc', 'en': 'white', 'es': 'blanco', 'tr': 'beyaz', 'de': 'weiß', 'it': 'bianco'},
    'gold': {'msa': 'ذهبي', 'dz': 'دهبي', 'arabizi': 'dhabi', 'eg': 'دهبي', 'gulf': 'ذهبي', 'fr': 'doré', 'en': 'gold', 'es': 'dorado', 'tr': 'altın', 'de': 'gold', 'it': 'oro'},
    'silver': {'msa': 'فضي', 'dz': 'فضي', 'arabizi': 'fedi', 'eg': 'فضي', 'gulf': 'فضي', 'fr': 'argenté', 'en': 'silver', 'es': 'plateado', 'tr': 'gümüş', 'de': 'silber', 'it': 'argento'},
    'pink': {'msa': 'وردي', 'dz': 'روز', 'arabizi': 'rose', 'eg': 'بمبي', 'gulf': 'وردي', 'fr': 'rose', 'en': 'pink', 'es': 'rosa', 'tr': 'pembe', 'de': 'rosa', 'it': 'rosa'},
    'purple': {'msa': 'بنفسجي', 'dz': 'مورو', 'arabizi': 'mauve', 'eg': 'موف', 'gulf': 'بنفسجي', 'fr': 'violet', 'en': 'purple', 'es': 'morado', 'tr': 'mor', 'de': 'lila', 'it': 'viola'},
    'navy': {'msa': 'كحلي', 'dz': 'بلو مارين', 'arabizi': 'bleu marine', 'eg': 'كحلي', 'gulf': 'كحلي', 'fr': 'bleu marine', 'en': 'navy', 'es': 'azul marino', 'tr': 'lacivert', 'de': 'dunkelblau', 'it': 'blu navy'},
}
for c in COLOR.values():
    c['mix'] = [c['dz'], c['fr']]

CM = {'msa': '{} سم', 'dz': '{} سونتي', 'arabizi': '{} cm', 'mix': '{} cm', 'eg': '{} سم', 'gulf': '{} سم', 'fr': '{} cm',
      'en': '{} cm', 'es': '{} cm', 'tr': '{} cm', 'de': '{} cm', 'it': '{} cm'}
FABRIC = {'velvet': {'msa': 'على قطيفة', 'dz': 'على القطيفة', 'arabizi': 'f9tifa', 'mix': 'sur velours', 'fr': 'sur velours', 'en': 'on velvet',
                     'es': 'en terciopelo', 'tr': 'kadife üzerine', 'de': 'auf samt', 'it': 'su velluto', 'eg': 'على قطيفة', 'gulf': 'على مخمل'},
          'light': {'msa': 'على حرير', 'dz': 'على الحرير', 'arabizi': 'f7rir', 'mix': 'sur soie', 'fr': 'sur soie', 'en': 'on silk',
                    'es': 'en seda', 'tr': 'ipek üzerine', 'de': 'auf seide', 'it': 'su seta', 'eg': 'على حرير', 'gulf': 'على حرير'},
          'knit': {'msa': 'على قماش مطاطي', 'dz': 'على تريكو', 'arabizi': 'f tricot', 'mix': 'sur jersey', 'fr': 'sur jersey', 'en': 'on a t-shirt',
                   'es': 'en camiseta', 'tr': 'tişört üzerine', 'de': 'auf jersey', 'it': 'su jersey', 'eg': 'على تيشيرت', 'gulf': 'على تيشيرت'}}

SHAPE = {
    'heart': {'msa': 'قلب', 'dz': 'قلب', 'arabizi': '9alb', 'mix': 'cœur', 'eg': 'قلب', 'gulf': 'قلب', 'fr': 'cœur', 'en': 'heart', 'es': 'corazón', 'tr': 'kalp', 'de': 'herz', 'it': 'cuore'},
    'star': {'msa': 'نجمة', 'dz': 'نجمة', 'arabizi': 'nejma', 'mix': 'étoile', 'eg': 'نجمة', 'gulf': 'نجمة', 'fr': 'étoile', 'en': 'star', 'es': 'estrella', 'tr': 'yıldız', 'de': 'stern', 'it': 'stella'},
    'circle': {'msa': 'دائرة', 'dz': 'دويرة', 'arabizi': 'dwira', 'mix': 'cercle', 'eg': 'دايرة', 'gulf': 'دائرة', 'fr': 'cercle', 'en': 'circle', 'es': 'círculo', 'tr': 'daire', 'de': 'kreis', 'it': 'cerchio'},
    'flower': {'msa': 'وردة', 'dz': 'نوارة', 'arabizi': 'nwara', 'mix': 'fleur', 'eg': 'وردة', 'gulf': 'وردة', 'fr': 'fleur', 'en': 'flower', 'es': 'flor', 'tr': 'çiçek', 'de': 'blume', 'it': 'fiore'},
    'crescent': {'msa': 'هلال', 'dz': 'هلال', 'arabizi': 'hlal', 'mix': 'croissant', 'eg': 'هلال', 'gulf': 'هلال', 'fr': 'croissant', 'en': 'crescent', 'es': 'media luna', 'tr': 'hilal', 'de': 'halbmond', 'it': 'mezzaluna'},
    'square': {'msa': 'مربع', 'dz': 'مربع', 'arabizi': 'mrab3', 'mix': 'carré', 'eg': 'مربع', 'gulf': 'مربع', 'fr': 'carré', 'en': 'square', 'es': 'cuadrado', 'tr': 'kare', 'de': 'quadrat', 'it': 'quadrato'},
    'diamond': {'msa': 'معين', 'dz': 'لوزة', 'arabizi': 'losange', 'mix': 'losange', 'eg': 'معين', 'gulf': 'معين', 'fr': 'losange', 'en': 'diamond', 'es': 'rombo', 'tr': 'baklava', 'de': 'raute', 'it': 'rombo'},
    'triangle': {'msa': 'مثلث', 'dz': 'مثلوث', 'arabizi': 'mtelt', 'mix': 'triangle', 'eg': 'مثلث', 'gulf': 'مثلث', 'fr': 'triangle', 'en': 'triangle', 'es': 'triángulo', 'tr': 'üçgen', 'de': 'dreieck', 'it': 'triangolo'},
    'crown': {'msa': 'تاج', 'dz': 'تاج', 'arabizi': 'taj', 'mix': 'couronne', 'eg': 'تاج', 'gulf': 'تاج', 'fr': 'couronne', 'en': 'crown', 'es': 'corona', 'tr': 'taç', 'de': 'krone', 'it': 'corona'},
    'butterfly': {'msa': 'فراشة', 'dz': 'فراشة', 'arabizi': 'faracha', 'mix': 'papillon', 'eg': 'فراشة', 'gulf': 'فراشة', 'fr': 'papillon', 'en': 'butterfly', 'es': 'mariposa', 'tr': 'kelebek', 'de': 'schmetterling', 'it': 'farfalla'},
}
INSIDE = {'msa': 'داخل', 'dz': 'جوا', 'arabizi': 'dakhel', 'mix': 'dans', 'eg': 'جوه', 'gulf': 'داخل', 'fr': 'dans un', 'en': 'inside a',
          'es': 'dentro de un', 'tr': 'içinde', 'de': 'in einem', 'it': 'dentro un'}
AND = {'msa': 'و', 'dz': 'و', 'arabizi': 'w', 'mix': 'et', 'eg': 'و', 'gulf': 'و', 'fr': 'et', 'en': 'and', 'es': 'y', 'tr': 've', 'de': 'und', 'it': 'e'}
TEXT_BELOW = {'msa': 'وتحته كلمة', 'dz': 'وتحتو كتبلي', 'arabizi': 'w ta7to ktebli', 'mix': 'et en dessous écris', 'eg': 'وتحته اكتبي',
              'gulf': 'وتحته اكتب', 'fr': 'avec en dessous le mot', 'en': 'with the word', 'es': 'con la palabra', 'tr': 'altına yaz',
              'de': 'darunter das wort', 'it': 'sotto la parola'}
NAMES = ['سارة', 'أمين', 'ياسمين', 'محمد', 'Lina', 'Sara', 'Amine', 'Rania', 'مريم', 'Yasmine', 'Nour', 'إيناس', 'Love', 'Baraka', 'عيد مبارك']


def pick(lang, table):
    if not table:
        return ''
    v = table.get(lang) or table.get('fr') or next(iter(table.values()))
    return random.choice(v) if isinstance(v, list) else v


_PROTECT = {w.lower() for langs in list(PARTS.values()) + list(TECH.values()) for ws in langs.values()
            for w in (ws if isinstance(ws, list) else [ws]) for w in w.split()}   # كلمات القطعة والتقنية لا تُشوَّه


def noise(s, lang):
    r = random.random()
    if lang in ('msa', 'dz', 'eg', 'gulf', 'mix') and r < 0.25:
        s = s.replace('ة', 'ه') if random.random() < 0.5 else s.replace('أ', 'ا').replace('إ', 'ا')
    if r > 0.85:
        s = s.lower() if random.random() < 0.5 else s.capitalize()
    if r > 0.95 and len(s) > 12:   # خطأ إملائي: حذف حرف داخل كلمة طويلة (لا نمسح كلمة القطعة القصيرة ولا الفراغ)
        ws = s.split(' ')
        long_ = [k for k, w in enumerate(ws) if len(w) >= 7 and not any(ch.isdigit() for ch in w) and w.lower() not in _PROTECT]
        if long_:
            k = random.choice(long_)
            i = random.randrange(2, len(ws[k]) - 2)
            ws[k] = ws[k][:i] + ws[k][i + 1:]
            s = ' '.join(ws)
    return ' '.join(s.split())


# ---------------------------------------------------------------------------
# الخطط والجمل
# ---------------------------------------------------------------------------
def gen_karakou(lang):
    part = random.choice(list(PARTS))
    plan = {'mode': 'karakou', 'part': part, 'family': None, 'technique': None, 'size': None, 'width_cm': None, 'motifs': {}, 'density': 'normal', 'color': None, 'accent': None, 'fabric': None}
    words = [pick(lang, OPEN), pick(lang, PARTS[part])]
    fam_p = 0.45 if part == 'strip' else 0.25
    if random.random() < fam_p:
        fam = random.choice(list(FAMILY))
        plan['family'] = fam
        words.append(pick(lang, FAMILY[fam]))
    elif random.random() < 0.6:
        words.append(pick(lang, KARAKOU))
    if random.random() < 0.35:
        t = random.choices(list(TECH), [4, 3, 2, 1])[0]
        plan['technique'] = t
        words.append(pick(lang, TECH[t]))
    if random.random() < 0.2:
        sz = random.choice([36, 38, 40, 42, 44, 46, 48])
        plan['size'] = sz
        words.append(SIZE[lang].format(sz))
    if random.random() < (0.45 if 'size' not in plan else 0.1):
        w = random.choice([20, 25, 28, 30, 35, 38, 40, 45, 60, 90])
        plan['width_cm'] = w
        words.append(CM[lang].format(w))
    for m in random.sample(list(MOTIF), random.choice([0, 1, 1, 2])):
        r = random.random()
        if r < 0.25:
            plan['motifs'][m] = 0
            words.append('%s %s' % (WITHOUT[lang], MOTIF[m][lang]))
        elif r < 0.55:
            plan['motifs'][m] = 3
            words.append('%s %s' % (LOTS[lang], MOTIF[m][lang]) if lang not in ('dz', 'arabizi') else '%s%s %s' % (WITH[lang], MOTIF[m][lang], LOTS[lang]))
        else:
            plan['motifs'][m] = 1
            words.append(('%s%s' if lang in ('dz',) else '%s %s') % (WITH[lang], MOTIF[m][lang]))
    if random.random() < 0.3:
        d = random.choice(['simple', 'dense'])
        plan['density'] = d
        words.append(DENS[d][lang])
    if random.random() < 0.5:
        c = random.choice(['gold', 'silver', 'red', 'black', 'white', 'navy'])
        plan['color'] = c
        words.append(pick(lang, COLOR[c]))
        if random.random() < 0.3:
            a = random.choice([x for x in ('red', 'pink', 'gold', 'white', 'blue') if x != c])
            plan['accent'] = a
            words.append({'msa': 'والورود', 'dz': 'والنوار', 'fr': 'et les fleurs', 'en': 'and the flowers'}.get(lang, AND[lang]) + ' ' + pick(lang, COLOR[a]))
    if random.random() < 0.2:
        f = random.choice(list(FABRIC))
        plan['fabric'] = f
        words.append(FABRIC[f][lang])
    nh = 3 if plan.get('family') else 2          # «رقبة قندورة»: العائلة بعد القطعة مباشرة
    head, rest = words[:nh], words[nh:]
    random.shuffle(rest)
    return plan, ' '.join(w for w in head + rest if w)


def gen_simple(lang):
    k = random.choice([1, 1, 2, 2, 3])
    plan = {'mode': 'simple', 'size_cm': None, 'layout': 'row', 'elements': []}
    parts = [pick(lang, OPEN)]
    shapes = random.sample(list(SHAPE), k if k < 3 else 2)
    nested = len(shapes) == 2 and random.random() < 0.4
    descs = []
    for s in shapes:
        c = random.choice(list(COLOR))
        cnt = 1
        el = {'type': 'shape', 'shape': s, 'color': c, 'count': 1}
        if not nested and random.random() < 0.2:
            cnt = random.choice([2, 3])
            el['count'] = cnt
        word = SHAPE[s][lang]
        num = {2: {'msa': 'اثنين', 'dz': 'زوج', 'arabizi': 'zouj', 'fr': 'deux', 'en': 'two', 'es': 'dos', 'tr': 'iki', 'de': 'zwei', 'it': 'due'},
               3: {'msa': 'ثلاث', 'dz': 'ثلاثة', 'arabizi': 'tlata', 'fr': 'trois', 'en': 'three', 'es': 'tres', 'tr': 'üç', 'de': 'drei', 'it': 'tre'}}
        pre = (num[cnt].get(lang, num[cnt]['fr']) + ' ') if cnt > 1 else ''
        if lang in ('en', 'tr', 'de'):
            descs.append(pre + pick(lang, COLOR[c]) + ' ' + word)
        else:
            descs.append(pre + word + ' ' + pick(lang, COLOR[c]))
        plan['elements'].append(el)
    if nested:
        plan['layout'] = 'nested'
        inner, outer = descs[0], descs[1]
        plan['elements'] = [plan['elements'][1], plan['elements'][0]]   # الخارجي أولاً
        parts.append('%s %s %s' % (inner, INSIDE[lang], outer))
    else:
        parts.append((' %s ' % AND[lang]).join(descs))
    if random.random() < 0.4:
        name = random.choice(NAMES)
        c = random.choice(['black', 'gold', 'red', 'navy', 'white'])
        plan['elements'].append({'type': 'text', 'text': name, 'color': c})
        if plan['layout'] == 'row':
            plan['layout'] = 'column'
        parts.append('%s "%s" %s' % (TEXT_BELOW[lang], name, pick(lang, COLOR[c])))
    if random.random() < 0.4:
        w = random.choice([5, 6, 7, 8, 10, 12, 15])
        plan['size_cm'] = w
        parts.append(CM[lang].format(w))
    if random.random() < 0.15:
        f = random.choice(list(FABRIC))
        plan['fabric'] = f
        parts.append(FABRIC[f][lang])
    return plan, ' '.join(p for p in parts if p)


PIECE = {
    'chest': {'msa': 'صدر', 'dz': 'صدر', 'arabizi': 'sder', 'mix': 'poitrine', 'eg': 'صدر', 'gulf': 'صدر', 'fr': 'poitrine', 'en': 'chest', 'es': 'pecho', 'tr': 'göğüs', 'de': 'brust', 'it': 'petto'},
    'sleeve': {'msa': 'كم', 'dz': 'كمام', 'arabizi': 'kmam', 'mix': 'manche', 'eg': 'كم', 'gulf': 'كم', 'fr': 'manche', 'en': 'sleeve', 'es': 'manga', 'tr': 'kol', 'de': 'ärmel', 'it': 'manica'},
    'hem': {'msa': 'حاشية', 'dz': 'الذيل', 'arabizi': 'dhil', 'mix': 'ourlet', 'eg': 'ديل', 'gulf': 'ذيل', 'fr': 'ourlet', 'en': 'hem', 'es': 'dobladillo', 'tr': 'etek ucu', 'de': 'saum', 'it': 'orlo'},
    'border': {'msa': 'طرف', 'dz': 'الطرف', 'arabizi': 'tarf', 'mix': 'bordure', 'eg': 'طرف', 'gulf': 'طرف', 'fr': 'bordure', 'en': 'border', 'es': 'borde', 'tr': 'kenar', 'de': 'rand', 'it': 'bordo'},
    'back': {'msa': 'ظهر', 'dz': 'ضهر', 'arabizi': 'dhar', 'mix': 'dos', 'eg': 'ضهر', 'gulf': 'ظهر', 'fr': 'dos', 'en': 'back', 'es': 'espalda', 'tr': 'sırt', 'de': 'rücken', 'it': 'schiena'},
    'neck': {'msa': 'رقبة', 'dz': 'رقبة', 'arabizi': 'rakba', 'mix': 'col', 'eg': 'رقبة', 'gulf': 'رقبة', 'fr': 'col', 'en': 'neck', 'es': 'cuello', 'tr': 'yaka', 'de': 'kragen', 'it': 'collo'},
    'trousers': PARTS['trousers'],
    'front': {'msa': 'واجهة', 'dz': 'الواجهة', 'arabizi': 'wajha', 'mix': 'devant', 'eg': 'وش', 'gulf': 'واجهة', 'fr': 'devant', 'en': 'front', 'es': 'frente', 'tr': 'ön', 'de': 'vorderteil', 'it': 'davanti'},
    'caftan_front': {'msa': 'واجهة', 'dz': 'الواجهة', 'fr': 'devant', 'en': 'front', 'mix': 'devant'},
    'dlala': {'msa': 'دلالة', 'dz': 'دلالة', 'arabizi': 'dlala', 'fr': 'dlala', 'en': 'dlala head cover'},
    'ajar': {'msa': 'عجار', 'dz': 'العجار', 'arabizi': '3jar', 'fr': 'adjar', 'en': 'ajar veil'},
    'fouta': {'msa': 'فوطة', 'dz': 'الفوطة', 'arabizi': 'fouta', 'fr': 'fouta', 'en': 'fouta apron'},
    'shoulder': {'msa': 'كتف', 'dz': 'الكتف', 'arabizi': 'ktef', 'fr': 'épaule', 'en': 'shoulder'},
}
SET = {'msa': 'طقم كامل', 'dz': 'كامل', 'arabizi': 'kamel', 'mix': 'complet', 'eg': 'طقم كامل', 'gulf': 'طقم كامل', 'fr': 'ensemble complet',
       'en': 'full set', 'es': 'conjunto completo', 'tr': 'tam set', 'de': 'komplettes set', 'it': 'set completo'}
ARABIC_LANGS = ('msa', 'dz', 'eg', 'gulf')


KABYLE_ARCH_WORDS = {
    'amazigh_meander': {'msa': ['حلزوني أمازيغي', 'حلزون مربع'], 'dz': ['حلزوني', 'امازيغي'], 'fr': ['meandre amazigh', 'spirale'], 'en': ['amazigh meander', 'spiral'], 'mix': ['amazigh meander حلزوني']},
    'diamond_tapestry': {'msa': ['شبكة معينات', 'معينات متشابكة'], 'dz': ['شبكة معينات', 'معينات'], 'fr': ['tapisserie losanges'], 'en': ['diamond tapestry', 'lattice'], 'mix': ['diamond lattice شبكة']},
    'trained_floral_u': {'msa': ['أغصان وورود', 'طرز زهري'], 'dz': ['بأغصان وورود', 'سيسي'], 'fr': ['floral kabyle', 'rinceaux'], 'en': ['floral kabyle vines'], 'mix': ['sissi floral أغصان']},
    'trained_floral_v': {'msa': ['عصري V بأغصان وورود'], 'dz': ['عصري V بأغصان'], 'fr': ['col V floral moderne'], 'en': ['modern V floral'], 'mix': ['modern V floral عصري']},
    'v_chevron_wings': {'msa': ['عصري V بأجنحة قبائلية'], 'dz': ['عصري بأجنحة V'], 'fr': ['col V chevrons'], 'en': ['modern V chevron wings'], 'mix': ['V chevron أجنحة']},
    'layered_bands_classic': {'msa': ['أشرطة قبائلية تقليدية'], 'dz': ['أشرطة تقليدية كثيفة'], 'fr': ['bandes kabyles classiques'], 'en': ['classic kabyle bands'], 'mix': ['classic bands أشرطة']},
}


def gen_garment(lang):
    from dst_ai.design import garments as GM
    gk = random.choice([k for k in GM.G if k != 'karakou'])     # الكاراكو له وضع خاص (karakou)
    g = GM.G[gk]
    ar = [w for w in g['words'] if not w.isascii()]
    la = [w for w in g['words'] if w.isascii()]
    name = random.choice(ar if (lang in ARABIC_LANGS or (lang == 'mix' and random.random() < 0.6)) and ar else (la or ar))
    plan = {'mode': 'garment', 'garment': gk, 'family': g.get('family'), 'piece': None, 'set': False, 'arch': None, 'color': None, 'width_cm': None}
    parts = [pick(lang, OPEN)]
    r = random.random()
    if r < 0.42:
        pk = random.choice(list(g['pieces']))
        pdef = g['pieces'][pk]
        w = pick(lang, PARTS['strip'] if pdef.get('part') == 'strip' else PIECE.get(pk, {}))
        if w and w not in name:
            plan['piece'] = pk
            parts.append(w)
    elif r < 0.68:
        plan['set'] = True
        parts.append(SET[lang])
    parts.append(name)
    if gk == 'kabyle' and random.random() < 0.7:
        arch_k = random.choice(list(KABYLE_ARCH_WORDS))
        plan['arch'] = arch_k
        parts.append(pick(lang, KABYLE_ARCH_WORDS[arch_k]))
    if random.random() < 0.25:
        c = random.choice(['gold', 'silver', 'white', 'red'])
        plan['color'] = c
        parts.append(pick(lang, COLOR[c]))
    if random.random() < 0.2:
        w = random.choice([20, 30, 40, 60])
        plan['width_cm'] = w
        parts.append(CM[lang].format(w))
    return plan, ' '.join(p for p in parts if p)


def clean(plan):
    """نحذف الحقول الفارغة لتقصير الإجابة (أسرع على المعالج)."""
    out = {}
    for k, v in plan.items():
        if v in (None, False, {}, []) or (k == 'density' and v == 'normal') or (k == 'layout' and v == 'row'):
            continue
        out[k] = v
    return out


def sample():
    lang = random.choices(LANGS, LANG_W)[0]
    kind = random.choices(['karakou', 'simple', 'garment'], [4, 3, 3])[0]
    plan, text = {'karakou': gen_karakou, 'simple': gen_simple, 'garment': gen_garment}[kind](lang)
    return {'lang': lang, 'text': noise(text, lang), 'plan': clean(plan)}


def to_chat(ex):
    return {'messages': [{'role': 'system', 'content': SYSTEM},
                         {'role': 'user', 'content': ex['text']},
                         {'role': 'assistant', 'content': json.dumps(ex['plan'], ensure_ascii=False, separators=(',', ':'))}],
            'lang': ex['lang']}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--n', type=int, default=8000)
    ap.add_argument('--val', type=int, default=400)
    ap.add_argument('--seed', type=int, default=7)
    a = ap.parse_args()
    random.seed(a.seed)
    out = os.path.join(HERE, 'data')
    os.makedirs(out, exist_ok=True)
    seen, rows = set(), []
    while len(rows) < a.n + a.val:
        ex = sample()
        if ex['text'] in seen:
            continue
        seen.add(ex['text'])
        rows.append(to_chat(ex))
    for name, part in (('train', rows[a.val:]), ('val', rows[:a.val])):
        with open(os.path.join(out, name + '.jsonl'), 'w', encoding='utf-8') as f:
            for r in part:
                f.write(json.dumps(r, ensure_ascii=False) + '\n')
    print('train %d, val %d -> %s' % (a.n, a.val, out))


if __name__ == '__main__':
    main()
