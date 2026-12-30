"""python -I grid_crop.py X0 Y0 X1 Y1 OUT : crop of the 80 m top shot, 4x, with a 1 m world grid (red every 5 m).
Read back: wx = gx + (px - gpx) / 48, wy = gy - (py - gpy) / 48 from any labelled red line."""
import math, sys
from PIL import Image, ImageDraw
CX, CY, GZ, CAMZ = -992.91, -2130.52, 2.3, 80.3
S = 2 * (CAMZ - GZ) * math.tan(math.radians(30)) / 1080
x0, y0, x1, y1 = map(int, sys.argv[1:5])
im = Image.open(r'C:\Users\cbuch\AppData\Local\Temp\top80.png').convert('RGB')
c = im.crop((x0, y0, x1, y1)).resize(((x1 - x0) * 4, (y1 - y0) * 4), Image.LANCZOS); d = ImageDraw.Draw(c)
W = lambda px, py: (CX + ((px / 4 + x0) - 960) * S, CY - ((py / 4 + y0) - 540) * S)
P = lambda wx, wy: (((960 + (wx - CX) / S) - x0) * 4, ((540 - (wy - CY) / S) - y0) * 4)
(ax, ay), (bx, by) = W(0, 0), W(c.width, c.height)
for wy in range(math.floor(by), math.ceil(ay) + 1):
    p = P(ax, wy)[1]; d.line([(0, p), (c.width, p)], fill=(0, 160, 255) if wy % 5 else (255, 60, 60))
    if wy % 5 == 0: d.text((2, p - 12), str(wy), fill=(255, 255, 0))
for wx in range(math.floor(ax), math.ceil(bx) + 1):
    p = P(wx, ay)[0]; d.line([(p, 0), (p, c.height)], fill=(0, 160, 255) if wx % 5 else (255, 60, 60))
    if wx % 5 == 0: d.text((p + 2, 2), str(wx), fill=(255, 255, 0))
c.save(sys.argv[5], quality=92); print(c.size, 'px->world: x', W(0, 0), 'per px', S / 4)
