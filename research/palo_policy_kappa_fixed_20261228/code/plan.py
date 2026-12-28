"""Does leaving out part of s beat using all of s, now that both kappas are corrected?
FIXED 2026-12-28 BEFORE any policy result with a corrected kappa was computed. Nothing is chosen from a heading error.
SEEN BEFORE: the same policies with the OLD kappa (48 virtual routes; measured Loop, B, Zigzag), and 'fixed' with the corrected kappas (48 virtual routes, eight measured drives).

POLICIES (policy kit, unchanged): fixed = every s; diag = leave out s within 7.5 deg of a 45-deg heading; turn = leave out s while mean |gyro| over the last 0.5 s is >= 2 deg/s; both = diag and turn together. Range is never left out.
FILTER s and range kappa both corrected (kappa_range/code/run.py arm 'both'). Range kappa, V_s, station model, gate and seeds 10-29 as there.
TWO WAYS TO GIVE A POLICY ITS s KAPPA, both reported, neither preferred after the fact
 all   the kappa of the whole s record, same as fixed
 kept  recomputed on the packets the policy keeps: 1 + 2/n_kept * sum over kept pairs up to 100 packets apart of rho. Same sweep fit, same odometry, no reference pose. The kept set is what the 'all' run left in, averaged over the 20 seeds. With nothing left out it equals 'all'.
TESTS
 1 48 short virtual routes, draws 40-59 (same as the 'fixed' result), error worlds T (error runs on in time) and P (error fixed to the pose). s is read with the station model fitted in the same virtual world. The 192 confirmation routes stay closed.
 2 eight measured drives, each driven once.
 3 chance size only, no verdict: virtual s on the driven Loop, B, Zigzag with measured range, 20 draws: spread of fixed - policy when only the s error is redrawn.
GAIN = fixed - policy, median over seeds of the paired difference -> mean of 20 draws -> 8 families equally -> 6 blocks.
CONTROL as in the kit: the policy's own leave-out pattern rolled to other times (shift, over all valid s; inside, within turning s only for 'both'), 20 rolls, same number left out. 48 routes: draws 40-44. CONTROL GAIN = control - policy, median over rolls.
CRITERIA, per policy, and they must hold for 'all' AND 'kept'
 V1 virtual, T and P: mean gain > 0 with at least 5 of 6 blocks positive
 V2 virtual, T and P: no family with mean gain below -0.2 deg
 V3 virtual, T and P: still below range only on average
 V4 virtual, T and P: mean shift-control gain > 0 with at least 5 of 6 blocks positive, else the gain is not told apart from using less s
 V5 (size asked for in the kit) mean gain over fast in-place turns 1, 2 and the S curve >= 0.5 deg
 M1 measured mean gain > 0, also without Loop    M2 at least 6 of 8 drives better    M3 no drive worse by more than 0.5 deg    M4 at least 6 of 8 drives beat the shift control
A policy is called better than fixed only if V1-V4 and M1-M4 all pass. Otherwise fixed stays and the failing items are named. One run per measured drive cannot show repeatability."""
import sys, os; from pathlib import Path
X4 = Path(os.environ['PALO_X444']); sys.path.insert(0, str(X4/'kappa_range/code'))
import run as KR; from run import *
sys.path.insert(0, str(Path(__file__).parent)); import kern4
OUTP = Path(__file__).parents[1]/'out'; PO_ = ['diag', 'turn', 'both']; NS = 20
@kern4.nb.njit(cache=True)
def _kk(a, b, c, keep, w, tau, Lp, Lx):
    """sum over kept pairs; keep (n, S) bool. returns kappa per seed."""
    n, S = keep.shape; s = np.zeros(S); m = np.zeros(S)
    for i in range(n):
        for q in range(S): m[q] += keep[i, q]
        for k in range(1, min(101, n)):
            j = i+k
            if j >= n: break
            dp = abs((c[j]-c[i]+np.pi) % (2*np.pi)-np.pi)*180/np.pi; r = w*np.exp(-k/tau-dp/Lp-np.hypot(a[j]-a[i], b[j]-b[i])/Lx)
            for q in range(S):
                if keep[i, q] and keep[j, q]: s[q] += r
    return 1+2*s/np.maximum(m, 1)
def kept(F, U, t, drop):
    """kfix.kappa on the packets left in. t, drop: packets of the run, same order."""
    ok = (t >= U[0, 0]) & (t <= U[-1, 0]); t, drop = t[ok], drop[ok]; dt = np.diff(U[:, 0]); y = np.r_[0, np.cumsum(.5*(U[1:, 2]+U[:-1, 2])*dt)]; ym = np.r_[0, .5*(y[1:]+y[:-1])]; x = np.cumsum(U[:, 1]*np.cos(ym)); z = np.cumsum(U[:, 1]*np.sin(ym)); a, b, c = (np.interp(t, U[:, 0], v) for v in (x, z, y)); return float(_kk(a, b, c, ~drop, F['w'], float(F['tau']), F['Lpsi'], float(F['Lx'])).mean())
def policies(D, X, S, F, ks, krm, tag, nctl, old=None):
    """rows: one per policy and kappa treatment. D is a kern4 drive."""
    M, V = S[:2]; md = np.median; L = []; x = X[(X[:, 0] >= D.w[0]) & (X[:, 0] <= D.w[1])]; t = x[:, 0]; n = int((t <= D.U[-1, 0]).sum()); t = t[:n]; use = np.flatnonzero(np.isfinite(x[:n, 1])); run = lambda p, k, **a: D.run(X, p, M, V, k, krm=krm, full=True, **a)
    H = D.run(X, 'H1', krm=krm); f, i = run('fixed', ks); L.append(dict(**tag, policy='range only', kap='all', L=md(H), gain=md(f-H))); L.append(dict(**tag, policy='fixed', kap='all', L=md(f), ks=ks, gain=0., gH1=md(H-f), nees=md(i['nees'])))
    if old is not None:
        f0, _ = D.run(X, 'fixed', M, V, old, full=True); L.append(dict(**tag, policy='fixed', kap='old', L=md(f0), ks=old, gain=0.))
        for p in PO_: v, _ = D.run(X, p, M, V, old, full=True); L.append(dict(**tag, policy=p, kap='old', L=md(v), ks=old, gain=md(f0-v)))
    g = np.random.default_rng([20261228, int(X[:, 1][np.isfinite(X[:, 1])][:50].sum()*1e6) % 2**31]); rot = use[D.speed(X)[:n][use] >= 2.]
    for p in PO_:
        v, i = run(p, ks); drop = i['chosen'][:n]
        for kap in ('all', 'kept'):
            k = ks
            if kap == 'kept': k = kept(F, D.U, t, drop); v, i = run(p, k)
            d = i['chosen'][:n]; r = dict(**tag, policy=p, kap=kap, L=md(v), ks=k, gain=md(f-v), gH1=md(H-v), nees=md(i['nees']), out=d[use].mean(), sd_seed=np.std(f-v))
            if nctl and d.any():
                for nm, pool in (('shift', use), ('inside', rot)):
                    if (nm == 'inside' and p != 'both') or len(pool) < 3: continue
                    c = []; gap = 0
                    for _ in range(nctl):
                        m = np.zeros_like(d); m[pool] = np.roll(d[pool], int(g.integers(1, len(pool))), axis=0); w, j = run('ctl', ks if kap == 'all' else kept(F, D.U, t, m), ctl=m); c.append(md(w-v)); gap = max(gap, abs(j['cnt'][:, 3]-i['cnt'][:, 3]).max())
                    r['c_'+nm] = md(c); r['cwin_'+nm] = float((np.array(c) > 0).mean()); r['cgap_'+nm] = gap
            L.append(r)
    return L
def job(j):
    if j[0] == '48':
        _, b, f, r = j; tag = f'dev{b:02d}_{f}'; sd = 100000+1000*b+100*mr.FAMS.index(f)+r; U, Tr, win, txn, t = inputs48(b, f, r); D = kern4.Drive(U, Tr, win); q, pw = table(tag, Tr, txn, t); o = obs(tag, sd, q, pw, C); L = []
        for w in 'TP': W_ = world(w, r); f_, F_ = rw(w, r); s = o.s.values if w == 'T' else pw_s(W_[4], pw[0], pw[1], q, sd); X = np.c_[t, s, vrange(w, f_, q, o, sd)]; L += policies(D, X, W_, W_[3], kappa(W_[3], D.U, t), kapr(F_, D.U, tr(X, D))/KR6, dict(kind='48', route=f, block=b, rep=r, world=w), NS if r < 45 else 0, W_[2])
        return L
    _, r, i = j; z = gen.inputs(r); q = gen.slots(r); D = kern4.Drive(z['U'], z['Tr'], z['win']); c = gen.fit(*SPL[r]); a, b, *_ = gen.power(r, 0); t = q.t.values; o = gen.generate(r, 0, i, c); L = []; sw = synthT(c, i); TW = (*calibrate(*sw)[:3], sweepfit(*sw)); PW_ = world('P', i)
    for w in 'TP': S = TW if w == 'T' else PW_; s = o.s.values if w == 'T' else pw_s(PW_[4], a, b, q, i); X = np.c_[t, s, q.rng.values]; L += policies(D, X, S, S[3], kappa(S[3], D.U, t), kapr(FR, D.U, tr(X, D))/KR6, dict(kind='long', route=r, rep=i, world=w), 0, S[2])
    return L
def real(a):
    n, f = a; z = gen.inputs(n) if f is None else np.load(f, allow_pickle=False); D = kern4.Drive(z['U'], z['Tr'], z['win']); X = z['X']; t = X[(X[:, 0] >= D.w[0]) & (X[:, 0] <= D.w[1]), 0]; return policies(D, X, (M_C6, VS6), FM, kappa(FM, D.U, t), kapr(FR, D.U, tr(X, D))/KR6, dict(kind='real', route=n), NS, KS6)
if __name__ == '__main__':
    R20 = range(40, 60); sv = lambda L, n: pd.DataFrame([v for x in L for v in x]).to_csv(OUTP/n, index=False, float_format='%.6g', compression=dict(method='gzip', mtime=0) if n.endswith('gz') else None)
    if sys.argv[1] == 'real':
        I = Path(sys.argv[2]); J = [(n, None) for n in SPL]+[(n, I/f'{n}_rf.npz') for n in ('b_seam055', 'c2a', 'c2s', 'c2t', 'c2orig')]
        with ProcessPoolExecutor(4) as e: sv(e.map(real, J), 'real.csv')
    else:
        with ProcessPoolExecutor(4) as e:
            for k, v, u in e.map(pre, [(w, r) for w in 'TP' for r in R20]): kfix._K[k] = v; KR._R[k] = u
        J = [('48', b, f, r) for r in R20 for b in range(6) for f in mr.FAMS] if sys.argv[1] == '48' else [('long', r, i) for i in R20 for r in SPL]
        if len(sys.argv) > 2: J = J[::int(sys.argv[2])]
        with ProcessPoolExecutor(4) as e: sv(e.map(job, J, chunksize=2), f'rt{sys.argv[1]}.csv.gz')
