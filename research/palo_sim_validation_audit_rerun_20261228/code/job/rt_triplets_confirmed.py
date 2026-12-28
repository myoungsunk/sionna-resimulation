"""Nadir + two stations at the same distance (10 symmetric triplets), RT s. Written 2026-12-28 BEFORE any RT drive result was seen.
Seen before: the measured table of the same triplets (step between 1.5 and 1.8 m), and static RT/measured held-out errors by placement class (another plan's notes).

World: RT s at every transaction (rt_s.py), interpreted with a station model fitted to RT s of the sweep. Measured and kept as they are: gyro, odometry, range,
reference track, missing s, range model, V_r, kappa_r. So H0 and H1 are identical to the measured table. No amplitude correction (W1, W2 are not approved).
Noise: white, sigma = the measured in-pose packet sigma of the 22-station sweep, on sweep packets and drive transactions; sweep pose s = RT s + mean packet noise.
5 noise sets x the paper's 20 filter seeds; a drive's value = median over sets of the 20-seed median. coefficients, V_s, kappa_s recomputed from the retained RT stations by calib.calibrate unchanged.
Per triplet: heading, position, number of drives (of 8) below min(H0, H1) in both, static held-out s RMSE (noise-free RT pose s at the unused stations).
Reading rule:
  same boundary  : the first d from which every larger d wins on >= 6 of 8 drives is 1.5, 1.8 or 2.1 m AND the largest drop of the 8-drive mean heading between neighbours is at 1.5->1.8 (measured: both hold at 1.8)
  otherwise      : the RT does not show the boundary; say where it lies instead.
  far ends better: mean heading over d >= 1.8 below mean over d <= 1.5 (direction only)."""
import os, sys; os.environ['OPENBLAS_NUM_THREADS'] = '1'; sys.path.insert(0, '/home/user/w/v2/c6x/code')
from other_drives import *
R = Path('/home/user/w/rt'); OUT = Path('/mnt/project-files/psi0_cause_20261228')
T = [(11-k, 11, 11+k) for k in range(1, 11)]; NS = 5; SW = np.load(R/'s2/sweep.npz')['s']
def rtdata(seed, sg):
    """Data() with RT s; sg=0 gives the noise-free poses for the static check."""
    D = Data(); g = np.random.default_rng([20261228, 1, seed]); row = {n: np.flatnonzero((POSES.station == n).to_numpy()) for n in VIS.station}
    for v, n in zip(D.v, VIS.station):
        i = row[n]; assert np.allclose(POSES.s_PRIMARY.to_numpy()[i], v['sp'], equal_nan=True); e = g.normal(0, 1, len(v['s']))*sg; e[~np.isfinite(v['s'])] = np.nan
        s = SW[i][v['ta']]+e; q = pd.Series(e).groupby(v['ta']); v['s'] = s; v['sd'] = q.std().to_numpy(); v['sp'] = SW[i]+q.mean().reindex(range(len(i))).fillna(0).to_numpy()
        v['c'] = np.linalg.lstsq(v['B'], v['sp'], rcond=None)[0]
    return D
def f(a):
    name, sd = a; M = Data(); m22 = calibrate(range(22), M); sg = m22['sig']; D = rtdata(sd, sg); D0 = rtdata(sd, 0.); S = T+[tuple(range(22))]; C = [calibrate(s, D) for s in S]
    U, X, Tr = load(name, 'data'); s = np.load(R/f's2/{name}.npz')['s']; assert len(s) == len(X); X = X.copy(); bad = ~np.isfinite(X[:, 1]); X[:, 1] = s+np.random.default_rng([20261228, 2, sd, len(s)]).normal(0, sg, len(s)); X[bad, 1] = np.nan
    kern._IN[name] = (U, X, Tr); o = kern.run(name, [kern.cfg(m22, 0, 0), kern.cfg(m22, 1, 0)]+[kern.cfg(c) for c in C]); lab = ['H0', 'H1']+[f'{(KNOT[q[2]]-KNOT[q[0]])/2:.1f}' for q in T]+['22']
    return [dict(drive=name, noise=sd, set=k, head=np.median(o['head'][i]), xy=np.median(o['xy'][i]), mirror=int(o['mir'][i].sum()), static=np.nan if i < 2 else heldout(C[i-2], S[i-2], D0), ks=np.nan if i < 2 else C[i-2]['ks'], vs_far=np.nan if i < 2 else C[i-2]['vs'][2]) for i, k in enumerate(lab)]
if __name__ == '__main__':
    J = [(d, n) for d, _ in JOBS[:8] for n in range(NS)]
    with Pool(4) as p: d = pd.DataFrame(sum(p.map(f, J, chunksize=1), []))
    (OUT/'results').mkdir(exist_ok=True); d.to_csv(OUT/'results/rt_triplets_confirmed.csv', index=False)
