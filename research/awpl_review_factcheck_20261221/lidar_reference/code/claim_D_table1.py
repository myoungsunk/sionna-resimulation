"""Claim D: re-aggregate the 120 stored error series (2 routes x 3 arms x 20 seeds) and compare with Table I."""
import numpy as np, pandas as pd
from common import *
rows = []
tab = pd.read_csv(C6/'results/Table_I_kr716.csv', encoding='utf-8-sig')
lab = {'H0': 'DR', 'H1': 'DR + range', 'H2': 'DR + range + s'}
for r in ['Loop', 'Zigzag']:
    for a in ARMS:
        t, h, p = load_series(r, a)
        hm = np.median(np.sqrt((h**2).mean(0))); pm = np.median(np.sqrt((p**2).mean(0)))
        row = tab[(tab.Trajectory == r) & (tab.Method == lab[a])].iloc[0]
        rows.append(dict(route=r, arm=a, epochs=len(t), seeds=h.shape[1], head_med_deg=hm, pos_med_cm=pm,
                         tableI_head=row.iloc[2], tableI_pos=row.iloc[3],
                         match=bool(round(hm, 2) == row.iloc[2] and round(pm, 1) == row.iloc[3])))
df = pd.DataFrame(rows); df.to_csv(OUT/'claim_D_table1.csv', index=False); print(df.to_string())
