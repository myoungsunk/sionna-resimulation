"""Station sweep: eps vs power, harmonic content, residual correlation, campaign repeatability, single-transaction inversion vs bounds."""
import sys, pathlib; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from common import *
m, sf, fits, tx, full = sweep_combos()
m['eps_hat'] = np.sqrt(m.s_var/((3/8)*(1-m.s_mean**2)**2)); m['Pweak'] = np.minimum(m.meas_A_dbm, m.meas_B_dbm)
print('1) eps from the variance of s (proportional-error form), by total first-path power'); print(m.groupby(pd.cut(m.S_dbm, [-110, -95, -90, -85, -80, -75, -70, -65, -55]), observed=True).agg(n=('eps_hat', 'size'), eps_med=('eps_hat', 'median'), q25=('eps_hat', lambda x: x.quantile(.25)), q75=('eps_hat', lambda x: x.quantile(.75))).round(3).to_string())
print('by weaker-port power'); print(m.groupby(pd.cut(m.Pweak, [-110, -100, -95, -90, -85, -80, -70, -60]), observed=True).agg(n=('eps_hat', 'size'), eps_med=('eps_hat', 'median')).round(3).to_string())
hp = m[m.S_dbm > -80]; print('by |s|, S > -80 dBm'); print(hp.groupby(pd.cut(hp.s_mean.abs(), [0, .3, .6, .8, .9, .95, 1.], include_lowest=True), observed=True).agg(n=('eps_hat', 'size'), eps_med=('eps_hat', 'median'), sd_s=('s_var', lambda x: np.sqrt(x.median()))).round(3).to_string())
def design(ps, K): return np.column_stack([np.ones_like(ps)]+[f(k*ps) for k in K for f in (np.cos, np.sin)])
sets = {'2psi (Eq. 4)': [2], '1+2': [1, 2], '2+4': [2, 4], '1+2+3': [1, 2, 3], '1+2+3+4': [1, 2, 3, 4]}; rec, amp = [], []
for st, g in m.groupby('station'):
    ps = np.deg2rad(g.psi_deg.values); y = g.s_mean.values
    for nm, K in sets.items():
        Ad = design(ps, K); c = np.linalg.lstsq(Ad, y, rcond=None)[0]; r = y-Ad@c; loo = r/(1-np.diag(Ad@np.linalg.pinv(Ad))); rec.append(dict(zone=g.zone.iloc[0], model=nm, sse_in=(r**2).sum(), sse_loo=(loo**2).sum(), n=len(y)))
    c = np.linalg.lstsq(design(ps, [1, 2, 3, 4]), y, rcond=None)[0]; amp.append(dict(station=st, dx=g.dx_m.iloc[0], a1=np.hypot(c[1], c[2]), a2=np.hypot(c[3], c[4]), a3=np.hypot(c[5], c[6]), a4=np.hypot(c[7], c[8])))
t = pd.DataFrame(rec).groupby(['zone', 'model'], observed=True)[['sse_in', 'sse_loo', 'n']].sum(); t['rmse_in'] = np.sqrt(t.sse_in/t.n); t['rmse_loo'] = np.sqrt(t.sse_loo/t.n)
print('\n2) residual RMS of s vs harmonic set (in-sample, leave-one-heading-out)'); print(t[['rmse_in', 'rmse_loo']].unstack(0).round(3).to_string()); print(pd.DataFrame(amp).sort_values('dx').round(3).to_string(index=False))
m = m.sort_values(['station', 'psi_deg'])
def circ(g, l): r = g.resid.values; return np.corrcoef(r, np.roll(r, l))[0, 1] if len(r) >= 30 else np.nan
print('\n3) residual autocorrelation along heading (10-deg steps), median over stations:', {l*10: round(float(np.nanmedian([circ(g, l) for _, g in m.groupby('station')])), 3) for l in (1, 2, 3, 4, 6, 9)})
piv = m.pivot_table(index='nominal_deg', columns='dx_m', values='resid'); xs = np.array(piv.columns); out = []
for i in range(len(xs)):
    for j in range(i+1, len(xs)):
        a, b = piv.iloc[:, i], piv.iloc[:, j]; ok = a.notna() & b.notna()
        if ok.sum() >= 25: out.append((abs(xs[j]-xs[i]), np.corrcoef(a[ok], b[ok])[0, 1], min(abs(xs[i]), abs(xs[j]))))
C = pd.DataFrame(out, columns=['sep', 'r', 'minabs']); print('residual correlation between stations, same nominal heading'); print(C.groupby(pd.cut(C.sep, [0, .1, .45, .75, 1.05, 1.5, 2.5, 7]), observed=True).agg(n=('r', 'size'), r_med=('r', 'median'), r_mean=('r', 'mean')).round(3).to_string())
adj = C[(C.sep > .2) & (C.sep < .4)]; print('adjacent (~0.3 m): mean r %.3f (near |dx|<1.5: %.3f, far: %.3f) -> L = -0.3/ln r = %.3f m' % (adj.r.mean(), adj[adj.minabs < 1.5].r.mean(), adj[adj.minabs >= 1.5].r.mean(), -.3/np.log(adj.r.mean())))
pv = m.pivot_table(index='nominal_deg', columns='dx_m', values='s_mean')
for i in range(len(xs)):
    for j in range(i+1, len(xs)):
        if abs(xs[j]-xs[i]) < .1: d = (pv.iloc[:, i]-pv.iloc[:, j]).dropna(); print('  repeat campaign, dx %.3f vs %.3f: rms difference of mean s %.3f (%d headings)' % (xs[i], xs[j], np.sqrt((d**2).mean()), len(d)))
sfi = sf.set_index('station'); t2 = tx.merge(m[['station', 'rf_dir', 'psi_deg', 'zone', 'sin2D', 's_var', 'resid', 'eta']], left_on=['new_name', 'rf_dir'], right_on=['station', 'rf_dir'])
s0 = t2.station.map(sfi.s0).values; eta = t2.station.map(sfi.eta).values; p0 = np.deg2rad(t2.station.map(sfi.psi0).values); D = np.angle(np.exp(1j*2*(np.deg2rad(t2.psi_deg.values)-p0)))
r = (t2.s_fp.values-s0)/eta; t2['err'] = np.rad2deg((np.sign(D)*np.arccos(np.clip(r, -1, 1))-D)/2); t2['clipped_flag'] = np.abs(r) >= 1; rows = []
for z, g in t2[t2.sin2D >= .7].groupby('zone', observed=True):
    sens = 2*g.eta*g.sin2D; rows.append(dict(zone=z, n=len(g), rmse_inversion=np.sqrt((g.err**2).mean()), bias_part=np.sqrt((g.groupby(['station', 'rf_dir']).err.mean()**2).mean()), bound_noise=np.rad2deg(np.sqrt(np.mean(g.s_var/sens**2))), bound_noise_plus_mismatch=np.rad2deg(np.sqrt(np.mean((g.s_var+g.resid**2)/sens**2))), clipped=g.clipped_flag.mean()))
print('\n4) single-transaction heading error by same-branch inversion of Eq. (4), |sin 2D| >= 0.7 (deg)'); print(pd.DataFrame(rows).round(2).to_string(index=False))
sig = m.groupby('zone', observed=True).resid.apply(lambda x: np.sqrt((x**2).mean())); rows = []
for z, g in m.groupby('zone', observed=True):
    s2 = (2*g.eta*g.sin2D)**2; rows.append(dict(zone=z, avg_noise=np.rad2deg(1/np.sqrt(np.mean(s2/g.s_var))), avg_noise_plus_mismatch=np.rad2deg(1/np.sqrt(np.mean(s2/(g.s_var+sig[z]**2)))), sd_mismatch=sig[z], sd_noise=np.sqrt(g.s_var.median())))
print('heading-averaged bound 1/sqrt(E[J]) per transaction (deg)'); print(pd.DataFrame(rows).round(3).to_string(index=False))
m['u'] = 1-(m.s_mean-m.resid).clip(-1, 1)**2
z = m.groupby('zone', observed=True).apply(lambda g: pd.Series(dict(rms_resid=np.sqrt((g.resid**2).mean()), mean_1_minus_s2=g.u.mean(), K_eff=g.u.mean()/(g.resid**2).mean(), K_eff_dB=10*np.log10(g.u.mean()/(g.resid**2).mean()), floor_deg=np.rad2deg(.5/np.sqrt(g.u.mean()/(g.resid**2).mean())))))
print('\n5) residual vs (1-s^2): effective K per zone'); print(m.groupby(['zone', pd.cut(m.u, [0, .2, .4, .6, .8, 1.], include_lowest=True)], observed=True).resid.apply(lambda v: np.sqrt((v**2).mean())).unstack(0).round(3).to_string()); print(z.round(3).to_string()); z.to_csv(RES/'s02_effective_K.csv')
