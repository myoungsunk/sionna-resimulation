"""Spatial correlation of the model residual at and below 30 cm: station sweep vs seven drives; kappa_s cases for Loop."""
import sys, pathlib; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from common import *
m, sf, fits, tx, full = sweep_combos(); piv = m.pivot_table(index='nominal_deg', columns='dx_m', values='resid'); xs = np.array(piv.columns); o = []
for i in range(len(xs)):
    for j in range(i+1, len(xs)):
        a, b = piv.iloc[:, i], piv.iloc[:, j]; ok = a.notna() & b.notna()
        if ok.sum() >= 25: o.append((abs(xs[j]-xs[i]), np.corrcoef(a[ok], b[ok])[0, 1]))
C = pd.DataFrame(o, columns=['sep', 'r']); print('SWEEP: residual correlation between stations, same nominal heading')
for lo, hi, lab in [(.25, .36, '0.3 m (adjacent)'), (.55, .66, '0.6 m'), (.85, .96, '0.9 m'), (1.15, 1.26, '1.2 m')]:
    q = C[(C.sep >= lo) & (C.sep < hi)]; zz = np.arctanh(q.r); print('  %-18s pairs %2d  mean r %.3f  (min %.2f max %.2f)  z-pooled %.3f +- %.3f' % (lab, len(q), q.r.mean(), q.r.min(), q.r.max(), np.tanh(zz.mean()), zz.std(ddof=1)/np.sqrt(len(q))))
r30_sw = C[(C.sep >= .25) & (C.sep < .36)].r.mean()
LW = tuple(CFG['filter']['routes']['Loop']['window_s'])
DR = {'Loop (manuscript window)': load_r30('b_loop3_rf', LW), 'B': load_r30('B_box'), 'b_seam055': load_r30('b_seam055_rf'), 'c2orig': load_r30('c2orig_rf'), 'c2a': load_r30('c2a_rf'), 'c2s': load_r30('c2s_rf'), 'c2t': load_r30('c2t_rf')}
SB = [(0, .01), (.01, .03), (.03, .07), (.07, .13), (.13, .2), (.25, .35), (.55, .65), (.85, .95)]; rows = []; tot = np.zeros((len(SB), 2)); tv = [0, 0]
for n, d in DR.items():
    z = d['z']; N = len(z); v = np.mean(z*z); S = np.zeros(len(SB)); Cn = np.zeros(len(SB)); x, y, p = d['x'], d['y'], d['psi']
    for k in range(1, min(600, N-1)+1):
        dd = np.hypot(x[k:]-x[:-k], y[k:]-y[:-k]); dp = np.rad2deg(np.abs((p[k:]-p[:-k]+np.pi) % (2*np.pi)-np.pi)); pr = z[k:]*z[:-k]; g = dp < 5
        for b, (lo, hi) in enumerate(SB): q = g & (dd >= lo) & (dd < hi); S[b] += pr[q].sum(); Cn[b] += q.sum()
    r = S/np.maximum(Cn, 1)/v; tot[:, 0] += S; tot[:, 1] += Cn; tv[0] += v*N; tv[1] += N
    rows.append(dict(drive=n, n=N, path_m=path_len(d), v_cm_s=100*path_len(d)/(d['t'][-1]-d['t'][0]), rms_z=np.sqrt(v), **{'r@%.2f' % (.5*(lo+hi)): (r[b] if Cn[b] >= 300 else np.nan) for b, (lo, hi) in enumerate(SB)}))
pooled = tot[:, 0]/np.maximum(tot[:, 1], 1)/(tv[0]/tv[1]); T = pd.DataFrame(rows)
print('\nDRIVES: correlation of z = (s - h_s)/sqrt(V_s) vs travelled separation, heading change < 5 deg'); print(T.round(2).to_string(index=False)); print('pooled:', {'%.2f' % (.5*(lo+hi)): round(float(pooled[b]), 3) for b, (lo, hi) in enumerate(SB)})
T.to_csv(RES/'s03_drive_correlation.csv', index=False); r30_dr, r0_dr = float(pooled[5]), float(pooled[1])
cases = [('sweep r30, w=1', r30_sw, 1.), ('sweep r30, w=0.80', r30_sw, FS['w']), ('drives r30, w=1', r30_dr, 1.), ('drives r30, w=short-range drive value', r30_dr, r0_dr), ('fixed 2026-12-28', FS['w']*np.exp(-.3/FS['Lx']), FS['w'])]
par = [(lab, w, -.3/np.log(r/w)) for lab, r, w in cases]; print('\n30-cm anchored correlation length L = -0.3/ln(r30/w)')
for (lab, r, w), (_, _, L) in zip(cases, par): print('  %-40s r30 %.3f  w %.3f  L %.3f m' % (lab, r, w, L))
L_ = DR['Loop (manuscript window)']; x, y, p, V, dh = L_['x'], L_['y'], L_['psi'], L_['V'], L_['dh']; N = len(x); z = L_['z']
dd = np.hypot(x[:, None]-x[None], y[:, None]-y[None]); dp = np.rad2deg(np.abs((p[:, None]-p[None]+np.pi) % (2*np.pi)-np.pi)); sd = np.sqrt(V); lag = np.abs(np.arange(N)[:, None]-np.arange(N)[None])
ac = np.array([np.mean(z[k:]*z[:-k]) for k in range(1, 301)])/np.mean(z*z)
print('\nLOOP: N=%d ; residual autocorrelation lag 1/10/49/100: %.2f %.2f %.2f %.2f ; empirical kappa 1+2 sum rho: 100 lags %.1f, 300 lags %.1f' % (N, ac[0], ac[9], ac[48], ac[99], 1+2*ac[:100].sum(), 1+2*ac[:300].sum()))
Jw = np.sum(dh**2/V); out = []
for lab, w, Lx in par:
    Cm = w*np.exp(-dd/Lx-dp/FS['Lpsi']); np.fill_diagonal(Cm, 1.); Jc = dh@np.linalg.solve(Cm*sd[:, None]*sd[None], dh)
    out.append(dict(case=lab, kappa_100lags=(Cm*(lag <= 100)).sum()/N, kappa_all_pairs=Cm.sum()/N, N_eff=N*Jc/Jw, offset_bound_deg=np.rad2deg(1/np.sqrt(Jc))))
print(pd.DataFrame(out).round(2).to_string(index=False)); print('white-noise offset bound %.3f deg ; share of updates with |dh/dpsi|<0.3: %.2f' % (np.rad2deg(1/np.sqrt(Jw)), np.mean(np.abs(dh) < .3)))
