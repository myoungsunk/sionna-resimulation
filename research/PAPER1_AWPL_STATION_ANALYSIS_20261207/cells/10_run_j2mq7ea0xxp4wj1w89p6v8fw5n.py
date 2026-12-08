# cell 10 | run run_j2mq7ea0xxp4wj1w89p6v8fw5n | status succeeded | admitted 2026-12-07T07:56:54.783Z
# 실측 station sweep의 패킷 단위 s 분산, 시도 간 반복성, 모델 잔차, heading 등가 잡음 계산
# group: 수식 검증 1차 (harmonic, pose 통계)
# NOTE: exported verbatim from the session notebook. Input paths are the session container's staging paths; see README_KO.md.

import numpy as np, pandas as pd
U = '/mnt/user-data/uploads/DATA_FUSION_20261206/'
X_NADIR = 5.3586
pr = pd.read_csv(U + 'rf_probes_r5.csv', low_memory=False)
pr = pr[(pr.probe != 'POLL') & pr.fp_dbm.notna()].copy(); pr['mw'] = 10 ** (pr.fp_dbm / 10)
print("non-POLL probes:", len(pr), "| routes:", pr.route.value_counts().to_dict(), "| probes:", pr.probe.value_counts().to_dict())
t = pr.pivot_table(index=['new_name', 'rf_dir', 'txn'], columns='route', values='mw', aggfunc='mean').dropna().reset_index()
t['s'] = (t.A - t.B) / (t.A + t.B); t['D'] = 10 * np.log10(t.A / t.B); t['PdBm'] = 10 * np.log10((t.A + t.B) / 2)
print("transactions with both ports:", len(t))
def lag1(v):
    v = np.asarray(v) - np.mean(v); return float(np.sum(v[1:] * v[:-1]) / np.sum(v * v)) if len(v) > 3 and np.sum(v * v) > 0 else np.nan
g = t.sort_values('txn').groupby(['new_name', 'rf_dir'])
P = g.agg(n=('s', 'size'), s_mean=('s', 'mean'), s_sd=('s', lambda v: v.std(ddof=1)), D_sd=('D', lambda v: v.std(ddof=1)), PdBm=('PdBm', 'mean'), r1=('s', lag1)).reset_index()
P = P[P.n >= 10]
yp = pd.read_csv(U + 'yaw_points.csv'); yp = yp[(yp.set == 'new') & (yp.is_retry_dir == 0)]
P = P.merge(yp[['attempt', 'rf_dir', 'station_id', 'psi_deg', 'x0_m', 'centre_weight', 'fp_D']], left_on=['new_name', 'rf_dir'], right_on=['attempt', 'rf_dir'], how='inner')
P['off'] = P.x0_m - X_NADIR; P['aoff'] = P.off.abs()
print("poses (>=10 transactions, matched to a station):", len(P), "| transactions per pose: median %d" % P.n.median())
F = pd.read_csv('Fig03_meas_station_fits.csv').set_index('station_id')
P = P[P.station_id.isin(F.index)].copy()
P['eta'] = F.eta.reindex(P.station_id).values; P['psi0'] = F.psi0.reindex(P.station_id).values; P['s0'] = F.s0.reindex(P.station_id).values
P['sens'] = 2 * P.eta * np.abs(np.sin(2 * np.radians(P.psi_deg - P.psi0)))
P['s_fit'] = P.s0 + P.eta * np.cos(2 * np.radians(P.psi_deg - P.psi0)); P['res_fit'] = P.s_mean - P.s_fit
P['sd_pred'] = (np.log(10) / 20) * (1 - P.s_mean ** 2) * P.D_sd
P['sig_psi_deg'] = np.degrees(P.s_sd / P.sens)
bins = [0, 1, 2, 3, 4]; P['bin'] = pd.cut(P.aoff, bins, right=False)
q = lambda v, p: float(np.nanquantile(v, p))
print("\n(1) packet-level sigma_s within a pose")
print("all poses: median %.3f, 10-90%% %.3f..%.3f ; sigma of A-B: median %.2f dB" % (P.s_sd.median(), q(P.s_sd, .1), q(P.s_sd, .9), P.D_sd.median()))
print(P.groupby('bin', observed=True).agg(poses=('s_sd', 'size'), PdBm=('PdBm', 'median'), sig_s_med=('s_sd', 'median'), sig_s_p90=('s_sd', lambda v: q(v, .9)), sig_D_dB=('D_sd', 'median'), lag1=('r1', 'median')).round(3).to_string())
print("by |s|:"); P['sb'] = pd.cut(P.s_mean.abs(), [0, .3, .6, .85, 1.01], right=False)
print(P.groupby('sb', observed=True).agg(poses=('s_sd', 'size'), sig_s_med=('s_sd', 'median'), pred_med=('sd_pred', 'median'), sig_D_dB=('D_sd', 'median')).round(3).to_string())
print("corr(sigma_s, predicted 0.115(1-s^2)sigma_D): %.3f ; median ratio obs/pred %.2f" % (np.corrcoef(P.s_sd, P.sd_pred)[0, 1], (P.s_sd / P.sd_pred).median()))
print("lag-1 autocorrelation of s within a pose: median %.2f, 10-90%% %.2f..%.2f" % (P.r1.median(), q(P.r1, .1), q(P.r1, .9)))
z = t.merge(P[['new_name', 'rf_dir', 's_mean', 's_sd']], on=['new_name', 'rf_dir']); zz = ((z.s - z.s_mean) / z.s_sd).values
print("pooled standardised packet residuals: n=%d, excess kurtosis %.2f, skew %.2f, share beyond 3 sigma %.2f%% (Gaussian 0.27%%)" % (len(zz), float(np.mean(zz ** 4) / np.mean(zz ** 2) ** 2 - 3), float(np.mean(zz ** 3) / np.mean(zz ** 2) ** 1.5), 100 * np.mean(np.abs(zz) > 3)))
print("\n(2) heading-equivalent packet noise sigma_psi = sigma_s / (2 eta |sin 2 Delta|)")
ok = P.sens > 2 * P.eta * 0.5
print("poses with |sin2D|>0.5: %d of %d" % (ok.sum(), len(P)))
print(P[ok].groupby('bin', observed=True).agg(poses=('sig_psi_deg', 'size'), med_deg=('sig_psi_deg', 'median'), p90_deg=('sig_psi_deg', lambda v: q(v, .9))).round(2).to_string())
print("all poses incl. low sensitivity: median %.2f deg, 90th pct %.2f deg" % (P.sig_psi_deg.median(), q(P.sig_psi_deg, .9)))
print("\n(3) between-attempt repeatability at the same station and grid angle (two attempts)")
fz = pd.read_csv(U + 'yaw_curves_fused.csv'); xmap = pd.read_csv(U + 'power_extremes.csv').query("metric=='fp'").set_index('station_id').x0_m
m = fz[(fz.metric == 'fp') & (fz.flag_D == 'FIT') & (fz.attempts_D == 2) & fz.station_id.isin(F.index)].copy()
s_of = lambda d: (10 ** (d / 10) - 1) / (10 ** (d / 10) + 1)
m['ds'] = np.abs(s_of(m.D + m.spread_D_db / 2) - s_of(m.D - m.spread_D_db / 2)); m['aoff'] = (m.station_id.map(xmap) - X_NADIR).abs(); m['bin'] = pd.cut(m.aoff, bins, right=False)
m['eta'] = F.eta.reindex(m.station_id).values; m['psi0'] = F.psi0.reindex(m.station_id).values; m['sens'] = 2 * m.eta * np.abs(np.sin(2 * np.radians(m.grid_deg - m.psi0)))
rep = lambda v: float(np.sqrt(np.mean(v ** 2) / 2))
print("grid values:", len(m), "| sigma_s between attempts (rms): %.3f ; median |diff| %.3f" % (rep(m.ds), m.ds.median()))
print(m.groupby('bin', observed=True).agg(n=('ds', 'size'), sig_s_rep=('ds', rep), med_absdiff=('ds', 'median')).round(3).to_string())
mk = m[m.sens > m.eta]; print("heading-equivalent, |sin2D|>0.5: median |diff|/sens/sqrt2 = %.2f deg (n=%d)" % (np.degrees((mk.ds / mk.sens).median() / np.sqrt(2)), len(mk)))
print("\n(4) residual of pose-mean s from the station's 3-parameter model (Eq. 4)")
print("all: rms %.3f, median |res| %.3f" % (np.sqrt(np.mean(P.res_fit ** 2)), P.res_fit.abs().median()))
print(P.groupby('bin', observed=True).agg(poses=('res_fit', 'size'), rms=('res_fit', lambda v: float(np.sqrt(np.mean(v ** 2)))), med_abs=('res_fit', lambda v: float(v.abs().median()))).round(3).to_string())
pk = P[ok]; print("heading-equivalent of the model residual, |sin2D|>0.5: median %.1f deg, 90th pct %.1f deg" % (np.degrees((pk.res_fit.abs() / pk.sens).median()), np.degrees(q(pk.res_fit.abs() / pk.sens, .9))))
P.drop(columns=['attempt', 'sb']).round(5).to_csv('meas_pose_statistics.csv', index=False)
print("\nstations:", P.station_id.nunique(), "| attempts:", P.new_name.nunique())

