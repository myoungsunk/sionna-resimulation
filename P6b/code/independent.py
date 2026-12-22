"""P6b 2단계: 편파를 쓰지 않는 헤딩 근거끼리의 불일치. 저장소 루트에서: python -B independent.py <결과폴더>"""
import os, sys, zipfile
from pathlib import Path
import numpy as np, pandas as pd
I = Path('meas_ffd_ekf_results/phase1_inputs').resolve(); os.environ.update(BC2_ROOT=str(I/'bc2'), WORK=str(I/'reference_precompute')); sys.path.insert(0, str(I/'analysis'))
from load import lidar, rfodom
out = Path(sys.argv[1]); S = Path('meas_ffd_ekf_results/phase2_short_cache'); d = np.degrees; wr = lambda a: (np.asarray(a)+180) % 360-180; rng = np.random.default_rng(20261221)
z = zipfile.ZipFile('deliverables/AWPL_Station_Sweep_1_Measurement_RT_20261209.zip'); rd = lambda n: pd.read_csv(z.open(n))
# 정지: psi 식 확인, 스캔 맞춤 eps 대 끝 벽 대 바퀴 기록
p = rd('04_eq5_analysis/data/station_sweep_points.csv'); a = rd('01_measurement/angle_map_r5.csv').rename(columns={'attempt': 'station'}); t = rd('01_measurement/attempts_r5.csv').rename(columns={'attempt': 'station'})
m = p.merge(a, on=['station', 'rf_dir'], suffixes=('', '_a'), validate='1:1').merge(t[['station', 'h0_deg']], on='station'); assert len(m) == 899 and np.abs(wr(m.psi_deg+m.h0_deg-m.nominal_deg-m.eps_deg)).max() < .001
m['off_lidar'] = m.eps_deg-m.h0_deg; m['off_wall'] = -m.wall_h_deg; m['off_odom'] = m.odom_yaw_err_deg-m.h0_deg   # 명목각을 뺀 스캔 좌표 헤딩
m['campaign'] = m.station.str.split('/').str[1]; m.sort_values(['station', 'nominal_deg'], inplace=True)
m['step_err_lidar'] = m.groupby('station').off_lidar.diff(); m['step_err_odom'] = m.groupby('station').off_odom.diff(); m['step_err_wall'] = m.groupby('station').off_wall.diff()
m[['station', 'rf_dir', 'dx_m', 'x_m', 'y_m', 'nominal_deg', 'psi_deg', 'yaw_source', 'h0_deg', 'off_lidar', 'off_wall', 'off_odom', 'step_err_lidar', 'step_err_odom', 'step_err_wall']].to_csv(out/'static_yaw.csv', index=False)
s = m.groupby('station').agg(campaign=('campaign', 'first'), dx=('dx_m', 'first'), x=('x_m', 'first'), y=('y_m', 'first'), n=('psi_deg', 'size'), h0=('h0_deg', 'first'), off_lidar=('off_lidar', 'median'), off_lidar_sd=('off_lidar', 'std'), off_wall=('off_wall', 'median'), off_wall_sd=('off_wall', 'std'), lidar_minus_wall=('off_lidar', lambda v: (v-m.loc[v.index, 'off_wall']).median())).sort_values('dx'); s.to_csv(out/'static_station_offsets.csv')
src = m.groupby('yaw_source').agg(n=('psi_deg', 'size'), dev_mean=('off_lidar', 'mean'), dev_sd=('off_lidar', 'std'), dev_min=('off_lidar', 'min'), dev_max=('off_lidar', 'max'), eps_med=('eps_deg', 'median'), eps_p05=('eps_deg', lambda v: v.quantile(.05)), eps_p95=('eps_deg', lambda v: v.quantile(.95))); src.to_csv(out/'static_yaw_source.csv'); print(src.round(2)); print(s.round(2).to_string())
print('station 오프셋 평균/SD lidar', s.off_lidar.mean(), s.off_lidar.std(), 'wall', s.off_wall.mean(), s.off_wall.std(), 'lidar-wall', s.lidar_minus_wall.mean(), s.lidar_minus_wall.std()); print('sweep 안 편차 SD', m.groupby('station').off_lidar.std().median(), m.groupby('station').off_wall.std().median()); print('간격 오차 SD', m[['step_err_lidar', 'step_err_odom', 'step_err_wall']].std().round(3).to_dict())
e = m.off_lidar-m.groupby('station').off_lidar.transform('mean'); w = m.off_wall-m.groupby('station').off_wall.transform('mean'); r = np.radians(m.psi_deg); X = np.c_[np.ones(899), np.cos(r), np.sin(r), np.cos(2*r), np.sin(2*r)]; c = np.linalg.lstsq(X, e-w, rcond=None)[0]; print('station 평균을 뺀 (스캔맞춤-끝벽): SD', (e-w).std(), '1psi 진폭', np.hypot(*c[1:3]), '2psi 진폭', np.hypot(*c[3:5]))
# 정지 스캔 좌표 확인: 이웃 station 사이 진행 방향(차체 헤딩)과 0도 자세의 스캔 헤딩
g = []
for cp, q in s.groupby('campaign'):
    if len(q) < 4: continue
    b = np.polyfit(q.x, q.y, 1)[0]; res = q.y-np.polyval(np.polyfit(q.x, q.y, 1), q.x); g.append(dict(campaign=cp, n=len(q), course_deg=d(np.arctan(b)), course_se=d(res.std(ddof=2)/np.sqrt(((q.x-q.x.mean())**2).sum())), scan_heading_mean=q.off_lidar.mean(), wall_heading_mean=q.off_wall.mean(), implied_mount_lidar=q.off_lidar.mean()-d(np.arctan(b)), implied_mount_wall=q.off_wall.mean()-d(np.arctan(b))))
g = pd.DataFrame(g); g.to_csv(out/'static_course_check.csv', index=False); print(g.round(2).to_string())
# 지도 축: 긴 옆 벽 방향
M = np.load(I/'bc2/maps/REFERENCE_MAP_STATIC_20261203/reference_map_points.npz')['xy_m']; W = []
for sd in (-1, 1):
    q = M[(M[:, 0] > 2) & (M[:, 0] < 9) & (M[:, 1]*sd > .7) & (M[:, 1]*sd < 1.15)]; k, y0 = np.polyfit(q[:, 0], q[:, 1], 1)
    for _ in range(20): u = np.abs(q[:, 1]-k*q[:, 0]-y0) < .03; k, y0 = np.polyfit(q[u, 0], q[u, 1], 1)
    W.append(dict(side=sd, n=int(u.sum()), n_all=len(q), wall_dir_deg=d(np.arctan(k)), y0=y0))
W = pd.DataFrame(W); W.to_csv(out/'map_wall_direction.csv', index=False); print(W.round(3))
# 주행: map-ICP 대 IMU, 실시간 LiDAR 맞춤. 창 안의 yaw 변화량 비교
R = []
for run in ['B', 'C2', 'A1_R19B', 'A2_R19B', 'A2_R20', 'C2S_R20', 'S1_R18', 'S2_R18']:
    if run in ('B', 'C2'): T = pd.read_pickle(Path(os.environ['WORK'])/f'mapicp_{run}.pkl').dropna(subset=['mx']).sort_values('t'); my = np.unwrap(T.myaw); O = rfodom(run).drop_duplicates('t'); im = np.interp(T.t, O.t, np.unwrap(O.ryaw)); L = lidar(run); L = L[L.ok]; ly = np.interp(T.t, L.t, np.unwrap(L.fyaw)); kind = 'odom(IMU)'
    else: T = pd.read_csv(S/run/'truth.csv').sort_values('t'); my = np.unwrap(T.map_yaw); U = pd.read_csv(S/run/'controls.csv').sort_values('t'); im = np.interp(T.t, U.t, np.cumsum(U.wz*np.diff(U.t, prepend=U.t.iloc[0]))); ly = None; kind = 'gyro 적분'
    tt = T.t.to_numpy()
    for h in (10, 30, 100):
        dt = tt[h:]-tt[:-h]; ok = dt < h*.15; dm, di = d(my[h:]-my[:-h]), d(im[h:]-im[:-h]); q = dm-di; big = ok & (np.abs(dm) > 20); R.append(dict(run=run, imu=kind, window_s=h*.1, n=int(ok.sum()), sd_map_minus_imu=q[ok].std(), p95=np.quantile(np.abs(q[ok]-np.median(q[ok])), .95), turn_scale=np.polyfit(di[big], dm[big], 1)[0] if big.sum() > 30 else np.nan, sd_map_minus_fit=np.std(d((my-ly)[h:]-(my-ly)[:-h])[ok]) if ly is not None else np.nan))
    if ly is not None: e = d(my-ly); print(run, 'map-ICP - 실시간 맞춤: 중앙값', np.median(e), 'P05/P95', np.quantile(e, [.05, .95]))
    print(run, 'IMU 대비 누적 차이 처음->끝', d((my-im)[-1]-(my-im)[0]))
R = pd.DataFrame(R); R.to_csv(out/'drive_yaw_disagreement.csv', index=False); print(R.round(3).to_string())
