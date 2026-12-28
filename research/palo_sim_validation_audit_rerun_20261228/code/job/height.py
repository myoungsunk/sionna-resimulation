"""Filter height wrong by dh on the measured drives. main: calibration values stay; refit: b0, b1, V_r from the sweep with the same wrong height."""
from b1full import kap; from worlds import *; import kernb, calib
HT = calib.H; DHS = (-.10, -.05, 0., .05, .10)
def f(a):
    name, dh, mode = a; kernb.H = HT+dh; c0 = C22
    if mode == 'refit': calib.H = HT+dh; q = calibrate(range(22), Data()); calib.H = HT; c0 = {**C22, 'b0': q['b0'], 'b1': q['b1'], 'vr': q['vr']}
    U, X, T, P = pose(name); c = kap(name, U, X, c0); cf = kernx.cfg(c); st = kernb.starts(U, T); R = []
    for arm, s in (('DR+range', False), ('DR+range+s', True)): w = kernb.run(U, X, T, cf, st, us=s); R.append(dict(drive=name, dh=dh, mode=mode, arm=arm, head=np.median(w['head']), xy=np.median(w['xy']), b0=c['b0'], b1=c['b1']))
    kernb.H = HT; return R
if __name__ == '__main__':
    with Pool(4) as p: d = pd.DataFrame([x for r in p.imap_unordered(f, [(n, h, m) for n in DRV for h in DHS for m in ('main', 'refit')], chunksize=1) for x in r])
    d.to_csv('/home/user/w/v2/res/height.csv', index=False); O = ['Loop', 'Zigzag', 'B', 'b_seam055', 'c2a', 'c2s', 'c2orig', 'c2t']; pd.set_option('display.width', 250)
    for m in ('main', 'refit'):
        t = d[d['mode'] == m].pivot_table(index=['arm', 'dh'], columns='drive', values='head')[O]; t['mean'] = t.mean(axis=1); x = d[d['mode'] == m].pivot_table(index=['arm', 'dh'], columns='drive', values='xy')[O].mean(axis=1); t['xy'] = x; print(m, d[d['mode'] == m].groupby('dh')[['b0', 'b1']].first().round(3).to_dict('index')); print(t.round(2).to_string())
        for h in DHS: a, r, z = (t.loc[k, O] for k in (('DR+range+s', h), ('DR+range', h), ('DR+range+s', 0.))); e = r-a; print('  dh %+.2f: +s change %+.2f deg, SENSITIVE %s; gain over range %+.2f, %d/8, s HELPS %s' % (h, (a-z).mean(), abs((a-z).mean()) >= .5, e.mean(), (e > 0).sum(), e.mean() > 0 and (e > 0).sum() >= 6))
