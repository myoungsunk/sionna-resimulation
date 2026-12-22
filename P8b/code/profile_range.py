"""항목 4: 프로파일 범위. (i) station과 경로 거리 (ii) 26 sweep의 P0 분할 (iii) 참값 자세 기준 잔차 profile 대 L3.
저장소 루트에서 PYTHONPATH="…/P8b/code;…/P8/code" python -B …/profile_range.py"""
import numpy as np, pandas as pd
import awpl as A, common as cm
ekf = A.ekf; O = A.P/'results'
sw = pd.read_csv(A.C6/'calibration/sweeps_26.csv'); st = pd.read_csv(A.C6/'calibration/stations_22.csv')
sp = pd.read_csv('deliverables/AWPL_3ZONE_GITHUB_20261210/payload/results/predictions.csv').groupby('station').split.first()
sw['split'] = sw.station.map(sp); sw[['station', 'dx', 'dy', 'split']].to_csv(O/'profile_sweeps_split.csv', index=False)
print(sw.split.value_counts().to_dict())
prof = {c: ekf.Model(A.stations(c)) for c in ('PRIMARY', 'CURRENT')}; l3 = cm.model_cb(A.fw())
G, Rz = [], []
zone = lambda dx: np.where(np.abs(dx) < .8, 'near', np.where(np.abs(dx) < 2, 'mid', 'far'))
def lag1(r):
    ok = np.isfinite(r[1:]) & np.isfinite(r[:-1]); return np.corrcoef(r[1:][ok], r[:-1][ok])[0, 1] if ok.sum() > 3 else np.nan
for run in (*A.RUNS, 'Loop'):
    for m in ((2.3, None) if run != 'Loop' else (None,)):
        zs = {sd: A.inputs(run, m, sd, 'box') for sd in ('PRIMARY', 'CURRENT')}; z = zs['PRIMARY']; t0, t1 = z['win']
        X = z['X']; k = (X[:, 0] >= t0) & (X[:, 0] <= t1); t = X[k, 0]; Tr = z['Tr']
        x, y, yaw = (np.interp(t, Tr[:, 0], Tr[:, i]) for i in (1, 2, 3)); dx, dy = x-ekf.AXd, y-ekf.AYd
        if m in (2.3, None) and (m is None or run != 'Loop') and not any(g['run'] == run for g in G):
            nd = np.min(np.hypot(dx[:, None]-st.dx.to_numpy()[None], dy[:, None]-st.dy.to_numpy()[None]), 1)
            G.append(dict(run=run, n_txn=len(t), dx_min=dx.min(), dx_max=dx.max(), frac_dx_in_grid=np.mean((dx >= st.dx.min()) & (dx <= st.dx.max())),
                          absdy_p50=np.median(np.abs(dy)), absdy_p90=np.quantile(np.abs(dy), .9), absdy_max=np.abs(dy).max(),
                          frac_dy_lt015=np.mean(np.abs(dy) < .15), frac_dy_015_035=np.mean((np.abs(dy) >= .15) & (np.abs(dy) < .35)), frac_dy_ge035=np.mean(np.abs(dy) >= .35),
                          near_station_p50=np.median(nd), near_station_p90=np.quantile(nd, .9), near_station_max=nd.max()))
        hl3 = l3(x, y, yaw)[0]
        for sd in ('PRIMARY', 'CURRENT'):
            s = zs[sd]['X'][k, 1]
            for mod, h in ((f'profile_{sd}', prof[sd].hs(x, yaw)[0]), ('L3', hl3)):
                r = s-h; zz = zone(dx)
                for zn in ('all', 'near', 'mid', 'far'):
                    q = np.isfinite(r) & ((zz == zn) if zn != 'all' else True); rq = np.where(q, r, np.nan)
                    Rz.append(dict(run=run, m='man' if m is None else m, s=sd, model=mod, zone=zn, n=int(q.sum()), rms=np.sqrt(np.nanmean(rq**2)) if q.any() else np.nan, mean=np.nanmean(rq) if q.any() else np.nan, lag1=lag1(rq)))
pd.DataFrame(G).to_csv(O/'profile_path_coverage.csv', index=False); pd.DataFrame(Rz).to_csv(O/'profile_residuals.csv', index=False)
print(pd.DataFrame(G).round(3).to_string())
R = pd.DataFrame(Rz); print(R[(R.zone == 'all') & (R.m.astype(str) == '2.3')].pivot_table(index='run', columns=['s', 'model'], values=['rms', 'lag1']).round(3).to_string())
