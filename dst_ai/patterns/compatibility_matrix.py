# -*- coding: utf-8 -*-
"""
مصفوفة التوافق: تمنع خلط أنواع الألبسة والقطع والتقنيات والأقمشة والمقاسات قبل التوليد (الخطوة 3 من خطة المستخدم).

check(garment, piece, technique, fabric, size, width_mm) ← قائمة مشاكل مع البديل التراثي الصحيح.
validate(...) يرفع CompatibilityError عند أول مشكلة (strict) أو يرجع الطلب مصححاً.
مفاتيح الألبسة نفس مفاتيح dst_ai.design.garments.G، وأسماء القطع نفس أسماء البرنامج + أسماء الخطة.
"""
from dst_ai.patterns import sizing_table as ST


class CompatibilityError(ValueError):
    def __init__(self, msg, suggestion=None):
        super().__init__(msg)
        self.suggestion = suggestion


#            القطع المسموحة                                 أشكال الفصالة                        التقنيات                          الأقمشة                    الكثافة (مم)
MATRIX = {
    'karakou': (['neck', 'chest', 'sleeve', 'back', 'dfara', 'strip', 'trousers'],
                ['v_neck', 'square_neck', 'round_neck', 'trapezoid_sleeve', 'back_panel', 'straight_border', 'sarouel_hem'],
                ['fetla', 'majboud', 'chaara', 'cantille'], ['velvet', 'satin_duchesse'], (0.36, 0.42)),
    'caftan': (['front', 'front_placket', 'neck', 'sleeve', 'back', 'hem', 'border', 'belt'],
               ['straight_placket', 'v_neck', 'trapezoid_sleeve', 'back_panel', 'hem_curve', 'straight_border'],
               ['majboud', 'fetla', 'sfifa'], ['velvet', 'brocade', 'satin_duchesse'], (0.36, 0.40)),
    'fergani': (['chest', 'sleeve', 'back', 'hem'], ['full_bodice', 'u_neck', 'trapezoid_sleeve', 'hem_curve'],
                ['majboud', 'fetla'], ['velvet', 'velvet_genoese'], (0.34, 0.38)),
    'annabi': (['neck', 'chest', 'sleeve', 'hem', 'dlala'], ['round_neck', 'v_neck', 'bell_sleeve', 'hem_curve', 'trapezoid_sleeve'],
               ['tell', 'fetla', 'beading', 'sequin'], ['velvet', 'satin_duchesse', 'tulle'], (0.40, 0.45)),
    'kabyle': (['chest', 'sleeve', 'hem', 'fouta', 'belt'], ['kabyle_square', 'kabyle_round', 'straight_border', 'hem_curve'],
               ['zigzag', 'satin', 'cross'], ['cotton_linen', 'crepe_silk', 'woven'], (0.38, 0.44)),
    'melhfa_chaouia': (['shoulder', 'chest', 'hem', 'border', 'belt', 'side_panel'], ['straight_border', 'hem_curve'],
                       ['geometric', 'triple_run', 'zigzag', 'satin'], ['cotton_linen', 'light_wool', 'velvet', 'light'],
                       (0.38, 0.44)),
    'chedda': (['caftan_front', 'front', 'sleeve', 'fouta', 'hem', 'border', 'crown'],
               ['straight_placket', 'trapezoid_sleeve', 'hem_curve', 'straight_border'],
               ['majboud', 'fetla', 'pearl', 'beading'], ['velvet', 'brocade'], (0.34, 0.38)),
    'blouza': (['chest', 'chest_yoke', 'sleeve', 'hem'], ['round_neck', 'bell_sleeve', 'hem_curve'],
               ['satin', 'beading', 'sequin', 'raised_satin'], ['satin_duchesse', 'tulle', 'crepe_silk', 'light'], (0.40, 0.46)),
    'bedroun': (['chest', 'neck', 'waist', 'hem', 'shoulder', 'trousers'], ['v_neck', 'straight_placket', 'hem_curve', 'sarouel_hem'],
                ['fetla', 'chaara', 'beading'], ['satin_duchesse', 'crepe_silk', 'velvet'], (0.40, 0.45)),
    'melhfa_nailia': (['chest', 'sleeve', 'border', 'hem'], ['round_neck', 'straight_border', 'hem_curve'],
                      ['fetla', 'satin', 'geometric'], ['crepe_silk', 'satin_duchesse', 'cotton_linen', 'light'], (0.38, 0.45)),
    'melhfa_sahara': (['chest', 'border', 'hem', 'sleeve'], ['straight_border', 'hem_curve'],
                      ['geometric', 'satin', 'triple_run'], ['cotton_linen', 'light_wool', 'light'], (0.38, 0.45)),
    'tuareg': (['chest', 'border', 'sleeve'], ['straight_border', 'hem_curve'],
               ['geometric', 'satin', 'triple_run'], ['cotton_linen', 'light_wool', 'light'], (0.38, 0.44)),
    'haik': (['ajar', 'border'], ['straight_border'], ['satin', 'fetla'], ['light', 'crepe_silk', 'tulle'], (0.40, 0.48)),
    'qachabiya': (['neck', 'front', 'sleeve', 'border'], ['straight_placket', 'straight_border'],
                  ['satin', 'triple_run', 'sfifa'], ['wool_camel', 'light_wool'], (0.36, 0.42)),
    'burnous': (['front', 'border', 'shoulder', 'chest'], ['straight_placket', 'straight_border'],
                ['satin', 'triple_run', 'sfifa'], ['wool_camel', 'light_wool'], (0.36, 0.42)),
}
GARMENT_AR = {'karakou': 'الكاراكو', 'caftan': 'القفطان', 'fergani': 'الفرقاني', 'annabi': 'العنابية', 'kabyle': 'الجبة القبائلية',
              'melhfa_chaouia': 'الملحفة الشاوية', 'chedda': 'الشدة التلمسانية', 'blouza': 'البلوزة الوهرانية', 'bedroun': 'البدرون',
              'melhfa_nailia': 'الملحفة النايلية', 'melhfa_sahara': 'الملحفة الصحراوية', 'tuareg': 'اللباس التارقي',
              'haik': 'الحايك والعجار', 'qachabiya': 'القشابية', 'burnous': 'البرنوس'}
# تقنيات خاصة بعائلة واحدة: وجودها في لباس آخر = خلط
SIGNATURE = {'zigzag': 'kabyle', 'tell': 'annabi', 'geometric': 'melhfa_chaouia', 'cross': 'kabyle'}
WORDS = {   # كلمات الطلب ← تقنية
    'fetla': ['فتلة', 'fetla', 'fatla', 'ftla'], 'majboud': ['مجبود', 'majboud', 'mejboud', 'medjboud'],
    'chaara': ['شعرة', 'chaara'], 'cantille': ['كنتيل', 'cannetille', 'cantille'], 'tell': ['تل', 'tell', 'tulle'],
    'zigzag': ['زيقزاق', 'زيڨزاڨ', 'زقزاق', 'zigzag', 'zig zag'], 'beading': ['خرز', 'beads', 'perles'],
    'sequin': ['ترتر', 'paillettes', 'sequin'], 'pearl': ['لؤلؤ', 'جوهر', 'perle', 'pearl'], 'cross': ['ايتامين', 'إيتامين', 'cross stitch', 'point de croix'],
    'geometric': ['هندسي', 'géométrique', 'geometric'], 'raised_satin': ['بارز', 'relief', 'puff', '3d'],
}


def technique_from_text(text):
    import re
    t = ' ' + str(text).lower() + ' '
    toks = set(re.findall(r'[^\W_]+', t))
    out = []
    for k, ws in WORDS.items():
        for w in ws:
            wl = w.lower()
            if (' ' in wl and wl in t) or (' ' not in wl and (wl in toks or ('بال' + wl) in toks or ('ال' + wl) in toks or ('ب' + wl) in toks)):
                out.append(k)
                break
    return out


def check(garment, piece=None, technique=None, fabric=None, size=None, width_mm=None, spacing=None):
    """يرجع قائمة [(المستوى، الرسالة، البديل)]؛ فارغة = متوافق."""
    out = []
    if garment not in MATRIX:
        return out                                        # لباس خارج المصفوفة (حايك، ملاحف الجنوب…): لا قيود صارمة
    pieces, cuts, techs, fabs, (dlo, dhi) = MATRIX[garment]
    name = GARMENT_AR.get(garment, garment)
    if piece and piece not in pieces and piece not in cuts:
        out.append(('error', 'القطعة «%s» ليست من قطع %s' % (piece, name), pieces[0]))
    for t in ([technique] if isinstance(technique, str) else (technique or [])):
        if t in SIGNATURE and SIGNATURE[t] != garment:
            out.append(('error', 'تقنية «%s» خاصة بـ%s ولا توضع على %s' % (t, GARMENT_AR[SIGNATURE[t]], name), techs[0]))
        elif t not in techs and t not in ('satin', 'run', 'triple_run'):
            out.append(('warn', 'تقنية «%s» غير معتادة في %s' % (t, name), techs[0]))
    if fabric and fabric not in fabs and not (fabric == 'velvet' and 'velvet_genoese' in fabs):
        out.append(('warn', 'قماش «%s» غير معتاد لـ%s' % (fabric, name), fabs[0]))
    if spacing is not None and not (dlo - 0.02 <= spacing <= dhi + 0.02):
        out.append(('warn', 'كثافة %.2f مم خارج مجال %s (%.2f–%.2f)' % (spacing, name, dlo, dhi), (dlo + dhi) / 2))
    if size is not None and width_mm is not None and piece:
        m = ST.size(size)
        lim = {'sleeve': m['sleeve_top'], 'neck': m['shoulder'], 'chest': m['shoulder'], 'back': m['shoulder'],
               'front': m['placket_len'], 'caftan_front': m['placket_len']}.get(piece)
        if lim and width_mm > lim * 1.05:
            out.append(('error', 'عرض %.0f مم أكبر من %s لمقاس %d (%.0f مم)' % (width_mm, piece, m['size'], lim), round(lim * 0.9)))
    return out


def validate(garment, piece=None, technique=None, fabric=None, size=None, width_mm=None, spacing=None, strict=True):
    """strict: يرفع CompatibilityError عند أي خطأ. وإلا يرجع (الطلب المصحح، الرسائل)."""
    issues = check(garment, piece, technique, fabric, size, width_mm, spacing)
    errs = [i for i in issues if i[0] == 'error']
    if strict and errs:
        lvl, msg, sug = errs[0]
        raise CompatibilityError('%s — البديل: %s' % (msg, sug), sug)
    fixed = dict(garment=garment, piece=piece, technique=technique, fabric=fabric, size=size, width_mm=width_mm, spacing=spacing)
    for lvl, msg, sug in issues:
        if 'القطعة' in msg:
            fixed['piece'] = sug
        elif 'تقنية' in msg and lvl == 'error':
            fixed['technique'] = sug
        elif msg.startswith('عرض'):
            fixed['width_mm'] = sug
        elif msg.startswith('كثافة'):
            fixed['spacing'] = sug
    return fixed, issues


GARMENT_DETAILS = {
    'karakou': {'region': 'الوسط (العاصمة)', 'cut': 'سترة مفتوحة برقبة V/مربعة + كم شبه منحرف + سروال مدور/شلقة',
                'motifs': 'الرمانة، ورق العنب، البُطة العاصمية، التوريق', 'diff': 'تطريز متوازن ومفتوح بالفتلة أو المجبود مع فراغ 20 مم للسفية والعقاد'},
    'caftan': {'region': 'الوسط والغرب', 'cut': 'ثوب طويل مفتوح من الأمام على طول الصدر والذيل',
               'motifs': 'أرابيسك عثماني/مغاربي متصل على شريطَي الفتحة', 'diff': 'شريطان متناظران طويلان يمين ويسار السفية والعقاد (حتى 90 سم)'},
    'fergani': {'region': 'الشرق (قسنطينة)', 'cut': 'قندورة قطيفة جينوا بياقة U/V وصدرية ممتدة حتى الخصر',
                'motifs': 'الطاووس القسنطيني، الصينية، السنبلة، التاج', 'diff': 'أكثف تطريز مجبود ذهبي في الجزائر (0.34–0.38 مم) مع تجنب بنسات الصدر'},
    'annabi': {'region': 'الشرق (عنابة)', 'cut': 'قندورة ناعمة بياقة دائرية/V مع الدلالة',
               'motifs': 'نجوم التل، زهور متباعدة، ترصيع الخرز والترتر', 'diff': 'أخف من الفرقاني وتتميز بطرز التل واللؤلؤ والأحجار'},
    'kabyle': {'region': 'القبائل', 'cut': 'صدرية مربعة/دائرية (تاقندورت) + أشرطة كم + فوطة + تاسفيفث',
               'motifs': 'تيفيناغ، المعين/العين، الزيقزاق، السنبلة', 'diff': 'هندسي 100% بـ 6 ألوان زاهية متباينة (لا ورود عاصمية)'},
    'melhfa_chaouia': {'region': 'الأوراس', 'cut': 'أشرطة أطراف طويلة + موضع الخلال (الكتف) + المحزمة',
                       'motifs': 'معينات ومثلثات أوراسية، مشط، خطوط متكسرة', 'diff': 'هندسي أوراسي بسيط ومتباعد على قماش خفيف أو صوف خفيف'},
    'chedda': {'region': 'الغرب (تلمسان)', 'cut': 'قفطان قصير + أكمام + فوطة + شاشية/تاج',
                'motifs': 'أقواس أندلسية، وردة تلمسان، لؤلؤ وخرز', 'diff': 'مجبود ذهبي تلمساني كثيف مرصّع باللؤلؤ الأبيض'},
    'blouza': {'region': 'الغرب (وهران)', 'cut': 'صدرية دائرية (Yoke) + أكمام قصيرة مروحية + حاشية',
               'motifs': 'باقات ورود ناعمة، فراشات، خرز وترتر', 'diff': 'تطريز خفيف ولامع بالخيط الحريري والخرز (لا مجبود ثقيل)'},
    'bedroun': {'region': 'الوسط (العاصمة)', 'cut': 'صدرية متصلة بسروال واسع في قطعة واحدة',
                'motifs': 'خطوط نباتية عمودية وأقواس عاصمية رقيقة', 'diff': 'أخف وأطول عمودياً من الكاراكو ليتناسب مع القطعة الواحدة'},
    'melhfa_nailia': {'region': 'الهضاب العليا', 'cut': 'صدرية وأكمام واسعة + حاشيات طويلة متوازية',
                      'motifs': 'أغصان ناعمة وشرائط هندسية نباتية', 'diff': 'أشرطة متوازية ناعمة تلائم الطبقات الفضفاضة'},
    'melhfa_sahara': {'region': 'الجنوب', 'cut': 'أشرطة أطراف وحواشٍ طويلة',
                      'motifs': 'معينات وساعات رملية بألوان صحراوية دافئة', 'diff': 'خفيف ومفتوح المسافات على أقمشة خفيفة'},
    'tuareg': {'region': 'الأهقار والطاسيلي', 'cut': 'لوحة صدر + أشرطة أطراف',
               'motifs': 'صليب أغاديز، تيسغناس، خطوط فضية دقيقة', 'diff': 'هندسي دقيق بالفضي والأبيض على قماش نيلي'},
    'haik': {'region': 'الوسط', 'cut': 'العجار (قطعة وجه مستطيلة رقيقة)',
             'motifs': 'تخريم وزخارف بيضاء ناعمة جداً', 'diff': 'أخف كثافة (0.40–0.48 مم) بخيط أبيض على قماش رقيق'},
    'qachabiya': {'region': 'الداخل والهضاب', 'cut': 'رقبة وفتحة صدر + قلنسوة + أكمام + جيوب',
                  'motifs': 'سفية متينة وزخارف هندسية ذكورية متزنة', 'diff': 'غرز متينة (Triple Run + Satin) فوق الصوف والوبر'},
    'burnous': {'region': 'التراب الوطني', 'cut': 'حاشية أمامية مزدوجة + قلمونة + كتف',
                'motifs': 'سفية وضفيرة تقليدية بيضاء أو ذهبية', 'diff': 'حواشٍ طويلة متينة على الصوف الأبيض أو الأسود/البني'},
}


def describe_garment(garment):
    """وصف كامل للباس: المنطقة، القطع، التقنيات، الأقمشة، الفصالة، والاختلاف الجوهري."""
    if garment not in MATRIX:
        return None
    pieces, cuts, techs, fabs, (dlo, dhi) = MATRIX[garment]
    det = GARMENT_DETAILS.get(garment, {})
    return {
        'garment': garment,
        'name_ar': GARMENT_AR.get(garment, garment),
        'region': det.get('region', ''),
        'pieces': pieces,
        'cuts': cuts,
        'techniques': techs,
        'fabrics': fabs,
        'spacing_mm': (dlo, dhi),
        'silhouette': det.get('cut', ''),
        'motifs': det.get('motifs', ''),
        'key_difference': det.get('diff', ''),
    }


def compare_garments(g1, g2):
    """مقارنة دقيقة بين لباسين جزائريين: القطع الحصرية، التقنيات الحصرية، الأقمشة، والفروق."""
    d1, d2 = describe_garment(g1), describe_garment(g2)
    if not d1 or not d2:
        raise CompatibilityError('لباس غير معروف في المصفوفة: %s / %s' % (g1, g2))
    p1, p2 = set(d1['pieces']), set(d2['pieces'])
    t1, t2 = set(d1['techniques']), set(d2['techniques'])
    f1, f2 = set(d1['fabrics']), set(d2['fabrics'])
    return {
        'garment_1': d1['name_ar'],
        'garment_2': d2['name_ar'],
        'shared_pieces': sorted(p1 & p2),
        'only_in_1_pieces': sorted(p1 - p2),
        'only_in_2_pieces': sorted(p2 - p1),
        'only_in_1_techniques': sorted(t1 - t2),
        'only_in_2_techniques': sorted(t2 - t1),
        'shared_fabrics': sorted(f1 & f2),
        'spacing_1_mm': d1['spacing_mm'],
        'spacing_2_mm': d2['spacing_mm'],
        'difference_1': d1['key_difference'],
        'difference_2': d2['key_difference'],
    }
