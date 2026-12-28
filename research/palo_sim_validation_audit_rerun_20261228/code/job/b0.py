from worlds import *; import time
KEYS = ('head', 'xy', 'h2', 'mean', 'nees')
def one(name, U, X, T, cf):
    kernx._IN[name] = (U, X, T); o = kernx.run(name, cf); return [{k: float(np.median(o[k][i])) for k in KEYS} | dict(nis_r=o['nis'][0, i], nis_s=o['nis'][1, i], mirror=int(o['mir'][i].sum())) for i in range(len(cf))]
def f(name):
    t0 = time.time(); U, X, T, P = pose(name); s, r = X[:, 1], X[:, 2]; bs, br = ~np.isfinite(s), ~np.isfinite(r); n = len(X); srt = np.load(RT/f'{name}.npz')['s']; assert len(srt) == n
    ks, kr = Path_(U, X[:, 0], 100).kappa(FS), Path_(U, X[~br, 0], 50).kappa(FR); cm = {**C22, 'ks': ks, 'kr': kr}; z = np.digitize(np.abs(P[0]), EDGES); L, F = slant(P[0], P[1]); R = []; Fs, Fr = Field(P, ES, GS), Field(P, ER, GR); hm = harm(P[0], P[2])
    add = lambda w, k, q, arms: R.extend(dict(drive=name, s_world=w[0], r_world=w[1], noise=k, arm=a, ks=c['ks'], kr=c['kr'], **x) for a, x, c in zip(arms, q, cfg_))
    cfg_ = [cm]*3; add(('S0', 'R0'), 0, one(name, U, X, T, [kernx.cfg(cm, 0, 0), kernx.cfg(cm, 1, 0), kernx.cfg(cm)]), ('DR', 'DR+range', 'DR+range+s')); resid = []
    for k in range(20):
        g = np.random.default_rng([20261228, 7, DRV.index(name), k]); D = Q.rtdata(k, C22['sig']); c1 = calibrate(range(22), D); c1 = {**c1, 'b0': C22['b0'], 'b1': C22['b1'], 'vr': C22['vr'], 'kr': kr, 'ks': Path_(U, X[:, 0], 100).kappa(fit_s(D, range(22), 'visit'))}
        s1 = srt+g.normal(0, C22['sig'], n); ds = np.array([g.choice(DS_[ZS == q]) for q in z]); s2 = np.clip(srt+hm+Fs.draw(g)+ds, -1, 1)
        fr = DR_[np.isfinite(DR_)]; zf = ZR[np.isfinite(DR_)]; dr = np.array([g.choice(fr[zf == q]) for q in z]); r1 = L+C22['b0']+C22['b1']*F+Fr.draw(g)+dr+g.normal(0, SREP); s1[bs] = s2[bs] = np.nan; r1[br] = np.nan
        for sw, sv, c in (('S0', s, cm), ('S1', s1, c1), ('S2', s2, cm)):
            for rw, rv in (('R0', r), ('R1', r1)):
                if (sw, rw) == ('S0', 'R0'): continue
                Y = np.c_[X[:, 0], sv, rv]; cfg_ = [cm, c] if sw == 'S0' else [c]; add((sw, rw), k, one(name, U, Y, T, ([kernx.cfg(cm, 1, 0)] if sw == 'S0' else [])+[kernx.cfg(c)]), (['DR+range'] if sw == 'S0' else [])+['DR+range+s'])
        resid.append(np.c_[np.full(n, k), s2-s, r1-r])
    np.savez_compressed(f'/home/user/w/v2/res/b0_resid_{name}.npz', d=np.array(resid, np.float32), P=np.stack(P), s=s, srt=srt, hm=hm, r=r, L=L, F=F, frac=[Fs.frac, Fr.frac]); print(name, 'kappa %.1f %.1f' % (ks, kr), 'field variance known from sweep', round(Fs.frac, 2), round(Fr.frac, 2), round(time.time()-t0), 's', flush=True); return R
if __name__ == '__main__':
    os.makedirs('/home/user/w/v2/res', exist_ok=True)
    with Pool(4) as p: R = [x for q in p.imap_unordered(f, DRV, chunksize=1) for x in q]
    pd.DataFrame(R).to_csv('/home/user/w/v2/res/b0.csv', index=False)
