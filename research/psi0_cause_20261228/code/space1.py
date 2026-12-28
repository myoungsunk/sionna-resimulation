"""Room or robot? Model-free checks with measured minus RT (confirmed mounting), |dx| >= 1.65 m. Written before results.
A pairs of drive transactions with the SAME robot-anchor geometry (anchor bearing in the robot frame within 10 deg, horizontal distance within 10 cm):
   near = same place in the room (<= 6 cm), far = another place (>= 25 cm, same side), other = the other side. Pairs come from different drives, or from the same drive > 20 s apart.
   A robot-only cause gives equal mean squared difference for near and far. A room-fixed cause gives near < far.
   And pairs at the same place with DIFFERENT robot bearing (> 40 deg): a cause fixed in the room is seen through the tag, so no equality is expected; listed only.
B repeat visits of the sweep: rms difference of s at the same heading, for two visits 2-3 cm apart, as the floor of what any model can reach."""
import sys; sys.path.insert(0, '/home/user/w/c6x/code'); from other_drives import *
from scipy.spatial import cKDTree
w = lambda a: (a+180) % 360-180; A = []
for j, (n, _) in enumerate(JOBS[:8]):
    U, X, T = load(n, 'data'); f = [np.interp(X[:, 0], T[:, 0], T[:, k]) for k in (1, 2, 3)]; k = np.isfinite(X[:, 1]); dx, dy = f[0]-kern.AX, f[1]-kern.AY; A.append(np.c_[dx, dy, np.rad2deg(f[2]), X[:, 1], np.load(f'/home/user/w/rt/s2/{n}.npz')['s'], np.full(len(X), j), X[:, 0]][k])
A = np.concatenate(A); A = A[np.abs(A[:, 0]) >= 1.65]; rel = w(np.rad2deg(np.arctan2(-A[:, 1], -A[:, 0]))-A[:, 2]); rho = np.hypot(A[:, 0], A[:, 1]); e = A[:, 3]-A[:, 4]
F = np.c_[np.cos(np.deg2rad(rel)), np.sin(np.deg2rad(rel))]/np.deg2rad(10); P = cKDTree(np.c_[F, rho/.10]).query_pairs(1., output_type='ndarray'); P = P[(A[P[:, 0], 5] != A[P[:, 1], 5]) | (np.abs(A[P[:, 0], 6]-A[P[:, 1], 6]) > 20)]
d = np.hypot(A[P[:, 0], 0]-A[P[:, 1], 0], A[P[:, 0], 1]-A[P[:, 1], 1]); same = np.sign(A[P[:, 0], 0]) == np.sign(A[P[:, 1], 0]); D2 = (e[P[:, 0]]-e[P[:, 1]])**2; M2 = (A[P[:, 0], 3]-A[P[:, 1], 3])**2; xd = A[P[:, 0], 5] != A[P[:, 1], 5]; print('pairs', len(P))
fr = np.abs(rel[P[:, 0]]) < 90; L = A[P[:, 0], 0] < 0; bins = [0, .03, .06, .1, .15, .25, .4, .7, 1.2]
def boot(m):   # block bootstrap over 0.3 m x-cells
    c = np.round(A[P[m, 0], 0]/.3).astype(int); u = np.unique(c); g = np.random.default_rng(0); S = np.array([[D2[m][c == k].sum(), (c == k).sum()] for k in u]); b = [np.sqrt((q := S[g.integers(0, len(u), len(u))].sum(0))[0]/q[1]) for _ in range(500)]; return np.percentile(b, [5, 95]).round(2)
for nm, m0 in (('left front', L & fr), ('left rear', L & ~fr), ('right front', ~L & fr), ('right rear', ~L & ~fr)):
    print('\n', nm, 'rms residual %.3f' % np.sqrt(np.mean(e[(np.abs(rel) < 90) == ('front' in nm)][(A[(np.abs(rel) < 90) == ('front' in nm), 0] < 0) == ('left' in nm)]**2)))
    print('  distance between places:', ' '.join(f'{lo:.2f}-{hi:.2f} m: {np.sqrt(D2[m].mean()):.3f} (n {m.sum()})' for lo, hi in zip(bins, bins[1:]) if (m := m0 & same & (d >= lo) & (d < hi)).sum() > 60))
    for t, m in (('near <=6cm', m0 & same & (d <= .06)), ('far >=25cm', m0 & same & (d >= .25)), ('near, other drive', m0 & same & (d <= .06) & xd), ('far, other drive', m0 & same & (d >= .25) & xd)):
        if m.sum() > 60: print('  ', t, m.sum(), 'rms diff %.3f' % np.sqrt(D2[m].mean()), boot(m))
m = ~same; print('\nother side: rms diff %.3f n %d' % (np.sqrt(D2[m].mean()), m.sum()), 'same side any place %.3f' % np.sqrt(D2[same].mean()))
S = POSES; print('\nB repeats'); 
for a, b in ((.28, .31), (2.10, 2.12), (2.42, 2.44), (2.72, 2.75)):
    md = S.groupby('station').dx_m.median(); p, q = [S[S.station == (md-v).abs().idxmin()].sort_values('psi_deg') for v in (a, b)]; it = np.interp(p.psi_deg, q.psi_deg, q.s_PRIMARY); print(a, b, 'rms diff %.3f' % np.sqrt(np.mean((p.s_PRIMARY-it)**2)), 'y', p.y_m.iloc[0], q.y_m.iloc[0], list(md[(md-a).abs() < .005].index), list(md[(md-b).abs() < .005].index))
