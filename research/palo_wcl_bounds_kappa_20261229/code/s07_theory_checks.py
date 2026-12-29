"""Monte Carlo checks of the variance and bound formulas, and the joint position-heading Fisher information on Loop and Zigzag."""
import sys, pathlib; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from common import *
rng = np.random.default_rng(7); n = 200000
print('E1) var(s): formula (A2 with one port read twice, the other once) vs Monte Carlo')
def mc_s(s, eps, gam):
    P = np.array([(1+s)/2, (1-s)/2]); out = []
    for dbl in (0, 1):
        mm = [2, 1] if dbl == 0 else [1, 2]; r = [(P[i]*(1+eps*rng.standard_normal((n//2, mm[i])))+rng.standard_normal((n//2, mm[i]))/gam).mean(1) for i in (0, 1)]; out.append((r[0]-r[1])/(r[0]+r[1]))
    return np.concatenate(out).var()
for s, eps, gam in [(0, .13, 1e9), (.6, .13, 1e9), (.9, .13, 1e9), (.6, .2, 30), (.9, .13, 20), (0, .05, 10)]:
    f = (3/8)*eps**2*(1-s**2)**2+1.5*(1+s**2)/gam**2; print('  s=%.1f eps=%.2f gamma=%g : formula sd %.4f  MC sd %.4f' % (s, eps, gam, np.sqrt(f), np.sqrt(mc_s(s, eps, gam))))
print('E2) unresolved multipath of total power S/K, equal mean power on both ports: contrast factor K/(K+1), sd(s)=sqrt((1-s^2)/K), heading sd 1/(2 sqrt K) rad')
for K in (5, 10, 30, 100):
    for dl in (22.5, 10):
        s0 = np.cos(2*np.deg2rad(dl)); a = np.sqrt(np.array([(1+s0)/2, (1-s0)/2])); mth = (rng.standard_normal((n, 2))+1j*rng.standard_normal((n, 2)))*np.sqrt(1/(4*K)); P = np.abs(a+mth)**2; s = (P[:, 0]-P[:, 1])/P.sum(1); err = np.rad2deg(.5*np.arccos(np.clip(s, -1, 1))-np.deg2rad(dl))
        print('  K=%3d Delta=%4.1f: mean s/s0 %.3f (%.3f)  sd(s) %.4f (%.4f)  heading RMSE %.2f deg (%.2f)' % (K, dl, s.mean()/s0, K/(K+1), s.std(), np.sqrt((1-s0**2)/K), np.sqrt((err**2).mean()), np.rad2deg(.5/np.sqrt(K))))
print('E3) exponentially correlated errors: generalised-least-squares sd vs 1/sqrt(h^T R^-1 h), N/kappa rule, path/(2L) rule')
N = 1500; x = np.arange(N)*.0127; hh = .8+.5*np.sin(x*3)
for L in (.13, .2276):
    Cm = .8*np.exp(-np.abs(x[:, None]-x[None])/L); np.fill_diagonal(Cm, 1); Ri = np.linalg.inv(Cm); J = hh@Ri@hh; e = (np.linalg.cholesky(Cm)@rng.standard_normal((N, 4000))).T; est = (e@Ri@hh)/J; kap = Cm.sum()/N
    print('  L=%.3f m: bound sd %.4f, MC sd %.4f ; kappa %.1f, sqrt(kappa/sum h^2) %.4f ; N_eff %.1f, path/(2L) %.1f' % (L, 1/np.sqrt(J), est.std(), kap, np.sqrt(kap/(hh@hh)), J/(hh@hh)*N, x[-1]/(2*L)))
b0, b1 = CFG['range_model']['b0_m_fixed'], CFG['range_model']['b1_m_fitted']; rows = []
print('\nJOINT) Fisher information for the start pose (x0, y0, psi0), relative motion known. rank 3 only with range and s together.')
for route in ('Loop', 'Zigzag'):
    d = load_paper(route, need_s=False); x, y, p = d['x'], d['y'], d['psi']; dx, dy = x-AX, y-AY; dd = np.hypot(dx, dy); L2 = dd*dd+H*H; Jr = 1/np.sqrt(L2)+2*b1*H*H/L2**2
    G0 = np.stack([np.ones_like(x), np.zeros_like(x), -(y-y[0])], 1); G1 = np.stack([np.zeros_like(x), np.ones_like(x), (x-x[0])], 1); Hr = (dx*Jr)[:, None]*G0+(dy*Jr)[:, None]*G1; Hs = d['hx'][:, None]*G0; Hs[:, 2] += d['dh']
    okr = np.isfinite(d['rng']) & (d['rng'] > .5) & (d['rng'] < 15); oks = np.isfinite(d['s']); Vr = np.interp(dd, GR, VR); Vs = np.interp(dd, GR, VS); kap = (kap_lag(route, FS, 100, False), kap_lag(route, FR, 50, True))
    for lab, ks, kr in (('white', 1, 1), ('fixed 12-28',)+kap):
        Jrr = (Hr[okr].T/(kr*Vr[okr]))@Hr[okr]; Jss = (Hs[oks].T/(ks*Vs[oks]))@Hs[oks]
        for arm, J in (('range only', Jrr), ('s only', Jss), ('range + s', Jrr+Jss)):
            sv = np.linalg.svd(J, compute_uv=False); rank = int((sv > 1e-9*sv[0]).sum()); r = dict(route=route, noise=lab, arm=arm, rank=rank)
            if rank == 3: inv = np.linalg.inv(J); r.update(head_joint_deg=np.rad2deg(np.sqrt(inv[2, 2])), head_conditional_deg=np.rad2deg(1/np.sqrt(J[2, 2])), pos_joint_cm=100*np.sqrt(inv[0, 0]+inv[1, 1]), condition=sv[0]/sv[-1])
            rows.append(r)
T = pd.DataFrame(rows); print(T.round(3).to_string(index=False)); T.to_csv(RES/'s07_joint_fim.csv', index=False)
