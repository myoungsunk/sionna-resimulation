"""RT virtual drives: old and corrected kappa. Criteria are in kfix.py."""
import kfix; from kfix import *
R20 = range(20, 40)
def drv(D, X, W_, U, t, tag, H):
    M, V, K, F, _ = W_; kn = kappa(F, U, t); a, i = D.run(X, 'fixed', M, V, K, full=True); b, j = D.run(X, 'fixed', M, V, kn, full=True); return dict(**tag, H1=np.median(H), old=np.median(a), new=np.median(b), G_old=np.median(H-a), G_new=np.median(H-b), gain=np.median(a-b), k_old=K, k_new=kn, nees_old=np.median(i['nees']), nees_new=np.median(j['nees']))
def pw_s(f, a, b, q, seed):
    g = np.random.default_rng([6, seed]); s = np.clip(ratio(a, b)+f((q.x-AX).values, (q.y-gen.ekf.AYd).values, q.yaw.values)+PN*g.standard_normal(len(q)), -1, 1); s[g.random(len(q)) < .03] = np.nan; return s
def job(j):
    if j[0] == 'long':
        _, r, i = j; z = gen.inputs(r); q = gen.slots(r); D = D2(z['U'], z['Tr'], z['win']); c = gen.fit(*SPL[r]); a, b, *_ = gen.power(r, 0); t = q.t.values; rg = q.rng.values; o = gen.generate(r, 0, i, c); L = []; w = synthT(c, i); M, V, K, _ = calibrate(*w); X = lambda s: np.c_[t, s, rg]
        sT = o.s.values; H = D.run(X(sT), 'H1'); L.append(drv(D, X(sT), (M, V, K, sweepfit(*w), None), D.U, t, dict(kind='long', route=r, rep=i, world='T', rms=rms(sT-M.hs(q.x.values, q.yaw.values))), H)); W_ = world('P', i); sP = pw_s(W_[4], a, b, q, i); L.append(drv(D, X(sP), W_, D.U, t, dict(kind='long', route=r, rep=i, world='P', rms=rms(sP-W_[0].hs(q.x.values, q.yaw.values))), H)); return L
    _, b, f, r = j; tag = f'dev{b:02d}_{f}'; sd = 100000+1000*b+100*mr.FAMS.index(f)+r; U, tr, win, txn, t = inputs48(b, f, r); D = D2(U, tr, win); q, pw = table(tag, tr, txn, t); o = obs(tag, sd, q, pw, C); X = lambda s: np.c_[t, s, o.range_m.values]; H = D.run(X(o.s.values), 'H1'); L = []; hs = lambda M: M.hs(q.x.values, q.yaw.values)
    for w in ('T', 'Tfresh', 'P'): W_ = world(w, r); s = o.s.values if w != 'P' else pw_s(W_[4], pw[0], pw[1], q, sd); L.append(drv(D, X(s), W_, D.U, t, dict(kind='48', route=f, block=b, rep=r, world=w, rms=rms(s-hs(W_[0]))), H))
    return L
def pre(a): return a, world(*a)
if __name__ == '__main__':
    with ProcessPoolExecutor(4) as ex_:
        for k, v in ex_.map(pre, [(w, r) for w in ('T', 'Tfresh', 'P') for r in R20]): kfix._K[k] = v
    J = [('48', b, f, r) for b in range(6) for f in mr.FAMS for r in R20]+[('long', r, i) for i in R20 for r in SPL]
    with ProcessPoolExecutor(4) as ex_: A = pd.DataFrame([v for x in ex_.map(job, J, chunksize=4) for v in x])
    A.to_csv(O/'rt.csv.gz', index=False, float_format='%.6g', compression=dict(method='gzip', mtime=0)); pd.set_option('display.width', 220)
    N = ['H1', 'old', 'new', 'G_old', 'G_new', 'gain', 'k_old', 'k_new', 'nees_old', 'nees_new', 'rms']; c = A[A.kind == '48'].groupby(['world', 'route', 'block'])[N].mean(); B = c.groupby(['world', 'block']).mean(); T = B.groupby('world').mean(); T['pos_G_old'] = (B.G_old > 0).groupby('world').sum(); T['pos_G'] = (B.G_new > 0).groupby('world').sum(); T['pos_gain'] = (B.gain > 0).groupby('world').sum(); print(T.round(3).to_string())
    for w in ('T', 'P', 'Tfresh'): print(w, 'P1', bool(T.G_new[w] >= 0 and T.pos_G[w] >= 4), 'P2', bool(T.gain[w] > 0 and T.pos_gain[w] >= 5))
    print(c.gain.groupby(['world', 'route']).mean().unstack().round(2).to_string()); print(c.G_new.groupby(['world', 'route']).mean().unstack().round(2).to_string())
    l = A[A.kind == 'long'].groupby(['world', 'route']); Q = l[N].median(); Q['better'] = l.gain.apply(lambda v: (v > 0).sum()); Q['P3'] = (Q.gain >= -.5) & (Q.new < Q.H1); print(Q.round(3).to_string())
