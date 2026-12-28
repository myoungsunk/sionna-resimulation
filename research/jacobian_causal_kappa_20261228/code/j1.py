"""Step 1. Spatial derivative of the station model: the one the filter used (np.gradient at the stations, then interpolated) against the slope of the
model that the filter evaluates (straight line between two stations), at the reference pose of every s packet of the eight drives."""
import sys; sys.path.insert(0, '/home/user/w/job')
from worlds import *
T0 = C22['prof']; O = ['Loop', 'Zigzag', 'B', 'b_seam055', 'c2a', 'c2s', 'c2orig', 'c2t']; SL = np.diff(T0[:3], axis=1)/np.diff(KNOT)
def coef(dx, q=T0[:3]): return np.stack([np.interp(dx, KNOT, c) for c in q])
def h(dx, p): c = coef(dx); return c[0]+c[1]*np.cos(2*p)+c[2]*np.sin(2*p)
def dtable(dx, p): c = coef(dx, T0[3:]); return c[0]+c[1]*np.cos(2*p)+c[2]*np.sin(2*p)
def dexact(dx, p): i, _ = kern.seg(dx, KNOT); c = SL[:, i]; return c[0]+c[1]*np.cos(2*p)+c[2]*np.sin(2*p)
def dpsi(dx, p): c = coef(dx); return 2*(-c[1]*np.sin(2*p)+c[2]*np.cos(2*p))
def poses():
    o = []
    for n in O: U, X, T, (dx, dy, p) = pose(n); k = np.isfinite(X[:, 1]); o.append(pd.DataFrame(dict(drive=n, dx=dx[k], dy=dy[k], p=p[k])))
    return pd.concat(o, ignore_index=True)
if __name__ == '__main__':
    d = poses(); n0 = len(d); lo, hi = KNOT[0], KNOT[-1]; d['inside'] = (d.dx > lo) & (d.dx < hi); print('s packets', n0, 'inside the station range', d.inside.sum(), '(outside: derivative 0 in both)'); q = d[d.inside].copy(); x, p = q.dx.to_numpy(), q.p.to_numpy()
    q['tab'], q['ex'], q['hp'] = dtable(x, p), dexact(x, p), dpsi(x, p)
    # finite differences of the evaluated model; packets closer than eps to a station are left out for the x check
    eps = 1e-5; gap = np.abs(x[:, None]-KNOT).min(1); f = gap > 2*eps; fd = (h(x+eps, p)-h(x-eps, p))/(2*eps); fp = (h(x, p+eps)-h(x, p-eps))/(2*eps)
    print('finite difference check, |exact slope - FD| max %.1e per m (%d packets), |heading derivative - FD| max %.1e per rad, |table - FD| rms %.3f per m' % (np.abs(q.ex-fd)[f].max(), f.sum(), np.abs(q.hp-fp).max(), np.sqrt(np.mean((q.tab-fd)[f]**2))))
    q['opp'] = np.sign(q.tab) != np.sign(q.ex); q['err'] = q.tab-q.ex; sR = np.sqrt(np.interp(np.hypot(q.dx, q.dy), kern.VK, C22['vs'])*38); q['ixx_t'], q['ixx_e'], q['ipp'] = (q.tab/sR)**2, (q.ex/sR)**2, (q.hp/sR)**2
    g = lambda z: pd.Series(dict(n=len(z), opposite_pct=100*z.opp.mean(), rms_table=np.sqrt(np.mean(z.tab**2)), rms_exact=np.sqrt(np.mean(z.ex**2)), rms_diff=np.sqrt(np.mean(z.err**2)), rms_exact_where_opp=np.sqrt(np.mean(z.ex[z.opp]**2)), rms_table_where_opp=np.sqrt(np.mean(z.tab[z.opp]**2)), rms_hpsi=np.sqrt(np.mean(z.hp**2)),
        s_per_10cm=.1*np.sqrt(np.mean(z.ex**2)), diff_per_10cm=.1*np.sqrt(np.mean(z.err**2)), s_per_3deg=np.deg2rad(3)*np.sqrt(np.mean(z.hp**2)), corr=np.corrcoef(z.tab, z.ex)[0, 1]))
    t = pd.concat([q.groupby('drive')[list(q)].apply(g).loc[O], g(q).to_frame('all').T]); t.to_csv('../results/j1_derivative.csv'); pd.set_option('display.width', 250, 'display.max_columns', 30); print(t.round(3).to_string())
    print('share of the squared exact slope that sits at the opposite-sign packets %.3f' % ((q.ex**2)[q.opp].sum()/(q.ex**2).sum())); print('station spacing', np.diff(KNOT).round(2)); print('stations nodes c0 a b'); print(np.round(np.c_[KNOT, T0[:3].T, T0[3:].T], 3)); print('segment slopes'); print(SL.T.round(2))
    print('rms V_s sd', np.sqrt(C22['vs']))
