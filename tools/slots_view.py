from PIL import Image, ImageDraw, ImageEnhance
import math

im = Image.open(r'C:\Users\cbuch\AppData\Local\Temp\top.png').convert('RGB')
cx, cy = 957.34, 535.06
NS = 0.25  # deg per px
div0 = 2.31


def unwrap(r0, r1, aw=1440):
    out = Image.new('RGB', (aw, r1 - r0))
    op = out.load()
    px = im.load()
    W, H = im.size
    for i in range(aw):
        th = math.radians(360.0 * i / aw)
        ca, sa = math.cos(th), math.sin(th)
        for j in range(r1 - r0):
            r = r0 + j
            x, y = cx + ca * r, cy + sa * r
            if 0 <= x < W - 1 and 0 <= y < H - 1:
                op[i, j] = px[int(x), int(y)]
    return ImageEnhance.Brightness(out).enhance(2.0).convert('RGB')


N = 28
r0, r1 = 128, 185
a = unwrap(r0, r1)
a = a.resize((1440, (r1 - r0) * 2), Image.LANCZOS)
d = ImageDraw.Draw(a)
for k in range(N):
    th = (div0 + k * 360.0 / N) % 360.0
    x = th * 4.0
    d.line([(x, 0), (x, a.size[1])], fill=(255, 0, 0), width=2)
    xm = ((th + 360.0 / N / 2) % 360.0) * 4.0
    d.text((xm - 8, 4), str(k + 1), fill=(255, 255, 0))
    d.text((xm - 8, 20), '%d' % int((th + 360.0 / N / 2) % 360), fill=(0, 255, 255))
a.save(r'C:\Users\cbuch\AppData\Local\Temp\slots.png')
# left / right halves for readability
a.crop((0, 0, 720, a.size[1])).save(r'C:\Users\cbuch\AppData\Local\Temp\slots_a.png')
a.crop((720, 0, 1440, a.size[1])).save(r'C:\Users\cbuch\AppData\Local\Temp\slots_b.png')
print(a.size)
