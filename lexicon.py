# -*- coding: utf-8 -*-
"""
قاموس متعدد اللغات واللهجات — يُضاف تلقائياً إلى قواميس designer.py و karakou.py.
الفصحى + الدارجة الجزائرية/المغاربية + مصري/شامي/خليجي شائع + فرنسي + إنجليزي + إسباني + تركي + ألماني + إيطالي.
لإضافة كلمة: ضعها في القائمة المناسبة (أي شكل كتابة، التطبيع يتم تلقائياً).
"""

SHAPES = {
    'circle': ['دويرة', 'دوارة', 'دايرة', 'دايره', 'cercle', 'rond', 'ronde', 'círculo', 'circulo', 'daire', 'kreis', 'cerchio', 'tondo'],
    'oval': ['ovale', 'óvalo', 'ovalo', 'oval', 'oval'],
    'square': ['مربعة', 'carré', 'carre', 'cuadrado', 'kare', 'quadrat', 'quadrato'],
    'rectangle': ['rectangle', 'rectángulo', 'rectangulo', 'dikdörtgen', 'dikdortgen', 'rechteck', 'rettangolo'],
    'triangle': ['مثلوث', 'triángulo', 'triangulo', 'üçgen', 'ucgen', 'dreieck', 'triangolo'],
    'star': ['نجيمة', 'نجمات', 'étoile', 'etoile', 'étoiles', 'etoiles', 'estrella', 'estrellas', 'yıldız', 'yildiz', 'stern', 'sterne', 'stella'],
    'heart': ['قليب', 'قلوبة', 'cœur', 'coeur', 'coeurs', 'corazón', 'corazon', 'kalp', 'herz', 'cuore'],
    'hexagon': ['hexagone', 'hexágono', 'hexagono', 'altıgen', 'altigen', 'sechseck', 'esagono'],
    'pentagon': ['pentagone', 'pentágono', 'beşgen', 'besgen', 'fünfeck', 'pentagono'],
    'octagon': ['octogone', 'octágono', 'sekizgen', 'achteck', 'ottagono'],
    'diamond': ['losange', 'diamant', 'rombo', 'baklava', 'raute'],
    'flower': ['نوارة', 'نوار', 'نوارات', 'وريدة', 'زهرات', 'fleur', 'fleurs', 'flor', 'flores', 'çiçek', 'cicek', 'blume', 'blumen', 'fiore', 'fiori'],
    'crescent': ['هلالة', 'croissant', 'lune', 'media luna', 'hilal', 'halbmond', 'mezzaluna'],
    'cross': ['croix', 'cruz', 'artı', 'kreuz', 'croce'],
    'arrow': ['flèche', 'fleche', 'flecha', 'ok işareti', 'pfeil', 'freccia'],
    'drop': ['goutte', 'gota', 'damla', 'tropfen', 'goccia'],
    'ring': ['anneau', 'anillo', 'halka', 'ring', 'anello'],
}

COLORS = {
    'red': ['حمر', 'حمرا', 'حمراء', 'rouge', 'rojo', 'roja', 'kırmızı', 'kirmizi', 'rot', 'rosso'],
    'blue': ['زرق', 'زرقا', 'bleu', 'bleue', 'azul', 'mavi', 'blau', 'blu'],
    'green': ['خضر', 'خضرا', 'vert', 'verte', 'verde', 'yeşil', 'yesil', 'grün', 'grun'],
    'yellow': ['صفر', 'صفرا', 'jaune', 'amarillo', 'amarilla', 'sarı', 'sari', 'gelb', 'giallo'],
    'black': ['كحل', 'كحلة', 'اكحل', 'كحلا', 'noir', 'noire', 'negro', 'negra', 'siyah', 'schwarz', 'nero'],
    'white': ['بيض', 'بيضا', 'blanc', 'blanche', 'blanco', 'blanca', 'beyaz', 'weiß', 'weiss', 'bianco'],
    'orange': ['ليموني', 'naranja', 'turuncu', 'arancione'],
    'purple': ['مورو', 'violet', 'violette', 'morado', 'mor', 'lila', 'viola'],
    'pink': ['روز', 'rose', 'rosa', 'pembe'],
    'gold': ['ذهبية', 'دهبي', 'doré', 'dore', 'dorée', 'dorado', 'altın', 'altin', 'golden', 'oro'],
    'silver': ['فضية', 'argent', 'argenté', 'argente', 'plata', 'plateado', 'gümüş', 'gumus', 'silber', 'argento'],
    'brown': ['قهوي', 'قهوائي', 'قهواجي', 'marron', 'marrón', 'kahverengi', 'kahve', 'braun', 'marrone'],
    'gray': ['رصاصي', 'gris', 'gri', 'grau', 'grigio'],
    'sky': ['bleu ciel', 'celeste', 'gök mavisi', 'hellblau', 'azzurro'],
    'navy': ['bleu marine', 'marine', 'azul marino', 'lacivert', 'dunkelblau'],
    'turquoise': ['turquoise', 'turquesa', 'turkuaz', 'türkis', 'turchese'],
    'beige': ['beige', 'bej'],
}

FILL = ['معمر', 'معمّر', 'عامر', 'plein', 'pleine', 'rempli', 'remplie', 'lleno', 'relleno', 'dolu', 'gefüllt', 'pieno']
HOLLOW = ['فارغ', 'خاوي', 'خاوية', 'vide', 'vacío', 'vacio', 'boş', 'bos', 'leer', 'vuoto']
OUTLINE = ['كادر', 'contour', 'bordure', 'cadre', 'borde', 'contorno', 'kenar', 'çerçeve', 'rand', 'umriss', 'bordo']
TEXT = ['كتبلي', 'اكتبلي', 'كتب', 'ktb', 'écrire', 'ecrire', 'écris', 'texte', 'mot', 'nom', 'prénom', 'escribe', 'escribir',
        'texto', 'palabra', 'nombre', 'yaz', 'yazı', 'yazi', 'isim', 'schreib', 'schreibe', 'wort', 'scrivi', 'testo', 'nome']
IN_PREP = ['جوا', 'جوة', 'لداخل', 'فالوسط', 'فوسط', 'dans', 'dedans', 'intérieur', 'interieur', 'dentro', 'içinde', 'icinde', 'innen', 'drin']
IN_PRON = ['فيها', 'فيه', 'فوسطها', 'فوسطو', 'جواها', 'contenant', 'avec dedans', 'que contiene', 'contiene']
BESIDE = ['حدا', 'حدى', 'قدام', 'جنب', 'côté', 'cote', 'junto', 'al lado', 'yanında', 'yaninda', 'neben', 'accanto']
ABOVE = ['فوقو', 'الفوق', 'dessus', 'au-dessus', 'encima', 'arriba', 'üstünde', 'ustunde', 'oben', 'über', 'sopra']
BELOW = ['تحتو', 'التحت', 'sous', 'dessous', 'en dessous', 'debajo', 'abajo', 'altında', 'altinda', 'unten', 'unter', 'sotto']
SMALL = ['صغيور', 'صغيرة', 'petit', 'petite', 'pequeño', 'pequeno', 'küçük', 'kucuk', 'klein', 'piccolo']
MEDIUM = ['moyen', 'moyenne', 'mediano', 'orta', 'mittel', 'medio']
LARGE = ['كبيرة', 'كبير بزاف', 'grand', 'grande', 'büyük', 'buyuk', 'groß', 'gross']
UNITS_CM = ['سونتي', 'صونتي', 'سنتيم', 'centimètre', 'centimetre', 'centímetro', 'santim', 'santimetre', 'zentimeter', 'centimetro']
NUMBERS = {
    1: ['un', 'une', 'uno', 'bir', 'eins'], 2: ['زوج', 'جوج', 'deux', 'iki', 'zwei', 'due'],
    3: ['تلاتة', 'ثلاثا', 'trois', 'üç', 'uc', 'drei', 'tre'], 4: ['ربعة', 'quatre', 'cuatro', 'dört', 'dort', 'vier', 'quattro'],
    5: ['خمسة', 'cinq', 'cinco', 'beş', 'fünf', 'cinque'], 6: ['ستة', 'six', 'seis', 'altı', 'sechs', 'sei'],
    7: ['sept', 'siete', 'yedi', 'sieben', 'sette'], 8: ['huit', 'ocho', 'sekiz', 'acht', 'otto'],
}
POINTS = ['branches', 'pointes', 'puntas', 'köşeli', 'kollu', 'zacken', 'punte']

# ---- كاراكو ----
PARTS = {
    'neck': ['الرقبة', 'رقبتها', 'الياقة', 'col', 'encolure', 'cuello', 'yaka', 'kragen', 'collo'],
    'sleeve': ['كمام', 'لكمام', 'الكمام', 'كمامات', 'manche', 'manches', 'manga', 'mangas', 'kol', 'ärmel', 'manica'],
    'dfara': ['ظفيرة', 'الظفيرة', 'تحريجة', 'bordure', 'galon', 'galón', 'şerit', 'bordüre', 'bordo'],
    'back': ['الضهر', 'ضهرة', 'dos', 'espalda', 'sırt', 'sirt', 'rücken', 'schiena'],
    'trousers': ['سروال', 'السروال', 'pantalon', 'pantalón', 'pantolon', 'hose', 'pantaloni'],
    'strip': ['حافة', 'الحافة', 'حاشية الأمام', 'فتحة', 'الفتحة', 'جنب', 'hafa', 'fente', 'bord', 'parmenture', 'placket'],
}
KINDS = {
    'flower': ['نوار', 'نوارات', 'ورودات', 'fleurs', 'flores', 'çiçekler', 'blumen', 'fiori'],
    'leaf': ['ورقات', 'feuilles', 'hojas', 'yapraklar', 'blätter', 'foglie'],
    'dot': ['perles', 'points', 'perlas', 'puntos', 'inci', 'punkte', 'perle'],
    'swirl': ['توريق', 'تخريم', 'arabesque', 'arabesques', 'volutes', 'spirales', 'espirales', 'arabesk', 'ranken', 'volute'],
}
NO = ['بلا', 'بلاش', 'ماشي', 'sans', 'sin', 'ohne', 'senza', 'olmadan', 'yok']
DENSE = {0.30: ['ساهل', 'خفيفة', 'léger', 'leger', 'simple', 'sencillo', 'basit', 'schlicht', 'semplice'],
         0.55: ['معمر', 'معمرة', 'عامر', 'بزاف', 'chargé', 'charge', 'riche', 'dense', 'cargado', 'yoğun', 'yogun', 'dicht', 'ricco']}

# صيغ إضافية (مؤنث / تصريف ألماني)
COLORS_EXTRA = {
    'red': ['roter', 'rote', 'rotes', 'roten', 'rosse', 'rossa', 'rojas', 'rojos', 'rouges'],
    'blue': ['blauer', 'blaue', 'blaues', 'blauen', 'azules', 'bleus', 'bleues'],
    'green': ['grüner', 'grüne', 'grünes', 'grünen', 'gruner', 'grune', 'grunen', 'verdes', 'verts', 'vertes'],
    'yellow': ['gelber', 'gelbe', 'gelbes', 'gelben', 'amarillos', 'amarillas', 'gialla', 'jaunes'],
    'black': ['schwarzer', 'schwarze', 'schwarzes', 'schwarzen', 'negros', 'negras', 'noirs', 'noires', 'nera'],
    'white': ['weißer', 'weiße', 'weißes', 'weißen', 'weisser', 'weisse', 'blancos', 'blancas', 'blancs', 'blanches', 'bianca'],
    'gold': ['dorada', 'dorados', 'doradas', 'dorés', 'dorées', 'goldener', 'goldene', 'goldenen', 'dorata', 'dorato'],
    'silver': ['plateada', 'argentée', 'argentee', 'silberner', 'silberne', 'argentata'],
    'purple': ['morada', 'lilafarben'],
    'pink': ['rosada', 'rosado', 'rosafarben'],
    'brown': ['brauner', 'braune', 'braunen'],
}
# لغات يأتي فيها اللون بعد الاسم (مثل العربية): فرنسي، إسباني، إيطالي
POST_NOUN_COLORS = ['rouge', 'rouges', 'bleu', 'bleue', 'bleus', 'bleues', 'vert', 'verte', 'verts', 'vertes', 'jaune', 'jaunes',
                    'noir', 'noire', 'noirs', 'noires', 'blanc', 'blanche', 'blancs', 'blanches', 'violet', 'violette', 'rose',
                    'doré', 'dore', 'dorée', 'dorés', 'dorées', 'argenté', 'argente', 'argentée', 'marron', 'gris', 'beige', 'turquoise',
                    'rojo', 'roja', 'rojos', 'rojas', 'azul', 'azules', 'verde', 'verdes', 'amarillo', 'amarilla', 'negro', 'negra',
                    'blanco', 'blanca', 'morado', 'morada', 'rosa', 'rosado', 'rosada', 'dorado', 'dorada', 'plateado', 'plateada',
                    'marrón', 'naranja', 'celeste', 'turquesa', 'rosso', 'rossa', 'blu', 'giallo', 'gialla', 'nero', 'nera',
                    'bianco', 'bianca', 'viola', 'oro', 'dorata', 'dorato', 'argento', 'argentata', 'grigio', 'azzurro', 'marrone']
