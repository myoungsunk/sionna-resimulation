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
def f3(a):
    name, (lv, cal, noise) = a; U, X, T, P = pose(name); c = kap(name, U, X); cf = kernx.cfg(c); O = obs3(name, X, (P[0], P[1], np.unwrap(P[2])), cal, noise); st = kernb.starts(U, T, NN); s = np.concatenate([st, Tpi(st[:, :40])], 1); idx = np.r_[np.repeat(np.arange(NN), 20), np.repeat(np.arange(2), 20)]; R = []
    for arm, ex in O.items():
        for kp in KP: w = kernb.run(U, X, T, cf, s, ex=[{**e, 'Z': e['Z'][:, idx], 'R': e['R']*kp} for e in ex], us=False); R.append(dict(drive=name, arm=arm, level=lv, kappa=kp, **agg(w), pi_back=np.mean(w['h2'][200:] < 10), pi_stay=np.mean(w['h2pi'][200:] < 10)))
    return R
def f4(a):
    """post hoc: how large may the array bias be"""
    name, arm, b = a; U, X, T, P = pose(name); c = kap(name, U, X); cf = kernx.cfg(c); dx, dy, p = P[0], P[1], np.unwrap(P[2]); g = np.random.default_rng([20261228, 51, DRV.index(name), 9]); r = np.maximum(np.hypot(dx, dy), .02); L = np.sqrt(r*r+H*H); al = np.arctan2(dy, dx); al = al if arm == 'phi' else kern.wrap(al+np.pi-p); bb = np.deg2rad(b)*np.sqrt(np.pi/2); Z = al[:, None]+(SA*g.standard_normal((len(p), NN))+(smooth(g, al, bb) if b else 0))*(L/r)[:, None]; Z[~np.isfinite(X[:, 1])] = np.nan; st = kernb.starts(U, T, NN); s = np.concatenate([st, Tpi(st[:, :40])], 1); idx = np.r_[np.repeat(np.arange(NN), 20), np.repeat(np.arange(2), 20)]; R = []
    for kp in KP: w = kernb.run(U, X, T, cf, s, ex=[dict(kind=arm, Z=Z[:, idx], R=(SA**2+bb**2)*kp)], us=False); R.append(dict(drive=name, arm=arm, level=f'bias{b}', kappa=kp, **agg(w), pi_back=np.mean(w['h2'][200:] < 10), pi_stay=np.mean(w['h2pi'][200:] < 10)))
    return R
if __name__ == '__main__':
    for k in range(4): e = np.polyval(CO[k], Z0['O'][:, k])-truth(Z0)[:, k]; print('sweep', k, 'error before %.2f after cal %.2f deg' % (np.rad2deg(np.std(Z0['O'][:, k]-truth(Z0)[:, k])), np.rad2deg(np.std(e))))
    print('two-tag offset removed cm', 100*MD); base = pd.read_csv('/home/user/w/v2/res/b5_step2.csv'); base = base[base.arm.isin(['DR', 'range'])]
    with Pool(4) as p: A = [x for r in p.imap_unordered(f3, [(d, l) for d in DRV for l in (('cal+noise', 1, 1), ('raw+noise', 0, 1), ('cal', 1, 0))], chunksize=1) for x in r]; B = [x for r in p.imap_unordered(f4, [(d, a, b) for d in DRV for a in ('phi', 'beta') for b in (1, 2, 3, 4, 5.21)], chunksize=1) for x in r]
    s0 = pd.read_csv('/home/user/w/v2/res/b0.csv'); s0 = s0[(s0.arm == 'DR+range+s') & (s0.r_world == 'R0')]
    for w in ('S1', 'S2'): q = s0[s0.s_world == w].groupby('drive')[['head', 'xy']].median().reset_index().assign(arm='s', level=w, kappa=0, pi_back=np.nan, pi_stay=np.nan); pd.concat([base, q, pd.DataFrame(A)]).to_csv(f'/home/user/w/v2/res/b5_step3_{w}.csv', index=False)
    pd.concat([base, pd.read_csv('/home/user/w/v2/res/b5_step2.csv').query("arm=='s'"), pd.DataFrame(B)]).to_csv('/home/user/w/v2/res/b5_bias.csv', index=False)
