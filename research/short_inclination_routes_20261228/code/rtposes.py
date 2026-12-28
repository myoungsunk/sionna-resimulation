"""rtposes.py part nparts : RT first-path s for the poses in tr/poses.npz (dx, dy, yaw rad). Corridor scene, confirmed mounting, same solver options and first-path rule as rt_s_confirmed.py."""
import sys; part, nparts = map(int, sys.argv[1:3]); sys.argv = ['x']; sys.path.insert(0, '/mnt/project-files/psi0_cause_20261228/code'); from rt_s_confirmed import *
J = np.load('/home/user/w/tr/poses.npz'); P_ = np.concatenate([J[k] for k in J.files]); n = len(P_); ix = np.array_split(np.arange(n), nparts)[part]; q = P_[ix]; xyz = np.c_[5.3564+q[:, 0], q[:, 1], np.full(len(q), .232)]; yaw = np.rad2deg(q[:, 2])
u, inv = np.unique(np.round(xyz, 6), axis=0, return_inverse=True); inv = inv.ravel(); sc = scene(); sol = rt.PathSolver(); B = [bank(k) for k in ('LP_plus45', 'LP_minus45')]; s = np.full(len(q), np.nan); m = np.zeros(len(q), int); t = time.time()
for c in range(0, len(u), 500):
    tr = trace(sc, sol, u[c:c+500])
    for i in np.flatnonzero((inv >= c) & (inv < c+500)):
        r = tr[inv[i]-c]; m[i] = len(r[0])
        if m[i]: a, b = fp(chan(r, yaw[i], B)); s[i] = (a-b)/(a+b)
np.savez(f'/home/user/w/tr/rtpart_{part}.npz', ix=ix, s=s, npath=m); print(part, len(q), 'poses', len(u), 'positions', round(time.time()-t), 's', 'missing', np.isnan(s).sum(), flush=True)
