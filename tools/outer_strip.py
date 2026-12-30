"""Unwrap the outer ring (base.png noon_full.png), angles 78..162, r 280..360, with degree ticks."""
from PIL import Image, ImageDraw, ImageEnhance
import math

im = Image.open(r'C:\Users\cbuch\AppData\Local\Temp\noon_full.png').convert('RGB')
W, H = im.size
px = im.load()
cx, cy = 960.0, 540.0
a0, a1 = 78.0, 162.0
spp = 0.125  # deg per px
aw = int((a1 - a0) / spp)
r0, r1 = 280, 360
out = Image.new('RGB', (aw, r1 - r0))
op = out.load()
for i in range(aw):
    deg = a0 + i * spp
    a = math.radians(deg)
    ca, sa = math.cos(a), math.sin(a)
    for j in range(r1 - r0):
        r = r0 + j
        x, y = cx + ca * r, cy + sa * r
        if 0 <= x < W - 1 and 0 <= y < H - 1:
            op[i, j] = px[int(x), int(y)]
out = out.resize((aw * 2, (r1 - r0) * 4), Image.LANCZOS)
d = ImageDraw.Draw(out)
for deg in range(80, 162, 2):
    x = (deg - a0) / spp * 2
    d.line([(x, 0), (x, 12)], fill=(255, 0, 0), width=2)
    if deg % 10 == 0:
        d.line([(x, 0), (x, out.size[1])], fill=(255, 0, 0), width=1)
        d.text((x + 3, 12), str(deg), fill=(255, 255, 0))
out.save(r'C:\Users\cbuch\AppData\Local\Temp\outer_strip.png')
print(out.size)
