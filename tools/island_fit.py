from PIL import Image
import math
import numpy as np
from collections import deque

im = Image.open(r'C:\Users\cbuch\AppData\Local\Temp\rb_full.png').convert('RGB')  # offset full x=820
W, H = im.size
px = im.load()
ox = 820
x0, x1, y0, y1 = 200, 680, 0, 430
mask = np.zeros((y1 - y0, x1 - x0), dtype=bool)
for y in range(y0, y1):
    for x in range(x0, x1):
        r, g, b = px[x, y]
        if g > r + 2 and g > b + 2 and g > 30:
            mask[y - y0, x - x0] = True
print('green', int(mask.sum()))
# biggest connected blob (4-neighbour)
seen = np.zeros_like(mask)
best = None
for sy in range(mask.shape[0]):
    for sx in range(mask.shape[1]):
        if mask[sy, sx] and not seen[sy, sx]:
            q = deque([(sy, sx)])
            seen[sy, sx] = True
            cells = []
            while q:
                cy, cx = q.popleft()
                cells.append((cy, cx))
                for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    ny, nx = cy + dy, cx + dx
                    if 0 <= ny < mask.shape[0] and 0 <= nx < mask.shape[1] and mask[ny, nx] and not seen[ny, nx]:
                        seen[ny, nx] = True
                        q.append((ny, nx))
            if best is None or len(cells) > len(best):
                best = cells
print('blob', len(best))
blob = np.zeros_like(mask)
for cy, cx in best:
    blob[cy, cx] = True
# boundary pixels = blob pixels with a non-blob 4-neighbour
bp = []
for cy, cx in best:
    if cy == 0 or cx == 0 or cy == blob.shape[0] - 1 or cx == blob.shape[1] - 1 or \
       not blob[cy - 1, cx] or not blob[cy + 1, cx] or not blob[cy, cx - 1] or not blob[cy, cx + 1]:
        bp.append((cx + x0 + ox, cy + y0))
bp = np.array(bp, dtype=float)
print('boundary pts', len(bp))
# robust circle fit
pts = bp.copy()
for it in range(8):
    x = pts[:, 0]
    y = pts[:, 1]
    A = np.c_[2 * x, 2 * y, np.ones(len(x))]
    b = x * x + y * y
    sol, *_ = np.linalg.lstsq(A, b, rcond=None)
    cx, cy = sol[0], sol[1]
    rad = math.sqrt(sol[2] + cx * cx + cy * cy)
    res = np.sqrt((x - cx) ** 2 + (y - cy) ** 2) - rad
    keep = np.abs(res) < 5.0
    if keep.sum() < 20:
        break
    pts = pts[keep]
    print(it, 'center', round(cx, 2), round(cy, 2), 'rad', round(rad, 2), 'kept', int(keep.sum()), 'of', len(x))
print('final center full-res', round(cx, 2), round(cy, 2), 'radius', round(rad, 2))
