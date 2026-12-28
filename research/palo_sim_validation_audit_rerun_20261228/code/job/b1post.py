from b1full import *
d = pd.read_csv('/home/user/w/v2/res/b1full_W.csv'); D0 = d; d = d[d.rank3 >= 2]; q = d[(d.use == 'rs') & (d.dur == 10) & (d.drive != 'sweep') & (d.kind != 'stop')]
for md, g in q.groupby('model'): print(md, 'general windows n', len(g), 'share ratio>=1e-6', (g.ratio >= 1e-6).mean().round(4), 'low ones: kinds', g[g.ratio < 1e-6].kind.value_counts().to_dict(), 'dist', g[g.ratio < 1e-6].dist.max())
for md, g in d[(d.kind == 'stop') & (d.use == 'rs')].groupby('model'): print(md, 'stops', len(g), 'angle to phi median', g.a_phi.median().round(2), 'share<=10', (g.a_phi <= 10).mean().round(2), 'ratio max', g.ratio.max())
g = d[(d.kind == 'stand') & (d.use == 'rs') & (d.model == 'real')]; print('stand share<=10', (g.a_phi <= 10).mean(), 'max', g.a_phi.max())
# post hoc: information along xi, and heading information, by window type
R = []
for n in DRV:
    U, X, T, (dx, dy, p) = pose(n); p = np.unwrap(p); t = X[:, 0]; ms, mr = np.isfinite(X[:, 1]), np.isfinite(X[:, 2]); dd = D0[(D0.drive == n) & (D0.dur == 10) & (D0.use == 'rs') & (D0.kind != 'stop')]
    for md, c in (('real', kap(n, U, X)), ('ideal', kap(n, U, X, ID))):
        kinds = dd[dd.model == md]; i = 0
        for a in np.arange(t[0], t[-1]-10, 10):
            k = (t >= a) & (t < a+10)
            if mr[k].sum() < 5: continue
            z = kinds.iloc[i]; i += 1; hs, m = rows(dx[k], dy[k], p[k], ms[k], mr[k], c, 's')[0]; e = np.stack([-dy[k], dx[k], 1+0*dx[k]], 1); v = ((hs*e).sum(1)[m]**2).sum(); R.append(dict(Loop=n == 'Loop', model=md, kind=z.kind, rot=z.rot, xi=v, head=(hs[m, 2]**2).sum(), smin=z.smin))
r = pd.DataFrame(R); print(r.groupby(['model', 'Loop', 'kind'])[['xi', 'head', 'smin']].median().assign(n=r.groupby(['model', 'Loop', 'kind']).size()).to_string(float_format=lambda v: '%.3g' % v))
# exact synthetic straight, heading exactly on the axis
t = np.arange(0, 10, .3); b = np.ones(len(t), bool); h = np.arange(len(t)) % 2 == 0
for L0 in (.3, 2.):
    for y in (.3,):
        x = -2+L0*t/10
        for md, c0 in (('ideal', ID), ('real', C22)):
            c = {**c0, 'kr': 25., 'ks': 38.}
            for off in (0, 5, 20, 45):
                psi0 = .5*np.arctan2(*[np.interp(x, KNOT, c['prof'][i]) for i in (2, 1)]); pp = psi0.mean()*np.ones(len(t)) if md == 'ideal' else np.full(len(t), psi0.mean()); o = one(t, x, x*0+y, pp+np.deg2rad(off), b, h, c, 'rs'); print(md, 'straight', L0, 'm, heading off axis', off, 'ratio %.2g smin %.2g smid %.2g angle xi %.1f phi %.1f' % (o['ratio'], o['smin'], o['smid'], o['a_xi'], o['a_phi']))
