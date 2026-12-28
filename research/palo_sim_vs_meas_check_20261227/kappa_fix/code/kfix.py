"""Corrected kappa_s from the station sweep, tested on RT virtual drives first and on measured drives second.
FIXED 2026-12-28 BEFORE any heading error with the corrected kappa was computed. Nothing below is chosen from a heading error.

FORMULA (sweep errors only: packet s minus the prediction from the other sweeps, as in the C6 step; V_s is unchanged)
 rho(k, dpsi, d) = w exp(-k/tau) exp(-dpsi/Lpsi) exp(-d/Lx)      k packets apart, turned by dpsi, moved by d
 1 w, tau : least squares on the correlation inside one stop, lags 1,2,3,5,8,12,16,20,25 packets. A stop has 30 packets, so a tau above 300 cannot be told from 'never' and is set to infinity (error fixed to the pose).
 2 Lpsi   : neighbouring stops of one sweep, 10, 20 and 30 deg apart, after the decay tau already explains.
 3 Lx     : same yaw at other stations 0.2-1.2 m away, only when tau is infinite. With a finite tau the stations are too far apart in time to show Lx, and it stays infinite.
 kappa of a drive = 1 + 2 mean over packets of sum_{k=1..100} rho(k, dpsi, d), with dpsi and d from odometry (motion input only, no reference pose).
 One constant per drive. OLD = (1+r1)/(1-r1).

RT TEST on the 48 development routes (seen before, so new random draws 20-39 for motion, s, range and sweeps). The 192 confirmation routes stay closed. s is read with the station model fitted in the same RT world.
 World T: the existing generator, error persists in TIME. The virtual sweep now lets that error run on between stops (10 packets per turn) instead of a fresh draw per stop, because the drive does. The old fresh-draw sweep is reported as a sensitivity.
 World P: RT s + an error field fixed to the POSE (yaw, x, y) with the measured sweep's Lpsi and Lx, white packet noise of the measured share (1-w), 3 % missing. Field size set so that the virtual sweep has the measured sweep's mean square error. Sweep and drive read the same field.
 P1 polarization beats range only: G = H1 - fixed >= 0 and at least 4 of 6 blocks positive
 P2 new beats old: mean paired old - new > 0 and positive in at least 5 of 6 blocks
 P3 long routes (virtual s on the driven Loop, B, Zigzag, measured range, draws 20-39): median paired old - new >= -0.5 deg on each route, and median fixed below median H1 on each
MEASURED (Loop, B, Zigzag: x4 kappa already seen; b_seam055, c2a, c2s, c2t, c2orig: never run with another kappa here). PRIMARY power calibration, 22 stations, measured range.
 R1 mean old - new over eight drives > 0       R2 no drive worse by more than 0.5 deg
 R3 on the five unseen drives: mean > 0 and at least 3 of 5 better      R4 still below H1 wherever old was
ADOPT is recommended only if P1, P2 (both worlds), P3 and R1-R4 all pass. Otherwise the failing item is named and nothing is recommended."""
import sys, os; from pathlib import Path
sys.path.insert(0, str(Path(__file__).parents[2]/'why48/code')); from why import *; from sweepacf import pred
from scipy.optimize import least_squares
O = Path(__file__).parents[1]/'out'; LAG = np.array([1, 2, 3, 5, 8, 12, 16, 20, 25]); GAP = 40; st_ = PO.station.values; psi_ = PO.psi_deg.values; dx_ = PO.dx_m.values
I_, J_ = np.triu_indices(895, 1); DP = abs((psi_[I_]-psi_[J_]+180) % 360-180); DD = abs(dx_[I_]-dx_[J_]); SAME = st_[I_] == st_[J_]
def sweepfit(sp, row, sk):
    p = pred(sp); e = sk-p[row]; v = np.nanmean(e**2); c = []
    for k in LAG: m = row[k:] == row[:-k]; c.append(np.nanmean((e[k:]*e[:-k])[m])/v)
    f = least_squares(lambda q: q[0]*np.exp(-LAG*np.exp(-q[1]))-c, [.8, np.log(50)], bounds=([0, 0], [1, 12])); w, tau = f.x[0], np.exp(f.x[1]); tau = np.inf if tau > 300 else tau
    b = sp-p; bb = b[I_]*b[J_]/v; h = 15/tau if np.isfinite(tau) else 1e-9; av = (np.sinh(h)/h)**2; n = np.array([1, 2, 3]); cp = np.array([np.nanmean(bb[SAME & (abs(DP-10*d) < 2.6)]) for d in n])
    g = least_squares(lambda q: w*av*np.exp(-n*GAP/tau-10*n*np.exp(-q[0]))-cp, [np.log(20)], bounds=(0, np.log(1e4))); Lp = np.exp(g.x[0]); Lx = np.inf; cx = None
    if np.isinf(tau): E = [(.2, .4), (.4, .7), (.7, 1.2)]; k = [~SAME & (DP < 2.6) & (DD >= a) & (DD < b_) for a, b_ in E]; cx = np.array([np.nanmean(bb[m]) for m in k]); xm = np.array([DD[m].mean() for m in k]); Lx = np.exp(least_squares(lambda q: w*np.exp(-xm*np.exp(-q[0]))-cx, [np.log(.3)], bounds=(np.log(.01), np.log(100))).x[0])
    return dict(w=w, tau=tau, Lpsi=Lp, Lx=Lx, v=v, c=c, cp=cp, cx=cx)
def kappa(F, U, t):
    """U: motion input (t, ds, wz); t: RF packet times."""
    dt = np.diff(U[:, 0]); y = np.r_[0, np.cumsum(.5*(U[1:, 2]+U[:-1, 2])*dt)]; ym = np.r_[0, .5*(y[1:]+y[:-1])]; x = np.cumsum(U[:, 1]*np.cos(ym)); z = np.cumsum(U[:, 1]*np.sin(ym)); t = t[(t >= U[0, 0]) & (t <= U[-1, 0])]; a, b, c = (np.interp(t, U[:, 0], v) for v in (x, z, y)); s = 0.; n = len(t)
    for k in range(1, min(101, n)): dp = np.rad2deg(abs((c[k:]-c[:-k]+np.pi) % (2*np.pi)-np.pi)); s += (F['w']*np.exp(-k/F['tau']-dp/F['Lpsi']-np.hypot(a[k:]-a[:-k], b[k:]-b[:-k])/F['Lx'])).sum()
    return 1+2*s/n
FM = sweepfit(PO.s_PRIMARY.values, PK.pose_row.values, PK.s.values)
PN = np.sqrt((1-FM['w'])*FM['v'])   # white part of the measured sweep error
# World T: noise running on between stops
ORD = np.array([np.sum((st_[:i] == st_[i])) for i in range(895)]); SLT = np.concatenate([np.arange(b-a) for a, b in zip(FIRST[:-1], FIRST[1:])]); POSN = ORD[SL]*GAP+SLT; SID = pd.factorize(st_)[0][SL]
def synthT(c, seed):
    HH = hat(depth(A0, B0_), KN); mu = HH@c['dmean']+np.repeat(c['bias'], 895); n = len(SL); g = np.random.default_rng([20261228, seed]); u = np.zeros((3, n))
    for q in range(SID.max()+1):
        m = SID == q
        for k in range(3): u[k, m] = gen.series(g, POSN[m].max()+1, c['w'], c['tau'])[POSN[m]]
    v = [np.sqrt(c['rho'])*u[0]+np.sqrt(1-c['rho'])*k for k in u[1:]]; v = v if c['marg'] is None else [gen.marg(k, c['marg']) for k in v]
    sd = np.sum(HH*c['sd'][np.r_[ZS, ZS]], 1); p = np.stack([(A0+mu[:895])[SL]+v[0]*sd[:895][SL], (B0_+mu[895:])[SL]+v[1]*sd[895:][SL]]); below = p < c['pmin']; p = np.minimum(p, c['pmax']); to = g.random((2, n)) < 1/(1+np.exp(-(c['miss'][0]+c['miss'][1]*(p+100)/10))); U = g.random((2, n)); p[:, (U[0] < c['link']) | (U[1] < c['diag']) | below.any(0) | to.any(0)] = np.nan
    w = pd.DataFrame(10**(p.T/10)).groupby(SL).mean().reindex(range(895)).values; return (w[:, 0]-w[:, 1])/(w[:, 0]+w[:, 1]), SL, ratio(p[0], p[1])
# World P: error fixed to the pose
class Field:
    def __init__(s, seed, sd, n=1024):
        g = np.random.default_rng([20261229, seed]); L = np.deg2rad(FM['Lpsi']); m = np.arange(-200, 201); q = 1/(1+(m*L)**2); s.m = g.choice(m, n, p=q/q.sum()); s.w = g.standard_normal((n, 2))/abs(g.standard_normal((n, 1)))/FM['Lx']; s.ph = g.uniform(0, 2*np.pi, n); s.a = sd*np.sqrt(2/n)
    def __call__(s, dx, dy, psi): return np.concatenate([s.a*np.cos(np.outer(a, s.w[:, 0])+np.outer(b, s.w[:, 1])+np.outer(c, s.m)+s.ph).sum(1) for a, b, c in zip(*(np.array_split(v, max(1, len(dx)//500)) for v in (dx, dy, psi)))])
YS = PO.y_m.values-gen.ekf.AYd if abs(PO.y_m.median()) > .5 else PO.y_m.values
def sweepP(F, g):
    s0 = np.clip(ratio(A0, B0_)+F(dx_, YS, np.deg2rad(psi_)), -1, 1); sk = np.clip(s0[SL]+PN*g.standard_normal(len(SL)), -1, 1); sk[g.random(len(sk)) < .03] = np.nan; return pd.Series(sk).groupby(SL).mean().reindex(range(895)).values, SL, sk
def fieldsd():
    """size of the field from the sweep only: bisection to the measured sweep's mean square error."""
    lo, hi = .02, .5
    for _ in range(9):
        m = (lo+hi)/2; v = np.mean([sweepfit(*sweepP(Field(900+i, m), np.random.default_rng(i)))['v'] for i in range(4)]); lo, hi = (m, hi) if v < FM['v'] else (lo, m)
    return (lo+hi)/2
_K = {}
def world(name, r):
    if (name, r) not in _K:
        if name == 'T': o = synthT(C, r); f = None
        elif name == 'Tfresh': o = synth(C, 'gen', r); f = None
        else: _K.setdefault('sd', float((O/'field_sd.txt').read_text())); f = Field(r, _K['sd']); o = sweepP(f, np.random.default_rng([5, r]))
        M, V, K, _ = calibrate(*o); _K[name, r] = (M, V, K, sweepfit(*o), f)
    return _K[name, r]
if __name__ == '__main__':
    p = lambda F: {k: (np.round(v, 3).tolist() if isinstance(v, (np.ndarray, list)) else None if v is None else round(float(v), 4)) for k, v in F.items()}
    sd = fieldsd(); (O/'field_sd.txt').write_text(f'{sd:.5f}'); print('field sd', sd, 'y median', np.median(YS)); print('measured sweep', p(FM)); print('generator: w', C['w'], 'tau', C['tau'], 'kappa', KFULL)
    for n in ('T', 'Tfresh', 'P'):
        for r in range(3): W_ = world(n, r); print(n, r, 'old kappa', round(W_[2], 2), p(W_[3]))
