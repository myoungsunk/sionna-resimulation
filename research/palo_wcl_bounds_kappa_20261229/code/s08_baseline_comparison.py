"""Two-antenna phase-difference baseline vs dual-LP under the same unresolved-multipath model: closed forms, Monte Carlo, correction factors."""
import sys, pathlib; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from common import *
rng = np.random.default_rng(5); n = 200000; cn = lambda K, sh: (rng.standard_normal(sh)+1j*rng.standard_normal(sh))*np.sqrt(1/(4*K))
def dual(K, eta, dl):
    s0 = eta*np.cos(2*dl); a = np.sqrt(np.array([(1+s0)/2, (1-s0)/2])); P = np.abs(a+cn(K, (n, 2)))**2; s = (P[:, 0]-P[:, 1])/P.sum(1)
    return np.rad2deg(np.sqrt(np.mean((.5*np.arccos(np.clip(s/eta, -1, 1))-dl)**2))), np.rad2deg(np.sqrt((1-s0**2)/K)/(2*eta*abs(np.sin(2*dl))))
def base(K, sth, beta, g):
    k = np.pi*sth; m = cn(K, (n, 2)); z = (np.sqrt(g)+m[:, 0])*np.conj(np.sqrt(g)+m[:, 1])*np.exp(1j*k*np.cos(beta))
    return np.rad2deg(np.sqrt(np.mean((np.arccos(np.clip(np.angle(z)/k, -1, 1))-beta)**2))), np.rad2deg(np.sqrt(1/(2*K*g))/(k*abs(np.sin(beta))))
print('best orientation, ideal ports, matched LP baseline: ratio baseline/dual-LP = sqrt(2)/((2 pi L/lambda) sin theta)')
for Lw in (.5, 1.):
    sth = np.sqrt(2)/(2*np.pi*Lw); print('  L = %.1f lambda: sin(theta*) = %.3f, theta* = %.1f deg, d* = %.2f m (H = %.3f m)' % (Lw, sth, np.rad2deg(np.arcsin(sth)), H*np.tan(np.arcsin(sth)), H))
rows = []
for K in (10, 30, 100):
    dlp = dual(K, 1., np.pi/4)[0]
    for d in (.2, .4, .8, 1.2, 2., 3.): sth = d/np.hypot(d, H); bm, bf = base(K, sth, np.pi/2, 1.); rows.append(dict(K=K, d_m=d, dual_MC=dlp, dual_formula=np.rad2deg(.5/np.sqrt(K)), base_MC=bm, base_formula=bf, ratio_MC=bm/dlp))
print(pd.DataFrame(rows).round(2).to_string(index=False))
print('\nCHECK dual-LP with finite contrast: sqrt((1-s^2)/K)/(2 eta |sin 2D|)   [MC, formula] deg')
for K, eta, dl in [(30, 1., 45), (30, .9, 45), (30, .7, 45), (30, .9, 25), (30, .7, 25), (30, .7, 65), (100, .7, 30)]: print('  K=%d eta=%.1f D=%d : %.2f  %.2f' % (K, eta, dl, *dual(K, eta, np.deg2rad(dl))))
print('CHECK baseline: 1/(sqrt(2 K g) pi sin(theta) |sin beta|), g = LoS power per antenna / S   [MC, formula] deg')
for K, d, b, g in [(30, 1., 90, 1.), (30, 1., 90, .5), (30, 1., 50, .5), (30, 2., 50, .5), (100, .5, 90, .5), (100, 2., 30, .5)]: print('  K=%d d=%.1f beta=%d g=%.1f : %.2f  %.2f' % (K, d, b, g, *base(K, d/np.hypot(d, H), np.deg2rad(b), g)))
dl_avg = lambda K, eta: 1/(2*np.sqrt(K*(1-np.sqrt(1-eta**2)))); bl_avg = lambda K, sth, g: np.sqrt(2)/(np.sqrt(2*K*g)*np.pi*sth)
print('heading-averaged dual-LP: 1/(2 sqrt(K (1 - sqrt(1-eta^2)))) ; factor vs eta=1: eta 0.9 -> %.3f, eta 0.7 -> %.3f' % (dl_avg(1, .9)/dl_avg(1, 1.), dl_avg(1, .7)/dl_avg(1, 1.)))
Z = pd.read_csv(RES/'s02_effective_K.csv'); zc = [.25, 1., 1.95, 2.8]; et = sweep_combos()[0].groupby('zone', observed=True).eta.median().values.tolist(); rows = []
for (_, z), d, eta in zip(Z.iterrows(), zc, et):
    K = z.K_eff; sth = d/np.hypot(d, H); rows.append(dict(zone=z.zone, d_m=d, K_dB=z.K_eff_dB, eta=eta, DL_avg=np.rad2deg(dl_avg(K, eta)), BL_avg_circular=np.rad2deg(bl_avg(K, sth, .5)), DL_avg_pos10cm=np.rad2deg(np.hypot(dl_avg(K, eta), .293*.10)), BL_avg_pos10cm=np.rad2deg(np.hypot(bl_avg(K, sth, .5), .10/d))))
T = pd.DataFrame(rows); print('\nper zone with the effective K of this corridor (deg)'); print(T.round(1).to_string(index=False)); T.to_csv(RES/'s08_baseline_zones.csv', index=False)
dd = np.linspace(.1, 3.2, 621); Kd = np.interp(dd, zc, Z.K_eff.values); ed = np.interp(dd, zc, et); st = dd/np.hypot(dd, H); DLb = .5/np.sqrt(Kd); DLa = dl_avg(Kd, ed)
def cross(a, b): i = np.flatnonzero(a < b); return dd[i[-1]] if len(i) else np.nan
print('dual-LP better than the baseline out to d (m):')
for lab, a, b in [('best heading, ideal ports vs matched LP', DLb, 1/(np.sqrt(2*Kd)*np.pi*st)), ('+ measured eta', DLb/ed, 1/(np.sqrt(2*Kd)*np.pi*st)), ('+ circular baseline element', DLb/ed, 1/(np.sqrt(Kd)*np.pi*st)), ('heading-averaged, measured eta, circular baseline', DLa, bl_avg(Kd, st, .5)), ('  + position error 5 cm', np.hypot(DLa, .293*.05), np.hypot(bl_avg(Kd, st, .5), .05/dd)), ('  + position error 10 cm', np.hypot(DLa, .293*.10), np.hypot(bl_avg(Kd, st, .5), .10/dd))]: print('  %-52s %.2f' % (lab, cross(a, b)))
