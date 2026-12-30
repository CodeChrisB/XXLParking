"""Find the outer-ring bay divider lines in noon_full.png (angles 60..170 deg, r 280..360 px)."""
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


cols = []
for i in range(0, 720):  # 60..170 deg at 0.125 deg
    deg = 60.0 + i * 0.125 * 720 / 720 / 1.0 * 0.0  # placeholder
cols = []
N = 880
for i in range(N):
    deg = 60.0 + i * (110.0 / N)
    a = math.radians(deg)
    ca, sa = math.cos(a), math.sin(a)
    vals = []
    for r in range(286, 356):
        x, y = cx + ca * r, cy + sa * r
        vals.append(lum(x, y) if 0 <= x < W - 1 and 0 <= y < H - 1 else 0.0)
    # line score: count of rows in the stall area (296..348) clearly brighter than the column median
    med = sorted(vals)[len(vals) // 2]
    score = sum(1 for v in vals[10:] if v > med + 16)
    cols.append((deg, score, med))

# smooth score
sm = [sum(cols[(i + k) % N][1] for k in range(-2, 3)) / 5 for i in range(N)]
peaks = []
for i in range(N):
    if sm[i] >= sm[(i - 1) % N] and sm[i] > sm[(i + 1) % N] and sm[i] >= 8:
        if peaks and cols[i][0] - cols[peaks[-1]][0] < 1.2:
            if sm[i] > sm[peaks[-1]]:
                peaks[-1] = i
            continue
        peaks.append(i)
print('n peaks', len(peaks))
print([(round(cols[i][0], 1), round(sm[i], 1)) for i in peaks])
gaps = [round(cols[peaks[k + 1]][0] - cols[peaks[k]][0], 1) for k in range(len(peaks) - 1)]
print('gaps deg', gaps)
