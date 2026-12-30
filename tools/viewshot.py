from PIL import Image, ImageEnhance
import sys
src = r'C:\Users\cbuch\AppData\Local\Temp\gshot.png'
im = Image.open(src).convert('RGB')
c = im.crop((600, 180, 1320, 900))
c = ImageEnhance.Brightness(c).enhance(1.7)
c = ImageEnhance.Contrast(c).enhance(1.2)
c.save(r'C:\Users\cbuch\AppData\Local\Temp\shot_view.jpg', quality=82)
print(c.size)
