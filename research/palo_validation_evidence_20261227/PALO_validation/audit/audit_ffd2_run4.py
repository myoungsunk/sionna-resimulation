"""Audit of run4 (orientation F + ports corrected): residual RMSE per route from slot data, G5 cell count, H2 gaps."""
import pandas as pd, numpy as np
r = pd.read_csv('ffd2/run4/out/resid_slots.csv.gz'); b = r[r.both.astype(bool)]
e = [c for c in r.columns if c.startswith('e_')]; rm = lambda x: np.sqrt((x**2).mean())
print(b.groupby('route')[e].agg(rm).round(4).to_string())
s = [c for c in r.columns if c.startswith('s_') and c != 's_meas']
print('corr with s_meas'); print(b.groupby('route').apply(lambda g: pd.Series({c: np.corrcoef(g.s_meas, g[c])[0, 1] for c in s}), include_groups=False).round(3).to_string())
g = pd.read_csv('ffd2/run4/out/gates.csv'); print(g.groupby('cond')[['G5_H1', 'G5_H2']].sum().T.to_string())
p = pd.read_csv('ffd2/run4/out/gaps.csv'); p = p[~p.misscal & (p.arm == 'H2')]
print(p[['contrast', 'held', 'gap_from', 'gap_to', 'tol']].round(2).to_string(index=False))
