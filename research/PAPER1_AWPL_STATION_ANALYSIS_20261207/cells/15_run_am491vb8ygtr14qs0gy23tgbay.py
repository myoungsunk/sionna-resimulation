# cell 15 | run run_am491vb8ygtr14qs0gy23tgbay | status succeeded | admitted 2026-12-07T09:05:23.490Z
# 높이차 1.568 m로 포트별 안테나 지연과 거리 구간별 잔차 다시 계산
# group: range: antenna delay, y-offset 가설, two-port ranging 규칙
# NOTE: exported verbatim from the session notebook. Input paths are the session container's staging paths; see README_KO.md.

import numpy as np, pandas as pd
U = '/mnt/user-data/uploads/DATA_FUSION_20261206/'
X_NADIR, H = 5.3586, 1.568
cols = ['new_name', 'rf_dir', 'txn', 'txn_ok', 'pair_leg', 'range_a_direct_m', 'range_b_direct_m']
pr = pd.read_csv(U + 'rf_probes_r5.csv', low_memory=False, usecols=cols)
yp = pd.read_csv(U + 'yaw_points.csv'); yp = yp[(yp.set == 'new') & (yp.is_retry_dir == 0)][['attempt', 'rf_dir', 'station_id', 'nominal_deg', 'x0_m', 'fp_D']]
tx = pr[pr.txn_ok == 1].drop_duplicates(['new_name', 'rf_dir', 'txn']).merge(yp, left_on=['new_name', 'rf_dir'], right_on=['attempt', 'rf_dir'])
tx['rho'] = tx.x0_m - X_NADIR; tx['true'] = np.sqrt(H ** 2 + tx.rho ** 2)
def st(sub, col, lim=0.7):
    d = sub[sub[col].notna()].copy(); d['b'] = d[col] - d['true']
    g = d.groupby('station_id').agg(rho=('rho', 'first'), b=('b', 'median'), n=('b', 'size')).reset_index(); g = g[g.n >= 5]
    return g[g.rho.abs() <= lim] if lim else g
print("h = %.3f m, stations within 0.7 m of nadir" % H)
for lab, sub, col in (('A port, heading 0', tx[tx.nominal_deg == 0], 'range_a_direct_m'), ('A port, heading 180', tx[tx.nominal_deg == 180], 'range_a_direct_m'), ('A port, heading 0 and 180', tx[tx.nominal_deg.isin([0, 180])], 'range_a_direct_m'),
                      ('B port, heading 90 and 270', tx[tx.nominal_deg.isin([90, 270])], 'range_b_direct_m'), ('B port, heading 0 (cross-polarized)', tx[tx.nominal_deg == 0], 'range_b_direct_m')):
    g = st(sub, col); print("%-36s n=%d | b median %+.3f m, mean %+.3f, sd over stations %.3f, range %+.3f..%+.3f" % (lab, len(g), g.b.median(), g.b.mean(), g.b.std(ddof=1), g.b.min(), g.b.max()))
# residual versus offset with the stronger (co-polarized) port only
co = pd.concat([tx[tx.nominal_deg.isin([0, 180])].assign(r=lambda d: d.range_a_direct_m, port='A'), tx[tx.nominal_deg.isin([90, 270])].assign(r=lambda d: d.range_b_direct_m, port='B')])
co = co[co.r.notna()]; co['b'] = co.r - co['true']
g = co.groupby(['station_id', 'port']).agg(rho=('rho', 'first'), b=('b', 'median'), n=('b', 'size')).reset_index(); g = g[g.n >= 8]
g['bin'] = pd.cut(g.rho, [-3.6, -2.5, -1.5, -0.7, 0.7, 1.5, 2.5, 3.6])
print("\nco-polarized port, b = range - sqrt(h^2 + rho^2) by offset from nadir")
print(g.groupby('bin', observed=True).agg(stations=('b', 'size'), b_median=('b', 'median'), b_min=('b', 'min'), b_max=('b', 'max')).round(3).to_string())
b0 = g[g.rho.abs() <= 0.7].b.median(); g['res'] = g.b - b0
print("b at nadir (both ports, co-polarized): %+.3f m | residual after removing it: rms %.3f m over all stations, %.3f m within 1.5 m, max |res| %.3f m" % (b0, np.sqrt(np.mean(g.res ** 2)), np.sqrt(np.mean(g.res[g.rho.abs() <= 1.5] ** 2)), g.res.abs().max()))
# free fit of h with the co-polarized port
S = g.groupby('station_id').agg(rho=('rho', 'first'), r=('b', 'mean')).reset_index(); S['r'] = S.r + np.sqrt(H ** 2 + S.rho ** 2)
def fit(rho, r):
    p = np.array([1.5, r.min() - 1.5])
    for _ in range(200):
        d = np.sqrt(p[0] ** 2 + rho ** 2); res = r - (d + p[1]); J = np.c_[p[0] / d, np.ones_like(d)]; s_, *_ = np.linalg.lstsq(J, res, rcond=None); p = p + s_
        if np.abs(s_).max() < 1e-10: break
    C = float(res @ res) / (len(r) - 2) * np.linalg.inv(J.T @ J); return p, np.sqrt(np.diag(C)), float(np.sqrt(np.mean(res ** 2)))
p, e, rms = fit(S.rho.values, S.r.values); print("free fit with the co-polarized port, all stations: h = %.3f +- %.3f m, b = %+.3f +- %.3f m, rms %.3f m" % (p[0], e[0], p[1], e[1], rms))
res_fixed = S.r - np.sqrt(H ** 2 + S.rho ** 2) - b0; print("fixed h = %.3f, b = %+.3f: rms %.3f m; residual at |rho|>2.5 m: %s" % (H, b0, np.sqrt(np.mean(res_fixed ** 2)), np.round(res_fixed[S.rho.abs() > 2.5].values, 3).tolist()))

