"""P0 커버리지: 기존 CSV/ZIP을 읽기만 해 (r, phi, psi) 범위와 pose별 L3~L6 보유 수를 센다. 저장소 루트에서 실행: python -B coverage.py <출력폴더>
r=앵커와의 수평거리, phi=앵커→태그 방위각(지도 +x 기준), psi=차체 yaw(지도 +x=0, CCW+)."""
import io, sys, zipfile, glob, os
from pathlib import Path
import numpy as np, pandas as pd
AX, AY = 5.3586, 0.0156   # EKF V4 / 899 데이터의 앵커 xy (P012 0도 지점)
out = Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True); rows = []
wrap = lambda a: (np.asarray(a, float)+180) % 360-180
def add(name, layer, x, y, psi, n6=None):
    x, y, psi = (np.asarray(v, float) for v in (x, y, psi)); ok = np.isfinite(x) & np.isfinite(y) & np.isfinite(psi)
    x, y, psi = x[ok], y[ok], wrap(psi[ok]); r = np.hypot(x-AX, y-AY); phi = np.degrees(np.arctan2(y-AY, x-AX)); f = r > .05
    b = np.unique(np.floor(psi/10)).size
    side = lambda m: '%.1f~%.1f' % (m.min(), m.max()) if m.size else '없음'
    rows.append(dict(data=name, layer=layer, n=len(x), x='%.2f~%.2f' % (x.min(), x.max()), y='%.3f~%.3f' % (y.min(), y.max()),
        r='%.2f~%.2f' % (r.min(), r.max()), phi_plus_side=side(phi[f & (np.abs(phi) <= 90)]), phi_minus_side_from180=side(wrap(phi[f & (np.abs(phi) > 90)]-180)),
        psi='%.1f~%.1f' % (psi.min(), psi.max()), psi_10deg_bins='%d/36' % b))
z = zipfile.ZipFile('deliverables/AWPL_Station_Sweep_1_Measurement_RT_20261209.zip')
name = [n for n in z.namelist() if n.endswith('results/POWER.csv')][0]; P = pd.read_csv(io.BytesIO(z.read(name)), encoding='utf-8-sig')
H = {k: np.load(io.BytesIO(z.read(name.replace('POWER.csv', f'H_{k}.npy')))) for k in ('LoS', 'full')}
print('정지 RT H', {k: (v.shape, v.dtype) for k, v in H.items()}, 'pose', len(P), '유한', all(np.isfinite(v).all() for v in H.values()))
M = pd.read_csv('artifacts/AWPL_STATION_SWEEP_EQ5_20261209_git/research/awpl_station_sweep_eq5_20261209/data/station_sweep_points.csv')
J = M.merge(P, left_on=['station', 'rf_dir'], right_on=['attempt', 'rf_dir'], how='left', suffixes=('', '_rt'))
print('899 실측 중 RT H 짝', J.pose_id.notna().sum(), '/', len(M), 'psi 최대차', np.abs(wrap(J.psi_deg-J.yaw_deg)).max(), 'xy 최대차 m', np.hypot(J.x_m-J.x_m_rt, J.y_m-J.y_m_rt).max())
add('정지 station sweep', 'L6 실측', M.x_m, M.y_m, M.psi_deg); add('정지 RT (ZIP 1)', 'L4,L5', P.x_m, P.y_m, P.yaw_deg)
B = 'meas_ffd_ekf_results/sim_anchor_rot_feasibility/rt_cache/'
for d in sorted(glob.glob(B+'*')):
    f = os.path.join(d, 'POSES.csv')
    if not os.path.exists(f): continue
    p = pd.read_csv(f); x = 'x_map_m' if 'x_map_m' in p else 'x_map' if 'x_map' in p else 'x_m'; y = x.replace('x', 'y', 1)
    yaw = p.yaw_deg if 'yaw_deg' in p else np.degrees(p.yaw_rad if 'yaw_rad' in p else p.yaw)
    q = pd.read_csv(os.path.join(d, 'FEATURES.csv')) if os.path.exists(os.path.join(d, 'FEATURES.csv')) else None
    print(os.path.basename(d), 'pose', len(p), 'FEATURES', None if q is None else (len(q), q.columns.tolist()[:20]), 'files', [(os.path.basename(g), os.path.getsize(g)) for g in glob.glob(d+'/*')])
    add('rt_cache/'+os.path.basename(d), 'L4,L5 특징', p[x], p[y], yaw)
R = 'artifacts/F6_MEASTRAJ_RT_GITHUB_20261213/data/F6_RF_PACKAGE_MEASTRAJ_20261212/'
for r in ('B', 'C2'):
    p = pd.read_csv(R+r+'/POSES.csv'); h = np.load(R+r+'/H_LoS.npy', mmap_mode='r'); g = np.load(R+r+'/H_full.npy', mmap_mode='r'); print(r, h.shape, g.shape, p.columns.tolist())
    x = [c for c in p if c.startswith('x')][0]; y = [c for c in p if c.startswith('y') and 'yaw' not in c][0]
    yaw = p.yaw_deg if 'yaw_deg' in p else np.degrees(p[[c for c in p if 'yaw' in c][0]])
    add('MEASTRAJ '+r, 'L4,L5 원시 H', p[x], p[y], yaw)
for f in sorted(glob.glob('artifacts/F6_RF_PACKAGE_20261210/*/POSES.csv')):
    p = pd.read_csv(f); d = os.path.dirname(f); hs = [os.path.basename(g) for g in glob.glob(d+'/H_*.npy')]
    c = [next(k for k in p if k in o) for o in (('x_m', 'x_map_m'), ('y_m', 'y_map_m'), ('yaw_deg',))]
    add('계획경로 RT '+os.path.basename(d), 'L4,L5 원시 '+'/'.join(hs), p[c[0]], p[c[1]], p[c[2]])
T = pd.DataFrame(rows); T.to_csv(out/'coverage.csv', index=False, encoding='utf-8-sig'); print(T.to_string())
