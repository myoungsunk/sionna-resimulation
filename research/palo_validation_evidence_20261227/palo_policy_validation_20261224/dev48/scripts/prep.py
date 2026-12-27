"""키트 dev 자세 48경로 -> 위치 중복 제거 -> server/ 업로드 묶음, 경로별 자세 표(trace_file 재지정), RT 전 점검. step3 pack.py 방식 그대로."""
import csv, hashlib, json
from pathlib import Path
import numpy as np, pandas as pd
D = Path(__file__).resolve().parents[1]; R = D.parent; S = D/'server'; S3 = R/'step3_rt_prep/server'; W = D/'work'; sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
rd = lambda p: pd.read_csv(p, float_precision='round_trip'); K = ['x_map_m', 'y_map_m', 'z_m']; OFF = (2.0476936631970295, .00571432716697462); C0 = np.array([5.3586, .0156, 1.8])
runs = rd(D/'kit/plans/dev.csv').run.tolist(); assert len(runs) == 48; L = []
for r in runs:
    h = {sha(W/f'routes/dev_r{i:02d}/{r}/poses.csv') for i in range(20)}; assert len(h) == 1                                   # 벌이 바뀌어도 자세는 같다
    p = rd(W/f'routes/dev_r00/{r}/poses.csv'); assert p.trace_file.tolist() == [f'position_{i:05d}.npz' for i in range(len(p))] and (p.run == r).all()
    for i in range(20):
        with np.load(W/f'routes/dev_r{i:02d}/{r}/input.npz') as z:
            T, X = z['Tr'], z['X']; assert np.array_equal(z['txn'], p.txn) and np.abs(X[:, 0]-p.t_mono_s).max() < 1e-9 and np.isnan(X[:, 1:]).all()
            for c, v in ((1, p.x_map_m-OFF[0]), (2, p.y_map_m-OFF[1]), (3, np.deg2rad(p.yaw_deg))): assert np.abs(np.interp(X[:, 0], T[:, 0], T[:, c])-v).max() < 1e-9
    L.append(p)
P = pd.concat(L, ignore_index=True); A = rd(S3/'ALL_POSES.csv'); C = A[A.run == 'CONTROL_Loop']; assert len(C) == 2; seen = {}
P = pd.concat([P, C[P.columns]], ignore_index=True); P.insert(0, 'position_idx', [seen.setdefault(k, len(seen)) for k in zip(*(P[k] for k in K))]); P['trace_file'] = [f'position_{i:05d}.npz' for i in P.position_idx]
P.to_csv(S/'ALL_POSES.csv', index=False, float_format='%.17g', lineterminator='\n'); (W/'poses').mkdir(exist_ok=True)
for r, g in P.groupby('run'): g.drop(columns='position_idx').to_csv(W/f'poses/{r}.csv', index=False, float_format='%.17g', lineterminator='\n')
# RT 전 점검: 장면 경계, 벽까지 거리, LOS, 거리
sc = json.loads((W/'SCENE.json').read_text())['map']; seg = np.array([(a, b) for k in ('left_wall_xy_m', 'right_wall_xy_m') for a, b in zip(sc[k][:-1], sc[k][1:])], float); xy = P[K[:2]].values
a, b = seg[:, 0], seg[:, 1]; u = np.clip(((xy[:, None]-a)*(b-a)).sum(-1)/((b-a)**2).sum(-1), 0, 1); wall = np.linalg.norm(xy[:, None]-(a+u[..., None]*(b-a)), axis=-1).min(1)
cr = lambda o, p, q: (p[..., 0]-o[..., 0])*(q[..., 1]-o[..., 1])-(p[..., 1]-o[..., 1])*(q[..., 0]-o[..., 0]); q = xy[:, None]; c2 = C0[None, None, :2]
blk = ((cr(a[None], b[None], c2)*cr(a[None], b[None], q) < 0) & (cr(c2, q, a[None])*cr(c2, q, b[None]) < 0)).any(1); d3 = np.linalg.norm(P[K].values-C0, axis=1)
assert (P.z_m == .232).all() and P.x_map_m.between(0, 12.258, inclusive='neither').all() and not P.duplicated(['run', 'txn']).any(); kit = P.run != 'CONTROL_Loop'
G = P.assign(wall=wall, d3=d3, blk=blk, rho=np.hypot(xy[:, 0]-C0[0], xy[:, 1]-C0[1]))[kit].groupby('run', sort=False).agg(slots=('txn', 'size'), positions=('position_idx', 'nunique'), x_min=('x_map_m', 'min'), x_max=('x_map_m', 'max'), y_min=('y_map_m', 'min'), y_max=('y_map_m', 'max'), wall_min_m=('wall', 'min'), los_blocked=('blk', 'sum'), dist3d_min=('d3', 'min'), dist3d_max=('d3', 'max'), rho_min=('rho', 'min'), rho_max=('rho', 'max'))
G.to_csv(D/'out/pre_rt_routes.csv'); assert not blk.any() and wall[kit].min() > .25
(S/'placement_log.csv').write_bytes((S3/'placement_log.csv').read_bytes()); (S/'trace_multi.py').write_bytes((S3/'trace_multi.py').read_bytes()); assert sha(S/'trace_multi.py').startswith('35b56cbe')
sh = (S3/'run_multi.sh').read_bytes().decode()
for o, n in (('-n 15 /opt', '-n 19 /opt'), ('workers <= 96', 'workers <= 64')): assert sh.count(o) == 1; sh = sh.replace(o, n)
(S/'run_multi.sh').write_text(sh, encoding='utf-8', newline='\n')
ref = [l.split()[0] for l in (S3/'CONTROL_SHA256SUMS').read_text().splitlines()]; (S/'CONTROL_SHA256SUMS').write_text(''.join(f'{h}  trace/{f}\n' for h, f in zip(ref, P[~kit].trace_file)), newline='\n')
N = ['ALL_POSES.csv', 'placement_log.csv', 'trace_multi.py', 'run_multi.sh', 'CONTROL_SHA256SUMS']; (S/'PRE_RT_SHA256SUMS').write_text(''.join(f'{sha(S/n)}  {n}\n' for n in N), newline='\n')
print(f'슬롯 {kit.sum()}, 고유 위치 {P[kit].position_idx.nunique()} + 대조 2 = {len(seen)}, 벽 최소 {wall[kit].min():.3f} m, 거리 {d3[kit].min():.3f}-{d3[kit].max():.3f} m, 예상 {len(seen)*15.67/3600:.1f} 코어시간'); print((S/'CONTROL_SHA256SUMS').read_text())
