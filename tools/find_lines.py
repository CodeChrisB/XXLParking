"""python -I find_lines.py X0 Y0 X1 Y1 [kind] : painted lines (white or blue) in a region of the 80 m top shot, as world segments."""
import math, sys
import numpy as np
from PIL import Image
from scipy import ndimage
CX, CY, GZ, CAMZ = -992.91, -2130.52, 2.3, 80.3
S = 2 * (CAMZ - GZ) * math.tan(math.radians(30)) / 1080
x0, y0, x1, y1 = map(int, sys.argv[1:5]); kind = sys.argv[5] if len(sys.argv) > 5 else 'white'
a = np.asarray(Image.open(r'C:\Users\cbuch\AppData\Local\Temp\top80.png').convert('RGB')).astype(int)[y0:y1, x0:x1]
r, g, b = a[..., 0], a[..., 1], a[..., 2]
if kind == 'white':
    L = a.mean(2); m = L - ndimage.median_filter(L, 15) > 14   # brighter than the asphalt around it
else:
    q = (b - r).astype(float); m = q - ndimage.median_filter(q, 15) > 12   # bluer than the concrete around it
lab, n = ndimage.label(m, np.ones((3, 3)))
for i in range(1, n + 1):
    ys, xs = np.nonzero(lab == i)
    if len(xs) < 12: continue
    p = np.c_[xs + x0, ys + y0].astype(float); c = p.mean(0)
    u, s, vt = np.linalg.svd(p - c); d = vt[0]; t = (p - c) @ d
    e0, e1 = c + d * t.min(), c + d * t.max()
    w = lambda q: (CX + (q[0] - 960) * S, CY - (q[1] - 540) * S)
    L = (t.max() - t.min()) * S
    if L < 1.2: continue
    (ax, ay), (bx, by) = w(e0), w(e1)
    print(f'{len(xs):4d} px  len {L:4.1f} m  ({ax:8.2f},{ay:9.2f}) -> ({bx:8.2f},{by:9.2f})  angle {math.degrees(math.atan2(by - ay, bx - ax)) % 180:5.1f}')
