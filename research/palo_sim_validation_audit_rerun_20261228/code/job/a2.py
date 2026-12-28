from worlds import *
OFFS = (0, 3, 5, 10, 15, 20, 30, 45, 60, 75, 90)
def f(a):
    name, st, sg, off = a; U, X, T = load(name, st); ks, kr = Path_(U, X[:, 0], 100).kappa(FS), Path_(U, X[np.isfinite(X[:, 2]), 0], 50).kappa(FR); c = {**C22, 'ks': ks, 'kr': kr}; kernx._IN[name] = (U, X, T); o = []
    x0, p0 = np.interp(U[0, 0], T[:, 0], T[:, 1])-kern.AX, np.interp(U[0, 0], T[:, 0], T[:, 3]); q0 = .5*np.arctan2(np.interp(x0, KNOT, c['prof'][2]), np.interp(x0, KNOT, c['prof'][1])); D = (np.rad2deg(p0-q0)+90) % 180-90
    for P0 in dict.fromkeys((3., max(3., off))):
        r = kernx.run(name, [kern.cfg(c, 1, 0), kern.cfg(c)], init=lambda x, y, p: (x, y, p+np.deg2rad(sg*off)), P0h=P0)
        for i, arm in enumerate(('DR+range', 'DR+range+s')): o.append(dict(drive=name, start=st, offset=sg*off, P0=P0, matched=P0 == max(3., off), arm=arm, conv=int((r['h2'][i] < 10).sum()), alias=int((r['h2pi'][i] < 10).sum()), h2=np.median(r['h2'][i]), head=np.median(r['head'][i]), xy=np.median(r['xy'][i]), rej_s=r['rej'][1, i], dx0=x0, psi_start=np.rad2deg(p0), psi0=np.rad2deg(q0), D=D, ks=ks, kr=kr))
    return o
def limit(t):   # t: offsets >= 0 ascending, share converged
    a, s = t; 
    for i in range(1, len(a)):
        if s[i] < .5 <= s[i-1]: return a[i-1]+(s[i-1]-.5)/(s[i-1]-s[i])*(a[i]-a[i-1])
    return np.nan if s[0] < .5 else 90.
if __name__ == '__main__':
    J = [(d, s, g, o) for d in ('Loop', 'Zigzag') for s in ('data', 'box') for o in OFFS for g in ((1,) if o == 0 else (1, -1))]
    with Pool(4) as p: d = pd.DataFrame([x for q in p.imap_unordered(f, J, chunksize=1) for x in q])
    d.to_csv('/home/user/w/v2/res/a2.csv', index=False); pd.set_option('display.width', 250)
    for (n, s), g in d.groupby(['drive', 'start']):
        D = g.D.iloc[0]; print(f'\n{n} {s}: start dx {g.dx0.iloc[0]:.2f} psi {g.psi_start.iloc[0]:.1f} psi0 {g.psi0.iloc[0]:.1f} D {D:.1f}; predicted limit + {90-D if D > 0 else -D:.1f}, - {D if D > 0 else 90+D:.1f}')
        for lab, q in (('P0=3', g.P0 == 3), ('P0=max(3,offset)', g.matched)):
            t = g[q].pivot_table(index='offset', columns='arm', values=['conv', 'h2'], aggfunc='first').sort_index(); print(lab); print(t.round(1).T.to_string())
            for sg in (1, -1): z = g[q & (g.arm == 'DR+range+s') & (g.offset*sg >= 0)].assign(a=lambda v: v.offset.abs()).sort_values('a'); print('  limit', '+' if sg > 0 else '-', round(limit((z.a.to_numpy(), z.conv.to_numpy()/20)), 1))
