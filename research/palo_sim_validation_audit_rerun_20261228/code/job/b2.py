from mc import *
S = 200; NJ = 10; CONDS = ('G1', 'G2', 'G3', 'G4')
def f(name):
    r, X = drive(name); tX = X[:, 0]; P = at(r, tX); q = np.load(f'/home/user/w/tr/rt_none_b2_{name}.npy'); srt = (q[:, 0]-q[:, 1])/(q[:, 0]+q[:, 1]); bs, br = ~np.isfinite(X[:, 1]), ~np.isfinite(X[:, 2]); U = np.c_[r['t'], r['ds'], r['w']]; i = DRV.index(name); z = np.digitize(np.abs(P[0]), EDGES); Fs, Fr = fieldfun(P, ES, GS), fieldfun(P, ER, GR); hm = harm(P[0], P[2]); R = []
    c1 = cfgs(CAL1, U, tX, tX[~br]); c2 = cfgs([(C22, FS)], U, tX, tX[~br])
    for k, cond in enumerate(CONDS):
        g = rng_(20, i, k); IM = imu(r, S, g, cond); st = start(r, S, g); Z2 = rangeobs(P, S, g, Fr); Z2[br] = np.nan; s1 = srt[:, None]+g.normal(0, C22['sig'], (len(tX), S)); s2 = np.clip((srt+hm)[:, None]+Fs(S, g)+pick(g, DS_, ZS, z, S), -1, 1); s1[bs] = s2[bs] = np.nan
        for w, s, c, ci in (('W1', s1, c1, np.arange(S) % NJ), ('W2', s2, c2, np.zeros(S, int))):
            o = arms(r, IM, tX, s, Z2, c, ci, st, ('DR', 'DR+range', 'DR+range+s') if w == 'W1' else ('DR+range+s',)); R += [pd.DataFrame(dict(drive=name, cond=cond, world=w, arm=a, run=np.arange(S), head=v['head'], xy=v['xy'], nees=v['nees'])) for a, v in o.items()]
    print(name, 'done', flush=True); return pd.concat(R)
if __name__ == '__main__':
    CAL1 = calw1(SW, range(NJ))
    with Pool(4) as p: pd.concat(p.map(f, DRV, chunksize=1)).to_csv('/home/user/w/v2/res/b2.csv.gz', index=False)
