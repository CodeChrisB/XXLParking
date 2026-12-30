from PIL import Image
im = Image.open(r'C:\Users\cbuch\AppData\Local\Temp\polar2.png').convert('L')
W, H = im.size
px = im.load()


def profile(ytop, ybot):
    return [sum(px[i, j] for j in range(ytop, ybot)) / (ybot - ytop) for i in range(W)]


def find_peaks(prof, minsep, over):
    sm = [sum(prof[(i + k) % W] for k in range(-2, 3)) / 5 for i in range(W)]
    mu = sum(sm) / len(sm)
    out = []
    for i in range(W):
        if sm[i] > sm[(i - 1) % W] and sm[i] >= sm[(i + 1) % W] and sm[i] > mu + over:
            if out and i - out[-1] < minsep:
                if sm[i] > sm[out[-1]]:
                    out[-1] = i
                continue
            out.append(i)
    return [(i, round(sm[i])) for i in out], round(mu)


for name, ytop, ybot, over in (('inner', 45, 92, 8),):
    p = profile(ytop, ybot)
    pk, mu = find_peaks(p, 22, over)
    xs = [i for i, v in pk]
    print(name, 'mean', mu, 'n', len(pk))
    print([(i, round(i * 0.25, 2), v) for i, v in pk])
    gaps = [(xs[(k + 1) % len(xs)] - xs[k]) % W for k in range(len(xs))]
    print('gaps', gaps, 'mean', round(sum(gaps) / len(gaps), 1))
