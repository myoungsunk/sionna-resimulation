"""앵커 후보 8곳 기록, 기하 확인, 세 경로 자세 표. RT를 돌리기 전에 한 번 실행한다."""
import csv, hashlib, json
from pathlib import Path
import numpy as np, pandas as pd
O = Path(__file__).resolve().parents[1]; V = O.parents[1]; ROOT = V.parent
PKG = ROOT/'artifacts/F6_RF_PACKAGE_MEASTRAJ_20261212'; MAP = ROOT/'artifacts/F6_LEFT_SWEEP_SHADOW_20261127/REFERENCE_MAP_STATIC_20261203/reference_map_2cm.pgm'
S = json.loads((PKG/'SOURCE_MANIFESTS/scene_f6/SCENE.json').read_bytes()); sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()

# 자세: Loop 0..4722 은 stage2 LOOP_POSES.csv 의 position_idx 그대로, 이어서 B, C2(Zigzag)
frames = [pd.read_csv(V/'stage2/loop_rt/trace/LOOP_POSES.csv', float_precision='round_trip').assign(source='stage2/loop_rt/trace/LOOP_POSES.csv')]; n = 4723
for r, k in (('B', 2700), ('C2', 1407)):
    p = pd.read_csv(PKG/r/'POSES.csv', float_precision='round_trip'); m = pd.read_csv(PKG/r/'RF_MEASUREMENTS.csv', float_precision='round_trip')
    assert len(p) == len(m) == k and (p.pose_id == m.pose_id).all() and not p.duplicated(['x_m', 'y_m']).any()
    frames.append(pd.DataFrame(dict(pose_idx=p.pose_id, position_idx=n + p.index, run=r, txn=m.txn, t_mono_s=m.t_mono_s, x_map_m=p.x_m, y_map_m=p.y_m, z_m=p.z_m, yaw_rad=np.radians(p.yaw_deg), yaw_deg=p.yaw_deg,
                                    eligible_for_comparison=p.eligible_for_comparison, source=f'F6_RF_PACKAGE_MEASTRAJ_20261212/{r}/POSES.csv')))
    n += k
A = pd.concat(frames, ignore_index=True)[['pose_idx', 'position_idx', 'run', 'txn', 't_mono_s', 'x_map_m', 'y_map_m', 'z_m', 'yaw_rad', 'yaw_deg', 'eligible_for_comparison', 'source']]
A['trace_file'] = [f'position_{i:05d}.npz' for i in A.position_idx]; A['eligible_for_comparison'] = A.eligible_for_comparison.astype('Int64'); assert n == 8830 and len(A) == 8831
A.to_csv(O/'ALL_POSES.csv', index=False, float_format='%.17g', lineterminator='\n')

# 후보: (좌표, 분류, 이유). y=0, 벽과의 대칭 위치는 경로가 겹쳐 주파수별 재추적이 늘 수 있어 피했다.
C = dict(C0=(5.3586, .0156, 'existing', '기존 앵커 위치. Loop·RT1 trace와 같은 좌표'),
         C1=(2.05, .0156, 'straight_end', '직선 구간 뒤쪽 끝. 세 주행의 최소 x(2.02 m) 부근, 중심선'),
         C2=(7.88, .0156, 'straight_end', '직선 구간 앞쪽 끝. 세 주행의 최대 x(7.90 m) 부근, 중심선'),
         C3=(3.75, .945, 'corner', '왼쪽 우묵한 벽의 안쪽 모서리. 두 벽에서 0.2 m'),
         C4=(4.45, -1.615, 'corner', '오른쪽 우묵한 벽의 안쪽 모서리. 두 벽에서 0.2 m. 앞쪽 통로 일부가 벽에 가림'),
         C5=(5.3586, .69, 'side', '기존 앵커 옆 왼쪽 측방. 벽에서 0.2 m'),
         C6=(7.88, -.79, 'side_end', '앞쪽 끝의 오른쪽 측방. 벽에서 0.2 m. C7과 대각'),
         C7=(2.05, .785, 'side_end', '뒤쪽 끝의 왼쪽 측방. 벽에서 0.2 m. C6과 대각'))
M = S['map']; W = [(np.array(p), np.array(q)) for k in ('left_wall_xy_m', 'right_wall_xy_m') for p, q in zip(M[k][:-1], M[k][1:])] + [(np.array([x, -1.075]), np.array([x, .99])) for x in M['closure_x_m']]
raw = MAP.read_bytes().split(b'\n', 3); w, h = map(int, raw[1].split()) if raw[1][:1] != b'#' else map(int, raw[2].split()); img = np.frombuffer(MAP.read_bytes()[-w*h:], np.uint8).reshape(h, w)[::-1]; assert (w, h) == (975, 300) and sha(MAP) == S['input_sha256']['REFERENCE_MAP_STATIC_20261203/reference_map_2cm.pgm']
iy, ix = np.nonzero(img < 100); occ = np.c_[-3.5 + (ix + .5)*.02, -3 + (iy + .5)*.02]
def dseg(p, a, b): t = np.clip((p-a) @ (b-a) / ((b-a) @ (b-a)), 0, 1); return np.linalg.norm(p - a - t*(b-a))
cr = lambda o, u, v: (u[..., 0]-o[..., 0])*(v[..., 1]-o[..., 1]) - (u[..., 1]-o[..., 1])*(v[..., 0]-o[..., 0])
P = A.drop_duplicates('position_idx')[['x_map_m', 'y_map_m']].values; run = A.drop_duplicates('position_idx').run.values; chk = {}
for k, (x, y, g, why) in C.items():
    p = np.array([x, y]); strips = [s for s in M['floor_strips_m'] if s[0] <= x <= s[1] and s[2] <= y <= s[3]]; b = np.zeros(len(P), bool)
    for a, q in W[:-2]: b |= (cr(a, q, p)*cr(a, q, P) < 0) & (cr(p, P, a)*cr(p, P, q) < 0)
    d = np.linalg.norm(P - p, axis=1); near = np.linalg.norm(occ - p, axis=1).min()
    chk[k] = dict(xyz=[x, y, 1.8], inside_floor=bool(strips), nearest_wall_m=float(min(dseg(p, a, q) for a, q in W)), nearest_occupied_map_cell_m=float(near), below_ceiling_m=round(M['ceiling_height_m']-1.8, 3),
                  horizontal_range_m=[float(d.min()), float(d.max())], expected_los={r: [int((~b[run == r]).sum()), int((run == r).sum())] for r in ('Loop', 'B', 'C2')})
    assert strips and chk[k]['nearest_wall_m'] >= .19
chk['map_alignment'] = {f'{n}': float(np.median([np.linalg.norm(occ - (a + t*(q-a)), axis=1).min() for a, q in W[i:j] for t in np.linspace(.05, .95, 10)])) for n, i, j in (('left_wall_median_gap_m', 0, 7), ('right_wall_median_gap_m', 7, 20))}
cols = next(csv.reader((V/'kit46_in/templates/placement_log.csv').open(encoding='utf-8-sig'))); plan = sha(V/'STAGE4_6_PLAN_KO.md')
with (O/'placement_log.csv').open('w', newline='', encoding='utf-8') as f:
    wr = csv.DictWriter(f, cols, lineterminator='\n'); wr.writeheader()
    for k, (x, y, g, why) in C.items():
        wr.writerow(dict(layout='F6_OFFICE_RT_SCENE', method='ALL', site_id=f'S{k[1:]}', anchor_id=k, x_m=repr(x), y_m=repr(y), z_m='1.8', yaw_deg='0', location_group=g, installable='미확인', transition_policy='미정', search_phase='candidate',
                         reason_if_excluded='', proof_reference=f'선정 이유: {why}. 도면 없이 장면 기하로 임의 선정. 기하 확인 out/geometry_check.json', plan_hash=plan))
(O/'out/geometry_check.json').write_text(json.dumps(chk, indent=1)); print(json.dumps(chk)); print(A.groupby('run', sort=False).position_idx.agg(['min', 'max', 'size']))
