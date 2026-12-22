"""정지 899 pose에서 L3~L6이 신규 RT 없이 모두 계산되는지 확인한다. 저장소 루트에서: python -B pose_levels.py <출력폴더>
L3=meas_ffd_forward의 FFD 직접식, L4=RT H_LoS, L5=RT H_full(s_sim), L6=s_meas. 모두 Hann, 4x ZP, 30% leading edge, TX0_swapped."""
import json, sys
from pathlib import Path
import numpy as np, pandas as pd
sys.path.insert(0, '.')
from meas_ffd_forward import load_forward, FFDParityError
out = Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
Z = Path('deliverables/AWPL_3ZONE_GITHUB_20261210/payload')
K = Path('artifacts/AWPL_STATION_SWEEP_EQ5_20261209_git')
# 41-bin 뱅크는 1e-4 게이트를 넘으므로(최대 2.26e-4) phase1_bc2_parallel과 같은 257-bin 뱅크를 쓴다.
fw = load_forward('deliverables/AWPL_Station_Sweep_1_Measurement_RT_20261209.zip', Z, bank41=(), bank257=(K/'LP_plus45_bank.npz', K/'LP_minus45_bank.npz'))
try: load_forward('deliverables/AWPL_Station_Sweep_1_Measurement_RT_20261209.zip', Z, bank41=None, bank257=()); a41 = None
except FFDParityError as e: a41 = e.audit
json.dump(dict(direct_257=fw.parity, raw_41=a41), open(out/'ffd_parity.json', 'w', encoding='utf8'), indent=1, default=str)
p = pd.read_csv(Z/'forward_replay_inputs/poses.csv', float_precision='round_trip').drop(columns=['split', 'physical_block'])
# poses.csv의 split은 예전 3/5/18 sweep 분할이므로 5/7/14 분할은 predictions.csv에서 가져온다.
p = p.merge(pd.read_csv(Z/'results/predictions.csv')[['station', 'rf_dir', 'split', 'physical_block']], on=['station', 'rf_dir'], validate='1:1')
m = pd.read_csv('artifacts/AWPL_STATION_SWEEP_EQ5_20261209_git/research/awpl_station_sweep_eq5_20261209/data/station_sweep_points.csv')
d = m.merge(p[['station', 'rf_dir', 'q', 'yaw_rad', 'split', 'physical_block']], on=['station', 'rf_dir'], validate='1:1')
assert len(d) == 899 and d.split.value_counts().to_dict() == {'test': 483, 'val': 246, 'train': 170} and (d.groupby('physical_block').split.nunique() == 1).all()
d['s_L3'] = fw.bank.q_map(d[['x_m', 'y_m', 'yaw_rad']].to_numpy(float)); d['s_L4'] = d.q; d['s_L5'] = d.s_sim; d['s_L6'] = d.s_meas
L = ['s_L3', 's_L4', 's_L5', 's_L6']; assert np.isfinite(d[L]).all().all()
d[['station', 'physical_block', 'split', 'rf_dir', 'x_m', 'y_m', 'dx_m', 'psi_deg', *L]].to_csv(out/'pose_levels_899.csv', index=False)
print('행', len(d), '최대 |L3-L4|', np.abs(d.s_L3-d.s_L4).max())
print('RMS 차이:', {f'{a[2:]}-{b[2:]}': round(float(np.sqrt(np.mean((d[a]-d[b])**2))), 4) for a, b in (('s_L3', 's_L4'), ('s_L4', 's_L5'), ('s_L5', 's_L6'), ('s_L4', 's_L6'))})
