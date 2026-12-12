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
}
GARMENT_AR = {'karakou': 'الكاراكو', 'caftan': 'القفطان', 'fergani': 'الفرقاني', 'annabi': 'العنابية', 'kabyle': 'الجبة القبائلية',
              'melhfa_chaouia': 'الملحفة الشاوية', 'chedda': 'الشدة التلمسانية', 'blouza': 'البلوزة الوهرانية', 'bedroun': 'البدرون'}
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
    t = ' ' + str(text).lower() + ' '
    return [k for k, ws in WORDS.items() if any(w in t for w in ws)]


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
