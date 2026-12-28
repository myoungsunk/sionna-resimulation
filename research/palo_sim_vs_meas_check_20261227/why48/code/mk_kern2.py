"""kern.py (rerun branch) -> kern2.py: same filter, plus (1) initial yaw sigma as an argument, (2) heading variance returned at each RF epoch, (3) s innovation sums. Nothing else is changed; w0.py checks equality."""
import os; from pathlib import Path
s = (Path(os.environ['RERUN_CODE'])/'kern.py').read_text()
def rep(a, b):
    global s; assert s.count(a) == 1, (s.count(a), a); s = s.replace(a, b)
rep("vs, ks, pol, out, cnt):", "vs, ks, pol, out, cnt, sy0, Pyy, nis):")
rep("P[2, 2] = np.deg2rad(3.)**2", "P[2, 2] = sy0**2")
rep("f = _upd(St, P, Hr, xs[xi]", "nn = xs[xi]-(_ip(dc, T[0], T[1])+A_*c2+B_*s2); SS = ks*_ip(np.sqrt((St[0]-AX)**2+(St[1]-AY)**2), GRID, vs)\n                    for i_ in range(n):\n                        for j_ in range(n): SS += Hr[i_]*P[i_, j_]*Hr[j_]\n                    nis[q, 0] += nn*nn/SS; nis[q, 1] += 1\n                    f = _upd(St, P, Hr, xs[xi]")
rep("ep[xi, q] = St[:3]; xi += 1", "ep[xi, q] = St[:3]; Pyy[xi, q] = P[2, 2]; xi += 1")
i = s.index("    def run(s, X, pol"); s = s[:i]+'''    def yaw0(s, deg):
        """same seeds, initial yaw error scaled from 3 deg to deg"""
        g = s.st0.copy(); a = np.interp(s.U[0, 0], s.Tr[:, 0], s.Tr[:, 3]); g[:, 2] = a+(g[:, 2]-a)*deg/3; return g
    def run(s, X, pol, model=None, vs=VS6, ks=KS6, y0=3., full=False):
        x = X[(X[:, 0] >= s.w[0]) & (X[:, 0] <= s.w[1])]; u = s.U; t = x[:, 0].copy(); l = np.searchsorted(u[:, 0], t-.5); h = np.searchsorted(u[:, 0], t, 'right'); sp = (s.cum[h]-s.cum[l])/np.maximum(h-l, 1)
        S = len(SEEDS); out = np.zeros((len(u), S, 3)); cnt = np.zeros((S, 4), np.int64); T = np.zeros((7, 2)) if model is None else model.T; Pyy = np.zeros((len(t), S)); nis = np.zeros((S, 2))
        ep = _run(u[:, 0].copy(), u[:, 1].copy(), u[:, 2].copy(), s.st0 if y0 == 3 else s.yaw0(y0), t, x[:, 1].copy(), x[:, 2].copy(), sp, np.ascontiguousarray(T), np.asarray(vs, float), float(ks), POL.index(pol), out, cnt, np.deg2rad(y0), Pyy, nis)
        st = out[np.maximum(s.kk, 0)]; y = np.rad2deg(wrap(st[:, :, 2]-s.true[:, None, 2]))[s.valid]; L = np.sqrt((y**2).mean(0))
        if not full: return L
        n = len(ep); e = wrap(ep[:, :, 2]-np.interp(t[:n], s.Tr[:, 0], s.Tr[:, 3])[:, None]); return L, dict(y=y, g=s.g[s.valid]-s.w[0], nees=(e**2/Pyy[:n]).mean(0), nis=nis[:, 0]/np.maximum(nis[:, 1], 1), nisrej=cnt[:, 1]/np.maximum(cnt[:, 0], 1), Pend=np.rad2deg(np.sqrt(Pyy[n-1])))
'''
Path(__file__).with_name('kern2.py').write_text(s)
