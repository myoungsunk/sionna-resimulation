from worlds import *; import kernb
A0 = C22['prof']; PH0 = .5*np.arctan2(A0[2].sum(), A0[1].sum()); AMP = np.hypot(A0[1], A0[2]).mean()
ID = {**C22, 'b1': 0., 'b0': 0., 'prof': np.stack([np.full(22, v) for v in (A0[0].mean(), AMP*np.cos(2*PH0), AMP*np.sin(2*PH0), 0, 0, 0)])}
KSW, KRW = 39.973356563861856, 32.41927123415165   # station sweep alone, straight at .03 m/s (jacobian_causal_kappa_20261228)
def kap(name, U, X, c=C22): return {**c, 'ks': KSW, 'kr': KRW}
def rows(dx, dy, p, ms, mr, c, use):
    r2 = dx*dx+dy*dy; L2 = r2+H*H; L = np.sqrt(L2); J = 1/L+2*c['b1']*H*H/(L2*L2); hr = np.stack([dx*J, dy*J, 0*dx], 1)/np.sqrt(np.interp(np.sqrt(r2), kern.VK, C22['vr'])*c['kr'])[:, None]
    i, w = kern.seg(np.clip(dx, KNOT[0], KNOT[-1]), KNOT); q = c['prof'][:, i]*(1-w)+c['prof'][:, i+1]*w; C, S = np.cos(2*p), np.sin(2*p); inr = (dx > KNOT[0]) & (dx < KNOT[-1])
    hs = np.stack([(q[3]+q[4]*C+q[5]*S)*inr, 0*dx, 2*(-q[1]*S+q[2]*C)], 1)/np.sqrt(np.interp(np.sqrt(r2), kern.VK, C22['vs'])*c['ks'])[:, None]; o = []
    if 'r' in use: o.append((hr, mr))
    if 's' in use: o.append((hs, ms))
    return o
def W(t, x, y, p, ms, mr, c, use, full=False):
    n = 5 if full else 3; P = np.zeros((len(x), 3, 5)); P[:, range(3), range(3)] = 1; P[:, 0, 2] = -(y-y[0]); P[:, 1, 2] = x-x[0]; s = t-t[0]; P[:, 2, 3] = -s; d = .5*(s[1:]+s[:-1]); P[1:, 0, 3] = np.cumsum(d*np.diff(y)); P[1:, 1, 3] = -np.cumsum(d*np.diff(x)); A = []
    for k, (h, m) in enumerate(rows(x, y, p, ms, mr, c, use)):
        G = np.einsum('ni,nij->nj', h, P)
        if k == 0 and use[0] == 'r': G[:, 4] = 1/np.sqrt(np.interp(np.hypot(x, y), kern.VK, C22['vr'])*c['kr'])
        A.append(G[m][:, :n])
    A = np.concatenate(A); A = np.vstack([A, np.zeros((n, n))]); u, s, v = np.linalg.svd(A, full_matrices=False); s = s**2; r = int((s > 1e-10*s[0]).sum()); return s, v[r:] if r < n else v[-1:]
def ang(N, e):
    """angle between e and the null subspace (orthonormal rows N); with one null direction the angle to that singular vector"""
    N = np.atleast_2d(N); q = np.linalg.norm(e); return np.rad2deg(np.arccos(min(1, np.linalg.norm(N@e)/np.linalg.norm(N[0])/q))) if q > 0 else np.nan
def one(t, x, y, p, ms, mr, c, use):
    s, v = W(t, x, y, p, ms, mr, c, use); s5, _ = W(t, x, y, p, ms, mr, c, use, True); xi = np.array([-y[0], x[0], 1]); ph = np.array([-y[0], x[0], 0]); return dict(smin=s[-1], smid=s[1], smax=s[0], ratio=s[-1]/max(s[0], 1e-300), a_xi=ang(v, xi), a_phi=ang(v, ph), hcomp=np.linalg.norm(v[:, 2]), n_null=len(v), rank3=int((s > 1e-10*s[0]).sum()), rank5=int((s5 > 1e-10*s5[0]).sum()))
if __name__ == '__main__':
    print('psi_a %.1f deg, amplitude %.2f' % (np.rad2deg(PH0), AMP)); R = []
    for n in DRV:
        U, X, T, (dx, dy, p) = pose(n); p = np.unwrap(p); t = X[:, 0]; ms, mr = np.isfinite(X[:, 1]), np.isfinite(X[:, 2]); g = np.arange(U[0, 0], U[-1, 0], .1); pu = np.interp(g, t, p); rate = np.interp(t, g, np.convolve(np.gradient(pu, .1), np.ones(10)/10, 'same')); cs = np.r_[0, np.cumsum(np.hypot(np.diff(dx), np.diff(dy)))]; csp = np.interp(t, U[:, 0], np.cumsum(np.abs(U[:, 1])))
        for md, c in (('real', kap(n, U, X)), ('ideal', kap(n, U, X, ID))):
            for use in ('r', 'rs'):
                R.append(dict(drive=n, model=md, use=use, kind='whole', dur=t[-1]-t[0], **one(t, dx, dy, p, ms, mr, c, use)))
                for a in np.arange(t[0], t[-1]-10, 10):
                    k = (t >= a) & (t < a+10)
                    if mr[k].sum() < 5: continue
                    psi0 = .5*np.arctan2(*[np.interp(dx[k], KNOT, c['prof'][i]) for i in (2, 1)]); s2 = np.median(np.abs(np.sin(2*(p[k]-psi0)))); rot = np.rad2deg(np.ptp(p[k])); dist = np.ptp(csp[k]); st = np.mean(np.abs(rate[k]) < np.deg2rad(.5)) >= .9
                    kind = 'straight_axis' if st and dist >= .1 and s2 <= .17 else 'straight_off' if st and dist >= .1 else 'turn' if rot >= 20 else 'other'
                    R.append(dict(drive=n, model=md, use=use, kind=kind, sin2=s2, rot=rot, dist=dist, r0=np.hypot(dx[k][0], dy[k][0]), dxr=np.ptp(dx[k]), dur=10, **one(t[k], dx[k], dy[k], p[k], ms[k], mr[k], c, use)))
                # real stops
                v = np.interp(t, g, np.convolve(np.abs(np.gradient(np.interp(g, U[:, 0], np.cumsum(np.abs(U[:, 1]))), .1)), np.ones(5)/5, 'same')); q = (v < .002) & (np.abs(rate) < np.deg2rad(.3)); e = np.diff(np.r_[0, q.astype(int), 0]); 
                for a, b in zip(np.flatnonzero(e == 1), np.flatnonzero(e == -1)):
                    if b-a < 6 or t[b-1]-t[a] < 3 or mr[a:b].sum() < 3: continue
                    f = lambda z: np.full(b-a, np.median(z[a:b])); R.append(dict(drive=n, model=md, use=use, kind='stop', dur=t[b-1]-t[a], **one(t[a:b], f(dx), f(dy), f(p), ms[a:b], mr[a:b], c, use)))
    for md, c0 in (('real', C22), ('ideal', ID)):
        c = {**c0, 'kr': 25., 'ks': 38.}; m = np.ones(33, bool); h = np.arange(33) % 2 == 0; tt = np.arange(33)*.3
        for x_, y_, q_ in zip(PX, PY, PSI):
            for use in ('r', 'rs'): 
                f = lambda z: np.full(33, z); R.append(dict(drive='sweep', model=md, use=use, kind='stand', r0=np.hypot(x_, y_), sin2=abs(np.sin(2*(q_-.5*np.arctan2(*[np.interp(x_, KNOT, c['prof'][i]) for i in (2, 1)])))), y0=abs(y_), dur=10, **one(tt, f(x_), f(y_), f(q_), m, h, c, use)))
    d = pd.DataFrame(R); d.to_csv('/home/user/w/v3/res/b1full_W.csv', index=False); LOW = d[d.rank3 <= 1]; print('windows with rank <= 1 (left out below):'); print(LOW.groupby(['use', 'model', 'kind']).agg(n=('smin', 'size'), a_xi=('a_xi', 'median'), a_phi=('a_phi', 'median')).round(3).to_string()); d = d[d.rank3 >= 2]; pd.set_option('display.width', 250)
    q = lambda p: lambda z: z.quantile(p); G = d.assign(Loop=d.drive.eq('Loop').map({True: 'Loop', False: 'others'}).where(d.kind != 'stand', 'sweep')).groupby(['use', 'model', 'kind', 'Loop'])
    o = G.agg(n=('smin', 'size'), smin=('smin', 'median'), smin10=('smin', q(.1)), rat_min=('ratio', 'min'), rat_med=('ratio', 'median'), rat_max=('ratio', 'max'), smid=('smid', 'median'), axi=('a_xi', 'median'), axi90=('a_xi', q(.9)), aph=('a_phi', 'median'), aph90=('a_phi', q(.9)), hc=('hcomp', 'median'), r3=('rank3', 'median'), r3x=('rank3', 'max'), r5=('rank5', 'median')); print(o.to_string(float_format=lambda v: '%.3g' % v))
