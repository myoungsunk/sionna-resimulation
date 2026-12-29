import numpy as np
from itertools import product
NAD, N = 11, 22
NOM = {22: list(range(22)), 11: list(range(1, 22, 2)), 7: list(range(2, 22, 3)), 5: list(range(3, 22, 4)), 3: [4, 11, 18], 1: [11]}
def random_sets(seed=20261224, m=200):
    g = np.random.default_rng(seed); out = []
    for n in (11, 7, 5):
        h = (n-1)//2; seen = set()
        while len(seen) < m: seen.add(tuple(sorted([NAD, *g.choice(11, h, replace=False), *(12+g.choice(10, h, replace=False))])))
        out += [('random', n, s) for s in sorted(seen)]
    return out
def all_sets():
    return [('nominal', n, tuple(s)) for n, s in NOM.items()]+random_sets()+[('random', 3, (i, NAD, j)) for i, j in product(range(11), range(12, 22))]+[('random', 1, (i,)) for i in range(22)]
