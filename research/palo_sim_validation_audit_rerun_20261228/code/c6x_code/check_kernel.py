import sys, time, numpy as np
from multiprocessing import Pool
from calib import *
import kern
sys.path.insert(0, str(C6/'code')); import ekf
ARMS = [('H0', 0, 0), ('H1', 1, 0), ('H2', 1, 1)]
def f(r):
    D = Data(); c = calibrate(range(22), D, 'visit'); t = time.time()
    o = kern.run(r, [kern.cfg(c, a, b) for _, a, b in ARMS]); t = time.time()-t; res = []
    for i, (a, *_) in enumerate(ARMS):
        d, _, _ = ekf.run(r, a)
        res.append((r, a, round(np.median(o['head'][i]), 4), round(np.median(o['xy'][i]), 3), round(np.median(o['nees'][i]), 3), int(o['mir'][i].sum()),
            '%.1e' % np.abs(o['head'][i]-d.head_rmse).max(), '%.1e' % np.abs(o['xy'][i]-100*d.xy_rmse).max(), '%.1e' % np.abs(o['nees'][i]/d.nees3-1).max(), round(t, 1)))
    return res
if __name__ == '__main__':
    with Pool(2) as p:
        for rs in p.map(f, ['Loop', 'Zigzag']):
            for r in rs: print(*r)
