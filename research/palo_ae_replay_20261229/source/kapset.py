"""Paper numbers of the reduced calibration with BOTH kappas corrected (MSK, 2026-12-28: "그러면 이 걸로 픽스하자"). Rules written before any subset result with the new kappas.
Seen before: 22-station results of the eight drives with the new kappas (branch project-thread-x444zd, 04467f4), everything with the old ones.

kappa formula = kappa_fix/kfix.py (s) and kappa_range/rfix.py (range), unchanged: rho = w exp(-k/tau) exp(-dpsi/Lpsi) exp(-d/Lx), summed over 30 s along the odometry of each drive. V_s, V_r, coefficients: retained stations, as before.
ARMS old  : kappa from lag one of the retained stations (as in the draft).
     full : rho parameters of the whole sweep (22 stations, the fixed setting). Uses information of stations that a reduced calibration would not have.
     own  : rho parameters from the retained stations only. Lx needs stations 0.2-1.2 m apart. If the retained set has no such pair, the error is taken as fixed to the pose and as NOT decaying with distance (Lx infinite). That can only enlarge kappa.
     ownL : as own, but Lx comes from the whole sweep (one length, taken as known beforehand).
DR+range uses kappa_r of the 22 stations, old and new. "Win" = heading and position below DR and below DR+range of the SAME kappa.
CHECKS repeated: (1) rule of three: median of the 12 nadir+ends triplets wins on every drive; (2) inner worse than ends; (3) symmetric triplets: boundary at 1.8 m = largest neighbour drop of the 8-drive mean at 1.5->1.8 AND >= 6 wins at every d >= 1.8;
 (4) no two-station rule wins on every drive; (5) nadir only loses to DR. Each is reported as kept or changed for old, full and own.
Metric, start, seeds, sets: as in sparse_calibration_20261224 and two_station_calibration_20261228 (RMSE at radio epochs, 20 seeds). The branch above scores on a 1 s grid from the box/window start, so its values differ slightly."""
import os, sys; os.environ['OPENBLAS_NUM_THREADS'] = '1'; sys.path.insert(0, '/home/user/w/v2/c6x/code')
from other_drives import *; from subsets import random_sets; from models import Fit
from scipy.optimize import least_squares
from itertools import combinations
OUT = Path(__file__).resolve().parent.parent/'results'; LAG = np.array([1, 2, 3, 5, 8, 12, 16, 20, 25]); RLAG = np.array([1, 2, 3, 5, 7, 10, 14]); GAP = 40; BINS = ((.2, .4), (.4, .7), (.7, 1.2))
VI = {n: i for i, n in enumerate(VIS.station)}; PV = POSES.station.map(VI).to_numpy(); order = np.argsort(PV, kind='stable'); PD_, PX = POSES.psi_deg.to_numpy(), POSES.dx_m.to_numpy(); PST = VST[PV]; prow = {k: i for i, k in enumerate(POSES.pose_row)}
_l = LEGA.sort_values(['pose_row', 'txn']); RROW = _l.pose_row.map(prow).to_numpy(); RD = _l.range_direct_m.to_numpy(); RL_, RF_ = slant(PX, POSES.y_m.to_numpy()-AY_MAP)
I_, J_ = np.triu_indices(len(PX), 1); DP = np.abs((PD_[I_]-PD_[J_]+180) % 360-180); DD = np.abs(PX[I_]-PX[J_]); SAME = PV[I_] == PV[J_]
S10 = [np.flatnonzero(SAME & (np.abs(DP-10*d) < 2.6)) for d in (1, 2, 3)]; F10 = [np.flatnonzero(~SAME & (DP < 2.6) & (DD >= a) & (DD < b)) for a, b in BINS]
def corr(e, row, lags): v = np.nanmean(e**2); return v, np.array([np.nanmean((e[k:]*e[:-k])[row[k:] == row[:-k]])/v for k in lags])
def pairs(bb, sets, keep):
    o = []
    for s in sets: m = s[keep[I_[s]] & keep[J_[s]]]; o.append((np.nanmean(bb[I_[m]]*bb[J_[m]]), DD[m].mean(), len(m)) if len(m) >= 10 else (np.nan, np.nan, 0))
    return np.array(o)
def tail(v, w, tau, b, h, gapn, keep, near_rule):
    n = np.array([1, 2, 3]); av = (np.sinh(h)/h)**2; cp = pairs(b, S10, keep)[:, 0]/v; Lp = np.exp(least_squares(lambda q: w*av*np.exp(-n*gapn/tau-10*n*np.exp(-q[0]))-cp, [np.log(20)], bounds=(0, np.log(1e4))).x[0]); Lx = np.inf
    if np.isinf(tau):
        c = pairs(b, F10, keep); k = np.isfinite(c[:, 0])
        if k.any(): Lx = np.exp(least_squares(lambda q: w*np.exp(-c[k, 1]*np.exp(-q[0]))-c[k, 0]/v, [np.log(.3)], bounds=(np.log(.01), np.log(100))).x[0])
    return dict(w=w, tau=tau, Lpsi=Lp, Lx=Lx, v=v)
def fit_s(D, keep, fold='station'):
    V = [(i, q) for i, q in enumerate(D.v) if q['st'] in keep]; st = np.array([q['st'] for _, q in V]); p = np.full(len(PX), np.nan); sp = p.copy(); e, row = [], []
    for j, (i, q) in enumerate(V):
        k = np.ones(len(V), bool) if len(keep) == 1 else (st != st[j]) if fold == 'station' else np.arange(len(V)) != j; pr = Fit([V[a][1] for a in np.flatnonzero(k)], 'K3', False).pred(q['px'], q['p']); ix = np.flatnonzero(PV == i); sp[ix] = q['sp']-pr; e.append(q['s']-pr[q['ta']]); row.append(ix[q['ta']])
    e, row = np.concatenate(e), np.concatenate(row); v, c = corr(e, row, LAG); f = least_squares(lambda q: q[0]*np.exp(-LAG*np.exp(-q[1]))-c, [.8, np.log(50)], bounds=([0, 0], [1, 12])).x; w, tau = f[0], np.exp(f[1]); tau = np.inf if tau > 300 else tau
    return tail(v, w, tau, sp, 15/tau if np.isfinite(tau) else 1e-9, GAP, np.isfinite(sp), None)
def fit_r(keep, b0, b1):
    kp = np.isin(PST, list(keep)); m = kp[RROW]; e = RD[m]-(RL_+b0+b1*RF_)[RROW[m]]; row = RROW[m]; e = e-np.nanmean(e); v, c = corr(e, row, RLAG); b = pd.Series(e).groupby(row).mean().reindex(range(len(PX))).to_numpy(); fc = pairs(b, F10, np.isfinite(b)); near = next((x/v for x, _, n in fc if n), np.inf)
    if near > .1: tau, w = np.inf, c.mean()
    else: q = least_squares(lambda q: q[0]*np.exp(-RLAG*np.exp(-q[1]))-c, [.6, np.log(15)], bounds=([0, 0], [1, 12])).x; w, tau = q[0], np.exp(q[1])
    return tail(v, w, tau, b, 7.5/tau if np.isfinite(tau) else 1e-9, GAP/2, np.isfinite(b), None)
class Path_:
    """odometry path of a drive; mean of exp(-dpsi/Lpsi - d/Lx) at each lag."""
    def __init__(s, U, t, K):
        dt = np.diff(U[:, 0]); y = np.r_[0, np.cumsum(.5*(U[1:, 2]+U[:-1, 2])*dt)]; ym = np.r_[0, .5*(y[1:]+y[:-1])]; x = np.cumsum(U[:, 1]*np.cos(ym)); z = np.cumsum(U[:, 1]*np.sin(ym)); t = t[(t >= U[0, 0]) & (t <= U[-1, 0])]; a, b, c = (np.interp(t, U[:, 0], v) for v in (x, z, y)); s.n = len(t); s.L = [(np.rad2deg(np.abs((c[k:]-c[:-k]+np.pi) % (2*np.pi)-np.pi)).astype(np.float32), np.hypot(a[k:]-a[:-k], b[k:]-b[:-k]).astype(np.float32)) for k in range(1, min(K+1, s.n))]
    def kappa(s, F): return float(1+2*sum(F['w']*np.exp(-k/F['tau'])*np.exp(-dp/F['Lpsi']-d/F['Lx']).sum() for k, (dp, d) in enumerate(s.L, 1))/s.n)
END = set(L+R); P2 = [('both_ends', (i, j)) for i in L for j in R]+[('nadir_end', tuple(sorted((11, i)))) for i in L+R]
SYM = [(f'sym{k}', (11-k, 11, 11+k)) for k in range(1, 11)]
def sets_for(name, start): return SETS+P2+([(f'random{n}', s) for _, n, s in random_sets()] if start == 'box' and name != 'B' else [])
def prep(D, S):
    """calibration and rho parameters of every set (drive independent)."""
    o = []
    for _, s in S: c = calibrate(s, D); o.append((c, fit_s(D, s), fit_r(s, c['b0'], c['b1'])))
    return o
def arms(U, X, C, Fs, Fr):
    """kappas of the four arms for one drive. Fs, Fr: whole-sweep parameters."""
    ps, pr = Path_(U, X[:, 0], 100), Path_(U, X[np.isfinite(X[:, 2]), 0], 50); ks, kr = ps.kappa(Fs), pr.kappa(Fr); o = []
    for c, fs, fr in C:
        o += [('old', c['ks'], c['kr']), ('full', ks, kr), ('own', ps.kappa(fs), pr.kappa(fr)), ('ownL', ps.kappa({**fs, 'Lx': min(fs['Lx'], Fs['Lx']) if np.isinf(fs['tau']) else np.inf}), pr.kappa({**fr, 'Lx': min(fr['Lx'], Fr['Lx']) if np.isinf(fr['tau']) else np.inf}))]
    return o, ks, kr
def runset(name, start, U, X, T, S, C, Fs, Fr, c22, extra={}):
    kern._IN[name] = (U, X, T); K, ks, kr = arms(U, X, C, Fs, Fr); cf = [kern.cfg(c22, 0, 0), kern.cfg(c22, 1, 0), kern.cfg({**c22, 'kr': kr}, 1, 0)]+[kern.cfg({**C[i//4][0], 'ks': a, 'kr': b}) for i, (_, a, b) in enumerate(K)]; lab = [('H0', (), '-', 0, 0), ('H1', (), 'old', 0, c22['kr']), ('H1', (), 'full', 0, kr)]+[(*S[i//4], *k) for i, k in enumerate(K)]; R = []
    for i in range(0, len(cf), 400):
        o = kern.run(name, cf[i:i+400]); R += [dict(drive=name, start=start, set=k, stations='-'.join(map(str, s)), arm=a, ks=x, kr=y, head=np.median(o['head'][j]), xy=np.median(o['xy'][j]), mirror=int(o['mir'][j].sum()), nees3=np.median(o['nees'][j]), **extra) for j, (k, s, a, x, y) in enumerate(lab[i:i+400])]
    return R
def f(a):
    name, start = a; S = sets_for(name, start); U, X, T = load(name, start); D = Data(); c22 = calibrate(range(22), D); Fs = fit_s(D, range(22), 'visit'); Fr = fit_r(range(22), c22['b0'], c22['b1']); return runset(name, start, U, X, T, S, prep(D, S), Fs, Fr, c22)
if __name__ == '__main__':
    D = Data(); c22 = calibrate(range(22), D); Fs = fit_s(D, range(22), 'visit'); print('s', Fs); Fr = fit_r(range(22), c22['b0'], c22['b1']); print('range', Fr); print('target s .8014 inf 13.9762 .2276 | range .7157 inf 12.6837 .4733')
    for n, s in SYM+[('ends', L[:1]+[11]+R[-1:])]: c = calibrate(s, D); g = lambda F: {k: round(float(v), 3) for k, v in F.items()}; print(n, s, g(fit_s(D, s)), g(fit_r(s, c['b0'], c['b1'])))
    for n, st in JOBS: U, X, T = load(n, st); print(n, st, 'kappa s %.2f range %.2f' % (Path_(U, X[:, 0], 100).kappa(Fs), Path_(U, X[np.isfinite(X[:, 2]), 0], 50).kappa(Fr)))
