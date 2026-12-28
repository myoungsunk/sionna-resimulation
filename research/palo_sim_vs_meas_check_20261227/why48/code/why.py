"""Why does the polarization filter lose to range only on the 48 virtual development routes (s = RT + measured-like bias, noise, missing)?
One factor is changed at a time. Station sweep, drive observation, filter weight and start condition are separated.

FIXED BEFORE ANY RESULT OF THIS SCRIPT WAS SEEN (2026-12-28)
 G = H1 - fixed: median over 20 seeds of the per-seed difference -> mean over repetitions -> mean over 6 blocks and 8 families. Baseline G is negative (about -0.48).
 Removing one factor:  'main cause'   G >= 0 and at least 4 of 6 blocks positive
                       'contributes'  G rises by at least 25 % of |baseline G| and rises in at least 5 of 6 blocks
                       'not a cause'  otherwise
 Station sweep, three separate meanings:
   (A) sweep noise makes the coefficients wrong:   arm coef   (coefficients averaged over 20 independent sweeps)
   (B) the sweep's variance understates the drive error:  heading NEES of fixed clearly above that of H1 and above 1, and arm kACF or Rx* (variance only) reaches 'main cause' or 'contributes'
   (C) the 2-psi centre-line model cannot follow RT on the route:  arm form (that misfit removed from s)
   If A, B and C are all 'not a cause', the sweep is not responsible.
 Start: H1 is favoured by the start if G changes sign when the initial yaw sigma (error and filter value together) goes from 3 to 10 deg.
"""
import sys, os; from pathlib import Path
sys.path.insert(0, os.environ['RERUN_CODE']); sys.path.insert(0, str(Path(__file__).parent))
import run48; from run48 import *
import kern2; from kern2 import Drive as D2
O = Path(__file__).parents[1]/'out'; C = gen.fit(('Loop', 'B'), 4, 2); K10 = np.log(10)/20; KFULL = 1+2*C['w']/(np.exp(1/C['tau'])-1)
GH, GW = np.polynomial.hermite_e.hermegauss(15); GW = GW/GW.sum()
def smean(a, b, z):
    """E[s | pose] of the generator at the mean port bias, no missing or clipping."""
    n = len(a); H_ = hat(depth(a, b), KN); sd = np.sum(H_*C['sd'][np.r_[z, z]], 1); mu = H_@C['dmean']+np.repeat(C['bias'], n); d = a+mu[:n]-b-mu[n:]; q = np.sqrt(sd[:n]**2+sd[n:]**2-2*C['rho']*sd[:n]*sd[n:]); return np.tanh(K10*(d[:, None]+q[:, None]*GH))@GW
_S = {}
def sweeps():
    if not _S:
        L = [calibrate(*synth(C, 'gen', i))[:3] for i in range(20)]; m = Station(*(np.mean([getattr(v[0], k) for v in L], 0) for k in ('dx', 'C0', 'A', 'B'))); _S.update(L=L, mean=m)
    return _S
def obs(tag, sd, q, pw, c):
    keep = gen.slots, gen.power; gen.slots = lambda *a: q; gen.power = lambda *a: pw
    try: return gen.generate(tag, 0, sd, c)
    finally: gen.slots, gen.power = keep
TB = [0, 30, 60, 120, 200, 300]
def job(j):
    b, f, r = j; tag = f'dev{b:02d}_{f}'; sd = 100000+1000*b+100*mr.FAMS.index(f)+r; U, tr, win, txn, t = inputs48(b, f, r); D = D2(U, tr, win); q, pw = table(tag, tr, txn, t); x, yaw = q.x.values, q.yaw.values
    W_ = sweeps(); M, V, K = W_['L'][r]; Mm = W_['mean']; o = obs(tag, sd, q, pw, C); s, rg = o.s.values, o.range_m.values; m = smean(pw[0], pw[1], q.z.values); mis = np.isnan(s); hm = Mm.hs(x, yaw); key = dict(block=b, family=f, rep=r); L = []; X = lambda s_, r_=rg: np.c_[t, s_, r_]
    H, h = D.run(X(s), 'H1', full=True)
    def add(arm, s_, mod, r_=rg, H_=H, y0=3., full=False):
        v = D.run(X(s_, r_), 'fixed', *mod, y0=y0, full=full); d = {}
        if full: v, i = v; d = dict(nees=np.median(i['nees']), nis=np.median(i['nis']), nisrej=np.median(i['nisrej']), **{f't{k}': np.sqrt(np.mean(i['y'][(i['g'] > TB[k]) & (i['g'] <= TB[k+1])]**2)) if ((i['g'] > TB[k]) & (i['g'] <= TB[k+1])).any() else np.nan for k in range(5)})
        L.append(dict(**key, arm=arm, H1=np.median(H_), fixed=np.median(v), G=np.median(H_-v), **d))
    L.append(dict(**key, arm='H1', H1=np.median(H), fixed=np.median(H), G=0., nees=np.median(h['nees']), **{f't{k}': np.sqrt(np.mean(h['y'][(h['g'] > TB[k]) & (h['g'] <= TB[k+1])]**2)) if ((h['g'] > TB[k]) & (h['g'] <= TB[k+1])).any() else np.nan for k in range(5)}))
    nan = lambda v: np.where(mis, np.nan, v); B = (M, V, K)
    add('base', s, B, full=True)
    # noise x form x coef: s = E[s|pose] + noise, E[s|pose] = 2-psi centre-line model + form misfit, coefficients of one sweep or of the 20-sweep mean
    add('coef', s, (Mm, V, K)); add('form', s-(m-hm), B); add('noise', nan(m), B, full=True); add('coef+form', s-(m-hm), (Mm, V, K)); add('coef+noise', nan(m), (Mm, V, K)); add('form+noise', nan(hm), B); add('coef+form+noise', nan(hm), (Mm, V, K))
    ex = biasdraw(q, C, tag, sd); add('knowbias', s, (calibrate(*synth(C, 'gen', r, ex))[0], V, K))
    # drive observation: one property off, station side unchanged
    for a, c2 in (('bias0', {**C, 'bias_sd': 0*C['bias_sd']}), ('sd0.8', {**C, 'sd': C['sd']*.8}), ('white', {**C, 'w': 0.}), ('nomiss', {**C, 'miss': np.array([-60., 0.]), 'link': 0., 'diag': 0., 'pmin': -1e9})):
        o2 = obs(tag, sd, q, pw, c2); H2 = D.run(X(o2.s.values, o2.range_m.values), 'H1') if a == 'nomiss' else H; add(a, o2.s.values, B, o2.range_m.values, H2)
    # weight only
    z = q.z.values; e2 = (s-M.hs(x, yaw))**2
    for k in (2, 4, 8, 16, 32): add(f'Rx{k}', s, (M, V, K*k), full=k == 4)
    add('kACF', s, (M, V, KFULL), full=True); add('Rx0.5', s, (M, V, K*.5))
    for y0 in (1., 6., 10., 20.): H2 = D.run(X(s), 'H1', y0=y0); add(f'yaw0_{y0:g}', s, B, H_=H2, y0=y0); add(f'yaw0_{y0:g}+kACF', s, (M, V, KFULL), H_=H2, y0=y0)
    e = s-M.hs(x, yaw); dh = (Mm.hs(x, yaw+.01)-Mm.hs(x, yaw-.01))/.02
    return L, dict(**key, dur=t[-1], rho=q.rho.mean(), e_rms=rms(e), noise=rms(s-m), form=rms(m-hm), coef=rms(M.hs(x, yaw)-hm), bias=float(np.nanmean(s-m)), V=np.interp(q.rho, kern2.GRID, V).mean(), mse=float(np.nanmean(e2)), kappa=K, lowsens=float((abs(dh) < .5).mean()))
if __name__ == '__main__':
    st = int(sys.argv[1]) if len(sys.argv) > 1 else 2; sweeps(); J = [(b, f, r) for b in range(6) for f in mr.FAMS for r in range(int(sys.argv[2]) if len(sys.argv) > 2 else 0, 20, st)]
    with ProcessPoolExecutor(4) as ex_: R = list(ex_.map(job, J, chunksize=4))
    pd.DataFrame([v for r in R for v in r[0]]).to_csv(O/f'arms48_{J[0][2]}.csv.gz', index=False, float_format='%.6g', compression=dict(method='gzip', mtime=0)); pd.DataFrame([r[1] for r in R]).to_csv(O/f'inputs48_{J[0][2]}.csv', index=False, float_format='%.5g')
