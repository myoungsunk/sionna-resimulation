"""Shift every RF observation time by +/- the worst tag-clock fit residual and replay the paper filter (H2). Inputs read-only.
usage: python -B -X utf8 shift.py <plus|minus>"""
import sys, shutil
from pathlib import Path
import numpy as np, pandas as pd
sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
C6 = Path('C:/Users/Myoungsun Kim/Documents/Codex/2026-12-15/cir-1-2-data-b-c2/work/awpl_c6_release_20261217/research/awpl_c6_range_error_20261217')
WORST = dict(Loop=0.01927, Zigzag=0.01361)   # s, residual_abs_max_ns of each run's clock_fit.json
sign = dict(plus=1, minus=-1)[sys.argv[1]]
root = HERE / sys.argv[1]
for d in ('code', 'calibration', 'inputs'): shutil.copytree(C6 / d, root / d)
shutil.copy(C6 / 'coefficients.json', root)
for route, dt in WORST.items():
    z = dict(np.load(C6 / f'inputs/{route}.npz', allow_pickle=False)); z['X'] = z['X'].copy(); z['X'][:, 0] += sign * dt
    np.savez(root / f'inputs/{route}.npz', **z)
sys.path[:0] = [str(root / 'code')]
import ekf
rows = []
for route in WORST:
    for arm in ('H1', 'H2'):
        per, _, _ = ekf.run(route, arm)
        rows.append(dict(shift_ms=sign * 1000 * WORST[route], route=route, arm=arm, heading_rmse_deg=per.head_rmse.median(), position_rmse_cm=100 * per.xy_rmse.median()))
        print(rows[-1], flush=True)
pd.DataFrame(rows).to_csv(HERE / f'result_{sys.argv[1]}.csv', index=False)
