"""python -I make_signs.py : 64 spot number signs pg_sign_01..pg_sign_64 as add-on props.
A white plate with rounded corners, a black rim and black numbers (Bahnschrift) on both faces, on a grey
iron rod up its back, plate bottom 60 cm high, plain metal back. Origin = foot of the rod, +y = front.
Own textures (a 1024 atlas: white | black | iron, with gloss map), because borrowed chart colours flickered:
a stock texture only stays loaded while a stock prop that uses it is near. Donor + texture route as in deagle.
Output: build/stream/addon/pg_sign_NN.zdr + .ztyp -> VODKA/mods/stream/addon, build/textures/*.dgtex ->
VODKA/mods/textures/parking_garage (both read at game start)."""
import concurrent.futures as cf, math, re, struct, subprocess, sys
import numpy as np
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

P = Path(__file__).resolve().parent.parent
B = P / 'build'
V = Path.home() / 'gta6-analysis/vise-src/VISE/scripts'
TOOL, TEX = V / 'stream-prop/stream_prop.py', V / 'stream-texture/stream_texture.py'
DONOR = Path('D:/Coding/GTA6Mods/_extracted/maps/Real-Florida-Overhaul-Lite-v2-8-1/bin/mods/stream/addon/bigw_cornhole')
POOL = Path('D:/GameLauncher/GTAVI/Grand Theft Auto VI/game/data/ttdb/weapons/ttdb_weapons.ttpf')
# atlas thirds: material -> (u centre, colour, gloss (red metal, green roughness, blue non-metal reflection))
ATLAS = {'white': (1 / 6, (235, 235, 232), (0, 200, 128)), 'black': (0.5, (18, 18, 18), (0, 190, 128)),
         'rod': (5 / 6, (120, 118, 115), (255, 95, 128))}
FONT = 'C:/Windows/Fonts/bahnschrift.ttf'
PLATE_Z, POLE_R = 0.60, 0.02  # plate bottom height, rod radius (the rod runs up the back of the plate)
W, H, R = 0.36, 0.20, 0.035           # plate size, corner radius
RIM = 0.016                           # black rim width
T = 0.012                             # black back plate thickness
LIFT = 0.002                          # white face and numbers each stand out this far
CUBE = 0.85                           # half size of the bounds cube (m), > sign height
TXT_H = 0.13                          # height of the numbers
PIX = 0.003                           # numbers are rasterised at this size (m per pixel)


def rounded(w, h, r, n=6):
    """Outline of a rounded rectangle (x, z) around 0, counter-clockwise, n steps per corner."""
    pts = []
    for cx, cz, a0 in ((w / 2 - r, h / 2 - r, 0), (-w / 2 + r, h / 2 - r, 90), (-w / 2 + r, -h / 2 + r, 180), (w / 2 - r, -h / 2 + r, 270)):
        for k in range(n + 1):
            a = math.radians(a0 + 90 * k / n)
            pts.append((cx + r * math.cos(a), cz + r * math.sin(a)))
    return pts


class Obj:
    def __init__(self):
        self.v, self.n, self.lines, self.mat, self.flat = [], [], [], None, []

    def _mat(self, mat):
        if mat != self.mat:
            self.lines.append(f'usemtl {mat}'); self.mat = mat

    def _norm(self, x, y, z):
        self.n.append((x, y, z)); return len(self.n)

    def face(self, pts, normal, normals=None):
        """Convex polygon, fan-triangulated, points counter-clockwise seen from the normal side.
        normals: one per point for smooth shading (the winding check still uses `normal`)."""
        base = len(self.v); self.v += pts; t = list(ATLAS).index(self.mat) + 1
        ns = [self._norm(*q) for q in normals] if normals else [self._norm(*normal)] * len(pts)
        self.flat.append(self._norm(*normal))
        for k in range(1, len(pts) - 1):
            i = (0, k, k + 1)
            self.lines.append('f ' + ' '.join(f'{base + j + 1}/{t}/{ns[j]}' for j in i) + f' #{self.flat[-1]}')

    def prism_y(self, outline, y0, y1, zc, mat):
        """Extrude an (x, z) outline (counter-clockwise seen from +y... with x mirrored, see below) from y0 to y1."""
        self._mat(mat)
        # seen from +y the viewer's right is -x: an outline ccw in (x, z) is clockwise from +y, so reverse it for the front
        front = [(x, y1, z + zc) for x, z in reversed(outline)]
        back = [(x, y0, z + zc) for x, z in outline]
        self.face(front, (0, 1, 0)); self.face(back, (0, -1, 0))
        m = len(outline)
        for k in range(m):
            (xa, za), (xb, zb) = outline[k], outline[(k + 1) % m]
            nx, nz = zb - za, -(xb - xa); ln = math.hypot(nx, nz) or 1
            self.face([(xa, y1, za + zc), (xb, y1, zb + zc), (xb, y0, zb + zc), (xa, y0, za + zc)], (nx / ln, 0, nz / ln))

    def marker(self, p, mat):
        """A triangle of no size at p: draws nothing, but every bound computed from the mesh contains p."""
        self._mat(mat)
        base = len(self.v); self.v += [p, p, p]; n = self._norm(0, 0, 1); self.flat.append(n)
        t = list(ATLAS).index(mat) + 1
        self.lines.append(f'f {base + 1}/{t}/{n} {base + 2}/{t}/{n} {base + 3}/{t}/{n} #{n}')

    def box(self, x0, y0, z0, x1, y1, z1, mat):
        self.prism_y([(x0, z0), (x1, z0), (x1, z1), (x0, z1)], y0, y1, 0, mat)

    def cylinder_z(self, r, z0, z1, mat, n=16, cy=0.0):
        self._mat(mat)
        ring = [(r * math.cos(2 * math.pi * k / n), cy + r * math.sin(2 * math.pi * k / n)) for k in range(n)]
        self.face([(x, y, z1) for x, y in ring], (0, 0, 1))
        self.face([(x, y, z0) for x, y in reversed(ring)], (0, 0, -1))
        for k in range(n):
            (xa, ya), (xb, yb) = ring[k], ring[(k + 1) % n]
            a = 2 * math.pi * (k + 0.5) / n
            na, nb = (xa / r, (ya - cy) / r, 0), (xb / r, (yb - cy) / r, 0)
            self.face([(xa, ya, z0), (xb, yb, z0), (xb, yb, z1), (xa, ya, z1)], (math.cos(a), math.sin(a), 0), [na, nb, nb, na])

    def check(self):
        """Every triangle's winding (counter-clockwise from outside) must agree with its normal."""
        for l in self.lines:
            if l[0] != 'f': continue
            idx = [int(t.split('/')[0]) - 1 for t in l.split('#')[0].split()[1:]]
            nrm = self.n[int(l.split('#')[1]) - 1]
            a, b, c = (self.v[i] for i in idx)
            u = [b[k] - a[k] for k in range(3)]; w = [c[k] - a[k] for k in range(3)]
            cr = (u[1] * w[2] - u[2] * w[1], u[2] * w[0] - u[0] * w[2], u[0] * w[1] - u[1] * w[0])
            assert sum(cr[k] * nrm[k] for k in range(3)) > -1e-12, f'inverted face {l}'

    def text(self):
        return '\n'.join([f'vt {u:.4f} 0.5' for u, _, _ in ATLAS.values()] + [f'vn {x:.4f} {y:.4f} {z:.4f}' for x, y, z in self.n]
                         + [f'v {x:.4f} {y:.4f} {z:.4f}' for x, y, z in self.v] + [l.split(' #')[0] for l in self.lines]) + '\n'


def glyph_boxes(txt):
    """The number as rectangles (x0, z0, x1, z1) in metres around 0, as read from the front."""
    font = ImageFont.truetype(FONT, 200)
    font.set_variation_by_axes([700, 100]) if hasattr(font, 'set_variation_by_axes') else None
    l, t, r, b = font.getbbox(txt)
    big = Image.new('L', (r - l + 4, b - t + 4)); ImageDraw.Draw(big).text((2 - l, 2 - t), txt, 255, font=font)
    rows = round(TXT_H / PIX); cols = round(big.width * rows / big.height)
    im = big.resize((cols, rows), Image.LANCZOS).point(lambda v: 255 if v > 110 else 0)
    px = im.load(); runs = {}
    for yy in range(rows):
        xx = 0
        while xx < cols:
            if px[xx, yy]:
                s = xx
                while xx < cols and px[xx, yy]: xx += 1
                runs.setdefault((s, xx), []).append(yy)
            xx += 1
    out = []
    for (s, e), ys in runs.items():   # merge equal runs on consecutive rows into one rectangle
        start = prev = ys[0]
        for yy in ys[1:] + [None]:
            if yy is not None and yy == prev + 1:
                prev = yy; continue
            out.append(((s - cols / 2) * PIX, (rows / 2 - prev - 1) * PIX, (e - cols / 2) * PIX, (rows / 2 - start) * PIX))
            if yy is not None: start = prev = yy
    return out


def sign(n):
    o = Obj()
    zc = PLATE_Z + H / 2
    o.cylinder_z(POLE_R, 0, PLATE_Z + H - 0.03, 'rod', cy=-T / 2 - LIFT - POLE_R)  # behind the plate
    o.prism_y(rounded(W, H, R), -T / 2, T / 2, zc, 'black')                       # black plate = the rim
    o.prism_y(rounded(W, H, R), -T / 2 - LIFT, -T / 2, zc, 'rod')                 # bare metal back, no number
    o.prism_y(rounded(W - 2 * RIM, H - 2 * RIM, R - RIM), T / 2, T / 2 + LIFT, zc, 'white')
    for x0, z0, x1, z1 in glyph_boxes(str(n)):
        # from the front (+y) the viewer's right is -x: mirror the number there
        o.box(-x1, T / 2 + LIFT, z0 + zc, -x0, T / 2 + 2 * LIFT, z1 + zc, 'black')
    # Bounds: the game culled the sign while it was still on screen, as if it read the box with two axes
    # swapped (2026-12-30, script camera test). A cube around the sign is right whichever way it is read.
    for mat in ATLAS:
        o.marker((-CUBE, -CUBE, -0.05), mat)
        o.marker((CUBE, CUBE, CUBE), mat)
    o.check()
    return o


# The archetype (.ztyp) is the donor's copied whole, bounds included: bigw_cornhole's 31 cm high box made the
# game cull the 80 cm sign as soon as part of it left the view. Its LOD distance (120), box and sphere, as stored:
DONOR_BOUNDS = bytes.fromhex('0000f04200000000' '52b89ebef6281cbf00000000' 'e17a143ff6281c3f9cc4a03e' '713d0a3e000000009cc4203e' '686e453f')


def fix_bounds(ztyp, o, lod=300.0):
    b = ztyp.read_bytes()
    assert b.count(DONOR_BOUNDS) == 1, f'{ztyp}: donor bounds not found once'
    v = np.array(o.v); lo, hi = v.min(0), v.max(0); c = (lo + hi) / 2
    new = struct.pack('<ff3f3f3ff', lod, 0.0, *lo, *hi, *c, float(np.linalg.norm(hi - c)))
    ztyp.write_bytes(b.replace(DONOR_BOUNDS, new))


def run(*a):
    r = subprocess.run([sys.executable, '-I', *map(str, a)], capture_output=True, text=True)
    if r.returncode:
        raise SystemExit(f'{a}\n{r.stdout}{r.stderr}')
    return r.stdout


def donor():
    """The loose pair without its 16-byte heads, plus their resource flags (as deagle/tools/build_assets.py)."""
    out = []
    for ext in ('.zdr', '.ztyp'):
        b = Path(str(DONOR) + ext).read_bytes(); f = np.frombuffer(b, '<u4', 4)
        p = B / ('donor' + ext); p.write_bytes(b[16:]); out.append((p, f'{f[2]:#x},{f[3]:#x}'))
    return out


def textures():
    """Atlas colour, flat normal and gloss sheets -> .dgtex; returns {slot: texture name}."""
    lst = run(TEX, 'list', '--pool', POOL)
    tpl = lambda kind: '0x' + re.search(r'^\s*\d+ ([0-9A-F]{16}) ' + kind + r'\s+1024x1024 mips 9 mode 0', lst, re.M).group(1)
    col, glo = np.zeros((1024, 1024, 3), np.uint8), np.zeros((1024, 1024, 3), np.uint8)
    for k, (u, c, g) in enumerate(ATLAS.values()):
        x0, x1 = round(k * 1024 / 3), round((k + 1) * 1024 / 3)
        col[:, x0:x1], glo[:, x0:x1] = c, g
    Image.fromarray(col).save(B / 'sign_d.png'); Image.fromarray(glo).save(B / 'sign_s.png')
    Image.new('RGB', (1024, 1024), (128, 128, 255)).save(B / 'sign_n.png')
    Image.new('RGB', (4, 4), (255, 255, 255)).save(B / 'white.png')
    out = B / 'textures'; out.mkdir(exist_ok=True)
    names = {}
    for slot, png, kind, extra in (('DiffuseTex', 'sign_d', 'BC7_UNORM_SRGB', []), ('BumpTex', 'sign_n', 'BC7_UNORM', ['--normal-map']),
                                   ('SpecularTex', 'sign_s', 'BC7_UNORM', [])):
        t = run(TEX, 'add', '--pool', POOL, '--template', tpl(kind), '--png', B / f'{png}.png', '--name', f'pg_{png}', '--out', out / f'pg_{png}.dgtex', *extra)
        names[slot] = re.search(r"added texture '([^']+)'", t).group(1)
    t = run(TEX, 'add', '--pool', POOL, '--template', '0x59932052CC65CBEE', '--png', B / 'white.png', '--name', 'pg_white', '--out', out / 'pg_white.dgtex')
    names['0x2C8D7182'] = re.search(r"added texture '([^']+)'", t).group(1)
    return names


def build(n, d, names):
    (dr, df), (ty, tf) = d
    name = f'pg_sign_{n:02d}'
    obj = B / f'{name}.obj'
    o = sign(n)
    obj.write_text(o.text())
    run(TOOL, '--obj', obj, '--name', name, '--out', B / 'stream', '--donor-dr', dr, '--dr-flags', df, '--donor-typ', ty, '--typ-flags', tf,
        '--donor-model', DONOR.name, '--lod-dist', '40,80,150,9998')
    for slot, tex in names.items():
        run(TEX, 'slot', B / 'stream/addon' / f'{name}.zdr', '--slot', slot, '--texture', tex)
    fix_bounds(B / 'stream/addon' / f'{name}.ztyp', o)
    return name


if __name__ == '__main__':
    d, names = donor(), textures()
    print(names)
    with cf.ThreadPoolExecutor(8) as ex:
        print(' '.join(ex.map(lambda n: build(n, d, names), range(1, 65))))
