"""Why do three stations at nadir and both ends work, and an inner triplet not? Existing eight drives, measured s only (PRIMARY, M4, DYF off).
RULES FIXED 2026-12-28 BEFORE any number of this file was computed.
Seen before: heading/position of all 110 triplets with full recalibration; symmetric triplets (step 1.5 -> 1.8 m, same eight drives, so 1.8 m is EXPLORATORY);
  range-model swap (gap stays with the 22-station range model); static sweep s errors and station amplitudes. NOT seen: any in-drive s error, any coefficient swap, any noise swap in this form.

Sets   I = inner: nadir + one station per side with |dx| < 1.2 m (9 triplets); E = ends: |dx| > 2.4 m (12); 22 = all stations.
Zones  in |dx| < 1.1, mid 1.1-1.65, out >= 1.65 m (stations 1.8 m and beyond). Sensitivity of the out border: 1.05 (1.2 m and beyond), 2.25 (2.4 m and beyond).
Common s model for every arm: coefficients on the 22 knots, linear between, constant outside, gradient = np.gradient of the knot values. Range model, V_r, kappa_r = 22 stations in every arm.
Noise (kappa_s V_s) fixed: N22 = 22 stations (main). NI, NE = median over the I / E triplets' own values (sensitivity and test 3b).
A drive's value for a set = median over triplets of the 20-seed median heading RMSE. gap = H(I) - H(E). Drives with gap <= 1 deg carry no information and are listed, not judged; m = number of judged drives.
Data start on eight drives = judged. Box start on Loop, Zigzag, B = reported apart, never mixed.

1 In-drive s error: e = measured s - s predicted at the LiDAR reference pose. PASS if on >= 6 of 8 drives RMSE_I - RMSE_E in |dx| >= 1.65 is > 0.05 AND > 2 x |the same difference in |dx| < 1.1|.
2 Swap: recovery r = (H(I) - H(arm)) / gap for arms I with zone coefficients taken from 22. Mean recovery = same ratio of the means over judged drives.
   2a forward PASS: 'out' mean recovery >= 0.7 and r >= 0.5 on >= 75 % of judged drives, AND 'in' mean recovery <= 0.3.
   2b reverse PASS: E with its out coefficients replaced by the mean I profile loses >= 0.7 of the gap (mean) and >= 0.5 on >= 75 % of judged drives.
   2c independent donor (22 stations are not the truth, only the same sweep): out coefficients fitted to s and LiDAR pose of the OTHER seven drives. PASS as 2a 'out'.
3 a Components in the out zone (amplitude, phase, offset from 22, the rest from I): MAIN component if alone >= 0.5 mean recovery AND leaving only it out loses >= 0.5 against all three. Otherwise "no single component".
   b Noise: 2 x 2 of coefficients {I, E} x noise {NI, NE}. Coefficient share = mean effect of the coefficients / (H(I,NI) - H(E,NE)). Coefficients are the reason if share >= 0.7, noise if <= 0.3, else both.
4 All 110 triplets, each drive apart: Spearman rho of the in-drive s RMSE (whole drive) with the heading RMSE of the full recalibration. PASS if rho >= 0.6 on >= 6 of 8 drives. No p-value: triplets share stations.
   Also reported: rho with range and noise fixed, rho inside the 98 non-end triplets, rho for the out-zone error.
VERDICT "the out-zone s coefficients are the reason" only if 1, 2a, 2b AND 2c pass. 3 names the component, 4 is support. Anything else: "reason not confirmed", with what failed."""
import os, sys; os.environ['OPENBLAS_NUM_THREADS'] = '1'; sys.path.insert(0, '/home/user/w/c6x/code')
from other_drives import *
OUT = Path(__file__).resolve().parent.parent/'results'; AK = np.abs(KNOT)
I3 = [(i, 11, j) for i in range(11) for j in range(12, 22) if AK[i] < 1.2 and AK[j] < 1.2]; E3 = [(i, 11, j) for i in L for j in R]; A3 = [(i, 11, j) for i in range(11) for j in range(12, 22)]
assert (len(I3), len(E3), len(A3)) == (9, 12, 110)
Z = dict(**{'in': AK < 1.1}, mid=(AK >= 1.1) & (AK < 1.65), out=AK >= 1.65, midout=AK >= 1.1, out12=AK >= 1.05, out24=AK >= 2.25)
def polar(v): return v[0], np.hypot(v[1], v[2]), .5*np.arctan2(v[2], v[1])
def cart(c, a, p): return np.stack([c, a*np.cos(2*p), a*np.sin(2*p)])
def swap(v, w, z, parts='apo'):
    """knot coefficients v with zone z taken from w; parts: a amplitude, p phase, o offset."""
    (c, a, p), (C, A, P) = polar(v), polar(w); f = lambda x, y, k: np.where(z & (k in parts), y, x); return cart(f(c, C, 'o'), f(a, A, 'a'), f(p, P, 'p'))
def spred(v, dx, psi): return sum(np.interp(dx, KNOT, v[k])*q for k, q in enumerate((np.ones_like(psi), np.cos(2*psi), np.sin(2*psi))))
def refpose(name, start='data'):
    U, X, T = load(name, start); f = [np.interp(X[:, 0], T[:, 0], T[:, k]) for k in (1, 2, 3)]; ok = np.isfinite(X[:, 1]); return f[0][ok]-kern.AX, f[1][ok]-kern.AY, f[2][ok], X[ok, 1]
def drivefit(names):
    """22-knot coefficients from s and LiDAR pose of the given drives; weak smoothness prior, no sweep data."""
    A = np.zeros((66, 66)); b = np.zeros(66)
    for n in names:
        dx, _, psi, s = refpose(n); q = np.clip(dx, KNOT[0], KNOT[-1]); i = np.clip(np.searchsorted(KNOT, q, side='right')-1, 0, 20); w = (q-KNOT[i])/(KNOT[i+1]-KNOT[i]); B = np.stack([np.ones_like(psi), np.cos(2*psi), np.sin(2*psi)], 1); G = np.zeros((len(s), 66)); r = np.arange(len(s))
        for k in range(3): G[r, 22*k+i] = (1-w)*B[:, k]; G[r, 22*k+i+1] = w*B[:, k]
        A += G.T@G/len(s); b += G.T@s/len(s)
    D = np.kron(np.eye(3), np.diff(np.eye(22), 2, axis=0)); return np.linalg.solve(A+1e-3*D.T@D+1e-9*np.eye(66), b).reshape(3, 22)
def setup():
    D = Data(); c = {s: calibrate(s, D) for s in A3}; c22 = calibrate(range(22), D); return c, c22, {s: c[s]['fit'].coef(KNOT) for s in A3}, c22['fit'].coef(KNOT)
def f(a):
    name, start = a; c, c22, V, V22 = setup(); ss = lambda S: np.median([c[s]['ks']*c[s]['vs'] for s in S], 0); N = dict(N22=c22['ks']*c22['vs'], NI=ss(I3), NE=ss(E3)); mI = np.mean([V[s] for s in I3], 0); arms = []
    VD = drivefit([d for d, _ in JOBS[:8] if d != name])
    for nn in N:
        for k, S in (('I', I3), ('E', E3)): arms += [(k, s, nn, V[s]) for s in S]
        arms += [('22', (), nn, V22), ('drives', (), nn, VD), ('22+outI', (), nn, swap(V22, mI, Z['out']))]
        for z in Z: arms += [(f'I+{z}', s, nn, swap(V[s], V22, Z[z])) for s in I3]
        arms += [('I+outD', s, nn, swap(V[s], VD, Z['out'])) for s in I3]+[('E+outI', s, nn, swap(V[s], mI, Z['out'])) for s in E3]
        arms += [(f'I+out:{p}', s, nn, swap(V[s], V22, Z['out'], p)) for p in ('a', 'p', 'o', 'ap', 'ao', 'po') for s in I3]
    arms += [('all110', s, 'N22', V[s]) for s in A3]
    g = kern.cfg(c22); K = [{**g, 'ss': N[nn], 'prof': np.concatenate([v, np.gradient(v, KNOT, axis=1)]), 'lo': KNOT[0], 'hi': KNOT[-1]} for _, _, nn, v in arms]
    K += [kern.cfg(c22, 0, 0), kern.cfg(c22, 1, 0)]; arms += [('H0', (), '-', 0), ('H1', (), '-', 0)]; kern._IN[name] = load(name, start); o = kern.run(name, K)
    H = [dict(drive=name, start=start, arm=k, tri='-'.join(map(str, s)), noise=nn, head=np.median(o['head'][i]), xy=np.median(o['xy'][i]), mirror=int(o['mir'][i].sum())) for i, (k, s, nn, _) in enumerate(arms)]
    dx, dy, psi, s = refpose(name, start); b = np.abs(dx); B = dict(all=b >= 0, zin=b < 1.1, zmid=(b >= 1.1) & (b < 1.65), zout=b >= 1.65, b0=b < .6, b1=(b >= .6) & (b < 1.2), b2=(b >= 1.2) & (b < 1.8), b3=(b >= 1.8) & (b < 2.4), b4=b >= 2.4); Q = []
    for k, t, v in [('A3', x, V[x]) for x in A3]+[('22', (), V22), ('drives', (), VD)]:
        e = s-spred(v, dx, psi); Q.append(dict(drive=name, start=start, set=k, tri='-'.join(map(str, t)), cls='I' if t in I3 else 'E' if t in E3 else 'other' if t else k, **{z: np.sqrt(np.mean(e[m]**2)) if m.sum() > 20 else np.nan for z, m in B.items()}, **{'bias_'+z: np.mean(e[B[z]]) if B[z].sum() > 20 else np.nan for z in ('zin', 'zout')}))
    return H, Q, [dict(drive=name, start=start, n=len(s), **{z: m.mean() for z, m in B.items()}, zout_left=((b >= 1.65) & (dx < 0)).mean())]
if __name__ == '__main__':
    with Pool(4) as p: r = p.map(f, JOBS, chunksize=1)
    for i, n in enumerate(('heading_arms', 'drive_s_error', 'zone_share')): pd.DataFrame(sum([q[i] for q in r], [])).to_csv(OUT/f'{n}.csv', index=False)
