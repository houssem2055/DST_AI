# -*- coding: utf-8 -*-
"""
مكتبتي: تقرأ كل ملفات DST في مجلد التصاميم، تصنّفها حسب القطعة (رقبة، كم، ضفيرة، ظهر...)
وتقطّع كل تصميم إلى زخارف منفصلة (وردة، ورقة، لفّة، نقطة...) لإعادة استعمالها.
كل شيء محلي، والنتيجة تُحفظ في ملف cache حتى لا تُعاد القراءة كل مرة.
"""
import hashlib
import json
import os
import pickle
import re

import numpy as np
from scipy import ndimage

import pyembroidery as pe

from dst_ai import ROOT as HERE, CACHE as CACHE_DIR, DATA  # noqa: E402
CACHE = os.path.join(HERE, 'cache', 'library.pkl')
SNAP = os.path.join(HERE, 'cache', 'library_snapshot.pkl')   # النتيجة النهائية فقط (تشغيل سريع إن لم يتغيّر شيء)
VERSION = 6   # 6: نقاط float32 (نصف الحجم) + فهرس المسارات؛ 5: إطار الإرشاد كمسار مستقل + تناظر بسماحية + غرزة الحد
COMPAT = {5}  # فهارس قديمة تُحوَّل دون إعادة التحليل (نفس النتائج، فقط النوع float32)

PARTS = [  # (مفتاح، كلمات في اسم الملف، الاسم العربي)
    ('neck', ['rakaba', 'rakba', 'rkaba', 'rakabe', 'col', 'rakapa', 'rqkqbq', 'rakbadhare'], 'رقبة'),
    ('sleeve', ['monche', 'manche', 'moneche', 'mounche', 'monch', 'manvhe', 'mnch', 'mounchem'], 'كم'),
    ('dfara', ['dfara', 'dafara', 'dfra'], 'ضفيرة'),
    ('back', ['dhare', 'dhar', 'dos', 'dhr', 'dehar', 'dahr', 'dosp'], 'ظهر'),
    ('trousers', ['srwale', 'serwal', 'sarwal', 'bas', 'srwal', 'srwle', 'pantalon', 'pontalon', 'pantaon'], 'سروال'),
    ('strip', ['hafa', 'fente', 'fonte', 'jenbe', '3arssa'], 'حافة الأمام'),   # شريط عمودي: فتحة القفطان، الجنب
]
PART_AR = {k: ar for k, _, ar in PARTS}
PART_AR['other'] = 'أخرى'
KIND_AR = {'flower': 'وردة', 'leaf': 'ورقة', 'swirl': 'لفّة', 'dot': 'نقطة', 'cluster': 'زخرفة كبيرة'}

CELL = 0.6   # مم، دقة الشبكة لتقطيع الزخارف
OPEN_IT = 2  # قوة قطع الخيوط الرفيعة


def part_of(name):
    toks = re.split(r'[^a-z]+', name.lower())
    for t in toks:
        for key, words, _ in PARTS:
            if t in words:
                return key
    return 'other'


def style_of(name):
    n = name.lower()
    s = []
    if 'ftla' in n or 'fetla' in n:
        s.append('fetla')
    if 'karak' in n:
        s.append('karakou')
    return s


TECHNIQUES = ('fetla', 'terz', 'geometric', 'mixed')
TECHNIQUE_AR = {'fetla': 'فتلة', 'terz': 'طرز', 'geometric': 'هندسي ملوّن', 'mixed': 'طرز ملوّن مختلط', 'majboud': 'مجبود'}


FAMILY_AR = {'karakou': 'كاراكو / فرقاني', 'gandoura': 'قندورة', 'kabyle': 'قبائلي', 'robe': 'روب ملوّن', 'caftan': 'قفطان',
             'chaoui': 'شاوي', 'logo': 'شعار'}
_RULES = None


def garment_map():
    path = os.path.join(CACHE_DIR, 'garment_labels.json')
    if not os.path.exists(path):
        return {}
    with open(path, encoding='utf-8') as f:
        return {os.path.normcase(os.path.abspath(o['file'])): o for o in json.load(f)}


def garment_rule(family, part):
    """قاعدة القطعة في اللباس (العرض/الارتفاع/الألوان المعتادة) من garment_rules.json، أو None."""
    global _RULES
    if _RULES is None:
        path = os.path.join(DATA, 'garment_rules.json')
        _RULES = json.load(open(path, encoding='utf-8')) if os.path.exists(path) else {}
    fr = _RULES.get(family or '', {})
    return fr.get(part) or (fr.get('panel') if part in ('neck', 'back', 'chest') else None)


def technique_of_label(label):
    if 'فتلة' in label:
        return 'fetla'
    if 'هندسي' in label:
        return 'geometric'
    if 'كاراكو' in label:
        return 'terz'
    return 'mixed'


def technique_map(root):
    """{path أو name: (technique, geo)} من تصنيف_الأساليب/styles.json إن وُجد."""
    f = os.path.join(root, 'تصنيف_الأساليب', 'styles.json')
    if not os.path.exists(f):
        return {}
    try:
        data = json.load(open(f, encoding='utf-8'))
    except Exception:
        return {}
    out = {}
    for d in data.get('designs', []):
        t = d.get('technique') or technique_of_label(d.get('style', ''))
        v = (t, d.get('geo'))
        out[os.path.normcase(os.path.abspath(d['path']))] = v
        out.setdefault(d['name'], v)
    return out


# ----------------------------------------------------------------------------
def read_dst(path):
    """يعيد قائمة من المقاطع: كل مقطع (color_index, array Nx2 بالمم، Y للأعلى)."""
    e = pe.read(path)
    runs, cur, ci = [], [], 0
    for x, y, c in e.stitches:
        c &= pe.COMMAND_MASK
        if c == pe.STITCH:
            p = (x / 10.0, -y / 10.0)
            if cur and (abs(p[0] - cur[-1][0]) > 12 or abs(p[1] - cur[-1][1]) > 12):
                runs.append((ci, cur))
                cur = []
            cur.append(p)
        else:
            if len(cur) > 1:
                runs.append((ci, cur))
            cur = []
            if c == pe.COLOR_CHANGE:
                ci += 1
            if c == pe.END:
                break
    if len(cur) > 1:
        runs.append((ci, cur))
    return [(c, np.array(r, float)) for c, r in runs]


def _raster(runs, x0, y0, W, H):
    m = np.zeros((H, W), bool)
    for _, r in runs:
        a, b = r[:-1], r[1:]
        L = np.hypot(*(b - a).T)
        n = np.maximum(1, (L / (CELL * 0.5)).astype(int))
        tot = n.sum()
        idx = np.repeat(np.arange(len(a)), n)
        t = (np.arange(tot) - np.repeat(np.cumsum(n) - n, n)) / np.repeat(n, n)
        P = a[idx] + (b[idx] - a[idx]) * t[:, None]
        P = np.vstack([P, r[-1:]])
        ix = ((P[:, 0] - x0) / CELL).astype(int).clip(0, W - 1)
        iy = ((P[:, 1] - y0) / CELL).astype(int).clip(0, H - 1)
        m[iy, ix] = True
    return m


def analyze(path, keep_all=False):
    """قراءة تصميم وتقطيعه إلى زخارف."""
    runs = read_dst(path)
    if not runs:
        return None
    allp = np.vstack([r for _, r in runs])
    x0, y0 = allp.min(0) - 2
    x1, y1 = allp.max(0) + 2
    W, H = int((x1 - x0) / CELL) + 2, int((y1 - y0) / CELL) + 2
    dw, dh = x1 - x0, y1 - y0

    # 1) إزالة خطوط الإرشاد (الإطار + خط الوسط) قبل التقطيع
    guides = []
    keep = []
    # إطار/خط وسط مخيط كمسار مستقل: غرز مستقيمة أفقية/عمودية فقط وتمتد على كامل التصميم. في الملفات ذات
    # اللون الواحد (50-rakba1) يلمس الإطار الزخارف فلا تكشفه طريقة الصورة أدناه، فيخرج بلون التصميم.
    plain = []
    for c, r in runs:
        st = np.diff(r, axis=0)
        ln = np.hypot(st[:, 0], st[:, 1])
        mv = ln > 0.3
        if mv.sum() >= 8 and (np.ptp(r[:, 0]) > 0.95 * (dw - 4) or np.ptp(r[:, 1]) > 0.95 * (dh - 4)):
            ax = (np.abs(st[mv, 0]) < 0.15) | (np.abs(st[mv, 1]) < 0.15)
            if ax.mean() > 0.97 and np.median(ln[mv]) > 1.5:
                guides.append((c, r))
                continue
        plain.append((c, r))
    if plain:
        runs = plain
    for ci in sorted({c for c, _ in runs}):
        cr = [r for r in runs if r[0] == ci]
        cm = ndimage.binary_dilation(_raster(cr, x0, y0, W, H), iterations=2)
        cl, _ = ndimage.label(cm, structure=np.ones((3, 3)))
        bad = set()
        for k, sl in enumerate(ndimage.find_objects(cl), 1):
            hh, ww = (sl[0].stop - sl[0].start) * CELL, (sl[1].stop - sl[1].start) * CELL
            fill = float((cl[sl] == k).sum() / max((cl[sl] == k).size, 1))
            if (ww > 0.8 * dw and hh > 0.8 * dh and fill < 0.12) or (min(ww, hh) < 4 and max(ww, hh) > 40):
                bad.add(k)
        for c, r in cr:
            ix = ((r[:, 0] - x0) / CELL).astype(int).clip(0, W - 1)
            iy = ((r[:, 1] - y0) / CELL).astype(int).clip(0, H - 1)
            g = np.isin(cl[iy, ix], list(bad)) if bad else np.zeros(len(r), bool)
            if g.mean() > 0.5:
                guides.append((c, r))
            else:
                keep.append((c, r))
    if keep:
        runs = keep
    mask = _raster(runs, x0, y0, W, H)
    # 2) قطع خيوط الانتقال الرفيعة التي تربط الزخارف ببعض
    dense = ndimage.binary_closing(mask, iterations=1)
    S3 = np.ones((3, 3))
    thick = ndimage.binary_opening(dense, structure=S3, iterations=OPEN_IT)
    core, nlab = ndimage.label(thick, structure=S3)
    nlab0 = nlab
    big_cells = min(90.0, 0.4 * max(dw, dh)) / CELL
    for it in range(OPEN_IT + 1, 6):   # تقوية القطع فقط على القطع الكبيرة جداً
        big = [k for k, sl in enumerate(ndimage.find_objects(core), 1)
               if sl is not None and max(sl[0].stop - sl[0].start, sl[1].stop - sl[1].start) > big_cells]
        if not big:
            break
        bm = np.isin(core, big)
        sub = ndimage.binary_opening(ndimage.binary_dilation(bm, iterations=it) & dense, structure=S3, iterations=it) & bm
        sl_, n_ = ndimage.label(sub, structure=S3)
        core[bm] = 0
        core[sub] = sl_[sub] + nlab
        nlab += n_
    # الأجزاء الرفيعة القريبة (تفاصيل الزخرفة) تُلحق بأقرب زخرفة
    d, (iy_, ix_) = ndimage.distance_transform_edt(core == 0, return_indices=True)
    lab = core[iy_, ix_]
    lab[(d > 6) | ~ndimage.binary_dilation(mask, iterations=1)] = 0

    # تقسيم المقاطع حسب الزخرفة التي تقع فيها كل غرزة
    pieces, rest = {}, []
    for ci, r in runs:
        ix = ((r[:, 0] - x0) / CELL).astype(int).clip(0, W - 1)
        iy = ((r[:, 1] - y0) / CELL).astype(int).clip(0, H - 1)
        L = lab[iy, ix]
        cut = np.where(np.diff(L) != 0)[0] + 1
        # كل قطعة تبدأ من آخر نقطة في السابقة: الغرزة التي تعبر الحد تبقى (وإلا تُفقد غرزة ساتان عند كل حد
        # فتظهر فراغات بيضاء داخل الأعمدة). التسمية من النقطة الثانية (داخل القطعة الجديدة).
        starts = np.concatenate([[0], cut - 1])
        ends = np.concatenate([cut, [len(r)]])
        segs_ = [r[a:b] for a, b in zip(starts, ends)]
        labs_ = [np.concatenate([L[b - 1:b], L[a + 1:b]]) if a else L[a:b] for a, b in zip(starts, ends)]
        for seg, ls in zip(segs_, labs_):
            if len(seg) >= 2 and ls[0] > 0:
                pieces.setdefault(int(ls[0]), []).append((ci, seg))
            elif len(seg) >= 2 and keep_all:
                rest.append((ci, seg))         # خيوط رفيعة/قطع صغيرة: تبقى كما هي في القالب المتعلَّم

    # محور التناظر: نقارن التصميم مع صورته المعكوسة
    axis = (allp[:, 0].min() + allp[:, 0].max()) / 2
    # سماحية 2 خلية (≈1.2 مم) مثل الحَكَم: خطوط الفتلة الرفيعة تخطئ صورتها المعكوسة ببكسل واحد فكانت قوالب
    # متناظرة تماماً (KC92، 50-rakba1) تُقاس 0.4 فتُعامل كغير متناظرة وتختلف جهتاها. أنصاف الرقبة تبقى < 0.5.
    sym = float((mask & ndimage.binary_dilation(mask, iterations=2)[:, ::-1]).sum() / max(mask.sum(), 1))

    objs = ndimage.find_objects(lab)
    motifs, structure, comps = [], [], []
    for k, sl in enumerate(objs, 1):
        if k not in pieces:
            continue
        pcs = pieces[k]
        pts = np.vstack([p for _, p in pcs])
        mx0, my0 = pts.min(0)
        mx1, my1 = pts.max(0)
        w, h = mx1 - mx0, my1 - my0
        n = sum(len(p) for _, p in pcs)
        if n < 25:
            if keep_all:
                rest.extend(pcs)
            continue
        sub = (lab[sl] == k) & mask[sl]
        fill = float(sub.sum() / max(sub.size, 1))
        # خطوط الإرشاد والإطار (اللون الأول عادة)
        if (min(w, h) < 2.5 and max(w, h) > 40) or (w > 0.85 * dw and h > 0.85 * dh and fill < 0.08):
            if keep_all and not (w > 0.85 * dw and h > 0.85 * dh):
                rest.extend(pcs)               # خط رفيع داخل التصميم وليس إطاراً
            else:
                guides.append(pcs)
            continue
        size = max(w, h)
        cx, cy = (mx0 + mx1) / 2, (my0 + my1) / 2
        rec = {'pieces': [(ci, p - (cx, cy)) for ci, p in pcs], 'w': w, 'h': h, 'n': n, 'fill': fill,
               'cx': cx - axis, 'cy': cy, 'mask': sub[::-1].copy()}
        on_axis = mx0 < axis - 0.5 < axis + 0.5 < mx1 and abs(cx - axis) < 0.12 * w + 1
        cov = np.cov((pts - pts.mean(0)).T)
        ev, evec = np.linalg.eigh(cov)
        aspect = float(np.sqrt(ev[1] / max(ev[0], 1e-6)))
        angle = float(np.arctan2(evec[1, 1], evec[0, 1]))
        if size < 10:
            kind = 'dot'
        elif size >= 60:
            kind = 'cluster'
        elif fill < 0.33:
            kind = 'swirl'
        elif aspect < 1.4:
            kind = 'flower'
        else:
            kind = 'leaf'
        if keep_all:   # كل العناصر بمواضعها الحقيقية (للقالب المتعلَّم)
            comps.append({'pieces': [(ci, p.copy()) for ci, p in pcs], 'cx': cx, 'cy': cy, 'w': w, 'h': h, 'n': n,
                          'kind': kind, 'fill': fill, 'aspect': aspect, 'angle': angle, 'center': bool(on_axis),
                          'big': bool(size > 0.55 * max(dw, dh)), 'clean': bool(k <= nlab0)})
        if size > 0.55 * max(dw, dh):
            structure.append(rec)
            continue
        if not on_axis and cx < axis and sym > 0.5:
            continue   # الجهة اليسرى = نسخة معكوسة من اليمنى
        rec.update(kind=kind, center=bool(on_axis), aspect=aspect, clean=bool(k <= nlab0))
        del rec['mask']
        motifs.append(rec)
    return {'w': x1 - x0 - 4, 'h': y1 - y0 - 4, 'n': int(sum(len(r) for _, r in runs)),
            'colors': int(max(c for c, _ in runs) + 1), 'sym': sym,
            'motifs': motifs, 'structure': structure, 'has_guides': bool(guides),
            'components': comps, 'rest': rest, 'axis': axis, 'mask_area': float(mask.sum() * CELL * CELL)}


def _f32(info):
    """نقاط الغرز بدقة float32: ملف DST دقته 0.1 مم، وfloat32 يحفظ 0.001 مم — نصف الذاكرة ونصف الفهرس."""
    if not info or 'error' in info:
        return info
    for key in ('motifs', 'structure', 'components'):
        for m in info.get(key, ()):
            m['pieces'] = [(ci, np.asarray(p, np.float32)) for ci, p in m['pieces']]
    if info.get('rest'):
        info['rest'] = [(ci, np.asarray(p, np.float32)) for ci, p in info['rest']]
    return info


def _analyze_job(path):
    try:
        return path, _f32(analyze(path))
    except Exception as ex:                       # noqa: BLE001
        return path, {'error': str(ex)}


def _can_spawn():
    """العمليات الفرعية على ويندوز تعيد استيراد البرنامج الرئيسي: آمن فقط إن كان محمياً بـ __main__ أو تفاعلياً."""
    import sys
    main = sys.modules.get('__main__')
    path = getattr(main, '__file__', None)
    if not path or not os.path.exists(path):
        return False
    try:
        with open(path, encoding='utf-8', errors='ignore') as fh:
            return "__name__ == '__main__'" in fh.read() or '__name__ == "__main__"' in fh.read()
    except OSError:
        return False


def _file_hash(path):
    with open(path, 'rb') as fh:
        return hashlib.md5(fh.read()).hexdigest()


# ----------------------------------------------------------------------------
class Library:
    def __init__(self, root):
        self.root = root
        self.designs = []      # قوائم وصفية
        self.motifs = []       # كل الزخارف
        self.structures = []   # الهياكل الكبيرة (حدود الرقبة، الشريط...)

    def files(self):
        out = []
        for dp, dns, fs in os.walk(self.root):
            dns[:] = [d for d in dns if d not in ('DST_AI', 'DST-AI', 'cache', 'تصاميم_جديدة')]
            for f in fs:
                if f.lower().endswith('.dst'):
                    out.append(os.path.join(dp, f))
        return sorted(out)

    def build(self, progress=None):
        """الفهرسة: التصاميم غير المتغيّرة تُقرأ من الفهرس مباشرة (بلا قراءة الملف ولا md5)،
        والجديدة تُحلَّل على كل أنوية المعالج، ثم يُحفظ الفهرس مرة واحدة إن تغيّر شيء."""
        files = self.files()
        stats = {}
        for f in files:
            try:
                st = os.stat(f)
                stats[f] = (st.st_size, st.st_mtime_ns)
            except OSError:
                pass
        if self._load_snapshot(stats):
            if progress:
                progress(len(files), len(files), '')
            return self
        old, old_paths, ver = {}, {}, None
        if os.path.exists(CACHE):
            try:
                with open(CACHE, 'rb') as fh:
                    data = pickle.load(fh)
                ver = data.get('v')
                if ver == VERSION or ver in COMPAT:
                    old = data['by_hash']
                    old_paths = data.get('paths', {})
                    if ver != VERSION:
                        for info in old.values():
                            _f32(info)
            except Exception:
                old, old_paths = {}, {}
        n = len(files)
        # 1) البصمة: من الفهرس إن لم يتغيّر المقاس وتاريخ التعديل، وإلا md5
        paths, hashes = {}, []
        for i, f in enumerate(files):
            if progress and i % 50 == 0:
                progress(i, n, os.path.basename(f))
            key = stats.get(f)
            if key is None:
                hashes.append(None)
                continue
            prev = old_paths.get(f)
            if prev and prev[0] == key and prev[1] in old:
                hsh = prev[1]
            else:
                try:
                    hsh = _file_hash(f)
                except OSError:
                    hashes.append(None)
                    continue
            paths[f] = (key, hsh)
            hashes.append(hsh)
        # 2) التحليل المتوازي للملفات الجديدة فقط
        todo, seen = [], set()
        for f, h in zip(files, hashes):
            if h and h not in old and h not in seen:
                seen.add(h)
                todo.append((f, h))
        new = {}
        if todo:
            done = 0
            if len(todo) >= 8 and _can_spawn():
                try:
                    from concurrent.futures import ProcessPoolExecutor
                    workers = max(1, min(len(todo), (os.cpu_count() or 2) - 1))
                    hmap = {f: h for f, h in todo}
                    with ProcessPoolExecutor(workers) as ex:
                        for f, info in ex.map(_analyze_job, [f for f, _ in todo], chunksize=4):
                            new[hmap[f]] = info
                            done += 1
                            if progress:
                                progress(done, len(todo), 'تحليل: ' + os.path.basename(f))
                except Exception:                 # noqa: BLE001 — بلا عمليات فرعية: نكمل على نواة واحدة
                    pass
            for f, h in todo:
                if h not in new:
                    new[h] = _analyze_job(f)[1]
                    done += 1
                    if progress:
                        progress(done, len(todo), 'تحليل: ' + os.path.basename(f))
        # 3) التجميع
        by_hash, seen_sig = {}, set()
        self.designs, self.motifs, self.structures = [], [], []
        for f, hsh in zip(files, hashes):
            if not hsh or hsh in by_hash:
                continue          # نسخة مكررة (موجودة في مجلد آخر)
            info = old.get(hsh) if hsh in old else new.get(hsh)
            by_hash[hsh] = info
            if not info or 'error' in info:
                continue
            name = os.path.splitext(os.path.basename(f))[0]
            part = part_of(name)
            d = {'path': f, 'name': name, 'part': part, 'style': style_of(name), 'w': info['w'], 'h': info['h'],
                 'n': info['n'], 'colors': info['colors'], 'n_motifs': len(info['motifs'])}
            self.designs.append(d)
            for m in info['motifs']:
                sig = (round(m['w']), round(m['h']), m['n'] // 25)
                if sig in seen_sig:
                    continue
                seen_sig.add(sig)
                self.motifs.append(dict(m, part=part, src=name))
            for s in info['structure']:
                self.structures.append(dict(s, part=part, src=name, dw=info['w'], dh=info['h']))
        # نعيد كتابة الفهرس فقط إذا تغيّر شيء، وبشكل ذرّي: ملف مؤقت ثم استبدال —
        # حتى لا تُفسده عمليتان تكتبان في نفس الوقت، ولا نضيّع وقتاً في كل طلب.
        if set(by_hash) != set(old) or ver != VERSION or paths != old_paths:
            os.makedirs(os.path.dirname(CACHE), exist_ok=True)
            tmp = CACHE + '.%d.tmp' % os.getpid()
            with open(tmp, 'wb') as fh:
                pickle.dump({'v': VERSION, 'by_hash': by_hash, 'paths': paths}, fh, protocol=pickle.HIGHEST_PROTOCOL)
            os.replace(tmp, CACHE)
        self._save_snapshot(stats)
        self.attach_techniques()
        self.attach_garments()
        if progress:
            progress(len(files), len(files), '')
        return self

    def _load_snapshot(self, stats):
        if not os.path.exists(SNAP) or not os.path.exists(CACHE):
            return False
        try:
            with open(SNAP, 'rb') as fh:
                d = pickle.load(fh)
            if d.get('v') != VERSION or d.get('stats') != stats:
                return False
            self.designs, self.motifs, self.structures = d['designs'], d['motifs'], d['structures']
        except Exception:                          # noqa: BLE001
            return False
        self.attach_techniques()
        self.attach_garments()
        return True

    def _save_snapshot(self, stats):
        try:
            tmp = SNAP + '.%d.tmp' % os.getpid()
            with open(tmp, 'wb') as fh:
                pickle.dump({'v': VERSION, 'stats': stats, 'designs': self.designs, 'motifs': self.motifs,
                             'structures': self.structures}, fh, protocol=pickle.HIGHEST_PROTOCOL)
            os.replace(tmp, SNAP)
        except OSError:
            pass

    def attach_techniques(self):
        """التقنية لكل تصميم وزخرفة من تصنيف الأساليب (training/classify_styles.py ← تصنيف_الأساليب/styles.json).
        fetla = خطوط فقط · terz = طرز ساتان منحني (كاراكو) · geometric = هندسي ملوّن (قبائلي) · mixed = مختلط."""
        tm = technique_map(self.root)
        for d in self.designs:
            t, g = tm.get(os.path.normcase(os.path.abspath(d['path']))) or tm.get(d['name']) or (None, None)
            d['technique'], d['geo'] = t, g
        by_name = {d['name']: d['technique'] for d in self.designs}
        for m in self.motifs:
            m['technique'] = by_name.get(m['src'])
        self.has_techniques = bool(tm)
        return self

    def attach_garments(self):
        """عائلة اللباس والقطعة بالصورة لكل تصميم (training/garment_classify.py ← cache/garment_labels.json).
        family: karakou (كاراكو/فرقاني ذهبي) · gandoura · kabyle · robe · caftan · chaoui · logo."""
        gm = garment_map()
        for d in self.designs:
            g = gm.get(os.path.normcase(os.path.abspath(d['path'])))
            d['family'], d['vpiece'] = (g['family'], g['piece']) if g else (None, None)
            ms = re.search(r'-set(\d+)-', d['name'])
            d['set'] = ms.group(1) if ms else None    # طقم من منشور واحد (أمام/ظهر/كم من نفس اللباس)
            folder = os.path.basename(os.path.dirname(d['path'])).lower()
            if folder in FAMILY_AR and folder != 'logo':
                d['family'] = folder          # مجلد باسم اللباس (2026/gandoura، 2026/caftan…) يحسم العائلة
        self.has_garments = bool(gm)
        return self

    # --- إحصاءات "يتعلمها" من ملفاتك ---
    def part_stats(self, part):
        ds = [d for d in self.designs if d['part'] == part]
        if not ds:
            return None
        return {'count': len(ds), 'w': float(np.median([d['w'] for d in ds])), 'h': float(np.median([d['h'] for d in ds])),
                'n': int(np.median([d['n'] for d in ds]))}

    def search(self, part=None, min_w=None, max_w=None, text=None, family=None, technique=None):
        out = []
        for d in self.designs:
            if part and d['part'] != part:
                continue
            if family and d.get('family') != family:
                continue
            if technique and d.get('technique') != technique:
                continue
            if min_w and d['w'] < min_w:
                continue
            if max_w and d['w'] > max_w:
                continue
            if text and text.lower() not in d['name'].lower():
                continue
            out.append(d)
        return out
