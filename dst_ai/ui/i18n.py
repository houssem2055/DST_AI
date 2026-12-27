# -*- coding: utf-8 -*-
"""
لغات الواجهة: العربية (الأصل) · Français · English.

الطريقة: كل نص عربي في الواجهة يُترجم لحظة إنشاء العنصر أو تغيير نصه (Label, Button, Pill, Checkbutton,
عناوين الجداول، القوائم، الحوارات، شريط الحالة). الرسائل التي فيها أرقام تُترجم بقوالبها (%d, %s…)،
والجمل المركّبة بأجزائها المعروفة. بالفرنسية والإنجليزية تنقلب الواجهة من اليمين لليسار إلى اليسار لليمين.

    import i18n; i18n.install('fr')     # قبل بناء النوافذ
"""
import re

LANGS = {'ar': 'العربية', 'fr': 'Français', 'en': 'English'}
LANG = 'ar'

# النص العربي: (Français, English)
T = {
    # ---------------------------------------------------------------- عام / الشريط الجانبي
    'مصمم التطريز الذكي': ('Broderie IA', 'Embroidery AI'),
    'مصمم التطريز الذكي — DST_AI': ('Brodeur intelligent — DST_AI', 'Smart Embroidery Designer — DST_AI'),
    'DST_AI · يعمل دون إنترنت': ('DST_AI · fonctionne hors ligne', 'DST_AI · works offline'),
    'صمّم بالكلام': ('Créer par la parole', 'Design by text'),
    'الأزياء الجزائرية': ('Tenues algériennes', 'Algerian garments'),
    'من صورة إلى تطريز': ('Depuis une image', 'From an image'),
    'تصميم يدوي': ('Dessin manuel', 'Manual design'),
    'مكتبتي': ('Ma bibliothèque', 'My library'),
    'أشكال وكتابة': ('Formes et texte', 'Shapes & lettering'),
    'الإعدادات': ('Paramètres', 'Settings'),
    'اللغة': ('Langue', 'Language'),
    'لغة الواجهة': ('Langue de l’interface', 'Interface language'),
    'أبليك': ('Appliqué', 'Appliqué'),
    'لؤلؤ / ترتر': ('Perles / paillettes', 'Pearls / sequins'),
    'رسم حر': ('Dessin libre', 'Freehand'),
    'ترتر': ('Paillettes', 'Sequins'),
    'متعرج': ('Zigzag', 'Zigzag'),
    'التثبيت': ('Fixation', 'Tack-down'),
    'القطر (مم)': ('Diamètre (mm)', 'Diameter (mm)'),
    'المسافة بينها (مم)': ('Espacement (mm)', 'Spacing (mm)'),
    'عرض ساتان الحافة (مم)': ('Largeur du satin de bord (mm)', 'Edge satin width (mm)'),
    'تدرّج: كثافة النهاية (0 = بدون)': ('Dégradé : densité finale (0 = aucun)', 'Gradient: end spacing (0 = none)'),
    'لون ثانٍ للمزج…': ('Seconde couleur de fondu…', 'Second blend colour…'),
    'لون قماش الأبليك…': ("Couleur du tissu d'appliqué…", 'Appliqué fabric colour…'),
    'الماكينة تتوقف مرتين: ضع القماش ثم قصّه حول الخط.': ('La machine s’arrête deux fois : posez le tissu, puis découpez-le autour du tracé.', 'The machine stops twice: lay the fabric, then trim it around the line.'),
    'الأبليك يحتاج شكلاً مغلقاً': ("L'appliqué demande une forme fermée", 'Appliqué needs a closed shape'),
    'نصف قطر القوس (0 = مستقيم، سالب = تحت)': ('Rayon de l’arc (0 = droit, négatif = en bas)', 'Arc radius (0 = straight, negative = below)'),
    'اسحب بالفأرة لترسم خطاً حراً (جري ناعم) — حوّله بعدها إلى ساتان أو لؤلؤ من الخصائص': ('Glissez pour dessiner un trait libre (point droit lissé) — convertissez-le ensuite en satin ou perles dans les propriétés', 'Drag to draw a freehand line (smooth run) — then convert it to satin or pearls from the properties'),
    'ملف مستورد': ('Fichier importé', 'Imported file'),
    'يدوي': ('manuel', 'manual'),
    'غرزة البطانية (E)': ('Point de feston (E)', 'Blanket stitch (E)'),
    'زخرفة معيّنات': ('Motif losanges', 'Diamond motif run'),
    'موجة': ('Vague', 'Wave'),
    'غرزة الساق': ('Point de tige', 'Stem stitch'),
    'ساتان بارز': ('Satin en relief', 'Satin raised'),
    'غرزة E': ('Point E', 'E stitch'),
    'تاتامي': ('Tatami', 'Tatami'),
    'لولبي': ('Spirale (coil)', 'Coil'),
    'مربعات': ('Carrés', 'Square'),
    'مربعات مزدوجة': ('Carrés doubles', 'Double square'),
    'لولب الجزر': ('Spirale par îlot', 'Island coil'),
    'خيوط مشدودة': ('Fils tendus', 'String'),
    'تقسيم مبرمج': ('Découpe programmée', 'Program split'),
    'تعبئة زخرفية': ('Remplissage motif', 'Motif fill'),
    'غرزة الصليب': ('Point de croix', 'Cross stitch'),
    'كنتور': ('Contour', 'Contour'),
    'حلزوني': ('Spirale', 'Spiral'),
    'إزاحة الحواف': ('Décalage', 'Offset'),
    'تنقيط': ('Pointillé', 'Stipple'),
    'تنقيط بغرزة الرجوع': ('Pointillé point arrière', 'Stipple backstitch'),
    'تنقيط بغرزة الساق': ('Pointillé point de tige', 'Stipple stemstitch'),
    'ساتان فوتوغرافي': ('Satin photo', 'Photo satin'),
    'ترتر يملأ الشكل': ('Remplissage paillettes', 'Sequin fill'),
    'أمواج': ('Vagues', 'Waves'),
    'شعاعي': ('Radial', 'Radial'),
    'دوائر': ('Cercles', 'Circles'),
    'طبقات الرفع': ('Couches de relief', 'Lift layers'),
    'المسافة بين الأسنان (مم)': ('Pas des dents (mm)', 'Tooth spacing (mm)'),
    'طول السن = عرض الصف (مم)': ('Dent = largeur de rang (mm)', 'Prong = row width (mm)'),
    'المسافة بين الصفوف (مم)': ('Espacement des rangs (mm)', 'Row spacing (mm)'),
    'نصف قطر اللفة (مم)': ('Rayon de boucle (mm)', 'Coil radius (mm)'),
    'تقدّم اللفة (مم)': ('Avance de boucle (mm)', 'Coil advance (mm)'),
    'حجم المربع (مم)': ('Taille du carré (mm)', 'Square size (mm)'),
    'المسافة بين اللفات (مم)': ('Espacement des tours (mm)', 'Turn spacing (mm)'),
    'عدد النقاط على الحافة': ('Points sur le bord', 'Points on edge'),
    'القفز بين النقاط': ('Saut entre points', 'Point skip'),
    'حجم النقش (مم)': ('Taille du motif (mm)', 'Pattern size (mm)'),
    'الزخرفة': ('Motif', 'Motif'),
    'حجم الزخرفة (مم)': ('Taille du motif (mm)', 'Motif size (mm)'),
    'حجم الخانة (مم)': ('Taille de case (mm)', 'Cell size (mm)'),
    'عدد التكرار': ('Répétitions', 'Repeats'),
    'المسافة بين الخطوط (مم)': ('Espacement des lignes (mm)', 'Line spacing (mm)'),
    'المسافة بين الحلقات (مم)': ('Espacement des anneaux (mm)', 'Ring spacing (mm)'),
    'حجم الخطوة (مم)': ('Taille du pas (mm)', 'Step size (mm)'),
    'أكثف مسافة (مم)': ('Espacement le plus dense (mm)', 'Densest spacing (mm)'),
    'أخف مسافة (مم)': ('Espacement le plus léger (mm)', 'Lightest spacing (mm)'),
    'قطر الترترة (مم)': ('Diamètre de paillette (mm)', 'Sequin diameter (mm)'),
    'طول الموجة (مم)': ('Longueur d’onde (mm)', 'Wave length (mm)'),
    'ارتفاع الموجة (مم)': ('Amplitude (mm)', 'Wave height (mm)'),
    'المسافة عند الحافة (مم)': ('Espacement au bord (mm)', 'Spacing at edge (mm)'),
    'المسافة بين الدوائر (مم)': ('Espacement des cercles (mm)', 'Circle spacing (mm)'),
    'ساتان بارز (Satin Raised)': ('Satin en relief', 'Satin raised'),
    'عمود زخرفي (Motif Column)': ('Colonne motif', 'Motif column'),
    'عمود ترتر (Sequin Column)': ('Colonne paillettes', 'Sequin column'),
    'الموضع X': ('Position X', 'Position X'),
    'دوران°': ('Rotation°', 'Rotate°'),
    'إمالة°': ('Inclinaison°', 'Skew°'),
    'طبّق': ('Appliquer', 'Apply'),
    'نوع الغرز': ('Type de point', 'Stitch type'),
    'نوع الخط': ('Type de ligne', 'Line type'),
    'نوع العمود': ('Type de colonne', 'Column type'),
    'عرض الزخرفة (مم)': ('Largeur du motif (mm)', 'Motif width (mm)'),
    'الخطوة (مم)': ('Pas (mm)', 'Pitch (mm)'),
    'معيّن': ('Losange', 'Diamond'),
    'نجمة': ('Étoile', 'Star'),
    'دائرة': ('Cercle', 'Circle'),
    'العرض مم': ('Largeur mm', 'Width mm'),
    'الارتفاع مم': ('Hauteur mm', 'Height mm'),
    'العرض %': ('Largeur %', 'Width %'),
    'الارتفاع %': ('Hauteur %', 'Height %'),
    'متعرج (Zigzag)': ('Zigzag', 'Zigzag'),
    'X/Y: الموضع · W/H: العرض/الارتفاع · ↻ دوران · ⫽ إمالة': ('X/Y : position · W/H : largeur/hauteur · ↻ rotation · ⫽ inclinaison', 'X/Y: position · W/H: width/height · ↻ rotate · ⫽ skew'),
    'عمود بسكتين': ('Colonne à deux rails', 'Two-rail column'),
    'درع': ('Écusson', 'Shield'),
    'حدد شكلين أو أكثر': ('Sélectionnez deux formes ou plus', 'Select two or more shapes'),
    'لا يوجد شكل للدمج': ('Aucune forme à fusionner', 'Nothing to weld'),
    'دمج': ('Fusion', 'Weld'),
    'ارسم خط القص': ('Tracez la ligne de coupe', 'Draw the cut line'),
    'اكتب حرفاً واحداً على الأقل': ('Tapez au moins une lettre', 'Type at least one letter'),
    'أضف نصاً في التصميم أولاً (هو الذي يُستبدل بكل اسم)': ("Ajoutez d'abord un texte au dessin (il est remplacé par chaque nom)", 'Add a text to the design first (it is replaced by each name)'),
    'لا أسماء': ('Aucun nom', 'No names'),
    'لا أحجار: حوّل خطاً إلى «لؤلؤ / ترتر» واختر النوع «حجر»': ('Aucune pierre : convertissez une ligne en « Perles / paillettes » et choisissez « Pierre »', 'No stones: convert a line to “Pearls / sequins” and choose “Stone”'),
    'غرز قليلة جداً لإعادة التحويل': ('Trop peu de points à reconvertir', 'Too few stitches to convert'),
    'إطار المونوغرام': ('Cadre du monogramme', 'Monogram frame'),
    'عمود بسكتين (Column B): انقر نقطة على الحافة اليمنى ثم المقابلة لها على اليسرى، وهكذا · Enter للإنهاء': ('Colonne B : cliquez un point sur un bord puis son vis-à-vis sur l’autre, et ainsi de suite · Entrée pour finir', 'Column B: click a point on one edge, then the matching point on the other, and so on · Enter to finish'),
    'سكين: انقر نقطتين لخط القص — يقسم الكائنات المحددة (أو التي يعبرها الخط)': ('Couteau : cliquez deux points de la ligne de coupe — divise les objets sélectionnés (ou ceux traversés)', 'Knife: click two points for the cut line — splits the selected objects (or those it crosses)'),
    'سكين': ('Couteau', 'Knife'),
    'بدون ضبط': ('Sans réglage', 'No preset'),
    'قطن / منسوج': ('Coton / tissé', 'Cotton / woven'),
    'قطيفة / مخمل': ('Velours', 'Velvet'),
    'جينز / ثقيل / جلد': ('Jean / épais / cuir', 'Denim / heavy / leather'),
    'قماش خفيف': ('Tissu léger', 'Light fabric'),
    'مطاطي (تريكو)': ('Maille (tricot)', 'Knit (stretch)'),
    'منشفة / فوطة': ('Éponge', 'Towel'),
    'مونوغرام': ('Monogramme', 'Monogram'),
    'قص التداخل': ('Supprimer les chevauchements', 'Trim overlaps'),
    'أسماء الفريق': ("Noms d'équipe", 'Team names'),
    'الأسماء مفصولة بفاصلة (يُستبدل بها أول نص في التصميم):': ('Noms séparés par des virgules (remplacent le premier texte du dessin) :', 'Names separated by commas (they replace the first text in the design):'),
    'قالب الأحجار': ('Gabarit strass', 'Rhinestone template'),
    'مسار ذكي': ('Trajet intelligent', 'Smart path'),
    'دمج الأشكال': ('Fusionner', 'Weld'),
    'معاينة واقعية': ('Vue réaliste', 'TrueView'),
    'حدد شكلين أو أكثر (Shift + نقر)': ('Sélectionnez deux formes ou plus (Maj + clic)', 'Select two or more shapes (Shift + click)'),
    'قُصّ %d كائن تحت كائنات أخرى (غرز أقل، نفس الشكل الظاهر)': ('%d objet(s) découpé(s) sous d’autres (moins de points, même rendu)', '%d object(s) trimmed under others (fewer stitches, same look)'),
    'حُفظ %d ملف في:\n%s': ('%d fichier(s) enregistré(s) dans :\n%s', '%d file(s) saved in:\n%s'),
    '%d حجرة — القالب بالمقاس الحقيقي في:\n%s': ('%d pierres — gabarit à taille réelle dans :\n%s', '%d stones — full-size template in:\n%s'),
    'اكتب حرفاً أو ثلاثة': ('Tapez une à trois lettres', 'Type one to three letters'),
    'أضف المونوغرام': ('Ajouter le monogramme', 'Add monogram'),
    'مجلد الحفظ': ("Dossier d'enregistrement", 'Save folder'),
    'إعادة التحويل': ('Reconversion', 'Re-convert'),
    'إعادة التحويل لكائن (حفظ الكثافة)': ('Reconvertir en objet (densité conservée)', 'Convert to object (keep density)'),
    'غرز الملفات المستوردة تتمدد عند التكبير؛ حوّلها لكائن تعبئة فتُحسب الغرز من جديد بنفس الكثافة.': ("Les points importés s'étirent à l'agrandissement ; convertissez-les en remplissage pour recalculer les points à la même densité.", 'Imported stitches stretch when enlarged; convert them to a fill so stitches are recalculated at the same density.'),
    '%s غرزة · %d لون · قص %d · حوالي %s دقيقة': ('%s points · %d couleurs · %d coupes · environ %s min', '%s stitches · %d colours · %d trims · about %s min'),
    'حجر (Bling)': ('Pierre (strass)', 'Stone (bling)'),
    'غرزة تثبيت': ('Bâti', 'Basting'),
    'الفصالة والمقاس': ('Patron et taille', 'Pattern & size'),
    'حجم الوحدة (مم)': ('Taille du motif (mm)', 'Motif size (mm)'),
    'أضف الفصالة': ('Ajouter le patron', 'Add pattern'),
    'وزّع المحدد على الفصالة': ('Répartir la sélection sur le patron', 'Lay selection on pattern'),
    'طقم كامل': ('Ensemble complet', 'Full set'),
    'الفصالة خطوط إرشاد لا تُطرّز. المقاس الأكبر = تكرارات أكثر بنفس حجم الوحدة (لا تمطيط).': ("Le patron est un guide non brodé. Plus grande taille = plus de répétitions, motif de même taille (pas d'étirement).", 'The pattern is a guide and is not stitched. Larger size = more repeats at the same motif size (no stretching).'),
    'تقسيم حسب الطارة': ('Découper selon le cadre', 'Split for hoop'),
    'السعر والعرض': ('Devis et aperçu', 'Quote & mockup'),
    'حدد الوحدة الزخرفية أولاً (وردة، شكل...)': ("Sélectionnez d'abord le motif (fleur, forme...)", 'Select the motif first (flower, shape...)'),
    'لا مكان للوحدة بهذا الحجم داخل المنطقة الآمنة': ('Pas de place pour un motif de cette taille dans la zone sûre', 'No room for a motif this size inside the safe zone'),
    'الرقم %d · حُفظ في:\n%s': ('N° %d · enregistré dans :\n%s', 'No. %d · saved in:\n%s'),
    'التصميم يدخل في الطارة: لا حاجة للتقسيم': ('Le dessin tient dans le cadre : pas besoin de découper', 'The design fits the hoop: no split needed'),
    '%d أجزاء مع علامات مطابقة «+» (اللون الأول) في:\n%s': ('%d parties avec repères « + » (première couleur) dans :\n%s', '%d parts with “+” registration marks (first colour) in:\n%s'),
    'سعر 1000 غرزة': ('Prix / 1000 points', 'Price per 1000 stitches'),
    'حفظ صورة العرض': ("Enregistrer l'aperçu", 'Save mockup'),
    'أعجب الزبونة': ('La cliente aime', 'Client liked it'),
    'لم يعجبها': ("Elle n'aime pas", 'Client disliked it'),
    'شكراً — حُفظ تقييم الورشة محلياً': ("Merci — avis de l'atelier enregistré localement", 'Thanks — workshop feedback saved locally'),
    '%s غرزة · %d لون · %d قص · %d×%d مم\nالوقت ≈ %s دقيقة بسرعة %d غرزة/د · الخيط ≈ %s م (+ %s م بكرة)\nالسعر ≈ %s %s  (%s %s لكل 1000 غرزة)': ('%s points · %d couleurs · %d coupes · %d×%d mm\nDurée ≈ %s min à %d pts/min · fil ≈ %s m (+ %s m canette)\nPrix ≈ %s %s  (%s %s pour 1000 points)', '%s stitches · %d colours · %d trims · %d×%d mm\nTime ≈ %s min at %d spm · thread ≈ %s m (+ %s m bobbin)\nPrice ≈ %s %s  (%s %s per 1000 stitches)'),
    '%s — %s غرزة': ('%s — %s points', '%s — %s stitches'),
    'رقبة V (كاراكو)': ('Encolure en V (karakou)', 'V-neck (karakou)'),
    'رقبة مربعة': ('Encolure carrée', 'Square neck'),
    'رقبة دائرية': ('Encolure ronde', 'Round neck'),
    'رقبة U (فرقاني)': ('Encolure en U (fergani)', 'U-neck (fergani)'),
    'ظهر': ('Dos', 'Back'),
    'كم شبه منحرف': ('Manche trapèze', 'Trapezoid sleeve'),
    'كم مروحي قصير (بلوزة)': ('Manche courte évasée (blouza)', 'Short bell sleeve (blouza)'),
    'فتحة القفطان الأمامية': ('Parement avant du caftan', 'Caftan front placket'),
    'صدرية الفرقاني': ('Plastron du fergani', 'Fergani bodice'),
    'صدر قبائلي مربع': ('Plastron kabyle carré', 'Square Kabyle yoke'),
    'صدر قبائلي دائري': ('Plastron kabyle rond', 'Round Kabyle yoke'),
    'ذيل / حاشية': ('Ourlet / bordure', 'Hem / border'),
    'حاشية السروال': ('Bas du saroual', 'Sarouel hem'),
    'شريط مستقيم': ('Bande droite', 'Straight band'),
    'قطيفة عنابية': ('Velours bordeaux', 'Burgundy velvet'),
    'قطيفة كحلية': ('Velours marine', 'Navy velvet'),
    'قطيفة سوداء': ('Velours noir', 'Black velvet'),
    'قطيفة خضراء زمردية': ('Velours émeraude', 'Emerald velvet'),
    'قطيفة بنفسجية': ('Velours violet', 'Purple velvet'),
    'قطيفة حمراء': ('Velours rouge', 'Red velvet'),
    'ساتان أبيض': ('Satin blanc', 'White satin'),
    'ساتان بيج': ('Satin beige', 'Beige satin'),
    'قطن أبيض': ('Coton blanc', 'White cotton'),
    'قماش «%s» غير معتاد لـ%s': ('Tissu « %s » inhabituel pour %s', 'Fabric “%s” is unusual for %s'),
    'تقنية «%s» خاصة بـ%s ولا توضع على %s': ('La technique « %s » est propre à %s et ne va pas sur %s', 'Technique “%s” belongs to %s and does not go on %s'),
    'تقنية «%s» غير معتادة في %s': ('Technique « %s » inhabituelle pour %s', 'Technique “%s” is unusual for %s'),
    '%s: لا مكان للزخارف': ('%s : pas de place pour les motifs', '%s: no room for motifs'),
    'خط القص': ('Ligne de coupe', 'Cut line'),
    'المنطقة الآمنة': ('Zone sûre', 'Safe zone'),
    'منحنى التوزيع': ('Courbe de répartition', 'Layout curve'),
    'المكتبة غير متاحة: %s': ('Bibliothèque indisponible : %s', 'Library unavailable: %s'),
    'لا وردة مناسبة في المكتبة لهذا اللباس — رُسمت رياضياً': ('Aucune fleur adaptée dans la bibliothèque pour ce vêtement — dessinée automatiquement', 'No suitable flower in the library for this garment — drawn automatically'),
    'المظهر': ('Apparence', 'Appearance'), 'فاتح': ('Clair', 'Light'), 'داكن': ('Sombre', 'Dark'),
    'يُطبَّق المظهر بعد إعادة تشغيل البرنامج. أعيد تشغيله الآن؟': (
        'L’apparence s’applique au redémarrage. Redémarrer maintenant ?', 'The appearance applies after a restart. Restart now?'),
    'تُطبَّق اللغة بعد إعادة تشغيل البرنامج. أعيد تشغيله الآن؟': (
        'La langue s’applique au redémarrage. Redémarrer maintenant ?', 'The language applies after a restart. Restart now?'),
    'المكتبة: أفهرس...': ('Bibliothèque : indexation...', 'Library: indexing...'),
    'المكتبة: %d تصميم': ('Bibliothèque : %d motifs', 'Library: %d designs'),
    'المكتبة: خطأ': ('Bibliothèque : erreur', 'Library: error'),
    'عقل الفهم: ...': ('Compréhension : ...', 'Understanding: ...'),
    'عقل الفهم:': ('Compréhension :', 'Understanding:'),
    'النموذج المحلي:': ('Modèle local :', 'Local model:'),
    'عقل الفهم المدرَّب: %s (%s) ✔': ('Modèle de compréhension entraîné : %s (%s) ✔', 'Trained understanding model: %s (%s) ✔'),
    'النموذج المحلي: غير مثبت (الفهم المدمج يعمل بـ 9 لغات ولهجات)': (
        'Modèle local : non installé (la compréhension intégrée gère 9 langues et dialectes)',
        'Local model: not installed (the built-in parser handles 9 languages and dialects)'),
    'عقل الفهم: غير مثبت (الفهم المدمج يعمل بـ 9 لغات ولهجات)': (
        'Compréhension : non installée (l’analyseur intégré gère 9 langues et dialectes)',
        'Understanding: not installed (the built-in parser handles 9 languages and dialects)'),
    'النموذج المحلي: %s ✔': ('Modèle local : %s ✔', 'Local model: %s ✔'),
    'عقل الفهم: %s ✔': ('Compréhension : %s ✔', 'Understanding: %s ✔'),
    'لم أفهم الطلب 🤔 اكتب ما تريد ببساطة، مثلاً: «رقبة 38 سم بورود» أو «قلب أحمر وتحته كلمة "Sara"».\n': (
        'Je n’ai pas compris 🤔 Écrivez simplement ce que vous voulez, par ex. « col 38 cm avec fleurs » ou « cœur rouge avec le mot "Sara" dessous ».\n',
        'I did not understand 🤔 Write simply what you want, e.g. “neck 38 cm with flowers” or “red heart with the word "Sara" below”.\n'),
    'أفهم العربية والدارجة والفرنسية والإنجليزية والإسبانية والتركية والألمانية والإيطالية.': (
        'Je comprends l’arabe, la darija, le français, l’anglais, l’espagnol, le turc, l’allemand et l’italien.',
        'I understand Arabic, Darija, French, English, Spanish, Turkish, German and Italian.'),
    'مولّد الزخارف: %s': ('Générateur de motifs : %s', 'Motif generator: %s'),
    'جاهز': ('prêt', 'ready'),
    'غير مدرَّب بعد': ('pas encore entraîné', 'not trained yet'),
    'غير مثبت — درّبه في Colab ثم ضع الملفات في models/': (
        'non installé — entraînez-le dans Colab puis placez les fichiers dans models/',
        'not installed — train it in Colab then put the files in models/'),
    '⏳ أفهرس مكتبتك: %d / %d  %s': ('⏳ Indexation : %d / %d  %s', '⏳ Indexing your library: %d / %d  %s'),
    '✔ المكتبة جاهزة: %d تصميم، %d زخرفة': ('✔ Bibliothèque prête : %d dessins, %d motifs', '✔ Library ready: %d designs, %d motifs'),
    'تعذرت الفهرسة: %s': ('Indexation impossible : %s', 'Indexing failed: %s'),
    'تحليل: ': ('Analyse : ', 'Analysing: '),

    # ---------------------------------------------------------------- صمّم بالكلام
    'ماذا تريد أن نطرّز؟': ('Que voulez-vous broder ?', 'What shall we embroider?'),
    'أي لغة أو لهجة · Ctrl+Enter للتصميم': ('Toute langue ou dialecte · Ctrl+Entrée pour créer', 'Any language or dialect · Ctrl+Enter to design'),
    'جرّب مثلاً': ('Essayez par exemple', 'Try for example'),
    'صمّم': ('Créer', 'Design'),
    'تصميم آخر': ('Un autre', 'Another one'),
    'أصمّم...': ('Création...', 'Designing...'),
    'اكتب طلبك ثم اضغط «صمّم»': ('Écrivez votre demande puis cliquez « Créer »', 'Write your request then press “Design”'),
    'ستظهر هنا معاينة الغرز على قماشك': ('L’aperçu des points sur votre tissu apparaîtra ici', 'A stitch preview on your fabric will appear here'),
    'سيظهر هنا ما فهمته من طلبك': ('Ce que j’ai compris de votre demande apparaîtra ici', 'What I understood from your request will appear here'),
    'سيظهر هنا فحص الماكينة بعد التصميم': ('Le contrôle machine apparaîtra ici après la création', 'The machine check will appear here after designing'),
    'فهمت طلبك هكذا:': ('J’ai compris votre demande ainsi :', 'I understood your request as:'),
    ' — اضغط للتغيير': (' — cliquez pour modifier', ' — click to change'),
    '⏳ أفهم الطلب وأركّب التصميم...': ('⏳ Je comprends la demande et compose le dessin...', '⏳ Understanding the request and composing the design...'),
    '✔ التصميم جاهز: %s': ('✔ Dessin prêt : %s', '✔ Design ready: %s'),
    'لم يكتمل التصميم': ('Le dessin n’a pas abouti', 'The design did not complete'),
    'حدث خطأ: %s': ('Erreur : %s', 'An error occurred: %s'),
    'صمّم شيئاً أولاً.': ('Créez d’abord un dessin.', 'Design something first.'),
    'لا تصميم بعد': ('Pas encore de dessin', 'No design yet'),
    'كيف صُمّم؟': ('Comment a-t-il été créé ?', 'How was it made?'),
    'عبر: %s%s': ('Via : %s%s', 'Via: %s%s'),
    'الحَكَم': ('Le juge', 'The judge'),
    'الحَكَم: ': ('Juge : ', 'Judge: '),
    'الحَكَم: لا ملاحظات': ('Juge : aucune remarque', 'Judge: no remarks'),
    'الحَكَم يقيّم كل تصميم تلقائياً': ('Le juge évalue chaque dessin automatiquement', 'The judge scores every design automatically'),
    'فحص الماكينة': ('Contrôle machine', 'Machine check'),
    'ناجح — جاهز للماكينة': ('Réussi — prêt pour la machine', 'Passed — ready for the machine'),
    'جاهز للماكينة': ('Prêt pour la machine', 'Ready for the machine'),
    'يحتاج مراجعة': ('À revoir', 'Needs review'),
    'خطأ ماكينة': ('Erreur machine', 'Machine error'),
    'خطأ ماكينة!': ('Erreur machine !', 'Machine error!'),
    'خطأ ماكينة — لا تطرّزه': ('Erreur machine — ne pas broder', 'Machine error — do not stitch'),
    'لا أخطاء ماكينة · كل الغرز ضمن حدود DST': ('Aucune erreur machine · tous les points dans les limites DST', 'No machine errors · all stitches within DST limits'),
    '%d تحذير': ('%d avertissements', '%d warnings'),
    'و %d تحذيرات أخرى': ('et %d autres avertissements', 'and %d more warnings'),
    'في هذا التصميم خطأ ماكينة قد يكسر الإبرة أو الخيط.\nهل تريد الحفظ رغم ذلك؟': (
        'Ce dessin contient une erreur machine qui peut casser l’aiguille ou le fil.\nEnregistrer quand même ?',
        'This design has a machine error that may break the needle or thread.\nSave anyway?'),
    'وقت التطريز': ('Durée de broderie', 'Stitching time'),
    '≈ %d د': ('≈ %d min', '≈ %d min'),
    '%s غرزة · %d لون': ('%s points · %d couleurs', '%s stitches · %d colours'),
    '%d لون · %s غرزة · ≈ %d دقيقة · %s': ('%d couleurs · %s points · ≈ %d min · %s', '%d colours · %s stitches · ≈ %d min · %s'),
    'المحاكاة: %d%%': ('Simulation : %d%%', 'Simulation: %d%%'),
    'محاكاة التطريز': ('Simulation de broderie', 'Stitch simulation'),
    'حفظ ملف DST': ('Enregistrer le DST', 'Save DST file'),
    'صورة PNG': ('Image PNG', 'PNG image'),
    'تم': ('Terminé', 'Done'),
    'تم الحفظ': ('Enregistré', 'Saved'),
    'تم حفظ الملف:\n': ('Fichier enregistré :\n', 'File saved:\n'),
    'تم حفظ الملف:\n%s\n\nوحفظت معه ملف ترتيب ألوان الخيوط.\n\n%s': (
        'Fichier enregistré :\n%s\n\nL’ordre des couleurs de fil est enregistré à côté.\n\n%s',
        'File saved:\n%s\n\nThe thread colour order was saved next to it.\n\n%s'),
    'تم حفظ صورة المعاينة:\n': ('Aperçu enregistré :\n', 'Preview image saved:\n'),
    'ترتيب ألوان الخيوط لهذا التصميم:\n': ('Ordre des couleurs de fil pour ce dessin :\n', 'Thread colour order for this design:\n'),
    'الصيغ الأخرى تحتاج مكتبة pyembroidery.': ('Les autres formats nécessitent pyembroidery.', 'Other formats need the pyembroidery package.'),
    'تنبيه': ('Attention', 'Notice'),
    'خطأ': ('Erreur', 'Error'),
    'انتظر': ('Patientez', 'Please wait'),
    'المكتبة ما زالت تُفهرس، انتظر قليلاً...': ('La bibliothèque est en cours d’indexation, patientez...', 'The library is still indexing, please wait...'),
    'المكتبة ما زالت تُفهرس، انتظر قليلاً': ('La bibliothèque est en cours d’indexation, patientez', 'The library is still indexing, please wait'),
    'القماش': ('Tissu', 'Fabric'),
    'القماش: ': ('Tissu : ', 'Fabric: '),
    'تلقائي': ('Automatique', 'Automatic'),
    'تلقائي (من الطلب)': ('Automatique (selon la demande)', 'Automatic (from the request)'),
    'المقاس': ('Taille', 'Size'),
    'مقاس %d': ('Taille %d', 'Size %d'),
    '%g سم': ('%g cm', '%g cm'),
    '%.0f × %.0f سم': ('%.0f × %.0f cm', '%.0f × %.0f cm'),
    '%.1f × %.1f سم': ('%.1f × %.1f cm', '%.1f × %.1f cm'),
    'كثافة الأشكال': ('Densité des motifs', 'Motif density'),
    'خفيفة': ('Légère', 'Light'),
    'عادية': ('Normale', 'Normal'),
    'كثيفة': ('Dense', 'Dense'),
    ' كثيرة': (' nombreux', ' many'),
    'بلا ': ('sans ', 'no '),
    'الورود ': ('Fleurs ', 'Flowers '),
    'ورود': ('Fleurs', 'Flowers'),
    'أوراق': ('Feuilles', 'Leaves'),
    'لؤلؤ': ('Perles', 'Pearls'),
    'لفّات': ('Volutes', 'Swirls'),
    'خيط الإرشاد': ('Fil de repère', 'Guide thread'),
    'إطار وخط وسط (مثل ملفاتك)': ('Cadre et axe central (comme vos fichiers)', 'Frame and centre line (like your files)'),
    'خط الكتابة': ('Police', 'Font'),
    'بسيط': ('Simple', 'Simple'),
    'كثيف': ('Dense', 'Dense'),
    'ديرلي رقبة كاراكو 38 سونتي بالنوار، دهبي على قطيفة': ('Col de karakou 38 cm avec fleurs, or sur velours', 'Karakou neck 38 cm with flowers, gold on velvet'),
    'كمام ساهل بلا جوهر': ('Manche simple sans perles', 'Simple sleeve without pearls'),
    'ضفيرة 90 سم بأوراق كثيرة': ('Dfira 90 cm avec beaucoup de feuilles', 'Braid 90 cm with many leaves'),
    'صدر القندورة القسنطينية': ('Plastron de la gandoura constantinoise', 'Chest of the Constantine gandoura'),
    'ظهر 45 سم أحمر وورود ذهبية': ('Dos 45 cm rouge avec fleurs dorées', 'Back 45 cm red with golden flowers'),
    'قلب أحمر داخل دائرة زرقاء': ('Cœur rouge dans un cercle bleu', 'Red heart inside a blue circle'),
    'نجمة ذهبية 6 رؤوس مقاس 7 سم': ('Étoile dorée à 6 branches de 7 cm', 'Golden 6-point star 7 cm'),
    'ثلاث قلوب وردية بجانب بعض': ('Trois cœurs roses côte à côte', 'Three pink hearts side by side'),
    'قلب أحمر وتحته "Lina"': ('Cœur rouge avec "Lina" en dessous', 'Red heart with "Lina" below'),
    'هلال أخضر ونجمة صفراء 10 سم': ('Croissant vert et étoile jaune 10 cm', 'Green crescent and yellow star 10 cm'),

    # ---------------------------------------------------------------- الأزياء
    'الأزياء التقليدية الجزائرية': ('Tenues traditionnelles algériennes', 'Algerian traditional garments'),
    '13 زيّاً من كل الجهات — اختر زيّاً ثم قطعة، أو ولّد الطقم كاملاً (DST + معاينة لكل قطعة)': (
        '13 tenues de toutes les régions — choisissez une tenue puis une pièce, ou générez l’ensemble (DST + aperçu par pièce)',
        '13 garments from every region — pick a garment then a piece, or generate the full set (DST + preview per piece)'),
    '%s — صمّم قطعة:': ('%s — créer une pièce :', '%s — design a piece:'),
    'الطقم كاملاً': ('L’ensemble complet', 'The full set'),
    'ولّد كل قطع الزي المختار': ('Générer toutes les pièces de la tenue', 'Generate every piece of the garment'),
    'تصميم جديد كلياً (ليس من ملفاتي)': ('Design entièrement nouveau (pas de mes fichiers)', 'Entirely new design (not from my files)'),
    'أولّد القطع...': ('Génération des pièces...', 'Generating pieces...'),
    'اختر مجلداً لحفظ قطع الزي': ('Choisissez un dossier pour les pièces', 'Choose a folder for the pieces'),
    'حُفظت %d قطعة (DST + PNG) في:\n%s': ('%d pièces enregistrées (DST + PNG) dans :\n%s', '%d pieces saved (DST + PNG) in:\n%s'),
    '✔ حُفظت %d قطعة': ('✔ %d pièces enregistrées', '✔ %d pieces saved'),
    '⏳ %s: القطعة %d من %d': ('⏳ %s : pièce %d sur %d', '⏳ %s: piece %d of %d'),
    '%s كاراكو': ('%s karakou', '%s karakou'),
    'الكاراكو العاصمي': ('Karakou algérois', 'Algiers karakou'),
    'القندورة القسنطينية (الفرقاني)': ('Gandoura constantinoise (fergani)', 'Constantine gandoura (fergani)'),
    'القندورة العنابية (الفتلة العنابية)': ('Gandoura annabie (fetla)', 'Annaba gandoura (fetla)'),
    'الشدة التلمسانية': ('Chedda de Tlemcen', 'Tlemcen chedda'),
    'البلوزة الوهرانية': ('Blouza oranaise', 'Oran blouza'),
    'الجبة القبائلية': ('Robe kabyle', 'Kabyle dress'),
    'اللباس التارقي': ('Tenue touarègue', 'Tuareg dress'),
    'الملحفة الشاوية': ('Melhfa chaouie', 'Chaoui melhfa'),
    'البدرون العاصمي': ('Bedroun algérois', 'Algiers bedroun'),
    'الحايك والعجار': ('Haïk et 3djar', 'Haik and veil'),
    'الملحفة الصحراوية': ('Melhfa sahraouie', 'Saharan melhfa'),
    'الملحفة النايلية': ('Melhfa naïlie', 'Naili melhfa'),
    'القفطان الجزائري': ('Caftan algérien', 'Algerian caftan'),
    'الوسط': ('Centre', 'Centre'), 'الشرق': ('Est', 'East'), 'الغرب': ('Ouest', 'West'), 'الجنوب': ('Sud', 'South'),
    'القبائل': ('Kabylie', 'Kabylie'), 'الأوراس': ('Aurès', 'Aurès'), 'الأهقار والطاسيلي': ('Hoggar et Tassili', 'Hoggar and Tassili'),
    'أولاد نايل': ('Ouled Naïl', 'Ouled Nail'),
    'سترة قطيفة بالفتلة أو المجبود': ('Veste en velours brodée fetla ou majboud', 'Velvet jacket in fetla or majboud'),
    'قطيفة + خيوط ذهبية (المجبود/الفتلة)، تطريز كثيف': ('Velours + fils d’or (majboud/fetla), broderie dense', 'Velvet + gold thread (majboud/fetla), dense embroidery'),
    'قطيفة أو بروكار، فتلة / مجبود / برشمان': ('Velours ou brocart, fetla / majboud / berchmane', 'Velvet or brocade, fetla / majboud / berchmane'),
    'خيوط ذهبية مع أحجار — نقاط/لؤلؤ أكثر': ('Fils d’or avec pierres — plus de perles', 'Gold thread with stones — more pearls'),
    'قماش خفيف لامع، زينة عند الصدر والأكمام (خرز وترتر ← نقاط وورود صغيرة)': (
        'Tissu léger brillant, ornements au plastron et aux manches (perles et paillettes → points et petites fleurs)',
        'Light shiny fabric, decoration on chest and sleeves (beads and sequins → dots and small flowers)'),
    'ألوان زاهية ورموز أمازيغية هندسية (أشرطة)': ('Couleurs vives et symboles amazighs géométriques (bandes)', 'Bright colours and geometric Amazigh symbols (bands)'),
    'قماش نيلي وزخارف فضية هندسية دقيقة (صليب أغاديز، تيسغناس)': (
        'Tissu indigo et fins motifs géométriques argentés (croix d’Agadez, tisghnas)',
        'Indigo cloth with fine geometric silver motifs (Agadez cross, tisghnas)'),
    'تطريز هندسي أمازيغي بسيط على الأطراف': ('Broderie géométrique amazighe simple sur les bords', 'Simple geometric Amazigh embroidery on the edges'),
    'صدرية مطرزة متصلة بسروال واسع': ('Gilet brodé assorti à un pantalon ample', 'Embroidered bodice joined to wide trousers'),
    'العجار: قطعة خفيفة مطرزة بخيط أبيض ناعم': ('Le 3djar : voile léger brodé de fil blanc fin', 'The veil: a light piece embroidered with fine white thread'),
    'ألوان جذابة ونقوش بسيطة': ('Couleurs attrayantes et motifs simples', 'Attractive colours and simple patterns'),
    'طبقات فضفاضة وحلي كبيرة — تطريز هندسي على الأطراف': ('Drapés amples et grands bijoux — broderie géométrique sur les bords', 'Loose layers and large jewellery — geometric embroidery on the edges'),
    'قفطان قطيفة مطرز بالفتلة (تراث اليونسكو)': ('Caftan de velours brodé fetla (patrimoine UNESCO)', 'Velvet caftan embroidered in fetla (UNESCO heritage)'),
    'رموز هندسية (%s)': ('Symboles géométriques (%s)', 'Geometric symbols (%s)'),
    '• %s [%s] — القطع: %s': ('• %s [%s] — pièces : %s', '• %s [%s] — pieces: %s'),
    'الرقبة': ('Col', 'Neck'), 'الكم': ('Manche', 'Sleeve'), 'الظهر': ('Dos', 'Back'), 'الضفيرة': ('Dfira (tresse)', 'Braid'),
    'السروال': ('Pantalon', 'Trousers'), 'الصدر': ('Plastron', 'Chest'), 'الحاشية (الذيل)': ('Ourlet (bas)', 'Hem'),
    'الحاشية': ('Ourlet', 'Hem'), 'الذيل': ('Bas', 'Hem'), 'الواجهة': ('Devant', 'Front'), 'الواجهة والرقبة': ('Devant et col', 'Front and neck'),
    'الكتف': ('Épaule', 'Shoulder'), 'الصدرية': ('Gilet', 'Bodice'), 'الفوطة': ('Fouta', 'Fouta'), 'الطرف': ('Bord', 'Edge'),
    'الدلالة (غطاء الرأس)': ('Dlala (coiffe)', 'Headdress'), 'العجار': ('3djar (voile)', 'Veil'),
    'شريط الصدر': ('Bande du plastron', 'Chest band'), 'شريط الكم': ('Bande de manche', 'Sleeve band'),
    'شريط الحاشية': ('Bande d’ourlet', 'Hem band'), 'شريط الطرف': ('Bande de bord', 'Edge band'),
    'لوحة الصدر': ('Panneau du plastron', 'Chest panel'), 'واجهة القفطان': ('Devant du caftan', 'Caftan front'),
    'موضع الخلال (الكتف)': ('Emplacement de la khlala (épaule)', 'Brooch spot (shoulder)'),
    'حافة الأمام (تُطرَّز مرتين: يمين ويسار الفتحة)': ('Bord avant (brodé deux fois : à droite et à gauche de l’ouverture)', 'Front edge (stitched twice: right and left of the opening)'),
    'كل القطع': ('Toutes les pièces', 'All pieces'), 'جميع القطع': ('Toutes les pièces', 'All pieces'), 'كل المناطق': ('Toutes les zones', 'All areas'),

    # ---------------------------------------------------------------- من صورة
    'ثلاث خطوات: اختر صورة ← اضبط المقاس والألوان ← احفظ DST. كل شيء على جهازك.': (
        'Trois étapes : choisissez une image → réglez la taille et les couleurs → enregistrez le DST. Tout reste sur votre ordinateur.',
        'Three steps: pick an image → set size and colours → save the DST. Everything stays on your computer.'),
    'اختر الصورة': ('Choisir l’image', 'Choose the image'),
    'اضغط لاختيار صورة': ('Cliquez pour choisir une image', 'Click to choose an image'),
    'JPG · PNG · WebP · BMP — أي دقة': ('JPG · PNG · WebP · BMP — toute résolution', 'JPG · PNG · WebP · BMP — any resolution'),
    'أفضل نتيجة: رسم أو شعار بألوان مسطحة وخلفية واحدة. الصور الفوتوغرافية لا تعطي تطريزاً جيداً.': (
        'Meilleur résultat : dessin ou logo en aplats sur fond uni. Les photos donnent une broderie médiocre.',
        'Best result: a drawing or logo with flat colours on one background. Photographs embroider poorly.'),
    'المقاس والألوان': ('Taille et couleurs', 'Size and colours'),
    'العرض (سم)': ('Largeur (cm)', 'Width (cm)'),
    'اكتب العرض بالأرقام (سم).': ('Saisissez la largeur en chiffres (cm).', 'Enter the width as a number (cm).'),
    'عدد الألوان': ('Nombre de couleurs', 'Number of colours'),
    'الألوان: تُكتشف تلقائياً': ('Couleurs : détection automatique', 'Colours: detected automatically'),
    'إطار ساتان حول المناطق': ('Contour satin autour des zones', 'Satin outline around areas'),
    'حوّل إلى تطريز': ('Convertir en broderie', 'Convert to embroidery'),
    'أحوّل...': ('Conversion...', 'Converting...'),
    'المعاينة والحفظ': ('Aperçu et enregistrement', 'Preview and save'),
    'لم أستطع فتح الصورة:\n%s': ('Impossible d’ouvrir l’image :\n%s', 'Could not open the image:\n%s'),
    'تعذر التحويل: %s': ('Conversion impossible : %s', 'Conversion failed: %s'),
    'صور': ('Images', 'Images'),

    # ---------------------------------------------------------------- المكتبة والإعدادات
    'مكتبة التصاميم': ('Bibliothèque de dessins', 'Design library'),
    'القطعة': ('Pièce', 'Piece'), 'الكل': ('Tout', 'All'), 'بحث بالاسم': ('Recherche par nom', 'Search by name'),
    'الغرز': ('Points', 'Stitches'), 'المقاس (سم)': ('Taille (cm)', 'Size (cm)'), 'الملف': ('Fichier', 'File'),
    '%d تصميم في %s': ('%d dessins dans %s', '%d designs in %s'),
    'اختر تصميماً من القائمة لمعاينته': ('Choisissez un dessin dans la liste pour l’afficher', 'Pick a design from the list to preview it'),
    'إظهار الملف في المجلد': ('Afficher dans le dossier', 'Show in folder'),
    '%s — %s — زخارف مستخرجة: %d': ('%s — %s — motifs extraits : %d', '%s — %s — motifs extracted: %d'),
    'تعذر فتح الملف: %s': ('Impossible d’ouvrir le fichier : %s', 'Could not open the file: %s'),
    'المجلد: %s\n%d تصميم، %d زخرفة مستخرجة': ('Dossier : %s\n%d dessins, %d motifs extraits', 'Folder: %s\n%d designs, %d motifs extracted'),
    'لم تُفهرس بعد': ('pas encore indexée', 'not indexed yet'),
    'تغيير المجلد': ('Changer de dossier', 'Change folder'),
    'إعادة الفهرسة': ('Réindexer', 'Re-index'),
    'الذكاء المحلي': ('IA locale', 'Local AI'),
    'استعمال نموذج لغة محلي إن وُجد (Ollama / LM Studio)': ('Utiliser un modèle de langue local s’il existe (Ollama / LM Studio)', 'Use a local language model if present (Ollama / LM Studio)'),
    'اسم النموذج (فارغ = تلقائي)': ('Nom du modèle (vide = automatique)', 'Model name (empty = automatic)'),
    'الألوان': ('Couleurs', 'Colours'),
    'رقبة': ('Col', 'Neck'), 'كم': ('Manche', 'Sleeve'), 'ضفيرة': ('Dfira', 'Braid'), 'ظهر': ('Dos', 'Back'),
    'سروال': ('Pantalon', 'Trousers'), 'حافة الأمام': ('Bord avant', 'Front edge'), 'أخرى': ('Autre', 'Other'),

    # ---------------------------------------------------------------- الأشكال (مشتركة)
    'قلب': ('Cœur', 'Heart'), 'نجمة': ('Étoile', 'Star'), 'دائرة': ('Cercle', 'Circle'), 'وردة': ('Fleur', 'Flower'),
    'هلال': ('Croissant', 'Crescent'), 'مربع': ('Carré', 'Square'), 'معيّن': ('Losange', 'Diamond'), 'مثلث': ('Triangle', 'Triangle'),
    'حلقة': ('Anneau', 'Ring'), 'بيضوي': ('Ovale', 'Oval'), 'قطرة': ('Goutte', 'Drop'), 'سداسي': ('Hexagone', 'Hexagon'),
    'ثماني': ('Octogone', 'Octagon'), 'خماسي': ('Pentagone', 'Pentagon'), 'مستطيل': ('Rectangle', 'Rectangle'),
    'صليب': ('Croix', 'Cross'), 'سهم': ('Flèche', 'Arrow'),

    # ---------------------------------------------------------------- التصميم اليدوي
    'أدوات الرسم': ('Outils de dessin', 'Drawing tools'),
    'تحديد': ('Sélection', 'Select'), 'جري': ('Point droit', 'Run'), 'ساتان': ('Satin', 'Satin'), 'تعبئة': ('Remplissage', 'Fill'),
    'النقاط': ('Nœuds', 'Nodes'), 'قياس': ('Mesure', 'Measure'), 'غرز جاهزة': ('Points fixes', 'Stitches'),
    'انقر لاختيار كائن · اسحب للتحريك · المقبض المربع للتكبير والدائري للتدوير · اسحب في الفراغ لتحديد عدة كائنات': (
        'Cliquez pour sélectionner · glissez pour déplacer · poignée carrée = échelle, ronde = rotation · glissez dans le vide pour une sélection multiple',
        'Click to select · drag to move · square handle scales, round handle rotates · drag on empty space to select several'),
    'انقر لإضافة نقاط الخط · Enter أو نقر مزدوج للإنهاء · Backspace حذف آخر نقطة · Esc إلغاء': (
        'Cliquez pour ajouter des points · Entrée ou double-clic pour terminer · Retour arrière supprime le dernier point · Échap annule',
        'Click to add points · Enter or double-click to finish · Backspace removes the last point · Esc cancels'),
    'ارسم خط وسط العمود نقطة نقطة · Enter أو نقر مزدوج للإنهاء (العرض من الخصائص)': (
        'Tracez l’axe de la colonne point par point · Entrée ou double-clic pour terminer (largeur dans les propriétés)',
        'Draw the column’s centre line point by point · Enter or double-click to finish (width in properties)'),
    'ارسم حدود المنطقة نقطة نقطة · Enter أو نقر مزدوج لإغلاقها وتعبئتها': (
        'Tracez le contour de la zone point par point · Entrée ou double-clic pour la fermer et la remplir',
        'Draw the area outline point by point · Enter or double-click to close and fill it'),
    'اسحب نقطة لتحريكها · نقر مزدوج على الخط لإضافة نقطة · زر يمين على النقطة لحذفها': (
        'Glissez un nœud pour le déplacer · double-clic sur le trait pour en ajouter · clic droit pour le supprimer',
        'Drag a node to move it · double-click the line to add one · right-click a node to delete it'),
    'اسحب لقياس المسافة بالمليمتر': ('Glissez pour mesurer en millimètres', 'Drag to measure in millimetres'),
    'اللون': ('Couleur', 'Colour'), 'لون آخر…': ('Autre couleur…', 'Other colour…'),
    'ذهبي': ('Or', 'Gold'), 'فضي': ('Argent', 'Silver'), 'عنابي': ('Bordeaux', 'Burgundy'), 'أحمر': ('Rouge', 'Red'),
    'وردي': ('Rose', 'Pink'), 'أزرق': ('Bleu', 'Blue'), 'أخضر': ('Vert', 'Green'), 'بنفسجي': ('Violet', 'Purple'),
    'أسود': ('Noir', 'Black'), 'أبيض': ('Blanc', 'White'),
    'أشكال جاهزة': ('Formes prêtes', 'Ready shapes'), 'إطار ساتان': ('Contour satin', 'Satin outline'), 'إطار جري': ('Contour point droit', 'Run outline'),
    'العرض (مم)': ('Largeur (mm)', 'Width (mm)'), 'أضف الشكل': ('Ajouter la forme', 'Add shape'),
    'نص': ('Texte', 'Text'), 'ارتفاع الحرف (مم)': ('Hauteur des lettres (mm)', 'Letter height (mm)'), 'أضف النص': ('Ajouter le texte', 'Add text'),
    'اكتب النص أولاً': ('Écrivez d’abord le texte', 'Type the text first'),
    'زخارف': ('Motifs', 'Motifs'), 'ورقة': ('Feuille', 'Leaf'), 'لفّة': ('Volute', 'Swirl'), 'لؤلؤة': ('Perle', 'Pearl'), 'عنقود': ('Bouquet', 'Cluster'),
    'المقاس (مم)': ('Taille (mm)', 'Size (mm)'),
    'زخرفة من مكتبتي': ('Motif de ma bibliothèque', 'Motif from my library'),
    'زخرفة جديدة (المولّد)': ('Nouveau motif (générateur)', 'New motif (generator)'),
    '%s جديدة': ('%s nouveau', 'New %s'),
    'المولّد': ('Générateur', 'Generator'),
    'مولّد الزخارف غير مدرَّب بعد: ضع motifgen.npz في models': ('Le générateur n’est pas encore entraîné : placez motifgen.npz dans models', 'The motif generator is not trained yet: put motifgen.npz in models'),
    'لم يخرج المولّد زخرفة مقبولة هذه المرة، جرّب مرة أخرى': ('Le générateur n’a pas produit de motif acceptable, réessayez', 'The generator produced no acceptable motif this time, try again'),
    'استيراد': ('Importer', 'Import'), 'ملف تطريز (DST/PES/EMB…)': ('Fichier de broderie (DST/PES/EMB…)', 'Embroidery file (DST/PES/EMB…)'),
    'صورة للتتبّع (خلفية)': ('Image à décalquer (fond)', 'Trace image (background)'), 'إزالة الصورة': ('Retirer l’image', 'Remove image'),
    'ملف تطريز': ('Fichier de broderie', 'Embroidery file'), 'ملفات تطريز': ('Fichiers de broderie', 'Embroidery files'),
    'صورة للتتبّع': ('Image à décalquer', 'Trace image'), 'صورة': ('Image', 'Image'),
    'عرض الصورة': ('Largeur de l’image', 'Image width'), 'عرض الصورة على القماش (مم):': ('Largeur de l’image sur le tissu (mm) :', 'Image width on the fabric (mm):'),
    'حفظ': ('Enregistrer', 'Save'), 'فحص': ('Contrôle', 'Check'), 'محاكاة': ('Simulation', 'Simulate'),
    'فتح مشروع': ('Ouvrir un projet', 'Open project'), 'جديد': ('Nouveau', 'New'), 'فتح': ('Ouvrir', 'Open'),
    'غرز': ('Points', 'Stitches'), 'شبكة': ('Grille', 'Grid'), 'التقاط': ('Magnétisme', 'Snap'), 'دمج الألوان': ('Regrouper les couleurs', 'Merge colours'),
    'الطارة (مم)': ('Cadre (mm)', 'Hoop (mm)'), '1200 × 600 (كبيرة)': ('1200 × 600 (grand)', '1200 × 600 (large)'),
    'تراجع': ('Annuler', 'Undo'), 'إعادة': ('Rétablir', 'Redo'), 'تكرار': ('Dupliquer', 'Duplicate'), 'حذف': ('Supprimer', 'Delete'),
    'مرآة': ('Miroir', 'Mirror'), 'قلب أفقي': ('Retourner H', 'Flip H'), 'قلب عمودي': ('Retourner V', 'Flip V'),
    'تكرار خطي': ('Répétition linéaire', 'Linear repeat'), 'تكرار دائري': ('Répétition circulaire', 'Circular repeat'),
    'توسيط': ('Centrer', 'Centre'), 'محاذاة': ('Aligner', 'Align'), 'تقديم': ('Avancer', 'Forward'), 'تأخير': ('Reculer', 'Backward'),
    'ملاءمة العرض': ('Ajuster la vue', 'Fit view'),
    'الخصائص': ('Propriétés', 'Properties'), 'ترتيب التطريز (الأول يُطرَّز أولاً)': ('Ordre de broderie (le premier est brodé d’abord)', 'Stitch order (first is stitched first)'),
    'النوع': ('Type', 'Type'), 'الاسم': ('Nom', 'Name'), 'النوع: %s': ('Type : %s', 'Type: %s'),
    'لا شيء محدد.\nارسم أو أضف كائناً ثم انقر عليه لتعديل خصائصه.': ('Rien de sélectionné.\nDessinez ou ajoutez un objet puis cliquez dessus pour le modifier.', 'Nothing selected.\nDraw or add an object, then click it to edit its properties.'),
    '%d كائنات محددة — الأوامر والألوان تُطبَّق عليها كلها': ('%d objets sélectionnés — commandes et couleurs s’appliquent à tous', '%d objects selected — commands and colours apply to all of them'),
    'العرض': ('Largeur', 'Width'), 'الارتفاع': ('Hauteur', 'Height'), 'حفظ النسبة': ('Garder les proportions', 'Keep ratio'), 'طبّق المقاس': ('Appliquer', 'Apply size'),
    'طول الغرزة (مم)': ('Longueur de point (mm)', 'Stitch length (mm)'), 'غرزة ثلاثية (bean)': ('Point triple (bean)', 'Triple stitch (bean)'),
    'منحنى ناعم': ('Courbe lissée', 'Smooth curve'), 'عرض النهاية (متدرّج)': ('Largeur finale (dégradé)', 'End width (tapered)'),
    'المسافة بين الغرز (مم)': ('Espacement des points (mm)', 'Stitch spacing (mm)'), 'بطانة': ('Sous-couche', 'Underlay'),
    'زاوية الغرز°': ('Angle des points°', 'Stitch angle°'), 'الكثافة: المسافة (مم)': ('Densité : espacement (mm)', 'Density: spacing (mm)'),
    'تعويض الشد (مم)': ('Compensation de tirage (mm)', 'Pull compensation (mm)'), 'إطار': ('Contour', 'Outline'),
    'عرض الإطار (مم)': ('Largeur du contour (mm)', 'Outline width (mm)'), 'لون الإطار…': ('Couleur du contour…', 'Outline colour…'),
    'بدون': ('Aucun', 'None'), '← غرز': ('→ points', '→ stitches'), '← تعبئة': ('→ remplissage', '→ fill'), '← ساتان': ('→ satin', '→ satin'), '← جري': ('→ point droit', '→ run'),
    'اختر كائناً أولاً (أداة التحديد)': ('Sélectionnez d’abord un objet (outil Sélection)', 'Select an object first (Select tool)'),
    'عدد النسخ الكلي:': ('Nombre total de copies :', 'Total number of copies:'),
    'المسافة بين النسخ (مم)، موجبة يميناً:': ('Distance entre copies (mm), positive vers la droite :', 'Distance between copies (mm), positive to the right:'),
    'تكرار عمودي؟ (لا = أفقي)': ('Répétition verticale ? (Non = horizontale)', 'Vertical repeat? (No = horizontal)'),
    'عدد النسخ حول مركز الطارة:': ('Nombre de copies autour du centre du cadre :', 'Number of copies around the hoop centre:'),
    'يسار': ('Gauche', 'Left'), 'يمين': ('Droite', 'Right'), 'أعلى': ('Haut', 'Top'), 'أسفل': ('Bas', 'Bottom'),
    'وسط أفقي': ('Centre horizontal', 'Horizontal centre'), 'وسط عمودي': ('Centre vertical', 'Vertical centre'),
    'مسح اللوحة؟ (يمكن التراجع)': ('Effacer le plan de travail ? (annulable)', 'Clear the canvas? (can be undone)'),
    'اللوحة فارغة': ('Le plan de travail est vide', 'The canvas is empty'),
    'لوحة فارغة — اختر أداة من اليمين وابدأ الرسم': ('Plan de travail vide — choisissez un outil et commencez à dessiner', 'Empty canvas — pick a tool and start drawing'),
    '%s غرزة · %d لون · %.0f × %.0f مم · قص %d · حوالي %s دقيقة على 700 غرزة/د': (
        '%s points · %d couleurs · %.0f × %.0f mm · %d coupes · environ %s min à 700 pts/min',
        '%s stitches · %d colours · %.0f × %.0f mm · %d trims · about %s min at 700 spm'),
    '   ⚠ أكبر من الطارة': ('   ⚠ plus grand que le cadre', '   ⚠ larger than the hoop'),
    'المحدد: %d · %.1f × %.1f مم   |   ': ('Sélection : %d · %.1f × %.1f mm   |   ', 'Selected: %d · %.1f × %.1f mm   |   '),
    'X %.1f   Y %.1f مم': ('X %.1f   Y %.1f mm', 'X %.1f   Y %.1f mm'),
    '%.1f مم': ('%.1f mm', '%.1f mm'), '%s / %s غرزة': ('%s / %s points', '%s / %s stitches'),
    'تشغيل / إيقاف': ('Lecture / pause', 'Play / pause'),
    '✔ لا أخطاء ماكينة': ('✔ Aucune erreur machine', '✔ No machine errors'),
    '✘ أخطاء:\n• ': ('✘ Erreurs :\n• ', '✘ Errors:\n• '),
    '\n\nتحذيرات:\n• ': ('\n\nAvertissements :\n• ', '\n\nWarnings:\n• '),
    '\n\nأصلحها تلقائياً عند الحفظ؟': ('\n\nCorriger automatiquement à l’enregistrement ?', '\n\nFix them automatically when saving?'),
    'مشروع قابل للتعديل': ('Projet modifiable', 'Editable project'), 'مشروع DST_AI': ('Projet DST_AI', 'DST_AI project'),
    'Wilcom EMB (عبر Wilcom المثبّت)': ('Wilcom EMB (via Wilcom installé)', 'Wilcom EMB (via installed Wilcom)'),
    '✔ حُفظ المشروع: %s': ('✔ Projet enregistré : %s', '✔ Project saved: %s'),
    '✔ حُفظ: %s (والمشروع بجانبه للتعديل لاحقاً)%s': ('✔ Enregistré : %s (et le projet à côté pour le modifier plus tard)%s', '✔ Saved: %s (with the project next to it for later edits)%s'),
    '  · دقة الملف: %s': ('  · précision du fichier : %s', '  · file precision: %s'),
    'تعذّر الحفظ: %s': ('Enregistrement impossible : %s', 'Could not save: %s'),
    'تعذّر فتح الملف: %s': ('Impossible d’ouvrir le fichier : %s', 'Could not open the file: %s'),
    'خطأ: %s': ('Erreur : %s', 'Error: %s'),

    # ---------------------------------------------------------------- فحص الماكينة والحَكَم (rules.py / quality.py)
    '✔ فحص الماكينة: سليم': ('✔ Contrôle machine : correct', '✔ Machine check: OK'),
    '⛔ فحص الماكينة: توجد أخطاء': ('⛔ Contrôle machine : erreurs', '⛔ Machine check: errors found'),
    ' — %d غرزة، %d قص، %d تغيير لون، ≈ %.0f دقيقة': (' — %d points, %d coupes, %d changements de couleur, ≈ %.0f min', ' — %d stitches, %d trims, %d colour changes, ≈ %.0f min'),
    '%d غرزة أقصر من %.1f مم — قد تكسر الخيط أو الإبرة (Brother تحذفها تلقائياً). استعمل «إصلاح تلقائي».': (
        '%d points plus courts que %.1f mm — peuvent casser le fil ou l’aiguille (Brother les supprime). Utilisez « correction automatique ».',
        '%d stitches shorter than %.1f mm — may break thread or needle (Brother removes them). Use “auto-fix”.'),
    '%d غرزة تتجاوز %.1f مم على محور واحد (حد سجل DST) — يجب تقسيمها.': (
        '%d points dépassent %.1f mm sur un axe (limite DST) — à diviser.', '%d stitches exceed %.1f mm on one axis (DST record limit) — must be split.'),
    '%d غرزة مائلة أطول من %.1f مم (مسموحة في DST حتى 17.1 مم) — خيط طويل قد يعلق.': (
        '%d points diagonaux de plus de %.1f mm (permis en DST jusqu’à 17,1 mm) — fil long qui peut accrocher.',
        '%d diagonal stitches longer than %.1f mm (allowed in DST up to 17.1 mm) — long thread may snag.'),
    '%d غرزة أطول من %.0f مم — معرضة للتعلق؛ Wilcom يوصي بتقسيم الساتان عند ≈7 مم.': (
        '%d points de plus de %.0f mm — risque d’accroche ; Wilcom recommande de diviser le satin vers 7 mm.',
        '%d stitches longer than %.0f mm — may snag; Wilcom recommends splitting satin at ≈7 mm.'),
    '%d قفزة أطول من %.0f مم بدون قص — خيط معلّق فوق القماش (يُقص يدوياً أو قد يعلق بالقدم الضاغطة).': (
        '%d sauts de plus de %.0f mm sans coupe — fil apparent (à couper à la main ou risque d’accroche au pied).',
        '%d jumps longer than %.0f mm without a trim — loose thread on top (trim by hand or it may catch the presser foot).'),
    '%d بداية بعد قص بدون غرز ربط قصيرة — الخيط قد ينسلّ من الإبرة عند البدء.': (
        '%d départs après coupe sans points d’arrêt — le fil peut se désenfiler.', '%d starts after a trim without tie-in stitches — the thread may pull out of the needle.'),
    '%d منطقة (1 مم²) فيها أكثر من %d غرزة — تراكم طبقات قد يكسر الخيط أو يثقب القماش.': (
        '%d zones (1 mm²) avec plus de %d points — surépaisseur qui peut casser le fil ou percer le tissu.',
        '%d areas (1 mm²) with more than %d stitches — build-up may break thread or pierce the fabric.'),
    'نفس لون الخيط يتكرر في %d كتلة منفصلة — دمج الكتل يقلل تغيير الخيوط.': (
        'La même couleur revient dans %d blocs séparés — les regrouper réduit les changements de fil.', 'The same thread colour repeats in %d separate blocks — merging them reduces thread changes.'),
    'التصميم يستعمل %d لوناً مختلفاً وماكينتك فيها %d إبرة — ستحتاج تبديل خيوط يدوياً أثناء التطريز.': (
        'Le dessin utilise %d couleurs et votre machine a %d aiguilles — changements de fil manuels nécessaires.',
        'The design uses %d colours and your machine has %d needles — you will change threads by hand.'),
    'المقاس %.0f×%.0f مم أكبر من الأطر الشائعة — يلزم إطار كبير/ماكينة حدود (border) أو تقسيم التصميم.': (
        'Taille %.0f×%.0f mm plus grande que les cadres courants — grand cadre / machine « border » ou division du dessin.',
        'Size %.0f×%.0f mm is larger than common hoops — needs a large/border frame or splitting the design.'),
    'الإطار المناسب: %d×%d مم أو أكبر (مع هامش 10 مم من كل جهة).': ('Cadre conseillé : %d×%d mm ou plus (marge de 10 mm de chaque côté).', 'Suitable hoop: %d×%d mm or larger (10 mm margin each side).'),
    'القص: كل 3 قفزات متتالية = قص. تأكد أن إعداد الماكينة (DST jump code) على 3.': (
        'Coupe : 3 sauts consécutifs = une coupe. Vérifiez que la machine est réglée sur 3 (DST jump code).',
        'Trims: 3 consecutive jumps = one trim. Make sure the machine’s DST jump code is set to 3.'),
    'القماش: %s — %s': ('Tissu : %s — %s', 'Fabric: %s — %s'),
    'خيط معدني: خفّض السرعة إلى %d–%d غرزة/دقيقة، شد علوي أخف، وتجنّب الكثافة العالية (Madeira).': (
        'Fil métallique : réduisez la vitesse à %d–%d pts/min, tension supérieure plus légère, évitez la forte densité (Madeira).',
        'Metallic thread: lower the speed to %d–%d spm, lighter top tension, avoid high density (Madeira).'),
    'كثير من الغرز أقصر من %.0f مم — غير مناسب للخيط المعدني (Wilcom).': ('Beaucoup de points de moins de %.0f mm — inadapté au fil métallique (Wilcom).', 'Many stitches shorter than %.0f mm — unsuitable for metallic thread (Wilcom).'),
    'نص بارتفاع %.1f مم — أصغر من الحد الأدنى حتى بخيط #60 (≈3 مم).': ('Texte de %.1f mm — sous le minimum même en fil n°60 (≈3 mm).', 'Text %.1f mm high — below the minimum even with #60 thread (≈3 mm).'),
    'نص بارتفاع %.1f مم — صغير لخيط #40 (≥6 مم). استعمل خيط #60 وإبرة 65/9 أو كبّر النص.': (
        'Texte de %.1f mm — trop petit pour du fil n°40 (≥6 mm). Utilisez du n°60 et une aiguille 65/9, ou agrandissez.',
        'Text %.1f mm high — small for #40 thread (≥6 mm). Use #60 thread and a 65/9 needle, or enlarge the text.'),
    'قطيفة / مخمل (كاراكو)': ('Velours (karakou)', 'Velvet (karakou)'),
    'قماش منسوج ثابت (قطن، كتان، جينز)': ('Tissu tissé stable (coton, lin, jean)', 'Stable woven (cotton, linen, denim)'),
    'قماش مطاطي (تريكو، جيرسي، بولو)': ('Tissu extensible (tricot, jersey, polo)', 'Stretch fabric (knit, jersey, polo)'),
    'قماش خفيف (حرير، ساتان، شيفون)': ('Tissu léger (soie, satin, mousseline)', 'Light fabric (silk, satin, chiffon)'),
    'قماش ثقيل (جلد صناعي، كانفاس، صوف)': ('Tissu épais (simili-cuir, toile, laine)', 'Heavy fabric (faux leather, canvas, wool)'),
    'منشفة / قماش بوبر طويل': ('Serviette / tissu à poils longs', 'Towel / long-pile fabric'),
    'ضع طبقة علوية ذائبة في الماء (topping) حتى لا تغوص الغرز في الوبر، وبطانة قوية.': (
        'Utilisez un film soluble à l’eau (topping) pour que les points ne s’enfoncent pas dans le velours, et un entoilage solide.',
        'Use a water-soluble topping so stitches don’t sink into the pile, and a firm backing.'),
    'مثبّت (backing) قابل للقص أو للنزع حسب الوزن.': ('Entoilage à découper ou à déchirer selon le poids.', 'Cut-away or tear-away backing depending on weight.'),
    'مثبّت قابل للقص (cut-away) + إبرة ذات رأس كروي (ballpoint) 75/11.': ('Entoilage à découper + aiguille à pointe bille 75/11.', 'Cut-away backing + ballpoint needle 75/11.'),
    'كثافة أخف وإبرة رفيعة 65/9 لتجنب التجعد.': ('Densité plus légère et aiguille fine 65/9 pour éviter les fronces.', 'Lighter density and a fine 65/9 needle to avoid puckering.'),
    'إبرة 80/12 أو أكبر، وسرعة أقل.': ('Aiguille 80/12 ou plus, vitesse réduite.', 'Needle 80/12 or larger, lower speed.'),
    'طبقة علوية (topping) ضرورية.': ('Film de surface (topping) indispensable.', 'A topping layer is required.'),
    '✅ الحَكَم: تصميم صحيح — %d/100': ('✅ Juge : dessin correct — %d/100', '✅ Judge: good design — %d/100'),
    '❌ الحَكَم: تصميم ضعيف/خطأ — %d/100': ('❌ Juge : dessin faible/erroné — %d/100', '❌ Judge: weak/wrong design — %d/100'),
    'التصميم فارغ': ('Le dessin est vide', 'The design is empty'),
    'التصميم فارغ جداً (تغطية %.0f%%).': ('Le dessin est trop vide (couverture %.0f%%).', 'The design is too empty (%.0f%% coverage).'),
    'التصميم غير متوازن (جهة أثقل كثيراً من الأخرى).': ('Dessin déséquilibré (un côté beaucoup plus chargé).', 'The design is unbalanced (one side much heavier).'),
    'التناظر ضعيف (%.0f%%) — الجهتان غير متطابقتين.': ('Symétrie faible (%.0f%%) — les deux côtés diffèrent.', 'Weak symmetry (%.0f%%) — the two sides differ.'),
    '%d قطعة مكسورة صغيرة معزولة — تبدو كبقايا زخارف مقطوعة (الملفات الأصلية فيها 0–2).': (
        '%d petits fragments isolés — on dirait des restes de motifs coupés (vos fichiers en ont 0–2).',
        '%d small isolated broken pieces — they look like leftovers of cut motifs (your files have 0–2).'),
    'قص كثير (%.1f لكل 1000 غرزة؛ ملفاتك الأصلية ≈ 0) — وقت أطول وأطراف خيط أكثر.': (
        'Beaucoup de coupes (%.1f pour 1000 points ; vos fichiers ≈ 0) — plus long et plus de bouts de fil.',
        'Many trims (%.1f per 1000 stitches; your files ≈ 0) — longer run and more thread ends.'),
    # أنواع الزخارف والتقنيات (library.py)
    'نقطة': ('Point', 'Dot'), 'زخرفة كبيرة': ('Grand motif', 'Large motif'), 'فتلة': ('Fetla', 'Fetla'), 'مجبود': ('Majboud', 'Majboud'),
    'طرز': ('Terz', 'Terz'), 'قندورة': ('Gandoura', 'Gandoura'), 'كاراكو': ('Karakou', 'Karakou'), 'قفطان': ('Caftan', 'Caftan'),
    'قبائلي': ('Kabyle', 'Kabyle'), 'شاوي': ('Chaoui', 'Chaoui'), 'شعار': ('Logo', 'Logo'), 'روب ملوّن': ('Robe colorée', 'Coloured robe'),
    'هندسي': ('Géométrique', 'Geometric'), 'هندسي ملوّن': ('Géométrique coloré', 'Coloured geometric'),
    'طرز ملوّن مختلط': ('Terz coloré mixte', 'Mixed coloured terz'), 'كاراكو / فرقاني': ('Karakou / fergani', 'Karakou / fergani'),
    # v2.0 الأزياء الجديدة والمعاينة التفاعلية والكوتور والمكتبة
    '%d زيّاً من كل الجهات — اختر زيّاً ثم قطعة، أو ولّد الطقم كاملاً (DST + معاينة لكل قطعة)': (
        '%d tenues de toutes les régions — choisissez une tenue puis une pièce, ou générez l’ensemble (DST + aperçu par pièce)',
        '%d garments from every region — pick a garment then a piece, or generate the full set (DST + preview per piece)'),
    'القشابية الجزائرية': ('Qachabiya algérienne', 'Algerian qachabiya'),
    'البرنوس الجزائري': ('Burnous algérien', 'Algerian burnous'),
    'فتحة الصدر والسفية': ('Ouverture poitrine et sfifa', 'Front placket & sfifa'),
    'حاشية الكم والطرف': ('Bordure de manche et ourlet', 'Sleeve & edge border'),
    'واجهة البرنوس والسفية': ('Devant du burnous et sfifa', 'Burnous front & sfifa'),
    'حاشية الكتف والقبعة': ('Bordure épaule et capuche', 'Shoulder & hood border'),
    'صوف ووبر الجمل — سفية وعقاد وتطريز متين حول الفتحة والرقبة': (
        'Laine et poil de dromadaire — sfifa, aakad et broderie robuste sur l’ouverture',
        'Wool & camel-hair fabric — traditional sfifa braid and sturdy placket embroidery'),
    'صوف خالص أبيض أو وبري — حاشية وسفية تقليدية متينة على الواجهة والقبعة': (
        'Pure laine blanche ou brune — sfifa et bordures traditionnelles sur le devant et la capuche',
        'Pure wool cape — traditional sturdy sfifa trim on the front opening and hood'),
    'كوتور جديد': ('Haute couture', 'Couture studio'),
    'كوتور جزائري جديد كلياً (بلا تداخل)': ('Haute couture algérienne inédite (zéro chevauchement)', 'Brand-new Algerian couture (zero seam overlap)'),
    'اختر قطعة الكوتور': ('Choisir une pièce couture', 'Select couture piece'),
    'المقاس النسائي:': ('Taille femme :', 'Women size:'),
    'الكثافة:': ('Densité :', 'Density:'),
    'توليد تصميم كوتور جديد': ('Générer une pièce couture', 'Generate couture piece'),
    'توليد الطقم الكامل + ورقة الورشة': ('Générer l’ensemble + fiche atelier', 'Generate full set + worksheet'),
    'تحسين وتقليل القصّات (Optimize)': ('Optimiser le trajet (coupes)', 'Optimize stitch path (trims)'),
    'تقسيم حسب الطارة (Split Hoop)': ('Découper pour le cadre (Split Hoop)', 'Split for hoop'),
    'تسعيرة + صورة عرض للزبونة': ('Devis + aperçu cliente', 'Quote + client mockup'),
    'التعلّم الذاتي التلقائي للذكاء الاصطناعي': ('Auto-apprentissage de l’IA', 'Autonomous AI self-improvement'),
    'تطوير ذاتي (10,000 دورة)': ('Auto-amélioration (10 000 cycles)', 'Self-improve (10,000 cycles)'),
    '3D واقعي': ('Vue 3D', 'TrueView 3D'),
    'الطارة والقفزات': ('Cadre et sauts', 'Hoop & jumps'),
    'احتواء 1:1': ('Ajuster 1:1', 'Fit 1:1'),
    '↻ تحويل': ('↻ Transformer', '↻ Transform'),
    '✎ تعديل يدوي': ('✎ Éditer manuellement', '✎ Edit in manual'),
    'مرآة أفقية': ('Miroir horizontal', 'Mirror horizontal'),
    'مرآة عمودية': ('Miroir vertical', 'Mirror vertical'),
    'تدوير 90°': ('Rotation 90°', 'Rotate 90°'),
    'تكبير 120% (مع حماية الغرز)': ('Agrandir 120% (densité protégée)', 'Scale 120% (stitch-safe)'),
    'تصغير 80% (مع حماية الغرز)': ('Réduire 80% (densité protégée)', 'Scale 80% (stitch-safe)'),
    'ورقة الورشة · SVG': ('Fiche atelier · SVG', 'Workshop sheet · SVG'),
    'إصلاح شامل': ('Réparation complète', 'Auto-repair all'),
    'جدول الخيوط (Madeira / Isacord)': ('Nuancier fils (Madeira / Isacord)', 'Thread chart (Madeira / Isacord)'),
    'جدول خيوط الماكينة': ('Correspondance des fils machine', 'Machine thread chart'),
    'العائلة': ('Famille', 'Family'),
    'قندورة / فرقاني': ('Gandoura / Fergani', 'Gandoura / Fergani'),
    'شاوي / تراثي': ('Chaoui / Patrimoine', 'Chaoui / Heritage'),
    'بلوزة / فستان': ('Blouza / Robe', 'Blouza / Dress'),
    'بحث عن المشابه بصرياً': ('Recherche visuelle similaire', 'Find visually similar'),
    'فتح في التصميم اليدوي': ('Ouvrir dans l’éditeur manuel', 'Open in manual editor'),
    'تحويل دفعة صيغ...': ('Convertir un dossier…', 'Batch convert formats…'),
    'عزل خلفية الصورة تلقائياً': ('Détourage automatique du fond', 'Auto-remove background'),
    'صمّم كوتور مشابه بالذكاء': ('Créer une couture similaire par IA', 'Design couture from photo (AI)'),
    'تشغيل خادم عقل الفهم (LM Studio)': ('Démarrer le serveur IA locale (LM Studio)', 'Start local AI server (LM Studio)'),
    'خريطة الكثافة': ('Carte de densité', 'Density map'),
    'تخفيف الكثافة': ('Réduire densité', 'Relieve density'),
    '🎨 ألوان': ('🎨 Couleurs', '🎨 Palettes'),
    '3 اقتراحات': ('3 variantes', '3 variations'),
    'ذهبي ملكي': ('Or royal', 'Royal gold'),
    'فتلة فضي': ('Fetla argent', 'Silver fetla'),
    'كاراكو ذهبي وعنابي': ('Karakou or et bordeaux', 'Karakou gold & burgundy'),
    'قبائلي أصيل': ('Kabyle authentique', 'Authentic Kabyle'),
    'تارقي نيلي وفضي': ('Touareg indigo et argent', 'Tuareg indigo & silver'),
}

_RX = []          # (regex, مفتاح عربي) للقوالب التي فيها %d/%s
_RXIN = []        # نفس القوالب بلا مرساة (لرسالة داخل جملة أطول) — فقط ذات النص الثابت الطويل
_PARTS = []       # أجزاء معروفة (طويلة أولاً) للجمل المركّبة
_BACK = {}        # الترجمة ← العربي (لقيم القوائم المنسدلة)


def _compile():
    _RX.clear()
    _RXIN.clear()
    _PARTS.clear()
    spec = re.compile(r'%(?:\.\d+)?[dsfg%]')
    for ar in T:
        if spec.search(ar):
            pat, groups = '', 0
            pos = 0
            for m in spec.finditer(ar):
                pat += re.escape(ar[pos:m.start()])
                pat += '%' if m.group() == '%%' else '(.+?)'
                pos = m.end()
            pat += re.escape(ar[pos:])
            _RX.append((re.compile('^' + pat + '$', re.S), ar))
            if len(spec.sub('', ar).strip()) >= 12:
                _RXIN.append((re.compile(pat.replace('(.+?)', r'([\d.,%×]+|\S+?)')), ar))
        elif len(ar) >= 4:
            _PARTS.append(ar)
    _PARTS.sort(key=len, reverse=True)


def _fill(tpl, args):
    out, k = '', 0
    for piece in re.split(r'(%(?:\.\d+)?[dsfg%])', tpl):
        if re.fullmatch(r'%(?:\.\d+)?[dsfg]', piece or ''):
            out += args[k] if k < len(args) else ''
            k += 1
        elif piece == '%%':
            out += '%'
        else:
            out += piece
    return out


def _pick(ar):
    v = T.get(ar)
    if not v:
        return None
    return v[0] if LANG == 'fr' else v[1]


def tr(s):
    """ترجمة نص للغة الحالية (العربية = كما هو)."""
    if LANG == 'ar' or not isinstance(s, str) or not s:
        return s
    if not re.search('[؀-ۿ]', s):
        return s
    v = _pick(s)
    if v is not None:
        return v
    for rx, ar in _RX:
        m = rx.match(s)
        if m:
            tpl = _pick(ar)
            args = [tr(g) for g in m.groups()]
            out, k = '', 0
            for piece in re.split(r'(%(?:\.\d+)?[dsfg%])', tpl):
                if re.fullmatch(r'%(?:\.\d+)?[dsfg]', piece or ''):
                    out += args[k] if k < len(args) else ''
                    k += 1
                elif piece == '%%':
                    out += '%'
                else:
                    out += piece
            return out
    out = s
    for rx, ar in _RXIN:                  # رسائل بأرقام داخل جملة أطول
        out = rx.sub(lambda m, ar=ar: _fill(_pick(ar), [tr(g) for g in m.groups()]), out)
    for ar in _PARTS:                     # جمل مركّبة: نترجم الأجزاء المعروفة ككلمات كاملة فقط (لا داخل اسم مجلد)
        if ar in out:
            out = re.sub(r'(?<![؀-ۿ_\/])' + re.escape(ar) + r'(?![؀-ۿ_\/.])',
                         lambda m, v=_pick(ar): v, out)
    return out


def back(s):
    """من النص المعروض إلى أصله العربي (لمقارنة قيم القوائم في الكود)."""
    return _BACK.get(s, s)


def rtl():
    return LANG == 'ar'


def install(lang):
    """يطبّق اللغة على tkinter كله: النصوص، الحوارات، واتجاه الواجهة."""
    global LANG
    LANG = lang if lang in LANGS else 'ar'
    if LANG == 'ar':
        return
    _compile()
    for ar, (fr, en) in T.items():
        _BACK[fr if LANG == 'fr' else en] = ar
    import tkinter as tk
    from tkinter import ttk, messagebox, filedialog, simpledialog

    def wrap_cfg(cls):
        init, cfg = cls.__init__, cls.configure

        def __init__(self, *a, **kw):
            _fix(kw)
            init(self, *a, **kw)

        def configure(self, cnf=None, **kw):
            if isinstance(cnf, dict):
                _fix(cnf)
            _fix(kw)
            return cfg(self, cnf, **kw)
        cls.__init__, cls.configure, cls.config = __init__, configure, configure

    def _fix(kw):
        for k in ('text', 'label', 'title'):
            if k in kw and isinstance(kw[k], str):
                kw[k] = tr(kw[k])
        if 'values' in kw and isinstance(kw['values'], (list, tuple)):
            kw['values'] = [tr(v) for v in kw['values']]
        if not rtl():
            for k, (a, b) in (('anchor', ('e', 'w')), ('justify', ('right', 'left'))):
                if kw.get(k) == a:
                    kw[k] = b

    for cls in (tk.Label, tk.Button, tk.Checkbutton, tk.Radiobutton, tk.LabelFrame, tk.Message,
                ttk.Label, ttk.Button, ttk.Checkbutton, ttk.Radiobutton, ttk.LabelFrame, ttk.Combobox):
        wrap_cfg(cls)
    cb_init = ttk.Combobox.__init__

    def combo_init(self, master=None, **kw):
        v = kw.get('textvariable')
        if isinstance(v, tk.StringVar):
            v._i18n = True
            cur = sv_get(v)
            if cur:
                sv_set(v, tr(cur))
        cb_init(self, master, **kw)
    ttk.Combobox.__init__ = combo_init
    ct = tk.Canvas.create_text

    def create_text(self, *a, **kw):
        if 'text' in kw:
            kw['text'] = tr(kw['text'])
        return ct(self, *a, **kw)
    tk.Canvas.create_text = create_text

    # القوائم المنسدلة: القيمة المعروضة مترجمة، والكود يقرأ الأصل العربي
    sv_get, sv_set = tk.StringVar.get, tk.StringVar.set
    # فقط متغيّرات القوائم المنسدلة تُعاد لأصلها؛ ما يكتبه المستخدم في حقل نص يبقى كما هو
    tk.StringVar.get = lambda self: back(sv_get(self)) if getattr(self, '_i18n', False) else sv_get(self)
    tk.StringVar.set = lambda self, v: sv_set(self, tr(v) if isinstance(v, str) else v)
    _tv_init = tk.StringVar.__init__

    def sv_init(self, master=None, value=None, name=None):
        _tv_init(self, master, tr(value) if isinstance(value, str) else value, name)
    tk.StringVar.__init__ = sv_init

    head = ttk.Treeview.heading
    ttk.Treeview.heading = lambda self, col, option=None, **kw: head(self, col, option, **{k: (tr(v) if k == 'text' else v) for k, v in kw.items()})
    ins = ttk.Treeview.insert

    def tv_insert(self, parent, index, iid=None, **kw):
        if 'values' in kw:
            kw['values'] = [tr(v) if isinstance(v, str) else v for v in kw['values']]
        return ins(self, parent, index, iid, **kw)
    ttk.Treeview.insert = tv_insert
    title = tk.Wm.wm_title
    tk.Wm.wm_title = tk.Wm.title = lambda self, s=None: title(self, tr(s) if s else s)
    madd = tk.Menu.add_command
    tk.Menu.add_command = lambda self, cnf=None, **kw: madd(self, cnf or {}, **{k: (tr(v) if k == 'label' else v) for k, v in kw.items()})

    # الحوارات
    for mod, names in ((messagebox, ('showinfo', 'showwarning', 'showerror', 'askyesno', 'askokcancel', 'askyesnocancel')),
                       (simpledialog, ('askinteger', 'askfloat', 'askstring'))):
        for n in names:
            f = getattr(mod, n)
            setattr(mod, n, (lambda f: lambda title=None, message=None, *a, **kw: f(tr(title), tr(message), *a, **kw))(f))
    for n in ('askopenfilename', 'asksaveasfilename', 'askdirectory'):
        f = getattr(filedialog, n)

        def g(*a, _f=f, **kw):
            if 'title' in kw:
                kw['title'] = tr(kw['title'])
            if 'filetypes' in kw:
                kw['filetypes'] = [(tr(a_), b_) for a_, b_ in kw['filetypes']]
            return _f(*a, **kw)
        setattr(filedialog, n, g)

    # اتجاه الواجهة: اليسار لليمين
    pk = tk.Pack.pack_configure
    flip = {'right': 'left', 'left': 'right'}

    def pack_configure(self, cnf={}, **kw):
        if 'side' in kw:
            kw['side'] = flip.get(kw['side'], kw['side'])
        if 'anchor' in kw and kw['anchor'] in ('e', 'w'):
            kw['anchor'] = flip_anchor[kw['anchor']]
        if isinstance(kw.get('padx'), tuple):
            kw['padx'] = kw['padx'][::-1]
        return pk(self, cnf, **kw)
    flip_anchor = {'e': 'w', 'w': 'e'}
    tk.Pack.pack_configure = tk.Pack.pack = tk.Widget.pack = pack_configure
