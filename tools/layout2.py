"""Refine the roundabout centre from the painted divider lines (they all point at the centre),
then get stall count + phase + radius and save an overlay to check. Writes layout.json."""
from PIL import Image, ImageDraw, ImageEnhance
import math
import cmath
import json
import numpy as np

im = Image.open(r'C:\Users\cbuch\AppData\Local\Temp\top.png').convert('L')
W, H = im.size
px = im.load()
cx, cy = 956.0, 535.0


def lum(x, y):
    x0, y0 = int(x), int(y)
    fx, fy = x - x0, y - y0
    return (px[x0, y0] * (1 - fx) * (1 - fy) + px[x0 + 1, y0] * fx * (1 - fy) +
            px[x0, y0 + 1] * (1 - fx) * fy + px[x0 + 1, y0 + 1] * fx * fy)


NS = 720


def harmonic(c, r0, r1, n):
    prof = []
    for i in range(NS):
        a = 2 * math.pi * i / NS
        ca, sa = math.cos(a), math.sin(a)
        s = 0.0
        k = 0
        for r in range(r0, r1, 2):
            x, y = c[0] + ca * r, c[1] + sa * r
            if 0 <= x < W - 1 and 0 <= y < H - 1:
                s += lum(x, y)
                k += 1
        prof.append(s / k if k else 0.0)
    mu = sum(prof) / NS
    prof = [v - mu for v in prof]
    z = sum(prof[i] * cmath.exp(-1j * 2 * math.pi * n * i / NS) for i in range(NS))
    return abs(z / NS * 2), cmath.phase(z)


N = 28
amp, ph = harmonic((cx, cy), 132, 185, N)
print('centre start', cx, cy, 'amp', round(amp, 2), 'phase deg', round(math.degrees(ph / N) % (360 / N), 2))

# for each divider: collect bright pixels in a narrow angle band and fit a line
SEED_DEG = [5.25, 18.75, 26.5, 47.75, 99.0, 110.75, 126.0, 137.75, 152.0, 166.25, 178.75, 193.0, 207.0, 220.75, 231.75, 246.0, 257.25, 269.25, 282.0, 295.25, 306.25, 318.5, 330.5, 342.5, 354.0]
div = []
for seed in SEED_DEG:
    th = math.radians(seed)
    pts = []
    rs = []
    for r in np.arange(134, 188, 1.0):
        bestv, besta = 0.0, None
        for da in np.arange(-0.9, 0.91, 0.1):
            a = th + math.radians(da)
            x, y = cx + math.cos(a) * r, cy + math.sin(a) * r
            if 0 <= x < W - 1 and 0 <= y < H - 1:
                v = lum(x, y)
                if v > bestv:
                    bestv, besta = v, (x, y)
        if bestv > 72:
            pts.append(besta)
            rs.append(r)
    if len(pts) < 20:
        continue
    P = np.array(pts)
    # PCA line fit
    m = P.mean(axis=0)
    u, s, vt = np.linalg.svd(P - m)
    d = vt[0]
    nrm = np.array([-d[1], d[0]])
    print('divider', seed, 'pts', len(pts), 'r', round(min(rs)), round(max(rs)))
    div.append((m, nrm, len(pts), math.degrees(math.atan2(d[1], d[0]))))
print('divider lines fitted:', len(div))
# centre = point c with (c - m_i) . n_i = 0 for all i  ->  least squares
A = np.array([n for m, n, cnt, ang in div])
b = np.array([np.dot(n, m) for m, n, cnt, ang in div])
c, *_ = np.linalg.lstsq(A, b, rcond=None)
print('centre from lines', round(c[0], 2), round(c[1], 2))
cx, cy = float(c[0]), float(c[1])
amp, ph = harmonic((cx, cy), 132, 185, N)
print('amp at new centre', round(amp, 2), 'phase deg', round(math.degrees(ph / N) % (360 / N), 2))
# robust: check amplitude for nearby N
for n in range(26, 31):
    a, _ = harmonic((cx, cy), 132, 185, n)
    print('N', n, 'amp', round(a, 2))
json.dump({'cx_px': cx, 'cy_px': cy, 'N': N, 'phase_div_deg': math.degrees(ph / N) % (360 / N)}, open(r'C:\Users\cbuch\AppData\Local\Temp\layout_raw.json', 'w'))
