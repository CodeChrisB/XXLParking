"""Find the roundabout centre in top.png: the radial stall lines give the sharpest angular profile
when the centre is right. Then print the divider line angles."""
from PIL import Image
import math
import sys

im = Image.open(r'C:\Users\cbuch\AppData\Local\Temp\top.png').convert('L')
W, H = im.size
px = im.load()


def lum(x, y):
    x0, y0 = int(x), int(y)
    fx, fy = x - x0, y - y0
    v = (px[x0, y0] * (1 - fx) * (1 - fy) + px[x0 + 1, y0] * fx * (1 - fy) +
         px[x0, y0 + 1] * (1 - fx) * fy + px[x0 + 1, y0 + 1] * fx * fy)
    return v


def score(cx, cy, r0, r1):
    n = 360
    prof = []
    for i in range(n):
        a = 2 * math.pi * i / n
        ca, sa = math.cos(a), math.sin(a)
        s = 0.0
        k = 0
        for r in range(r0, r1, 2):
            x, y = cx + ca * r, cy + sa * r
            if 0 <= x < W - 1 and 0 <= y < H - 1:
                s += lum(x, y)
                k += 1
        prof.append(s / k if k else 0.0)
    m = sum(prof) / n
    var = sum((v - m) ** 2 for v in prof) / n
    d2 = sum((prof[i] - prof[(i + 1) % n]) ** 2 for i in range(n)) / n
    return var + 4 * d2


best = None
for cy in range(505, 550, 1):
    for cx in range(940, 985, 1):
        sc = score(cx, cy, 132, 172)
        if best is None or sc > best[0]:
            best = (sc, cx, cy)
print('coarse', best)
sc0, bx, by = best
for cy in range(by - 3, by + 4):
    for cx in range(bx - 3, bx + 4):
        sc = score(cx, cy, 132, 172)
        if sc > best[0]:
            best = (sc, cx, cy)
print('fine', best)
