"""kern.py 를 (1) 정책 키트에 든 원본 실측 재생 결과(evidence/*/by_seed.csv)와 시드별로 대조한다."""
import sys, time
from pathlib import Path
import numpy as np, pandas as pd
sys.path.insert(0, str(Path(__file__).parent)); from kern import *
KIT = Path(sys.argv[1]); AXES = W/'research/awpl_heading_rmse_vs_axes_20261221'; q = pd.read_csv(CMP/'c6_snapshot/calibration/stations_22.csv', float_precision='round_trip'); M = Station(q.dx, q.c0, q.a, q.b); bad = 0
for r in ('Loop', 'B', 'Zigzag'):
    z = np.load(AXES/(f'c6_snapshot/inputs/{r}.npz' if r != 'B' else 'supplementary_inputs/B.npz')); D = Drive(z['U'], z['Tr'], z['win']); E = pd.read_csv(KIT/f'evidence/{r}/by_seed.csv')
    for p in POL:
        t = time.time(); v = D.run(z['X'], p, M); e = E[E.policy == p]; c = np.abs(v-e[['grid_heading_rmse_deg', 'rf_heading_rmse_deg', 'grid_position_p95_m', 's_attempt', 'nis_reject', 'removed_after_nis', 's_accept']].values).max(0); bad = max(bad, c.max()); print(r, p, 'median', np.median(v[:, :2], 0).round(4), 'max diff', c[:3], 'counts', c[3:], round(time.time()-t, 2), 's', flush=True)
print('MAX', bad, 'PASS' if bad < 1e-6 else 'FAIL')
