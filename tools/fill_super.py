"""Fill every spot of the garage with a super car in random factory paints, finish and wrap.

Paint/wrap items come from each model's own preset parts (Kerosene's tables, read from the game
files), so they fit that car. The script's apply_paint adds every code in `p` on spawn.
Usage: python fill_super.py [--write]   (writes the live storage; back it up first)
"""
import json, random, re, sys
from mm3 import mmh3_x64_128


def mm3_64(name):
    return mmh3_x64_128(name.lower().encode())[0]

K = 'D:/Coding/GTA6Mods/_extracted/scripts/Kerosene-0.14.5-alpha-victory-darner/mods/Kerosene/'
STORE = 'C:/Users/cbuch/AppData/Local/VODKA/scripts/.data/parking_garage.json'
SUPER = ['tempesta', 'emerus', 'furia', 'thrax', 'vitello', 'zorrusso', 'italirsx', 'coquette4', 'cheetah2', 'infernus2']
SPORT = ['comet7', 'banshee', 'carbonizzare', 'jugular', 'neon', 'growler']
WRAP = re.compile(r'^Livery \d+$|Stripe|Racer|Raceway|Sponsor', re.I)
NOT_WRAP = re.compile(r'Rim|Seat|Brake|Hood|Roof|Splitter|Diffuser|Tips|Control|Layer|Race Prep', re.I)

names, parts = {}, {}
for l in open(K + 'vehicle_parts.txt', encoding='utf8'):
    if l.startswith('P|'):
        _, h, n = l.rstrip('\n').split('|', 2)
        names[int(h, 16)] = n
for l in open(K + 'vehicle_model_parts.txt', encoding='utf8'):
    if '|' in l and not l.startswith('#'):
        m, r = l.strip().split('|', 1)
        parts[m] = [int(x, 16) for x in r.split(',')]


def pool(model, test):
    return [h for h in parts[model] if test(names.get(h, ''))]


def look(model, rng):
    paint = pool(model, lambda n: re.fullmatch(r'Paint \d+', n))
    finish = pool(model, lambda n: re.fullmatch(r'Paint Type \d+', n))
    wrap = pool(model, lambda n: WRAP.search(n) and not NOT_WRAP.search(n))
    pick = rng.sample(paint, 2) + [rng.choice(finish)]
    if wrap and rng.random() < 0.6:
        pick.append(rng.choice(wrap))
    return '.'.join('%x' % h for h in pick)


def lineup(n, rng):
    cars = SUPER * (n // len(SUPER))
    cars += rng.sample(SPORT, min(len(SPORT), n - len(cars)))
    cars += rng.sample(SUPER, n - len(cars))
    rng.shuffle(cars)
    return cars


if __name__ == '__main__':
    rng = random.Random()
    d = json.load(open(STORE))
    n = len(d['spots'])
    models = lineup(n, rng)
    assert len(models) == n and all(m in parts for m in models)
    d['cars'] = [{'m': '0x%016X' % mm3_64(m), 'p': look(m, rng)} for m in models]
    d['bought'] = True
    for i, (m, c) in enumerate(zip(models, d['cars']), 1):
        print(i, m, c['p'], [names.get(int(x, 16)) for x in c['p'].split('.')])
    if '--write' in sys.argv:
        json.dump(d, open(STORE, 'w'))
        print('written', n)
