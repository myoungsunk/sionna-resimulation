# cell 12 | run run_3hv4f3tyaab1mp8mfcjje5kd5z | status succeeded | admitted 2026-12-07T08:50:30.799Z
# station별 측정 거리로 높이차와 안테나 지연(거리 bias)을 추정하고, nadir 근처만 썼을 때의 조건수 확인
# group: range: antenna delay, y-offset 가설, two-port ranging 규칙
# NOTE: exported verbatim from the session notebook. Input paths are the session container's staging paths; see README_KO.md.

import numpy as np, pandas as pd
U = '/mnt/user-data/uploads/DATA_FUSION_20261206/'
X_NADIR = 5.3586
pr = pd.read_csv(U + 'rf_probes_r5.csv', low_memory=False, usecols=['new_name', 'rf_dir', 'txn', 'txn_ok', 'range_direct_m', 'probe'])
tx = pr[pr.range_direct_m.notna() & (pr.txn_ok == 1)].drop_duplicates(['new_name', 'rf_dir', 'txn'])
print("transactions with a range:", len(tx), "| range min/median/max: %.3f / %.3f / %.3f m" % (tx.range_direct_m.min(), tx.range_direct_m.median(), tx.range_direct_m.max()))
yp = pd.read_csv(U + 'yaw_points.csv'); yp = yp[(yp.set == 'new') & (yp.is_retry_dir == 0)][['attempt', 'rf_dir', 'station_id', 'psi_deg', 'x0_m', 'y0_cm']]
tx = tx.merge(yp, left_on=['new_name', 'rf_dir'], right_on=['attempt', 'rf_dir'])
pose = tx.groupby(['station_id', 'new_name', 'rf_dir']).agg(r=('range_direct_m', 'median'), sd=('range_direct_m', 'std'), n=('range_direct_m', 'size'), x=('x0_m', 'first'), psi=('psi_deg', 'first')).reset_index()
pose = pose[pose.n >= 10]
S = pose.groupby('station_id').agg(x=('x', 'first'), r=('r', 'mean'), r_yaw_sd=('r', 'std'), r_yaw_min=('r', 'min'), r_yaw_max=('r', 'max'), poses=('r', 'size'), pkt_sd=('sd', 'median')).reset_index().sort_values('x')
S = S[S.poses >= 18]; S['rho'] = S.x - X_NADIR
pd.set_option('display.width', 200)
print(S.round(3).to_string(index=False))
print("within-pose packet sd of range: median %.3f m | spread of the pose median over heading at one station: median sd %.3f m, median (max-min) %.3f m" % (pose.sd.median(), S.r_yaw_sd.median(), (S.r_yaw_max - S.r_yaw_min).median()))
def fit(rho, r, free_x0=False):
    p = np.array([2.0, r.min() - 2.0] + ([0.0] if free_x0 else []))
    for _ in range(200):
        dx = rho - (p[2] if free_x0 else 0.0); d = np.sqrt(p[0] ** 2 + dx ** 2); res = r - (d + p[1])
        J = np.c_[p[0] / d, np.ones_like(d)] if not free_x0 else np.c_[p[0] / d, np.ones_like(d), -dx / d]
        step, *_ = np.linalg.lstsq(J, res, rcond=None); p = p + step
        if np.abs(step).max() < 1e-10: break
    dof = max(len(r) - len(p), 1); s2 = float(res @ res) / dof; C = s2 * np.linalg.inv(J.T @ J)
    return p, np.sqrt(np.diag(C)), float(np.sqrt(np.mean(res ** 2))), (C[0, 1] / np.sqrt(C[0, 0] * C[1, 1])), np.linalg.cond(J)
print("\nfit r = sqrt(h^2 + (x - x0)^2) + b, x0 fixed at P012")
for lim in (0.7, 1.0, 1.5, 2.0, 2.5, 3.5):
    d = S[S.rho.abs() <= lim]
    if len(d) < 4: continue
    p, e, rms, cor, cond = fit(d.rho.values, d.r.values)
    print("|rho|<=%.1f m: n=%2d | h = %.3f +- %.3f m | b = %+.3f +- %.3f m | rms %.3f m | corr(h,b) %+.3f | cond %.0f" % (lim, len(d), p[0], e[0], p[1], e[1], rms, cor, cond))
print("\nsame with x0 free")
for lim in (1.5, 2.0, 2.5, 3.5):
    d = S[S.rho.abs() <= lim]; p, e, rms, cor, cond = fit(d.rho.values, d.r.values, True)
    print("|rho|<=%.1f m: n=%2d | h = %.3f +- %.3f | b = %+.3f +- %.3f | x0 offset = %+.3f +- %.3f m | rms %.3f m" % (lim, len(d), p[0], e[0], p[1], e[1], p[2], e[2], rms))
print("\nif h were known: b from the stations with |rho|<=0.7 m")
d = S[S.rho.abs() <= 0.7]
for h in (2.0, 2.1, 2.2, 2.3, 2.4, 2.5):
    b = d.r.values - np.sqrt(h ** 2 + d.rho.values ** 2); print("h = %.1f m -> b = %+.3f m (sd over %d stations %.3f m)" % (h, b.mean(), len(d), b.std(ddof=1)))
i = S.rho.abs().idxmin(); print("\nnadir station: r = %.3f m, min over heading %.3f, max %.3f" % (S.loc[i, 'r'], S.loc[i, 'r_yaw_min'], S.loc[i, 'r_yaw_max']))
print("station with the smallest mean range:", S.loc[S.r.idxmin(), 'station_id'], "rho = %.2f m" % S.loc[S.r.idxmin(), 'rho'])

