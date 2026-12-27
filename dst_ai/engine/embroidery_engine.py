# -*- coding: utf-8 -*-
"""
محرك التطريز: يحوّل الأشكال (مضلعات) إلى غرز ويكتب ملف DST (Tajima).
كل الوحدات بالمليمتر داخلياً، والمحور Y للأعلى.
يعمل بدون إنترنت ولا يحتاج إلا numpy (و pyembroidery اختياري للتصدير لصيغ أخرى).
"""
import math
import struct
import zlib

import numpy as np


# ----------------------------------------------------------------------------
# أدوات هندسية
# ----------------------------------------------------------------------------
def rotate(p, ang):
    c, s = math.cos(ang), math.sin(ang)
    return (p[0] * c - p[1] * s, p[0] * s + p[1] * c)


def dist(a, b):
    return math.hypot(a[0] - b[0], a[1] - b[1])


def resample(path, step, closed=True):
    """نقاط متساوية التباعد على طول المسار."""
    pts = list(path)
    if closed and pts and pts[0] != pts[-1]:
        pts = pts + [pts[0]]
    if len(pts) < 2:
        return pts
    out = [pts[0]]
    carry = 0.0
    for a, b in zip(pts, pts[1:]):
        seg = dist(a, b)
        if seg < 1e-9:
            continue
        t = step - carry
        while t <= seg:
            out.append((a[0] + (b[0] - a[0]) * t / seg, a[1] + (b[1] - a[1]) * t / seg))
            t += step
        carry = seg - (t - step)
    if dist(out[-1], pts[-1]) > step * 0.3:
        out.append(pts[-1])
    return out


def rings_bbox(rings):
    xs = [p[0] for r in rings for p in r]
    ys = [p[1] for r in rings for p in r]
    return min(xs), min(ys), max(xs), max(ys)


def ring_area(rings):
    """المساحة مع احترام الثقوب (اتجاه الحلقة)."""
    total = 0.0
    for r in rings:
        a = 0.0
        for (x1, y1), (x2, y2) in zip(r, r[1:] + r[:1]):
            a += x1 * y2 - x2 * y1
        total += a / 2
    return abs(total)


# ----------------------------------------------------------------------------
# النمط (قائمة الغرز)
# ----------------------------------------------------------------------------
class Pattern:
    """يحفظ الأوامر: ('S',x,y) غرزة، ('J',x,y) قفزة، ('T',) قص، ('C',) تغيير لون، ('E',) نهاية"""

    def __init__(self, travel_max=3.0, max_stitch=7.0):
        self.cmds = []
        self.colors = []
        self.pos = None
        self.travel_max = travel_max
        self._hop_from = None
        self.hop_max = 0.0       # قفزة قصيرة بدون قص (مثل ملفات المكتبة الأصلية)؛ 0 = معطّل
        self.max_stitch = max_stitch
        self.need_tie_in = True
        self.last_dir = (1.0, 0.0)

    # --- أوامر أساسية ---
    def set_color(self, hexcolor):
        if self.colors and self.colors[-1] == hexcolor:
            return
        if self.colors:
            self._tie_off()
            self.cmds.append(('T',))
            self.cmds.append(('C',))
            self.need_tie_in = True
        self.colors.append(hexcolor)

    def _raw(self, kind, x, y):
        if self.pos is not None and kind == 'S':
            dx, dy = x - self.pos[0], y - self.pos[1]
            d = math.hypot(dx, dy)
            if d > 1e-6:
                self.last_dir = (dx / d, dy / d)
        self.cmds.append((kind, x, y))
        self.pos = (x, y)

    def _tie_in(self, target):
        if self.pos is None:
            return
        d = dist(self.pos, target)
        if d < 1e-6:
            u = (1.0, 0.0)
        else:
            u = ((target[0] - self.pos[0]) / d, (target[1] - self.pos[1]) / d)
        x, y = self.pos
        self._raw('S', x + u[0] * 0.5, y + u[1] * 0.5)
        self._raw('S', x, y)
        self._raw('S', x + u[0] * 0.5, y + u[1] * 0.5)
        self._raw('S', x, y)
        self.need_tie_in = False

    def _tie_off(self):
        if self.pos is None or self.need_tie_in:
            return
        x, y = self.pos
        u = self.last_dir
        self._raw('S', x - u[0] * 0.5, y - u[1] * 0.5)
        self._raw('S', x, y)
        self._raw('S', x - u[0] * 0.5, y - u[1] * 0.5)
        self._raw('S', x, y)

    def move_to(self, x, y, allow_travel=True):
        """الانتقال لنقطة: بغرز قصيرة إن كانت قريبة، وإلا قص + قفزة."""
        if self.pos is None:
            self.cmds.append(('J', x, y))
            self.pos = (x, y)
            self.need_tie_in = True
            return
        d = dist(self.pos, (x, y))
        if d < 0.05:
            return
        if allow_travel and d <= self.travel_max and not self.need_tie_in:
            self.stitch(x, y)
            return
        # قفزات متتالية بلا غرز بينها تُحسب من أول نقطة (الماكينة ترى خيطاً واحداً معلّقاً)
        origin = self._hop_from if (self.cmds and self.cmds[-1][0] == 'J' and self._hop_from) else self.pos
        if dist(origin, (x, y)) <= self.hop_max and not self.need_tie_in:
            # قفزة قصيرة بدون قص: الخيط يبقى متصلاً (مبدأ الفتلة: مسار واحد)
            if self.cmds and self.cmds[-1][0] == 'J':
                self.cmds[-1] = ('J', x, y)        # ندمج القفزتين (لا 3 قفزات متتالية = قص غير مقصود)
            else:
                self._hop_from = self.pos
                self.cmds.append(('J', x, y))
            # الإبرة لا تنزل عند نهاية القفزة في DST: غرزة بطول صفر تثبّت الخيط هنا فلا يطول الخيط المعلّق
            self.cmds.append(('S', x, y))
            self.pos = (x, y)
            return
        self._hop_from = None
        if not self.need_tie_in:
            self._tie_off()
            self.cmds.append(('T',))
        self.cmds.append(('J', x, y))
        self.pos = (x, y)
        self.need_tie_in = True

    def stitch(self, x, y):
        if self.pos is None:
            self.move_to(x, y)
            return
        if self.need_tie_in:
            self._tie_in((x, y))
        d = dist(self.pos, (x, y))
        if d < 0.05:
            return
        n = max(1, int(math.ceil(d / self.max_stitch)))
        x0, y0 = self.pos
        for i in range(1, n + 1):
            self._raw('S', x0 + (x - x0) * i / n, y0 + (y - y0) * i / n)

    def finish(self):
        self._tie_off()
        if not self.cmds or self.cmds[-1][0] != 'E':
            self.cmds.append(('T',))
            self.cmds.append(('E',))

    # --- معلومات ---
    def stitch_count(self):
        return int((cmd_arrays(self)[0] == 0).sum())

    def bounds(self):
        K, X, Y = cmd_arrays(self)
        mv = K <= 1
        if not mv.any():
            return 0, 0, 0, 0
        return float(X[mv].min()), float(Y[mv].min()), float(X[mv].max()), float(Y[mv].max())

    def blocks(self):
        """قائمة (لون، [قائمة مسارات غرز متصلة]) للعرض."""
        out = []
        ci = 0
        cur = []
        run = []
        last = None
        for c in self.cmds:
            k = c[0]
            if k == 'S':
                if not run and last is not None:
                    run.append(last)
                run.append((c[1], c[2]))
                last = (c[1], c[2])
            elif k == 'J':
                if len(run) > 1:
                    cur.append(run)
                run = []
                last = (c[1], c[2])
            elif k in 'CE':
                if len(run) > 1:
                    cur.append(run)
                run = []
                out.append((self.colors[ci] if ci < len(self.colors) else '#000000', cur))
                cur = []
                if k == 'C':
                    ci += 1
        return out


# ----------------------------------------------------------------------------
# التعبئة (Tatami fill) بطريقة الخطوط الماسحة مع قاعدة non-zero
# ----------------------------------------------------------------------------
def scan_segments(rings, angle_deg, spacing, min_len=0.6):
    a = math.radians(angle_deg)
    edges = []
    for r in rings:
        rr = [rotate(p, -a) for p in r]
        for p, q in zip(rr, rr[1:] + rr[:1]):
            if abs(p[1] - q[1]) > 1e-9:
                edges.append((p[0], p[1], q[0], q[1]))
    if not edges:
        return []
    E = np.array(edges)
    x1, y1, x2, y2 = E[:, 0], E[:, 1], E[:, 2], E[:, 3]
    w = np.where(y2 > y1, 1, -1)
    ylo, yhi = np.minimum(y1, y2), np.maximum(y1, y2)
    miny, maxy = ylo.min(), yhi.max()
    segs = []
    row = 0
    y = miny + spacing / 2
    while y < maxy:
        m = (ylo <= y) & (y < yhi)
        if m.any():
            xs = x1[m] + (y - y1[m]) * (x2[m] - x1[m]) / (y2[m] - y1[m])
            ws = w[m]
            order = np.argsort(xs)
            wind = 0
            start = None
            for i in order:
                prev = wind
                wind += ws[i]
                if prev == 0 and wind != 0:
                    start = xs[i]
                elif prev != 0 and wind == 0 and start is not None:
                    if xs[i] - start >= min_len:
                        segs.append((row, y, float(start), float(xs[i])))
        row += 1
        y += spacing
    return segs


def order_segments(segs, start_xy, angle_deg):
    """ترتيب المقاطع لتقليل القفزات (أقرب جار مع تفضيل الصفوف المجاورة)."""
    if not segs:
        return []
    a = math.radians(angle_deg)
    sp = rotate(start_xy, -a) if start_xy else (segs[0][2], segs[0][1])
    by_row = {}
    for i, s in enumerate(segs):
        by_row.setdefault(s[0], set()).add(i)
    remaining = set(range(len(segs)))
    out = []
    cur = sp
    cur_row = None
    while remaining:
        best = None
        cand = []
        if cur_row is not None:
            for r in (cur_row - 1, cur_row + 1, cur_row):
                cand.extend(by_row.get(r, ()))
        pools = [cand, remaining] if cand else [remaining]
        for pool in pools:
            for i in pool:
                _, y, xa, xb = segs[i]
                da = (xa - cur[0]) ** 2 + (y - cur[1]) ** 2
                db = (xb - cur[0]) ** 2 + (y - cur[1]) ** 2
                if best is None or da < best[0]:
                    best = (da, i, False)
                if db < best[0]:
                    best = (db, i, True)
            if best is not None and best[0] <= 9.0:  # أقل من 3 مم
                break
        _, i, rev = best
        remaining.discard(i)
        by_row[segs[i][0]].discard(i)
        row, y, xa, xb = segs[i]
        if rev:
            xa, xb = xb, xa
        out.append((row, y, xa, xb))
        cur = (xb, y)
        cur_row = row
    return out


def emit_segments(pat, segs, angle_deg, stitch_len, inset=0.0, stagger=True, pull=0.0):
    a = math.radians(angle_deg)
    start = None
    if pat.pos is not None:
        start = pat.pos
    for row, y, xa, xb in order_segments(segs, start, angle_deg):
        if pull:   # تعويض الشد: نطيل كل صف قليلاً من الطرفين (Wilcom: push/pull compensation)
            d = 1 if xb > xa else -1
            xa, xb = xa - d * pull, xb + d * pull
        if inset:
            d = 1 if xb > xa else -1
            if abs(xb - xa) <= 2 * inset + 0.5:
                continue
            xa, xb = xa + d * inset, xb - d * inset
        pts = [xa]
        lo, hi = min(xa, xb), max(xa, xb)
        off = (row % 3) * stitch_len / 3 if stagger else 0
        k = math.floor((lo - off) / stitch_len) + 1
        grid = []
        g = k * stitch_len + off
        while g < hi:
            if g - lo > 0.6 and hi - g > 0.6:
                grid.append(g)
            g += stitch_len
        if xb < xa:
            grid.reverse()
        pts += grid + [xb]
        first = rotate((pts[0], y), a)
        pat.move_to(*first)
        for x in pts[1:]:
            pat.stitch(*rotate((x, y), a))


def fill_rings(pat, rings, angle=45, spacing=0.4, stitch_len=3.5, underlay=True, pull=0.0):
    """underlay: False | True/'normal' | 'light' | 'heavy'"""
    area = ring_area(rings)
    if underlay and area > 30:
        if underlay == 'heavy':   # حافة + تعبئة متقاطعة (للقطيفة والقماش المطاطي)
            for r in rings:
                edge = _inset_ring(r, 0.6)
                if edge:
                    run_ring(pat, edge, stitch_len=2.0, triple=False)
            us = scan_segments(rings, angle + 90, 1.6, min_len=1.5)
            emit_segments(pat, us, angle + 90, 3.0, inset=0.5, stagger=False)
        elif underlay != 'light' or area > 200:
            us = scan_segments(rings, angle + 90, 2.0, min_len=1.5)
            emit_segments(pat, us, angle + 90, 3.0, inset=0.5, stagger=False)
    segs = scan_segments(rings, angle, spacing)
    emit_segments(pat, segs, angle, stitch_len, pull=pull)


def _inset_ring(ring, d):
    """إزاحة بسيطة للداخل (للبطانة) — نحرك كل نقطة نحو المركز بمسافة d."""
    if len(ring) < 3:
        return None
    cx = sum(p[0] for p in ring) / len(ring)
    cy = sum(p[1] for p in ring) / len(ring)
    out = []
    for x, y in ring:
        L = math.hypot(x - cx, y - cy)
        if L <= d * 2:
            return None
        out.append((x - (x - cx) / L * d, y - (y - cy) / L * d))
    return out


# ----------------------------------------------------------------------------
# الحواف: ساتان أو غرزة جري
# ----------------------------------------------------------------------------
def satin_ring(pat, ring, width=2.0, density=0.4):
    # طبقة سفلية: جري على الخط
    base = resample(ring, 2.0, closed=True)
    pat.move_to(*base[0])
    for p in base[1:]:
        pat.stitch(*p)
    pts = resample(ring, density, closed=True)
    n = len(pts)
    if n < 3:
        return
    for i in range(n):
        p0 = pts[i - 1]
        p1 = pts[(i + 1) % n]
        tx, ty = p1[0] - p0[0], p1[1] - p0[1]
        L = math.hypot(tx, ty) or 1
        nx, ny = -ty / L, tx / L
        side = 1 if i % 2 == 0 else -1
        x = pts[i][0] + nx * side * width / 2
        y = pts[i][1] + ny * side * width / 2
        if i == 0:
            pat.move_to(x, y)
        else:
            pat.stitch(x, y)


def run_ring(pat, ring, stitch_len=2.5, triple=True):
    pts = resample(ring, stitch_len, closed=True)
    pat.move_to(*pts[0])
    seq = pts[1:]
    if triple:
        seq = pts[1:] + pts[-2::-1] + pts[1:]
    for p in seq:
        pat.stitch(*p)


# ----------------------------------------------------------------------------
# كتابة DST
# ----------------------------------------------------------------------------
_XBITS = {1: (0, 0x01, 0x02), 9: (0, 0x04, 0x08), 3: (1, 0x01, 0x02), 27: (1, 0x04, 0x08), 81: (2, 0x04, 0x08)}
_YBITS = {1: (0, 0x80, 0x40), 9: (0, 0x20, 0x10), 3: (1, 0x80, 0x40), 27: (1, 0x20, 0x10), 81: (2, 0x20, 0x10)}


def _encode(dx, dy, flag=0):
    b = [0, 0, 0x03]
    for val, table in ((dx, _XBITS), (dy, _YBITS)):
        v = val
        for wgt in (81, 27, 9, 3, 1):
            if v > wgt / 2:
                idx, pos, _ = table[wgt]
                b[idx] |= pos
                v -= wgt
            elif v < -wgt / 2:
                idx, _, neg = table[wgt]
                b[idx] |= neg
                v += wgt
        assert v == 0, (dx, dy)
    b[2] |= flag
    return bytes(b)


def to_units(pat):
    """تحويل الأوامر لوحدات 0.1 مم مع توسيط التصميم على (0,0)."""
    x0, y0, x1, y1 = pat.bounds()
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    out = []
    for c in pat.cmds:
        if c[0] in 'SJ':
            out.append((c[0], int(round((c[1] - cx) * 10)), int(round((c[2] - cy) * 10))))
        else:
            out.append((c[0],))
    return out


_TABLE = None


def _enc_table():
    """جدول ترميز جاهز لكل (dx, dy) في [-121, 121] — أسرع بمئات المرات من الترميز غرزة بغرزة."""
    global _TABLE
    if _TABLE is None:
        t = np.zeros((243, 243, 3), np.uint8)
        for dx in range(-121, 122):
            for dy in range(-121, 122):
                t[dx + 121, dy + 121] = np.frombuffer(_encode(dx, dy), np.uint8)
        _TABLE = t
    return _TABLE


def cmd_arrays(pat):
    """تحويل الأوامر إلى مصفوفات numpy (نوع، x، y) — مرة واحدة لكل نمط (مخزنة)."""
    key = (id(pat.cmds), len(pat.cmds))
    if getattr(pat, '_arr_key', None) == key:
        return pat._arr
    code = {'S': 0, 'J': 1, 'T': 2, 'C': 3, 'E': 4}
    n = len(pat.cmds)
    K = np.fromiter((code[c[0]] for c in pat.cmds), np.int8, n)
    X = np.fromiter((c[1] if len(c) > 1 else np.nan for c in pat.cmds), float, n)
    Y = np.fromiter((c[2] if len(c) > 1 else np.nan for c in pat.cmds), float, n)
    pat._arr, pat._arr_key = (K, X, Y), key
    return pat._arr


def _drop_rounded_short(K, X, Y, cx, cy, min_units=3):
    """DST يخزّن الإحداثيات بخطوات 0.1 مم: غرزة 0.31 مم قد تصبح 0.2 مم بعد التقريب.
    نحذف كل غرزة (بعد غرزة) يصبح طولها المقرَّب بين 0 و 0.3 مم، ونكرر لأن الحذف يغيّر الغرزة التالية."""
    keep = np.ones(len(K), bool)
    st = np.where(K == 0)[0]
    if len(st) < 2:
        return K, X, Y
    ux = np.round((X - cx) * 10)
    uy = np.round((Y - cy) * 10)
    for _ in range(20):
        mv = np.where(keep & (K <= 1))[0]
        prev = np.concatenate([[-1], mv[:-1]])
        both = (K[mv] == 0) & (prev >= 0)
        both[both] = K[prev[both]] == 0
        d = np.hypot(ux[mv] - ux[np.maximum(prev, 0)], uy[mv] - uy[np.maximum(prev, 0)])
        bad = both & (d > 0) & (d < min_units)
        if not bad.any():
            break
        # لا نحذف غرزتين متتاليتين في نفس الدورة (حذف الأولى قد يكفي للثانية)
        b = np.where(bad)[0]
        b = b[np.concatenate([[True], np.diff(b) > 1])]
        keep[mv[b]] = False
    if keep.all():
        return K, X, Y
    return K[keep], X[keep], Y[keep]


def write_dst(pat, path, label='DESIGN'):
    """كاتب DST سريع (numpy): يتحمل ملايين الغرز."""
    K, X, Y = cmd_arrays(pat)
    end = np.where(K == 4)[0]
    if len(end):
        K, X, Y = K[:end[0]], X[:end[0]], Y[:end[0]]
    x0, y0, x1, y1 = pat.bounds()
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    K, X, Y = _drop_rounded_short(K, X, Y, cx, cy)
    # ملف يبدأ بغرزة بعيدة عن مركز التصميم (ملفات مقروءة من DST غير موسّط): الانتقال من المركز
    # إلى البداية يجب أن يكون قفزات، وإلا قُسّم إلى غرز حقيقية طويلة تُخاط عبر القماش.
    first = np.where(K <= 1)[0]
    if len(first):
        f = first[0]
        if K[f] == 0 and max(abs(X[f] - cx), abs(Y[f] - cy)) * 10 > 121:
            K, X, Y = np.insert(K, f, 1), np.insert(X, f, X[f]), np.insert(Y, f, Y[f])
    mv = K <= 1
    UX = np.where(mv, np.round((X - cx) * 10), 0).astype(np.int64)
    UY = np.where(mv, np.round((Y - cy) * 10), 0).astype(np.int64)
    # الموضع السابق لكل حركة
    idx = np.where(mv)[0]
    px = np.zeros(len(K), np.int64)
    py = np.zeros(len(K), np.int64)
    if len(idx):
        prevx = np.concatenate([[0], UX[idx][:-1]])
        prevy = np.concatenate([[0], UY[idx][:-1]])
        px[idx], py[idx] = prevx, prevy
    DX, DY = UX - px, UY - py
    nsplit = np.where(mv, np.maximum(1, np.ceil(np.maximum(np.abs(DX), np.abs(DY)) / 121.0)), 0).astype(np.int64)
    nsplit[K == 2] = 3
    nsplit[K == 3] = 1
    tot = int(nsplit.sum())
    rdx = np.zeros(tot, np.int64)
    rdy = np.zeros(tot, np.int64)
    rfl = np.zeros(tot, np.uint8)
    start = np.cumsum(nsplit) - nsplit
    simple = mv & (nsplit == 1)
    rdx[start[simple]], rdy[start[simple]] = DX[simple], DY[simple]
    rfl[start[simple & (K == 1)]] = 0x80
    for i in np.where(~simple & (nsplit > 0))[0]:      # حالات نادرة: قفزات طويلة، قص، تغيير لون
        o = start[i]
        if K[i] == 2:
            rdx[o:o + 3], rdy[o:o + 3], rfl[o:o + 3] = (2, -4, 2), (2, -4, 2), 0x80
        elif K[i] == 3:
            rfl[o] = 0xC0
        else:
            n = nsplit[i]
            sx = px[i] + np.round(DX[i] * np.arange(n + 1) / n).astype(np.int64)
            sy = py[i] + np.round(DY[i] * np.arange(n + 1) / n).astype(np.int64)
            rdx[o:o + n], rdy[o:o + n] = np.diff(sx), np.diff(sy)
            rfl[o:o + n] = 0x80 if K[i] == 1 else 0
    rec = _enc_table()[rdx + 121, rdy + 121].copy()
    rec[:, 2] |= rfl
    recs = rec.tobytes() + b'\x00\x00\xF3'
    count = tot + 1
    colors = int((K == 3).sum())
    ax = int(UX[idx[-1]]) if len(idx) else 0
    ay = int(UY[idx[-1]]) if len(idx) else 0
    maxx, minx = (int(UX[idx].max()), int(UX[idx].min())) if len(idx) else (0, 0)
    maxy, miny = (int(UY[idx].max()), int(UY[idx].min())) if len(idx) else (0, 0)
    if count > 9999999:
        raise ValueError('DST يتحمل حتى 9,999,999 سجل — قسّم التصميم.')

    lab = ''.join(ch for ch in label.upper() if ch.isascii() and (ch.isalnum() or ch in ' _-'))[:16] or 'DESIGN'
    sx_ = lambda v: ('+' if v >= 0 else '-') + '%5d' % abs(v)
    head = (
        'LA:%-16s\r' % lab +
        'ST:%7d\r' % count +
        'CO:%3d\r' % colors +
        '+X:%5d\r' % max(maxx, 0) +
        '-X:%5d\r' % max(-minx, 0) +
        '+Y:%5d\r' % max(maxy, 0) +
        '-Y:%5d\r' % max(-miny, 0) +
        'AX:%s\r' % sx_(ax) +
        'AY:%s\r' % sx_(ay) +
        'MX:+    0\r' +
        'MY:+    0\r' +
        'PD:******\r'
    ).encode('ascii') + b'\x1a'
    head = head.ljust(512, b' ')
    with open(path, 'wb') as f:
        f.write(head)
        f.write(recs)
    return count, colors


def read_dst_fast(path, palette=None):
    """قارئ DST سريع (numpy) — ملايين الغرز في ثوانٍ. يعيد Pattern."""
    data = np.fromfile(path, np.uint8)[512:]
    data = data[:len(data) // 3 * 3].reshape(-1, 3)
    b2 = data[:, 2]
    end = np.where((b2 & 0xF3) == 0xF3)[0]
    if len(end):
        data, b2 = data[:end[0]], b2[:end[0]]
    dx = np.zeros(len(data), np.int64)
    dy = np.zeros(len(data), np.int64)
    for acc, table in ((dx, _XBITS), (dy, _YBITS)):
        for wgt, (idx, pos, neg) in table.items():
            col = data[:, idx]
            acc += wgt * ((col & pos) > 0).astype(np.int64) - wgt * ((col & neg) > 0).astype(np.int64)
    color = (b2 & 0xC3) == 0xC3
    jump = ((b2 & 0x80) > 0) & ~color
    x = np.cumsum(dx) / 10.0
    y = np.cumsum(dy) / 10.0
    pal = palette or ['#c9a227', '#b91c1c', '#1d4ed8', '#15803d', '#7e22ce', '#111111', '#ea580c', '#0f766e']
    p = Pattern()
    kinds = np.where(color, 'C', np.where(jump, 'J', 'S'))
    cmds = [('C',) if k == 'C' else (str(k), float(a), float(b)) for k, a, b in zip(kinds.tolist(), x.tolist(), y.tolist())]
    cmds.append(('E',))
    p.cmds = cmds
    p.colors = [pal[i % len(pal)] for i in range(int(color.sum()) + 1)]
    return p


def write_other_format(pat, path):
    """تصدير PES / JEF / EXP / VP3 ... عبر pyembroidery إن وُجدت."""
    import pyembroidery as pe
    ep = pe.EmbPattern()
    for c in pat.colors:
        ep.add_thread(pe.EmbThread(c))
    for c in to_units(pat):
        k = c[0]
        if k == 'S':
            ep.add_stitch_absolute(pe.STITCH, c[1], -c[2])
        elif k == 'J':
            ep.add_stitch_absolute(pe.JUMP, c[1], -c[2])
        elif k == 'T':
            ep.trim()
        elif k == 'C':
            ep.color_change()
        elif k == 'E':
            break
    ep.end()
    pe.write(ep, path)


# ----------------------------------------------------------------------------
# معاينة PNG بدون مكتبات صور
# ----------------------------------------------------------------------------
def _hex(c):
    c = c.lstrip('#')
    return tuple(int(c[i:i + 2], 16) for i in (0, 2, 4))


def segment_arrays(pat):
    """كل الغرز كمقاطع (A→B) مع رقم اللون، بترتيب التطريز — مصفوفات numpy."""
    K, X, Y = cmd_arrays(pat)
    key = ('seg', id(pat.cmds), len(pat.cmds))
    if getattr(pat, '_seg_key', None) == key:
        return pat._seg
    ci = np.cumsum(K == 3)
    mv = np.where((K <= 1))[0]
    a, b = mv[:-1], mv[1:]
    ok = (K[b] == 0) & (ci[a] == ci[b])        # غرزة حقيقية: الهدف S وبنفس اللون
    # قص بين النقطتين يلغي المقطع
    cut = np.cumsum((K == 2) | (K == 3))
    ok &= cut[a] == cut[b]
    a, b = a[ok], b[ok]
    A = np.column_stack([X[a], Y[a]])
    B = np.column_stack([X[b], Y[b]])
    pat._seg, pat._seg_key = (A, B, ci[b]), key
    return pat._seg


def rasterize(pat, W, H, scale, ox, oy, upto=None, bg=(232, 226, 214), width=1):
    """رسم سريع (numpy) لأي عدد من الغرز في صورة W×H. الإحداثيات: px = ox + x*s ، py = oy - y*s"""
    img = np.empty((H, W, 3), np.uint8)
    img[:] = bg
    A, B, C = segment_arrays(pat)
    if upto is not None:
        A, B, C = A[:upto], B[:upto], C[:upto]
    if not len(A):
        return img
    pal = np.array([_hex(c) for c in (pat.colors or ['#000000'])] + [(0, 0, 0)], np.uint8)
    C = np.minimum(C, len(pal) - 2)
    ax, ay = ox + A[:, 0] * scale, oy - A[:, 1] * scale
    bx, by = ox + B[:, 0] * scale, oy - B[:, 1] * scale
    L = np.hypot(bx - ax, by - ay)
    n = np.clip(np.ceil(L * 1.5), 1, 2000).astype(np.int64)
    budget = 60_000_000
    if n.sum() > budget:
        n = np.maximum(1, (n * budget / n.sum()).astype(np.int64))
    tot = int(n.sum())
    for lo in range(0, len(n), 2_000_000):            # على دفعات لتوفير الذاكرة
        sl = slice(lo, lo + 2_000_000)
        nn = n[sl]
        idx = np.repeat(np.arange(len(nn)), nn) + lo
        t = (np.arange(int(nn.sum())) - np.repeat(np.cumsum(nn) - nn, nn)) / np.repeat(nn, nn)
        xs = (ax[idx] + (bx[idx] - ax[idx]) * t).astype(np.int64)
        ys = (ay[idx] + (by[idx] - ay[idx]) * t).astype(np.int64)
        ok = (xs >= 0) & (xs < W - 1) & (ys >= 0) & (ys < H - 1)
        xs, ys, cc = xs[ok], ys[ok], C[idx[ok]]
        col = pal[cc]
        img[ys + 1, xs] = (col * 0.7).astype(np.uint8)
        img[ys, xs] = col
        if width > 1:
            img[ys, xs + 1] = col
    return img


def jump_arrays(pat):
    """مصفوفات القفزات (A→B) بالمليمتر للعرض البصري."""
    K, X, Y = cmd_arrays(pat)
    mv = np.where(K <= 1)[0]
    if len(mv) < 2:
        empty = np.zeros((0, 2), float)
        return empty, empty
    a, b = mv[:-1], mv[1:]
    jmp = K[b] == 1
    if not jmp.any():
        empty = np.zeros((0, 2), float)
        return empty, empty
    a, b = a[jmp], b[jmp]
    return np.column_stack([X[a], Y[a]]), np.column_stack([X[b], Y[b]])


def rasterize_trueview(pat, W, H, scale, ox, oy, upto=None, bg=(43, 21, 32), show_jumps=False, hoop_mm=None):
    """معاينة ثلاثية الأبعاد (TrueView): نسيج قماش + ظل خيط + لمعان الحرير + قفزات وإطار الطارة اختيارياً."""
    img = np.empty((H, W, 3), np.uint8)
    yy = np.arange(H, dtype=np.int16)[:, None]
    xx = np.arange(W, dtype=np.int16)[None, :]
    weave = ((((xx ^ yy) & 1) * 4 - 2) + ((yy % 3 == 0).astype(np.int16) * 2 - 1))[:, :, None]
    img[:] = np.clip(np.asarray(bg, np.int16)[None, None, :] + weave, 0, 255).astype(np.uint8)

    if show_jumps:
        JA, JB = jump_arrays(pat)
        if len(JA):
            jax, jay = ox + JA[:, 0] * scale, oy - JA[:, 1] * scale
            jbx, jby = ox + JB[:, 0] * scale, oy - JB[:, 1] * scale
            jL = np.hypot(jbx - jax, jby - jay)
            jn = np.clip(np.ceil(jL), 2, 1200).astype(np.int64)
            jidx = np.repeat(np.arange(len(jn)), jn)
            jt = (np.arange(int(jn.sum())) - np.repeat(np.cumsum(jn) - jn, jn)) / np.repeat(jn, jn)
            keep = (np.arange(len(jidx)) % 5) < 2
            jxs = (jax[jidx[keep]] + (jbx[jidx[keep]] - jax[jidx[keep]]) * jt[keep]).astype(np.int64)
            jys = (jay[jidx[keep]] + (jby[jidx[keep]] - jay[jidx[keep]]) * jt[keep]).astype(np.int64)
            jok = (jxs >= 0) & (jxs < W) & (jys >= 0) & (jys < H)
            img[jys[jok], jxs[jok]] = (180, 190, 205)

    A, B, C = segment_arrays(pat)
    if upto is not None:
        A, B, C = A[:upto], B[:upto], C[:upto]
    if len(A):
        pal = np.array([_hex(c) for c in (pat.colors or ['#000000'])] + [(0, 0, 0)], np.uint8)
        C = np.minimum(C, len(pal) - 2)
        ax, ay = ox + A[:, 0] * scale, oy - A[:, 1] * scale
        bx, by = ox + B[:, 0] * scale, oy - B[:, 1] * scale
        L = np.hypot(bx - ax, by - ay)
        n = np.clip(np.ceil(L * 1.6), 1, 2000).astype(np.int64)
        budget = 45_000_000
        if n.sum() > budget:
            n = np.maximum(1, (n * budget / n.sum()).astype(np.int64))
        w = max(1, min(3, int(round(scale * 0.42))))
        for lo in range(0, len(n), 1_500_000):
            sl = slice(lo, lo + 1_500_000)
            nn = n[sl]
            idx = np.repeat(np.arange(len(nn)), nn) + lo
            t = (np.arange(int(nn.sum())) - np.repeat(np.cumsum(nn) - nn, nn)) / np.repeat(nn, nn)
            xs = (ax[idx] + (bx[idx] - ax[idx]) * t).astype(np.int64)
            ys = (ay[idx] + (by[idx] - ay[idx]) * t).astype(np.int64)
            ok = (xs >= 1) & (xs < W - 2) & (ys >= 1) & (ys < H - 3)
            xs, ys, cc = xs[ok], ys[ok], C[idx[ok]]
            col = pal[cc]
            sh = (col * 0.30).astype(np.uint8)
            hi = np.minimum(255, col.astype(np.int16) * 5 // 4 + 38).astype(np.uint8)
            img[ys + 2, xs + 1] = sh
            img[ys + 1, xs + 1] = sh
            img[ys, xs] = col
            if w >= 2:
                img[ys + 1, xs] = col
                img[ys, xs + 1] = col
            if w >= 3:
                img[ys - 1, xs] = col
                img[ys, xs - 1] = col
            img[ys, xs] = hi

    if hoop_mm is not None:
        hw, hh = hoop_mm
        x0, y0, x1, y1 = pat.bounds()
        cx, cy = (x0 + x1) / 2.0, (y0 + y1) / 2.0
        fits = (x1 - x0 <= hw + 0.5 and y1 - y0 <= hh + 0.5) or (x1 - x0 <= hh + 0.5 and y1 - y0 <= hw + 0.5)
        hcol = np.array([220, 185, 65] if fits else [225, 55, 65], np.uint8)
        rx0 = max(0, min(W - 1, int(round(ox + (cx - hw / 2.0) * scale))))
        rx1 = max(0, min(W - 1, int(round(ox + (cx + hw / 2.0) * scale))))
        ry0 = max(0, min(H - 1, int(round(oy - (cy + hh / 2.0) * scale))))
        ry1 = max(0, min(H - 1, int(round(oy - (cy - hh / 2.0) * scale))))
        if rx1 > rx0 + 2 and ry1 > ry0 + 2:
            img[ry0:ry0 + 2, rx0:rx1 + 1] = hcol
            img[ry1 - 1:ry1 + 1, rx0:rx1 + 1] = hcol
            img[ry0:ry1 + 1, rx0:rx0 + 2] = hcol
            img[ry0:ry1 + 1, rx1 - 1:rx1 + 1] = hcol
    return img


def rasterize_heatmap(pat, W, H, scale, ox, oy, bg=(30, 18, 26)):
    """خريطة كثافة الغرز (1×1 مم): أزرق=آمن (1–3)، ذهبي=كثيف (4–6)، أحمر=بؤرة تكدّس (>=7 غرز/مم²)."""
    img = np.empty((H, W, 3), np.uint8)
    img[:] = bg
    K, X, Y = cmd_arrays(pat)
    st = K == 0
    if not st.any():
        return img
    sx, sy = X[st], Y[st]
    ix = np.floor(sx).astype(np.int64)
    iy = np.floor(sy).astype(np.int64)
    ix0, iy0 = int(ix.min()), int(iy.min())
    gw = max(1, int(ix.max()) - ix0 + 1)
    gh = max(1, int(iy.max()) - iy0 + 1)
    grid = np.zeros((gh, gw), np.int32)
    np.add.at(grid, (iy - iy0, ix - ix0), 1)
    cell_cnt = grid[iy - iy0, ix - ix0]

    px = np.clip(np.round(ox + sx * scale).astype(np.int64), 1, W - 2)
    py = np.clip(np.round(oy - sy * scale).astype(np.int64), 1, H - 2)
    col = np.empty((len(cell_cnt), 3), np.uint8)
    col[:] = (56, 189, 248)                      # سماوي آمن (1-3)
    m_med = (cell_cnt >= 4) & (cell_cnt <= 6)
    m_hot = cell_cnt >= 7
    col[m_med] = (245, 180, 40)                  # ذهبي كثيف (4-6)
    col[m_hot] = (239, 48, 56)                   # أحمر خطر (>=7)
    r = max(1, min(2, int(round(scale * 0.45))))
    for dy in range(-r, r + 1):
        for dx in range(-r, r + 1):
            img[py + dy, px + dx] = col
    return img


def png_bytes(img):
    H, W = img.shape[:2]
    raw = np.concatenate([np.zeros((H, 1), np.uint8), img.reshape(H, -1)], axis=1).tobytes()

    def chunk(t, d):
        c = struct.pack('>I', len(d)) + t + d
        return c + struct.pack('>I', zlib.crc32(t + d) & 0xffffffff)
    return b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', W, H, 8, 2, 0, 0, 0)) \
        + chunk(b'IDAT', zlib.compress(raw, 6)) + chunk(b'IEND', b'')


def render_png(pat, path, px_per_mm=6, bg=None, max_px=6000):
    bg = bg or (_hex(pat.bg) if getattr(pat, 'bg', None) else (232, 226, 214))
    x0, y0, x1, y1 = pat.bounds()
    m = 4
    px_per_mm = min(px_per_mm, max_px / max(x1 - x0 + 2 * m, y1 - y0 + 2 * m))
    W = int((x1 - x0 + 2 * m) * px_per_mm) + 1
    H = int((y1 - y0 + 2 * m) * px_per_mm) + 1
    img = rasterize(pat, W, H, px_per_mm, (m - x0) * px_per_mm, H - 1 - (m - y0) * px_per_mm, bg=bg, width=2)
    with open(path, 'wb') as f:
        f.write(png_bytes(img))
