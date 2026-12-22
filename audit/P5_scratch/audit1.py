"""P5 audit, independent recompute. Run from D:/SLAM_bot: python -B audit1.py"""
import itertools, numpy as np, pandas as pd
R = 'research/pol_heading_causal_20261221/'
p0 = pd.read_csv(R+'P0/runs/pose_levels/pose_levels_899.csv')
p5 = pd.read_csv(R+'P5/results/poses.csv')
dec = pd.read_csv(R+'P5/results/decomposition.csv')
con = pd.read_csv(R+'P5/results/contribution.csv')
key = ['station', 'rf_dir']
rms = lambda v: float(np.sqrt(np.mean(np.square(v))))

print('=== (b) L6 mW from raw probes ===')
raw = pd.read_csv('meas_ffd_ekf_results/phase1_inputs/bc2/station_sweep/DATA_FUSION_20261206/rf_probes_r5.csv', encoding='utf-8-sig')
raw = raw[(raw.probe != 'POLL') & (raw.txn_ok == 1)].copy()
raw['mw'] = 10.0**(raw.fp_dbm/10)
rows = []
for (st, rd), g in raw.groupby(['new_name', 'rf_dir']):
    smw, sdb = [], []
    for t, h in g.groupby('txn'):
        A, B = h[h.route == 'A'], h[h.route == 'B']
        if len(A) == 0 or len(B) == 0: continue
        a, b = A.mw.mean(), B.mw.mean(); smw.append((a-b)/(a+b))
        D = A.fp_dbm.mean()-B.fp_dbm.mean(); sdb.append(np.tanh(D*np.log(10)/20))
    rows.append((st, rd, np.mean(smw), np.mean(sdb), len(smw), np.std(smw, ddof=1)))
mine = pd.DataFrame(rows, columns=['station', 'rf_dir', 'mw', 'db', 'n', 'sd'])
m = p0.merge(mine, on=key, how='left').merge(p5[key+['s_L6', 's_L6_dB', 'n_txn', 'sd', 's_L3', 's_L5']], on=key, suffixes=('', '_p5'))
print('poses', len(m), 'missing', m.mw.isna().sum(), 'route values', sorted(raw.route.unique()), 'probe', sorted(raw.probe.unique()))
print('max|my mW - P5 s_L6|', (m.mw-m.s_L6_p5).abs().max(), ' max|my dB - P0 s_L6|', (m.db-m.s_L6).abs().max(), ' max|P5 dB - P0|', (m.s_L6_dB-m.s_L6).abs().max())
print('P5 L3/L5 equal P0:', (m.s_L3_p5-m.s_L3).abs().max(), (m.s_L5_p5-m.s_L5).abs().max(), ' n_txn diff', (m.n-m.n_txn).abs().max(), ' sd diff', (m.sd-m.sd_p5).abs().max())
print('RMS mW-dB pose mean', rms(m.mw-m.db), 'max', (m.mw-m.db).abs().max())
for nm, a, b in (('L3-L4', m.s_L3, m.s_L4), ('L4-L5', m.s_L4, m.s_L5), ('L5-L6 mW', m.s_L5, m.mw), ('L5-L6 dB', m.s_L5, m.db), ('L3-L6 mW', m.s_L3, m.mw), ('L3-L6 dB', m.s_L3, m.db)):
    print(f'  {nm}: RMS {rms(a-b):.4f} max {np.abs(a-b).max():.7f}')
print('split poses', p0.split.value_counts().to_dict(), 'sweeps', p0.groupby('split').station.nunique().to_dict(), 'blocks', p0.groupby('split').physical_block.nunique().to_dict(), 'total blocks', p0.physical_block.nunique())
print('blocks spanning splits:', (p0.groupby('physical_block').split.nunique() > 1).sum())

print('\n=== (c) decomposition, own implementation ===')
m['s6'] = m.mw; COMP = ['b', 'eta', 'psi0', 'u']
def decomp(z, rc, tc):
    psi = np.radians(z.psi_deg.to_numpy()); X = np.column_stack([np.ones(len(z)), np.cos(2*psi), np.sin(2*psi)])
    out = {}
    for nm, c in (('R', rc), ('T', tc)):
        y = z[c].to_numpy(); co = np.linalg.solve(X.T@X, X.T@y); out[nm] = dict(b=co[0], eta=np.hypot(co[1], co[2]), psi0=np.degrees(np.arctan2(co[2], co[1]))/2, u=y-X@co)
    return psi, out
def model(psi, P): return P['b']+P['eta']*np.cos(2*(psi-np.radians(P['psi0'])))+P['u']
def orders(psi, o):
    """sequential correction of T toward R in every one of 24 orders -> marginal reductions per component"""
    res = {c: [] for c in COMP}; ref = model(psi, o['R'])
    for perm in itertools.permutations(COMP):
        cur = dict(o['T']); e0 = np.mean((model(psi, cur)-ref)**2)
        for c in perm:
            cur[c] = o['R'][c]; e1 = np.mean((model(psi, cur)-ref)**2); res[c].append(e0-e1); e0 = e1
    return res
recs = []
for st, z in m.groupby('station'):
    z = z.sort_values('psi_deg'); psi, o = decomp(z, 's_L5', 's6'); mse = np.mean((z.s6-z.s_L5)**2); res = orders(psi, o)
    du = o['T']['u']-o['R']['u']; H = {}
    for k in (1, 3, 4, 6, 8):
        X = np.column_stack([np.cos(k*psi), np.sin(k*psi)]); f = X@np.linalg.lstsq(X, du, rcond=None)[0]; H[f'h{k}'] = np.var(f)/np.var(du)
    Xa = np.column_stack([np.ones(len(psi))]+[f(k*psi) for k in (1, 2, 3, 4) for f in (np.cos, np.sin)])
    # how much of raw error (T-R) is captured when model adds 1psi and 4psi terms (joint LS, non-orthogonal on irregular grid)
    e = (z.s6-z.s_L5).to_numpy(); X14 = np.column_stack([np.ones(len(psi))]+[f(k*psi) for k in (2, 1, 4) for f in (np.cos, np.sin)]); r14 = e-X14@np.linalg.lstsq(X14, e, rcond=None)[0]
    rec = dict(station=st, block=z.physical_block.iloc[0], split=z.split.iloc[0], dx=z.dx_m.iloc[0], n=len(z), mse=mse, db=o['T']['b']-o['R']['b'], deta=o['T']['eta']-o['R']['eta'], dpsi0=(o['T']['psi0']-o['R']['psi0']+90) % 180-90, du_rms=rms(du), eta_T=o['T']['eta'],
               resid_after_h124=np.mean(r14**2)/mse, max_gap=np.max(np.diff(np.r_[z.psi_deg.to_numpy(), z.psi_deg.iloc[0]+360])), **H)
    for c in COMP: rec['shap_'+c] = np.mean(res[c]); rec['min_'+c] = np.min(res[c]); rec['max_'+c] = np.max(res[c]); rec['first_'+c] = res[c][[i for i, pm in enumerate(itertools.permutations(COMP)) if pm[0] == c][0]]; rec['last_'+c] = res[c][[i for i, pm in enumerate(itertools.permutations(COMP)) if pm[-1] == c][0]]
    recs.append(rec)
my = pd.DataFrame(recs); d5 = dec[dec.stage == 'L5_L6'].set_index('station').loc[my.station].reset_index()
for a, b in (('mse', 'mse'), ('db', 'db'), ('deta', 'deta'), ('dpsi0', 'dpsi0'), ('du_rms', 'du_rms'), ('shap_b', 'shap_b'), ('shap_eta', 'shap_eta'), ('shap_psi0', 'shap_psi0'), ('shap_u', 'shap_u'), ('h1', 'du_h1_share'), ('h4', 'du_h4_share'), ('h6', 'du_h6_share'), ('last_psi0', 'only_psi0'), ('first_psi0', 'drop_psi0')):
    print(f'  max|mine-P5| {a}: {np.abs(my[a].to_numpy()-d5[b].to_numpy()).max():.2e}')
my['unstable'] = d5.psi0_unstable.to_numpy(); my['zone'] = d5.zone.to_numpy(); my['sq'] = d5.fp_squeeze.to_numpy(); my['r'] = d5.r_m.to_numpy(); my['rho'] = ((d5.rho_bound_L6dB == 1) | (d5.rho_bound_L5 == 1)).to_numpy()
pd.set_option('display.width', 250); pd.set_option('display.max_columns', 40)
print(my.sort_values('dx')[['station', 'split', 'dx', 'n', 'max_gap', 'mse', 'db', 'deta', 'dpsi0', 'du_rms', 'eta_T', 'unstable', 'h1', 'h3', 'h4', 'h6', 'h8', 'resid_after_h124']].round(3).to_string())
my.to_csv(R+'audit/P5_scratch/my_decomp.csv', index=False)
num = [c for c in my.columns if my[c].dtype.kind == 'f']
BL = my.groupby('block').agg({**{c: 'mean' for c in num}, 'split': 'first', 'zone': 'first', 'sq': 'first', 'unstable': 'max', 'rho': 'max'}).reset_index()
print('blocks', len(BL), 'repeat blocks', (my.groupby('block').size() > 1).sum())
rng = np.random.default_rng(1)
def share(x, col):
    v = x[col].to_numpy(); d = x.mse.to_numpy(); i = rng.integers(0, len(x), (4000, len(x))); q = v[i].mean(1)/d[i].mean(1); return v.mean()/d.mean(), *np.quantile(q, [.025, .975])
subs = {'all': BL, 'trainval': BL[BL.split != 'test'], 'test': BL[BL.split == 'test'], 'Near': BL[BL.zone == 'Near'], 'Mid': BL[BL.zone == 'Mid'], 'Far': BL[BL.zone == 'Far'], 'stable': BL[BL.unstable == 0], 'no_rho': BL[~BL.rho.astype(bool)], 'squeeze': BL[BL.sq], 'no_squeeze': BL[~BL.sq]}
for sn, x in subs.items():
    s = f'  {sn:10s} blocks {len(x):2d} rmse {np.sqrt(x.mse.mean()):.3f} | '
    for c in ('u', 'psi0', 'eta', 'b'):
        v, lo, hi = share(x, 'shap_'+c); s += f'{c} {100*v:.0f}% [{100*lo:.0f},{100*hi:.0f}] (first {100*x["first_"+c].mean()/x.mse.mean():.0f}, last {100*x["last_"+c].mean()/x.mse.mean():.0f}, min {100*x["min_"+c].mean()/x.mse.mean():.0f}, max {100*x["max_"+c].mean()/x.mse.mean():.0f}) | '
    print(s)
x = BL; print('  phase-only corrected RMSE (all blocks):', np.sqrt((x.mse-x.first_psi0).mean()), ' pose-weighted:', np.sqrt(np.average(my.mse-my.first_psi0, weights=my.n)))
print('  pose-level bootstrap vs block: share_u CI by pose-resampling not computed; P5 contribution.csv values:')
print(con[(con.stage == 'L5_L6') & con.measure.str.startswith('shap') & con.subset.isin(['all', 'psi0_stable', 'Far', 'Mid', 'Near', 'test', 'train+val', 'no_rho_bound'])].assign(value=lambda v: (100*v.value).round(1), lo=lambda v: (100*v.lo).round(1), hi=lambda v: (100*v.hi).round(1)).to_string())
print(con[(con.stage == 'L5_L6') & (con.subset == 'all') & con.measure.str.startswith(('drop', 'rmse', 'noise'))].to_string())
# unweighted mean-of-share alternative
print('  alt definition, mean of per-block share:', {c: round(100*(BL['shap_'+c]/BL.mse).mean(), 1) for c in COMP}, ' per-station pose-weighted ratio:', {c: round(100*np.average(my['shap_'+c], weights=my.n)/np.average(my.mse, weights=my.n), 1) for c in COMP})
# stations where u is the largest
print('  stations where shap_u is largest:', int((my[['shap_'+c for c in COMP]].idxmax(axis=1) == 'shap_u').sum()), '/26; psi0 largest:', int((my[['shap_'+c for c in COMP]].idxmax(axis=1) == 'shap_psi0').sum()))
# harmonic content pooled
for zn in ('Near', 'Mid', 'Far'):
    k = my[my.zone == zn]; print(f'  {zn}: mean du harmonic shares', {h: round(k[h].mean(), 2) for h in ('h1', 'h3', 'h4', 'h6', 'h8')}, 'resid after adding 1psi+4psi to cos2 fit of error (share of mse):', round(k.resid_after_h124.mean(), 2), 'vs u share', round((k.shap_u/k.mse).mean(), 2))
