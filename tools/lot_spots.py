"""Build the parking_garage spot list for the City Hall roundabout and write it to the VISE
storage file. Also saves an overlay image to check the spots against the painted bays.

Geometry (straight-down script camera, fov 60, 1920x1080, yaw 0):
  scale s = 2*(cam_z - ground_z)*tan(30deg)/1080
  top.png    cam (-992.6, -2131.1, 112.5) -> s = 0.11781 m/px, roundabout centre px (957.34, 535.06)
  noon_full  cam (-992.9, -2130.5, 112.5) -> same scale, centre px (960, 540)
  both: roundabout centre world = (-992.91, -2130.52), island radius ~15 m.
  world_x = centre_x + dpx * s ; world_y = centre_y - dpy * s   (dpx = px - 960, dpy = py - 540)
  image angle theta (0 = east, clockwise on screen): world angle alpha = -theta.

Inner ring: 28 painted radial bays around the island, dividers at 2.31 deg + k*12.857 deg,
stall centre radius 153 px (18.03 m); bays 3 and 4 are hatched (no parking) -> 26 spots, nose to the island.
Outer bays (read from the noon image):
  bottom-left arc, radial bays at radius 326 px (38.4 m), angles 88.0 98.45 108.9 116.05 126.15 131.95 142.15 deg
  east side row, radial bays at radius 323 px (38.1 m), angles -10.2 -5.05 -0.15 4.65 9.35 deg
  nose to the outer curb (pointing away from the roundabout).
"""
from PIL import Image, ImageDraw, ImageEnhance
import math
import json
import os
import sys

SCALE = 0.11781
CENTER_X, CENTER_Y = -992.91, -2130.52
SPOT_Z = 2.3

INNER_N = 28
INNER_DIV0 = 2.31
INNER_R_PX = 153.0
INNER_SKIP = {2, 3}
OUTER_ARC = [88.0, 98.45, 108.9, 116.05, 126.15, 131.95, 142.15]
OUTER_ARC_R_PX = 326.0
OUTER_EAST = [-10.2, -5.05, -0.15, 4.65, 9.35]
OUTER_EAST_R_PX = 323.0


def spot(theta_deg: float, r_px: float, nose: str):
    alpha = -math.radians(theta_deg)  # world angle
    x = CENTER_X + r_px * SCALE * math.cos(alpha)
    y = CENTER_Y + r_px * SCALE * math.sin(alpha)
    if nose == "in":
        h = alpha + math.pi / 2
    else:
        h = alpha - math.pi / 2
    h = (h + math.pi) % (2 * math.pi) - math.pi
    return [round(x, 2), round(y, 2), SPOT_Z, round(h, 4)]


inner, outer = [], []
for k in range(INNER_N):
    if k in INNER_SKIP:
        continue
    inner.append(spot(INNER_DIV0 + (k + 0.5) * 360.0 / INNER_N, INNER_R_PX, "in"))
for th in OUTER_ARC:
    outer.append(spot(th, OUTER_ARC_R_PX, "out"))
for th in OUTER_EAST:
    outer.append(spot(th, OUTER_EAST_R_PX, "out"))
spots = inner + outer
print('inner', len(inner), 'outer', len(outer), 'total', len(spots))
for i, s in enumerate(spots):
    print(i + 1, s)

# ---------------------------------------------------------------- overlay check on the noon picture
im = Image.open(r'C:\Users\cbuch\AppData\Local\Temp\noon_full.png').convert('RGB')
d = ImageDraw.Draw(im)
halfw, depth = 1.25 / SCALE, 2.3 / SCALE
for s in spots:
    x, y, z, h = s
    fx, fy = -math.sin(h), math.cos(h)
    rx, ry = -fy, fx
    corners = []
    for (df, dr) in ((depth, -halfw), (depth, halfw), (-depth, halfw), (-depth, -halfw)):
        wx, wy = x + (fx * df + rx * dr) * SCALE, y + (fy * df + ry * dr) * SCALE
        px = 960 + (wx - CENTER_X) / SCALE
        py = 540 - (wy - CENTER_Y) / SCALE
        corners.append((px, py))
    d.polygon(corners, outline=(0, 255, 0))
    px = 960 + (x - CENTER_X) / SCALE
    py = 540 - (y - CENTER_Y) / SCALE
    d.ellipse([px - 3, py - 3, px + 3, py + 3], fill=(255, 0, 0))
    d.line([(px, py), (px + fx * 0.45 / SCALE * 1.0, py - fy * 0.45 / SCALE * 1.0)], fill=(0, 128, 255), width=2)
im.save(r'C:\Users\cbuch\AppData\Local\Temp\spots_overlay_noon.png')
crop = im.crop((560, 300, 1500, 1000)).resize((940, 700), Image.LANCZOS)
crop.save(r'C:\Users\cbuch\AppData\Local\Temp\spots_overlay2.jpg', quality=86)
print('overlay saved')

if '--write' in sys.argv:
    out = os.path.join(os.environ['LOCALAPPDATA'], 'VODKA', 'scripts', '.data', 'parking_garage.json')
    data = {'spots': spots, 'cars': [False] * len(spots)}
    with open(out, 'w', encoding='utf8') as f:
        json.dump(data, f)
    print('wrote', out, len(spots), 'spots')
