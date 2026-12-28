from b5 import *
LA = (0, .77, 1., 1.55, 2., 3., 4., 5., 6.05); LT = [('ang', v) for v in (0, 1, 2, 4, 8.4)]+[('const', v) for v in (1, 2, 4)]
def g_(a):
    name, arm = a; U, X, T, P = pose(name); c = kap(name, U, X); cf = {**kernx.cfg(c), 'jac': 'exact'}; dx, dy, p = P[0], P[1], np.unwrap(P[2]); r = np.maximum(np.hypot(dx, dy), .02); L = np.sqrt(r*r+H*H); ph = np.arctan2(dy, dx); be = kern.wrap(ph+np.pi-p); n = len(p); st = kernb.starts(U, T, NN); idx = np.repeat(np.arange(NN), 20); g = np.random.default_rng([20261228, 57, DRV.index(name), ('beta', 'phi', 'two0.16', 'two0.30').index(arm)]); R = []
    if arm in ('beta', 'phi'):
        al = be if arm == 'beta' else ph; w = SA*g.standard_normal((n, NN)); b = smooth(g, al, 1.); J = [(f'bias {v}', dict(kind=arm, Z=np.where(np.isfinite(X[:, 1])[:, None], al[:, None]+(w+np.deg2rad(v)*b)*(L/r)[:, None], np.nan), R=SA**2+np.deg2rad(v)**2)) for v in LA]
    else:
        D = float(arm[3:]); l = [np.sqrt((dx+s*D/2*np.cos(p))**2+(dy+s*D/2*np.sin(p))**2+H*H) for s in (1, -1)]; w = SR*np.sqrt(2)*g.standard_normal((n, NN)); b = smooth(g, be, 1.); q = np.where(g.random(NN) < .5, -1., 1.); q[::2] = -q[1::2]; J = [(f'{k} {v}', dict(kind='dr', D=D, Z=np.where(np.isfinite(X[:, 2])[:, None], (l[0]-l[1])[:, None]+w+v/100*(b if k == 'ang' else q), np.nan), R=2*SR**2+(v/100)**2)) for k, v in LT]
    for lab, e in J:
        for kp in KP: w = kernb.run(U, X, T, cf, st, ex=[{**e, 'Z': e['Z'][:, idx], 'R': e['R']*kp}], us=False); R.append(dict(drive=name, arm=arm, level=lab, kappa=kp, **agg(w), pi_back=np.nan, pi_stay=np.nan))
    return R
if __name__ == '__main__':
    with Pool(4) as p: R = [x for r in p.imap_unordered(g_, [(d, a) for d in DRV for a in ('beta', 'phi', 'two0.16', 'two0.30')], chunksize=1) for x in r]
    b = pd.read_csv('/home/user/w/v3/res/b5_step2.csv'); pd.concat([b[b.arm.isin(['DR', 'range', 's'])], pd.DataFrame(R)]).to_csv('/home/user/w/v3/res/b5_sweep.csv', index=False)
