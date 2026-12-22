"""Which property of the Loop range data makes DR+range (H1) diverge? Offline replay of the paper filter, inputs read-only.
Range is rebuilt as model(reference pose) + residual, where the residual keeps or drops (a) its mean bias, (b) its time order.
usage: python -B -X utf8 cause.py <variant>      variants: actual demean shuffleN shuffle_demeanN perfect  (N = shuffle seed)"""
import sys, shutil, re
from pathlib import Path
import numpy as np, pandas as pd
sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
C6 = Path('C:/Users/Myoungsun Kim/Documents/Codex/2026-12-15/cir-1-2-data-b-c2/work/awpl_c6_release_20261217/research/awpl_c6_range_error_20261217')
sys.path[:0] = [str(C6 / 'code')]
import ekf
v = sys.argv[1]
root = HERE / 'variants' / v
(root / 'inputs').mkdir(parents=True); (root / 'calibration').mkdir()
shutil.copy(C6 / 'calibration/stations_22.csv', root / 'calibration')
z = dict(np.load(C6 / 'inputs/Loop.npz', allow_pickle=False)); X = z['X'].copy(); Tr = z['Tr']
M = ekf.Model(pd.read_csv(C6 / 'calibration/stations_22.csv', float_precision='round_trip'))
x, y = (np.interp(X[:, 0], Tr[:, 0], Tr[:, k]) for k in (1, 2))
pred = M.hr(x, y)[0]
ok = np.isfinite(X[:, 2]) & (X[:, 2] > .5) & (X[:, 2] < 15) & (X[:, 0] >= z['win'][0]) & (X[:, 0] <= z['win'][1])
e = (X[:, 2] - pred)[ok]
seed = int(re.search(r'\d+$', v).group()) if re.search(r'\d+$', v) else None
if 'demean' in v: e = e - e.mean()
if 'shuffle' in v: e = np.random.default_rng(seed).permutation(e)
if v == 'perfect': e = np.zeros_like(e)
X[ok, 2] = pred[ok] + e
if v == 'actual': assert np.abs(X[ok, 2] - z['X'][ok, 2]).max() < 1e-12
z['X'] = X; np.savez(root / 'inputs/Loop.npz', **z)
ekf.ROOT = root
rows = []
for arm in ('H1', 'H2'):
    per, tr, _ = ekf.run('Loop', arm)
    h = np.abs(tr['h']); t = tr['t'] - tr['t'][0]
    first = [float(t[np.argmax(c)]) if c.any() else np.nan for c in (h > 30).T]
    rows.append(dict(variant=v, arm=arm, n_range=int(ok.sum()), resid_mean_cm=100 * e.mean(), resid_rms_cm=100 * np.sqrt((e**2).mean()),
                     resid_lag1=float(np.corrcoef(e[1:], e[:-1])[0, 1]) if e.std() > 0 else np.nan,
                     heading_rmse_deg=per.head_rmse.median(), position_rmse_cm=100 * per.xy_rmse.median(), mirror_seeds=int(per.mirror.sum()),
                     heading_rmse_min=per.head_rmse.min(), heading_rmse_max=per.head_rmse.max(), median_first_time_over_30deg_s=float(np.nanmedian(first)) if np.isfinite(first).any() else np.nan))
    print(rows[-1], flush=True)
pd.DataFrame(rows).to_csv(HERE / f'result_{v}.csv', index=False)
