"""usage: run.py rt | real <inputs_r30>. Criteria in rfix.py."""
from rfix import *; from test_rt import pw_s
AR = [('old', 0, 0), ('r', 0, 1), ('s', 1, 0), ('both', 1, 1)]
def arms(D, X, S, kn, krn, tag):
    M, V, K = S; md = np.median; H = [D.run(X, 'H1', krm=k) for k in (1., krn/KR6)]; d = dict(**tag, H1_old=md(H[0]), H1_new=md(H[1]), ks=kn, kr=krn, ks_old=K); v = {}
    for n, a, b in AR: v[n], i = D.run(X, 'fixed', M, V, kn if a else K, krm=krn/KR6 if b else 1., full=True); d[n] = md(v[n]); d['nees_'+n] = md(i['nees']); d['g1_'+n] = md(H[0]-v[n]); d['g2_'+n] = md(H[1]-v[n]); d['up_'+n] = md(v['old']-v[n])
    d['up_H1'] = md(H[0]-H[1]); return d
def tr(X, D): t = X[(X[:, 0] >= D.w[0]) & (X[:, 0] <= D.w[1])]; return t[np.isfinite(t[:, 2]), 0]
def truemotion(D):
    U = D.U.copy(); T = D.Tr; x, y, p = (np.interp(U[:, 0], T[:, 0], T[:, k]) for k in (1, 2, 3)); dp = np.diff(p); m = p[:-1]+dp/2; U[1:, 1] = np.diff(x)*np.cos(m)+np.diff(y)*np.sin(m); dt = np.diff(U[:, 0]); r = dp/dt; U[:, 2] = np.r_[r[0], .5*(r[1:]+r[:-1]), r[-1]]; return U
_R = {}
def rw(w, i):
    if (w, i) not in _R: _R[w, i] = rsweep(w, i)
    return _R[w, i]
def job(j):
    if j[0] == '48':
        _, b, f, r = j; tag = f'dev{b:02d}_{f}'; sd = 100000+1000*b+100*mr.FAMS.index(f)+r; U, Tr, win, txn, t = inputs48(b, f, r); D = D3(U, Tr, win); q, pw = table(tag, Tr, txn, t); o = obs(tag, sd, q, pw, C); L = []
        for w in 'TP': W_ = world(w, r); f_, F_ = rw(w, r); s = o.s.values if w == 'T' else pw_s(W_[4], pw[0], pw[1], q, sd); X = np.c_[t, s, vrange(w, f_, q, o, sd)]; L.append(arms(D, X, W_[:3], kappa(W_[3], D.U, t), kapr(F_, D.U, tr(X, D)), dict(kind='48', route=f, block=b, rep=r, world=w, rng='v')))
        return L
    _, r, i = j; z = gen.inputs(r); q = gen.slots(r); D = D3(z['U'], z['Tr'], z['win']); c = gen.fit(*SPL[r]); a, b, *_ = gen.power(r, 0); t = q.t.values; o = gen.generate(r, 0, i, c); L = []; sw = synthT(c, i); TW = (*calibrate(*sw)[:3], sweepfit(*sw)); PW_ = world('P', i)
    for w in 'TP':
        S = TW if w == 'T' else PW_; s = o.s.values if w == 'T' else pw_s(PW_[4], a, b, q, i); ks = kappa(S[3], D.U, t); f_, F_ = rsweep(w, i, c) if w == 'T' else rw('P', i)
        for g, rg, F in (('m', q.rng.values, FR), ('v', vrange(w, f_, q, o, i), F_)): X = np.c_[t, s, rg]; L.append(arms(D, X, S[:3], ks, kapr(F, D.U, tr(X, D)), dict(kind='long', route=r, rep=i, world=w, rng=g)))
        if r == 'Loop':
            X = np.c_[t, s, q.rng.values]; N = X.copy(); N[:, 2] = np.nan; E = D3(truemotion(D), z['Tr'], z['win'])
            for n, d_, x_ in (('as is', D, X), ('no range', D, N), ('reference motion', E, X), ('both removed', E, N)): u, v = d_.run(x_, 'fixed', *S[:3]), d_.run(x_, 'fixed', S[0], S[1], ks); L.append(dict(kind='diag', route=r, rep=i, world=w, rng=n, old=np.median(u), s=np.median(v), up_s=np.median(u-v)))
    return L
def pre(a): return a, world(*a), rsweep(*a)
def verdict48(B, n): p = lambda v: (v > 0).sum(); g1, g2, u = B['g1_'+n], B['g2_'+n], B['up_'+n]; return dict(g1=g1.mean(), n1=p(g1), g2=g2.mean(), n2=p(g2), up=u.mean(), nu=p(u), A=bool(min(g1.mean(), g2.mean()) >= 0 and min(p(g1), p(g2)) >= 4 and p(u) >= 5))
if __name__ == '__main__':
    pd.set_option('display.width', 230); pd.set_option('display.max_columns', 40)
    if sys.argv[1] == 'rt':
        R20 = range(40, 60)
        with ProcessPoolExecutor(4) as ex_:
            for k, v, u in ex_.map(pre, [(w, r) for w in 'TP' for r in R20]): kfix._K[k] = v; _R[k] = u
        J = [('long', r, i) for i in R20 for r in SPL]+[('48', b, f, r) for b in range(6) for f in mr.FAMS for r in R20]
        with ProcessPoolExecutor(4) as ex_: A = pd.DataFrame([v for x in ex_.map(job, J, chunksize=2) for v in x])
        A.to_csv(O/'rt.csv.gz', index=False, float_format='%.6g', compression=dict(method='gzip', mtime=0)); a = A[A.kind == '48'].groupby(['world', 'route', 'block']).mean(numeric_only=True); B = a.groupby(['world', 'block']).mean()
        N = ['H1_old', 'H1_new', 'old', 'r', 's', 'both', 'ks_old', 'ks', 'kr', 'nees_old', 'nees_both']; print('48 short routes'); print(B.groupby('world')[N].mean().round(2).to_string())
        for w in 'TP': print(pd.DataFrame({n: verdict48(B.loc[w], n) for n in ('r', 's', 'both')}).T.assign(world=w).to_string())
        l = A[A.kind == 'long'].groupby(['world', 'rng', 'route']); T = l[N+['up_r', 'up_s', 'up_both', 'up_H1']].median(); print('driven routes, virtual s'); print(T.round(2).to_string())
        for n in ('r', 's', 'both'): k = (T['up_'+n] >= -.5) & (T[n] < T[['H1_old', 'H1_new']].min(axis=1)); print('B', n, bool(k.all()), 'fails:', [i for i in k.index if not k[i]])
        d = A[A.kind == 'diag'].groupby(['world', 'rng'], sort=False)[['old', 's', 'up_s']].median(); print('Loop diagnostic'); print(d.round(2).to_string())
    else:
        L = []
        for n, f in [(n, None) for n in SPL]+[(n, Path(sys.argv[2])/f'{n}_rf.npz') for n in ('b_seam055', 'c2a', 'c2s', 'c2t', 'c2orig')]: z = gen.inputs(n) if f is None else np.load(f, allow_pickle=False); D = D3(z['U'], z['Tr'], z['win']); X = z['X']; t = X[(X[:, 0] >= D.w[0]) & (X[:, 0] <= D.w[1]), 0]; L.append(arms(D, X, (M_C6, VS6, KS6), kappa(FM, D.U, t), kapr(FR, D.U, tr(X, D)), dict(drive=n)))
        T = pd.DataFrame(L).set_index('drive'); T.to_csv(O/'real.csv', float_format='%.6g'); print(T[['H1_old', 'H1_new', 'old', 'r', 's', 'both', 'up_r', 'up_s', 'up_both', 'ks', 'kr', 'nees_old', 'nees_s', 'nees_both']].round(2).to_string()); q = T.drop('Loop'); print('mean', T[['H1_old', 'H1_new', 'old', 'r', 's', 'both']].mean().round(2).to_dict()); print('without Loop', q[['H1_old', 'H1_new', 'old', 'r', 's', 'both']].mean().round(2).to_dict())
        for n in ('r', 's', 'both'): u = T['up_'+n]; m = T.old-T[n]; ref = T[['H1_old', 'H1_new']].min(axis=1); print(n, 'M1', bool(u.mean() > 0), 'M2', bool((u >= -.5).all() and (m >= -.5).all()), 'M3', bool(u.drop('Loop').mean() > 0), 'M4', bool((T[n] < ref)[T.old < ref].all()))
