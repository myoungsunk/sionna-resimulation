# cell 13 | run run_4nrvb8ck3mstteeewybpvv0s36 | status succeeded | admitted 2026-12-07T08:54:36.644Z
# heading 0° 자세의 측정 거리만으로 높이차 1.20 m와 1.24 m에서 안테나 지연(거리 bias) 계산
# group: range: antenna delay, y-offset 가설, two-port ranging 규칙
# NOTE: exported verbatim from the session notebook. Input paths are the session container's staging paths; see README_KO.md.

import numpy as np, pandas as pd
U = '/mnt/user-data/uploads/DATA_FUSION_20261206/'
X_NADIR = 5.3586
pr = pd.read_csv(U + 'rf_probes_r5.csv', low_memory=False, usecols=['new_name', 'rf_dir', 'txn', 'txn_ok', 'pair_leg', 'range_direct_m', 'range_a_direct_m', 'range_b_direct_m'])
tx = pr[pr.range_direct_m.notna() & (pr.txn_ok == 1)].drop_duplicates(['new_name', 'rf_dir', 'txn'])
yp = pd.read_csv(U + 'yaw_points.csv'); yp = yp[(yp.set == 'new') & (yp.is_retry_dir == 0)][['attempt', 'rf_dir', 'station_id', 'nominal_deg', 'psi_deg', 'x0_m']]
tx = tx.merge(yp, left_on=['new_name', 'rf_dir'], right_on=['attempt', 'rf_dir'])
z = tx[tx.nominal_deg == 0]
print("heading-0 transactions:", len(z), "| by ranging leg:", z.pair_leg.value_counts().to_dict(), "| actual psi at nominal 0: %.1f .. %.1f deg" % (z.psi_deg.min(), z.psi_deg.max()))
def table(sub, col):
    g = sub[sub[col].notna()].groupby(['station_id', 'new_name']).agg(x=('x0_m', 'first'), r=(col, 'median'), sd=(col, 'std'), n=(col, 'size')).reset_index()
    g = g[g.n >= 8]; S = g.groupby('station_id').agg(x=('x', 'mean'), r=('r', 'mean'), attempts=('r', 'size'), att_spread=('r', lambda v: v.max() - v.min()), pkt_sd=('sd', 'median')).reset_index().sort_values('x')
    S['rho'] = S.x - X_NADIR; return S
def fit(rho, r):
    p = np.array([1.2, r.min() - 1.2])
    for _ in range(200):
        d = np.sqrt(p[0] ** 2 + rho ** 2); res = r - (d + p[1]); J = np.c_[p[0] / d, np.ones_like(d)]; st, *_ = np.linalg.lstsq(J, res, rcond=None); p = p + st
        if np.abs(st).max() < 1e-10: break
    C = float(res @ res) / max(len(r) - 2, 1) * np.linalg.inv(J.T @ J); return p, np.sqrt(np.diag(C)), float(np.sqrt(np.mean(res ** 2)))
pd.set_option('display.width', 200)
for name, col in (('all legs', 'range_direct_m'), ('leg A (port A ranging)', 'range_a_direct_m'), ('leg B (port B ranging)', 'range_b_direct_m')):
    S = table(z, col); print("\n==", name, "| stations:", len(S))
    if name == 'all legs': print(S.round(3).to_string(index=False))
    for h in (1.20, 1.24):
        S['b'] = S.r - np.sqrt(h ** 2 + S.rho ** 2)
        for lim in (0.7, 1.0, 1.5, 3.5):
            d = S[S.rho.abs() <= lim]; print("h = %.2f m, |rho|<=%.1f m: n=%2d | b = %+.3f m, sd over stations %.3f m, range %+.3f..%+.3f" % (h, lim, len(d), d.b.mean(), d.b.std(ddof=1), d.b.min(), d.b.max()))
    p, e, rms = fit(S.rho.values, S.r.values); print("free fit, all stations: h = %.3f +- %.3f m, b = %+.3f +- %.3f m, rms %.3f m" % (p[0], e[0], p[1], e[1], rms))
    d = S[S.rho.abs() <= 1.5]; p, e, rms = fit(d.rho.values, d.r.values); print("free fit, |rho|<=1.5 m: h = %.3f +- %.3f m, b = %+.3f +- %.3f m, rms %.3f m" % (p[0], e[0], p[1], e[1], rms))
    if name == 'all legs':
        S['b124'] = S.r - np.sqrt(1.24 ** 2 + S.rho ** 2); print("residual b(h=1.24) by station:", dict(zip(S.rho.round(2), S.b124.round(3))))
        print("packet sd of range at heading 0: median %.3f m | spread between attempts at one station: median %.3f m" % (S.pkt_sd.median(), S.att_spread[S.attempts > 1].median()))

