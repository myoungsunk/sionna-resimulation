"""포트 네 조합의 s 잔차 RMSE (판정에 쓰지 않음). ②와 같은 시점. -> out/port_combos.csv"""
from pathlib import Path
import numpy as np, pandas as pd
R = Path(__file__).resolve().parents[1]; T = pd.read_csv(R/'out/resid_slots.csv.gz'); L = []; CO = [('+45', '-45'), ('+45', '+45'), ('-45', '-45'), ('-45', '+45')]
for k in ('new', 'old'):
    for r in ('Loop', 'Zigzag', 'B'):
        z = np.load(R/f"cache/ports_{k}_{'loop' if r == 'Loop' else 'bz'}.npz"); i = np.flatnonzero(z['run'] == {'Zigzag': 'C2'}.get(r, r)); q = T[(T.route == r) & T.both]; d = np.abs(z['t'][i][None]-q.t.values[:, None]); assert d.min(1).max() < 1e-3; S = z['S'][i[d.argmin(1)]]
        for c, (tx, a) in enumerate(CO): e = q.s_meas.values-S[:, c]; L.append(dict(bank=k, route=r, anchor_tx=tx, logA=a, n=len(e), rmse=np.sqrt((e**2).mean()), mean=e.mean(), corr_meas=np.corrcoef(q.s_meas, S[:, c])[0, 1]))
        for c, n in ((0, 'F' if k == 'new' else 'X'), (3, 'H' if k == 'new' else 'Y')): assert np.abs(S[:, c]-q[f's_{n}']).max() < 1e-7, n
L = pd.DataFrame(L); L.to_csv(R/'out/port_combos.csv', index=False, float_format='%.6g'); print(L.pivot(index=['bank', 'anchor_tx', 'logA'], columns='route', values=['rmse', 'corr_meas']).round(3).to_string())
