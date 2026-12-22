"""P2 step 2: information, ambiguity, drives, tables and figures. usage: python -B P2/code/analyze_p2.py
Reads grid_l3.npz and traj_*.csv (step 1, never written here); writes drives_*.csv, ambiguity.npz, *.csv, figures.
Statistics over places are AREA weighted unless the name says cells (cells: r=0 counted once per heading)."""
import hashlib, json, sys, time
from pathlib import Path
import numpy as np, pandas as pd
import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap, LogNorm
ROOT = Path(r'D:/SLAM_bot/research/pol_heading_causal_20261221'); sys.path[:0] = [str(ROOT / 'P1/code'), str(ROOT.parents[1])]
import pol_model as pm
import meas_ffd_forward as mf
RUN, FIG, OUT, D = ROOT / 'audit/P2_recheck_scratch/runs', ROOT / 'audit/P2_recheck_scratch/figures', {}, np.degrees
z = np.load(RUN / 'grid_l3.npz'); r, s, a, sx, sy, s1, T = (z[k] for k in ('r_m', 's', 's_psi', 's_x', 's_y', 's_1deg', 'power_rel'))
s1 = s1.astype(float); deg = z['phi_deg']; R, F, P = np.meshgrid(r, np.radians(deg), np.radians(deg), indexing='ij')
X, Y = R * np.cos(F), R * np.sin(F); COR = (abs(Y) <= .6) & (5.3564 + X >= 2.0) & (5.3564 + X <= 9.3)
S0, SIG, SP, TAU = .09, (.05, .09, .15, .20), (0, .05, .10, .20, .50), (3, 5, 10)
def info(k, v): assert k not in OUT, k; OUT[k] = v; print('%-64s %s' % (k, v))
def rl(v, n=3): return [round(float(t), n) for t in v]


# weights: polar cell area / dphi (r=0: disc of radius 0.05 m), and cell counts with the 72 copies of r=0 reduced to one
ALL = np.ones_like(COR); AREA = np.where(R == 0, .05**2 / 2, R * .1); AREA[-1] = (5**2 - 4.95**2) / 2; CELL = ALL.astype(float); CELL[0, 1:] = 0
def fr(cond, M=ALL, w=AREA): return float((w * M * cond).sum() / (w * M).sum())
def wq(v, q, M=ALL, w=AREA):
    x, u = v[M], w[M]; o = np.argsort(x); return float(x[o][min(np.searchsorted(np.cumsum(u[o]), q * u.sum()), len(x) - 1)])


# models on the same grid: s_psi, s_x, s_y
m = pm.m_dipole(R); g2 = pm.grad_td(X, Y, P)
MOD = {'L3': (s, a, sx, sy), 'L2': (pm.s_td(P, F, m), g2[..., 2], g2[..., 0], g2[..., 1]), 'L1': (np.cos(2 * P), -2 * np.sin(2 * P), 0 * P, 0 * P)}
def sig(mod, ss, sp=0):
    _, b, gx, gy = MOD[mod]
    with np.errstate(divide='ignore'): return D(np.sqrt(ss**2 + sp**2 * (gx**2 + gy**2)) / abs(b))


# --- requirement fractions ---
rows = []
for mod in MOD:
    for ss in SIG:
        for sp in SP:
            q = sig(mod, ss, sp)
            for reg, M in (('grid', ALL), ('corridor', COR)):
                rows.append(dict(model=mod, sigma_s=ss, sigma_p_m=sp, region=reg, **{f'area_frac_{t}deg': fr(q < t, M) for t in TAU}, area_median_sigma_deg=wq(q, .5, M), **{f'cell_frac_{t}deg': fr(q < t, M, CELL) for t in TAU}, cell_median_sigma_deg=wq(q, .5, M, CELL)))
tab = pd.DataFrame(rows); tab.to_csv(RUN / 'requirement_fractions.csv', index=False, float_format='%.4f')
for reg in ('grid', 'corridor'):
    print(tab[(tab.model == 'L3') & (tab.region == reg) & ((tab.sigma_s == S0) | (tab.sigma_p_m == 0))].round(3).to_string())
print(tab[(tab.sigma_s == S0) & (tab.sigma_p_m == 0)].round(3).to_string())
info('corridor: share of area, of cells with r <= .6 m', rl([fr(R <= .6, COR), fr(R <= .6, COR, CELL)]))
I = a**2 / S0**2; info('corridor cells', int(COR.sum()))
for nm, M in (('grid', ALL), ('corridor', COR)): info(f'I_psi [1/rad^2] {nm}: min, median, mean, p99, max', rl([I[M].min(), wq(I, .5, M), (AREA * I)[M].sum() / AREA[M].sum(), wq(I, .99, M), I[M].max()], 1))
k = np.unravel_index(I.argmax(), I.shape); info('max I at r, phi, psi; sigma_eq [deg]', rl([r[k[0]], deg[k[1]], deg[k[2]], sig('L3', S0)[k]], 2))

for nm, w in (('area', AREA), ('cells', CELL)):
    info(f'corridor, fixed map heading 0,45,..,315: median sigma_eq [deg], {nm}', rl([wq(sig('L3', S0)[..., k], .5, COR[..., k], w[..., k]) for k in range(0, 72, 9)], 1))
# heading-mean information of the tap-averaged curve; exact derivative of the 72-point periodic series
fq = np.fft.fftfreq(72, 1 / 72); fq[36] = 0; at_ = np.fft.ifft(1j * fq * np.fft.fft(z['s_tapmean'], axis=2), axis=2).real; bt = (at_**2 / S0**2).mean(2)
at5 = (np.roll(z['s_tapmean'], -1, 2) - np.roll(z['s_tapmean'], 1, 2)) / (2 * np.radians(5))
info('tap-averaged heading-mean I at r=0,1,2,3,4,5', rl(bt.mean(1)[[0, 10, 20, 30, 40, 50]], 1)); info('  same, 5-deg difference (audit)', rl((at5**2 / S0**2).mean((1, 2))[[0, 10, 20, 30, 40, 50]], 1))
info('tap-averaged phi max/min of heading-mean I at r=1,2,3,5', rl((bt.max(1) / bt.min(1))[[10, 20, 30, 50]], 2))
info('tap-averaged median sigma_eq at r=0,5 [deg]', rl([np.median(D(S0 / abs(at_[i]))) for i in (0, 50)], 2))
# --- distance and azimuth ---
SNR0 = np.roots([.0081, -2 * (1 - (s[0]**2).mean()), -2 * (1 + (s[0]**2).mean())]).max(); V = pm.var_s_field(s, SNR0)                          # constant SNR: P1 (P1-14)
If, Iv = pm.info_psi(a, V, (-4 * s / SNR0 + 4 * s / SNR0**2) * a)
info('field-noise variant: SNR at r=0 giving mean V = .0081, used at every r', round(float(SNR0), 1))
info('I field noise: mean term, variance term (medians); share of grid with variance term larger', rl([wq(If, .5), wq(Iv, .5), fr(Iv > If)], 2))
q = pd.read_csv(ROOT / 'P0/runs/pose_levels/pose_levels_899.csv').merge(pd.read_csv(ROOT.parents[1] / 'deliverables/AWPL_3ZONE_GITHUB_20261210/payload/forward_replay_inputs/poses.csv')[['station', 'rf_dir', 'epoch_sd']], on=['station', 'rf_dir'], validate='1:1')
info('measured within-pose SD of s, median by |dx| 0-.5,-1,-1.5,-2,-2.5,-3,-3.5 m', rl(q.groupby(pd.cut(q.dx_m.abs(), [-.1, .5, 1, 1.5, 2, 2.5, 3, 3.5]), observed=True).epoch_sd.median()))
q = q.groupby(pd.cut(q.dx_m.abs(), [-.1, .5, 1, 1.5, 2, 2.5, 3, 3.5]), observed=True).epoch_sd; info('  same, mean', rl(q.mean())); info('  same, p90', rl(q.quantile(.9)))
info('L3 port power sum at r=3.3, phi=0 and 180, and r=5 relative to nadir [dB]', rl([*(10 * np.log10(T[33, [0, 36]].mean(1) / T[0].mean())), 10 * np.log10(T[50].mean() / T[0].mean())], 1))
bi = I.mean(2)                                       # heading-mean information per place
dist = pd.DataFrame(dict(r_m=r, theta_deg=D(np.arctan(r / pm.H)), mean_I=bi.mean(1), min_phi=bi.min(1), max_phi=bi.max(1), median_sigma_deg=np.median(sig('L3', S0), (1, 2)),
    p1_sigma_deg=np.quantile(sig('L3', S0), .01, (1, 2)), frac_5deg=(sig('L3', S0) < 5).mean((1, 2)), power_dB=10 * np.log10(T.mean((1, 2)) / T[0].mean()), mean_I_field=If.mean((1, 2)), mean_I_field_var=Iv.mean((1, 2)), median_I_field=np.median(If, (1, 2)), median_I_field_var=np.median(Iv, (1, 2)),
    pos_grad_rms=np.sqrt((sx**2 + sy**2).mean((1, 2))), sigma_p10_deg=np.median(sig('L3', S0, .1), (1, 2))))
dist.to_csv(RUN / 'by_distance.csv', index=False, float_format='%.4f'); print(dist.iloc[[0, 5, 10, 15, 20, 25, 30, 40, 50]].round(3).to_string())
info('azimuth of min / max heading-mean I at r=1,2,3,5', [[int(deg[bi[i].argmin()]), int(deg[bi[i].argmax()])] for i in (10, 20, 30, 50)])
rad = np.stack([[a[:, j, (j + k) % 72] for j in range(72)] for k in (0, 18, 36, 54)])     # psi - phi = 0, 90, 180, 270
sr = D(S0 / np.maximum(abs(rad), 1e-9))
for nm, k in (('0', 0), ('90', 1), ('180', 2), ('270', 3)): info(f'psi-phi={nm} deg: median sigma_eq over phi at r=1,2,3,5; share < 5 deg', rl([*np.median(sr[k], 0)[[10, 20, 30, 50]], (sr[k] < 5).mean()], 2))

# --- ambiguity on the 1-deg curves; level taken at interval midpoints, solutions by linear interpolation ---
nsol = np.zeros((51, 72, 72), int); gap = np.zeros((51, 72, 72)); zc = {}; nz = np.zeros((51, 72), int)
for i in range(51):
    for j in range(72):
        c = s1[i, j]; n = np.roll(c, -1)
        for k in range(72):
            L = (c[5 * k] + n[5 * k]) / 2; x = np.flatnonzero((c > L) != (n > L)); pos = x + (L - c[x]) / (n[x] - c[x])
            nsol[i, j, k] = len(x); dd = abs((pos - 5 * k - .5 + 180) % 360 - 180); gap[i, j, k] = dd[x != 5 * k].min() if len(x) > 1 else 360
        dn = np.roll(c, -1) - c; e = np.flatnonzero((dn > 0) != (np.roll(dn, 1) > 0)); nz[i, j] = len(e)
        c = z['s_tapmean'][i, j]; dn = np.roll(c, -1) - c; e = np.flatnonzero((dn > 0) != (np.roll(dn, 1) > 0))   # positions: tap-averaged curve, no tap jumps
        zc[i, j] = [5 * (x + (dn[x - 1] + dn[x]) / (2 * (dn[x - 1] - dn[x]))) % 360 for x in e]
assert (nsol % 2 == 0).all() and (nz % 2 == 0).all()
info('number of headings with the same s: share of grid', {int(u): round(fr(nsol == u), 3) for u in np.unique(nsol)})
info('  same, corridor', {int(u): round(fr(nsol == u, COR), 3) for u in np.unique(nsol)})
info('nearest other solution [deg]: p10, median, p90', rl([wq(gap, t) for t in (.1, .5, .9)], 1))
info('share of cells whose nearest alias is closer than 20 / 30 deg', rl([fr(gap < 20), fr(gap < 30)]))
info('number of zeros of s_psi per place, raw 1-deg curves: share', {int(u): round(fr((nz == u)[..., None]), 3) for u in np.unique(nz)})
info('nadir: zeros of s_psi [deg]', rl(zc[0, 0], 1))
h180 = abs(s1 - np.roll(s1, 180, 2)); hr = np.sqrt((h180**2).mean(2))
info('RMS over psi of s(psi)-s(psi+180), mean over phi at r=0,.5,1,2,3,5', rl(hr.mean(1)[[0, 5, 10, 20, 30, 50]]))
shift = np.full((51, 72, 4), np.nan)                  # displacement of the four nadir zeros, continuous in r
for j in range(72):
    cur = np.array(zc[0, j])
    for i in range(51):
        c = np.array(zc[i, j])
        for q in range(4):
            t = c[abs((c - cur[q] + 180) % 360 - 180).argmin()]; cur[q] += (t - cur[q] + 180) % 360 - 180; shift[i, j, q] = cur[q] - zc[0, j][q]
info('largest shift of a zero of s_psi from its nadir heading at r=1,2,3,5 [deg]', rl(abs(shift[[10, 20, 30, 50]]).max((1, 2)), 1))
info('RMS shift, same r', rl(np.sqrt((shift[[10, 20, 30, 50]]**2).mean((1, 2))), 1))
np.savez_compressed(RUN / 'ambiguity.npz', n_solutions=nsol, nearest_gap_deg=gap, n_zero=nz, zero_shift_deg=shift, info_fisher=I, info_field_mean=If, info_field_var=Iv, corridor=COR)

# --- prior correlation example, full information matrix ---
def post(rho):
    C = np.diag([.1**2, .1**2, np.radians(5)**2]); C[1, 2] = C[2, 1] = rho * .1 * np.radians(5); Pi = np.linalg.inv(C)
    H = np.stack([sx, sy, a], -1)[COR]; full = np.linalg.inv(Pi + H[:, :, None] * H[:, None, :] / S0**2)[:, 2, 2]
    assert np.allclose(full, 1 / (1 / C[2, 2] + np.array([pm.info_effective(h, C, S0**2) for h in H])), rtol=1e-9); return D(np.sqrt(full))
po = {c: post(c) for c in (0, .8, -.8)}
info('prior 10 cm, 5 deg, corr(y,psi)=0/.8/-.8: median posterior sigma_psi [deg], corridor', rl([wq(v, .5, w=AREA[COR], M=ALL[COR]) for v in po.values()], 2))
z0 = abs(a[COR]) < .1; info('  same where |s_psi| < .1', rl([wq(v, .5, z0, AREA[COR]) for v in po.values()], 2))
sv = [np.linalg.svd(np.stack([sx, sy, a], -1)[i, j], compute_uv=0) for i, j in ((0, 0), (10, 0), (20, 0), (20, 8), (30, 0))]
info('turn in place, 72 headings: singular values of stacked [s_x,s_y,s_psi], r/phi = 0/0,1/0,2/0,2/40,3/0', [rl(v, 2) for v in sv])

# --- models ---
info('RMS over grid: L1-L3, L2-L3; corridor same', rl([np.sqrt((AREA * (MOD[k][0] - s)**2)[M].sum() / AREA[M].sum()) for M in (ALL, COR) for k in ('L1', 'L2')]))
info('RMS of s_psi: L1-L3, L2-L3 (grid)', rl([np.sqrt((AREA * (MOD[k][1] - a)**2).sum() / AREA.sum()) for k in ('L1', 'L2')]))
raw = D(np.sqrt(S0**2 + .01 * (z['s_x_raw2cm']**2 + z['s_y_raw2cm']**2)) / np.maximum(abs(a), 1e-9))
info('sigma_p 10 cm, share < 5 deg (grid, corridor): tap-averaged slope; raw 2 cm slope of q_map', rl([fr(sig('L3', S0, .1) < 5), fr(sig('L3', S0, .1) < 5, COR), fr(raw < 5), fr(raw < 5, COR)]))
from scipy.interpolate import RegularGridInterpolator
wrap = lambda v: np.concatenate([np.concatenate([v, v[:, :1]], 1), np.concatenate([v, v[:, :1]], 1)[..., :1]], 2)
at = lambda v, t: RegularGridInterpolator((r, np.r_[deg, 360], np.r_[deg, 360]), wrap(v))(np.c_[t.r_m, t.phi_deg % 360, t.yaw_deg % 360])
BK = [ROOT.parents[1] / f'artifacts/AWPL_STATION_SWEEP_EQ5_20261209_git/{n}_bank.npz' for n in mf.PORTS]; bank = mf._DirectBank(BK, 'direct_257')
OFF = {'B': 2.242, 'C2': 2.536}                       # map-ICP yaw minus yaw_deg [deg], from compute.json
tr = {}
for run in OFF:
    k = [v for n, v in json.load(open(RUN / 'compute.json', encoding='utf-8'))['values'].items() if n.startswith(run + ': poses')][0]; assert abs(k[3] + OFF[run]) < 5e-4
    t = tr[run] = pd.read_csv(RUN / f'traj_{run}.csv')
    for nm, o in (('', 0), ('_mapicp', OFF[run]), ('_opposite', -OFF[run])):
        S = np.c_[t.x_m, t.y_m, np.radians(t.yaw_deg + o)]; e = np.array([0, 0, np.radians(1)]); b_ = (bank.q_map(S + e) - bank.q_map(S - e)) / (2 * e[2])
        if not nm: assert abs(b_ - t.s_psi).max() < 2e-6 and abs(bank.q_map(S) - t.s_L3).max() < 2e-6
        t[f'sigma_eq{nm}_deg'] = D(S0 / np.maximum(abs(b_), 1e-9)); q = t[f'sigma_eq{nm}_deg']
        info(f'{run} yaw{nm or "_deg as used"} ({o:+.3f} deg): share <3,<5,<10,>10 deg; median', rl([*[(q < x).mean() for x in TAU], (q > 10).mean(), q.median()]))
    t['s_x'], t['s_y'] = at(sx, t), at(sy, t); t['sigma_eff_10cm_deg'] = D(np.sqrt(S0**2 + .01 * (t.s_x**2 + t.s_y**2)) / t.s_psi.abs().clip(1e-9)); t.to_csv(RUN / f'drives_{run}.csv', index=False, float_format='%.6f')
    q = t.sigma_eq_deg > 10; g = (q != q.shift()).cumsum()[q]; L = t[q].groupby(g).time_s.agg(['size', 'min', 'max']); L = L.loc[L['size'].idxmax()]
    info(f'{run}: longest stretch >10 deg [poses, s]', rl([L['size'], L['max'] - L['min']], 1)); info(f'{run}: sigma_p = 10 cm, share <3,<5,<10', rl([(t.sigma_eff_10cm_deg < x).mean() for x in TAU]))

for run, t in tr.items():
    near = abs((t.yaw_deg + 45) % 90 - 45); bad = t.sigma_eq_deg > 10; info(f'{run}: share of poses within 15 deg of 0/90/180/270; share > 10 deg inside, outside', rl([(near < 15).mean(), bad[near < 15].mean(), bad[near >= 15].mean()]))
db = np.roll(z['s_tapmean'], -1, 2) - z['s_tapmean']; nb = ((db > 0) != (np.roll(db, 1, 2) > 0)).sum(2)
info('number of zeros of s_psi, tap-averaged 5-deg curves: share', {int(u): round(fr((nb == u)[..., None]), 3) for u in np.unique(nb)})
a5 = (np.roll(z['s_tapmean'], -1, 2) - np.roll(z['s_tapmean'], 1, 2)) / (2 * np.radians(5)); info('share of cells where s_psi differs by > .3 from the tap-averaged slope; largest tap-averaged |s_psi|', rl([fr(abs(a5 - a) > .3), abs(a5).max()]))

# ================= figures =================
C = ['#257de0', '#f47230', '#00b894', '#f2a600']; INK2 = '#666666'
SEQ = LinearSegmentedColormap.from_list('b', ['#f3f8fe', '#cce3fd', '#84b9f3', '#338ced', '#1757ac', '#0e3d7e']); SEQr = SEQ.reversed()
plt.rcParams.update({'font.size': 8, 'axes.grid': True, 'grid.color': '#e7e7e7', 'grid.linewidth': .6, 'axes.edgecolor': '#c2c2c2', 'axes.spines.top': False, 'axes.spines.right': False, 'xtick.color': INK2, 'ytick.color': INK2, 'axes.labelcolor': INK2, 'lines.linewidth': 1.6, 'legend.frameon': False, 'axes.axisbelow': True})
NOTE = 'L3 (FFD, line of sight). sigma_s = 0.09 is noise only; model bias is not included. h = 1.568 m fixed, so r and incidence angle change together.'
def save(f, n, note=NOTE): f.text(.01, .005, note, fontsize=6.5, color=INK2); f.tight_layout(rect=(0, .03, 1, 1)); f.savefig(FIG / n, dpi=160); plt.close(f)
def hm(ax, x, y, v, **k): ax.grid(False); im = ax.pcolormesh(x, y, v, shading='nearest', rasterized=True, **k); return im
ps = np.arange(361); cyc = lambda c: np.r_[c, c[0]]; ir, jp = [0, 10, 20, 30], [0, 9, 18, 27]
f, ax = plt.subplots(1, 4, figsize=(13, 3.2), sharey=True)
for x, j in zip(ax, jp): [x.plot(ps, cyc(s1[i, j]), color=c, label=f'r = {r[i]:.0f} m') for c, i in zip(C, ir)]; x.set(title=f'phi = {deg[j]} deg', xlabel='psi (deg)', xticks=[0, 90, 180, 270, 360])
ax[0].set_ylabel('s'); ax[0].legend(fontsize=7); save(f, 'fig02_s_by_distance.png')
f, ax = plt.subplots(1, 3, figsize=(11, 3.2), sharey=True)
for x, i in zip(ax, (10, 20, 30)): [x.plot(ps, cyc(s1[i, j]), color=c, label=f'phi = {deg[j]} deg') for c, j in zip(C, jp)]; x.set(title=f'r = {r[i]:.0f} m', xlabel='psi (deg)', xticks=[0, 90, 180, 270, 360])
ax[0].set_ylabel('s'); ax[0].legend(fontsize=7); save(f, 'fig03_s_by_azimuth.png')
f, ax = plt.subplots(1, 4, figsize=(13, 3.2), sharey=True)
for x, j in zip(ax, jp): im = hm(x, deg, r, abs(a[:, j]), cmap=SEQ, vmin=0, vmax=2.5); x.set(title=f'phi = {deg[j]} deg', xlabel='psi (deg)')
ax[0].set_ylabel('r (m)'); f.colorbar(im, ax=ax, label='|ds/dpsi| (1/rad)'); f.text(.01, .005, NOTE, fontsize=6.5, color=INK2); f.subplots_adjust(bottom=.2, left=.05, right=.78); f.savefig(FIG / 'fig04_sensitivity_r_psi.png', dpi=160, bbox_inches='tight'); plt.close(f)
f, ax = plt.subplots(1, 3, figsize=(12, 3.4), sharey=True)
for x, i in zip(ax, (10, 20, 30)): im = hm(x, deg, deg, I[i], cmap=SEQ, vmin=0, vmax=800); x.set(title=f'r = {r[i]:.0f} m', xlabel='psi (deg)'); f.colorbar(im, ax=x, label='I_psi (1/rad^2)')
ax[0].set_ylabel('phi (deg)'); save(f, 'fig05_fisher_phi_psi.png')
sq = np.clip(sig('L3', S0), 2, 40)
def xy(x, v, **k):
    fe = np.radians(np.arange(-2.5, 360, 5)); re = np.r_[0, r[1:] - .05, 5.05]; Q, W = np.meshgrid(fe, re); x.grid(False)
    im = x.pcolormesh(5.3564 + W * np.cos(Q), W * np.sin(Q), v, rasterized=True, **k); x.set_aspect('equal'); x.plot([2, 9.3, 9.3, 2, 2], [-.6, -.6, .6, .6, -.6], color='#191919', lw=.8); return im
f, ax = plt.subplots(2, 3, figsize=(12, 7.2))
for x, k, nm in zip(ax.flat, (0, 9, 18, None, None), ('psi = 0', 'psi = 45', 'psi = 90', 'psi - phi = 0 (radial)', 'psi - phi = 90 (tangential)')):
    v = sq[..., k] if k is not None else np.stack([sq[:, j, (j + (18 if '90' in nm else 0)) % 72] for j in range(72)], 1)
    im = xy(x, v, cmap=SEQr, norm=LogNorm(2, 40)); x.set_title(nm + (' deg' if k is not None else '')); x.set(xlabel='x (m)', ylabel='y (m)')
im2 = xy(ax[1, 2], bi, cmap=SEQ, vmin=0, vmax=400); ax[1, 2].set_title('heading-mean I_psi'); f.colorbar(im2, ax=ax[1, 2], label='1/rad^2', shrink=.8)
f.colorbar(im, ax=ax[0, 2], label='sigma_psi,eq (deg)', shrink=.8); save(f, 'fig06_xy_maps.png', NOTE + ' Box: corridor mask.')
f, ax = plt.subplots(1, 2, figsize=(9, 4.4), subplot_kw=dict(projection='polar')); th = np.radians(np.r_[deg, 360])
for c, i in zip(C, (5, 10, 20, 30)): ax[0].plot(th, cyc(bi[i]), color=c, label=f'r = {r[i]} m'); ax[1].plot(th, cyc(I[i, 0]), color=c)
ax[0].set_title('heading-mean I_psi against phi'); ax[1].set_title('I_psi against psi at phi = 0'); ax[0].legend(loc='lower left', bbox_to_anchor=(-.25, -.1), fontsize=7); save(f, 'fig07_polar.png')
f, ax = plt.subplots(1, 2, figsize=(9.5, 3.5))
for c, sp in zip(['#84b9f3', '#519ced', '#257de0', '#1757ac', '#0e3d7e'], SP):
    q = sig('L3', S0, sp); ax[0].plot(r, np.median(q, (1, 2)), color=c, label=f'{sp * 100:.0f} cm'); o = np.argsort(q[COR]); ax[1].plot(q[COR][o], np.cumsum(AREA[COR][o]) / AREA[COR].sum(), color=c)
ax[0].set(xlabel='r (m)', ylabel='median sigma_psi,eff (deg)', ylim=(0, None)); ax[0].legend(title='sigma_p'); ax[1].set(xlim=(0, 30), xlabel='sigma_psi,eff (deg)', ylabel='share of corridor area x heading')
[ax[1].axvline(t, color='#c2c2c2', lw=.8) for t in TAU]; save(f, 'fig08_position_uncertainty.png')
f, ax = plt.subplots(1, 3, figsize=(13, 3.7))
im = xy(ax[0], (nsol > 4).mean(2), cmap=SEQ, vmin=0, vmax=.5); ax[0].set(title='share of headings with 6 or more solutions', xlabel='x (m)', ylabel='y (m)'); f.colorbar(im, ax=ax[0], shrink=.8)
im = xy(ax[1], np.median(gap, 2), cmap=SEQ); ax[1].set(title='median gap to nearest alias (deg)', xlabel='x (m)'); f.colorbar(im, ax=ax[1], shrink=.8)
for c, i in zip(C, (10, 20, 30, 50)): [ax[2].plot(deg[j], v, 'o', ms=2.4, color=c, label=f'r = {r[i]:.0f} m' if (j, n) == (0, 0) else None) for j in range(72) for n, v in enumerate(zc[i, j])]
[ax[2].axhline(v, color=INK2, lw=.8, ls=':') for v in zc[0, 0]]; ax[2].set(title='ds/dpsi = 0, tap-averaged (dotted: nadir)', xlabel='phi (deg)', ylabel='psi (deg)', ylim=(0, 360)); ax[2].legend(fontsize=6.5, loc='upper left', bbox_to_anchor=(1, 1)); save(f, 'fig09_singular_ambiguous.png')
f, ax = plt.subplots(1, 3, figsize=(12, 3.4)); ln = {'L1': C[0], 'L2': C[1], 'L3': C[2]}
for x, i, j in ((ax[0], 20, 0), (ax[1], 20, 9)): [x.plot(deg, MOD[k][0][i, j], color=c, label=k) for k, c in ln.items()]; x.set(title=f'r = {r[i]:.0f} m, phi = {deg[j]} deg', xlabel='psi (deg)', ylabel='s')
[ax[2].plot(r, np.sqrt(np.mean((MOD[k][0] - s)**2, (1, 2))), color=ln[k], label=f'{k} - L3') for k in ('L1', 'L2')]; ax[2].set(xlabel='r (m)', ylabel='RMS difference in s', title='all phi, psi'); ax[0].legend(fontsize=7); ax[2].legend(); save(f, 'fig10_l1_l2_l3.png')
f, ax = plt.subplots(2, 1, figsize=(11, 4.6))
for x, run in zip(ax, tr): t = tr[run]; x.semilogy(t.time_s, t.sigma_eq_deg.clip(upper=100), color=C[0], lw=.9); x.set(title=run, ylabel='sigma_psi,eq (deg)', ylim=(2, 100)); [x.axhline(v, color=INK2, lw=.7, ls=':') for v in TAU]
ax[1].set_xlabel('time (s)'); save(f, 'fig11_drives.png', NOTE + ' Clipped at 100 deg. Dotted: 3, 5, 10 deg.')
sha = lambda q: hashlib.sha256(Path(q).read_bytes()).hexdigest()
json.dump(dict(created_local=time.strftime('%Y-%m-%dT%H:%M:%S%z'), command='python -B P2/code/analyze_p2.py', cwd=str(ROOT), inputs={**{f'P2/runs/{q}': sha(RUN / q) for q in ('grid_l3.npz', 'compute.json', 'traj_B.csv', 'traj_C2.csv')}, 'P0/runs/pose_levels/pose_levels_899.csv': sha(ROOT / 'P0/runs/pose_levels/pose_levels_899.csv'), 'forward_replay_inputs/poses.csv': sha(ROOT.parents[1] / 'deliverables/AWPL_3ZONE_GITHUB_20261210/payload/forward_replay_inputs/poses.csv'), **{q.name: sha(q) for q in BK}, 'meas_ffd_forward.py': sha(mf.__file__)},
               outputs={str(q.relative_to(ROOT).as_posix()): sha(q) for q in [RUN / 'ambiguity.npz', RUN / 'requirement_fractions.csv', RUN / 'by_distance.csv', RUN / 'drives_B.csv', RUN / 'drives_C2.csv', *sorted(FIG.glob('*.png'))]},
               scripts={q: sha(ROOT / q) for q in ('P2/code/analyze_p2.py', 'P1/code/pol_model.py')}, values=OUT), open(RUN / 'analyze.json', 'w', encoding='utf-8'), indent=1)
print('P2 analyze PASS')
