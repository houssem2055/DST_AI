# -*- coding: utf-8 -*-
"""
نموذج الذكاء الاصطناعي البصري للتطريز (EmbroideryVisionAI):
  1) مصنّف الألبسة والأساليب البصري (مدرَّب على 13,967 صورة وإطار فيديو و1,055 أسلوباً في models/vision_style_clf.npz)
  2) شبكة عزل وتحسين التطريز من الصور والفيديوهات الضعيفة (EmbroiderySegNet في models/embroidery_vision_ai.npz — NumPy خالص)
"""
import base64
import io
import json
import os
import urllib.request
import numpy as np

MODEL_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', 'models'))
STYLE_CLF_PATH = os.path.join(MODEL_DIR, 'vision_style_clf.npz')
SEG_NET_PATH = os.path.join(MODEL_DIR, 'embroidery_vision_ai.npz')
ONNX_CANDIDATES = [
    os.path.join(MODEL_DIR, 'birefnet.onnx'),
    os.path.join(MODEL_DIR, 'birefnet-general-lite.onnx'),
    os.path.join(MODEL_DIR, 'u2netp.onnx'),
    os.path.join(MODEL_DIR, 'silueta.onnx'),
]
LMSTUDIO = 'http://127.0.0.1:1234'


def _relu(x):
    return np.maximum(x, 0.0)


def _sigmoid(x):
    x = np.clip(x, -30.0, 30.0)
    return 1.0 / (1.0 + np.exp(-x))


def _conv2d_3x3(x, w, b):
    """x: (H, W, Cin), w: (Cout, Cin, 3, 3), b: (Cout,) -> (H, W, Cout)"""
    H, W, Cin = x.shape
    Cout = w.shape[0]
    xp = np.pad(x, ((1, 1), (1, 1), (0, 0)), mode='reflect')
    cols = np.lib.stride_tricks.sliding_window_view(xp, (3, 3), axis=(0, 1))  # (H, W, Cin, 3, 3)
    # cols: (H, W, Cin, 3, 3) -> tensordot with w: (Cout, Cin, 3, 3)
    out = np.tensordot(cols, w, axes=([2, 3, 4], [1, 2, 3])) + b
    return out


class VisionStyleClassifier:
    """مصنّف عصبي (MLP + أقرب أسلوب) مدرَّب على 13,967 صورة وفيديو و1,055 أسلوباً."""

    def __init__(self, path=STYLE_CLF_PATH):
        self.ready = False
        self.path = path
        if os.path.exists(path):
            d = np.load(path, allow_pickle=True)
            self.mean = d['mean'].astype(np.float32)
            self.std = d['std'].astype(np.float32)
            self.w1 = d['w1'].astype(np.float32)
            self.b1 = d['b1'].astype(np.float32)
            self.w2 = d['w2'].astype(np.float32)
            self.b2 = d['b2'].astype(np.float32)
            self.classes = [str(c) for c in d['classes']]
            self.sub_centroids = d['sub_centroids'].astype(np.float32)
            self.sub_names = [str(s) for s in d['sub_names']]
            self.sub_garments = [str(g) for g in d['sub_garments']]
            self.ready = True

    def predict(self, rgb):
        if not self.ready:
            return None
        from PIL import Image
        from training.extract_media_styles import image_features
        vec = image_features(Image.fromarray(np.asarray(rgb, dtype=np.uint8)))
        x = (vec - self.mean) / (self.std + 1e-5)
        h = _relu(x @ self.w1 + self.b1)
        logits = h @ self.w2 + self.b2
        exps = np.exp(logits - logits.max())
        probs = exps / exps.sum()
        best_i = int(np.argmax(probs))
        garment = self.classes[best_i]
        conf = float(probs[best_i])

        # أقرب أسلوب فرعي داخل نفس نوع اللباس (من 1,055 أسلوباً)
        mask = np.array([g == garment for g in self.sub_garments])
        if mask.any():
            cand_vecs = self.sub_centroids[mask]
            cand_names = [n for n, m in zip(self.sub_names, mask) if m]
            dists = np.linalg.norm(cand_vecs - vec[None, :], axis=1)
            substyle = cand_names[int(np.argmin(dists))]
        else:
            substyle = garment
        return {'garment': garment, 'confidence': round(conf, 3), 'substyle': substyle}


class EmbroiderySegNet:
    """شبكة عزل خيوط التطريز: تدعم ONNX (BiRefNet / U2Net) أو أوزان NumPy (embroidery_vision_ai.npz) أو العزل التلقائي."""

    def __init__(self, path=SEG_NET_PATH):
        self.ready = False
        self.backend = 'heuristic'
        self.path = path
        self.session = None
        self.onnx_path = None
        for op in ONNX_CANDIDATES:
            if os.path.exists(op):
                try:
                    import onnxruntime as ort
                    self.session = ort.InferenceSession(op, providers=['CPUExecutionProvider'])
                    self.onnx_path = op
                    self.backend = 'onnx:' + os.path.basename(op)
                    self.ready = True
                    return
                except Exception:
                    pass
        if os.path.exists(path):
            d = np.load(path, allow_pickle=True)
            self.weights = {k: d[k].astype(np.float32) for k in d.files}
            self.backend = 'numpy_segnet'
            self.ready = True

    def segment_embroidery(self, rgb, target_size=256):
        """يعيد (mask_0_1, isolated_rgb) لعزل التطريز فقط."""
        arr = np.asarray(rgb, dtype=np.uint8)
        if self.session is not None:
            from PIL import Image
            H, W = arr.shape[:2]
            inp_meta = self.session.get_inputs()[0]
            ih = inp_meta.shape[2] if isinstance(inp_meta.shape[2], int) else 320
            iw = inp_meta.shape[3] if isinstance(inp_meta.shape[3], int) else 320
            im = np.asarray(Image.fromarray(arr).resize((iw, ih)), dtype=np.float32) / 255.0
            mean = np.array([0.485, 0.456, 0.406], dtype=np.float32)
            std = np.array([0.229, 0.224, 0.225], dtype=np.float32)
            x = ((im - mean) / std).transpose(2, 0, 1)[None, :, :, :]
            out_raw = self.session.run(None, {inp_meta.name: x})[0]
            prob_s = np.squeeze(out_raw)
            if prob_s.min() < 0 or prob_s.max() > 1:
                prob_s = _sigmoid(prob_s)
            prob_img = np.asarray(
                Image.fromarray((np.clip(prob_s, 0, 1) * 255).astype(np.uint8)).resize((W, H), Image.BILINEAR),
                dtype=np.float32,
            ) / 255.0
            mask = prob_img > 0.45
            out = np.full_like(arr, 255)
            out[mask] = arr[mask]
            return prob_img, out
        if not self.ready:
            from dst_ai.design import digitize as DG
            iso = DG.isolate_embroidery_rgb(arr)
            m = (iso.mean(axis=2) < 250).astype(np.float32)
            return m, iso
        from PIL import Image
        H, W = arr.shape[:2]
        small = np.asarray(Image.fromarray(arr).resize((target_size, target_size)), dtype=np.float32) / 255.0
        # 3-layer convolutional residual network
        h = _relu(_conv2d_3x3(small, self.weights['w1'], self.weights['b1']))
        h = _relu(_conv2d_3x3(h, self.weights['w2'], self.weights['b2']))
        prob_small = _sigmoid(_conv2d_3x3(h, self.weights['w3'], self.weights['b3'])[:, :, 0])
        prob_img = np.asarray(
            Image.fromarray((prob_small * 255).astype(np.uint8)).resize((W, H), Image.BILINEAR),
            dtype=np.float32,
        ) / 255.0
        mask = prob_img > 0.45
        out = np.full_like(arr, 255)
        out[mask] = arr[mask]
        return prob_img, out


def vision_llm_backend(timeout=0.6):
    """يكتشف وجود نموذج رؤية (Qwen2.5-VL / VL / Vision) محمّل في LM Studio."""
    try:
        req = urllib.request.Request(LMSTUDIO + '/v1/models')
        ids = [m['id'] for m in json.loads(urllib.request.urlopen(req, timeout=timeout).read()).get('data', [])]
        for mid in ids:
            low = mid.lower()
            if any(k in low for k in ('vl', 'vision', 'llava', 'minicpm-v', 'gemma-3')):
                return mid
    except Exception:
        pass
    return None


def ask_vision_llm(rgb, text='', timeout=45):
    """يرسل الصورة/إطار الفيديو لنموذج Qwen2.5-VL في LM Studio لتحديد اللباس والأسلوب ومربع التطريز."""
    model = vision_llm_backend()
    if not model:
        return None
    from PIL import Image
    im = Image.fromarray(np.asarray(rgb, dtype=np.uint8))
    im.thumbnail((640, 640))
    buf = io.BytesIO()
    im.save(buf, format='JPEG', quality=88)
    b64 = base64.b64encode(buf.getvalue()).decode('ascii')
    prompt = (
        'Analyze this Algerian embroidery garment image. Reply with JSON only: '
        '{"garment":"karakou|kabyle|caftan|fergani|blouza|chedda|annabi|chaoui|gandoura",'
        '"technique":"fetla|majboud|terz|amazigh|modern","is_metallic":true,'
        '"bbox":[x1,y1,x2,y2]} where bbox is 0-1000 normalized around the main embroidery region.'
    )
    if text:
        prompt += f' User note: {text}'
    body = json.dumps({
        'model': model,
        'messages': [{
            'role': 'user',
            'content': [
                {'type': 'text', 'text': prompt},
                {'type': 'image_url', 'image_url': {'url': 'data:image/jpeg;base64,' + b64}},
            ],
        }],
        'temperature': 0,
        'max_tokens': 180,
    }).encode('utf-8')
    try:
        req = urllib.request.Request(LMSTUDIO + '/v1/chat/completions', body, {'Content-Type': 'application/json'})
        raw = json.loads(urllib.request.urlopen(req, timeout=timeout).read())['choices'][0]['message']['content']
        raw = raw[raw.find('{'): raw.rfind('}') + 1]
        out = json.loads(raw)
        if isinstance(out, dict):
            out['model'] = model
            return out
    except Exception:
        pass
    return None


def crop_by_bbox(rgb, bbox):
    """يقص منطقة التطريز من إحداثيات 0..1000 إذا كانت صالحة."""
    if not isinstance(bbox, (list, tuple)) or len(bbox) != 4:
        return rgb
    try:
        H, W = rgb.shape[:2]
        x1, y1, x2, y2 = [float(v) for v in bbox]
        ix1 = max(0, min(W - 10, int(round(x1 / 1000.0 * W))))
        iy1 = max(0, min(H - 10, int(round(y1 / 1000.0 * H))))
        ix2 = max(ix1 + 10, min(W, int(round(x2 / 1000.0 * W))))
        iy2 = max(iy1 + 10, min(H, int(round(y2 / 1000.0 * H))))
        if (ix2 - ix1) >= 40 and (iy2 - iy1) >= 40:
            return rgb[iy1:iy2, ix1:ix2]
    except Exception:
        pass
    return rgb


_STYLE_CLF = None
_SEG_NET = None


def get_style_classifier():
    global _STYLE_CLF
    if _STYLE_CLF is None:
        _STYLE_CLF = VisionStyleClassifier()
    return _STYLE_CLF


def get_seg_net():
    global _SEG_NET
    if _SEG_NET is None:
        _SEG_NET = EmbroiderySegNet()
    return _SEG_NET


def status():
    clf = get_style_classifier()
    seg = get_seg_net()
    return {
        'style_classifier_ready': clf.ready,
        'style_classes': clf.classes if clf.ready else [],
        'total_substyles': len(clf.sub_names) if clf.ready else 0,
        'seg_net_ready': seg.ready,
        'seg_backend': seg.backend,
        'vision_llm': vision_llm_backend(),
    }
