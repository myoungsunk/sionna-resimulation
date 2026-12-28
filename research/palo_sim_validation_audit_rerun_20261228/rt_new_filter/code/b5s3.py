from b5 import *
Z0 = np.load('/home/user/w/tr/b5_sweep.npz')
def truth(z): a = np.deg2rad(z['yaw']); dx, dy = z['x']-5.3564, z['y']; L = np.sqrt(dx**2+dy**2+H*H); return np.stack([(-dx*np.cos(a)-dy*np.sin(a))/L, (dx*np.sin(a)-dy*np.cos(a))/L, dx/L, dy/L], 1)
CO = [np.polyfit(Z0['O'][:, k], truth(Z0)[:, k], 4) for k in range(4)]; MD = np.nanmean(Z0['O'][:, 7:], 0)
def obs3(name, X, P, cal, noise):
    z = np.load(f'/home/user/w/tr/b5_{name}.npz'); O = z['O']; dx, dy, p = P; assert len(O) == len(X); t = truth(z); g = np.random.default_rng([20261228, 53, DRV.index(name)]); n = len(X); u = [np.polyval(CO[k], O[:, k]) if cal else O[:, k] for k in range(4)]; bs, br = ~np.isfinite(X[:, 1]), ~np.isfinite(X[:, 2]); o = {}
    # RT error of the azimuth, applied to the filter-frame azimuth so that map/drive frame offsets cannot enter
    for nm, i, tru in (('beta', 0, kern.wrap(np.arctan2(dy, dx)+np.pi-p)), ('phi', 2, np.arctan2(dy, dx))):
        N = SA*noise*g.standard_normal((2, n, NN)); a = np.arctan2(u[i+1][:, None]+N[1], u[i][:, None]+N[0]); Z = tru[:, None]+kern.wrap(a-np.arctan2(t[:, i+1], t[:, i])[:, None]); Z[bs] = np.nan; o[nm] = [dict(kind=nm, Z=Z, R=SA**2)]
    for j, D in enumerate((.16, .30)):
        l = [np.sqrt((dx+s*D/2*np.cos(p))**2+(dy+s*D/2*np.sin(p))**2+H*H) for s in (1, -1)]; Z = (l[0]-l[1]+O[:, 7+j]-(MD[j] if cal else 0))[:, None]+noise*SR*np.sqrt(2)*g.standard_normal((n, NN)); Z[br] = np.nan; o[f'two{D:.2f}'] = [dict(kind='dr', D=D, Z=Z, R=2*SR**2)]
    return o
OLD = os.environ.get('SET') == 'old'; LV = [('bias', v) for v in (0, .77, 1., 1.55, 2., 3., 4., 5., 6.05)]; LT = [('ang', v) for v in (0, 1, 2, 4, 8.4)]+[('const', v) for v in (1, 2, 4)]
from kapset import Path_
def setting(name, U, X): c = kap(name, U, X); return kernx.cfg({**c, 'ks': Path_(U, X[:, 0], 100).kappa(FS), 'kr': Path_(U, X[np.isfinite(X[:, 2]), 0], 50).kappa(FR)}) if OLD else {**kernx.cfg(c), 'jac': 'exact'}
IDX = np.r_[np.repeat(np.arange(NN), 20), np.repeat(np.arange(2), 20)]
def go(name, U, X, T, arm, lv, e, R):
    cf = setting(name, U, X); st = kernb.starts(U, T, NN); s = np.concatenate([st, Tpi(st[:, :40])], 1)
    for kp in KP: w = kernb.run(U, X, T, cf, s, ex=[{**e, 'Z': e['Z'][:, IDX], 'R': e['R']*kp}], us=False); R.append(dict(drive=name, arm=arm, level=lv, kappa=kp, **agg(w), pi_back=np.mean(w['h2'][200:] < 10), pi_stay=np.mean(w['h2pi'][200:] < 10)))
def f3(a):
    name, (lv, cal, noise) = a; U, X, T, P = pose(name); R = []
    for arm, ex in obs3(name, X, (P[0], P[1], np.unwrap(P[2])), cal, noise).items(): go(name, U, X, T, arm, lv, ex[0], R)
    return R
def f4(a):
    """RT error + noise (same draws as raw+noise) + bias"""
    name, arm = a; U, X, T, P = pose(name); dx, dy, p = P[0], P[1], np.unwrap(P[2]); e0 = obs3(name, X, (dx, dy, p), 0, 1)[arm][0]; r = np.maximum(np.hypot(dx, dy), .02); L = np.sqrt(r*r+H*H); ph = np.arctan2(dy, dx); be = kern.wrap(ph+np.pi-p); g = np.random.default_rng([20261228, 59, DRV.index(name), ('beta', 'phi', 'two0.16', 'two0.30').index(arm)]); R = []; b = smooth(g, ph if arm == 'phi' else be, 1.); q = np.where(g.random(NN) < .5, -1., 1.); q[::2] = -q[1::2]
    for k, v in (LV if arm in ('beta', 'phi') else LT):
        if k == 'bias': e = {**e0, 'Z': e0['Z']+np.deg2rad(v)*b*(L/r)[:, None], 'R': SA**2+np.deg2rad(v)**2}
        else: e = {**e0, 'Z': e0['Z']+v/100*(b if k == 'ang' else q[None]), 'R': 2*SR**2+(v/100)**2}
        go(name, U, X, T, arm, f'{k} {v}', e, R)
    return R
if __name__ == '__main__':
    with Pool(4) as p: A = [x for r in p.imap_unordered(f3, [(d, l) for d in DRV for l in (('raw+noise', 0, 1), ('cal+noise', 1, 1), ('cal', 1, 0))], chunksize=1) for x in r]+[x for r in p.imap_unordered(f4, [(d, a) for d in DRV for a in ('phi', 'beta', 'two0.16', 'two0.30')], chunksize=1) for x in r]
    v = 'v2' if OLD else 'v3'; base = pd.read_csv(f'/home/user/w/{v}/res/b5_step2.csv'); base = base[base.arm.isin(['DR', 'range'])]; s0 = pd.read_csv(f'/home/user/w/{v}/res/b0.csv'); s0 = s0[(s0.arm == 'DR+range+s') & (s0.r_world == 'R0')]
    for w in ('S1', 'S2'): q = s0[s0.s_world == w].groupby('drive')[['head', 'xy']].median().reset_index().assign(arm='s', level=w, kappa=0, pi_back=np.nan, pi_stay=np.nan); pd.concat([base, q, pd.DataFrame(A)]).to_csv(f"/home/user/w/v3/res/b5rt_{'old' if OLD else 'new'}_{w}.csv", index=False)
