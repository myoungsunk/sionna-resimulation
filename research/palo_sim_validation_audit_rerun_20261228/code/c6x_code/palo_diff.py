"""Why the PALO revalidation numbers (Round 9 settings) differ: 8-drive means with the C6 settings and with kappa_r = 1 (range noise not inflated, as in Round 9)."""
import os; os.environ['OPENBLAS_NUM_THREADS'] = '1'
import numpy as np, pandas as pd
from multiprocessing import Pool
from other_drives import *
Q = [(k, s) for k, s in SETS if k in ('ends3', 'nominal22', 'nominal11', 'nominal7', 'nominal5')]
def g(a):
    n, st = a; kern._IN[n] = load(n, st); D = Data(); out = []
    for lab, kr in (('C6', None), ('kappa_r=1', 1.0)):
        C = [calibrate(s, D) for _, s in Q]; C = [dict(c, kr=kr or c['kr']) for c in C]; o = kern.run(n, [kern.cfg(c) for c in C]+[kern.cfg(C[0], 1, 0)])
        out += [dict(drive=n, setting=lab, set=k, head=np.median(o['head'][i]), xy=np.median(o['xy'][i])) for i, k in enumerate([k for k, _ in Q]+['H1'])]
    return out
if __name__ == '__main__':
    with Pool(4) as p: d = pd.DataFrame(sum(p.map(g, JOBS[:8], chunksize=1), []))
    m = d.groupby(['setting', 'set', 'drive'])['head'].median().unstack('drive'); m['mean'] = m.mean(axis=1); m.round(3).to_csv('../results/palo_difference.csv'); print(m.round(2).to_string())
