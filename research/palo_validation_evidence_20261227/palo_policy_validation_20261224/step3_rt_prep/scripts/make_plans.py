"""dev00_P0F, dev00_P45F 잠정 경로: 운동 참값 20 Hz, RF 슬롯, RT 자세 표, 필터 입력(U, X 틀, Tr, win, txn). RT는 돌리지 않는다.
공식 키트의 plans 명세가 오면 PROVISIONAL 상수만 바꾸거나, plans/*_poses.csv 와 *_inputs.npz 를 통째로 교체한다."""
import json, sys
from pathlib import Path
sys.dont_write_bytecode = True
B = Path(__file__).resolve().parents[1]; PL = B/'plans'; OUT = B/'out'; sys.path.insert(0, str(B.parent/'step1/scripts'))
import policy
import numpy as np, pandas as pd

# 계획서 06쪽이 정한 값
STEP_DEG, STOP_S, EXTRA_S, RAMP_S, MOTION_MS, RF_MS = 45., .5, 12., .5, 50, 300
EXTRA_AT = dict(P0F=90., P45F=45.)
# 계획서 06쪽 그림의 벡터 좌표에서 읽은 값 (plans/fig06_digitized.csv, 자가 점검이 대조한다)
RATE_DPS = 5.625; REST_S = 3.          # 좌우 묶음마다 앞뒤 3초. 묶음 54초 x 2 = 108초
# PROVISIONAL: 계획서가 정하지 않은 값
ZONE_M, OFFSET_M, SIDE = 1.24, 0., -1  # 가운데 구역, 오프셋 없음, 앵커의 -x 쪽
LATERAL_M = 0.                         # 앵커와 같은 y
BASE_YAW_DEG = 0.                      # 복도 +x. -x 쪽에서는 앵커를 향한다
TURN_ORDER = (+1, -1)                  # 왼쪽(반시계) 먼저
GYRO_BIAS_DPS, GYRO_ARW, MOTION_SEED = .03, .08, 20261224   # C6 필터의 bg0_deg, arw_deg(deg/sqrt(s))와 같은 값
# 기존 RT 좌표 규약 (stage2/loop_rt/code/make_poses.py)
REAR0, LAT0, ANCHOR, TAG_Z = 2.0476936631970295, 0.00571432716697462, (5.3586, .0156), .232

def profile(kind):
    """(각속도 dps, 헤딩 deg), 20 Hz 격자. 사다리꼴 각속도이고 모든 꺾임점이 격자 위에 있어 필터의 사다리꼴 적분과 정확히 맞는다."""
    seg = []                           # (시작 각속도, 끝 각속도, 길이)
    def stop(s): seg.append((0., 0., s))
    def turn(sgn): seg.extend([(0., sgn*RATE_DPS, RAMP_S), (sgn*RATE_DPS,)*2+(STEP_DEG/RATE_DPS-RAMP_S,), (sgn*RATE_DPS, 0., RAMP_S)])
    for side in TURN_ORDER:
        stop(REST_S)
        for leg, at in ((1, 45.), (1, 90.), (-1, 45.), (-1, 0.)): turn(side*leg); stop(STOP_S+(EXTRA_S if leg == 1 and at == EXTRA_AT[kind] else 0))
        stop(REST_S)
    knots = np.r_[0, np.cumsum([s[2] for s in seg])]; ms = np.round(knots*1000).astype(int); assert np.allclose(ms, knots*1000) and not (ms % MOTION_MS).any()
    t = np.arange(0, ms[-1]+1, MOTION_MS); w = np.zeros(len(t))
    for (a, b, _), i, j in zip(seg, ms[:-1], ms[1:]): k = (t >= i) & (t <= j); w[k] = a+(b-a)*(t[k]-i)/(j-i)
    return t/1000, w, np.r_[0, np.cumsum((w[1:]+w[:-1])/2*MOTION_MS/1000)]

def build(kind):
    name = f'dev00_{kind}'; t, w, h = profile(kind); n = len(t); x = ANCHOR[0]+SIDE*(ZONE_M+OFFSET_M); y = ANCHOR[1]+LATERAL_M; yaw = BASE_YAW_DEG+h
    Tr = np.c_[t, np.full(n, x-REAR0), np.full(n, y-LAT0), np.deg2rad(yaw)]
    g = np.random.default_rng(MOTION_SEED); wm = w+GYRO_BIAS_DPS+g.standard_normal(n)*GYRO_ARW/np.sqrt(MOTION_MS/1000); ds = np.zeros(n)   # 두 경로가 같은 난수를 쓴다. 제자리 회전은 이동이 0이라 바퀴 배율 오차도 0이다
    U = np.c_[t, ds, np.deg2rad(wm)]; txn = np.arange(int(round(t[-1]*1000))//RF_MS+1); tr = txn*RF_MS/1000
    yr = np.interp(tr, t, yaw); D = np.abs((yr+45) % 90-45) > 37.5
    T0 = policy.turning(np.c_[t, ds, np.deg2rad(w)], tr)[0]; T1, empty = policy.turning(U, tr); assert not empty.any()
    P = pd.DataFrame(dict(run=name, txn=txn, t_mono_s=tr, x_map_m=x, y_map_m=y, z_m=TAG_Z, yaw_rad=np.deg2rad(yr), yaw_deg=yr, x_drive_m=x-REAR0, y_drive_m=y-LAT0))
    S = pd.DataFrame(dict(txn=txn, t_s=tr, range_slot=txn % 2 == 0, yaw_deg=yr, rate_dps=np.interp(tr, t, w), D_truth=D.astype(int), T_truth_gyro=T0.astype(int), T_noisy_gyro=T1.astype(int)))
    kw = dict(index=False, float_format='%.17g', lineterminator='\n'); P.to_csv(PL/f'{name}_poses.csv', **kw); S.to_csv(PL/f'{name}_slots.csv', **kw)
    pd.DataFrame(dict(t_s=t, x_drive_m=Tr[:, 1], y_drive_m=Tr[:, 2], yaw_deg=yaw, rate_dps=w, gyro_meas_dps=wm, ds_m=ds)).to_csv(PL/f'{name}_truth20hz.csv', **kw)
    np.savez(PL/f'{name}_inputs.npz', U=U, Tr=Tr, X=np.c_[tr, np.full((len(tr), 2), np.nan)], txn=txn, win=np.array([t[0], t[-1]])); return P, S, t, w, h

if __name__ == '__main__':
    R = {k: build(k) for k in EXTRA_AT}; f = pd.read_csv(PL/'fig06_digitized.csv'); rows = []; cells = []
    for k, (P, S, t, w, h) in R.items():
        e = np.abs(np.interp(f.t_s, t, h)-f[f'{k}_deg']); dwell = {a: round(float(((w == 0) & (np.abs(h-a) < 1e-6)).sum()*MOTION_MS/1000), 2) for a in (0, 45, 90, -45, -90)}
        rows.append(dict(path=k, x_map_m=P.x_map_m[0], y_map_m=P.y_map_m[0], positions=len(P[['x_map_m', 'y_map_m']].drop_duplicates()), duration_s=t[-1], total_rotation_deg=round(float(np.abs(np.diff(h)).sum()), 9), max_rate_dps=np.abs(w).max(), moving_s=round(float((np.abs(np.diff(h)) > 0).sum()*MOTION_MS/1000), 2), rf_slots=len(P), range_slots=int(S.range_slot.sum()), final_yaw_deg=round(float(h[-1]), 9), fig06_max_err_deg=round(float(e.max()), 4), **{f'dwell_{a}_s': v for a, v in dwell.items()}))
        for src in ('T_truth_gyro', 'T_noisy_gyro'): cells.append(dict(path=k, T_source=src, **{f'D{d}T{c}': int(((S.D_truth == d) & (S[src] == c)).sum()) for d, c in ((1, 1), (0, 1), (1, 0), (0, 0))}))
    Q = pd.DataFrame(rows).set_index('path'); C = pd.DataFrame(cells); a, b = Q.loc['P0F'], Q.loc['P45F']
    assert all(a[c] == b[c] for c in ('x_map_m', 'y_map_m', 'duration_s', 'total_rotation_deg', 'max_rate_dps', 'moving_s', 'rf_slots', 'range_slots')) and a.total_rotation_deg == 360 and a.final_yaw_deg == b.final_yaw_deg == 0
    assert (Q.fig06_max_err_deg < .01).all() and a.duration_s < 284
    assert b.dwell_45_s-a.dwell_45_s == a.dwell_90_s-b.dwell_90_s == EXTRA_S
    slow = 2*(2*REST_S+4*(STEP_DEG/1.5+RAMP_S)+4*STOP_S+EXTRA_S); assert slow == 284      # 08쪽 "최대 284초"를 같은 구조가 재현한다
    # 48개 개발 경로의 RT 위치 수: P 4종은 블록마다 한 위치를 공유, 이동 경로는 이동 중 슬롯마다 한 위치. 직진 하한 속도와 거리 상한을 써 넉넉히 잡는다
    v = .024; mv = dict(A=3.55, D=.65, S=4*.255*np.pi/3, Z=6*.65); pos = {k: int(np.ceil(m/v/(RF_MS/1000)))+1 for k, m in mv.items()}; block = 1+sum(pos.values())
    cost = dict(sec_per_position=dict(loop_l1_76workers=15.04, stage5_C0=15.67, max_seen=35.77), dev00_pair=dict(positions=1, core_s=15.67), dev48=dict(positions_per_block={**pos, 'P_shared': 1}, positions=6*block, core_h=round(6*block*15.67/3600, 1), wall_min_at_24=round(6*block*15.67/24/60), wall_min_at_76=round(6*block*15.67/76/60)))
    Q.T.to_csv(OUT/'pairing_check.csv'); C.to_csv(OUT/'dt_cells.csv', index=False); (OUT/'rt_cost.json').write_text(json.dumps(cost, indent=1))
    print(Q.T.to_string(), C.to_string(), json.dumps(cost), f'slow path {slow} s', 'PASS', sep='\n')
