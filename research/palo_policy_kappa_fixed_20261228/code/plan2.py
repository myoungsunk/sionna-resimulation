"""Second comparison: leave s out where its slope against heading is small, instead of near 45 deg.
FIXED 2026-12-28 BEFORE any result of axis, flat or flat15 was computed. Nothing is chosen from an error.
SEEN BEFORE: everything in plan.py / out/ (fixed, diag, turn, both). Expected before running: about the same as fixed, because the filter already weights s by its slope.

RULES (range is never left out)
 axis    estimated heading within 7.5 deg of 0, 90, 180 or 270 deg: the mirror image of diag, same width
 flat    |ds/dpsi| of the station model at the estimated position and heading below sin(15 deg) = 0.259 of the largest slope at that position. This is heading within 7.5 deg of the model's own peak or trough, so the width equals axis and diag and only the centre moves by psi0.
         Relative, not absolute: the question is about the heading. An absolute limit would also leave out far stations because their amplitude is small (0.44 at +3.05 m, 0.99 at +1.5 m), which is a distance rule.
 flat15  same with 0.5 (within 15 deg). Width sensitivity, no verdict.
 diag    shown beside them, and must reproduce the earlier heading result.
EVERYTHING ELSE as plan.py: both corrected kappas, 'all' and 'kept' s kappa, 48 virtual routes in worlds T and P with draws 40-59, eight measured drives once each, 20 shifted leave-out patterns with the same count (48 routes: draws 40-44), 192 routes closed.
CRITERIA V1-V4 and M1-M4 of plan.py, unchanged, for heading. V5 is not asked: it is about turns.
 ADDED because s also carries position: X1 mean position RMSE of the 48 routes, T and P, and of every measured drive, at most 1.10 times that of fixed.
 'Better than fixed' only if V1-V4, M1-M4 and X1 pass for 'all' AND 'kept'. A rule that leaves nothing out of a drive counts as not better there.
 'No real difference' if every |mean heading gain| is below 0.1 deg on the 48 routes (T, P) and on the eight drives."""
import plan; from plan import *; import kern5
POL2 = ['diag', 'axis', 'flat', 'flat15']; kern4.Drive = kern5.Drive
def policies(D, X, S, F, ks, krm, tag, nctl, old=None):
    M, V = S[:2]; md = np.median; L = []; x = X[(X[:, 0] >= D.w[0]) & (X[:, 0] <= D.w[1])]; t = x[:, 0]; n = int((t <= D.U[-1, 0]).sum()); t = t[:n]; use = np.flatnonzero(np.isfinite(x[:n, 1])); run = lambda p, k, **a: D.run(X, p, M, V, k, krm=krm, full=True, **a)
    H, h = D.run(X, 'H1', krm=krm, full=True); f, i = run('fixed', ks); fp = i['pos']; L.append(dict(**tag, policy='range only', kap='all', L=md(H), pos=md(h['pos']), gain=md(f-H))); L.append(dict(**tag, policy='fixed', kap='all', L=md(f), pos=md(fp), ks=ks, gain=0., gpos=0., gH1=md(H-f)))
    g = np.random.default_rng([20261229, int(X[:, 1][np.isfinite(X[:, 1])][:50].sum()*1e6) % 2**31])
    for p in POL2:
        v, i = run(p, ks); drop = i['chosen'][:n]
        for kap in ('all', 'kept'):
            k = ks
            if kap == 'kept': k = kept(F, D.U, t, drop); v, i = run(p, k)
            d = i['chosen'][:n]; r = dict(**tag, policy=p, kap=kap, L=md(v), pos=md(i['pos']), ks=k, gain=md(f-v), gpos=md(fp-i['pos']), gH1=md(H-v), out=d[use].mean())
            if nctl and d.any() and p in ('axis', 'flat'):
                c = []; cp = []; gap = 0
                for _ in range(nctl):
                    m = np.zeros_like(d); m[use] = np.roll(d[use], int(g.integers(1, len(use))), axis=0); w, j = run('ctl', ks if kap == 'all' else kept(F, D.U, t, m), ctl=m); c.append(md(w-v)); cp.append(md(j['pos']-i['pos'])); gap = max(gap, abs(j['cnt'][:, 3]-i['cnt'][:, 3]).max())
                r.update(c_shift=md(c), cwin=float((np.array(c) > 0).mean()), cpos=md(cp), cgap=gap)
            L.append(r)
    return L
plan.policies = policies
def check():
    ref = pd.read_csv(OUTP/'real.csv').set_index(['route', 'policy', 'kap']).L
    for n in SPL:
        z = gen.inputs(n); X = z['X']; import importlib; E = kern5.Drive(z['U'], z['Tr'], z['win']); t = X[(X[:, 0] >= E.w[0]) & (X[:, 0] <= E.w[1]), 0]; k = kappa(FM, E.U, t); kr = kapr(FR, E.U, tr(X, E))/KR6; print(n, {p: float(abs(np.median(E.run(X, p, M_C6, VS6, k, krm=kr))-ref[n, p, 'all'])) for p in ('fixed', 'diag', 'turn', 'both')})
    psi = np.deg2rad(np.arange(0, 360, .5)); r = abs(np.sin(2*psi)) < np.sin(np.deg2rad(15)); print('rule check, psi0 = 0: flat equals axis at', np.mean(r == (abs((np.rad2deg(psi)+45) % 90-45) < 7.5)))
if __name__ == '__main__':
    R20 = range(40, 60); sv = lambda L, n: pd.DataFrame([v for x in L for v in x]).to_csv(OUTP/n, index=False, float_format='%.6g', compression=dict(method='gzip', mtime=0) if n.endswith('gz') else None)
    if sys.argv[1] == 'check': check()
    elif sys.argv[1] == 'real':
        I = Path(sys.argv[2]); J = [(n, None) for n in SPL]+[(n, I/f'{n}_rf.npz') for n in ('b_seam055', 'c2a', 'c2s', 'c2t', 'c2orig')]
        with ProcessPoolExecutor(4) as e: sv(e.map(real, J), 'real_slope.csv')
    else:
        with ProcessPoolExecutor(4) as e:
            for k, v, u in e.map(pre, [(w, r) for w in 'TP' for r in R20]): kfix._K[k] = v; KR._R[k] = u
        J = [('48', b, f, r) for r in R20 for b in range(6) for f in mr.FAMS]
        with ProcessPoolExecutor(4) as e: sv(e.map(job, J, chunksize=2), 'rt48_slope.csv.gz')
