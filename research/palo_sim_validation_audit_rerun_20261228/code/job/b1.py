from worlds import *
U0 = np.array([.1, .1, np.deg2rad(1), np.deg2rad(.01), .1]); H2_ = H*H; k1 = C22['b1']
D0 = Q.rtdata(0, 0.); CRT = calibrate(range(22), D0)
def gram(tx, x, y, p, ms, mr, prof, c, use):
    """one row per radio epoch: normalised rows H Phi / sqrt(V); Phi from the start of the window handled by the caller through cumulative sums"""
    dx, dy = x, y; r2 = dx*dx+dy*dy; L2 = r2+H2_; L = np.sqrt(L2); J = 1/L+2*k1*H2_/(L2*L2); hr = np.stack([dx*J, dy*J, 0*x, 0*x, 0*x+1], 1)/np.sqrt(np.interp(np.sqrt(r2), kern.VK, C22['vr']))[:, None]
    q = np.stack([np.interp(dx, KNOT, v) for v in prof]); C, S = np.cos(2*p), np.sin(2*p); hs = np.stack([(q[3]+q[4]*C+q[5]*S)*((dx > KNOT[0]) & (dx < KNOT[-1])), 0*x, 2*(-q[1]*S+q[2]*C), 0*x, 0*x], 1)/np.sqrt(np.interp(np.sqrt(r2), kern.VK, c['vs']))[:, None]
    o = []
    if 'r' in use: o.append((hr, mr))
    if 's' in use: o.append((hs, ms))
    return o
def sv(tx, x, y, p, ms, mr, prof, c, use):
    if not use: return np.zeros(5)
    t = tx-tx[0]; P = np.zeros((len(x), 5, 5)); P[:, range(5), range(5)] = 1; P[:, 0, 2] = -(y-y[0]); P[:, 1, 2] = x-x[0]; P[:, 2, 3] = -t
    d = np.diff(t); P[1:, 0, 3] = np.cumsum((.5*(t[1:]+t[:-1]))*np.diff(y)); P[1:, 1, 3] = -np.cumsum((.5*(t[1:]+t[:-1]))*np.diff(x))
    A = np.concatenate([np.einsum('ni,nij->nj', h[m], P[m])*U0 for h, m in gram(tx, x, y, p, ms, mr, prof, c, use)]); return np.linalg.svd(A, compute_uv=False) if len(A) >= 5 else np.r_[np.linalg.svd(A, compute_uv=False), np.zeros(5-min(len(A), 5))]
def tracks():
    o = {}
    for n in DRV: U, X, T, P = pose(n); o[n] = (X[:, 0], P[0], P[1], np.unwrap(P[2]), np.isfinite(X[:, 1]), np.isfinite(X[:, 2]))
    t = np.arange(0, 275, .3); a = np.arange(len(t)) % 2 == 0; b = np.ones(len(t), bool); o['line beside (y 0.3 m)'] = (t, -3+.02*t, 0*t+.3, 0*t, b, a); o['line under anchor'] = (t, -3+.02*t, 0*t, 0*t, b, a); t = np.arange(0, 120, .3); b = np.ones(len(t), bool); o['turn in place'] = (t, 0*t-1.5, 0*t+.3, 2*np.pi*t/60, b, np.arange(len(t)) % 2 == 0); return o
if __name__ == '__main__':
    R = []
    for n, (t, x, y, p, ms, mr) in tracks().items():
        for md, c in (('measured', C22), ('RT', CRT)):
            for arm, use in (('DR', ''), ('DR+range', 'r'), ('DR+range+s', 'rs')):
                if md == 'RT' and use != 'rs': continue
                for w in (10, 30, 90, 0):
                    ed = np.arange(t[0], t[-1]-w, w) if w else [t[0]]; Z = []
                    for a in ed: k = (t >= a) & (t < a+w) if w else slice(None); Z.append(sv(t[k], x[k], y[k], p[k], ms[k], mr[k], c['prof'], c, use)) if (not w or k.sum() > 5) else 0
                    Z = np.array(Z); rk = (Z > 1e-6*np.maximum(Z[:, :1], 1e-300)).sum(1)*(Z[:, 0] > 0); R.append(dict(track=n, model=md, arm=arm, window=w or 'all', n=len(Z), rank_med=np.median(rk), rank_max=rk.max(), smin_med=np.median(Z[:, -1]), s4_med=np.median(Z[:, 3]), smin_p10=np.quantile(Z[:, -1], .1), smin_p90=np.quantile(Z[:, -1], .9), smax_med=np.median(Z[:, 0]), share_smin_ge1=np.mean(Z[:, -1] >= 1)))
    d = pd.DataFrame(R); d.to_csv('/home/user/w/v2/res/b1_rank.csv', index=False); pd.set_option('display.width', 250, 'display.max_rows', 400); print(d[d.window == 'all'].round(4).to_string()); print(d[(d.window != 'all')].round(4).to_string())
