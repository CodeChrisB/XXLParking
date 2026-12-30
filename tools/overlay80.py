"""Draw spots from parking_garage.json on the 80 m straight-down shot (cam -992.91,-2130.52, z 80.3, fov 60, 1920x1080)."""
import json, math, sys
from PIL import Image, ImageDraw
CX, CY, GZ, CAMZ = -992.91, -2130.52, 2.3, 80.3
S = 2 * (CAMZ - GZ) * math.tan(math.radians(30)) / 1080
def px(x, y): return 960 + (x - CX) / S, 540 - (y - CY) / S
def draw(img, spots, col):
    d = ImageDraw.Draw(img)
    for n, (x, y, z, h) in enumerate(spots, 1):
        fx, fy = -math.sin(h), math.cos(h); rx, ry = fy, -fx
        c = [px(x + fx * a + rx * b, y + fy * a + ry * b) for a, b in ((2.3, -1.25), (2.3, 1.25), (-2.3, 1.25), (-2.3, -1.25))]
        d.polygon(c, outline=col); d.line([px(x, y), px(x + fx * 2.3, y + fy * 2.3)], fill=(255, 0, 0), width=2)
        d.text(px(x, y), str(n), fill=(255, 255, 0))
if __name__ == "__main__":
    im = Image.open(sys.argv[1]).convert('RGB')
    sp = json.load(open(sys.argv[2]))['spots'] if len(sys.argv) > 2 else json.load(open(r'C:\Users\cbuch\AppData\Local\VODKA\scripts\.data\parking_garage.json'))['spots']
    draw(im, sp, (0, 255, 0))
    im.save(sys.argv[3] if len(sys.argv) > 3 else r'C:\Users\cbuch\AppData\Local\Temp\ov80.png')
    print('scale', S)
