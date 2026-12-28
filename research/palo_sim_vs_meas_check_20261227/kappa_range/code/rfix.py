"""Corrected RANGE kappa from the station sweep, tested beside the corrected s kappa of kappa_fix/. RT virtual drives first, measured drives second.
FIXED 2026-12-28 BEFORE any heading error with a corrected range kappa was computed, and nothing is chosen from a heading error.
SEEN BEFORE: range variance x2, x4, x8 on the virtual Loop, B, Zigzag (kappa_fix/code/posthoc_range.py), every s-only result of kappa_fix on the 48 routes and the eight measured drives, and the range error correlation of Loop, B, Zigzag against the reference pose (looked at, not used).

CAN THE SWEEP GIVE IT? Yes. The sweep has 12,983 leg-A ranges at 895 surveyed poses, so no drive and no reference trajectory is needed.
FORMULA e = range - (ell + b0 + b1 sin^2), minus its mean over the sweep, because the filter estimates a constant range bias b_r itself. V_r is unchanged.
 rho = w exp(-k/tau) exp(-dpsi/Lpsi) exp(-d/Lx), k in range samples (every second packet, 0.6 s)
 1 correlation inside a stop, lags 1,2,3,5,7,10,14 (a stop has 15)
 2 if errors at the same yaw 0.2-0.4 m away, measured many minutes apart, still correlate above 0.1, the error is tied to the pose: tau = infinity and w = mean of step 1. Otherwise w and tau are fitted to step 1 and Lx stays infinite
 3 Lpsi from stops 10, 20, 30 deg apart; Lx from stations 0.2-1.2 m apart (only when tau is infinite)
 kappa_r of a drive = 1 + 2 mean sum_{k=1..50} rho along the odometry (same 30 s horizon as for s). OLD 7.16.
s kappa: exactly kappa_fix/code/kfix.py.

ARMS polarization filter with (s old, r old), (s old, r new), (s new, r old), (s new, r new); range only with r old and r new. "Better than range only" always means both range-only references.
VIRTUAL WORLDS (draws 40-59, not used before; 192 confirmation routes closed; s read with the station model fitted in the same world)
 T  s and range errors persist in time (existing generator). P  s and range errors are fixed to the pose, with the measured sweep's own lengths and sizes. The virtual sweep of the same world gives both kappas.
 48 short routes in T and P with virtual range. Driven routes Loop, B, Zigzag with virtual s and (m) measured range, as in kappa_fix, or (v) virtual range.
CRITERIA for 'both new'
 A 48 routes, T and P: mean paired gain over each range-only reference >= 0 with at least 4 of 6 blocks positive, and better than 'both old' in at least 5 of 6 blocks
 B driven routes, T and P, m and v: median paired (both old - both new) >= -0.5 deg on every route, and median below both range-only references
 M measured, eight drives: M1 mean (old - new) > 0; M2 no drive worse by more than 0.5 deg, by paired difference AND by difference of medians; M3 mean > 0 also without Loop; M4 below both range-only references wherever old was
 ADOPT is recommended only if A, B and M1-M4 all pass. The same criteria are printed for the other two arms, for comparison only.
WHY DOES THE LONG VIRTUAL LOOP GET WORSE WITH THE NEW s KAPPA? Diagnostic, no adoption: repeat s old / s new on Loop with (1) no range at all, (2) motion taken from the reference trajectory instead of odometry, (3) both. A factor explains the loss if removing it cuts the paired loss by at least half."""
import sys; from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent)); sys.path.insert(1, str(Path(__file__).parents[2]/'kappa_fix/code'))
import kfix; from kfix import *; from kern3 import Drive as D3
kfix.O = Path(__file__).parents[2]/'kappa_fix/out'; O = Path(__file__).parents[1]/'out'; KR6 = COV['kappa_r']; RLAG = np.array([1, 2, 3, 5, 7, 10, 14])
RK = rd(C6/'inputs/range_for_kappa.csv').sort_values(['pose_row', 'txn']).reset_index(drop=True); RK['pose_row'] = rd(C6/'inputs/poses.csv').pose_row.searchsorted(RK.pose_row)
def geo(dx, dy): r = np.hypot(dx, dy); l = np.hypot(r, H); return l, (r/l)**2
_l, _f = geo(PO.dx_m.values, YS); RROW = RK.pose_row.values; RE = RK.range_direct_m.values-(_l+B0+B1*_f)[RROW]
def rangefit(e, row=RROW):
    c = e-np.nanmean(e); v = np.nanmean(c**2); C_ = np.array([np.nanmean((c[k:]*c[:-k])[row[k:] == row[:-k]])/v for k in RLAG]); b = pd.Series(c).groupby(row).mean().reindex(range(895)).values; bb = b[I_]*b[J_]/v; far = ~SAME & (DP < 2.6); near = np.nanmean(bb[far & (DD >= .2) & (DD < .4)]); n = np.array([1, 2, 3])
    if near > .1: tau, w = np.inf, C_.mean()
    else: q = least_squares(lambda q: q[0]*np.exp(-RLAG*np.exp(-q[1]))-C_, [.6, np.log(15)], bounds=([0, 0], [1, 12])).x; w, tau = q[0], np.exp(q[1])
    h = 7.5/tau if np.isfinite(tau) else 1e-9; av = (np.sinh(h)/h)**2; cp = np.array([np.nanmean(bb[SAME & (abs(DP-10*d) < 2.6)]) for d in n]); Lp = np.exp(least_squares(lambda q: w*av*np.exp(-n*GAP/2/tau-10*n*np.exp(-q[0]))-cp, [np.log(20)], bounds=(0, np.log(1e4))).x[0]); Lx = np.inf; cx = None
    if np.isinf(tau): k = [far & (DD >= a) & (DD < b_) for a, b_ in ((.2, .4), (.4, .7), (.7, 1.2))]; cx = np.array([np.nanmean(bb[m]) for m in k]); xm = np.array([DD[m].mean() for m in k]); Lx = np.exp(least_squares(lambda q: w*np.exp(-xm*np.exp(-q[0]))-cx, [np.log(.3)], bounds=(np.log(.01), np.log(100))).x[0])
    return dict(w=w, tau=tau, Lpsi=Lp, Lx=Lx, v=v, c=C_, near=near, cp=cp, cx=cx)
def kapr(F, U, t):
    """t: times of the range samples. kfix.kappa with the 30 s horizon in range samples."""
    n = len(t); dt = np.diff(U[:, 0]); y = np.r_[0, np.cumsum(.5*(U[1:, 2]+U[:-1, 2])*dt)]; ym = np.r_[0, .5*(y[1:]+y[:-1])]; x = np.cumsum(U[:, 1]*np.cos(ym)); z = np.cumsum(U[:, 1]*np.sin(ym)); a, b, c = (np.interp(t, U[:, 0], v) for v in (x, z, y)); s = 0.
    for k in range(1, min(51, n)): dp = np.rad2deg(abs((c[k:]-c[:-k]+np.pi) % (2*np.pi)-np.pi)); s += (F['w']*np.exp(-k/F['tau']-dp/F['Lpsi']-np.hypot(a[k:]-a[:-k], b[k:]-b[:-k])/F['Lx'])).sum()
    return 1+2*s/n
FR = rangefit(RE); RPN = np.sqrt((1-FR['w'])*FR['v']); RSD = np.sqrt(FR['w']*FR['v'])
class RField(Field):
    def __init__(s, seed, n=1024): g = np.random.default_rng([20261230, seed]); L = np.deg2rad(FR['Lpsi']); m = np.arange(-200, 201); q = 1/(1+(m*L)**2); s.m = g.choice(m, n, p=q/q.sum()); s.w = g.standard_normal((n, 2))/abs(g.standard_normal((n, 1)))/FR['Lx']; s.ph = g.uniform(0, 2*np.pi, n); s.a = RSD*np.sqrt(2/n)
RPOS = (POSN[FIRST[:-1]][RROW]+RK.txn.values)//2; RSID = pd.factorize(st_)[0][RROW]
def rsweep(w, i, c=C):
    """virtual sweep range errors: T runs on in time between stops, P reads the pose field."""
    g = np.random.default_rng([20261231, i])
    if w == 'P': f = RField(i); return f, rangefit(f(dx_, YS, np.deg2rad(psi_))[RROW]+RPN*g.standard_normal(len(RROW)))
    e = np.zeros(len(RROW))
    for q in range(RSID.max()+1): m = RSID == q; e[m] = gen.series(g, RPOS[m].max()+1, c['rw'], c['rtau'])[RPOS[m]]*c['rsd'].mean()
    return None, rangefit(e)
def vrange(w, f, q, o, seed):
    """virtual range of a drive. T: the generator's own. P: C6 geometry + drive bias + pose field + white, same missing."""
    if w == 'T': return o.range_m.values
    g = np.random.default_rng([7, seed]); l, s2 = geo(q.x.values-AX, q.y.values-AY); return np.where(np.isfinite(o.range_m.values), l+B0+B1*s2+C['rbias_sd']*g.standard_normal()+f((q.x-AX).values, (q.y-AY).values, q.yaw.values)+RPN*g.standard_normal(len(q)), np.nan)
if __name__ == '__main__':
    p = lambda F: {k: (np.round(v, 3).tolist() if isinstance(v, np.ndarray) else None if v is None else round(float(v), 4)) for k, v in F.items()}
    print('measured sweep range', p(FR)); r1 = np.corrcoef((RE[1:])[RROW[1:] == RROW[:-1]], (RE[:-1])[RROW[1:] == RROW[:-1]])[0, 1]; print('old kappa_r reproduced', round((1+r1)/(1-r1), 2)); print('generator range kappa', 1+2*C['rw']/(np.exp(1/C['rtau'])-1))
    for w in 'TP':
        for i in range(3): print(w, i, p(rsweep(w, i)[1]))
    for r in SPL: z = gen.inputs(r); D, E = D2(z['U'], z['Tr'], z['win']), D3(z['U'], z['Tr'], z['win']); print(r, 'kern3 = kern2', [abs(D.run(z['X'], a, M_C6)-E.run(z['X'], a, M_C6)).max() for a in ('H1', 'fixed')])
