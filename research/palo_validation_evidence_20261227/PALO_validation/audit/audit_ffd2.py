"""Audit of the new-FFD rerun: (1) residual RMSE per route from slot data, (2) G5 gap table recount,
(3) independent orientation test: which azimuth rotation / mirror of the new bank best matches the old bank."""
import pandas as pd, numpy as np
r = pd.read_csv('ffd2/run1/out/resid_slots.csv.gz'); b = r[r.both.astype(bool)]
print(b.groupby('route').apply(lambda g: pd.Series(dict(n=len(g), rmse_old=np.sqrt((g.e_old**2).mean()), rmse_new=np.sqrt((g.e_new**2).mean()), bias_old=g.e_old.mean(), bias_new=g.e_new.mean())), include_groups=False).round(4).to_string())
g = pd.read_csv('ffd2/run1/out/gaps.csv'); g = g[~g.misscal]
print(g.pivot_table(index=['held', 'arm'], columns='contrast', values='gap_to').round(2).to_string()); print(g[g.contrast == 'B-A'][['held', 'arm', 'gap_from', 'tol']].round(2).to_string(index=False))
O = 'D:/SLAM_bot/artifacts/AWPL_STATION_SWEEP_EQ5_20261209_git/'; N = 'C:/Users/Myoungsun Kim/Documents/Codex/2026-12-22/ffd/outputs/RT_257/'
def s_pat(d):  # s = (P- - P+)/(P- + P+) pattern at band centre, total power per port
    P = {}
    for p in ('plus45', 'minus45'):
        z = np.load(d + f'LP_{p}_bank.npz'); P[p] = (abs(z['e_theta'][128])**2 + abs(z['e_phi'][128])**2)[:, :360]; th = z['theta_deg']
    return P, th
Po, th = s_pat(O); Pn, _ = s_pat(N); m = (th <= 80)   # upper hemisphere around boresight theta=0
def corr(a, c): a = np.log10(a[m]).ravel(); c = np.log10(c[m]).ravel(); return np.corrcoef(a, c)[0, 1]
rows = []
for mirror in (False, True):
    for k in (0, 90, 180, 270):
        for swap in (False, True):
            f = lambda X: np.roll(X[:, ::-1] if mirror else X, k, axis=1)
            a, c = (Pn['minus45'], Pn['plus45']) if swap else (Pn['plus45'], Pn['minus45'])
            rows.append((mirror, k, swap, corr(Po['plus45'], f(a)), corr(Po['minus45'], f(c))))
t = pd.DataFrame(rows, columns='mirror rot_deg swap_ports corr_plus corr_minus'.split()); t['mean'] = (t.corr_plus + t.corr_minus) / 2
print(t.sort_values('mean', ascending=False).round(3).to_string(index=False))
# (4) polarization-aware: normalized complex inner product of the vector field (global phase free), theta<=60
def fld(d, p): z = np.load(d + f'LP_{p}_bank.npz'); return np.stack([z['e_theta'][128][:61, :360], z['e_phi'][128][:61, :360]])
w = np.sin(np.radians(np.arange(61)))[None, :, None] + 1e-3
def ip(a, c): return abs((w * a * c.conj()).sum()) / np.sqrt((w * abs(a)**2).sum() * (w * abs(c)**2).sum())
Fo = {p: fld(O, p) for p in ('plus45', 'minus45')}; Fn = {p: fld(N, p) for p in ('plus45', 'minus45')}; rows = []
for mirror in (False, True):
    for k in (0, 90, 180, 270):
        for swap in (False, True):
            def f(X):
                if mirror: X = X[:, :, (-np.arange(360)) % 360] * np.array([1, -1])[:, None, None]
                return np.roll(X, k, axis=2)
            a, c = ('minus45', 'plus45') if swap else ('plus45', 'minus45')
            rows.append((mirror, k, swap, ip(Fo['plus45'], f(Fn[a])), ip(Fo['minus45'], f(Fn[c]))))
t = pd.DataFrame(rows, columns='mirror rot_deg swap_ports match_plus match_minus'.split()); t['mean'] = (t.match_plus + t.match_minus) / 2
print('vector-field match (1 = identical up to phase)'); print(t.sort_values('mean', ascending=False).round(3).head(6).to_string(index=False))
