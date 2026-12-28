"""Does the MEASURED sweep also understate the s error? Measured s, range, motion and the measured 22-station model; only kappa_s is scaled.
FIXED BEFORE RUNNING: 'yes' if kappa from the drive residual correlation is at least twice 8.76 on all three drives, and heading NEES of fixed is above 1 and above that of H1 on at least 2 of 3 drives.
The best multiplier is reported as a sensitivity only, not as a setting to adopt."""
import sys; from pathlib import Path; sys.path.insert(0, str(Path(__file__).parent)); from why import *
MU = (.5, 1, 2, 4, 8, 16); TS = (27, 50, 108, 140, 214, 284, 400, 600, 760)
def one(j):
    r, a0, T = j; z = gen.inputs(r); q = gen.slots(r); D = D2(z['U'], z['Tr'], (a0, a0+T) if T else z['win']); X = np.c_[q.t, q.s, q.rng]
    if D.valid.sum() < 10: return []
    H, h = D.run(X, 'H1', full=True); L = [dict(route=r, T=T, t0=a0, mu=0, H1=np.median(H), fixed=np.median(H), G=0., nees=np.median(h['nees']))]
    for m in MU: v, i = D.run(X, 'fixed', M_C6, VS6, KS6*m, full=True); L.append(dict(route=r, T=T, t0=a0, mu=m, H1=np.median(H), fixed=np.median(v), G=np.median(H-v), nees=np.median(i['nees']), nis=np.median(i['nis'])))
    return L
if __name__ == '__main__':
    J = [(r, 0, 0) for r in SPL]
    for r in SPL:
        w0, w1 = gen.inputs(r)['win']; J += [(r, a, T) for T in TS for a in np.arange(w0, w1-T, T if T <= 60 else T/2 if T < 300 else 100)]
        q = gen.slots(r); e = (q.s.values-M_C6.hs(q.x.values, q.yaw.values)); u = e/np.sqrt(np.interp(q.rho, kern2.GRID, VS6)); w, tau = gen.fit_acf([u], 100); a = gen.acf(u, 101); print(r, 'measured residual: rms %.3f, mse/V_s %.2f, lag1 %.2f, w %.2f tau %.1f packets, kappa from drive %.1f (fit) %.1f (sum of 100 lags), sweep kappa %.2f' % (rms(e), np.nanmean(u**2), a[1], w, tau, 1+2*w/(np.exp(1/tau)-1), 1+2*a[1:].sum(), KS6))
    n = np.bincount(PK.pose_row); print('measured sweep: packets per pose median', np.median(n), 'max', n.max())
    with ProcessPoolExecutor(4) as ex_: A = pd.DataFrame([v for x in ex_.map(one, J, chunksize=8) for v in x])
    A.to_csv(O/'real_kappa.csv', index=False, float_format='%.6g'); pd.set_option('display.width', 200)
    print(A[A['T'] == 0].pivot_table(index='route', columns='mu', values=['fixed', 'nees']).round(2).to_string()); B = A[A['T'] > 0].copy(); B['grp'] = np.where(B['T'] < 300, '27-284 s', '400-760 s'); W = B.groupby(['grp', 'T', 'route', 'mu'])[['G', 'fixed', 'nees']].mean().reset_index(); print(W.groupby(['grp', 'route', 'mu'])[['G', 'nees']].mean().unstack().round(2).to_string())
