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
        return sum(1 for c in self.cmds if c[0] == 'S')

    def bounds(self):
        pts = [(c[1], c[2]) for c in self.cmds if c[0] in 'SJ']
        if not pts:
            return 0, 0, 0, 0
        xs, ys = zip(*pts)
        return min(xs), min(ys), max(xs), max(ys)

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


def write_dst(pat, path, label='DESIGN'):
    cmds = to_units(pat)
    recs = bytearray()
    count = 0
    colors = 0
    x = y = 0
    minx = miny = maxx = maxy = 0

    def put(dx, dy, flag):
        nonlocal count
        recs.extend(_encode(dx, dy, flag))
        count += 1

    for c in cmds:
        k = c[0]
        if k in 'SJ':
            tx, ty = c[1], c[2]
            dx, dy = tx - x, ty - y
            n = max(1, int(math.ceil(max(abs(dx), abs(dy)) / 121.0)))
            px, py = x, y
            for i in range(1, n + 1):
                nx = x + round(dx * i / n)
                ny = y + round(dy * i / n)
                if nx - px == 0 and ny - py == 0 and k == 'S' and n > 1:
                    continue
                put(nx - px, ny - py, 0x80 if k == 'J' else 0)
                px, py = nx, ny
            x, y = tx, ty
            minx, maxx = min(minx, x), max(maxx, x)
            miny, maxy = min(miny, y), max(maxy, y)
        elif k == 'T':
            put(2, 2, 0x80)
            put(-4, -4, 0x80)
            put(2, 2, 0x80)
        elif k == 'C':
            put(0, 0, 0xC0)
            colors += 1
        elif k == 'E':
            break
    recs.extend(b'\x00\x00\xF3')
    count += 1

    lab = ''.join(ch for ch in label.upper() if ch.isascii() and (ch.isalnum() or ch in ' _-'))[:16] or 'DESIGN'
    sx = lambda v: ('+' if v >= 0 else '-') + '%5d' % abs(v)
    head = (
        'LA:%-16s\r' % lab +
        'ST:%7d\r' % count +
        'CO:%3d\r' % colors +
        '+X:%5d\r' % maxx +
        '-X:%5d\r' % (-minx) +
        '+Y:%5d\r' % maxy +
        '-Y:%5d\r' % (-miny) +
        'AX:%s\r' % sx(x) +
        'AY:%s\r' % sx(y) +
        'MX:+    0\r' +
        'MY:+    0\r' +
        'PD:******\r'
    ).encode('ascii') + b'\x1a'
    head = head.ljust(512, b' ')
    with open(path, 'wb') as f:
        f.write(head)
        f.write(recs)
    return count, colors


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


def render_png(pat, path, px_per_mm=6, bg=(232, 226, 214)):
    x0, y0, x1, y1 = pat.bounds()
    m = 4
    W = int((x1 - x0 + 2 * m) * px_per_mm) + 1
    H = int((y1 - y0 + 2 * m) * px_per_mm) + 1
    img = np.zeros((H, W, 3), np.uint8)
    img[:] = bg
    for color, runs in pat.blocks():
        rgb = np.array(_hex(color), np.uint8)
        shade = (rgb * 0.7).astype(np.uint8)
        for run in runs:
            P = np.array(run)
            for (ax, ay), (bx, by) in zip(P[:-1], P[1:]):
                L = math.hypot(bx - ax, by - ay) * px_per_mm
                n = max(2, int(L * 2))
                t = np.linspace(0, 1, n)
                xs = ((ax + (bx - ax) * t - x0 + m) * px_per_mm).astype(int)
                ys = (H - 1 - (ay + (by - ay) * t - y0 + m) * px_per_mm).astype(int)
                ok = (xs >= 0) & (xs < W - 1) & (ys >= 0) & (ys < H - 1)
                xs, ys = xs[ok], ys[ok]
                img[ys + 1, xs] = shade
                img[ys, xs] = rgb
                img[ys, xs + 1] = rgb
    raw = b''.join(b'\x00' + img[r].tobytes() for r in range(H))

    def chunk(t, d):
        c = struct.pack('>I', len(d)) + t + d
        return c + struct.pack('>I', zlib.crc32(t + d) & 0xffffffff)
    png = b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', W, H, 8, 2, 0, 0, 0)) \
        + chunk(b'IDAT', zlib.compress(raw, 6)) + chunk(b'IEND', b'')
    with open(path, 'wb') as f:
        f.write(png)
