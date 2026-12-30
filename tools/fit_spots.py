"""Local fit of each spot box to the painted bay lines on the 80 m top shot.
score = white along both long sides (at +-half bay width) - 2 * white inside the box.
Searches lateral shift, forward shift, rotation and bay half-width per spot."""
import json, math, sys
import numpy as np
from PIL import Image
from overlay80 import px
im = np.asarray(Image.open(r'C:\Users\cbuch\AppData\Local\Temp\top80.png').convert('RGB')).astype(float)
mn = im.min(axis=2); sp = im.max(axis=2) - mn
W = ((mn > 140) & (sp < 45)).astype(float)
def wv(x, y):
    u, v = px(x, y); u, v = int(round(u)), int(round(v))
    return W[v, u] if 0 <= u < 1920 and 0 <= v < 1080 else 0.0
def score(x, y, h, half):
    fx, fy = -math.sin(h), math.cos(h); rx, ry = fy, -fx
    side = inside = 0.0
    for a in np.arange(-2.0, 2.01, 0.25):
        for s in (-half, half):
            side += max(wv(x + fx * a + rx * (s + d), y + fy * a + ry * (s + d)) for d in (-0.1, 0.0, 0.1))
        for b in np.arange(-half + 0.45, half - 0.44, 0.3):
            inside += wv(x + fx * a + rx * b, y + fy * a + ry * b)
    return side - 2 * inside
def fit(s):
    x, y, z, h = s
    fx, fy = -math.sin(h), math.cos(h); rx, ry = fy, -fx
    best = (-1e9, None)
    for half in (1.2, 1.35, 1.5):
        for dl in np.arange(-2.0, 2.01, 0.1):
            for dh in np.radians(np.arange(-12, 12.1, 2)):
                sc = score(x + rx * dl, y + ry * dl, h + dh, half)
                if sc > best[0]: best = (sc, (dl, dh, half))
    sc, (dl, dh, half) = best
    # refine angle finer
    for dh2 in np.radians(np.arange(-2, 2.1, 0.5)):
        s2 = score(x + rx * dl, y + ry * dl, h + dh + dh2, half)
        if s2 > sc: sc, dh = s2, dh + dh2
    return [round(x + rx * dl, 2), round(y + ry * dl, 2), z, round(h + dh, 4)], sc, dl, math.degrees(dh), half
if __name__ == '__main__':
    spots = json.load(open(sys.argv[1]))
    out = []
    for i, s in enumerate(spots, 1):
        n, sc, dl, dh, half = fit(s)
        print(i, 'score %.0f shift %.2f m turn %.1f deg half %.2f' % (sc, dl, dh, half))
        out.append(n)
    json.dump(out, open(sys.argv[2], 'w'))
