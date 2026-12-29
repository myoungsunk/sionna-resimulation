"""Station sweep: variance of repeated s, noise model (A2), per-station 2psi fit, noise-limited heading bound (A1)."""
import sys, pathlib; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from common import *
m, sf, fits, tx, full = sweep_combos()
print('sweep_txn rows', len(tx), '| combos', len(full), '| with pose row', int(full.dx_m.notna().sum()), '| used (n>=15)', len(m), '| stations', m.station.nunique())
print('repeat sd of s: median %.4f, q10-q90 %.4f-%.4f' % (np.sqrt(m.s_var).median(), *np.sqrt(m.s_var).quantile([.1, .9])))
print('lag-1 correlation of repeats within a combo: median %.3f, q10 %.3f, q90 %.3f' % (m.r1.median(), *m.r1.quantile([.1, .9])))
print('odd-even transaction mean difference: median abs %.4f' % m.odd_minus_even.abs().median())
print('combo mean s vs s_PRIMARY of the pose table: median abs diff %.2e ; vs s_CURRENT %.4f' % ((m.s_mean-m.s_PRIMARY).abs().median(), (m.s_mean-m.s_CURRENT).abs().median()))
print('\nnoise model  var(s) = (3/8) eps^2 (1-s^2)^2 + 1.5 (1+s^2) sigma0^2 / S^2   (one port read twice, the other once), fitted to log variance')
for nm, (p, rm, R2) in fits.items():
    use = dict(zip(['eps only', 'sigma0 only', 'eps+sigma0 (A2)', 'eps+sigma0+const', 'const only'], [(1, 0, 0), (0, 1, 0), (1, 1, 0), (1, 1, 1), (0, 0, 1)]))[nm]; o = []; k = 0
    if use[0]: o.append('eps=%.4f (%.2f dB per reading)' % (np.sqrt(p[k]), np.sqrt(p[k])/.2303)); k += 1
    if use[1]: o.append('sigma0=%.1f dBm' % (10*np.log10(np.sqrt(p[k])))); k += 1
    if use[2]: o.append('const sd=%.4f' % np.sqrt(p[k]))
    print('  %-18s log-var RMSE %.3f  R2 %.3f  ' % (nm, rm, R2), '; '.join(o))
r = np.sqrt(m.s_var/m.v_pred); print('measured/predicted sd: median %.2f q10 %.2f q90 %.2f' % (r.median(), *r.quantile([.1, .9])))
print('\nper-station fit s0 + eta cos 2(psi - psi0)'); print(sf.round(3).to_string(index=False))
m['dbin'] = pd.cut(m.ad, [0, .45, 1.05, 1.65, 2.25, 3.5], include_lowest=True)
t = m.groupby('dbin', observed=True).agg(n=('s_var', 'size'), S_dbm=('S_dbm', 'median'), sd_s_emp=('s_var', lambda x: np.sqrt(np.median(x))), sd_s_pred=('v_pred', lambda x: np.sqrt(np.median(x))), eta=('eta', 'median'), fit_rmse=('resid', lambda x: np.sqrt(np.mean(x**2))))
t['share_noise_floor_term'] = m.groupby('dbin', observed=True).apply(lambda g: np.median(g.term2/g.v_pred)).values; print('\nby |dx|'); print(t.round(4).to_string())
for lab, cond in [('|sin 2D| >= 0.7', m.sin2D >= .7), ('0.3 <= |sin 2D| < 0.7', (m.sin2D >= .3) & (m.sin2D < .7))]:
    print('per-transaction noise bound (deg), median,', lab); print(m[cond].groupby('dbin', observed=True).agg(n=('bound_emp', 'size'), from_measured_sd=('bound_emp', 'median'), from_model_sd=('bound_mod', 'median')).round(2).to_string())
nad = m[m.ad < .2]; print('nadir station: combos %d, S %.1f dBm, repeat sd %.4f, bound (|sin 2D|>=0.7) %.2f deg' % (len(nad), nad.S_dbm.median(), np.sqrt(nad.s_var.median()), nad[nad.sin2D >= .7].bound_emp.median()))
print('model residual RMS overall %.4f ; median repeat sd %.4f ; standard error of a combo mean %.4f' % (np.sqrt(np.mean(m.resid**2)), np.sqrt(m.s_var.median()), np.median(np.sqrt(m.s_var/m.n))))
m.drop(columns=['raw_file', 'raw_sha256'], errors='ignore').to_csv(RES/'s01_sweep_combos.csv', index=False); sf.to_csv(RES/'s01_station_fits.csv', index=False)
