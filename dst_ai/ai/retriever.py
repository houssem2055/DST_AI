# -*- coding: utf-8 -*-
"""محرّك الاسترجاع البصري والهيكلي الفوري (Visual & Structural RAG) عبر مكتبة التصاميم.

يحمّل بصمات الشبكة (24×24) والخصائص البنيوية من cache/garment_vision.npz و cache/garment_labels.json
في أقل من 30 مللي ثانية، ليعثر فوراً على أقرب تصاميم حقيقية من مكتبة المستخدم انطلاقاً من:
  - نمط غرز (Pattern)
  - صورة قماش/تطريز مرفوعة (RGB image)
  - مواصفات اللباس والقطعة والأبعاد والتقنية (Spec)
"""
import collections
import json
import math
import os

import numpy as np

from dst_ai import CACHE, library_root
from dst_ai.engine import embroidery_engine as eng

TH = 72
GR = 24


def pattern_grid24(pat):
    """يحوّل Pattern إلى شبكة إشغال (24, 24) float32 مطابقة لـ garment_vision.py."""
    x0, y0, x1, y1 = pat.bounds()
    w, h = max(x1 - x0, 1.0), max(y1 - y0, 1.0)
    s = min((TH - 4) / w, (TH - 4) / h)
    img = eng.rasterize(
        pat, TH, TH, s,
        TH / 2 - (x0 + x1) / 2 * s,
        TH / 2 + (y0 + y1) / 2 * s,
        bg=(255, 255, 255), width=1,
    )
    arr = np.asarray(img, dtype=np.uint8).reshape(TH, TH, -1)[:, :, :3]
    occ = (arr.min(2) < 200).astype(np.float32)
    return occ.reshape(GR, TH // GR, GR, TH // GR).mean((1, 3))


def image_grid24(rgb):
    """يعزل خلفية صورة القماش ويحوّل الشكل إلى شبكة إشغال (24, 24) float32 مع حفظ النسبة."""
    from dst_ai.design import digitize as DG
    from PIL import Image

    iso = DG.isolate_foreground(rgb)
    mask = (iso.min(2) < 245).astype(np.uint8)
    ys, xs = np.nonzero(mask)
    if len(xs) == 0:
        return np.zeros((GR, GR), dtype=np.float32)
    y0, y1 = int(ys.min()), int(ys.max()) + 1
    x0, x1 = int(xs.min()), int(xs.max()) + 1
    crop = mask[y0:y1, x0:x1] * 255
    ch, cw = crop.shape
    side = max(ch, cw, 1)
    pad_box = np.zeros((side, side), dtype=np.uint8)
    oy = (side - ch) // 2
    ox = (side - cw) // 2
    pad_box[oy:oy + ch, ox:ox + cw] = crop
    im72 = np.asarray(Image.fromarray(pad_box).resize((TH, TH), Image.BILINEAR), dtype=np.float32) / 255.0
    occ = (im72 > 0.25).astype(np.float32)
    return occ.reshape(GR, TH // GR, GR, TH // GR).mean((1, 3))


def _embed_vector(grid24, w_mm=100.0, h_mm=100.0, sym=0.5, colors=1, satin=0.5):
    g = np.asarray(grid24, dtype=np.float32).reshape(-1)
    gn = float(np.linalg.norm(g))
    if gn > 1e-8:
        g = g / gn
    aspect = math.atan(max(float(w_mm), 1.0) / max(float(h_mm), 1.0)) / (math.pi / 2.0)
    struct = np.array([
        aspect,
        float(np.clip(sym, 0.0, 1.0)),
        float(np.clip(float(colors) / 6.0, 0.0, 1.0)),
        float(np.clip(satin, 0.0, 1.0)),
    ], dtype=np.float32)
    sn = float(np.linalg.norm(struct))
    if sn > 1e-8:
        struct = struct / sn
    vec = np.concatenate([0.80 * g, 0.20 * struct]).astype(np.float32)
    vn = float(np.linalg.norm(vec))
    return vec / vn if vn > 1e-8 else vec


class VisualDesignRetriever:
    """فهرس متجهي 580-D سريع للبحث بالتشابه البصري والهيكلي في مكتبة المستخدم."""

    def __init__(self, vision_path=None, labels_path=None):
        self.vision_path = vision_path or os.path.join(CACHE, 'garment_vision.npz')
        self.labels_path = labels_path or os.path.join(CACHE, 'garment_labels.json')
        self.meta = []
        self.emb = np.zeros((0, 580), dtype=np.float32)
        self._load()

    def _load(self):
        if os.path.exists(self.vision_path) and os.path.exists(self.labels_path):
            try:
                with open(self.labels_path, encoding='utf-8') as f:
                    labels = json.load(f)
                z = np.load(self.vision_path, allow_pickle=False)
                grids = z['grid']
                if len(labels) > 0 and len(labels) == len(grids):
                    self.meta = labels
                    g_flat = grids.reshape(len(grids), -1).astype(np.float32)
                    gn = np.linalg.norm(g_flat, axis=1, keepdims=True)
                    g_flat = np.divide(g_flat, np.maximum(gn, 1e-8))
                    w = np.array([max(float(m.get('w', 100.0)), 1.0) for m in labels], dtype=np.float32)
                    h = np.array([max(float(m.get('h', 100.0)), 1.0) for m in labels], dtype=np.float32)
                    aspect = np.arctan(w / h) / (math.pi / 2.0)
                    sym = np.clip([float(m.get('sym', 0.5)) for m in labels], 0.0, 1.0).astype(np.float32)
                    cols = np.clip([float(m.get('colors', 1)) / 6.0 for m in labels], 0.0, 1.0).astype(np.float32)
                    sat = np.clip([float(m.get('satin', 0.5)) for m in labels], 0.0, 1.0).astype(np.float32)
                    st = np.stack([aspect, sym, cols, sat], axis=1)
                    sn = np.linalg.norm(st, axis=1, keepdims=True)
                    st = np.divide(st, np.maximum(sn, 1e-8))
                    vec = np.hstack([0.80 * g_flat, 0.20 * st]).astype(np.float32)
                    vn = np.linalg.norm(vec, axis=1, keepdims=True)
                    self.emb = np.divide(vec, np.maximum(vn, 1e-8))
                    return
            except Exception:
                pass
        # بديل احتياطي: بناء فهرس خفيف من Library إذا لم يوجد الكاش المرئي
        try:
            from dst_ai.data import library as L
            lib = L.Library(library_root()).build()
            rows, vecs = [], []
            for d in lib.designs[:500]:
                try:
                    pat = eng.read_dst_fast(d['path'])
                    g24 = pattern_grid24(pat)
                    x0, y0, x1, y1 = pat.bounds()
                    rows.append({
                        'file': d['path'],
                        'name': d['name'],
                        'piece': d.get('part', 'other'),
                        'family': d.get('family') or 'karakou',
                        'w': round(x1 - x0, 1),
                        'h': round(y1 - y0, 1),
                        'colors': len(pat.colors),
                        'geo': 1.0 if d.get('technique') == 'geometric' else 0.1,
                        'satin': 0.2 if d.get('technique') == 'fetla' else 0.85,
                        'sym': float(d.get('sym', 0.8)),
                    })
                    vecs.append(_embed_vector(g24, x1 - x0, y1 - y0, d.get('sym', 0.8), len(pat.colors), 0.8))
                except Exception:
                    continue
            if vecs:
                self.meta = rows
                self.emb = np.vstack(vecs).astype(np.float32)
        except Exception:
            pass

    def _mask(self, family=None, piece=None, exclude_name=None):
        if not self.meta:
            return np.zeros(0, dtype=bool)
        ok = np.ones(len(self.meta), dtype=bool)
        fam_l = family.lower().strip() if family else None
        pc_l = piece.lower().strip() if piece else None
        ex_l = exclude_name.lower().strip() if exclude_name else None
        for i, m in enumerate(self.meta):
            if fam_l and (m.get('family') or '').lower() != fam_l:
                ok[i] = False
            elif pc_l and (m.get('piece') or '').lower() != pc_l:
                ok[i] = False
            elif ex_l and (m.get('name') or '').lower() == ex_l:
                ok[i] = False
        return ok

    def _top_k_from_vec(self, qvec, top_k=5, family=None, piece=None, exclude_name=None):
        if len(self.emb) == 0:
            return []
        sims = self.emb @ qvec
        mask = self._mask(family=family, piece=piece, exclude_name=exclude_name)
        if not mask.any():
            mask = self._mask(family=family, piece=None, exclude_name=exclude_name)
        if not mask.any():
            mask = self._mask(family=None, piece=None, exclude_name=exclude_name)
        if not mask.any():
            return []
        sims = np.where(mask, sims, -1e9)
        k = min(int(top_k), int(mask.sum()))
        idx = np.argpartition(sims, -k)[-k:]
        idx = idx[np.argsort(-sims[idx])]
        out = []
        for i in idx:
            m = self.meta[int(i)]
            out.append({
                'name': m.get('name', ''),
                'file': m.get('file', ''),
                'family': m.get('family') or 'karakou',
                'piece': m.get('piece') or 'other',
                'similarity': round(float(np.clip(sims[int(i)], 0.0, 1.0)), 4),
                'w_mm': round(float(m.get('w', 0.0)), 1),
                'h_mm': round(float(m.get('h', 0.0)), 1),
                'colors': int(m.get('colors', 1)),
                'satin': round(float(m.get('satin', 0.0)), 3),
                'sym': round(float(m.get('sym', 0.0)), 3),
            })
        return out

    def search_by_pattern(self, pat, top_k=5, family=None, piece=None, exclude_name=None):
        x0, y0, x1, y1 = pat.bounds()
        g24 = pattern_grid24(pat)
        qvec = _embed_vector(g24, x1 - x0, y1 - y0, sym=0.85, colors=len(pat.colors), satin=0.75)
        return self._top_k_from_vec(qvec, top_k=top_k, family=family, piece=piece, exclude_name=exclude_name)

    def search_by_image(self, rgb, top_k=5, family=None, piece=None):
        from dst_ai.design import digitize as DG
        g24 = image_grid24(rgb)
        an = DG.analyze_garment_photo(rgb)
        h, w = rgb.shape[:2]
        sat = 0.25 if an.get('recommended_technique') == 'fetla' else 0.85
        qvec = _embed_vector(
            g24,
            w_mm=max(1.0, float(w)),
            h_mm=max(1.0, float(h)),
            sym=float(an.get('symmetry', 0.5)),
            colors=len(an.get('dominant_colors') or ['#c9a227']),
            satin=sat,
        )
        return self._top_k_from_vec(qvec, top_k=top_k, family=family, piece=piece)

    def search_by_spec(self, family=None, piece=None, width_mm=None, height_mm=None, technique=None, top_k=5):
        if not self.meta:
            return []
        scored = []
        fam_l = family.lower().strip() if family else None
        pc_l = piece.lower().strip() if piece else None
        tech_l = technique.lower().strip() if technique else None
        for m in self.meta:
            sc = 1.0
            if fam_l and (m.get('family') or '').lower() == fam_l:
                sc += 1.5
            elif fam_l:
                sc -= 0.6
            if pc_l and (m.get('piece') or '').lower() == pc_l:
                sc += 1.5
            elif pc_l:
                sc -= 0.6
            sat = float(m.get('satin', 0.5))
            geo = float(m.get('geo', 0.2))
            if tech_l == 'fetla':
                sc += max(0.0, 1.0 - sat * 1.4)
            elif tech_l == 'geometric':
                sc += geo
            elif tech_l in ('terz', 'majboud'):
                sc += sat
            if width_mm:
                dw = abs(float(m.get('w', width_mm)) - float(width_mm)) / max(float(width_mm), 10.0)
                sc -= min(1.0, dw)
            if height_mm:
                dh = abs(float(m.get('h', height_mm)) - float(height_mm)) / max(float(height_mm), 10.0)
                sc -= min(0.8, dh * 0.6)
            scored.append((sc, m))
        scored.sort(key=lambda t: -t[0])
        out = []
        for sc, m in scored[:int(top_k)]:
            out.append({
                'name': m.get('name', ''),
                'file': m.get('file', ''),
                'family': m.get('family') or 'karakou',
                'piece': m.get('piece') or 'other',
                'similarity': round(float(max(0.0, min(1.0, sc / 4.5))), 4),
                'w_mm': round(float(m.get('w', 0.0)), 1),
                'h_mm': round(float(m.get('h', 0.0)), 1),
                'colors': int(m.get('colors', 1)),
                'satin': round(float(m.get('satin', 0.0)), 3),
                'sym': round(float(m.get('sym', 0.0)), 3),
            })
        return out

    def status(self):
        fams = collections.Counter((m.get('family') or 'karakou') for m in self.meta)
        return {
            'ready': len(self.meta) > 0,
            'indexed_designs': len(self.meta),
            'families': dict(fams),
        }


_RETRIEVER = None


def get_retriever():
    """يعيد نسخة مخبأة من محرك الاسترجاع البصري."""
    global _RETRIEVER
    if _RETRIEVER is None:
        _RETRIEVER = VisualDesignRetriever()
    return _RETRIEVER
