"""Sample of poses (rules file). Written before any trace."""
import sys; sys.path[:0] = ['/home/user/w/job']; from worlds import *; R0 = Path('/home/user/w/rt')
g = np.random.default_rng(20261229); D = np.load(R0/'drives.npz'); o = []
for n in DRV:
    U, X, T, P = pose(n); z = D[n]; assert len(z) == len(X); dx = z[:, 0]-5.3564; zone = np.digitize(np.abs(dx), [.8, 2.]); quad = np.round((z[:, 2] % 360)/90).astype(int) % 4; ok = np.isfinite(X[:, 1])
    for a in range(3):
        for q in range(4):
            i = np.flatnonzero(ok & (zone == a) & (quad == q)); i = np.sort(g.choice(i, min(5, len(i)), replace=False)) if len(i) else i; o += [(n, int(k), a, q, *z[k], X[k, 1]) for k in i]
w = np.load(R0/'s2/sweep.npz')
for k in range(22):
    i = np.flatnonzero((PST == k) & np.isfinite(SM)); i = np.sort(g.choice(i, 5, replace=False)); o += [('sweep', int(j), int(np.digitize(abs(w['x'][j]-5.3564), [.8, 2.])), int(np.round((w['yaw'][j] % 360)/90) % 4), w['x'][j], w['y'][j], w['yaw'][j], SM[j]) for j in i]
d = pd.DataFrame(o, columns=['set', 'i', 'zone', 'quadrant', 'x', 'y', 'yaw_deg', 's_measured']); d['s_stored'] = [np.load(R0/f's2/{n}.npz')['s'][i] for n, i in zip(d.set, d.i)]; d.to_csv(sys.argv[1], index=False); print(len(d), d.groupby(['set', 'zone']).size().unstack().to_string())
