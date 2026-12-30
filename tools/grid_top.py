from PIL import Image, ImageDraw
im = Image.open(r'C:\Users\cbuch\AppData\Local\Temp\top.png').convert('RGB')
x0, y0, x1, y1 = 640, 200, 1320, 880
c = im.crop((x0, y0, x1, y1))
# brighten for the dark night shot
from PIL import ImageEnhance
c = ImageEnhance.Brightness(c).enhance(1.9)
c = ImageEnhance.Contrast(c).enhance(1.3)
d = ImageDraw.Draw(c)
for x in range(x0, x1 + 1, 40):
    d.line([(x - x0, 0), (x - x0, y1 - y0)], fill=(255, 0, 0), width=1)
    d.text((x - x0 + 2, 2), str(x), fill=(255, 255, 0))
for y in range(y0, y1 + 1, 40):
    d.line([(0, y - y0), (x1 - x0, y - y0)], fill=(255, 0, 0), width=1)
    d.text((2, y - y0 + 2), str(y), fill=(255, 255, 0))
c.save(r'C:\Users\cbuch\AppData\Local\Temp\top_grid.png')
print(c.size)
