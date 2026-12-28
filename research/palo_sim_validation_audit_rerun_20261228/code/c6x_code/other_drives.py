"""Confirmatory run of the fixed rule (nadir + one station beyond 2.4 m on each side, all 12 combinations) on the other recorded drives."""
import os; os.environ['OPENBLAS_NUM_THREADS'] = '1'
import numpy as np, pandas as pd
from multiprocessing import Pool
from calib import *; import kern; import range_valid; from subsets import NOM
I = Path(__file__).resolve().parent.parent/'inputs_r30'
SRC = dict(Loop=C6/'inputs/Loop.npz', Zigzag=C6/'inputs/Zigzag.npz', B=I/'B_box.npz', **{k: I/f'{k}_rf.npz' for k in ('b_seam055', 'c2a', 'c2s', 'c2t', 'c2orig')})
SRC['Loop@data'] = I/'b_loop3_rf.npz'
def load(name, start):
    p = SRC['Loop@data'] if (name, start) == ('Loop', 'data') else SRC[name]
    with np.load(p, allow_pickle=False) as f: U, X, T, (t0, t1) = f['U'], f['X'], f['Tr'], f['win']
    if start == 'data': t0, t1 = max(X[0, 0], T[0, 0])-.5, min(X[-1, 0], T[-1, 0])
    return U[(U[:, 0] >= t0) & (U[:, 0] <= t1)], range_valid.clean(X[(X[:, 0] >= t0) & (X[:, 0] <= t1)]), T
L = [i for i in range(22) if KNOT[i] < -2.4]; R = [i for i in range(22) if KNOT[i] > 2.4]
SETS = [('ends3', (i, 11, j)) for i in L for j in R]+[('other3', (i, 11, j)) for i in range(11) for j in range(12, 22) if not (i in L and j in R)]+[(f'nominal{n}', tuple(s)) for n, s in NOM.items()]
JOBS = [(d, 'data') for d in ('Loop', 'B', 'b_seam055', 'c2a', 'c2s', 'Zigzag', 'c2orig', 'c2t')]+[(d, 'box') for d in ('Loop', 'B', 'Zigzag')]
def f(a):
    name, start = a; kern._IN[name] = load(*a); D = Data(); c22 = calibrate(range(22), D)
    C = [calibrate(s, D) for _, s in SETS]; cf = [kern.cfg(c22, 0, 0), kern.cfg(c22, 1, 0), kern.cfg(calibrate(range(22), D, 'visit'))]+[kern.cfg(c) for c in C]
    lab = [('H0', ()), ('H1', ()), ('H2_22_C6folds', tuple(range(22)))]+SETS
    o = kern.run(name, cf); h, p = o['head'], o['xy']
    return [dict(drive=name, start=start, set=k, stations='-'.join(map(str, s)), head=np.median(h[i]), head_q25=np.quantile(h[i], .25), head_q75=np.quantile(h[i], .75), xy=np.median(p[i]), mirror=int(o['mir'][i].sum()), nees3=np.median(o['nees'][i]), nis_s=o['nis'][1, i]) for i, (k, s) in enumerate(lab)]
if __name__ == '__main__':
    with Pool(4) as p: d = pd.DataFrame(sum(p.map(f, JOBS, chunksize=1), []))
    d.to_csv('../results/other_drives_all.csv', index=False); T = []
    for (n, s), g in d.groupby(['drive', 'start'], sort=False):
        v = lambda k: g[g.set == k].iloc[0]; h0, h1, h2 = v('H0'), v('H1'), v('nominal22'); bh, bx = min(h0['head'], h1['head']), min(h0.xy, h1.xy)
        e, o = g[g.set == 'ends3'], g[g.set == 'other3']; w = lambda q: ((q['head'] < bh) & (q.xy < bx))
        T.append(dict(drive=n, start=s, H0=h0['head'], H1=h1['head'], H2_22=h2['head'], ends_med=e['head'].median(), ends_min=e['head'].min(), ends_max=e['head'].max(), other_med=o['head'].median(), nom7=v('nominal7')['head'], nom5=v('nominal5')['head'], nadir=v('nominal1')['head'],
            H0_xy=h0.xy, H1_xy=h1.xy, H2_22_xy=h2.xy, ends_xy=e.xy.median(), ends_xy_max=e.xy.max(), ends_win=w(e).sum(), ends_win_head=(e['head'] < bh).sum(), ends_win_xy=(e.xy < bx).sum(), other_win=w(o).mean(), win22=bool(w(g[g.set == 'nominal22']).iloc[0]), H1_mirror=h1.mirror, ends_mirror=e.mirror.max(), nees22=h2.nees3, nees_ends=e.nees3.median()))
    T = pd.DataFrame(T); T.round(3).to_csv('../results/other_drives_summary.csv', index=False); pd.set_option('display.width', 250, 'display.max_columns', 40); print(T.round(2).T.to_string())
