"""Exploratory: fewer headings per station. Loop and Zigzag, K3, full (all calibration from the thinned data)."""
import os; os.environ['OPENBLAS_NUM_THREADS'] = '1'
import numpy as np, pandas as pd
from multiprocessing import Pool
from calib import *; import kern; from subsets import NOM
E = [(i, 11, j) for i in range(11) for j in range(12, 22) if abs(KNOT[i]) > 2.4 and abs(KNOT[j]) > 2.4]
SETS = [('22', NOM[22]), ('7', NOM[7])]+[('3 ends', s) for s in E]; J = [(r, m, o) for r in ('Loop', 'Zigzag') for m in (1, 2, 4, 6) for o in range(min(m, 4))]
def f(a):
    r, m, o = a; D = Data(m, o); C = [calibrate(s, D) for _, s in SETS]; q = kern.run(r, [kern.cfg(c) for c in C])
    return [dict(route=r, headings=36//m, offset=o, set=k, stations='-'.join(map(str, s)), head=np.median(q['head'][i]), xy=np.median(q['xy'][i]), mirror=q['mir'][i].sum()) for i, (k, s) in enumerate(SETS)]
if __name__ == '__main__':
    with Pool(4) as p: d = pd.DataFrame(sum(p.map(f, J, chunksize=1), []))
    d.to_csv('../results/fewer_headings.csv', index=False)
    print(d.groupby(['set', 'route', 'headings']).agg(n=('head', 'size'), head_med=('head', 'median'), head_max=('head', 'max'), xy_med=('xy', 'median'), mirror=('mirror', 'max')).round(2).to_string())
