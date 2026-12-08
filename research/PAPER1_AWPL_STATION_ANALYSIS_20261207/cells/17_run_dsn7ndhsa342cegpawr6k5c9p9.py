# cell 17 | run run_dsn7ndhsa342cegpawr6k5c9p9 | status succeeded | admitted 2026-12-07T09:29:47.231Z
# heading을 모르는 상황에서 두 포트 거리를 쓰는 규칙(강한 포트, 빠른 쪽, 전력 가중 평균 등)별 거리 bias와 heading 의존성 비교
# group: range: antenna delay, y-offset 가설, two-port ranging 규칙
# NOTE: exported verbatim from the session notebook. Input paths are the session container's staging paths; see README_KO.md.

import numpy as np, pandas as pd
U = '/mnt/user-data/uploads/DATA_FUSION_20261206/'
X_NADIR, H = 5.3586, 1.568
cols = ['new_name', 'rf_dir', 'txn', 'txn_ok', 'pair_leg', 'probe', 'route', 'fp_dbm', 'range_a_direct_m', 'range_b_direct_m', 'rx_dt_b_minus_a_m']
pr = pd.read_csv(U + 'rf_probes_r5.csv', low_memory=False, usecols=cols); pr = pr[(pr.txn_ok == 1) & (pr.probe != 'POLL')].copy(); pr['mw'] = 10 ** (pr.fp_dbm / 10)
pw = pr.pivot_table(index=['new_name', 'rf_dir', 'txn'], columns='route', values='mw', aggfunc='mean').rename(columns={'A': 'PA', 'B': 'PB'})
t = pr.drop_duplicates(['new_name', 'rf_dir', 'txn']).set_index(['new_name', 'rf_dir', 'txn'])[['pair_leg', 'range_a_direct_m', 'range_b_direct_m', 'rx_dt_b_minus_a_m']].join(pw).dropna(subset=['PA', 'PB', 'rx_dt_b_minus_a_m']).reset_index()
# both port ranges in every transaction: the ranging leg's own range, and the other port's from the B-minus-A arrival difference
t['rA'] = np.where(t.pair_leg == 'A', t.range_a_direct_m, t.range_b_direct_m - t.rx_dt_b_minus_a_m)
t['rB'] = np.where(t.pair_leg == 'B', t.range_b_direct_m, t.range_a_direct_m + t.rx_dt_b_minus_a_m)
t = t.dropna(subset=['rA', 'rB']); t['D'] = 10 * np.log10(t.PA / t.PB)
t['leg'] = np.where(t.pair_leg == 'A', t.rA, t.rB); t['strong'] = np.where(t.PA >= t.PB, t.rA, t.rB); t['weak'] = np.where(t.PA >= t.PB, t.rB, t.rA)
t['early'] = np.minimum(t.rA, t.rB); t['mean2'] = (t.rA + t.rB) / 2; t['pwmean'] = (t.PA * t.rA + t.PB * t.rB) / (t.PA + t.PB)
w = np.clip(np.abs(t.D) / 6.0, 0, 1); t['blend'] = w * t.strong + (1 - w) * t.mean2      # mean when within ~0 dB, strong port beyond 6 dB
yp = pd.read_csv(U + 'yaw_points.csv'); yp = yp[(yp.set == 'new') & (yp.is_retry_dir == 0)][['attempt', 'rf_dir', 'station_id', 'nominal_deg', 'x0_m']]
t = t.merge(yp, left_on=['new_name', 'rf_dir'], right_on=['attempt', 'rf_dir']); t['rho'] = t.x0_m - X_NADIR; t['true'] = np.sqrt(H ** 2 + t.rho ** 2)
print("transactions with both port ranges:", len(t), "| stations:", t.station_id.nunique())
rules = ['leg', 'strong', 'weak', 'early', 'mean2', 'pwmean', 'blend']
q = lambda v, p: float(np.nanquantile(v, p))
def summarise(d, label):
    rows = []
    for k in rules:
        e = d[k] - d['true']
        pose = d.assign(e=e).groupby(['station_id', 'new_name', 'rf_dir']).e.median().reset_index()
        st_ = pose.groupby('station_id').e.agg(['mean', 'std', lambda v: v.max() - v.min()])
        rows.append(dict(rule=k, b_median=e.median(), txn_mad=float(np.median(np.abs(e - e.median()))), out_gt_0p3=float(np.mean(np.abs(e - e.median()) > 0.3)),
                         heading_sd=st_['std'].median(), heading_span=st_.iloc[:, 2].median(), station_sd=st_['mean'].std(ddof=1)))
    print("\n" + label + " (n=%d transactions)" % len(d)); print(pd.DataFrame(rows).round(3).to_string(index=False))
summarise(t[t.rho.abs() <= 0.7], "within 0.7 m of nadir, h = %.3f m: b = range - true" % H)
summarise(t[t.rho.abs() <= 1.5], "within 1.5 m of nadir")
summarise(t, "all stations")
# case of similar power on both ports
sim = t[(t.D.abs() <= 3) & (t.rho.abs() <= 1.5)]
print("\nboth ports within 3 dB, within 1.5 m of nadir: n=%d" % len(sim))
print("rA - rB: median %+.3f m, MAD %.3f m, 10-90%% %+.3f..%+.3f" % ((sim.rA - sim.rB).median(), float(np.median(np.abs((sim.rA - sim.rB) - (sim.rA - sim.rB).median()))), q(sim.rA - sim.rB, .1), q(sim.rA - sim.rB, .9)))
for k in ('rA', 'rB', 'mean2', 'pwmean', 'early'):
    e = sim[k] - sim['true']; print("  %-7s b median %+.3f m, sd %.3f, MAD %.3f" % (k, e.median(), e.std(), float(np.median(np.abs(e - e.median())))))
print("corr of the two ports' range errors in one transaction (similar power): %.2f" % np.corrcoef(sim.rA - sim['true'], sim.rB - sim['true'])[0, 1])
# strong-port bias by power difference
t['Dbin'] = pd.cut(t.D.abs(), [0, 3, 6, 10, 15, 40]); nn = t[t.rho.abs() <= 1.5]
print("\nwithin 1.5 m: bias of the strong and weak port by |A-B| power difference")
print(nn.groupby('Dbin', observed=True).apply(lambda d: pd.Series(dict(n=len(d), strong_b=(d.strong - d['true']).median(), strong_mad=float(np.median(np.abs((d.strong - d['true']) - (d.strong - d['true']).median()))), weak_minus_strong=(d.weak - d.strong).median(), weak_mad=float(np.median(np.abs((d.weak - d['true']) - (d.weak - d['true']).median())))))).round(3).to_string())

