"""Interpolated slope of the sparse station model (np.gradient at stations, interpolated, 0 outside) against central differences of the
value the model returns; and an H2 replay with the finite-difference slope."""
import sys
from pathlib import Path
import numpy as np, pandas as pd
O = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(O.parents[1] / 'wt_07/research/awpl_dlp_vs_anchors_20261221/code')); import run_compare as rc; km = rc.km
M = rc.MODEL; e = 1e-4; rows = []; near = lambda d: np.abs(d[:, None] - M.dx[None]).min(1) < 2 * e
class FD(km.StationModel):
    def hs(self, x, p): h, _, hp = km.StationModel.hs(self, x, p); f = lambda q: km.StationModel.hs(self, q, p)[0]; return h, (f(x + e) - f(x - e)) / (2 * e), hp
def stat(name, x, p):
    h, hx, hp = M.hs(x, p); fd = (M.hs(x + e, p)[0] - M.hs(x - e, p)[0]) / (2 * e); fp = (M.hs(x, p + e)[0] - M.hs(x, p - e)[0]) / (2 * e); d = x - km.AX1; k = ~near(d); inn = (d > M.dx[0]) & (d < M.dx[-1]); a = k & inn
    rows.append(dict(where=name, n=int(a.sum()), rms_slope_fd=np.sqrt((fd[a] ** 2).mean()), rms_slope_model=np.sqrt((hx[a] ** 2).mean()), rms_diff=np.sqrt(((hx - fd)[a] ** 2).mean()), p95_abs_diff=np.percentile(np.abs(hx - fd)[a], 95), max_abs_diff=np.abs(hx - fd)[a].max(),
        sign_opposite_frac=((hx * fd)[a] < 0).mean(), frac_outside_span=(~inn).mean(), max_abs_diff_dpsi=np.abs(hp - fp).max()))
g, p = (q.ravel() for q in np.meshgrid(km.AX1 + np.linspace(M.dx[0] - .2, M.dx[-1] + .2, 3333), np.deg2rad(np.arange(0, 180, 5.))))
stat('grid x, psi', g, p)
for r, D in rc.DATA.items(): t = D['X'][:, 0]; stat(f'{r} reference poses', D['xr'], np.interp(t, D['Tr'][:, 0], D['Tr'][:, 3]))
T = pd.DataFrame(rows); T.to_csv(O / 'slope_check.csv', index=False, float_format='%.6g'); print(T.to_string())
x, y = np.random.default_rng(0).uniform(-3, 9, (2, 10000)); h, hx, hy = km.hr_anchor(x, y, *rc.A1); f = lambda a, b: km.hr_anchor(a, b, *rc.A1)[0]
print('range model max |analytic - FD|', np.abs(hx - (f(x + e, y) - f(x - e, y)) / (2 * e)).max(), np.abs(hy - (f(x, y + e) - f(x, y - e)) / (2 * e)).max()); Q = []
for r, D in rc.DATA.items():
    for m in ('s_all', 's_rng'):
        for n, mod in (('original', M), ('finite_difference', FD(pd.read_csv(rc.BASE[1], float_precision='round_trip')))):
            o = km.run(D['U'], D['Tr'], D['t0'], D['t1'], D['X'][:, 0], rc.s_series(D, r, 'E0', 0, m), rc.ranges(D, r, 'E0', 'line', 0, 1, 'rate'), [rc.A1], mod, True)
            Q.append(dict(route=r, s_mode=m, slope=n, head_rmse=np.median(o['head_rmse']), head_p95=np.median(o['head_p95']), xy_rmse=np.median(o['xy_rmse']), accept_s=o['accept_s']))
Q = pd.DataFrame(Q); Q.to_csv(O / 'slope_filter.csv', index=False, float_format='%.6g'); print(Q.to_string())
