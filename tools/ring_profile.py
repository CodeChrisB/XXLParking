"""Whiteness of the 80 m top shot along the inner ring, by world angle (deg, 0 = east, ccw)."""
import json, math
from PIL import Image
import numpy as np
from overlay80 import px, CX, CY
im = np.asarray(Image.open(r'C:\Users\cbuch\AppData\Local\Temp\top80.png').convert('RGB')).astype(float)
def white(x, y):
    u, v = px(x, y); r, g, b = im[int(round(v)), int(round(u))]
    return 1.0 if min(r, g, b) > 150 and max(r, g, b) - min(r, g, b) < 40 else 0.0
prof = []
for k in range(3600):
    a = math.radians(k / 10)
    s = sum(white(CX + r * math.cos(a), CY + r * math.sin(a)) for r in np.arange(17.0, 20.5, 0.1))
    prof.append(s)
prof = np.array(prof)
spots = json.load(open(r'C:\Users\cbuch\AppData\Local\VODKA\scripts\.data\parking_garage.json'))['spots']
print('spot angles:', [round(math.degrees(math.atan2(s[1] - CY, s[0] - CX)) % 360, 1) for s in spots[:26]])
# peaks
pk = [k / 10 for k in range(3600) if prof[k] >= 12 and prof[k] == max(prof[max(0, k - 15):k + 16])]
print('peaks:', pk)
# best phase for a 28-step comb (12.857 deg) over angles 300..360 & 0..80 (open bays)
best = max(((sum(prof[int(round(((ph + j * 360 / 28) % 360) * 10)) % 3600] for j in range(28)), ph) for ph in np.arange(0, 12.857, 0.05)))
print('comb phase', best)
