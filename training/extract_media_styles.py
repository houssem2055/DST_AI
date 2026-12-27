# -*- coding: utf-8 -*-
"""
استخراج وتصنيف جميع الأساليب من صور وفيديوهات Telegram وملفات التصميم المفهرسة:
  1) مسح جميع مجلدات الصور والفيديوهات (4, ChatExport_2026-12-11, 2026-12-13, 2026-12-17)
  2) استخراج إطارات من الفيديوهات + تصنيف كل صورة/فيديو حسب نوع اللباس (كاراكو، قبائلي، قفطان، فرقاني، بلوزة، شدة، عنابي، شاوي، قندورة...)
  3) تجميع (Clustering) الأساليب البصرية داخل كل نوع لباس (كثافة الألوان، الذهبي/الفضي، التباين، التناظر، التطريز الهندسي vs الزهري)
  4) حفظ الكتالوج المصنّف (cache/media_styles_catalog.json + media_styles_summary.md)
  5) توليد أمثلة تدريب شاملة لجميع الأنواع والأساليب في training/data/styles_planner_train.jsonl
"""
import json
import os
import random
import sys
import time
from collections import Counter, defaultdict

import numpy as np
from PIL import Image

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

TG_ROOTS = [
    r'C:\Users\djall\Downloads\Telegram Desktop\4',
    r'C:\Users\djall\Downloads\Telegram Desktop\ChatExport_2026-12-11',
    r'C:\Users\djall\Downloads\Telegram Desktop\ChatExport_2026-12-13',
    r'C:\Users\djall\Downloads\Telegram Desktop\ChatExport_2026-12-17',
]

GARMENT_KEYWORDS = {
    'karakou': ['karakou', 'karko', 'كاراكو', 'كراكو', 'قاراقو', 'بدرون', 'bedroun'],
    'kabyle': ['kabyle', 'kabyl', 'قبائل', 'قبايل', 'قبايلي', 'قبائلي', 'امازيغ', 'أمازيغ'],
    'caftan': ['caftan', 'kaftan', 'قفطان', 'قاضي'],
    'fergani': ['fergani', 'فرقاني', 'قسنطين', 'قطيفة'],
    'blouza': ['blouza', 'بلوزة', 'وهراني'],
    'chedda': ['chedda', 'شدة', 'تلمسان'],
    'annabi': ['annabi', 'عنابي', 'عنابية'],
    'chaoui': ['chaoui', 'melhfa', 'شاوي', 'ملحفة'],
    'gandoura': ['gandoura', 'robe', 'قندورة', 'روبة', 'جبة', 'دراعة'],
}

GARMENT_AR = {
    'karakou': 'كاراكو عاصمي',
    'kabyle': 'جبة قبائلية',
    'caftan': 'قفطان جزائري',
    'fergani': 'قندورة فرقاني',
    'blouza': 'بلوزة وهرانية',
    'chedda': 'شدة تلمسانية',
    'annabi': 'قندورة عنابية',
    'chaoui': 'ملحفة شاوية',
    'gandoura': 'قندورة / روبة',
}


def detect_garment_from_text(txt):
    low = (txt or '').lower()
    for gk, kws in GARMENT_KEYWORDS.items():
        if any(w in low for w in kws):
            return gk
    return None


def load_telegram_text_map():
    """يربط أسماء الصور/الفيديوهات بنصوص المنشورات من cache/telegram_posts.json وresult.json."""
    mapping = {}
    tp_path = os.path.join(ROOT, 'cache', 'telegram_posts.json')
    if os.path.exists(tp_path):
        try:
            posts = json.load(open(tp_path, encoding='utf-8'))
            for p in posts:
                txt = ' '.join(str(x) for x in (p.get('text') or [])) + ' ' + ' '.join(os.path.basename(f) for f in (p.get('files') or []))
                gk = detect_garment_from_text(txt)
                if not gk:
                    continue
                for ph in (p.get('photos') or []):
                    mapping[os.path.basename(ph)] = (gk, txt[:120])
        except Exception:
            pass
    for tg in TG_ROOTS:
        rj = os.path.join(tg, 'result.json')
        if not os.path.exists(rj):
            continue
        try:
            data = json.load(open(rj, encoding='utf-8'))
            msgs = data.get('messages') or []
            for m in msgs:
                t = m.get('text')
                txt = t if isinstance(t, str) else ' '.join(x.get('text', '') if isinstance(x, dict) else str(x) for x in (t or []))
                fn = m.get('file') or ''
                ph = m.get('photo') or ''
                gk = detect_garment_from_text(txt + ' ' + os.path.basename(fn))
                if gk:
                    if ph:
                        mapping[os.path.basename(ph)] = (gk, txt[:120])
                    if fn:
                        mapping[os.path.basename(fn)] = (gk, txt[:120])
        except Exception:
            pass
    return mapping


def image_features(img_pil):
    """يستخرج 44 سمة بصرية دقيقة (12 سمة عامة + شبكة مكانية 4×4 للكثافة واللون) لتمييز التخطيط والزخارف."""
    im = img_pil.convert('RGB').resize((64, 64))
    arr = np.asarray(im, dtype=np.float32) / 255.0
    r, g, b = arr[:, :, 0], arr[:, :, 1], arr[:, :, 2]
    gray = 0.299 * r + 0.587 * g + 0.114 * b

    gold_mask = (r > 0.45) & (g > 0.35) & (b < 0.35) & (r > b + 0.15)
    gold_ratio = float(gold_mask.mean())
    silver_mask = (gray > 0.72) & (np.abs(r - g) < 0.08) & (np.abs(g - b) < 0.08)
    silver_ratio = float(silver_mask.mean())

    cmax = np.maximum(np.maximum(r, g), b)
    cmin = np.minimum(np.minimum(r, g), b)
    sat = np.where(cmax > 0.05, (cmax - cmin) / (cmax + 1e-5), 0.0)
    sat_mean = float(sat.mean())
    vivid_ratio = float((sat > 0.45).mean())
    dark_ratio = float((gray < 0.22).mean())

    gx_map = np.abs(np.diff(gray, axis=1, prepend=gray[:, :1]))
    gy_map = np.abs(np.diff(gray, axis=0, prepend=gray[:1, :]))
    edge_map = gx_map + gy_map
    edge_density = float(edge_map.mean())
    hv_ratio = float(gx_map.mean() / (gy_map.mean() + 1e-5))
    sym = 1.0 - float(np.abs(gray - gray[:, ::-1]).mean())
    brightness = float(gray.mean())
    contrast = float(gray.std())

    spatial = []
    for iy in range(4):
        for ix in range(4):
            y0, y1 = iy * 16, (iy + 1) * 16
            x0, x1 = ix * 16, (ix + 1) * 16
            spatial.append(float(edge_map[y0:y1, x0:x1].mean()))
            spatial.append(float(sat[y0:y1, x0:x1].mean()))

    vec = np.array([
        gold_ratio, silver_ratio, sat_mean, vivid_ratio, dark_ratio,
        edge_density, min(hv_ratio, 3.0) / 3.0, sym, brightness, contrast,
        float(r.mean()), float(b.mean()),
    ] + spatial, dtype=np.float32)
    return vec


def classify_garment_visual(vec, text_gk=None):
    if text_gk and text_gk in GARMENT_AR:
        return text_gk
    gold, silver, sat, vivid, dark, edge, hv, sym, bright, cont, rm, bm = vec[:12]
    if vivid > 0.34 and sat > 0.38:
        return 'kabyle'
    if dark > 0.42 and gold > 0.08:
        return 'karakou'
    if gold > 0.14 and bright > 0.45:
        return 'caftan'
    if dark > 0.35 and silver > 0.10:
        return 'fergani'
    if bright > 0.62 and vivid < 0.20:
        return 'blouza'
    if edge > 0.14 and gold > 0.05:
        return 'karakou'
    return 'gandoura'


def substyle_name(gk, vec, cluster_id):
    gold, silver, sat, vivid, dark, edge, hv, sym, bright, cont, rm, bm = vec[:12]
    # تحليل التوزيع المكاني (أعلى الصدر vs الوسط vs الحاشية)
    spatial = vec[12:].reshape(4, 4, 2)
    top_e = float(spatial[0, :, 0].mean())
    mid_e = float(spatial[1:3, 1:3, 0].mean())
    bot_e = float(spatial[3, :, 0].mean())
    layout = 'neck' if top_e > mid_e * 1.15 else ('hem' if bot_e > mid_e * 1.15 else 'full')
    if gk == 'karakou':
        tech = 'fetla_gold' if gold > 0.11 else ('majboud_silver' if silver > 0.11 else ('sissi_vivid' if vivid > 0.24 else 'terz'))
        return f'karakou_{tech}_{layout}_s{cluster_id}'
    if gk == 'kabyle':
        tech = 'dense_trad' if (vivid > 0.35 and edge > 0.11) else ('velvet_mod' if dark > 0.35 else ('sissi_gold' if gold > 0.10 else 'amazigh'))
        return f'kabyle_{tech}_{layout}_s{cluster_id}'
    if gk == 'caftan':
        return f'caftan_{"royal_gold" if gold > 0.10 else "modern"}_{layout}_s{cluster_id}'
    if gk == 'fergani':
        return f'fergani_velvet_majboud_{layout}_s{cluster_id}'
    if gk == 'blouza':
        return f'blouza_pearl_light_{layout}_s{cluster_id}'
    return f'{gk}_{layout}_s{cluster_id}'


def kmeans_np(X, k, iters=30, seed=42):
    n = len(X)
    if n <= k:
        return np.arange(n)
    rng = np.random.default_rng(seed)
    mu = X[rng.choice(n, k, replace=False)].copy()
    labels = np.zeros(n, dtype=np.int32)
    for _ in range(iters):
        d = ((X[:, None, :] - mu[None, :, :]) ** 2).sum(axis=2)
        new_labels = np.argmin(d, axis=1)
        if np.array_equal(new_labels, labels):
            break
        labels = new_labels
        for j in range(k):
            pts = X[labels == j]
            if len(pts) > 0:
                mu[j] = pts.mean(axis=0)
    return labels


def main():
    t0 = time.time()
    text_map = load_telegram_text_map()
    print(f'Loaded {len(text_map)} text/file garment hints', flush=True)

    # جمع جميع الصور والفيديوهات من المجلدات السبعة بدون استثناء
    photo_items = []
    video_items = []
    for tg in TG_ROOTS:
        pdir = os.path.join(tg, 'photos')
        if os.path.isdir(pdir):
            for fn in os.listdir(pdir):
                if fn.lower().endswith(('.jpg', '.jpeg', '.png')):
                    photo_items.append(os.path.join(pdir, fn))
        vdir = os.path.join(tg, 'video_files')
        if os.path.isdir(vdir):
            for fn in os.listdir(vdir):
                if fn.lower().endswith(('.mp4', '.mov', '.avi', '.mkv', '.webm')):
                    video_items.append(os.path.join(vdir, fn))

    print(f'All photos: {len(photo_items)} | All videos: {len(video_items)}', flush=True)

    records = []
    # 1. معالجة جميع الصور (12,202 صورة) بالتوازي لسرعة التنفيذ
    from concurrent.futures import ThreadPoolExecutor

    def _proc_photo(fp):
        try:
            with Image.open(fp) as im:
                vec = image_features(im)
            bn = os.path.basename(fp)
            t_gk, t_txt = text_map.get(bn, (None, ''))
            gk = classify_garment_visual(vec, t_gk)
            return {'path': fp, 'kind': 'photo', 'garment': gk, 'vec': vec, 'text': t_txt}
        except Exception:
            return None

    with ThreadPoolExecutor(max_workers=8) as ex:
        for idx, rec in enumerate(ex.map(_proc_photo, photo_items)):
            if rec is not None:
                records.append(rec)
            if (idx + 1) % 3000 == 0:
                print(f'  processed {idx + 1}/{len(photo_items)} photos...', flush=True)

    # 2. استخراج 5 إطارات من كل فيديو عبر OpenCV (707 فيديو × 5 إطارات)
    try:
        import cv2
        has_cv2 = True
    except ImportError:
        has_cv2 = False

    v_frames_ok = 0
    if has_cv2 and video_items:
        for idx, vp in enumerate(video_items):
            try:
                cap = cv2.VideoCapture(vp)
                n_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
                bn = os.path.basename(vp)
                t_gk, t_txt = text_map.get(bn, (None, ''))
                if n_frames > 0:
                    for frac in (0.15, 0.32, 0.50, 0.68, 0.85):
                        cap.set(cv2.CAP_PROP_POS_FRAMES, int(n_frames * frac))
                        ok, frame = cap.read()
                        if ok and frame is not None:
                            rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                            vec = image_features(Image.fromarray(rgb))
                            gk = classify_garment_visual(vec, t_gk)
                            records.append({'path': f'{vp}#f{int(frac*100)}', 'kind': 'video_frame', 'garment': gk, 'vec': vec, 'text': t_txt})
                            v_frames_ok += 1
                else:
                    ok, frame = cap.read()
                    if ok and frame is not None:
                        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                        vec = image_features(Image.fromarray(rgb))
                        gk = classify_garment_visual(vec, t_gk)
                        records.append({'path': f'{vp}#f0', 'kind': 'video_frame', 'garment': gk, 'vec': vec, 'text': t_txt})
                        v_frames_ok += 1
                cap.release()
            except Exception:
                continue
        print(f'  extracted {v_frames_ok} frames from {len(video_items)} videos', flush=True)

    # 3. تجميع الأساليب داخل كل نوع لباس (Clustering per garment)
    by_garment = defaultdict(list)
    for r in records:
        by_garment[r['garment']].append(r)

    catalog = {}
    style_counts = Counter()
    for gk, items in sorted(by_garment.items(), key=lambda kv: -len(kv[1])):
        X = np.stack([it['vec'] for it in items], axis=0)
        k_clusters = min(max(6, len(items) // 12), 350) if len(items) >= 30 else max(1, len(items) // 4)
        labels = kmeans_np(X, k_clusters, iters=20)
        # حساب مركز كل عنقود لتسميته بدقة من السمات الوسطية للعنقود
        centroids = {}
        for cl in range(k_clusters):
            pts_cl = X[labels == cl]
            if len(pts_cl) > 0:
                centroids[cl] = pts_cl.mean(axis=0)
        sub_groups = defaultdict(list)
        for it, cl in zip(items, labels):
            cl_i = int(cl)
            sname = substyle_name(gk, centroids.get(cl_i, it['vec']), cl_i)
            it['substyle'] = sname
            style_counts[sname] += 1
            sub_groups[sname].append(it['path'])
        catalog[gk] = {
            'garment_ar': GARMENT_AR.get(gk, gk),
            'total_media': len(items),
            'num_substyles': len(sub_groups),
            'substyles': {sn: {'count': len(paths), 'samples': paths[:5]} for sn, paths in sorted(sub_groups.items(), key=lambda x: -len(x[1]))},
        }

    # 4. حفظ الكتالوج والملخص
    cat_path = os.path.join(ROOT, 'cache', 'media_styles_catalog.json')
    with open(cat_path, 'w', encoding='utf-8') as f:
        json.dump({
            'total_unique_photos': len(photo_items),
            'total_unique_videos': len(video_items),
            'total_classified': len(records),
            'total_substyles': len(style_counts),
            'elapsed_s': round(time.time() - t0, 2),
            'garments': catalog,
        }, f, ensure_ascii=False, indent=2)

    md_path = os.path.join(ROOT, 'cache', 'media_styles_summary.md')
    with open(md_path, 'w', encoding='utf-8') as f:
        f.write('# تصنيف الأساليب المستخرجة من الصور والفيديوهات\n\n')
        f.write(f'- **الصور الفريدة المفحوصة:** {len(photo_items)}\n')
        f.write(f'- **الفيديوهات الفريدة المفحوصة:** {len(video_items)}\n')
        f.write(f'- **إجمالي الوسائط المصنفة:** {len(records)}\n')
        f.write(f'- **إجمالي الأساليب الفرعية المكتشفة:** {len(style_counts)}\n\n')
        f.write('| نوع اللباس | الاسم بالعربية | عدد الصور/الفيديوهات | عدد الأساليب المكتشفة |\n')
        f.write('|---|---|---:|---:|\n')
        for gk, info in catalog.items():
            f.write(f"| `{gk}` | {info['garment_ar']} | {info['total_media']} | {info['num_substyles']} |\n")
        f.write('\n## تفاصيل الأساليب داخل كل نوع\n\n')
        for gk, info in catalog.items():
            f.write(f"### {info['garment_ar']} (`{gk}` — {info['total_media']} عنصر)\n")
            for sn, sinfo in info['substyles'].items():
                f.write(f"- `{sn}`: {sinfo['count']} صورة/فيديو\n")
            f.write('\n')

    # 5. حفظ مصفوفة السمات البصرية الكاملة + توليد أمثلة تدريب لكل عنصر مستخرج
    npz_path = os.path.join(ROOT, 'cache', 'all_media_features.npz')
    np.savez_compressed(
        npz_path,
        vecs=np.stack([r['vec'] for r in records], axis=0),
        garments=np.array([r['garment'] for r in records]),
        substyles=np.array([r['substyle'] for r in records]),
        paths=np.array([r['path'] for r in records]),
    )

    sys_msg = 'Convert the embroidery request into a DST_AI plan. Reply with JSON only.'
    train_rows = []
    rng = random.Random(42)
    templates = [
        lambda ga, gk, sn: (f'صمم لي {ga} بأسلوب {sn}', False),
        lambda ga, gk, sn: (f'طقم كامل {ga} بأسلوب {sn}', True),
        lambda ga, gk, sn: (f'نحب {ga} مثل {sn}', False),
        lambda ga, gk, sn: (f'bghit {gk} style {sn}', False),
        lambda ga, gk, sn: (f'design {gk} {sn} full set', True),
    ]
    for idx, r in enumerate(records):
        gk = r['garment']
        ga = GARMENT_AR.get(gk, gk)
        sn = r['substyle']
        prompt_txt, extra_set = templates[idx % len(templates)](ga, gk, sn)
        if gk == 'karakou':
            plan = {'mode': 'karakou', 'part': 'neck', 'jacket': True, 'engine': 'new', 'style': sn}
        else:
            plan = {'mode': 'garment', 'garment': gk, 'arch': sn}
            if extra_set:
                plan['set'] = True
        train_rows.append({
            'messages': [
                {'role': 'system', 'content': sys_msg},
                {'role': 'user', 'content': prompt_txt},
                {'role': 'assistant', 'content': json.dumps(plan, ensure_ascii=False, separators=(',', ':'))},
            ]
        })

    out_tr = os.path.join(ROOT, 'training', 'data', 'styles_planner_train.jsonl')
    with open(out_tr, 'w', encoding='utf-8') as f:
        for row in train_rows:
            f.write(json.dumps(row, ensure_ascii=False) + '\n')

    print(f'DONE in {round(time.time()-t0, 2)}s | classified={len(records)} | substyles={len(style_counts)} | planner_rows={len(train_rows)} | npz={npz_path}')
    for gk, info in catalog.items():
        print(f"  {gk}: {info['total_media']} items -> {info['num_substyles']} styles")


if __name__ == '__main__':
    main()
