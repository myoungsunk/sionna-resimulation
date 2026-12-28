"""rtrun.py scene cond key...: cond none | diff | body<dx>. Saves pa, pb, first-path crossing tau (bins of .486 ns/4x) for the pose sets."""
from rtgen import *; import rtgen as R
def fpx(H):
    n = H.shape[-2]; W = np.abs(np.fft.ifft(H*np.hanning(n)[:, None], n=4*n, axis=-2))**2; A = np.sqrt(W.sum(-1)); th = .3*A.max(); i = int(np.argmax(A >= th)); f = i if i == 0 else i-1+(th-A[i-1])/(A[i]-A[i-1]); return W[i, 0], W[i, 1], f
def go(sc, xyz, yaw, **kw):
    B = [bank(n) for n in ('LP_plus45', 'LP_minus45')]; RC.CF.update(kw); sol = rt.PathSolver(); u, inv = np.unique(np.round(xyz, 6), axis=0, return_inverse=True); inv = inv.ravel(); o = np.full((len(yaw), 6), np.nan)
    for c in range(0, len(u), 500):
        t = trace(sc, sol, u[c:c+500])
        for i in np.flatnonzero((inv >= c) & (inv < c+500)):
            r = t[inv[i]-c]; o[i, 5] = len(r[0])
            if len(r[0]): h = chan(r, yaw[i], B); k = [int(np.argmin(r[0]))]; h0 = chan((r[0][k], [x[k] for x in r[1]], r[2][k]), yaw[i], B); o[i, :3] = fpx(h); o[i, 3] = fpx(h0)[2]; o[i, 4] = r[0].min()
    return o
if __name__ == '__main__':
    kind, cond, *keys = sys.argv[1:]; J = np.load('/home/user/w/tr/poses.npz'); keys = [k for q in keys for k in J.files if k.startswith(q)]; a = np.array([5.3564, 0., .232] if kind == 'corridor' else [5., 2.2, .45]); sc = build(kind, person(a[0]+float(cond[4:]), a[1]) if cond.startswith('body') else ()); kw = {} if cond == 'none' else dict(diffraction=True); t = time.time()
    P_ = np.concatenate([J[k] for k in keys]); o = go(sc, np.c_[P_[:, :2], np.zeros(len(P_))]+a, np.rad2deg(P_[:, 2]), **kw); i = 0
    for k in keys: np.save(f'/home/user/w/tr/rt_{cond}_{k}.npy', o[i:i+len(J[k])]); i += len(J[k])
    print(kind, cond, len(P_), 'poses', round(time.time()-t), 's', flush=True)
