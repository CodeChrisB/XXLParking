"""Make the Vice Imo / Vice Garage listing photo (480x270) for the roundabout garage.

Source: the noon overhead script-cam shot of the roundabout (1920x1080, cam z 112.5 m,
centre pixel 960,540 = world -992.91,-2130.52, 0.11781 m per pixel).
"""
import os
import sys
from PIL import Image

SRC = r"C:\Users\cbuch\AppData\Local\Temp\noon_full.png"
DST = r"C:\Users\cbuch\AppData\Local\VODKA\scripts\vice_imo\photos\RondPointParkingGarage.jpg"
PREVIEW = os.path.join(os.path.dirname(os.path.abspath(__file__)), "photo_preview.jpg")
M_PER_PX = 0.11781
FULL_W, FULL_H = 1920, 1080
OUT = (480, 270)
WORLD_W = 110.0  # metres of world width shown in the photo


def main():
    im = Image.open(SRC).convert("RGB")
    w = WORLD_W / M_PER_PX
    h = w * OUT[1] / OUT[0]
    cx, cy = FULL_W / 2, FULL_H / 2
    box = (int(cx - w / 2), int(cy - h / 2), int(cx + w / 2), int(cy + h / 2))
    out = im.crop(box).resize(OUT, Image.LANCZOS)
    out.save(PREVIEW, quality=88)
    if "--write" in sys.argv:
        out.save(DST, quality=88)
        print("saved", DST)
    print("preview", PREVIEW, out.size, "box", box)


if __name__ == "__main__":
    main()
