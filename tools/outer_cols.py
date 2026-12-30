"""Find outer bay divider lines: high-pass column score on the unwrapped strip (angles 78..162, r 280..360)."""
from PIL import Image
import math

im = Image.open(r'C:\Users\cbuch\AppData\Local\Temp\noon_full.png').convert('L')
W, H = im.size
px = im.load()
cx, cy = 960.0, 540.0


def lum(x, y):
    x0, y0 = int(x), int(y)
    fx, fy = x - x0, y - y0
    return (px[x0, y0] * (1 - fx) * (1 - fy) + px[x0 + 1, y0] * fx * (1 - fy) +
            px[x0, y0 + 1] * (1 - fx) * fy + px[x0 + 1, y0 + 1] * fx * fy)


a0, spp = 78.0, 0.125
aw = int((162.0 - a0) / spp)
r0, r1 = 280, 360
arr = [[0.0] * (r1 - r0) for _ in range(aw)]
for i in range(aw):
    a = math.radians(a0 + i * spp)
    ca, sa = math.cos(a), math.sin(a)
    for j in range(r1 - r0):
        r = r0 + j
        arr[i][j] = lum(cx + ca * r, cy + sa * r)

# line rows: r 300..336 -> j 20..56
J0, J1 = 20, 57
score = []
for i in range(aw):
    vals = arr[i][J0:J1]
    # local background: median of the column at r 280..298 (road side) is not useful; use min-ish baseline
    base = sorted(arr[i][:])[len(arr[i]) // 3]
    sc = sum(1 for v in vals if v > base + 14)
    score.append(sc)
sm = [sum(score[(i + k) % aw] for k in range(-2, 3)) / 5 for i in range(aw)]
peaks = []
for i in range(aw):
    if sm[i] >= sm[(i - 1) % aw] and sm[i] > sm[(i + 1) % aw] and sm[i] >= 6:
        deg = a0 + i * spp
        if peaks and deg - peaks[-1][0] < 1.5:
            if sm[i] > peaks[-1][1]:
                peaks[-1] = (deg, sm[i])
            continue
        peaks.append((deg, sm[i]))
print('peaks:', [(round(d, 2), round(s, 1)) for d, s in peaks])
print('gaps:', [round(peaks[k + 1][0] - peaks[k][0], 2) for k in range(len(peaks) - 1)])
