"""Is the B real_all vs step 1 Part A difference only the CSV time rounding? Same slots, unrounded times."""
from policy import *; import pandas as pd
D = pd.read_csv(KIT.parents[1]/'out/by_seed.csv').query("route=='B' and combo=='real_all'"); P = pd.read_csv(KIT.parent/'step1_by_seed.csv').query("part=='A' and route=='B'")
z = load('B'); d = np.load(KIT.parent/'X_B.npz'); X = z['X']; w = z['win']; k = (X[:, 0] >= w[0]) & (X[:, 0] <= w[1]); t = np.interp(d['txn'], z['txn'][k], X[k, 0]); u = z['U'][:, 0]
print('RF slots assigned to another motion sample by rounding:', int((np.searchsorted(u, t) != np.searchsorted(u, d['t'])).sum()))
for p in ('fixed', 'turn', 'both'):
    m, _ = grid_score(replay(z, p, np.c_[t, d['s_real'], d['r_real']]), z); a, b = (v[v.policy == p].sort_values('seed') for v in (D, P)); print(p, 'exact time vs step1', np.abs(m['head_rmse']-b.head_rmse.values).max(), '| rounded vs step1', np.abs(a.head_rmse.values-b.head_rmse.values).max(), 'fail grid points changed', np.round(np.abs(a.fail_pct.values-b.fail_pct.values)*7.87, 3).max())
