# -*- coding: utf-8 -*-
"""
كتالوج الأزياء التقليدية الجزائرية النسائية: لكل زي قطعه المطرزة، نوع التطريز، الألوان، القماش.
  - طريقة 'library' : تطريز الفتلة/المجبود الذهبي ← القالب المتعلَّم من مكتبتك (karakou.generate)
  - طريقة 'classic' : نفس الأسلوب لكن بقالب إجرائي بالمقاس المطلوب (للقطع الصغيرة كالعجار)
  - طريقة 'band' / 'panel' : تطريز هندسي أمازيغي/صحراوي (geometric.py)
"""
import os
import random

from dst_ai.design import designer as dz

G = {
    # ---------------- الشرق ----------------
    'fergani': {
        'family': 'gandoura',
        'ar': 'القندورة القسنطينية (الفرقاني)', 'region': 'الشرق',
        'words': ['قندورة قسنطينية', 'القندورة القسنطينية', 'قسنطينية', 'قسنطيية', 'قسنطيني', 'فرقاني', 'الفرقاني', 'gandoura constantinoise', 'fergani', 'constantinoise'],
        'fabric': 'velvet', 'color': 'gold', 'metallic': True,
        'note': 'قطيفة + خيوط ذهبية (المجبود/الفتلة)، تطريز كثيف',
        'pieces': {
            'chest': {'ar': 'الصدر', 'how': 'library', 'part': 'neck', 'density': 0.55},
            'sleeve': {'ar': 'الكم', 'how': 'library', 'part': 'sleeve', 'density': 0.55},
            'hem': {'ar': 'الحاشية (الذيل)', 'how': 'library', 'part': 'dfara', 'density': 0.55},
        }},
    'annabi': {
        'family': 'gandoura',
        'ar': 'القندورة العنابية (الفتلة العنابية)', 'region': 'الشرق',
        'words': ['عنابية', 'العنابية', 'قندورة عنابية', 'فتلة عنابية', 'annabi', 'annabia'],
        'fabric': 'velvet', 'color': 'gold', 'metallic': True,
        'note': 'خيوط ذهبية مع أحجار — نقاط/لؤلؤ أكثر',
        'pieces': {
            'chest': {'ar': 'الصدر', 'how': 'library', 'part': 'neck', 'weights': {'dot': 6}},
            'sleeve': {'ar': 'الكم', 'how': 'library', 'part': 'sleeve', 'weights': {'dot': 6}},
            'dlala': {'ar': 'الدلالة (غطاء الرأس)', 'how': 'classic', 'part': 'dfara', 'size': (400, 120)},
        }},
    'melhfa_chaouia': {
        'family': 'chaoui',
        'ar': 'الملحفة الشاوية', 'region': 'الأوراس',
        'words': ['ملحفة شاوية', 'الملحفة الشاوية', 'شاوية', 'الشاوية', 'chaouia', 'chaoui'],
        'fabric': 'light', 'style': 'chaoui',
        'note': 'تطريز هندسي أمازيغي بسيط على الأطراف',
        'pieces': {
            'border': {'ar': 'شريط الطرف', 'how': 'band', 'size': (600, 70)},
            'shoulder': {'ar': 'موضع الخلال (الكتف)', 'how': 'panel', 'size': (120, 120)},
        }},
    # ---------------- الوسط ----------------
    'karakou': {
        'family': 'karakou',
        'ar': 'الكاراكو العاصمي', 'region': 'الوسط',
        'words': ['كاراكو', 'الكاراكو', 'karakou', 'karako'],
        'fabric': 'velvet', 'color': 'gold', 'metallic': True,
        'note': 'سترة قطيفة بالفتلة أو المجبود',
        'pieces': {
            'neck': {'ar': 'الرقبة', 'how': 'library', 'part': 'neck'},
            'sleeve': {'ar': 'الكم', 'how': 'library', 'part': 'sleeve'},
            'back': {'ar': 'الظهر', 'how': 'library', 'part': 'back'},
            'dfara': {'ar': 'الضفيرة', 'how': 'library', 'part': 'dfara'},
            'trousers': {'ar': 'السروال', 'how': 'library', 'part': 'trousers'},
        }},
    'bedroun': {
        'family': 'karakou',
        'ar': 'البدرون العاصمي', 'region': 'الوسط',
        'words': ['بدرون', 'البدرون', 'bedroun', 'badroun'],
        'fabric': 'velvet', 'color': 'gold', 'metallic': True,
        'note': 'صدرية مطرزة متصلة بسروال واسع',
        'pieces': {
            'chest': {'ar': 'الصدرية', 'how': 'library', 'part': 'neck'},
            'trousers': {'ar': 'السروال', 'how': 'library', 'part': 'trousers'},
        }},
    'haik': {
        'family': 'karakou',
        'ar': 'الحايك والعجار', 'region': 'الوسط',
        'words': ['حايك', 'الحايك', 'عجار', 'العجار', 'haik', 'hayek', 'adjar', 'ajar'],
        'fabric': 'light', 'color': 'white',
        'note': 'العجار: قطعة خفيفة مطرزة بخيط أبيض ناعم',
        'pieces': {
            'ajar': {'ar': 'العجار', 'how': 'classic', 'part': 'dfara', 'size': (300, 90), 'density': 0.3},
        }},
    # ---------------- الغرب ----------------
    'chedda': {
        'family': 'karakou',
        'ar': 'الشدة التلمسانية', 'region': 'الغرب',
        'words': ['شدة', 'الشدة', 'شدة تلمسانية', 'الشدة التلمسانية', 'تلمسانية', 'chedda', 'chedda tlemcenienne'],
        'fabric': 'velvet', 'color': 'gold', 'metallic': True,
        'note': 'قفطان قطيفة مطرز بالفتلة (تراث اليونسكو)',
        'pieces': {
            'caftan_front': {'ar': 'واجهة القفطان', 'how': 'library', 'part': 'back', 'density': 0.55},
            'sleeve': {'ar': 'الكم', 'how': 'library', 'part': 'sleeve', 'density': 0.55},
            'border': {'ar': 'الحاشية', 'how': 'library', 'part': 'dfara', 'density': 0.55},
        }},
    'blouza': {
        'family': 'robe',
        'ar': 'البلوزة الوهرانية', 'region': 'الغرب',
        'words': ['بلوزة', 'البلوزة', 'بلوزة وهرانية', 'وهرانية', 'blouza', 'blousa', 'blouza oranaise'],
        'fabric': 'light', 'color': 'gold',
        'note': 'قماش خفيف لامع، زينة عند الصدر والأكمام (خرز وترتر ← نقاط وورود صغيرة)',
        'pieces': {
            'chest': {'ar': 'الصدر', 'how': 'library', 'part': 'neck', 'density': 0.3, 'weights': {'dot': 6, 'flower': 6}},
            'sleeve': {'ar': 'الكم', 'how': 'library', 'part': 'sleeve', 'density': 0.3, 'weights': {'dot': 6}},
        }},
    # ---------------- القبائل ----------------
    'kabyle': {
        'family': 'kabyle',
        'ar': 'الجبة القبائلية', 'region': 'القبائل',
        'words': ['جبة قبائلية', 'الجبة القبائلية', 'قبائلية', 'القبائلية', 'قبائلي', 'القبائلي', 'قبايلية', 'قبايلي', 'robe kabyle', 'kabyle', 'kabyle dress', 'taqendurt'],
        'fabric': 'woven', 'style': 'kabyle', 'technique': 'geometric',
        'note': 'ألوان زاهية ورموز أمازيغية هندسية (أشرطة)',
        'pieces': {
            'chest': {'ar': 'شريط الصدر', 'how': 'band', 'size': (320, 80)},
            'sleeve': {'ar': 'شريط الكم', 'how': 'band', 'size': (280, 60)},
            'hem': {'ar': 'شريط الحاشية', 'how': 'band', 'size': (700, 110)},
            'fouta': {'ar': 'الفوطة', 'how': 'band', 'size': (500, 70), 'style': 'fouta'},
        }},
    # ---------------- الجنوب ----------------
    'melhfa_sahara': {
        'family': 'chaoui',
        'ar': 'الملحفة الصحراوية', 'region': 'الجنوب',
        'words': ['ملحفة صحراوية', 'الملحفة الصحراوية', 'صحراوية', 'تندوفية', 'melhfa', 'mlahfa', 'saharienne'],
        'fabric': 'light', 'style': 'sahara',
        'note': 'ألوان جذابة ونقوش بسيطة',
        'pieces': {'border': {'ar': 'شريط الطرف', 'how': 'band', 'size': (600, 60)}}},
    'tuareg': {
        'family': 'chaoui',
        'ar': 'اللباس التارقي', 'region': 'الأهقار والطاسيلي',
        'words': ['تارقي', 'التارقي', 'تارقية', 'توارق', 'الطوارق', 'tuareg', 'touareg', 'targui', 'tamashek'],
        'fabric': 'light', 'style': 'tuareg', 'bg': '#1a237e',
        'note': 'قماش نيلي وزخارف فضية هندسية دقيقة (صليب أغاديز، تيسغناس)',
        'pieces': {
            'chest': {'ar': 'لوحة الصدر', 'how': 'panel', 'size': (220, 180)},
            'border': {'ar': 'شريط الطرف', 'how': 'band', 'size': (500, 60)},
        }},
    'melhfa_nailia': {
        'family': 'chaoui',
        'ar': 'الملحفة النايلية', 'region': 'أولاد نايل',
        'words': ['نايلية', 'النايلية', 'نايلي', 'النايلي', 'فستان نايلي', 'ملحفة نايلية', 'اولاد نايل', 'أولاد نايل', 'nailia', 'naili'],
        'fabric': 'light', 'style': 'nailia',
        'note': 'طبقات فضفاضة وحلي كبيرة — تطريز هندسي على الأطراف',
        'pieces': {'border': {'ar': 'شريط الطرف', 'how': 'band', 'size': (600, 80)}}},
    # ---------------- القفطان ----------------
    'caftan': {
        'family': 'caftan',
        'ar': 'القفطان الجزائري', 'region': 'كل المناطق',
        'words': ['قفطان', 'القفطان', 'قفطان القاضي', 'قفطان الداي', 'قفطان البهجة', 'caftan', 'kaftan', 'qaftan'],
        'fabric': 'velvet', 'color': 'gold', 'metallic': True,
        'note': 'قطيفة أو بروكار، فتلة / مجبود / برشمان',
        'pieces': {
            'front': {'ar': 'الواجهة والرقبة', 'how': 'library', 'part': 'neck'},
            'sleeve': {'ar': 'الكم', 'how': 'library', 'part': 'sleeve'},
            'border': {'ar': 'حافة الأمام (تُطرَّز مرتين: يمين ويسار الفتحة)', 'how': 'library', 'part': 'strip'},
        }},
    'qachabiya': {
        'family': 'caftan',
        'ar': 'القشابية الجزائرية', 'region': 'الأوراس',
        'words': ['قشابية', 'القشابية', 'ڨشابية', 'qachabiya', 'kachabia', 'gachabiya', 'djellaba'],
        'fabric': 'heavy', 'color': 'gold', 'bg': '#4A3728',
        'note': 'صوف ووبر الجمل — سفية وعقاد وتطريز متين حول الفتحة والرقبة',
        'pieces': {
            'front': {'ar': 'فتحة الصدر والسفية', 'how': 'band', 'style': 'chaoui', 'size': (380, 75)},
            'border': {'ar': 'حاشية الكم والطرف', 'how': 'band', 'style': 'chaoui', 'size': (300, 50)},
        }},
    'burnous': {
        'family': 'caftan',
        'ar': 'البرنوس الجزائري', 'region': 'كل المناطق',
        'words': ['برنوس', 'البرنوس', 'برنس', 'burnous', 'bornous', 'barnous'],
        'fabric': 'heavy', 'color': 'gold', 'bg': '#3B2F2F',
        'note': 'صوف خالص أبيض أو وبري — حاشية وسفية تقليدية متينة على الواجهة والقبعة',
        'pieces': {
            'front': {'ar': 'واجهة البرنوس والسفية', 'how': 'band', 'style': 'kabyle', 'size': (450, 65)},
            'shoulder': {'ar': 'حاشية الكتف والقبعة', 'how': 'band', 'style': 'kabyle', 'size': (340, 50)},
        }},
}

PIECE_WORDS = {
    'chest': ['صدر', 'الصدر', 'صدرية', 'الصدرية', 'sder', 'sdar', 'poitrine', 'plastron', 'chest', 'pecho', 'brust', 'göğüs', 'gogus'],
    'neck': ['رقبة', 'الرقبة', 'rakba', 'ra9ba', 'col', 'neck', 'cuello', 'yaka', 'kragen', 'collo'],
    'sleeve': ['كم', 'الكم', 'كمام', 'لكمام', 'kmam', 'kom', 'manche', 'manches', 'sleeve', 'manga', 'mangas', 'kol', 'ärmel', 'armel', 'manica'],
    'back': ['ظهر', 'الظهر', 'ضهر', 'dhar', 'dos', 'back', 'espalda', 'sırt', 'sirt', 'rücken', 'schiena'],
    'hem': ['حاشية', 'الحاشية', 'ذيل', 'الذيل', 'ourlet', 'hem', 'saum'],
    'border': ['طرف', 'الطرف', 'tarf', 'شريط', 'حاشية', 'حافة', 'الحافة', 'فتحة', 'الفتحة', 'hafa', 'fente', 'spacco',
               'bordure', 'border', 'bordo', 'borde', 'kenar', 'bordüre'],
    'dlala': ['دلالة', 'الدلالة', 'dlala'],
    'ajar': ['عجار', 'العجار', 'adjar', 'ajar'],
    'fouta': ['فوطة', 'الفوطة', 'fouta'],
    'trousers': ['سروال', 'السروال', 'sirwal', 'serwal', 'pantalon', 'pantalón', 'pants', 'trousers', 'hose', 'pantolon'],
    'front': ['واجهة', 'الواجهة', 'wajha', 'devant', 'front', 'vorderteil', 'سفية', 'السفية', 'عقاد', 'sfifa', 'placket'],
    'caftan_front': ['واجهة', 'الواجهة', 'wajha', 'devant', 'front', 'قفطان'],
    'shoulder': ['كتف', 'الكتف', 'خلال', 'قبعة', 'epaule', 'épaule', 'shoulder'],
    'dfara': ['ضفيرة', 'الضفيرة', 'dfara', 'dhfira'],
}
SET_WORDS = ['طقم', 'كامل', 'كاملة', 'kamel', 'كل القطع', 'جميع القطع', 'complet', 'ensemble', 'conjunto', 'komplettes', 'set', 'full']


def understand(text):
    """يعيد (garment_key, piece_key | None, want_set) أو None."""
    t = ' ' + dz.norm(text) + ' '
    best = None
    for k, g in G.items():
        for w in g['words']:
            nw = dz.norm(w)
            if (' ' + nw + ' ') in t or (len(nw) > 4 and nw in t):
                if best is None or len(nw) > best[1]:
                    best = (k, len(nw))
    if best is None:
        return None
    gk = best[0]
    piece = None
    for pk in G[gk]['pieces']:
        for w in PIECE_WORDS.get(pk, []):
            if (' ' + dz.norm(w) + ' ') in t:
                piece = pk
                break
        if piece:
            break
    want_set = any(dz.norm(w) in t for w in SET_WORDS)
    if gk == 'haik' and piece == 'ajar' and 'حايك' not in t and 'hayek' not in t:
        piece = None
    return gk, piece, want_set


def pick_set(lib, gk, seed=None):
    """طقم واحد (منشور) لكل قطع اللباس: الأكثر تغطية لقطع المكتبة المطلوبة، ثم عشوائي بين المتساوية."""
    g = G[gk]
    need = {p['part'] for p in g['pieces'].values() if p.get('how') == 'library' and p.get('part')}
    cover = {}
    for d in lib.designs:
        if d.get('set') and d.get('family') == g.get('family') and d['part'] in need and d['n_motifs'] >= 4:
            cover.setdefault(d['set'], set()).add(d['part'])
    if not cover:
        return None
    best = max(len(v) for v in cover.values())
    ids = sorted(k for k, v in cover.items() if len(v) >= max(2, best - 1))
    return random.Random(seed).choice(ids) if ids else None


def make_piece(lib, gk, pk=None, seed=None, text='', width_cm=None, set_id=None, new=False):
    """يعيد (pattern, summary, name, meta). new=True: تصميم جديد كلياً (generative.py) بدل القالب من ملفاتك."""
    from dst_ai.design import geometric
    from dst_ai.design import karakou as K
    g = G[gk]
    pk = pk or next(iter(g['pieces']))
    p = g['pieces'][pk]
    rng = random.Random(seed)
    sd = seed if seed is not None else rng.randrange(10 ** 6)
    how = p['how']
    if how in ('band', 'panel'):
        W, H = p['size']
        if width_cm:
            H, W = H * width_cm * 10 / W, width_cm * 10
        style = p.get('style', g.get('style', 'kabyle'))
        fn = geometric.band if how == 'band' else geometric.panel
        pat = fn(W, H, style, seed=sd, fabric=g['fabric'])
        meta = {'seed': sd, 'engine': 'geometric', 'style': style, 'W': W, 'H': H}
        summary = 'رموز هندسية (%s)' % style
    else:
        req = K.understand(dz.norm(text) or 'رقبة') or K.understand('رقبة')
        req['part'] = p['part']
        req.pop('jacket', None)                  # أمر الزي يصنع كل القطع، فلا حاجة لملاحظة «باقي القطع»
        req['weights'].update(p.get('weights', {}))
        if 'density' in p:
            req['density'] = p['density']
        if not req.get('color'):
            req['color'] = g.get('color')
        if g.get('technique') and not req.get('technique'):
            req['technique'] = g['technique']
        req['family'] = g.get('family')          # قوالب نفس اللباس أولاً + مقاساته المعتادة (garment_rules.json)
        req['set'] = set_id
        if new or req.get('engine') == 'new':
            req['engine'] = 'new'                # لا قالب ولا زخرفة من ملفاتك
        elif how == 'classic':
            req['engine'] = 'classic'
            req['width'], req['height'] = p['size']
        if width_cm:
            req['width'], req['height'] = width_cm * 10, None
        # بذرة خاصة بكل زي (حتى مع نفس البذرة) حتى لا تتشابه الأزياء التي تشترك في نفس القطعة
        base_seed = seed if seed is not None else random.randrange(10 ** 6)
        seed = (base_seed + sum(map(ord, gk)) * 7919) % 10 ** 6
        pat, meta, summary = K.generate(lib, req, seed)
    if g.get('bg'):
        pat.bg = g['bg']
    head = '%s — %s (%s)\n%s' % (g['ar'], p['ar'], g['region'], g['note'])
    name = '%s_%s_%s' % (gk, pk, meta.get('seed', sd))
    meta.update(garment=gk, piece=pk, fabric=g['fabric'], metallic=g.get('metallic', False))
    return pat, head + '\n' + summary, name, meta


def catalog_text():
    lines = []
    for k, g in G.items():
        lines.append('• %s [%s] — القطع: %s' % (g['ar'], g['region'], '، '.join(p['ar'] for p in g['pieces'].values())))
    return '\n'.join(lines)
