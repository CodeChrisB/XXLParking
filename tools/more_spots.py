"""python -I more_spots.py [--write] : the 13 bays found 2026-12-30 beyond the first 38 (80 m top shot, tools/grid_crop.py).
South arc slots n = 2, 5, 12 (grid 212.31 + n*5.42 deg, r 38.6, nose out); east row below 36 (dividers d3..d9);
City Hall apron (4 bays, two disabled pairs with a hatched aisle each, nose to the building)."""
import json, math, sys
CX, CY, GZ, CAMZ = -992.91, -2130.52, 2.3, 80.3
S = 2 * (CAMZ - GZ) * math.tan(math.radians(30)) / 1080
def world(px, py, x0, y0):   # 4x crop pixel -> world
    return CX + ((px / 4 + x0) - 960) * S, CY - ((py / 4 + y0) - 540) * S
def heading(fx, fy):         # nose direction -> entity heading (forward = (-sin h, cos h))
    return math.atan2(-fx, fy)
new = []
for n in (2, 5, 12):
    a = math.radians(212.31 + n * 5.42)
    new.append((CX + 38.6 * math.cos(a), CY + 38.6 * math.sin(a), GZ, a - math.pi / 2))
# east row: divider front end (aisle side) and back end (curb), crop 1300,400
D = [((335, 650), (575, 655)), ((335, 800), (560, 820)), ((325, 955), (560, 990)), ((295, 1100), (535, 1180)),
     ((255, 1245), (475, 1350)), ((185, 1380), (400, 1495)), ((110, 1520), (310, 1640))]
D = [(world(*f, 1300, 400), world(*b, 1300, 400)) for f, b in D]
for (f0, b0), (f1, b1) in zip(D, D[1:]):
    fm = ((f0[0] + f1[0]) / 2, (f0[1] + f1[1]) / 2); bm = ((b0[0] + b1[0]) / 2, (b0[1] + b1[1]) / 2)
    dx, dy = bm[0] - fm[0], bm[1] - fm[1]; L = math.hypot(dx, dy); ux, uy = dx / L, dy / L
    # centre 2.4 m in front of the curb end, along the bay
    new.append((bm[0] - ux * 2.4, bm[1] - uy * 2.4, GZ, heading(ux, uy)))
# City Hall apron: blue lines found by find_lines.py 1060 760 1320 960 blue (start = ring side, end = building side):
# left edge, aisle 1 (2 lines), middle divider (only its inner half shows), aisle 2 (2 lines), right edge.
L = {'left': ((-983.23, -2162.88), (-982.40, -2165.49)), 'a1': ((-980.02, -2161.86), (-978.37, -2165.49)),
     'a1b': ((-979.00, -2161.31), (-976.27, -2165.38)), 'mid': ((-974.00, -2161.14), (-972.98, -2162.88)),
     'a2': ((-972.16, -2157.22), (-969.37, -2161.36)), 'a2b': ((-971.89, -2156.54), (-967.87, -2159.93)),
     'right': ((-968.46, -2154.02), (-965.17, -2157.07))}
dirs = [((e[0] - s0[0]), (e[1] - s0[1])) for k, (s0, e) in L.items() if k in ('a1', 'a1b', 'a2', 'a2b', 'right')]
nx, ny = sum(d[0] for d in dirs), sum(d[1] for d in dirs); m = math.hypot(nx, ny); nx, ny = nx / m, ny / m   # into the bay
ux, uy = -ny, nx
if ux < 0: ux, uy = -ux, -uy                                                                                 # along the front
O = L['left'][0]
st = lambda k: ((L[k][0][0] - O[0]) * ux + (L[k][0][1] - O[1]) * uy)                                          # along the front
depth = sum((L[k][0][0] - O[0]) * nx + (L[k][0][1] - O[1]) * ny for k in ('a1', 'a1b', 'a2', 'a2b', 'right')) / 5  # front edge
for s0, s1 in ((0.0, st('a1')), (st('a1b'), st('mid')), (st('mid'), st('a2')), (st('a2b'), st('right'))):
    c = (s0 + s1) / 2
    new.append((O[0] + ux * c + nx * (depth + 2.5), O[1] + uy * c + ny * (depth + 2.5), GZ, heading(nx, ny)))
new = [[round(x, 2), round(y, 2), round(z, 2), round(h, 4)] for x, y, z, h in new]
for p in new: print(p)
if '--write' in sys.argv:
    f = r'C:\Users\cbuch\AppData\Local\VODKA\scripts\.data\parking_garage.json'
    d = json.load(open(f))
    assert len(d['spots']) == 38, len(d['spots'])
    d['spots'] += new; d['cars'] = d['cars'] + [False] * (len(d['spots']) - len(d['cars']))
    json.dump(d, open(f, 'w')); print('written:', len(d['spots']), 'spots')
