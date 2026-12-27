# -*- coding: utf-8 -*-
"""
سكربت تدريب شبكة عزل التطريز عن الصور والفيديوهات الضعيفة (EmbroiderySegNet) على Kaggle T4 GPU
يُخرِج ملف models/embroidery_vision_ai.npz (أوزان NumPy خالصة تعمل محلياً بدون PyTorch).
"""
import os
import random
import numpy as np


def make_synthetic_pair(bank_coords, size=256, rng=None):
    """ينشئ زوج تدريب: (صورة فستان/غرفة ضبابية ومضغوطة, قناع التطريز النظيف 0..1)."""
    import cv2
    rng = rng or random.Random()
    # خلفية قماش + غرفة عشوائية
    bg_col = np.array([rng.randint(15, 190), rng.randint(15, 190), rng.randint(15, 190)], dtype=np.float32)
    img = np.ones((size, size, 3), dtype=np.float32) * bg_col
    # إضافة تدرج إضاءة وظلال غرفة
    yy, xx = np.mgrid[0:size, 0:size]
    grad = np.sin(xx / rng.uniform(25, 70)) * 22.0 + np.cos(yy / rng.uniform(25, 70)) * 22.0
    img = np.clip(img + grad[:, :, None], 0, 255)

    mask = np.zeros((size, size), dtype=np.float32)
    n_motifs = rng.randint(4, 10)
    for _ in range(n_motifs):
        pts = bank_coords[rng.randrange(len(bank_coords))]
        if len(pts) < 4:
            continue
        p = pts - pts.mean(axis=0)
        span = max(float(np.ptp(p[:, 0])), float(np.ptp(p[:, 1])), 1.0)
        sc = rng.uniform(28.0, 75.0) / span
        ang = rng.uniform(0, 2 * np.pi)
        ca, sa = np.cos(ang), np.sin(ang)
        pr = np.column_stack([p[:, 0] * ca - p[:, 1] * sa, p[:, 0] * sa + p[:, 1] * ca]) * sc
        cx, cy = rng.uniform(30, size - 30), rng.uniform(30, size - 30)
        pr += np.array([cx, cy])
        col = np.array([rng.randint(160, 255), rng.randint(120, 235), rng.randint(20, 220)], dtype=np.float32)
        ipts = pr.astype(np.int32).reshape(-1, 1, 2)
        cv2.polylines(img, [ipts], False, col.tolist(), thickness=rng.randint(2, 4))
        cv2.polylines(mask, [ipts], False, 1.0, thickness=rng.randint(2, 4))

    # تشويه متعمد لمحاكاة فيديو/صورة ضعيفة (ضبابية + تشويش + ضغط)
    if rng.random() < 0.8:
        k = rng.choice([3, 5, 7])
        img = cv2.GaussianBlur(img, (k, k), rng.uniform(0.6, 1.8))
    noise = np.random.normal(0, rng.uniform(4.0, 14.0), img.shape).astype(np.float32)
    img = np.clip(img + noise, 0, 255).astype(np.uint8)
    return img.astype(np.float32) / 255.0, mask


def train_kaggle(motif_bank_path='/kaggle/input/datasets/berkanehaithem/dst-ai-training/motif_bank.npz',
                 out_npz='/kaggle/working/DST_AI_models/embroidery_vision_ai.npz',
                 steps=2500, batch_size=16):
    import torch
    import torch.nn as nn

    d = np.load(motif_bank_path, allow_pickle=True)
    coords = d['coords']
    poff = d['piece_off']
    bank_coords = [coords[poff[i]:poff[i + 1]] for i in range(min(4000, len(poff) - 1)) if poff[i + 1] - poff[i] >= 4]

    class SegNet(nn.Module):
        def __init__(self):
            super().__init__()
            self.c1 = nn.Conv2d(3, 24, 3, padding=1)
            self.c2 = nn.Conv2d(24, 24, 3, padding=1)
            self.c3 = nn.Conv2d(24, 1, 3, padding=1)

        def forward(self, x):
            h = torch.relu(self.c1(x))
            h = torch.relu(self.c2(h))
            return self.c3(h)

    device = 'cuda' if torch.cuda.is_available() else 'cpu'
    model = SegNet().to(device)
    opt = torch.optim.AdamW(model.parameters(), lr=2e-3)
    loss_fn = nn.BCEWithLogitsLoss()

    rng = random.Random(42)
    for st in range(1, steps + 1):
        xs, ys = [], []
        for _ in range(batch_size):
            im, mk = make_synthetic_pair(bank_coords, 128, rng)
            xs.append(im.transpose(2, 0, 1))
            ys.append(mk[None, :, :])
        xb = torch.tensor(np.stack(xs), device=device)
        yb = torch.tensor(np.stack(ys), device=device)
        opt.zero_grad()
        loss = loss_fn(model(xb), yb)
        loss.backward()
        opt.step()
        if st % 500 == 0:
            print(f'step {st}/{steps} loss={loss.item():.4f}', flush=True)

    sd = {k: v.detach().cpu().numpy() for k, v in model.state_dict().items()}
    os.makedirs(os.path.dirname(out_npz), exist_ok=True)
    np.savez_compressed(
        out_npz,
        w1=sd['c1.weight'], b1=sd['c1.bias'],
        w2=sd['c2.weight'], b2=sd['c2.bias'],
        w3=sd['c3.weight'], b3=sd['c3.bias'],
    )
    print('Saved EmbroiderySegNet weights ->', out_npz)


if __name__ == '__main__':
    train_kaggle()
