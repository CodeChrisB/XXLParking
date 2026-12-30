"""Analyse the outer ring bays in the noon image (same camera mapping as top.png: centre px (960,540))."""
from PIL import Image
import math
import cmath

im = Image.open(r'C:\Users\cbuch\AppData\Local\Temp\noon_full.png').convert('L')
W, H = im.size
px = im.load()
cx, cy = 960.0, 540.0


def lum(x, y):
    x0, y0 = int(x), int(y)
    fx, fy = x - x0, y - y0
    return (px[x0, y0] * (1 - fx) * (1 - fy) + px[x0 + 1, y0] * fx * (1 - fy) +
            px[x0, y0 + 1] * (1 - fx) * fy + px[x0 + 1, y0 + 1] * fx * fy)


NS = 720
for r0, r1 in ((295, 345), (300, 340), (305, 335), (310, 355)):
    prof = []
    for i in range(NS):
        a = 2 * math.pi * i / NS
        ca, sa = math.cos(a), math.sin(a)
        s = 0.0
        k = 0
        for r in range(r0, r1, 2):
            x, y = cx + ca * r, cy + sa * r
            if 0 <= x < W - 1 and 0 <= y < H - 1:
                s += lum(x, y)
                k += 1
        prof.append(s / k if k else 0.0)
    mu = sum(prof) / len(prof)
    prof = [v - mu for v in prof]
    out = []
    for n in range(8, 41):
        z = sum(prof[i] * cmath.exp(-1j * 2 * math.pi * n * i / NS) for i in range(NS)) / NS * 2
        out.append((round(abs(z), 2), n, round(math.degrees(cmath.phase(z) / n) % (360.0 / n), 2)))
    out.sort(reverse=True)
    print('band', r0, r1, out[:4])
