"""Polar unwrap of top.png around a centre; saves a band for counting the stall divider lines."""
from PIL import Image, ImageDraw, ImageOps
import math
import sys

cx, cy = (float(sys.argv[1]), float(sys.argv[2])) if len(sys.argv) > 2 else (976.0, 533.0)
im = Image.open(r'C:\Users\cbuch\AppData\Local\Temp\top.png').convert('L')
W, H = im.size
px = im.load()
r0, r1 = 95, 520
AW = 1440
ah = r1 - r0
out = Image.new('L', (AW, ah))
op = out.load()
for i in range(AW):
    a = math.radians(360.0 * i / AW)
    ca, sa = math.cos(a), math.sin(a)
    for j in range(ah):
        r = r0 + j
        x, y = cx + ca * r, cy + sa * r
        if 0 <= x < W - 1 and 0 <= y < H - 1:
            op[i, j] = px[int(x), int(y)]
        else:
            op[i, j] = 0
out = ImageOps.autocontrast(out, cutoff=1)
out.save(r'C:\Users\cbuch\AppData\Local\Temp\polar3.png')
# bands with ticks
for name, ytop, ybot, fac in (('inner3.png', 15, 130, 2), ('outer3.png', 170, 300, 2)):
    a = out.crop((0, ytop, 1440, ybot))
    w, h = a.size
    a = a.resize((w, h * fac), Image.LANCZOS).convert('RGB')
    d = ImageDraw.Draw(a)
    for i in range(0, 1440, 40):
        d.line([(i, 0), (i, 5)], fill=(255, 0, 0))
        d.text((i + 2, 6), str(i), fill=(255, 90, 90))
    a.save('C:/Users/cbuch/AppData/Local/Temp/' + name)
    print(name, a.size)
