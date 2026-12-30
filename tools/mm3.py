"""mm3_64(name): MurmurHash3 x64 128 of the model name, low 64 bits (VISE model hash)."""
import sys
import struct

MASK = (1 << 64) - 1


def rotl(x, r):
    return ((x << r) | (x >> (64 - r))) & MASK


def fmix64(k):
    k ^= k >> 33
    k = (k * 0xFF51AFD7ED558CCD) & MASK
    k ^= k >> 33
    k = (k * 0xC4CEB9FE1A85EC53) & MASK
    k ^= k >> 33
    return k


def mmh3_x64_128(data: bytes, seed: int = 0):
    length = len(data)
    nblocks = length // 16
    h1 = seed & MASK
    h2 = seed & MASK
    c1 = 0x87C37B91114253D5
    c2 = 0x4CF5AD432745937F
    for i in range(nblocks):
        k1, k2 = struct.unpack_from('<QQ', data, i * 16)
        k1 = (k1 * c1) & MASK
        k1 = rotl(k1, 31)
        k1 = (k1 * c2) & MASK
        h1 ^= k1
        h1 = rotl(h1, 27)
        h1 = (h1 + h2) & MASK
        h1 = (h1 * 5 + 0x52DCE729) & MASK
        k2 = (k2 * c2) & MASK
        k2 = rotl(k2, 33)
        k2 = (k2 * c1) & MASK
        h2 ^= k2
        h2 = rotl(h2, 31)
        h2 = (h2 + h1) & MASK
        h2 = (h2 * 5 + 0x38495AB5) & MASK
    tail = data[nblocks * 16:]
    k1 = 0
    k2 = 0
    tlen = len(tail)
    if tlen > 8:
        for j in range(tlen - 1, 7, -1):
            k2 = (k2 << 8) | tail[j]
    if tlen > 0:
        for j in range(min(tlen, 8) - 1, -1, -1):
            k1 = (k1 << 8) | tail[j]
        k1 = (k1 * c1) & MASK
        k1 = rotl(k1, 31)
        k1 = (k1 * c2) & MASK
        h1 ^= k1
    if tlen > 8:
        k2 = (k2 * c2) & MASK
        k2 = rotl(k2, 33)
        k2 = (k2 * c1) & MASK
        h2 ^= k2
    h1 ^= length
    h2 ^= length
    h1 = (h1 + h2) & MASK
    h2 = (h2 + h1) & MASK
    h1 = fmix64(h1)
    h2 = fmix64(h2)
    h1 = (h1 + h2) & MASK
    h2 = (h2 + h1) & MASK
    return h1, h2


if __name__ == '__main__':
    for name in sys.argv[1:]:
        h1, h2 = mmh3_x64_128(name.encode())
        print(name, '0x%016X' % h1)
