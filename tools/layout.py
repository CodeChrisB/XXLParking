"""Find the roundabout centre, the stall count and the stall phase from top.png.
The radial stall divider lines give a strong N-th angular harmonic when the centre is right."""
from PIL import Image
import math
import cmath

im = Image.open(r'C:\Users\cbuch\AppData\Local\Temp\top.png').convert('L')
W, H = im.size
px = im.load()


def lum(x, y):
    x0, y0 = int(x), int(y)
    fx, fy = x - x0, y - y0
    return (px[x0, y0] * (1 - fx) * (1 - fy) + px[x0 + 1, y0] * fx * (1 - fy) +
            px[x0, y0 + 1] * (1 - fx) * fy + px[x0 + 1, y0 + 1] * fx * fy)


NS = 720


def harmonic(cx, cy, r0, r1, ns):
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
    mu = sum(prof) / NS
    prof = [v - mu for v in prof]
    out = {}
    for n in ns:
        z = sum(prof[i] * cmath.exp(-1j * 2 * math.pi * n * i / NS) for i in range(NS))
        out[n] = z / NS * 2  # amplitude, phase
    return out


best = None
ns = list(range(24, 33))
for cy in [530 + k for k in range(-8, 12)]:
    for cx in [957 + k for k in range(-10, 11)]:
        h = harmonic(cx, cy, 132, 185, ns)
        for n in ns:
            amp = abs(h[n])
            if best is None or amp > best[0]:
                best = (amp, n, cx, cy, cmath.phase(h[n]))
print('best amplitude %.2f  N=%d  center=(%d,%d)' % best[:4])
amp, n, cx, cy, ph = best
# refine around the best centre
for dy in range(-2, 3):
    for dx in range(-2, 3):
        h = harmonic(cx + dx, cy + dy, 132, 185, [n])
        a = abs(h[n])
        if a > amp:
            amp, ph, ccx, ccy = a, cmath.phase(h[n]), cx + dx, cy + dy
try:
    cx, cy = ccx, ccy
except NameError:
    pass
h = harmonic(cx, cy, 132, 185, [n])
amp = abs(h[n])
ph = cmath.phase(h[n])
print('refined amplitude %.2f  N=%d  center=(%d,%d) phase %.4f rad' % (amp, n, cx, cy, ph))
# divider lines: harmonic phase at angle where brightness peaks: high where cos(N*theta - ph) = 1
# so Nth harmonic phase ph -> dividers at theta = ph/N + k*2pi/N
phase0 = ph / n
print('divider phase deg', round(math.degrees(phase0) % (360.0 / n), 3), 'spacing deg', round(360.0 / n, 3))
