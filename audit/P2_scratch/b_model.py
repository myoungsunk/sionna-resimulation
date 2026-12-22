"""P2 audit: independent recomputation by calling meas_ffd_forward (read only). run: python -B b_model.py  (writes only b_model.log via stdout redirect)"""
import sys, time
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import numpy as np, pandas as pd
from scipy.fft import ifft
REPO = Path('D:/SLAM_bot'); ROOT = REPO / 'research/pol_heading_causal_20261221'
sys.path.insert(0, str(REPO))
import meas_ffd_forward as mf
t0 = time.time(); D = np.degrees; rng = np.random.default_rng(777)
Z = REPO / 'deliverables/AWPL_3ZONE_GITHUB_20261210/payload'; K = REPO / 'artifacts/AWPL_STATION_SWEEP_EQ5_20261209_git'
fw = mf.load_forward(REPO / 'deliverables/AWPL_Station_Sweep_1_Measurement_RT_20261209.zip', Z, bank41=(), bank257=(K / 'LP_plus45_bank.npz', K / 'LP_minus45_bank.npz'))
bank = fw.bank; AX, AY = mf.RT_ANCHOR[:2]
def P(*a): print(*a, flush=True)
def q(S, anchor=mf.RT_ANCHOR):
    S = np.asarray(S, float).reshape(-1, 3)
    with ThreadPoolExecutor(8) as ex: return np.concatenate(list(ex.map(lambda c: bank.q_map(c, anchor), [S[i:i + 1024] for i in range(0, len(S), 1024)])))
def taps(S, anchor=mf.RT_ANCHOR):
    S = np.asarray(S, float).reshape(-1, 3); out = []
    for i in range(0, len(S), 128):
        ch = bank._channel_tx0(S[i:i + 128], anchor); cir = ifft(ch * mf.WINDOW[None, :, None], n=mf.FFT_LEN, axis=1) * len(mf.WINDOW)
        mag = abs(cir); st = mag.max(1).argmax(1); tr = mag[np.arange(len(ch)), :, st]; out.append(np.c_[(tr >= .3 * tr.max(1)[:, None]).argmax(1), st])
    return np.concatenate(out)
st = lambda r, f, p: np.stack(np.broadcast_arrays(AX + r * np.cos(f), AY + r * np.sin(f), p), -1).reshape(-1, 3)
z = np.load(ROOT / 'P2/runs/grid_l3.npz'); amb = np.load(ROOT / 'P2/runs/ambiguity.npz')
r, deg = z['r_m'], z['phi_deg']; s, a, sx, sy, sb, s1 = (z[k] for k in ('s', 's_psi', 's_x', 's_y', 's_tapmean', 's_1deg'))
rad = np.radians(deg)

P('=== (b) s_L3 at sampled grid points ===')
N = 60; I = rng.integers(0, 51, N); J = rng.integers(0, 72, N); Kk = rng.integers(0, 72, N); I[:4] = [0, 1, 50, 50]
S = st(r[I], rad[J], rad[Kk]); mine = q(S); d = abs(mine - s[I, J, Kk])
P('points', N, 'r range', r[I].min(), r[I].max(), 'off-centreline (|y|>0.05):', int((abs(S[:, 1]) > .05).sum()), 'max |mine - grid s|', d.max())
k1 = rng.integers(0, 360, N); d1 = abs(q(st(r[I], rad[J], np.radians(k1))) - s1[I, J, k1]); P('1-deg curves (float32 stored): max diff', d1.max())
p = pd.read_csv(ROOT / 'P0/runs/pose_levels/pose_levels_899.csv'); src = pd.read_csv(Z / 'forward_replay_inputs/poses.csv', float_precision='round_trip')
m = p.merge(src[['station', 'rf_dir', 'yaw_rad', 'epoch_sd']], on=['station', 'rf_dir'], validate='1:1')
P('899: rows', len(m), 'max |q_map - P0 s_L3|', abs(q(m[['x_m', 'y_m', 'yaw_rad']].to_numpy()) - m.s_L3).max(), ' max|y - 0| of 899 poses', abs(m.y_m).max(), ' psi_deg vs yaw_rad max diff deg', abs((m.psi_deg - D(m.yaw_rad) + 180) % 360 - 180).max())

P('=== (c) a_psi ===')
an = bank.q_map(S, mf.RT_ANCHOR, (0, 1, 2))[1]
for h in (5, 2, 1, .5, .1, .01, 1e-4):
    e = np.array([0, 0, np.radians(h)]); fd = (q(S + e) - q(S - e)) / (2 * np.radians(h))
    P('step %7.4f deg: max|fd - P2 s_psi| %.4f  median|fd - analytic| %.2e  p90 %.4f  max %.4f' % (h, abs(fd - a[I, J, Kk]).max(), np.median(abs(fd - an[:, 2])), np.quantile(abs(fd - an[:, 2]), .9), abs(fd - an[:, 2]).max()))
P('RMS a (sample)', np.sqrt((a[I, J, Kk]**2).mean()))
R, F, Pp = np.meshgrid(r, rad, rad, indexing='ij'); X, Y = AX + R * np.cos(F), R * np.sin(F)
COR = (abs(Y) <= .6) & (X >= 2) & (X <= 9.3); P('corridor cells', COR.sum(), '; of these r<=0.6:', (COR & (R <= .6001)).sum(), ' exact zeros in s_psi:', (a == 0).sum(), ' matches P2 mask:', (COR == amb['corridor']).all())
with np.errstate(divide='ignore'): sg = D(.09 / abs(a))
P('corridor median sigma_eq by heading 0..315:', [round(float(np.median(sg[..., k][COR[..., k]])), 2) for k in range(0, 72, 9)])
W = R * COR
def wmed(v, w): o = np.argsort(v); c = np.cumsum(w[o]); return v[o][np.searchsorted(c, c[-1] / 2)]
P('  same, area weighted          :', [round(float(wmed(sg[..., k].ravel(), W[..., k].ravel())), 2) for k in range(0, 72, 9)])
P('  same, corridor r>=1 only     :', [round(float(np.median(sg[..., k][(COR & (R >= 1))[..., k]])), 2) for k in range(0, 72, 9)])
Iq = a**2 / .09**2; bi = Iq.mean(2)
P('heading-mean I r=0, r=5:', bi[0].mean(), bi[50].mean(), ' median sigma r=0, r=5:', np.median(sg[0]), np.median(sg[50]), ' r=3 max/min over phi:', bi[30].max() / bi[30].min(), bi[30].min(), bi[30].max(), deg[bi[30].argmin()], deg[bi[30].argmax()], ' r=1:', bi[10].max() / bi[10].min())
def fr(gx, gy, sp, M, t=5, w=None):
    v = D(np.sqrt(.09**2 + sp**2 * (gx**2 + gy**2)) / np.maximum(abs(a), 1e-300)) < t
    return (v[M].mean() if w is None else (w * v).sum() / w.sum())
for sp in (0, .05, .1, .2, .5): P('sigma_p %.2f corridor <5deg: cells %.3f  area %.3f | r>=1 cells %.3f | grid %.3f' % (sp, fr(sx, sy, sp, COR), fr(sx, sy, sp, COR, w=W), fr(sx, sy, sp, COR & (R >= 1)), fr(sx, sy, sp, R >= 0)))
# own coarse slope from the stored raw s (0.2 m / 0.4 m radial span, 10 deg tangential)
for kk in (1, 2):
    sr = np.empty_like(s); sr[kk:-kk] = (s[2 * kk:] - s[:-2 * kk]) / (.2 * kk); sr[:kk] = (s[kk:2 * kk] - s[:kk]) / (.1 * kk); sr[-kk:] = (s[-kk:] - s[-2 * kk:-kk]) / (.1 * kk)
    stt = np.zeros_like(s); stt[1:] = ((np.roll(s, -1, 1) - np.roll(s, 1, 1)) / (2 * np.radians(5)))[1:] / R[1:]
    gx, gy = sr * np.cos(F) - stt * np.sin(F), sr * np.sin(F) + stt * np.cos(F)
    P('raw-grid coarse slope, radial span %.1f m: RMS gx,gy %.3f %.3f ; corridor <5deg at sp=.1/.5: %.3f %.3f (r>=0.3 only: %.3f %.3f ; P2 same subset %.3f %.3f)' % (.2 * kk, np.sqrt((gx[3:]**2).mean()), np.sqrt((gy[3:]**2).mean()), fr(gx, gy, .1, COR), fr(gx, gy, .5, COR), fr(gx, gy, .1, COR & (R > .25)), fr(gx, gy, .5, COR & (R > .25)), fr(sx, sy, .1, COR & (R > .25)), fr(sx, sy, .5, COR & (R > .25))))

P('=== trajectories ===')
for run, off in (('B', 2.242), ('C2', 2.536)):
    t = pd.read_csv(ROOT / f'P2/runs/traj_{run}.csv')
    m_ = pd.read_csv(REPO / f'artifacts/F6_MEASTRAJ_RT_GITHUB_20261213/data/F6_RF_PACKAGE_MEASTRAJ_20261212/{run}/RF_MEASUREMENTS.csv', usecols=['x_m', 'y_m', 'yaw_deg'])
    for o in (0, off, -off):
        Sx = np.c_[m_.x_m, m_.y_m, np.radians(m_.yaw_deg + o)]; e = np.array([0, 0, np.radians(1)]); ap = (q(Sx + e) - q(Sx - e)) / (2 * np.radians(1)); sq = D(.09 / np.maximum(abs(ap), 1e-9))
        P(run, 'yaw offset %+.3f: n %d share >10 %.3f <5 %.3f median %.2f' % (o, len(sq), (sq > 10).mean(), (sq < 5).mean(), np.median(sq)), ('max |s_psi - P2 traj| %.2e' % abs(ap - t.s_psi).max()) if o == 0 else '')
    P(run, 'r range', np.hypot(m_.x_m - AX, m_.y_m - AY).min(), np.hypot(m_.x_m - AX, m_.y_m - AY).max(), '|y| max', abs(m_.y_m).max(), 'within 15 deg of axis', (abs((m_.yaw_deg + 45) % 90 - 45) < 15).mean())

P('=== (d) discontinuity along r ===', round(time.time() - t0))
DL = mf.C0 / (mf.FFT_LEN * 1.95e6); P('tap in path length', DL)
for fdeg, pdeg in ((30, 20), (200, 100), (0, 45), (150, 215)):
    rr = np.arange(0, 5.0001, .002); Sx = st(rr, np.radians(fdeg), np.radians(pdeg)); v = q(Sx); tp = taps(Sx); ch = np.flatnonzero(np.diff(tp[:, 0]) != 0); pch = np.flatnonzero(np.diff(tp[:, 1]) != 0)
    path = np.hypot(rr, mf.HEIGHT_M); dv = np.diff(v); other = np.setdiff1d(np.arange(len(dv)), np.r_[ch, pch])
    P('phi %d psi %d: tap changes %d (port changes %d), mean path spacing %.4f m; |ds| at tap change RMS %.4f max %.4f ; |ds| elsewhere (2 mm) max %.5f' % (fdeg, pdeg, len(ch), len(pch), np.diff(path[ch]).mean() if len(ch) > 1 else np.nan, np.sqrt((dv[ch]**2).mean()), abs(dv[ch]).max(), abs(dv[other]).max()))
P('--- along psi (0.1 deg) at fixed position ---')
for rv, fdeg in ((0, 0), (1, 30), (2, 30), (3, 200), (4.7, 150), (5, 45)):
    pp = np.radians(np.arange(0, 360, .1)); Sx = st(rv, np.radians(fdeg), pp); v = q(Sx); tp = taps(Sx); ch = np.flatnonzero(np.diff(np.r_[tp[:, 0], tp[0, 0]]) != 0); pch = np.flatnonzero(np.diff(np.r_[tp[:, 1], tp[0, 1]]) != 0); dv = np.diff(np.r_[v, v[0]])
    other = np.setdiff1d(np.arange(len(dv)), ch)
    P('r %.1f phi %d: taps used %s, tap changes over psi %d, strongest-port changes %d; |ds| at tap change max %.4f; elsewhere max %.5f' % (rv, fdeg, np.unique(tp[:, 0]), len(ch), len(pch), abs(dv[ch]).max() if len(ch) else 0, abs(dv[other]).max()))

P('=== (d) position-gradient definitions, corridor subsample ===', round(time.time() - t0))
idx = np.argwhere(COR); idx = idx[rng.choice(len(idx), 8000, replace=False)]; i_, j_, k_ = idx.T; S = st(r[i_], rad[j_], rad[k_]); aa = a[i_, j_, k_]
G = {'P2 tap-averaged': (sx[i_, j_, k_], sy[i_, j_, k_]), 'P2 raw 2 cm': (z['s_x_raw2cm'][i_, j_, k_], z['s_y_raw2cm'][i_, j_, k_])}
for hh in (.15, .3): G['coarse FD span %.1f m' % (2 * hh)] = tuple((q(S + e) - q(S - e)) / (2 * hh) for e in (np.array([hh, 0, 0]), np.array([0, hh, 0])))
with ThreadPoolExecutor(8) as ex: ja = np.concatenate(list(ex.map(lambda c: bank.q_map(c, mf.RT_ANCHOR, (0, 1, 2))[1], [S[i:i + 256] for i in range(0, len(S), 256)])))
G['analytic Jacobian'] = (ja[:, 0], ja[:, 1]); P('analytic s_psi vs P2 s_psi on subsample: median %.4f p99 %.4f' % (np.median(abs(ja[:, 2] - aa)), np.quantile(abs(ja[:, 2] - aa), .99)))
far = r[i_] >= 1
for nm, (gx, gy) in G.items():
    row = []
    for sp in (0, .05, .1, .2, .5):
        v = D(np.sqrt(.09**2 + sp**2 * (gx**2 + gy**2)) / np.maximum(abs(aa), 1e-300)); row += ['%.3f/%.3f/%.3f' % ((v < 3).mean(), (v < 5).mean(), (v < 5)[far].mean())]
    P('%-24s RMS gx,gy %.3f %.3f | <3/<5/<5(r>=1) at sp 0,.05,.1,.2,.5: %s' % (nm, np.sqrt((gx**2).mean()), np.sqrt((gy**2).mean()), '  '.join(row)))
# Monte Carlo: actual variance of s under isotropic position scatter
nm_ = 2000; M = 48; S2 = S[:nm_]
for sp in (.05, .1, .2, .5):
    dxy = rng.normal(0, sp, (nm_, M, 2)); SS = np.repeat(S2[:, None, :], M, 1); SS[..., :2] += dxy; vv = q(SS.reshape(-1, 3)).reshape(nm_, M).var(1, ddof=1)
    row = ['MC var: <3 %.3f <5 %.3f' % tuple((D(np.sqrt(.09**2 + vv) / np.maximum(abs(aa[:nm_]), 1e-300)) < t).mean() for t in (3, 5))]
    for nm, (gx, gy) in G.items():
        lin = sp**2 * (gx[:nm_]**2 + gy[:nm_]**2); row += ['%s: <5 %.3f, median var ratio lin/MC %.2f' % (nm, (D(np.sqrt(.09**2 + lin) / np.maximum(abs(aa[:nm_]), 1e-300)) < 5).mean(), np.median(lin / vv))]
    P('sigma_p %.2f (first %d cells, %d draws) ' % (sp, nm_, M) + ' | '.join(row))

P('=== (e) coverage and anchor ===', round(time.time() - t0))
for f in ('LP_plus45_bank.npz', 'LP_minus45_bank.npz'):
    b = np.load(K / f); P(f, 'theta', b['theta_deg'][[0, -1]], 'phi', b['phi_deg'][[0, -1]], 'n freq', len(b['freqs_hz']), 'min |E| over theta<=73:', float(np.sqrt(abs(b['e_theta'][:, :74])**2 + abs(b['e_phi'][:, :74])**2).min()), 'theta step', np.unique(np.diff(b['theta_deg'])))
P('max incidence theta at r=5:', D(np.arctan(5 / mf.HEIGHT_M)))
for i in (0, 1, 2, 5, 10):
    Sx = st(r[i], rad[:, None], rad[None, :]); dvv = abs(q(Sx, mf.V4_ANCHOR) - s[i].ravel()); P('anchor V4 vs RT at r=%.1f: RMS %.4f max %.4f' % (r[i], np.sqrt((dvv**2).mean()), dvv.max()))

P('=== (f) sigma_s against distance ===')
g = m.groupby(pd.cut(m.dx_m.abs(), [-.1, .5, 1, 1.5, 2, 2.5, 3, 3.5]), observed=True).epoch_sd
P(pd.DataFrame(dict(n=g.size(), median=g.median(), mean=g.mean(), p90=g.quantile(.9))).round(3).to_string())
from scipy.stats import spearmanr
P('overall median epoch_sd', m.epoch_sd.median(), ' max |dx|', m.dx_m.abs().max(), ' spearman(|dx|, epoch_sd)', spearmanr(m.dx_m.abs(), m.epoch_sd), ' by station count', m.station.nunique())
P('L3 power at |dx| 3.3 m rel nadir [dB]', float(10 * np.log10(z['power_rel'][33].mean() / z['power_rel'][0].mean())), ' at 5 m', float(10 * np.log10(z['power_rel'][50].mean() / z['power_rel'][0].mean())))

P('=== (g) ambiguity brute force ===', round(time.time() - t0))
nsol, nz, shift = amb['n_solutions'], amb['n_zero'], amb['zero_shift_deg']; nad = np.array([359.8, 90.1, 179.8, 270.1])
fine = np.radians(np.arange(0, 360, .05))
for (i, j, k) in ((0, 0, 3), (10, 6, 20), (20, 40, 51), (30, 9, 0), (47, 30, 43), (50, 66, 10), (15, 0, 36)):
    c = q(st(r[i], rad[j], fine)); n = np.roll(c, -1)
    L1 = (s1[i, j, 5 * k] + s1[i, j, (5 * k + 1) % 360]) / 2; L2 = c[100 * k]
    cnt = lambda L: int(((c > L) != (n > L)).sum())
    # tap-averaged curve, own 16-step dither along the ray (anchor height scaled with r)
    p1 = np.radians(np.arange(360)); cb = 0
    for eps in ((np.arange(16) + .5) / 16 - .5) * DL:
        lam = 1 + eps / np.hypot(r[i], mf.HEIGHT_M); cb = cb + q(st(lam * r[i], rad[j], p1), np.array([AX, AY, mf.TAG_HEIGHT_M + mf.HEIGHT_M * lam])) / 16
    dn = np.roll(cb, -1) - cb; e = np.flatnonzero((dn > 0) != (np.roll(dn, 1) > 0)); dr = np.roll(c, -1) - c; er = int(((dr > 0) != (np.roll(dr, 1) > 0)).sum())
    P('cell r %.1f phi %d psi %d: P2 n_solutions %d | brute (P2 level) %d, (level s(psi_k)) %d ; zeros of s_psi: P2 raw 1deg %d, brute raw 0.05deg %d, brute tap-avg 1deg %d at %s ; P2 tap-avg zeros %s' % (r[i], deg[j], deg[k], nsol[i, j, k], cnt(L1), cnt(L2), nz[i, j], er, len(e), np.round(e + .5, 1), np.round((nad + shift[i, j]) % 360, 1)))
P('done', round(time.time() - t0))
