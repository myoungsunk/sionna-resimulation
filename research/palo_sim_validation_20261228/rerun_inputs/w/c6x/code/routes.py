"""Route overlap: share of each drive's reference path within 10 cm (and +/-20 deg heading mod 180) of another drive's path."""
import numpy as np, pandas as pd
from other_drives import load
from scipy.spatial import cKDTree
N = ['Loop', 'B', 'b_seam055', 'Zigzag', 'c2orig', 'c2a', 'c2s', 'c2t']; P = {}
for n in N:
    U, X, T = load(n, 'data'); d = np.r_[0, np.cumsum(np.hypot(*np.diff(T[::10, 1:3], axis=0).T))]; g = np.arange(0, d[-1], .05)
    x, y = np.interp(g, d, T[::10, 1]), np.interp(g, d, T[::10, 2]); a = np.arctan2(np.gradient(y), np.gradient(x)); P[n] = np.c_[x, y, a]
    print(n, 'path %.1f m, dur %.0f s, x %.2f..%.2f, dx max %.2f' % (d[-1], T[-1, 0]-X[0, 0], x.min(), x.max(), x.max()-3.311))
M = pd.DataFrame(index=N, columns=N, dtype=float)
for a in N:
    for b in N:
        t = cKDTree(P[b][:, :2]); idx = t.query_ball_point(P[a][:, :2], .10); ok = [any(abs((P[a][i, 2]-P[b][j, 2]+np.pi/2) % np.pi-np.pi/2) < np.deg2rad(20) for j in J) for i, J in enumerate(idx)]; M.loc[a, b] = np.mean(ok)
print((100*M).round(0).to_string()); (100*M).round(1).to_csv('../results/route_overlap_percent.csv')
d = pd.read_csv('../results/other_drives_all.csv', dtype={'stations': str}); s = d[(d.start == 'data')]
e = s[s.set == 'ends3']; ref = s[s.set.isin(['H0', 'H1'])].groupby('drive')[['head', 'xy']].min(); e = e.assign(dh=e['head']-e.drive.map(ref['head']), dx=e.xy-e.drive.map(ref.xy)); print(e[(e.dh > 0) | (e.dx > 0)][['drive', 'stations', 'head', 'xy', 'dh', 'dx']].round(2).to_string())
print(e.pivot(index='stations', columns='drive', values='head').round(1).to_string())
