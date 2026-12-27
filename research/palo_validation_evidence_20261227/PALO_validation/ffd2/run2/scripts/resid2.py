"""② 같은 위치 편파 잔차: A, B, D. -> out/resid_*.csv, out/fig_*.png"""
import os; os.environ['PALO_COND'] = 'D'
from gen import *
import gen
RUN = V/'ffd2/run2'; DUP = dict(dup_removed=3, dup1_removed=2, dup_kept=1); NB = 2000; TB = 30.
RT_ = {b: {k: np.load(gen._bk.CACHE[{'d180': 'new180'}.get(b, b)]/f'obs_{k}.npz') for k in ('loop', 'bz')} for b in ('old', 'new', 'd180')}
def frame(r, v):
    q = slots(r).copy(); m = meas(r); assert (m.txn.values == q.txn.values).all(); q['PA'], q['PB'] = m.P_A.values, m.P_B.values; q['s_meas'] = q.s
    for b in ('old', 'new', 'd180'):
        z = RT_[b]['loop' if r == 'Loop' else 'bz']; k = np.flatnonzero(z['run'] == {'Zigzag': 'C2'}.get(r, r)); t = z['t'][k]; j = np.abs(t[None]-q.t.values[:, None]).argmin(1); near = np.abs(t[j]-q.t.values) < 1e-3; j = k[j]; tap = z['tap'][j, 0, 0, v]; good = near & (tap > 0)
        q[f'pa_{b}'], q[f'pb_{b}'] = (np.where(good, db(z[c][j, 0, v]), np.nan) for c in ('PB', 'PA')); q[f'tap_{b}'] = np.where(near, tap, -1); q[f's_{b}'] = np.where(good, z['s'][j, 0, v], np.nan); q[f'undet_{b}'] = near & (tap == 0); q['near'] = near
        q[f'e_{b}'] = q.s_meas-q[f's_{b}']; q[f'd_{b}'] = (q.PA-q.PB)-(q[f'pa_{b}']-q[f'pb_{b}'])
    q['both'] = q.e_old.notna() & q.e_new.notna() & q.e_d180.notna(); q['el'] = q.t-inputs(r)['win'][0]; q['dx'] = q.x-ekf.AXd; q['side'] = np.where(q.y > ekf.AYd, '왼쪽', '오른쪽'); q['zone'] = np.array(['near', 'mid', 'far'])[q.z]; q['blk'] = np.floor(q.el/TB).astype(int); q['route'] = r; return q
def summ(g):
    g = g[g.both]; o = dict(n=len(g))
    if len(g):
        for b in ('old', 'new', 'd180'): e, d = g[f'e_{b}'], g[f'd_{b}'].dropna(); o |= {f'mean_{b}': e.mean(), f'rmse_{b}': np.sqrt((e**2).mean()), f'mae_{b}': e.abs().mean(), f'dPmean_{b}': d.mean(), f'dPrmse_{b}': np.sqrt((d**2).mean())}
        o |= dict(dDB=o['rmse_d180']-o['rmse_new'], dDA=o['rmse_d180']-o['rmse_old'], better_than_B=(g.e_d180.abs() < g.e_new.abs()).mean(), better_than_A=(g.e_d180.abs() < g.e_old.abs()).mean())
    return pd.Series(o)
def boot(g, ref):
    g = g[g.both]; b = g.groupby('blk').agg(n=('e_old', 'size'), a=(f'e_{ref}', lambda e: (e**2).sum()), c=('e_d180', lambda e: (e**2).sum())).values; i = np.random.default_rng(SEED).integers(0, len(b), (NB, len(b))); w = b[i].sum(1); return np.percentile(np.sqrt(w[:, 2]/w[:, 0])-np.sqrt(w[:, 1]/w[:, 0]), [2.5, 97.5])
if __name__ == '__main__':
    O, T, Z, X, K, TP = [], [], [], [], [], []
    for name, v in DUP.items():
        for r in ROUTES:
            q = frame(r, v); s = summ(q); ci = {f'dD{k}_{h}': v for k, ref in (('B', 'new'), ('A', 'old')) for h, v in zip(('lo', 'hi'), boot(q, ref))}; a = {}
            for b in ('old', 'new', 'd180'):
                e = np.where(q.both, q[f'e_{b}'], np.nan); c = acf(e); h = q[q.both].groupby('blk')[f'e_{b}'].agg(['size', 'mean']); h = h[h['size'] >= 10]['mean']; tau = efold(e, .3); a |= {f'acf03_{b}': c[1], f'acf10_{b}': c[33]+(10/.3-33)*(c[34]-c[33]), f'tau_{b}': tau, f'blk_sd_{b}': h.std(ddof=0), f'blk_maxabs_{b}': h.abs().max(), 'n_blk': len(h)}; K += [dict(dup=name, route=r, bank=b, blk=i, bias=x) for i, x in h.items()]
            c = np.where(q.s_meas.notna(), 1, np.nan); O.append(dict(dup=name, route=r, slots=len(q), meas_missing=q.s_meas.isna().mean(), undet_old=q.undet_old.mean(), undet_new=q.undet_new.mean(), undet_d180=q.undet_d180.mean(), rt_unmatched=(~q.near).sum(), **s, **ci, **a))
            if name != 'dup_removed': continue
            T.append(q); k = q[q.near]; u = (k.tap_d180-k.tap_new).value_counts(); TP += [dict(route=r, tap_shift=i, n=x, pct=100*x/len(k)) for i, x in u.items()]
            for (sd, zn), g in q.groupby(['side', 'zone']): Z.append(dict(route=r, side=sd, zone=zn, slots=len(g), meas_missing=g.s_meas.isna().mean(), undet_old=g.undet_old.mean(), undet_new=g.undet_new.mean(), tap_shift_mean=(g.tap_d180-g.tap_new)[g.near].mean(), **summ(g)))
            for (sd, i), g in q.groupby(['side', np.floor(q.dx/.25).astype(int)]): X.append(dict(route=r, side=sd, dx_lo=i*.25, slots=len(g), meas_missing=g.s_meas.isna().mean(), undet_old=g.undet_old.mean(), undet_new=g.undet_new.mean(), tap_shift_mean=(g.tap_d180-g.tap_new)[g.near].mean(), **summ(g)))
    for n, d in dict(routes=O, zones=Z, dx025=X, blocks30=K, tapshift=TP).items(): pd.DataFrame(d).to_csv(RUN/f'out/resid_{n}.csv', index=False, float_format='%.6g')
    T = pd.concat(T); T.to_csv(RUN/'out/resid_slots.csv.gz', index=False, float_format='%.8g'); pd.set_option('display.width', 250)
    print(pd.DataFrame(O).round(4).T.to_string()); print(pd.DataFrame(Z).round(3).to_string()); print(pd.DataFrame(TP).round(2).to_string())
