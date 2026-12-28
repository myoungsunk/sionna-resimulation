"""POST HOC variants, written after the B0 verdict. V1 = RT + station harmonics + packets (no pose-fixed field). V2 = as S2 but field amplitude follows distance (rms of the sweep remainder by zone, interpolated at the filter's variance knots). Same seeds as b0.py otherwise. R1 also with distance-dependent amplitude (R2)."""
import b0; from b0 import *
def scaled(e, z):
    a = np.array([np.sqrt(np.nanmean(e[z == q]**2)) for q in range(3)]); return a
ZP = np.digitize(np.abs(PX), EDGES); AS, AR_ = scaled(ES, ZP), scaled(ER, ZP); amp = lambda a, dx: np.interp(np.abs(dx), kern.VK, a)
E1, E2 = ES/amp(AS, PX), ER/amp(AR_, PX); G1, G2 = expfit(E1), expfit(E2)
def f(name):
    U, X, T, P = pose(name); s, r = X[:, 1], X[:, 2]; bs, br = ~np.isfinite(s), ~np.isfinite(r); n = len(X); srt = np.load(RT/f'{name}.npz')['s']; ks, kr = Path_(U, X[:, 0], 100).kappa(FS), Path_(U, X[~br, 0], 50).kappa(FR); cm = {**C22, 'ks': ks, 'kr': kr}; z = np.digitize(np.abs(P[0]), EDGES); L, F = slant(P[0], P[1]); hm = harm(P[0], P[2]); Fs, Fr = Field(P, E1, G1), Field(P, E2, G2); R = []; rs = []
    for k in range(20):
        g = np.random.default_rng([20261228, 17, DRV.index(name), k]); ds = np.array([g.choice(DS_[ZS == q]) for q in z]); fr = DR_[np.isfinite(DR_)]; zf = ZR[np.isfinite(DR_)]; dr = np.array([g.choice(fr[zf == q]) for q in z])
        v1 = np.clip(srt+hm+ds, -1, 1); v2 = np.clip(srt+hm+Fs.draw(g)*amp(AS, P[0])+ds, -1, 1); r2 = L+C22['b0']+C22['b1']*F+Fr.draw(g)*amp(AR_, P[0])+dr+g.normal(0, SREP); v1[bs] = v2[bs] = np.nan; r2[br] = np.nan
        for w, sv, rv in (('V1xR0', v1, r), ('V2xR0', v2, r), ('V2xR2', v2, r2)):
            o = one(name, U, np.c_[X[:, 0], sv, rv], T, [kernx.cfg(cm, 1, 0), kernx.cfg(cm)]); R += [dict(drive=name, world=w, noise=k, arm=a, **x) for a, x in zip(('DR+range', 'DR+range+s'), o)]
        rs.append(np.sqrt([np.nanmean((v2-C22['fit'].pred(P[0], P[2]))[z == q]**2) if (z == q).any() else np.nan for q in range(3)]))
    print(name, 'V2 residual rms by zone', np.nanmean(rs, 0).round(3), flush=True); return R
if __name__ == '__main__':
    print('sweep remainder rms by zone: s', AS.round(3), 'range', AR_.round(3), G1, G2)
    with Pool(4) as p: R = [x for q in p.imap_unordered(f, DRV, chunksize=1) for x in q]
    d = pd.DataFrame(R); d.to_csv('/home/user/w/v2/res/b0_posthoc.csv', index=False); m = pd.read_csv('/home/user/w/v2/res/b0.csv'); m = m[(m.s_world == 'S0') & (m.r_world == 'R0')].set_index(['arm', 'drive']); O = ['Loop', 'Zigzag', 'B', 'b_seam055', 'c2a', 'c2s', 'c2orig', 'c2t']
    for (w, a), g in d.groupby(['world', 'arm']):
        for v, t in (('head', .5), ('xy', 3.)):
            q = g.groupby('drive')[v]; s = q.median()[O]; mm = m.loc[a, v][O]; tol = np.maximum(t, .15*mm); lo, hi = q.quantile(.05)[O], q.quantile(.95)[O]; print(w, a, v, s.round(2).tolist(), 'meas', mm.round(2).tolist(), 'inside', ((s-mm).abs() <= tol).astype(int).tolist(), 'band', ((mm >= lo) & (mm <= hi)).astype(int).tolist(), lo.round(1).tolist(), hi.round(1).tolist())
