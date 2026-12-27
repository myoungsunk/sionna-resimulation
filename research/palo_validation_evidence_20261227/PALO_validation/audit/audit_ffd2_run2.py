"""Audit of run2 (tag 180): residual RMSE per route from slot data, G5 cell count, gap table, where D errs."""
import pandas as pd, numpy as np
r = pd.read_csv('ffd2/run2/out/resid_slots.csv.gz'); print(r.columns.tolist()); b = r[r.both.astype(bool)]
e = [c for c in r.columns if c.startswith('e_')]
print(b.groupby('route')[e].agg(lambda x: np.sqrt((x**2).mean())).round(4).to_string())
g = pd.read_csv('ffd2/run2/out/gates.csv'); print(g.groupby('cond')[['G5_H1', 'G5_H2']].sum().to_string()); print(g[g.G5_H1 | g.G5_H2][['cond', 'held', 'G5_H1', 'G5_H2']].to_string(index=False))
p = pd.read_csv('ffd2/run2/out/gaps.csv'); p = p[~p.misscal & (p.arm == 'H2')]
print(p[['contrast', 'held', 'gap_from', 'gap_to', 'tol']].round(2).to_string(index=False))
