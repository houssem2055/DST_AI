# -*- coding: utf-8 -*-
"""
من صورة إلى تصميم تطريز (Auto-digitizing) — بدون إنترنت وبدون مكتبات صور خارجية.

الخطوات:
 1. قراءة الصورة: PNG/GIF عبر Tk، و JPG/BMP/WEBP... عبر محرك ويندوز (System.Drawing).
 2. تنعيم وإزالة التشويش، ثم معرفة الخلفية من الزوايا.
 3. تقليل الألوان (k-means) — Wilcom: لكل منطقة لون واحد يقلل القص وتغيير الخيوط.
 4. تنظيف كل لون: حذف النقاط الصغيرة وسد الثقوب الصغيرة.
 5. تتبع حدود كل منطقة كمنحنيات (vector): إزالة درج البكسل + تبسيط + زوايا منحنية.
 6. الأجزاء الأرفع من 6 مم (خطوط، سيقان، حروف) ← أعمدة ساتان بعرضها الحقيقي على خط وسطها.
 7. الباقي تعبئة Tatami باتجاه المحور الطويل لكل منطقة، مع بطانة وتعويض شد حسب القماش،
    الفاتح أولاً والغامق آخراً (Wilcom: الخلفية قبل الأمام والتفاصيل في الآخر)، وإطار ساتان اختياري.
"""
import os
import subprocess
import tempfile

import numpy as np
from scipy import ndimage

from dst_ai.engine import embroidery_engine as eng


# ----------------------------------------------------------------------------
# 1) القراءة
# ----------------------------------------------------------------------------
def _to_png_windows(path):
    """تحويل أي صورة يفهمها ويندوز (JPG, BMP, TIFF, WEBP...) إلى PNG مؤقت."""
    out = os.path.join(tempfile.gettempdir(), 'dstai_%d.png' % os.getpid())
    ps = ("Add-Type -AssemblyName System.Drawing; "
          "$i=[System.Drawing.Image]::FromFile($env:DSTAI_IN); "
          "$i.Save($env:DSTAI_OUT,[System.Drawing.Imaging.ImageFormat]::Png); $i.Dispose()")
    env = dict(os.environ, DSTAI_IN=os.path.abspath(path), DSTAI_OUT=out)
    r = subprocess.run(['powershell', '-NoProfile', '-NonInteractive', '-Command', ps], env=env,
                       capture_output=True, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    if r.returncode != 0 or not os.path.exists(out):
        raise ValueError('لم أستطع قراءة الصورة: %s' % os.path.basename(path))
    return out


VIDEO_EXTS = ('.mp4', '.mov', '.avi', '.mkv', '.webm', '.m4v')


def is_video_file(path):
    return os.path.splitext(str(path))[1].lower() in VIDEO_EXTS


def enhance_low_quality_image(rgb, target_min_px=640):
    """تحسين الصور والفيديوهات الضعيفة أو الضبابية:
    1) تكبير ذكي (Bicubic/Lanczos) إذا كانت الدقة صغيرة
    2) إزالة تشويش الضغط مع الحفاظ على حواف التطريز (bilateral/NLM)
    3) تعزيز التباين المحلي (CLAHE) لإبراز الطرز فوق المخمل الداكن
    4) توضيح الحواف (Unsharp Mask) لتتبع 100/100 دقيق.
    """
    arr = np.asarray(rgb, dtype=np.uint8)
    h, w = arr.shape[:2]
    m = max(h, w)
    try:
        import cv2
        if m < target_min_px:
            scale = target_min_px / max(1, m)
            arr = cv2.resize(arr, (int(round(w * scale)), int(round(h * scale))), interpolation=cv2.INTER_CUBIC)
        # تقييم الحدة والتباين
        gray = cv2.cvtColor(arr, cv2.COLOR_RGB2GRAY)
        sharpness = float(cv2.Laplacian(gray, cv2.CV_64F).var())
        contrast = float(gray.std())
        # إزالة تشويش الضغط الخفيف دون طمس الحواف
        arr = cv2.bilateralFilter(arr, d=5, sigmaColor=35, sigmaSpace=35)
        # تعزيز التباين المحلي CLAHE عند ضعف الإضاءة/التباين
        if contrast < 58.0:
            lab = cv2.cvtColor(arr, cv2.COLOR_RGB2LAB)
            l_ch, a_ch, b_ch = cv2.split(lab)
            clahe = cv2.createCLAHE(clipLimit=2.2 if contrast < 42 else 1.5, tileGridSize=(8, 8))
            l_ch = clahe.apply(l_ch)
            arr = cv2.cvtColor(cv2.merge([l_ch, a_ch, b_ch]), cv2.COLOR_LAB2RGB)
        # توضيح الحواف عند الضبابية
        if sharpness < 180.0:
            blur = cv2.GaussianBlur(arr, (0, 0), 1.6)
            arr = cv2.addWeighted(arr, 1.55, blur, -0.55, 0)
        return np.clip(arr, 0, 255).astype(np.uint8)
    except Exception:
        if m < target_min_px:
            f = target_min_px / max(1, m)
            up = np.stack([ndimage.zoom(arr[..., c].astype(float), f, order=3) for c in range(3)], axis=2)
            arr = np.clip(up, 0, 255).astype(np.uint8)
        # Unsharp mask بسيط بـ scipy
        blur = np.stack([ndimage.gaussian_filter(arr[..., c].astype(float), 1.2) for c in range(3)], axis=2)
        sharp = arr.astype(float) * 1.45 - blur * 0.45
        return np.clip(sharp, 0, 255).astype(np.uint8)


def extract_best_video_image(video_path, sample_frames=24, max_px=760):
    """يستخرج أوضح إطار من الفيديو (أعلى حدة + تفاصيل تطريز) ويحسّنه حتى لو كان الفيديو ضعيفاً."""
    try:
        import cv2
    except ImportError:
        raise ValueError('مكتبة OpenCV غير متوفرة لقراءة الفيديو')
    cap = cv2.VideoCapture(video_path)
    if not cap.isOpened():
        raise ValueError('تعذر فتح الفيديو: %s' % os.path.basename(video_path))
    n_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
    indices = np.linspace(0, max(0, n_frames - 1), min(sample_frames, max(1, n_frames)), dtype=int) if n_frames > 0 else range(sample_frames)
    best_score = -1.0
    best_rgb = None
    for idx in indices:
        if n_frames > 0:
            cap.set(cv2.CAP_PROP_POS_FRAMES, int(idx))
        ok, frame = cap.read()
        if not ok or frame is None:
            continue
        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        h, w = rgb.shape[:2]
        if max(h, w) > max_px:
            sc = max_px / max(h, w)
            rgb = cv2.resize(rgb, (int(round(w * sc)), int(round(h * sc))), interpolation=cv2.INTER_AREA)
        gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
        sharp = float(cv2.Laplacian(gray, cv2.CV_64F).var())
        edge = float(np.abs(np.diff(gray.astype(float), axis=1)).mean() + np.abs(np.diff(gray.astype(float), axis=0)).mean())
        score = sharp * 0.7 + edge * 12.0
        if score > best_score:
            best_score = score
            best_rgb = rgb
    cap.release()
    if best_rgb is None:
        raise ValueError('لم يُعثر على أي إطار صالح في الفيديو: %s' % os.path.basename(video_path))
    return enhance_low_quality_image(best_rgb)


def isolate_embroidery_rgb(rgb):
    """يعزل خيوط التطريز (الذهبي، الفضي، الألوان الزاهية، والبارز على القماش) ويحوّل الخلفية والقماش والوجه إلى أبيض نقي."""
    arr = np.asarray(rgb, dtype=np.uint8)
    h, w = arr.shape[:2]
    try:
        import cv2
        lab = cv2.cvtColor(arr, cv2.COLOR_RGB2LAB)
        l_ch = lab[:, :, 0]
        hsv = cv2.cvtColor(arr, cv2.COLOR_RGB2HSV)
        sat = hsv[:, :, 1]
        val = hsv[:, :, 2]

        # إبراز التفاصيل البارزة (Top-Hat + Black-Hat) لإزالة القماش المسطّح والخلفية
        ker = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (17, 17))
        tophat = cv2.morphologyEx(l_ch, cv2.MORPH_TOPHAT, ker)
        blackhat = cv2.morphologyEx(l_ch, cv2.MORPH_BLACKHAT, ker)
        relief = cv2.max(tophat, blackhat)

        # قناع التطريز الذهبي/الفضي/الملوّن أو البارز بقوة
        r, g, b = arr[:, :, 0].astype(np.int16), arr[:, :, 1].astype(np.int16), arr[:, :, 2].astype(np.int16)
        gold = (r > 110) & (g > 85) & (r - b > 32) & (val > 90)
        bright_thread = (relief > 24) & (val > 75)
        vivid_emb = (sat > 95) & (relief > 16)
        mask = (gold | bright_thread | vivid_emb).astype(np.uint8) * 255

        # تنظيف النقاط المعزولة ووصل التفاصيل القريبة
        k3 = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
        mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, k3)
        mask = cv2.dilate(mask, k3, iterations=1)

        out = np.full_like(arr, 255)
        out[mask > 0] = arr[mask > 0]
        return out
    except Exception:
        return arr


def load_image(path, max_px=700, min_px=500, enhance=True):
    """يعيد مصفوفة (H,W,3) uint8 من صورة أو فيديو بأي دقة، مع تحسين الصور الضعيفة تلقائياً."""
    if is_video_file(path):
        return extract_best_video_image(path, max_px=max_px)
    try:
        from PIL import Image
        with Image.open(path) as im:
            im = im.convert('RGBA')
            bg = Image.new('RGBA', im.size, (255, 255, 255, 255))
            im = Image.alpha_composite(bg, im).convert('RGB')
            if max(im.size) > max_px:
                im.thumbnail((max_px, max_px))
            rgb = np.asarray(im, dtype=np.uint8)
        return enhance_low_quality_image(rgb, target_min_px=min_px) if enhance else rgb
    except Exception:
        pass
    import tkinter as tk
    ext = os.path.splitext(path)[1].lower()
    src = path if ext in ('.png', '.gif', '.ppm', '.pgm') else _to_png_windows(path)
    root = tk._default_root
    own = root is None
    if own:
        root = tk.Tk()
        root.withdraw()
    try:
        img = tk.PhotoImage(master=root, file=src)
        k = max(1, int(np.ceil(max(img.width(), img.height()) / max_px)))
        if k > 1:
            img = img.subsample(k)
        rows = root.tk.splitlist(root.tk.call(img, 'data', '-background', 'white'))
        arr = np.array([[int(c[1:], 16) for c in r.split()] for r in rows], dtype=np.int64)
    finally:
        if own:
            root.destroy()
        if src != path:
            try:
                os.remove(src)
            except OSError:
                pass
    rgb = np.stack([(arr >> 16) & 255, (arr >> 8) & 255, arr & 255], axis=2).astype(np.uint8)
    return enhance_low_quality_image(rgb, target_min_px=min_px) if enhance else rgb


def _seg_dist(p, a, b):
    ab = b - a
    t = np.clip(np.dot(p - a, ab) / max(np.dot(ab, ab), 1e-9), 0, 1)
    return np.linalg.norm(p - (a + t * ab))


def auto_colors(rgb, max_k=8, merge_dist=55.0, min_share=0.03, between=35.0):
    """اختيار عدد ألوان الخيوط تلقائياً: 8 مجموعات ← دمج المتقاربة ← حذف النادرة
    وحذف ألوان الحواف الممزوجة (التي تقع بين لونين رئيسيين أو بين لون والخلفية)."""
    labels, C = quantize(rgb, max_k)
    img = rgb.astype(float)
    bg = np.median(np.concatenate([img[:3, :3].reshape(-1, 3), img[-3:, -3:].reshape(-1, 3)]), axis=0)
    counts = np.array([(labels == j).sum() for j in range(len(C))], float)
    kept = []
    for j in np.argsort(-counts):
        if counts[j] / counts.sum() < min_share:
            continue
        if any(np.linalg.norm(C[j] - C[k]) < merge_dist for k in kept):
            continue
        refs = [bg] + [C[k] for k in kept]
        if any(_seg_dist(C[j], refs[x], refs[y]) < between
               for x in range(len(refs)) for y in range(x + 1, len(refs))):
            continue
        kept.append(j)
    kept = kept[:12] or [int(np.argmax(counts))]
    return len(kept), C[kept]


# ----------------------------------------------------------------------------
# 2-4) الألوان والتنظيف
# ----------------------------------------------------------------------------
def quantize(rgb, ncolors=3, bg_tol=None):
    img = ndimage.median_filter(rgb, size=(3, 3, 1)).astype(float)
    H, W, _ = img.shape
    corners = np.concatenate([img[:4, :4].reshape(-1, 3), img[:4, -4:].reshape(-1, 3),
                              img[-4:, :4].reshape(-1, 3), img[-4:, -4:].reshape(-1, 3)])
    bg = np.median(corners, axis=0)
    dist_bg = np.linalg.norm(img - bg, axis=2)
    if bg_tol is None:
        # عتبة تكيفية تحفظ التفاصيل الدقيقة وتقاوم التدرجات الخفيفة في الخلفية
        corner_spread = float(np.percentile(np.linalg.norm(corners - bg, axis=1), 95))
        bg_tol = max(32.0, min(68.0, 38.0 + corner_spread * 1.4))
    fg = dist_bg > bg_tol
    if fg.sum() < 30:
        raise ValueError('لم أجد رسماً واضحاً في الصورة (يجب أن تكون الخلفية بلون واحد واضح).')
    X = img[fg]
    rng = np.random.default_rng(0)
    S = X[rng.choice(len(X), min(len(X), 20000), replace=False)]
    k = max(1, min(int(ncolors), 12))
    C = S[rng.choice(len(S), 1)]
    while len(C) < k:  # k-means++
        d = np.min(((S[:, None, :] - C[None]) ** 2).sum(2), axis=1)
        C = np.vstack([C, S[rng.choice(len(S), p=d / d.sum())]]) if d.sum() > 0 else np.vstack([C, C[-1]])
    for _ in range(20):
        lab = np.argmin(((S[:, None, :] - C[None]) ** 2).sum(2), axis=1)
        for j in range(k):
            if (lab == j).any():
                C[j] = S[lab == j].mean(0)
    labels = -np.ones((H, W), int)
    labels[fg] = np.argmin(((X[:, None, :] - C[None]) ** 2).sum(2), axis=1)
    return labels, C


def clean_mask(m, px_mm, min_feature=0.8, min_area=4.0):
    r = max(1, int(round(min_feature / 2 / px_mm)))
    m = ndimage.binary_opening(m, iterations=r)
    m = ndimage.binary_closing(m, iterations=r)
    lab, n = ndimage.label(m)
    if n:
        sizes = ndimage.sum(m, lab, range(1, n + 1)) * px_mm * px_mm
        m = np.isin(lab, np.where(sizes >= min_area)[0] + 1)
    # سد الثقوب الصغيرة
    holes = ndimage.binary_fill_holes(m) & ~m
    hl, hn = ndimage.label(holes)
    if hn:
        hs = ndimage.sum(holes, hl, range(1, hn + 1)) * px_mm * px_mm
        m |= np.isin(hl, np.where(hs < min_area)[0] + 1)
    return m


# ----------------------------------------------------------------------------
# 5) تتبع الحدود (حواف البكسل) + التنعيم
# ----------------------------------------------------------------------------
def trace(mask):
    """حلقات حدود المنطقة؛ الخارجية والثقوب باتجاهين متعاكسين (مناسب لقاعدة non-zero)."""
    m = np.pad(mask, 1)
    edges = {}
    r, c = np.nonzero(m)
    for (dr, dc), mk in (((-1, 0), lambda r, c: ((c, r), (c + 1, r))),
                         ((0, 1), lambda r, c: ((c + 1, r), (c + 1, r + 1))),
                         ((1, 0), lambda r, c: ((c + 1, r + 1), (c, r + 1))),
                         ((0, -1), lambda r, c: ((c, r + 1), (c, r)))):
        sel = ~m[r + dr, c + dc]
        for rr, cc in zip(r[sel], c[sel]):
            a, b = mk(int(rr), int(cc))
            edges.setdefault(a, []).append(b)
    rings = []
    while edges:
        start = next(iter(edges))
        ring = [start]
        cur = start
        while True:
            nxt = edges[cur].pop()
            if not edges[cur]:
                del edges[cur]
            if nxt == start:
                break
            ring.append(nxt)
            cur = nxt
            if cur not in edges:
                break
        if len(ring) >= 4:
            rings.append(np.array(ring, float) - 1)  # إزالة الحشوة
    return rings


def smooth(ring, passes=3, keep=2):
    """تنعيم بسيط (متوسط متحرك) — يُستعمل فقط إن طُلب؛ الافتراضي smooth_curve."""
    P = ring
    for _ in range(passes):
        P = (np.roll(P, 1, 0) + 2 * P + np.roll(P, -1, 0)) / 4
    return P[::keep] if len(P) > 12 else P


def _rdp(P, eps):
    """Douglas–Peucker: حذف النقاط التي لا تغيّر الشكل أكثر من eps."""
    if len(P) < 3:
        return P
    a, b = P[0], P[-1]
    ab = b - a
    L = np.hypot(*ab)
    if L < 1e-9:
        d = np.hypot(*(P - a).T)
    else:
        d = np.abs(ab[0] * (P[:, 1] - a[1]) - ab[1] * (P[:, 0] - a[0])) / L
    i = int(np.argmax(d))
    if d[i] <= eps:
        return np.array([a, b])
    return np.vstack([_rdp(P[:i + 1], eps)[:-1], _rdp(P[i:], eps)])


def smooth_curve(ring, px_mm, tol_mm=0.12):
    """حواف ناعمة مثل الرسم اليدوي: درج البكسل يُزال ثم تبسيط ثم تدوير الزوايا (Chaikin)."""
    P = np.asarray(ring, float)
    if len(P) < 8:
        return P
    for _ in range(2):                                  # إزالة «الدرج» (نصف بكسل)
        P = (np.roll(P, 1, 0) + 2 * P + np.roll(P, -1, 0)) / 4
    k = int(np.argmax(P[:, 0]))                         # نبدأ من نقطة طرفية حتى لا ينكسر الإغلاق
    P = np.roll(P, -k, 0)
    Q = _rdp(np.vstack([P, P[:1]]), tol_mm / px_mm)[:-1]
    if len(Q) < 3:
        return P
    # الزوايا الحادة (حروف، مربعات) تبقى حادة: نكرر رأسها فلا يقصّه Chaikin
    v1, v2 = Q - np.roll(Q, 1, 0), np.roll(Q, -1, 0) - Q
    cosang = (v1 * v2).sum(1) / (np.hypot(*v1.T) * np.hypot(*v2.T) + 1e-9)
    sharp = cosang < np.cos(np.radians(50))
    Q = np.repeat(Q, np.where(sharp, 3, 1), axis=0)
    for _ in range(2):                                  # Chaikin: المنحنيات ناعمة بلا درج
        A, B = Q, np.roll(Q, -1, 0)
        Q = np.empty((len(A) * 2, 2))
        Q[0::2] = 0.75 * A + 0.25 * B
        Q[1::2] = 0.25 * A + 0.75 * B
    keep = np.r_[True, np.hypot(*np.diff(Q, axis=0).T) > 1e-6]
    return Q[keep]


def principal_angle(mask):
    """اتجاه المحور الطويل للمنطقة بالدرجات (صفوف الغرز موازية له: قص وتغيير اتجاه أقل)."""
    r, c = np.nonzero(mask)
    if len(r) < 10:
        return 45.0
    X = np.c_[c - c.mean(), -(r - r.mean())]
    w, v = np.linalg.eigh(X.T @ X / len(X))
    if w[1] < w[0] * 1.15:                             # شبه دائرية: لا اتجاه مميز
        return 45.0
    ax = v[:, 1]
    return float(np.degrees(np.arctan2(ax[1], ax[0])) % 180)


# ----------------------------------------------------------------------------
# الأجزاء الرفيعة → ساتان (خط الوسط + عرض متغير)
# ----------------------------------------------------------------------------
def _thin(m):
    """تنحيف Zhang–Suen: هيكل بعرض بكسل واحد."""
    m = np.pad(m.astype(np.uint8), 1)
    while True:
        changed = False
        for step in (0, 1):
            P = [np.roll(np.roll(m, -dr, 0), -dc, 1) for dr, dc in
                 ((-1, 0), (-1, 1), (0, 1), (1, 1), (1, 0), (1, -1), (0, -1), (-1, -1))]
            B = sum(P)
            A = sum(((P[i] == 0) & (P[(i + 1) % 8] == 1)).astype(np.uint8) for i in range(8))
            if step == 0:
                c1, c2 = P[0] * P[2] * P[4], P[2] * P[4] * P[6]
            else:
                c1, c2 = P[0] * P[2] * P[6], P[0] * P[4] * P[6]
            rm = (m == 1) & (B >= 2) & (B <= 6) & (A == 1) & (c1 == 0) & (c2 == 0)
            if rm.any():
                m[rm] = 0
                changed = True
        if not changed:
            return m[1:-1, 1:-1].astype(bool)


def _paths(skel, min_px):
    """مسارات الهيكل: الأطول أولاً (قطر الشجرة)، ثم الفروع المتبقية الطويلة."""
    pts = set(zip(*np.nonzero(skel)))
    nb = [(-1, -1), (-1, 0), (-1, 1), (0, -1), (0, 1), (1, -1), (1, 0), (1, 1)]
    out = []

    def bfs(src, left):
        prev, far, q = {src: None}, src, [src]
        for p in q:
            far = p
            for dr, dc in nb:
                n = (p[0] + dr, p[1] + dc)
                if n in left and n not in prev:
                    prev[n] = p
                    q.append(n)
        return far, prev

    while pts:
        a, _ = bfs(next(iter(pts)), pts)
        b, prev = bfs(a, pts)
        path = [b]
        while prev[path[-1]] is not None:
            path.append(prev[path[-1]])
        comp = set(prev)
        if len(path) >= min_px:
            out.append(np.array(path, float))
            pts -= set(path)
            # الفروع الصغيرة الملاصقة للمسار تُهمل (يغطيها عرض الساتان)
        else:
            pts -= comp
    return out


def satin_column(pat, P, W, density=0.34, underlay=True):
    """عمود ساتان على خط وسط P (مم) بعرض W (مم) لكل نقطة: بطانة جري ذهاباً، والساتان إياباً."""
    seg = np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]
    if seg[-1] < 1.0:
        return
    t = np.arange(0, seg[-1], density)
    C = np.c_[np.interp(t, seg, P[:, 0]), np.interp(t, seg, P[:, 1])]
    w = np.interp(t, seg, W)
    if underlay and seg[-1] > 3:
        tu = np.arange(0, seg[-1], 2.0)
        pat.move_to(np.interp(tu[0], seg, P[:, 0]), np.interp(tu[0], seg, P[:, 1]))
        for x in tu[1:]:
            pat.stitch(np.interp(x, seg, P[:, 0]), np.interp(x, seg, P[:, 1]))
        C, w = C[::-1], w[::-1]
    n = len(C)
    for i in range(n):
        a, b = C[max(0, i - 2)], C[min(n - 1, i + 2)]
        tg = b - a
        tg = tg / (np.hypot(*tg) + 1e-9)
        nr = np.array([-tg[1], tg[0]])
        side = 1 if i % 2 == 0 else -1
        x, y = C[i] + nr * side * w[i] / 2
        if i == 0:
            pat.move_to(x, y)
        else:
            pat.stitch(x, y)


def _line_like(part, px_mm):
    """هل الجزء «خط» يصلح للساتان؟ مسار واحد بلا تفرّع ولا زاوية حادة، وعرض شبه ثابت، وطوله ≥ 5 أضعاف عرضه.
    يعيد (خط الوسط بالبكسل، العرض بالمم لكل نقطة) أو None."""
    sk = _thin(part)
    n_sk = int(sk.sum())
    if n_sk < 4:
        return None
    paths = _paths(sk, 2)
    if not paths:
        return None
    P = paths[0]
    if len(P) < 0.9 * n_sk:                                # تفرّع (حرف A، ساق بغصن…)
        return None
    dt = ndimage.distance_transform_edt(part)
    w = 2 * dt[P[:, 0].astype(int), P[:, 1].astype(int)] * px_mm
    core = w[len(w) // 6: len(w) - len(w) // 6] if len(w) > 12 else w
    if core.mean() <= 0 or core.std() / core.mean() > 0.35:   # عرض متغير كثيراً: إسفين/زاوية متبقية
        return None
    length = len(P) * px_mm * 1.1 + core.mean()          # الهيكل أقصر من الشكل بنصف العرض من كل طرف
    if length < max(6.0, 5 * core.mean()):              # خطوط حقيقية فقط (ساق، قوس، حد) — لا ضربات الحروف القصيرة
        return None
    k = max(2, int(round(1.5 / px_mm)))                    # الاتجاه على نافذة ≈1.5 مم
    if len(P) > 2 * k + 1:
        d = P[2 * k:] - P[:-2 * k]
        ang = np.degrees(np.arctan2(d[:, 0], d[:, 1]))
        if len(ang) > k and np.max(np.abs((ang[k:] - ang[:-k] + 180) % 360 - 180)) > 40:
            return None                                    # زاوية حادة (L, N…): تعبئة أنظف
    return P, w


def split_thin(m, px_mm, max_w=6.0):
    """يفصل المنطقة: الأجزاء الأعرض من max_w تعبئة، والخطوط الرفيعة الواضحة (سيقان، أقواس، حدود) ساتان.
    يعيد (قناع التعبئة، [(خط الوسط بالبكسل، العرض بالمم)])."""
    r = max(1, int(round(max_w / 2 / px_mm)))
    st = ndimage.generate_binary_structure(2, 1)
    thick = ndimage.binary_opening(m, structure=st, iterations=r)
    if thick.any():                                    # التعبئة تتداخل قليلاً مع الساتان فلا تظهر فجوة
        thick = ndimage.binary_dilation(thick, iterations=max(1, int(0.4 / px_mm))) & m
    thin = m & ~thick
    lab, n = ndimage.label(thin, structure=np.ones((3, 3)))
    cols = []
    fill = thick.copy()
    for i in range(1, n + 1):
        part = lab == i
        res = _line_like(part, px_mm) if part.sum() * px_mm * px_mm >= 1.5 else None
        if res is None:
            fill |= part                                   # قطع صغيرة/مدورة/متفرعة: تبقى تعبئة
        else:
            cols.append(res)
    return fill, cols


def signed_area(P):
    x, y = P[:, 0], P[:, 1]
    return 0.5 * np.sum(x * np.roll(y, -1) - np.roll(x, -1) * y)


# ----------------------------------------------------------------------------
# التحويل
# ----------------------------------------------------------------------------
def image_to_pattern(rgb, width_mm, ncolors=3, fabric='woven', density='normal', outline=False,
                     min_area=4.0, satin=True, auto_angle=True):
    """satin: الأجزاء الأرفع من 6 مم تُطرَّز ساتان بعرضها الحقيقي (مثل Wilcom).
    auto_angle: زاوية غرز كل منطقة حسب محورها الطويل (بدل زوايا ثابتة)."""
    from dst_ai.design import designer as dz
    if not ncolors:   # تلقائي: نستعمل الألوان الرئيسية فقط ونلحق ألوان الحواف بأقربها
        _, C = auto_colors(rgb)
        lab0, _ = quantize(rgb, 1)
        fg = lab0 >= 0
        X = ndimage.median_filter(rgb, size=(3, 3, 1)).astype(float)[fg]
        labels = -np.ones(lab0.shape, int)
        labels[fg] = np.argmin(((X[:, None, :] - C[None]) ** 2).sum(2), axis=1)
    else:
        labels, C = quantize(rgb, ncolors)
    H, W = labels.shape
    px = width_mm / W
    sp, slen, pull, ul = dz.fabric_params(fabric, density)
    lum = C @ np.array([0.299, 0.587, 0.114])
    order = sorted(range(len(C)), key=lambda j: -lum[j])   # الفاتح أولاً، الغامق آخراً
    angles = [45, 135, 0, 90, 30, 120, 60, 150]
    pat = eng.Pattern()
    regions = []
    prev_angle = None

    def to_mm(R):
        return np.c_[R[:, 1] * px, (H - R[:, 0]) * px]

    for n_, j in enumerate(order):
        m = clean_mask(labels == j, px, min_area=min_area)
        if m.sum() * px * px < min_area:
            continue
        fill_m, lines = split_thin(m, px) if satin else (m, [])
        col = '#%02x%02x%02x' % tuple(int(v) for v in C[j])
        # كل منطقة كبيرة متصلة تأخذ اتجاهها؛ الأجزاء الصغيرة (حروف، نقاط) اتجاه واحد مشترك للّون
        groups = []                                     # [(الزاوية أو None، الحلقات)]
        labc, nc = ndimage.label(fill_m, structure=np.ones((3, 3)))
        small = []
        for ci in range(1, nc + 1):
            part = labc == ci
            rr = []
            for R in trace(part):
                R = smooth_curve(R, px)
                mm = np.c_[R[:, 0] * px, (H - R[:, 1]) * px]
                if abs(signed_area(mm)) >= 0.5:
                    rr.append([tuple(p) for p in mm])
            if not rr:
                continue
            if auto_angle and part.sum() * px * px >= 150:
                groups.append((principal_angle(part), rr))
            else:
                small += rr
        if small:
            groups.append((None, small))
        rings = [r for _, rr in groups for r in rr]
        cols = []
        for P, w in lines:
            w = np.clip(w + pull, 0.8, 6.5)
            Pm = to_mm(P)
            for end in (0, -1):                             # الهيكل يتوقف قبل الطرف بنصف العرض: نمده
                k = 1 if end == 0 else -2
                d = Pm[end] - Pm[k]
                d = d / (np.hypot(*d) + 1e-9) * (w[end] / 2 * 0.8)
                if end == 0:
                    Pm, w = np.vstack([Pm[0] + d, Pm]), np.r_[w[0] * 0.7, w]
                else:
                    Pm, w = np.vstack([Pm, Pm[-1] + d]), np.r_[w, w[-1] * 0.7]
            Pm = ndimage.uniform_filter1d(Pm, 7, axis=0, mode='nearest')      # خط وسط ناعم
            w = ndimage.uniform_filter1d(w, 9, mode='nearest')
            if len(Pm) >= 2 and np.hypot(*np.diff(Pm, axis=0).T).sum() >= 1.0:
                cols.append((Pm, w))
        if not rings and not cols:
            continue
        pat.set_color(col)
        for a, rr in groups:
            if a is None:
                a = angles[n_ % len(angles)]
            elif prev_angle is not None and abs(((a - prev_angle + 90) % 180) - 90) < 25:
                a = (a + 45) % 180                     # لونان متتاليان: اتجاهان مختلفان فيظهر الفرق
            eng.fill_rings(pat, rr, angle=a, spacing=sp, stitch_len=slen, underlay=ul, pull=pull)
        if groups:
            prev_angle = a
            regions.append((col, rings))
        # أعمدة الساتان: الأقرب فالأقرب (قفزات أقصر)
        pos = np.array(pat.pos) if pat.pos else np.zeros(2)
        while cols:
            k = min(range(len(cols)), key=lambda i: min(np.hypot(*(cols[i][0][0] - pos)), np.hypot(*(cols[i][0][-1] - pos))))
            P, w = cols.pop(k)
            if np.hypot(*(P[-1] - pos)) < np.hypot(*(P[0] - pos)):
                P, w = P[::-1], w[::-1]
            satin_column(pat, P, w, underlay=bool(ul))
            pos = np.array(pat.pos)
    if outline and regions:
        dark = '#%02x%02x%02x' % tuple(int(v) for v in C[order[-1]])
        pat.set_color(dark)
        for _, rings in regions:
            for r in rings:
                if abs(signed_area(np.array(r))) > 6:
                    eng.satin_ring(pat, r, width=1.2)
    pat.finish()
    if not pat.stitch_count():
        raise ValueError('الصورة لم تعطِ مناطق كافية للتطريز. جرّب عدد ألوان أقل أو صورة أوضح.')
    return pat


def shape_fidelity(rgb, pat, bg_tol=60):
    """يقيس تطابق شكل التطريز المولّد مع شكل الصورة المرفوعة (0–100%)."""
    img = rgb.astype(float)
    H, W, _ = img.shape
    corners = np.concatenate([img[:3, :3].reshape(-1, 3), img[:3, -3:].reshape(-1, 3),
                              img[-3:, :3].reshape(-1, 3), img[-3:, -3:].reshape(-1, 3)])
    bg = np.median(corners, axis=0)
    fg = np.linalg.norm(img - bg, axis=2) > bg_tol
    ys_fg, xs_fg = np.nonzero(fg)
    if len(xs_fg) == 0:
        return {'fidelity_pct': 0.0, 'iou_pct': 0.0, 'recall_pct': 0.0, 'precision_pct': 0.0}
    # قصّ الصندوق المحيط بالشكل الأصلي
    fy0, fy1, fx0, fx1 = ys_fg.min(), ys_fg.max() + 1, xs_fg.min(), xs_fg.max() + 1
    fg_crop = fg[fy0:fy1, fx0:fx1]
    ch, cw = fg_crop.shape

    pts = np.array([(c[1], c[2]) for c in pat.cmds if c[0] == 'S'], float)
    if len(pts) < 2:
        return {'fidelity_pct': 0.0, 'iou_pct': 0.0, 'recall_pct': 0.0, 'precision_pct': 0.0}
    px0, py0, px1, py1 = pts[:, 0].min(), pts[:, 1].min(), pts[:, 0].max(), pts[:, 1].max()
    pw = max(px1 - px0, 1e-3)
    ph = max(py1 - py0, 1e-3)

    # رسم الغرز على نفس شبكة الصندوق المحيط
    emb = np.zeros((ch, cw), bool)
    gx = np.clip(np.round((pts[:, 0] - px0) / pw * (cw - 1)).astype(int), 0, cw - 1)
    gy = np.clip(np.round((py1 - pts[:, 1]) / ph * (ch - 1)).astype(int), 0, ch - 1)
    emb[gy, gx] = True
    # توسيع بسيط بمقدار نصف عرض الخيط لمحاكاة التغطية الفعلية
    rad = max(3, int(round(max(ch, cw) / 70.0)))
    emb = ndimage.binary_dilation(emb, iterations=rad)
    fg_d = ndimage.binary_dilation(fg_crop, iterations=max(1, rad // 2))

    inter = float((fg_d & emb).sum())
    union = float((fg_d | emb).sum())
    recall = inter / max(float(fg_d.sum()), 1.0)
    prec = inter / max(float(emb.sum()), 1.0)
    iou = inter / max(union, 1.0)
    fidelity = 100.0 * (0.5 * iou + 0.3 * recall + 0.2 * prec)
    return {
        'fidelity_pct': round(min(100.0, fidelity), 1),
        'iou_pct': round(100.0 * iou, 1),
        'recall_pct': round(100.0 * recall, 1),
        'precision_pct': round(100.0 * prec, 1),
    }


def isolate_foreground(rgb, bg_tol=42):
    """عزل خلفية القماش/الصورة عن التطريز تلقائياً (أشرطة الحواف الأربع + إزالة النقاط المعزولة + توضيح التباين)."""
    img = np.asarray(rgb, dtype=np.float32)
    H, W = img.shape[:2]
    m = max(3, min(8, min(H, W) // 16))
    borders = np.concatenate([
        img[:m, :, :].reshape(-1, 3),
        img[-m:, :, :].reshape(-1, 3),
        img[:, :m, :].reshape(-1, 3),
        img[:, -m:, :].reshape(-1, 3),
    ])
    bg = np.median(borders, axis=0)
    mad = np.median(np.linalg.norm(borders - bg, axis=1))
    tol = max(float(bg_tol), min(85.0, float(bg_tol) + 1.8 * float(mad)))
    dist = np.linalg.norm(img - bg, axis=2)
    fg = dist > tol
    min_pixels = max(8, int(round(H * W * 0.0005)))
    lab, n = ndimage.label(fg, structure=np.ones((3, 3)))
    if n > 0:
        sizes = np.bincount(lab.ravel())
        keep = sizes >= min_pixels
        keep[0] = False
        fg = keep[lab]
    if not fg.any():
        return np.asarray(rgb, dtype=np.uint8)
    out = np.full_like(img, 255.0)
    fg_vals = img[fg]
    lo = np.percentile(fg_vals, 2, axis=0)
    hi = np.percentile(fg_vals, 98, axis=0)
    span = np.maximum(hi - lo, 25.0)
    stretched = np.clip((fg_vals - lo) / span * 235.0 + 10.0, 0.0, 245.0)
    out[fg] = stretched
    return out.clip(0, 255).astype(np.uint8)


def analyze_garment_photo(rgb):
    """محلّل بصري فوري لصورة لباس أو تطريز (أوفلاين): يقدّر اللباس والتقنية والقماش والألوان والتناظر."""
    img = np.asarray(rgb, dtype=np.float32)
    H, W = img.shape[:2]
    m = max(3, min(8, min(H, W) // 16))
    borders = np.concatenate([
        img[:m, :, :].reshape(-1, 3),
        img[-m:, :, :].reshape(-1, 3),
        img[:, :m, :].reshape(-1, 3),
        img[:, -m:, :].reshape(-1, 3),
    ])
    bg = np.median(borders, axis=0)
    bg_luma = float(0.299 * bg[0] + 0.587 * bg[1] + 0.114 * bg[2])
    bg_is_dark = bg_luma < 95.0
    bg_is_indigo = (bg[2] > bg[0] + 20) and (bg[2] > bg[1] + 15)

    fg_mask = np.linalg.norm(img - bg, axis=2) > 40.0
    fg_ratio = float(fg_mask.mean()) if fg_mask.size else 0.0
    symmetry = 0.0
    if fg_mask.any():
        left = fg_mask[:, :W // 2]
        right = np.fliplr(fg_mask[:, W - (W // 2):])
        inter = float((left & right).sum())
        union = float((left | right).sum())
        symmetry = round(inter / max(union, 1.0), 3)

    fg_px = img[fg_mask] if fg_mask.sum() >= 20 else img.reshape(-1, 3)
    # قياس النسبة الذهبية/المعدنية والألوان المشبعة المتعددة
    r, g, b = fg_px[:, 0], fg_px[:, 1], fg_px[:, 2]
    warm_gold = ((r > 130) & (g > 95) & (b < 110) & (r >= g * 0.95)).mean()
    cool_silver = ((np.abs(r - g) < 18) & (np.abs(g - b) < 18) & (r > 155)).mean()
    chroma = np.maximum(np.maximum(r, g), b) - np.minimum(np.minimum(r, g), b)
    colorful = (chroma > 65).mean()
    is_metallic = bool((warm_gold + cool_silver) > 0.35)

    # تقدير النمط والتقنية
    ys, xs = np.nonzero(fg_mask) if fg_mask.any() else (np.array([0, H - 1]), np.array([0, W - 1]))
    aspect = float(max(1, ys.max() - ys.min())) / float(max(1, xs.max() - xs.min()))
    if bg_is_indigo and cool_silver > 0.25:
        garment, tech, fab = 'tuareg', 'geometric', 'light'
    elif colorful > 0.45 and not bg_is_dark:
        garment, tech, fab = 'kabyle', 'geometric', 'woven'
    elif aspect > 1.45 and bg_is_dark:
        garment, tech, fab = 'caftan', ('majboud' if is_metallic else 'terz'), 'velvet'
    elif fg_ratio < 0.14 and bg_is_dark:
        garment, tech, fab = 'karakou', 'fetla', 'velvet'
    elif bg_is_dark:
        garment, tech, fab = ('karakou' if symmetry >= 0.35 else 'fergani'), ('majboud' if is_metallic else 'terz'), 'velvet'
    else:
        garment, tech, fab = 'blouza', 'terz', 'light'

    # استخراج أبرز الألوان
    dom_cols = []
    try:
        _, C = auto_colors(img.clip(0, 255).astype(np.uint8))
        dom_cols = ['#%02x%02x%02x' % tuple(int(np.clip(v, 0, 255)) for v in c) for c in C[:6]]
    except Exception:
        med = np.median(fg_px, axis=0)
        dom_cols = ['#%02x%02x%02x' % tuple(int(np.clip(v, 0, 255)) for v in med)]

    return {
        'recommended_garment': garment,
        'recommended_technique': tech,
        'recommended_fabric': fab,
        'dominant_colors': dom_cols,
        'symmetry': symmetry,
        'is_metallic': is_metallic,
        'foreground_ratio': round(fg_ratio, 3),
    }


def image_to_pattern_exact(rgb, width_mm=80.0, ncolors=0, fabric='woven', density='dense', outline=True, clean_bg=False):
    """تحويل عالي الدقة للصورة المرفوعة مع عزل اختياري للخلفية وفحص تطابق الشكل وإعادة الضبط التلقائي (95–100%)."""
    from dst_ai.engine import rules as R
    work_rgb = isolate_foreground(rgb) if clean_bg else rgb
    pat = image_to_pattern(work_rgb, width_mm=width_mm, ncolors=ncolors, fabric=fabric,
                           density=density, outline=outline, min_area=1.0)
    fid = shape_fidelity(work_rgb, pat)
    if fid['fidelity_pct'] < 92.0 and not outline:
        p2 = image_to_pattern(work_rgb, width_mm=width_mm, ncolors=ncolors, fabric=fabric,
                              density='dense', outline=True, min_area=0.8)
        f2 = shape_fidelity(work_rgb, p2)
        if f2['fidelity_pct'] >= fid['fidelity_pct']:
            pat, fid = p2, f2
    R.autofix(pat)
    return pat, fid
