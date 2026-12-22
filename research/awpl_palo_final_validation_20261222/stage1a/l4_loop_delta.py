"""Loop Table I reference = map-ICP yaw - delta_Loop (1.8814 deg, truth.py rule on R30). Rescore and rerun with other delta values."""
import sys, numpy as np, pandas as pd
sys.path.insert(0, '/home/user/work/palo_final/code'); import ekf_diag as D
DL = 1.8813502194819516; L = D.load('Loop'); Tr = L['Tr']; rows = []
for dl in [0.0, 1.0, 1.8, DL, 2.27, 2.5361, 3.0]:
    ref = Tr.copy(); ref['yaw'] = Tr.yaw + np.deg2rad(DL - dl)
    r = dict(delta_deg=dl)
    for a in ('H0', 'H1', 'H2'):
        s = np.load(f'{D.C6}/results/series/kr716_Loop_{a}.npz'); t, h = s['t'], s['h']; old = np.interp(t, Tr.t, Tr.yaw)
        e = np.rad2deg(D.wrap(np.deg2rad(h) + old[:, None] - np.interp(t, ref.t, ref.yaw)[:, None])); r[f'rescore_{a}'] = float(np.median(np.sqrt((e**2).mean(0))))
        per, *_ = D.run('Loop', a, Tr=ref); r[f'rerun_{a}_head'], r[f'rerun_{a}_pos'] = D.table(per)
    rows.append(r); print(r, flush=True)
pd.DataFrame(rows).to_csv('out/L4_loop_delta.csv', index=False)
