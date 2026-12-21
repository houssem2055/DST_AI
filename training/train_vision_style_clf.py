# -*- coding: utf-8 -*-
"""
يدرّب نموذج VisionStyleClassifier (MLP + مراكز الـ 1,055 أسلوباً) على 13,967 صورة وإطار فيديو
من cache/all_media_features.npz ويحفظه في models/vision_style_clf.npz.
"""
import os
import sys
import time
import numpy as np

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
NPZ_IN = os.path.join(ROOT, 'cache', 'all_media_features.npz')
OUT_PATH = os.path.join(ROOT, 'models', 'vision_style_clf.npz')


def main():
    t0 = time.time()
    d = np.load(NPZ_IN, allow_pickle=True)
    X = d['vecs'].astype(np.float32)
    garments = np.array([str(g) for g in d['garments']])
    substyles = np.array([str(s) for s in d['substyles']])

    classes = sorted(set(garments))
    c2i = {c: i for i, c in enumerate(classes)}
    y = np.array([c2i[g] for g in garments], dtype=np.int64)

    mean = X.mean(axis=0)
    std = X.std(axis=0) + 1e-5
    Xn = (X - mean) / std

    # تقسيم 90% تدريب / 10% تحقق
    rng = np.random.default_rng(42)
    perm = rng.permutation(len(Xn))
    n_val = max(100, len(Xn) // 10)
    val_idx, tr_idx = perm[:n_val], perm[n_val:]

    D_in, D_hid, D_out = Xn.shape[1], 128, len(classes)
    w1 = (rng.standard_normal((D_in, D_hid)) * np.sqrt(2.0 / D_in)).astype(np.float32)
    b1 = np.zeros(D_hid, dtype=np.float32)
    w2 = (rng.standard_normal((D_hid, D_out)) * np.sqrt(2.0 / D_hid)).astype(np.float32)
    b2 = np.zeros(D_out, dtype=np.float32)

    lr = 0.08
    bs = 256
    for ep in range(45):
        p = rng.permutation(len(tr_idx))
        for start in range(0, len(tr_idx), bs):
            idx = tr_idx[p[start:start + bs]]
            xb, yb = Xn[idx], y[idx]
            z1 = xb @ w1 + b1
            h1 = np.maximum(z1, 0.0)
            logits = h1 @ w2 + b2
            logits -= logits.max(axis=1, keepdims=True)
            exps = np.exp(logits)
            probs = exps / exps.sum(axis=1, keepdims=True)

            dlogits = probs
            dlogits[np.arange(len(yb)), yb] -= 1.0
            dlogits /= len(yb)

            gw2 = h1.T @ dlogits + 1e-4 * w2
            gb2 = dlogits.sum(axis=0)
            dh1 = dlogits @ w2.T
            dz1 = dh1 * (z1 > 0)
            gw1 = xb.T @ dz1 + 1e-4 * w1
            gb1 = dz1.sum(axis=0)

            w2 -= lr * gw2
            b2 -= lr * gb2
            w1 -= lr * gw1
            b1 -= lr * gb1
        lr *= 0.97

    # دقة التحقق
    vh = np.maximum(Xn[val_idx] @ w1 + b1, 0.0)
    vpred = np.argmax(vh @ w2 + b2, axis=1)
    val_acc = float((vpred == y[val_idx]).mean())

    # حساب مراكز جميع الأساليب الفرعية (1,055 أسلوباً)
    sub_names = sorted(set(substyles))
    sub_centroids = []
    sub_garments = []
    for sn in sub_names:
        m = substyles == sn
        sub_centroids.append(X[m].mean(axis=0))
        sub_garments.append(garments[m][0])

    os.makedirs(os.path.dirname(OUT_PATH), exist_ok=True)
    np.savez_compressed(
        OUT_PATH,
        mean=mean, std=std, w1=w1, b1=b1, w2=w2, b2=b2,
        classes=np.array(classes),
        sub_centroids=np.stack(sub_centroids, axis=0).astype(np.float32),
        sub_names=np.array(sub_names),
        sub_garments=np.array(sub_garments),
    )
    print(f'Trained VisionStyleClassifier in {round(time.time()-t0, 2)}s | classes={len(classes)} | substyles={len(sub_names)} | val_acc={val_acc*100:.2f}% | saved={OUT_PATH}')


if __name__ == '__main__':
    main()
