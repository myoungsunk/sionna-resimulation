"""Manuscript Loop and Zigzag inputs: path length, residual correlation, kappa_s cases, cumulative bound, covariance recursion."""
import sys, pathlib; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from common import *
TAB = {'Loop': (5.36, 12.67), 'Zigzag': (2.03, 6.51)}
PAR = [('sweep 30 cm (r30 .32), w=1', 1., .264), ('sweep 30 cm, w=.80', .8014, .327), ('drives 30 cm (r30 .12), w=1', 1., .143), ('drives 30 cm, w=.76', .76, .164), ('fixed 12-28 (w .801, Lx .2276)', .8014, .2276)]; allrows = []
for route in ('Loop', 'Zigzag'):
    d = load_paper(route); T = d['T']; t0, t1 = d['win']; inw = (T[:, 0] >= t0) & (T[:, 0] <= t1); pl = lambda st: np.hypot(np.diff(T[inw, 1][::st]), np.diff(T[inw, 2][::st])).sum(); U = d['U']
    print('\n=====', route, '| window %.1f s | reference poses in window %d (median dt %.3f s)' % (t1-t0, inw.sum(), np.median(np.diff(T[inw, 0]))))
    print('path length: reference poses every row %.2f m, every 3rd %.2f, every 10th %.2f, every 30th %.2f ; odometry sum|ds| %.2f m' % (pl(1), pl(3), pl(10), pl(30), np.abs(U[:, 1]).sum()))
    t, x, y, p, V, dh, z, e = (d[k] for k in ('t', 'x', 'y', 'psi', 'V', 'dh', 'z', 'e')); N = len(z); dur = t[-1]-t[0]; v = pl(10)/dur
    print('s updates %d, mean interval %.3f s, mean speed %.2f cm/s, 30 cm = %.0f updates' % (N, dur/(N-1), 100*v, .3/v/(dur/(N-1))))
    print('residual: rms %.3f, mean %.3f, normalised rms %.2f ; share |dh/dpsi|<0.3: %.2f ; rms dh/dpsi %.2f' % (np.sqrt(np.mean(e*e)), e.mean(), np.sqrt(np.mean(z*z)), np.mean(np.abs(dh) < .3), np.sqrt(np.mean(dh*dh))))
    K = min(300, N//4); ac = np.array([np.mean(z[q:]*z[:-q]) for q in range(1, K+1)])/np.mean(z*z); l30 = int(round(.3/v/(dur/(N-1))))
    print('autocorrelation lag 1 / 10 / %d / 100: %.2f %.2f %.2f %.2f ; empirical kappa: 100 lags %.1f, %d lags %.1f' % (l30, ac[0], ac[9], ac[min(l30, K)-1], ac[99], 1+2*ac[:100].sum(), K, 1+2*ac.sum()))
    dd = np.hypot(x[:, None]-x[None], y[:, None]-y[None]); dpm = np.rad2deg(np.abs((p[:, None]-p[None]+np.pi) % (2*np.pi)-np.pi)); sd = np.sqrt(V); lag = np.abs(np.arange(N)[:, None]-np.arange(N)[None]); Jw = np.sum(dh**2/V); out = []
    for lab, w, Lx in PAR:
        Cm = w*np.exp(-dd/Lx-dpm/FS['Lpsi']); np.fill_diagonal(Cm, 1.); Jc = dh@np.linalg.solve(Cm*sd[:, None]*sd[None], dh); out.append(dict(route=route, basis=lab, kappa_100lags=(Cm*(lag <= 100)).sum()/N, N_eff=N*Jc/Jw, offset_bound_deg=np.rad2deg(1/np.sqrt(Jc))))
    O = pd.DataFrame(out); allrows += out; print(O.drop(columns='route').round(2).to_string(index=False)); print('white-noise offset bound %.3f deg' % np.rad2deg(1/np.sqrt(Jw)))
    def track(kap, meas=True):
        ARW = np.deg2rad(.08); P = np.diag([np.deg2rad(3)**2, np.deg2rad(.03)**2]); xi = 0; o = []
        for q in range(1, len(U)):
            dt = U[q, 0]-U[q-1, 0]; dpm_ = .5*(U[q, 2]+U[q-1, 2])*dt; F = np.array([[1, -dt], [0, 1]]); P = F@P@F.T+np.diag([ARW**2*dt+(.01*dpm_)**2, np.deg2rad(.0003)**2*dt])
            while xi < N and t[xi] <= U[q, 0]:
                if meas: Hm = np.array([dh[xi], 0.]); S_ = Hm@P@Hm+kap*V[xi]; Kg = P@Hm/S_; P = P-np.outer(Kg, Hm@P)
                o.append(P[0, 0]); xi += 1
        return np.rad2deg(np.sqrt(np.mean(o)))
    print('time-RMS heading sigma from a heading+gyro-bias covariance recursion with position known (draft Table I: proposed %.2f, DR %.2f deg)' % TAB[route]); print('  no s update: %.2f deg' % track(1, False))
    for kap, lab in zip([1, 8.76, 27, float(O.kappa_100lags.iloc[4]), float(1+2*ac[:100].sum())], ['white', 'draft 8.76', '27', 'fixed 12-28 path value', 'empirical 100-lag sum']): print('  kappa_s %5.1f (%s): %.2f deg' % (kap, lab, track(kap)))
pd.DataFrame(allrows).to_csv(RES/'s04_route_bounds.csv', index=False)
