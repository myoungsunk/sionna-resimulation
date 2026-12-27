"""Audit of run3 (tag 180 + anchor 180): residual RMSE per route from slot data, G5 cell count, H2 gaps,
and a post-hoc port-swap check (s_pred -> -s_pred). The swap check is exploration, not a verdict."""
import pandas as pd, numpy as np
r = pd.read_csv('ffd2/run3/out/resid_slots.csv.gz'); b = r[r.both.astype(bool)]
e = [c for c in r.columns if c.startswith('e_')]; s = [c for c in r.columns if c.startswith('s_') and c != 's_meas']; print(e, s)
rm = lambda x: np.sqrt((x**2).mean())
print(b.groupby('route')[e].agg(rm).round(4).to_string())
print('port-swap (s_meas + s_pred) RMSE'); print(b.groupby('route').apply(lambda g: pd.Series({c: rm(g.s_meas + g[c]) for c in s}), include_groups=False).round(3).to_string())
print('s_meas mean', b.groupby('route').s_meas.mean().round(3).to_dict(), {c: b[c].mean().round(3) for c in s})
g = pd.read_csv('ffd2/run3/out/gates.csv'); print(g.groupby('cond')[['G5_H1', 'G5_H2']].sum().T.to_string())
p = pd.read_csv('ffd2/run3/out/gaps.csv'); p = p[~p.misscal & (p.arm == 'H2')]
print(p[['contrast', 'held', 'gap_from', 'gap_to', 'tol']].round(2).to_string(index=False))
