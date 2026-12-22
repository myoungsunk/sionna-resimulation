"""P5 audit part 2: heading error, thresholds, exclusions, H3, H4, repeat-sweep shape. Run from D:/SLAM_bot."""
import numpy as np, pandas as pd
R = 'research/pol_heading_causal_20261221/'
p = pd.read_csv(R+'P5/results/poses.csv'); L = pd.read_csv(R+'P5/results/l3_curves.csv', index_col=0); my = pd.read_csv(R+'audit/P5_scratch/my_decomp.csv'); con = pd.read_csv(R+'P5/results/contribution.csv')
G = L.index.to_numpy(); wrap = lambda x: (x+180) % 360-180; rng = np.random.default_rng(7)
def curve(st, ang): return np.interp(wrap(np.asarray(ang, float)), np.r_[G, 180.], np.r_[L[st].to_numpy(), L[st].iloc[0]])
# consistency of l3 curves with P0 s_L3, and a_deg
p['l3i'] = [curve(r.station, r.psi_deg).item() for r in p.itertuples()]; p['a_my'] = [((curve(r.station, r.psi_deg+.5)-curve(r.station, r.psi_deg-.5))).item() for r in p.itertuples()]
print('l3_curves vs s_L3: max', (p.l3i-p.s_L3).abs().max(), ' a_deg vs mine: max', (p.a_my-p.a_deg).abs().max(), 'median |a|', p.a_deg.abs().median())
def solve(st, v, psi, lim=90.):
    """my own: dense scan of the curve within +-lim, sign changes -> linear interpolation; else closest approach"""
    off = np.arange(-lim, lim+1e-9, .05); e = curve(st, psi+off)-v; i = np.flatnonzero(e[:-1]*e[1:] <= 0)
    if len(i):
        z = off[i]+.05*e[i]/(e[i]-e[i+1]+1e-300); return z[np.argmin(abs(z))], len(i)
    return off[np.argmin(abs(e))], 0
for lim in (90., 180., 45.):
    w = [solve(r.station, r.s_L6, r.psi_deg, lim) for r in p.itertuples()]; p[f'e{int(lim)}'] = [x[0] for x in w]; p[f'n{int(lim)}'] = [x[1] for x in w]
print('own vs P5 eps_exact_L6: max diff', (p.e90-p.eps_exact_L6).abs().max(), ' median diff', (p.e90-p.eps_exact_L6).abs().median(), ' no-root mine', (p.n90 == 0).sum(), 'P5', (p.n_root_L6 == 0).sum())
print('no-root by split', p[p.n_root_L6 == 0].split.value_counts().to_dict(), ' by zone', p[p.n_root_L6 == 0].zone.value_counts().to_dict())
blocks = lambda x: list(x.groupby('physical_block').indices.values())
def bs(x, f, n=2000):
    g = blocks(x); q = [f(x.iloc[np.concatenate([g[i] for i in rng.integers(0, len(g), len(g))])]) for _ in range(n)]; return f(x), *np.nanquantile(q, [.025, .975])
med = lambda c: (lambda x: x[c].abs().median())
fmt = lambda t: f'{t[0]:.2f} [{t[1]:.2f}, {t[2]:.2f}]'
p['ae'] = p.eps_exact_L6.abs()
print('\n== band medians (P5 a_rel, thresholds .35/.70), block bootstrap ==')
for nm, x in (('low', p[p.a_rel < .35]), ('mid', p[(p.a_rel >= .35) & (p.a_rel < .7)]), ('high', p[p.a_rel >= .7]), ('all', p), ('high test', p[(p.a_rel >= .7) & (p.split == 'test')]), ('high trainval', p[(p.a_rel >= .7) & (p.split != 'test')]), ('high squeeze', p[(p.a_rel >= .7) & p.fp_squeeze]), ('high no_squeeze', p[(p.a_rel >= .7) & ~p.fp_squeeze])):
    print(f'  {nm:16s} n {len(x):3d} blocks {x.physical_block.nunique():2d} med|eps| {fmt(bs(x, med("ae")))} >5deg {np.mean(x.ae > 5):.2f} P90 {x.ae.quantile(.9):.1f} | excl no-root med {x[x.n_root_L6 > 0].ae.median():.2f} (n {int((x.n_root_L6 > 0).sum())}) | +-180 search med {x.e180.abs().median():.2f} | +-45 med {x.e45.abs().median():.2f} | med|s err| {(x.s_L6-x.s_L3).abs().median():.3f} | lin med {(x.eps_lin_L6).abs().median():.2f}')
# pose-level naive CI for comparison (to confirm reported CI is block-level)
x = p[p.a_rel >= .7]; q = [np.median(x.ae.to_numpy()[rng.integers(0, len(x), len(x))]) for _ in range(2000)]; print('  high: pose-level bootstrap CI', np.quantile(q, [.025, .975]).round(2), '(P5 reports [4.3, 6.7])')
print('\n== (e1) threshold sensitivity. ratio = med|eps| low / med|eps| high; spread_own ratio ==')
def ratio(col, lo, hi): return lambda x: x[x.a_rel < lo][col].abs().median()/x[x.a_rel >= hi][col].abs().median()
for lo in (.25, .30, .35, .40, .45, .50):
    for sn, x in (('all', p), ('test', p[p.split == 'test'])):
        print(f'  low<{lo:.2f} high>=0.70 {sn:5s}: n_low {int((x.a_rel < lo).sum()):3d} med|eps| low {x[x.a_rel < lo].ae.median():5.2f}  eps ratio {fmt(bs(x, ratio("ae", lo, .7), 1000))}  noise-spread ratio {fmt(bs(x, ratio("spread_own", lo, .7), 1000))}  |lin-exact| P90 above th (has root) {(x.eps_lin_L6-x.eps_exact_L6).abs()[(x.a_rel >= lo) & (x.n_root_L6 > 0)].quantile(.9):.2f}  lin med above th {x[x.a_rel >= lo].eps_lin_L6.abs().median():.2f}')
for hi in (.5, .6, .7, .8, .9):
    for sn, x in (('all', p), ('test', p[p.split == 'test']), ('no_sq', p[~p.fp_squeeze])):
        k = x[x.a_rel >= hi]; print(f'  high>={hi:.1f} {sn:5s}: n {len(k):3d} med|eps| {fmt(bs(k, med("ae"), 1000))} >5: {np.mean(k.ae > 5):.2f}')
# original reference: max slope of the curve instead of 99th percentile
amax = {s: np.abs(np.diff(np.r_[L[s].to_numpy(), L[s].iloc[0]])).max()/.25 for s in L.columns}; a99 = {s: np.quantile(np.abs(np.diff(np.r_[L[s].to_numpy(), L[s].iloc[0]]))/.25, .99) for s in L.columns}
rat = pd.Series({s: amax[s]/a99[s] for s in L.columns}); print('\n  max/p99 slope ratio: stations >1.5:', int((rat > 1.5).sum()), rat[rat > 1.5].round(2).to_dict())
print('  a_rel reproduce (p99):', (p.a_deg.abs()/p.station.map(a99)-p.a_rel).abs().max())
p['a_rel_max'] = p.a_deg.abs()/p.station.map(amax)
for nm, x in (('all', p), ('test', p[p.split == 'test'])):
    print(f'  with MAX-slope reference {nm}: high n {int((x.a_rel_max >= .7).sum())} med {x[x.a_rel_max >= .7].ae.median():.2f}; low(<.35) n {int((x.a_rel_max < .35).sum())} med {x[x.a_rel_max < .35].ae.median():.2f}')
# absolute sensitivity alternative (no per-station normalisation)
for q_ in (.5, .7):
    t = p.a_deg.abs().quantile(q_); x = p[p.a_deg.abs() >= t]; print(f'  absolute |a| >= {t:.4f}/deg (top {100*(1-q_):.0f}%): n {len(x)} med|eps| {fmt(bs(x, med("ae"), 1000))}')
print('\n== noise floor ==')
x = p[p.a_rel >= .7]; print('  high band: median sd/sqrt(n)/|a| deg', (x.sd/np.sqrt(x.n_txn)/x.a_deg.abs()).median(), ' median single-txn spread_own', x.spread_own.median(), ' L5-read med', x.eps_exact_L5.abs().median(), ' all L5-read', p.eps_exact_L5.abs().median())
print('  txn sd median low/high:', p[p.a_rel < .35].sd.median(), p[p.a_rel >= .7].sd.median())
print('\n== station comparison: -dpsi0 vs median eps ==')
sh = pd.read_csv(R+'P5/results/station_heading.csv'); print('  corr', np.corrcoef(sh.eps_phase, sh.eps_exact_med)[0, 1], 'median |diff|', (sh.eps_phase-sh.eps_exact_med).abs().median(), 'stable', (sh.eps_phase-sh.eps_exact_med).abs()[sh.unstable == 0].median(), 'n stable', int((sh.unstable == 0).sum()), 'median IQR', sh.eps_exact_iqr.median())
print('\n== H4 spatial ==')
BL = my.groupby('block')[['dx', 'db', 'deta', 'dpsi0', 'du_rms']].mean().sort_values('dx'); un = my.groupby('block').unstable.max().loc[BL.index]
print('  blocks dx:', BL.dx.round(2).tolist())
for c in ('db', 'deta', 'dpsi0'):
    v = BL[c].to_numpy(); mo = lambda a: np.mean((a[1:]-a.mean())*(a[:-1]-a.mean()))/a.var(); o = mo(v); pn = np.array([mo(rng.permutation(v)) for _ in range(20000)])
    absr = np.polyfit(np.abs(BL.dx), v, 2); res = v-np.polyval(absr, np.abs(BL.dx)); o2 = mo(res); pn2 = np.array([mo(rng.permutation(res)) for _ in range(20000)])
    vs = v[(un == 0).to_numpy()]; os_ = mo(vs); pn3 = np.array([mo(rng.permutation(vs)) for _ in range(20000)])
    Lf, Rt = BL[BL.dx < -.2], BL[BL.dx > .2]; sg = -1 if c == 'dpsi0' else 1
    print(f'  {c}: lag-1 {o:.3f} perm p {(1+(pn >= o).sum())/20001:.4f} | Pearson neighbours {np.corrcoef(v[1:], v[:-1])[0, 1]:.3f} | after removing quadratic in |dx|: {o2:.3f} p {(1+(pn2 >= o2).sum())/20001:.3f} | psi0-stable blocks only (n {len(vs)}): {os_:.3f} p {(1+(pn3 >= os_).sum())/20001:.3f} | mean left {Lf[c].mean():.3f} right {Rt[c].mean():.3f} nL {len(Lf)} nR {len(Rt)}')
    g = np.linspace(.32, 3.0, 28); f = lambda a, b: np.mean(np.interp(g, np.abs(a.dx.to_numpy()), a[c].to_numpy())-sg*np.interp(g, np.abs(b.dx.to_numpy())[::-1], b[c].to_numpy()[::-1]))
    bb = []
    for _ in range(4000):
        a = Rt.iloc[np.unique(rng.integers(0, len(Rt), len(Rt)))]; b = Lf.iloc[np.unique(rng.integers(0, len(Lf), len(Lf)))]; bb.append(f(a, b))
    print(f'     mirror-break (R - sg*L) {f(Rt, Lf):.3f} CI {np.quantile(bb, [.025, .975]).round(3)} ; simple paired sign-flip not done')
print('\n== repeat sweeps: is shape residual du reproducible? ==')
m = pd.read_csv(R+'P5/results/poses.csv')
def du_of(z):
    psi = np.radians(z.psi_deg.to_numpy()); X = np.column_stack([np.ones(len(z)), np.cos(2*psi), np.sin(2*psi)]); e = (z.s_L6-z.s_L5).to_numpy(); return e-X@np.linalg.lstsq(X, e, rcond=None)[0]   # du = residual of the difference (linear, identical to u_T-u_R)
for b, zz in m.groupby('physical_block'):
    st = zz.station.unique()
    if len(st) != 2: continue
    z1, z2 = (zz[zz.station == s].sort_values('psi_deg') for s in st); d1, d2 = du_of(z1), du_of(z2); a1, a2 = z1.psi_deg.to_numpy(), z2.psi_deg.to_numpy()
    j = [np.argmin(np.abs(wrap(a2-a))) for a in a1]; ok = np.abs(wrap(a2[j]-a1)) < 4
    print(f'  {b}: {st[0][3:]} vs {st[1][3:]} matched {ok.sum()} poses, corr(du) {np.corrcoef(d1[ok], d2[j][ok])[0, 1]:.2f}, rms du {np.sqrt(np.mean(d1**2)):.3f}/{np.sqrt(np.mean(d2**2)):.3f}, rms diff {np.sqrt(np.mean((d1[ok]-d2[j][ok])**2)):.3f}')
print('\n== Mid squeeze claim ==')
print(con[(con.stage == 'L5_L6') & con.subset.isin(['Mid_squeeze', 'Mid_no_squeeze', 'squeeze', 'no_squeeze']) & con.measure.isin(['shap_psi0', 'shap_u'])].round(3).to_string())
print(con[(con.stage.isin(['L3_L6', 'L5_L6dB'])) & (con.subset == 'all') & con.measure.str.startswith('shap')].round(3).to_string())
yp = pd.read_csv('artifacts/AWPL_STATION_SWEEP_EQ5_20261209_git/research/awpl_station_sweep_eq5_20261209/data/station_sweep_points.csv'); print('\nyaw_source counts', yp.yaw_source.value_counts().to_dict())
