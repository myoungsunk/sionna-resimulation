"""python build.py RUN: map ICP truth (archived mapicp.py/truth.py, unchanged) + EKF inputs in the C6 npz format, start = data start."""
import sys, os, pickle; os.environ['OPENBLAS_NUM_THREADS'] = '1'
os.environ['BC2_ROOT'] = '/home/user/r30/root'; os.environ['WORK'] = '/home/user/r30/work'; sys.path.insert(0, '/home/user/r30/code')
import numpy as np, pandas as pd, load
src = open('/home/user/r30/code/ekf_meas.py').read(); a = src.index('def inputs(run):'); b = src.index('def run_ekf('); from load import *; exec(src[a:b])
r = sys.argv[1]
if not os.path.exists(f'/home/user/r30/work/mapicp_{r}.pkl'):
    pickle.dump(load.scans(r), open(f'/home/user/r30/work/scans_{r}.pkl', 'wb')); import mapicp; mapicp.run(r)
from truth import truth
Tr, d = truth(r); U = inputs(r); X = txn(r); X = X[X.ok == True].copy(); X.loc[X.pair_leg != 'A', 'range_direct_m'] = np.nan
S = pd.read_csv(f'/home/user/r30/s/s_{r.replace("_rf", "")}.csv').set_index('txn'); X['s'] = S.s_PRIMARY.reindex(X.txn).to_numpy()
t0 = max(X.t.min(), Tr.t.min())-.5; t1 = min(X.t.max(), Tr.t.max())
np.savez_compressed(f'/home/user/r30/npz/{r}.npz', U=U[['t', 'ds', 'wz']].values, txn=X.txn.to_numpy(int), X=X[['t', 's', 'range_direct_m']].values, Tr=Tr[['t', 'x', 'y', 'yaw']].values, win=[t0, t1])
k = (Tr.t >= t0) & (Tr.t <= t1); q = Tr[k]
print(r, 'delta %.2f deg' % np.rad2deg(d), 'dur %.0f s' % (t1-t0), 'path %.1f m' % np.hypot(np.diff(q.x[::30]), np.diff(q.y[::30])).sum(), 'txn', len(X), 's nan', int(X.s.isna().sum()), 'x %.2f..%.2f y %.2f..%.2f' % (q.x.min(), q.x.max(), q.y.min(), q.y.max()), 'nan truth', int(Tr.isna().any(axis=1).sum()))
