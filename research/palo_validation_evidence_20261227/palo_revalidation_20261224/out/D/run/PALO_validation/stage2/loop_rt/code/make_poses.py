"""Loop 자세를 RT1 장면 좌표로 바꾼다. 같은 변환을 B·Zigzag에 적용해 기존 RT1 입력과 대조한다."""
import json
from pathlib import Path
import numpy as np, pandas as pd
V = Path(__file__).resolve().parents[3]; OUT = Path(__file__).resolve().parents[1]
A = V/'stage0/src/repo_A/research/awpl_heading_rmse_vs_axes_20261221'
RT1 = Path(r'D:\SLAM_bot\research\pol_heading_causal_20261221\P4\server_trace')
SRC = dict(Loop=A/'c6_snapshot/inputs/Loop.npz', B=A/'supplementary_inputs/B.npz', C2=A/'c6_snapshot/inputs/Zigzag.npz')
REAR0, LAT0 = 2.0476936631970295, 0.00571432716697462   # ROT/code/common.py:16
ANCHOR = np.array([5.3586, 0.0156]); TAG_Z = 0.232

def poses(name):
    z = np.load(SRC[name]); X, T, w = z['X'], z['Tr'], z['win']          # 행 선택은 stage1/scripts/t0b.py 와 같다
    k = (X[:, 0] >= w[0]) & (X[:, 0] <= w[1]) & np.isfinite(X[:, 1]); t = X[k, 0]
    x, y, p = (np.interp(t, T[:, 0], T[:, c]) for c in (1, 2, 3))
    d = dict(run=name)
    if 'txn' in z.files and len(z['txn']) == len(X): d['txn'] = z['txn'][k]
    return pd.DataFrame(d | dict(t_mono_s=t, x_map_m=x + REAR0, y_map_m=y + LAT0, z_m=TAG_Z, yaw_rad=p, yaw_deg=np.degrees(p),
                             x_drive_m=x, y_drive_m=y), index=range(len(t)))

chk = {}; ref = pd.read_csv(RT1/'DYNAMIC_8RUNS_POSES.csv')
for n in ('B', 'C2'):
    a, r = poses(n), ref[ref.run == n].reset_index(drop=True)
    j = np.abs(r.t_mono_s.values[None] - a.t_mono_s.values[:, None]).argmin(1); m = np.abs(r.t_mono_s.values[j] - a.t_mono_s.values) < 1e-3
    b = r.iloc[j[m]]; a_ = a[m]
    chk[n] = dict(poses=len(a), matched=int(m.sum()), rt1_rows=len(r), unmatched_t=a.t_mono_s.values[~m].tolist(),
                  max_dt_s=float(np.abs(a_.t_mono_s.values - b.t_mono_s.values).max()),
                  max_dx_m=float(np.abs(a_.x_map_m.values - b.x_map_m.values).max()), max_dy_m=float(np.abs(a_.y_map_m.values - b.y_map_m.values).max()),
                  max_dyaw_deg=float(np.abs(np.degrees(np.angle(np.exp(1j*(a_.yaw_rad.values - b.yaw_rad.values))))).max()))
L = poses('Loop'); seen = {}
L.insert(0, 'position_idx', [seen.setdefault(xy, len(seen)) for xy in zip(L.x_map_m, L.y_map_m)]); L.insert(0, 'pose_idx', range(len(L)))
s = pd.read_csv(V/'stage0/src/repo/research/awpl_rotation_info_20261221/results/meas_drive_epochs.csv.gz'); s = s[s.route == 'Loop']
assert len(L) == len(s) == 4724 and len(seen) == 4723
L['trace_file'] = [f'position_{i:05d}.npz' for i in L.position_idx]
chk['Loop'] = dict(poses=len(L), positions=len(seen), t=[L.t_mono_s.min(), L.t_mono_s.max()], x=[L.x_map_m.min(), L.x_map_m.max()], y=[L.y_map_m.min(), L.y_map_m.max()],
                   dup_pose_idx=L.pose_idx[L.duplicated('position_idx', keep=False)].tolist(),
                   vs_epochs_csv_max={c: float(np.abs(L[a].values - s[c].values).max()) for a, c in (('x_drive_m', 'x'), ('y_drive_m', 'y'), ('yaw_rad', 'psi'))})
rows = []
for _, r in L.iloc[::10].iterrows():
    for deg in (0.5, -0.5):
        c, q = np.cos(np.radians(deg)), np.sin(np.radians(deg)); u, v = r.x_map_m - ANCHOR[0], r.y_map_m - ANCHOR[1]
        x, y = ANCHOR[0] + c*u - q*v, ANCHOR[1] + q*u + c*v
        assert abs(np.hypot(x-ANCHOR[0], y-ANCHOR[1]) - np.hypot(u, v)) < 1e-12
        rows.append(dict(rot_position_idx=len(rows), source_pose_idx=r.pose_idx, source_position_idx=r.position_idx, run='Loop', t_mono_s=r.t_mono_s, delta_deg=deg,
                         x_map_m=x, y_map_m=y, z_m=TAG_Z, yaw_rad=r.yaw_rad + np.radians(deg), yaw_deg=r.yaw_deg + deg, trace_file=f'position_{len(rows):05d}.npz'))
R = pd.DataFrame(rows); assert len(R) == 946 and not R.duplicated(['x_map_m', 'y_map_m']).any()
chk['rot'] = dict(source_poses=len(R)//2, positions=len(R))
L.to_csv(OUT/'trace/LOOP_POSES.csv', index=False, float_format='%.17g', lineterminator='\n')
R.to_csv(OUT/'trace_rot/ROT_POSES.csv', index=False, float_format='%.17g', lineterminator='\n')
(OUT/'out/pose_check.json').write_text(json.dumps(chk, indent=1)); print(json.dumps(chk, indent=1))
