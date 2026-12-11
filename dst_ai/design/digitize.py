# -*- coding: utf-8 -*-
"""
من صورة إلى تصميم تطريز (Auto-digitizing) — بدون إنترنت وبدون مكتبات صور خارجية.

الخطوات:
 1. قراءة الصورة: PNG/GIF عبر Tk، و JPG/BMP/WEBP... عبر محرك ويندوز (System.Drawing).
 2. تنعيم وإزالة التشويش، ثم معرفة الخلفية من الزوايا.
 3. تقليل الألوان (k-means) — Wilcom: لكل منطقة لون واحد يقلل القص وتغيير الخيوط.
 4. تنظيف كل لون: حذف النقاط الصغيرة وسد الثقوب الصغيرة.
 5. تتبع حدود كل منطقة كمنحنيات (vector) وتنعيمها.
 6. تعبئة Tatami مع بطانة وتعويض شد حسب القماش، الفاتح أولاً والغامق آخراً
    (Wilcom: الخلفية قبل الأمام والتفاصيل في الآخر)، وإطار ساتان اختياري.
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


def load_image(path, max_px=700, min_px=500):
    """يعيد مصفوفة (H,W,3) uint8 بأي دقة: الكبيرة تُصغّر، والصغيرة تُكبّر بنعومة. الشفافية تصبح بيضاء."""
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
    rgb = np.stack([(arr >> 16) & 255, (arr >> 8) & 255, arr & 255], axis=2).astype(float)
    m = max(rgb.shape[:2])
    if m < min_px:   # صورة صغيرة/ضعيفة الدقة: تكبير ناعم (bicubic) لحواف أنعم
        f = min_px / m
        rgb = np.stack([ndimage.zoom(rgb[..., c], f, order=3) for c in range(3)], axis=2)
    return rgb.clip(0, 255).astype(np.uint8)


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
def quantize(rgb, ncolors=3, bg_tol=60):
    img = ndimage.median_filter(rgb, size=(3, 3, 1)).astype(float)
    H, W, _ = img.shape
    corners = np.concatenate([img[:3, :3].reshape(-1, 3), img[:3, -3:].reshape(-1, 3),
                              img[-3:, :3].reshape(-1, 3), img[-3:, -3:].reshape(-1, 3)])
    bg = np.median(corners, axis=0)
    fg = np.linalg.norm(img - bg, axis=2) > bg_tol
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
    P = ring
    for _ in range(passes):
        P = (np.roll(P, 1, 0) + 2 * P + np.roll(P, -1, 0)) / 4
    return P[::keep] if len(P) > 12 else P


def signed_area(P):
    x, y = P[:, 0], P[:, 1]
    return 0.5 * np.sum(x * np.roll(y, -1) - np.roll(x, -1) * y)


# ----------------------------------------------------------------------------
# 6) التحويل
# ----------------------------------------------------------------------------
def image_to_pattern(rgb, width_mm, ncolors=3, fabric='woven', density='normal', outline=False,
                     min_area=4.0):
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
    for n_, j in enumerate(order):
        m = clean_mask(labels == j, px, min_area=min_area)
        if m.sum() * px * px < min_area:
            continue
        rings = []
        for R in trace(m):
            R = smooth(R)
            mm = np.c_[R[:, 0] * px, (H - R[:, 1]) * px]
            if abs(signed_area(mm)) < 0.5:
                continue
            rings.append([tuple(p) for p in mm])
        if not rings:
            continue
        col = '#%02x%02x%02x' % tuple(int(v) for v in C[j])
        regions.append((col, rings))
        pat.set_color(col)
        eng.fill_rings(pat, rings, angle=angles[n_ % len(angles)], spacing=sp, stitch_len=slen, underlay=ul, pull=pull)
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
