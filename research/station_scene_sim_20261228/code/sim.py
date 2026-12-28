"""One scene: simulated station sweep -> station model, V, kappa -> filter on the eight drives. usage: sim.py <tag> <cond,cond,..|meas> <noise from> <to>"""
import os, sys; os.environ['OPENBLAS_NUM_THREADS'] = '1'; from scenes import *
TAG = sys.argv[1]; Z, KS = SC[TAG]; os.environ['C6'] = str(SCN/TAG); sys.path[:0] = ['/home/user/w/c6x/code', '/mnt/project-files/kappa_fixed_paper_20261228/code']
from kapset import *; from scenes import *; import time
from scipy.linalg import cho_factor, cho_solve, cholesky
assert abs(H-(Z-TAGZ)) < 1e-9 and str(C6) == os.environ['C6']
with np.load(W/'learn.npz') as f_: E_ = {k: f_[k] for k in f_.files}
GS, GR = (dict(zip(('v', 'Lp', 'Lx'), E_[k])) for k in ('GS', 'GR')); SIG, TB0, TB1 = float(E_['sig']), float(E_['b0']), float(E_['b1']); ED0 = E_['EDGES']; A0 = (E_['PX'], E_['PY'], E_['PSI']); PYR = POSES.y_m.to_numpy()-AY_MAP; PSIR = np.deg2rad(PD_)
SETS_ = SYM+[('nominal22', tuple(range(22)))]
gen = lambda *k: np.random.default_rng([SEED, *k])
def cov(a, b, G): dp = np.abs((a[2][:, None]-b[2][None]+np.pi) % (2*np.pi)-np.pi); return G['v']*np.exp(-np.rad2deg(dp)/G['Lp']-np.hypot(a[0][:, None]-b[0][None], a[1][:, None]-b[1][None])/G['Lx'])
class Field:
    """Gaussian field at poses P given values at poses A (values passed at draw time)."""
    def __init__(s, P, A, G): K = cov(A, A, G); K[np.diag_indices(len(K))] += .02*G['v']; X = cov(P, A, G); s.W = cho_solve(cho_factor(K, lower=True), X.T).T; S = cov(P, P, G)-X@s.W.T; S = .5*(S+S.T); S[np.diag_indices(len(S))] += 1e-6*G['v']+1e-9; s.L = cholesky(S, lower=True, overwrite_a=True).astype(np.float32)
    def draw(s, e, g): return s.W@e+s.L@g.standard_normal(len(s.L)).astype(np.float32)
def q0(cond, x, y, p):
    """pose in the base corridor at which the measured difference is read"""
    if cond == 'angle': f = H0/H; return x*f, y*f, p
    return np.clip(x, A0[0].min(), A0[0].max()), y, p
harm = lambda x, p: (basis(np.rad2deg(p))*np.stack([np.interp(x, E_['nodes'], c) for c in E_['CD'].T], 1)).sum(1)
def dev(g, x): z = np.digitize(np.abs(x), ED0); o = np.empty(len(x)); [o.__setitem__(z == q, g.choice(E_['DS'][E_['ZS'] == q], (z == q).sum())) for q in range(3)]; return o
def swdata(base, noise, label):
    """Data() with pose s = base and packet deviations from noise(poses of the packets)"""
    D = Data()
    for i, v in enumerate(D.v):
        ix = np.flatnonzero(PV == i); e = noise(ix[v['ta']]); e[~np.isfinite(v['s'])] = np.nan; v['s'] = np.clip(base[ix][v['ta']]+e, -1, 1); e = v['s']-base[ix][v['ta']]; q = pd.Series(e).groupby(v['ta']); v['sd'] = q.std().to_numpy(); v['sp'] = base[ix]+q.mean().reindex(range(len(ix))).fillna(0).to_numpy(); v['c'] = np.linalg.lstsq(v['B'], v['sp'], rcond=None)[0]
    D.label = label; return D
def same(a, b):
    if a != b: raise SystemExit(f'LABEL MISMATCH: station model {a}, s {b}')
FRC = {}
def model(D):
    """station models, V and rho parameters of all sets; range part does not depend on s"""
    o = []
    for n, s in SETS_:
        c = calibrate(s, D)
        if n not in FRC: FRC[n] = fit_r(s, c['b0'], c['b1'])
        c.pop('fit'); o.append((c, fit_s(D, s), FRC[n]))
    return dict(label=D.label, C=o, Fs=fit_s(D, range(22), 'visit'), Fr=FRC['nominal22'])
RTS = lambda job: np.load(OUT/'rt'/TAG/f'{job}.npz')['s']
def sweepworld(cond):
    if cond == 'rt': return None
    P = q0(cond, PX, PYR, PSIR); return P, Field(P, A0, GS), harm(P[0], P[2])
def sweep(cond, k, S=None):
    """simulated sweep of noise set k; returns Data and the drawn remainder at the sweep poses"""
    g = gen(31, CONDS.index(cond), k); b = RTS('sweep')
    if cond == 'rt': return swdata(b, lambda i: g.normal(0, SIG, len(i)), (TAG, cond, k)), None
    P, F, hm = S; e = F.draw(E_['ES'], g); return swdata(np.clip(b+hm+e, -1, 1), lambda i: dev(g, P[0][i]), (TAG, cond, k)), e
def drive(name):
    U, X, T = load(name, 'data'); U, T = U.copy(), T.copy(); U[:, 1] *= KS; T[:, 1] += (KS-1)*(T[:, 1]-kern.AX); T[:, 2] += (KS-1)*(T[:, 2]-kern.AY); f = [np.interp(X[:, 0], T[:, 0], T[:, j]) for j in (1, 2, 3)]; return U, X, T, (f[0]-kern.AX, f[1]-kern.AY, f[2])
def filt(name, U, X, T, m, label, noise):
    same(m['label'], label); kern._IN[name] = (U, X, T); ps, pr = Path_(U, X[:, 0], 100), Path_(U, X[np.isfinite(X[:, 2]), 0], 50); ks, kr = ps.kappa(m['Fs']), pr.kappa(m['Fr']); c22 = {**m['C'][-1][0], 'kr': kr}; cf, lab = [kern.cfg(c22, 0, 0), kern.cfg(c22, 1, 0)], [('DR', '-', 0, 0), ('DR+range', 'full', 0, kr)]
    for (n, _), (c, fs, fr) in zip(SETS_, m['C']):
        for a, x, y in (('full', ks, kr), ('own', ps.kappa(fs), pr.kappa(fr))): cf.append(kern.cfg({**c, 'ks': x, 'kr': y})); lab.append((n, a, x, y))
    o = kern.run(name, cf); return [dict(scene=label[0], cond=label[1], drive=name, noise=noise, set=n, arm=a, ks=x, kr=y, head=np.median(o['head'][i]), xy=np.median(o['xy'][i]), mirror=int(o['mir'][i].sum())) for i, (n, a, x, y) in enumerate(lab)]
def rangeobs(name, P, X, F, k):
    g = gen(41, DRV.index(name), k); L_, f = slant(P[0], P[1]); z = np.digitize(np.abs(P[0]/KS), ED0); d = np.array([g.choice(E_['DR'][E_['ZR'] == q]) for q in z]); e = np.isfinite(E_['ER']); r = L_+TB0+TB1*f+F.draw(E_['ER'][e], g)+d+g.normal(0, float(E_['SREP'])); r[~np.isfinite(X[:, 2])] = np.nan; return r
def fdrive(a):
    name, conds, ks, M = a; U, X, T, P = drive(name); e = np.isfinite(E_['ER']); FRG = Field((P[0]/KS, P[1]/KS, P[2]), tuple(v[e] for v in A0), GR); R = []; rs = [rangeobs(name, P, X, FRG, k) for k in ks]; del FRG; srt = RTS(name); assert len(srt) == len(X)
    for cond in conds:
        if cond != 'rt': P1 = q0(cond, *P); Q1 = q0(cond, PX, PYR, PSIR); F = Field(P1, tuple(np.r_[u, v] for u, v in zip(A0, Q1)), GS); hm = harm(P1[0], P1[2])
        for k, r in zip(ks, rs):
            g = gen(32, CONDS.index(cond), DRV.index(name), k); m, eb = M[cond, k]; s = srt+g.normal(0, SIG, len(srt)) if cond == 'rt' else srt+hm+F.draw(np.r_[E_['ES'], eb], g)+dev(g, P1[0]); s = np.clip(s, -1, 1); s[~np.isfinite(X[:, 1])] = np.nan; R += filt(name, U, np.c_[X[:, 0], s, r], T, m, (TAG, cond, k), k)
    return R
_SW = {}
def fmodel(a): cond, k = a; _SW.setdefault(cond, sweepworld(cond)) if cond not in _SW else None; D, e = sweep(cond, k, _SW[cond]); return a, (model(D), e)
def fmeas(name): D = Data(); D.label = 'meas'; m = model(D); U, X, T, _ = drive(name); return filt(name, U, X, T, m, 'meas', 0)
if __name__ == '__main__':
    t0 = time.time(); what = sys.argv[2]
    if what == 'meas':
        with Pool(4) as p: R = sum(p.map(fmeas, DRV, chunksize=1), [])
        pd.DataFrame(R).to_csv(OUT/'results/gate3_measured.csv', index=False)
    else:
        conds = what.split(','); ks = range(int(sys.argv[3]), int(sys.argv[4]))
        with Pool(4) as p:
            M = dict(p.map(fmodel, [(c, k) for c in conds for k in ks], chunksize=5)); print(TAG, 'station models', round(time.time()-t0), 's', flush=True); R = []
            for q in p.imap_unordered(fdrive, [(n, (c,), ks, {a: b for a, b in M.items() if a[0] == c}) for n in DRV for c in conds], chunksize=1): R += q; print(TAG, q[0]['drive'], q[0]['cond'], round(time.time()-t0), 's', flush=True)
        pd.DataFrame(R).to_csv(OUT/f'results/raw_{TAG}_{"-".join(conds)}_{ks[0]}-{ks[-1]}.csv.gz', index=False)
    print('done', round(time.time()-t0), 's')
