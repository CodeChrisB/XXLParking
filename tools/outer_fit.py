"""Find outer-bay dividers on the 80 m top shot: whiteness along arcs around the roundabout centre."""
import json, math
import numpy as np
from PIL import Image
from overlay80 import px, CX, CY
im = np.asarray(Image.open(r'C:\Users\cbuch\AppData\Local\Temp\top80.png').convert('RGB')).astype(float)
def white(x, y):
    u, v = px(x, y)
    if not (0 <= u < 1920 and 0 <= v < 1080): return 0.0
    r, g, b = im[int(round(v)), int(round(u))]
    return 1.0 if min(r, g, b) > 140 and max(r, g, b) - min(r, g, b) < 45 else 0.0
def prof(r0, r1):
    out = np.zeros(3600)
    for k in range(3600):
        a = math.radians(k / 10)
        out[k] = sum(white(CX + r * math.cos(a), CY + r * math.sin(a)) for r in np.arange(r0, r1, 0.1))
    return out
def peaks(p, lo, hi, th):
    res = []
    for k in range(int(lo * 10), int(hi * 10)):
        kk = k % 3600
        w = [p[(kk + d) % 3600] for d in range(-6, 7)]
        if p[kk] >= th and p[kk] == max(w) and (not res or (k / 10 - res[-1]) > 1.2): res.append(k / 10)
    return res
for r0, r1 in ((35.0, 36.5), (37.0, 38.5), (39.0, 40.5)):
    p = prof(r0, r1)
    print('r %.1f-%.1f' % (r0, r1))
    print('  east  ', peaks(p, -40, 40, 4))
    print('  south ', peaks(p, 200, 280, 4))
