"""Radio worlds of B0. Everything is learned from the station sweep (measured and RT); no drive error enters."""
import os, sys; os.environ['OPENBLAS_NUM_THREADS'] = '1'
sys.path[:0] = ['/home/user/w/job', '/home/user/w/c6x/code', '/mnt/project-files/kappa_fixed_paper_20261228/code', '/mnt/project-files/psi0_cause_20261228/code']
from kapset import *; import rt_triplets_confirmed as Q; import kernx
from scipy.linalg import cho_factor, cho_solve, cholesky
RT = Path('/home/user/w/rt/s2'); DRV = ['Loop', 'B', 'b_seam055', 'c2a', 'c2s', 'Zigzag', 'c2orig', 'c2t']
PSI = np.deg2rad(PD_); PY = POSES.y_m.to_numpy()-AY_MAP; SM = POSES.s_PRIMARY.to_numpy(); SW = np.load(RT/'sweep.npz')['s']; Bp = basis(PD_)
nodes = np.array([PX[PST == k].mean() for k in range(22)]); assert np.all(np.diff(nodes) > 0)
CD = np.array([np.linalg.lstsq(Bp[PST == k], (SM-SW)[PST == k], rcond=None)[0] for k in range(22)])   # measured - RT harmonics
harm = lambda dx, psi: (basis(np.rad2deg(psi))*np.stack([np.interp(dx, nodes, c) for c in CD.T], 1)).sum(1)
ES = SM-SW-(Bp*CD[PST]).sum(1)
M = Data(); C22 = calibrate(range(22), M); FS, FR = fit_s(M, range(22), 'visit'), fit_r(range(22), C22['b0'], C22['b1'])
_e = RD-(RL_+C22['b0']+C22['b1']*RF_)[RROW]; ER = pd.Series(_e).groupby(RROW).mean().reindex(range(len(PX))).to_numpy(); DR_ = _e-ER[RROW]; ZR = np.digitize(np.abs(PX[RROW]), EDGES)
POLP = np.concatenate([np.flatnonzero(PV == i)[v['ta']] for i, v in enumerate(M.v)]); POLS = np.concatenate([v['s'] for v in M.v]); g_ = np.isfinite(POLS); DS_ = (POLS-SM[POLP])[g_]; ZS = np.digitize(np.abs(PX[POLP[g_]]), EDGES)
def expfit(e):
    v = np.nanmean(e**2); ok = np.isfinite(e); c = pairs(e, S10, ok)[:, 0]/v; L = np.exp(least_squares(lambda q: np.exp(-np.array([10, 20, 30])/np.exp(q[0]))-c, [np.log(15)]).x[0]); f = pairs(e, F10, ok); Lx = np.exp(least_squares(lambda q: np.exp(-f[:, 1]/np.exp(q[0]))-f[:, 0]/v, [np.log(.3)], bounds=(np.log(.01), np.log(100))).x[0]); return dict(v=v, Lp=L, Lx=Lx, c10=c, cx=f[:, 0]/v)
def cov(a, b, G): dp = np.abs((a[2][:, None]-b[2][None]+np.pi) % (2*np.pi)-np.pi); return G['v']*np.exp(-np.rad2deg(dp)/G['Lp']-np.hypot(a[0][:, None]-b[0][None], a[1][:, None]-b[1][None])/G['Lx'])
class Field:
    """Gaussian field given its values at the sweep poses."""
    def __init__(s, P, e, G):
        k = np.isfinite(e); A = (PX[k], PY[k], PSI[k]); K = cov(A, A, G); K[np.diag_indices(len(K))] += .02*G['v']; c = cho_factor(K, lower=True); X = cov(P, A, G); s.mu = X@cho_solve(c, e[k]); W = cho_solve(c, X.T); S = cov(P, P, G)-X@W; S = .5*(S+S.T); S[np.diag_indices(len(S))] += 1e-6*G['v']+1e-9; s.L = cholesky(S, lower=True, overwrite_a=True).astype(np.float32); s.frac = 1-np.trace(S)/len(S)/G['v']
    def draw(s, rng): return s.mu+s.L@rng.standard_normal(len(s.mu)).astype(np.float32)
GS, GR = expfit(ES), expfit(ER)
rm = np.array([np.median(RNG[RNG.new_name == n].rng) for n in VIS.station]); SREP = np.sqrt(np.sum([np.var(rm[VST == k], ddof=1)*(np.sum(VST == k)-1) for k in range(22) if np.sum(VST == k) > 1])/np.sum([np.sum(VST == k)-1 for k in range(22)]))
def pose(name):
    U, X, T = load(name, 'data'); f = [np.interp(X[:, 0], T[:, 0], T[:, k]) for k in (1, 2, 3)]; return U, X, T, (f[0]-kern.AX, f[1]-kern.AY, f[2])
if __name__ == '__main__':
    print('sweep meas-RT rms %.3f, after harmonics %.3f' % (np.sqrt(np.mean((SM-SW)**2)), np.sqrt(np.mean(ES**2)))); print('s field', GS); print('range field', GR, 'mean', np.nanmean(ER)); print('sigma_rep range %.4f' % SREP, {k: np.round(rm[VST == k], 3).tolist() for k in range(22) if np.sum(VST == k) > 1})
    print('in-pose sd s by zone', [DS_[ZS == z].std().round(3) for z in range(3)], 'range', [np.nanstd(DR_[ZR == z]).round(3) for z in range(3)])
    for n, e in (('s', ES), ('r', ER)): print(n, 'corr at 10..180 deg', [round(pairs(e, [np.flatnonzero(SAME & (np.abs(DP-d) < 2.6))], np.isfinite(e))[0, 0]/np.nanmean(e**2), 2) for d in (10, 20, 30, 40, 60, 90, 120, 150, 177)])
    print('repeat visits s pose corr', [round(np.corrcoef(*(lambda a, b: (ES[a][[np.argmin(np.abs((PD_[a]-q+180) % 360-180)) for q in PD_[b]]], ES[b]))(np.flatnonzero(PV == i), np.flatnonzero(PV == j)))[0, 1], 2) for k in range(22) for i, j in combinations(np.flatnonzero(VST == k), 2)])
