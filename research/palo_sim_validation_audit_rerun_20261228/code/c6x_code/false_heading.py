"""Heading solutions of h_s(dx, psi) = s: share of (dx, psi) with more than 4 solutions, slope sign flips vs K3(22), nominal subsets."""
import numpy as np, pandas as pd
from calib import *; from models import HM, bas; from subsets import NOM
D = Data(); X = np.arange(-2.5, 2.61, .1); p = np.deg2rad(np.arange(0, 360, 1.)); rows = []
def val(c): return bas(p, c['hm'])@c['fit'].coef(X)
k22 = np.sign(np.roll(val(calibrate(range(22), D)), -1, 0)-np.roll(val(calibrate(range(22), D)), 1, 0))
for m in HM:
    for n, S in NOM.items():
        V = val(calibrate(S, D, model=m)); cnt = []
        for j in range(len(X)):
            q = V[:, j]; q2 = np.roll(q, -1); lo, hi = np.minimum(q, q2), np.maximum(q, q2); lev = (q+q2)/2
            cnt.append([(lo <= l).__and__(hi > l).sum() for l in lev])
        cnt = np.array(cnt); g = np.sign(np.roll(V, -1, 0)-np.roll(V, 1, 0))
        rows.append(dict(model=m, n=n, share_gt4=(cnt > 4).mean(), max_solutions=cnt.max(), slope_flip_vs_K3_22=(g != k22).mean()))
pd.DataFrame(rows).round(4).to_csv('../results/false_heading.csv', index=False)
print(pd.DataFrame(rows).pivot(index='model', columns='n', values='share_gt4').round(3)); print(pd.DataFrame(rows).pivot(index='model', columns='n', values='slope_flip_vs_K3_22').round(3))
