"""P6 1단계: 8개 주행의 거래별 잔차 표. 저장소 루트에서: python -B residuals.py <출력폴더>
e63 = s_L6 - s_L3(GT pose), e65 = s_L6 - s_L5(B, C2만). GT는 map-ICP(독립 참값 아님)라 원인 규명용이다."""
import json, os, sys
from pathlib import Path
import numpy as np, pandas as pd
I = Path('meas_ffd_ekf_results/phase1_inputs'); S = Path('meas_ffd_ekf_results/phase2_short_cache')
os.environ.update(BC2_ROOT=str((I/'bc2').resolve()), WORK=str((I/'reference_precompute').resolve()))
sys.path[:0] = ['.', str(I/'analysis')]
from meas_ffd_forward import load_forward, _fp_tx0_swapped, RT_ANCHOR, V4_ANCHOR, REAR0, LAT0
from truth import truth
sys.modules['model'] = type(sys)('model')   # ekf_meas가 import만 하는 적합 모델. inputs()에는 쓰이지 않고 별도 캐시를 요구한다
from ekf_meas import inputs
from still import still_flags
out = Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
K = Path('artifacts/AWPL_STATION_SWEEP_EQ5_20261209_git'); RT = Path('artifacts/F6_MEASTRAJ_RT_GITHUB_20261213/data/F6_RF_PACKAGE_MEASTRAJ_20261212')
fw = load_forward('deliverables/AWPL_Station_Sweep_1_Measurement_RT_20261209.zip', 'deliverables/AWPL_3ZONE_GITHUB_20261210/payload', bank41=(), bank257=(K/'LP_plus45_bank.npz', K/'LP_minus45_bank.npz'))
rows, info = [], []
for run in ('B', 'C2', 'A1_R19B', 'A2_R19B', 'A2_R20', 'C2S_R20', 'S1_R18', 'S2_R18'):
    if run in ('B', 'C2'):
        rf = pd.read_csv(I/f'bc2/ekf_export/rf_txn_{run}.csv'); rf['t'] = rf.t_begin_mono_ns*1e-9
        U = inputs(run); U['still'] = still_flags(run, len(U), U.ds.values); T, _ = truth(run)
    else:
        rf = pd.read_csv(S/run/f'rf_txn_{run}.csv'); U = pd.read_csv(S/run/'controls.csv'); T = pd.read_csv(S/run/'truth.csv')
    n0 = len(rf); nall = int(rf.s.notna().sum())
    U = U.sort_values('t'); T = T.dropna(subset=['t', 'x', 'y', 'yaw']).sort_values('t'); yaw = np.unwrap(T.yaw)
    d = rf[np.isfinite(rf.s) & np.isfinite(rf.t)].sort_values('t')
    v = np.diff(d.t); per = [np.median(v), np.percentile(v, 95), v.max(), d.t.iloc[-1]-d.t.iloc[0]]
    d = d[d.t.between(max(T.t.iloc[0], U.t.iloc[0]), min(T.t.iloc[-1], U.t.iloc[-1]))]   # GT 외삽 없음
    t = d.t.to_numpy(); j = np.clip(np.searchsorted(T.t, t), 1, len(T)-1)
    g = pd.DataFrame(dict(run=run, txn=d.txn.to_numpy(), t=t, pair_leg=d.pair_leg.to_numpy(), x=np.interp(t, T.t, T.x)+REAR0, y=np.interp(t, T.t, T.y)+LAT0, yaw=np.interp(t, T.t, yaw),
        gt_gap_s=T.t.to_numpy()[j]-T.t.to_numpy()[j-1], s6=d.s.to_numpy(), fp_max_dbm=np.maximum(d.fp_A_dbm, d.fp_B_dbm).to_numpy()))
    k = np.clip(np.searchsorted(U.t, t), 1, len(U)-1); k -= (t-U.t.to_numpy()[k-1]) < (U.t.to_numpy()[k]-t)
    g['still'] = U.still.to_numpy(bool)[k]
    # 경로 길이와 누적 회전량은 바퀴·IMU에서 얻는다. GT 잡음이 정지 중 거리로 쌓이는 것을 막는다.
    dt = np.diff(U.t, prepend=U.t.iloc[0]); mv = ~U.still.to_numpy(bool)
    g['path_m'] = np.interp(t, U.t, np.cumsum(np.abs(U.ds)*mv)); g['turn_rad'] = np.interp(t, U.t, np.cumsum(np.abs(U.wz)*dt*mv))
    st = g[['x', 'y', 'yaw']].to_numpy(float); g['s3'] = fw.bank.q_map(st, RT_ANCHOR); g['s3_v4'] = fw.bank.q_map(st, V4_ANCHOR)
    for q, a in (('e63_yaw_p1', 1.), ('e63_yaw_m1', -1.)): g[q] = g.s6-fw.bank.q_map(st+[0, 0, np.radians(a)], RT_ANCHOR)   # GT yaw 1도 오차 민감도
    for w in (-.3, -.15, .15, .3): g[f'e63_dt{round(w*1000):+d}ms'] = g.s6-fw.bank.q_map(np.column_stack((np.interp(t+w, T.t, T.x)+REAR0, np.interp(t+w, T.t, T.y)+LAT0, np.interp(t+w, T.t, yaw))), RT_ANCHOR)   # RF 시각에 w초를 더해 GT를 읽는다. 양 끝은 GT 끝값 유지
    g['clock_gate_pass'] = d.clock_gate_pass.to_numpy() if 'clock_gate_pass' in d else ''
    g['r'] = np.hypot(g.x-V4_ANCHOR[0], g.y-V4_ANCHOR[1]); g['phi_deg'] = np.degrees(np.arctan2(g.y-V4_ANCHOR[1], g.x-V4_ANCHOR[0])); g['s4'] = g['s5'] = np.nan
    chk = {}
    if run in ('B', 'C2'):
        m = pd.read_csv(RT/run/'RF_MEASUREMENTS.csv'); a = {q: _fp_tx0_swapped(np.load(RT/run/f'H_{f}.npy')[..., 0]) for q, f in (('s4', 'LoS'), ('s5', 'full'))}
        z = g[['txn', 'x', 'y', 'yaw']].merge(m[['txn', 'x_map_m', 'y_map_m', 'yaw_deg']].assign(s4=a['s4'], s5=a['s5']), on='txn', how='left', validate='1:1'); g['s4'], g['s5'] = z.s4.to_numpy(), z.s5.to_numpy()
        chk = dict(rt_n=len(m), rt_matched=int(z.s5.notna().sum()), rt_xy_max_m=float(np.hypot(z.x-z.x_map_m, z.y-z.y_map_m).max()), rt_yaw_max_deg=float(np.nanmax(np.degrees(np.abs(np.angle(np.exp(1j*(z.yaw-np.radians(z.yaw_deg)))))))), L3_L4_max=float((g.s3-g.s4).abs().max()), L4_L5_rms=float(np.sqrt(((g.s4-g.s5)**2).mean())))
    g['e63'] = g.s6-g.s3; g['e63_v4'] = g.s6-g.s3_v4; g['e65'] = g.s6-g.s5; assert np.isfinite(g.e63).all()
    g['slot'] = np.rint((g.t-g.t.iloc[0])/.29996).astype(int) if len(g) else 0
    step = g.t.diff().div(g.slot.diff()); assert (g.slot.diff().dropna() > 0).all()
    rows.append(g)
    info.append(dict(run=run, txn_rows=n0, s_valid=nall, dt_med_s=per[0], dt_p95_s=per[1], dt_max_s=per[2], span_s=per[3], gt_rows=len(T), used=len(g), still_n=int(g.still.sum()), gt_gap_max_s=g.gt_gap_s.max(), path_m=g.path_m.iloc[-1]-g.path_m.iloc[0], turn_deg=np.degrees(g.turn_rad.iloc[-1]-g.turn_rad.iloc[0]), slot_step_min=step.min(), slot_step_max=step.max(), **chk))
    print(info[-1], flush=True)
pd.concat(rows).to_csv(out/'residuals.csv', index=False); pd.DataFrame(info).to_csv(out/'run_counts.csv', index=False, encoding='utf-8-sig')
