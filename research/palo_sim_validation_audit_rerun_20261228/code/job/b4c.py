"""POST HOC control for B4: the eight corridor paths driven in the Office along the calibrated line (|dy| <= .6 m), and the same paths in the corridor (B2 RT). Same noise."""
from b4 import *; import b4
def f(n):
    r, X = drive(n); tX = X[:, 0]; P = at(r, tX); m = len(tX); i = 50+DRV.index(n); br = ~np.isfinite(X[:, 2]); z = np.digitize(np.abs(P[0]), EDGES); U = np.c_[r['t'], r['ds'], r['w']]; R = []; g = rng_(i, 1); Fr = fieldfun(P, ER, GR); sg = g.bit_generator.state; Z2c = rangeobs(P, NS, g, Fr); g.bit_generator.state = sg; Z2o = b4.robs(P, NS, g, Fr); Z2c[br] = np.nan; Z2o[br] = np.nan; e1 = g.normal(0, C22['sig'], (m, NS)); g2 = rng_(i, 2); IM = imu(r, S, g2, 'G1'); st = start(r, S, g2)
    for sc, base, cal in (('office', np.load(f'/home/user/w/tr/rt_none_of_{n}.npy'), b4.OWN), ('corridor', np.load(f'/home/user/w/tr/rt_none_b2_{n}.npy'), b4.CAL1)):
        o = arms(r, IM, tX, (sof(base)[:, None]+e1)[:, SET], (Z2o if sc == 'office' else Z2c)[:, SET], cfgs(cal, U, tX, tX[~br]), SET, st, ('DR+range', 'DR+range+s'), G=(0., 0., b4.HO) if sc == 'office' else None); R += [dict(drive=n, scene=sc, arm=a, head=np.median(np.median(v['head'].reshape(NS, SD), 1)), xy=np.median(np.median(v['xy'].reshape(NS, SD), 1)), head_pool=np.median(v['head'])) for a, v in o.items()]
    return R
if __name__ == '__main__':
    b4.CAL1 = calw1(SW, range(NS)); b4.OWN = calw1(OSW, range(NS), 41)
    with Pool(3) as p: d = pd.DataFrame([x for q in p.map(f, DRV, chunksize=1) for x in q])
    d.to_csv('/home/user/w/v2/res/b4_control.csv', index=False); t = d.pivot_table(index='drive', columns=['scene', 'arm'], values='head').loc[DRV]; print(t.round(2).to_string()); print(t.mean().round(2))
