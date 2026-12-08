# cell 16 | run run_cdsbqcb6et10bj0tm2w7afg91c | status succeeded | admitted 2026-12-07T09:09:27.579Z
# anchor와 sweep 직선 사이의 y 오프셋을 가정했을 때 거리 잔차가 줄어드는지 계산
# group: range: antenna delay, y-offset 가설, two-port ranging 규칙
# NOTE: exported verbatim from the session notebook. Input paths are the session container's staging paths; see README_KO.md.

import numpy as np, pandas as pd
U = '/mnt/user-data/uploads/DATA_FUSION_20261206/'
X_NADIR, H = 5.3586, 1.568
pr = pd.read_csv(U + 'rf_probes_r5.csv', low_memory=False, usecols=['new_name', 'rf_dir', 'txn', 'txn_ok', 'range_a_direct_m', 'range_b_direct_m'])
yp = pd.read_csv(U + 'yaw_points.csv'); yp = yp[(yp.set == 'new') & (yp.is_retry_dir == 0)][['attempt', 'rf_dir', 'station_id', 'nominal_deg', 'x0_m']]
tx = pr[pr.txn_ok == 1].drop_duplicates(['new_name', 'rf_dir', 'txn']).merge(yp, left_on=['new_name', 'rf_dir'], right_on=['attempt', 'rf_dir'])
co = pd.concat([tx[tx.nominal_deg.isin([0, 180])].assign(r=lambda d: d.range_a_direct_m), tx[tx.nominal_deg.isin([90, 270])].assign(r=lambda d: d.range_b_direct_m)]); co = co[co.r.notna()]
S = co.groupby('station_id').agg(x=('x0_m', 'first'), r=('r', 'median'), n=('r', 'size')).reset_index(); S = S[S.n >= 16]; rho, r = (S.x - X_NADIR).values, S.r.values
print("stations:", len(S), "| offsets %.2f .. %.2f m" % (rho.min(), rho.max()))
def rms_for(y, x0=0.0):
    d = np.sqrt(H ** 2 + y ** 2 + (rho - x0) ** 2); b = np.mean(r - d); return float(np.sqrt(np.mean((r - d - b) ** 2))), b
print("h fixed at %.3f m, b free, anchor x at P012:" % H)
for y in (0.0, 0.1, 0.2, 0.3, 0.5, 0.8, 1.0):
    e, b = rms_for(y); print("  y offset %.1f m -> effective height %.3f m, b = %+.3f m, residual rms %.3f m" % (y, np.sqrt(H ** 2 + y ** 2), b, e))
ys = np.linspace(0, 1.5, 301); es = [rms_for(y)[0] for y in ys]; print("best y offset on 0..1.5 m: %.3f m (rms %.3f m)" % (ys[int(np.argmin(es))], min(es)))
# also let the along-corridor position of the anchor move
best = min(((rms_for(y, x0)[0], y, x0) for y in np.linspace(0, 1.0, 101) for x0 in np.linspace(-0.5, 0.5, 201)))
print("y and anchor x both free: rms %.3f m at y = %.2f m, x shift %+.3f m" % best)
# what effective height the data ask for
hs = np.linspace(0.6, 2.0, 281); eh = []
for h in hs:
    d = np.sqrt(h ** 2 + rho ** 2); b = np.mean(r - d); eh.append(np.sqrt(np.mean((r - d - b) ** 2)))
print("effective height that minimises the residual: %.3f m (rms %.3f m); rms at 1.568 m: %.3f m" % (hs[int(np.argmin(eh))], min(eh), rms_for(0.0)[0]))
# a range scale factor instead: r = k*sqrt(h^2+rho^2) + b
d = np.sqrt(H ** 2 + rho ** 2); A = np.c_[d, np.ones_like(d)]; (k, b), *_ = np.linalg.lstsq(A, r, rcond=None); print("scale-factor model r = k*d + b with h = %.3f: k = %.3f, b = %+.3f m, rms %.3f m" % (H, k, b, np.sqrt(np.mean((r - A @ [k, b]) ** 2))))

