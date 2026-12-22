"""Independent audit of P7 (own Monte Carlo; does not import P7 code)."""
import numpy as np
rng = np.random.default_rng(4242); N = 2_000_000
g = lambda v, n=N: np.sqrt(v)*rng.standard_normal(n)
se = lambda d: d.std()/np.sqrt(len(d))

print('--- B1 pointwise region')
e = rng.standard_normal(N); q = rng.uniform(-40, 40, N); K = rng.uniform(1e-3, 1, N)
worse = abs((1-K)*e + K*q*e) > abs(e); pred = (q > 1) | (q < 1 - 2/K)
ok = np.minimum(abs(q-1), abs(q-1+2/K)) > 1e-9
print('mismatches:', int((worse != pred)[ok].sum()), ' same-sign worse iff q>1:', bool((worse[q > 0] == (q[q > 0] > 1))[ok[q > 0]].all()),
      ' opp-sign worse iff |q|>2/K-1:', bool((worse[q < 0] == (-q[q < 0] > 2/K[q < 0]-1))[ok[q < 0]].all()),
      ' any worse with |q|<=1:', bool(worse[abs(q) <= 1].any()))
print('--- B1(6) repeated bias: first n worse than start')
for K0, qq in ((.1, -3), (.1, -1.2), (.3, -5), (.05, -1.05)):
    e_, n = 1.0, 0
    while True:
        n += 1; e_ = (1-K0)*e_ + K0*qq
        if abs(e_) > 1: break
    print(K0, qq, 'sim first worse n =', n, ' formula floor(ln(1-2/(1+|q|))/ln(1-K))+1 =', int(np.floor(np.log(1-2/(1+abs(qq)))/np.log(1-K0)))+1)

print('--- B2 mean-square, scalar: worse iff b^2+R > P + 2Rhat (needs Phat=P, C=0)')
for P, Rh, R, b in ((1, 1, 1, 0), (1, 1, 2.9, 0), (1, 1, 3.1, 0), (1, 1, 1, 1.38), (1, 1, 1, 1.45), (.03, .0081/1., .0081, .19), (.03, .0081, .0081, .2)):
    K = P/(P+Rh); em = g(P); ez = b + g(R); d = ((1-K)*em + K*ez)**2 - em**2
    nu2 = np.mean((ez-em)**2)
    print(f'P={P} Rhat={Rh} R={R} b={b}: dMSE={d.mean():+.5f}+-{se(d):.5f}  E nu^2/Shat={nu2/(P+Rh):.3f}  pred worse={b*b+R > P+2*Rh}')
print('--- B2 vector state (3), correct P, C=0: sign(dMSE_i) = sign(E nu^2 - 2 Shat) for all i')
H = np.array([0.6, -0.4, 1.3]); L = np.array([[.06, 0, 0], [.02, .05, 0], [-.03, .02, .09]]); P = L@L.T; v = .0081
def vec(f, Pfilt, mean_prior=None, bias=None, vtrue=v, M=1_000_000):
    em = rng.standard_normal((M, 3))@L.T
    if mean_prior is not None: em = em + mean_prior
    Sh = H@Pfilt@H + v; Kv = Pfilt@H/Sh
    b = np.sqrt(max(f*Sh - (H@P@H + vtrue), 0)) if bias is None else bias
    nu = b + g(vtrue, M) - em@H
    d = (em + np.outer(nu, Kv))**2 - em**2
    return np.mean(nu**2)/Sh, d.mean(0), d.std(0)/np.sqrt(M)
for f in (1.0, 1.7, 1.95, 2.05, 2.5):
    r, dm, s_ = vec(f, P); print(f'E nu^2/Shat={r:.3f}: dMSE z-scores {np.round(dm/s_, 1)}')
print('--- violation 1: filter P = 3 x true P (C=0). derived: worse_i iff E nu^2/Shat > 2 (P_true H)_i/(P_filt H)_i = 2/3')
for f in (0.5, 0.8, 1.5):
    r, dm, s_ = vec(f, 3*P, bias=np.sqrt(max(f*(H@(3*P)@H + v) - (H@P@H + v), 0)))
    print(f'E nu^2/Shat={r:.3f}: dMSE z {np.round(dm/s_, 1)}')
print('--- violation 1b: filter P = true P / 3. derived threshold 6')
for f in (2.5, 5.0, 7.0):
    r, dm, s_ = vec(f, P/3, bias=np.sqrt(max(f*(H@(P/3)@H + v) - (H@P@H + v), 0)))
    print(f'E nu^2/Shat={r:.3f}: dMSE z {np.round(dm/s_, 1)}')
print('--- violation 1c: filter P wrong only in correlation (true has pos-heading correlation, filter diagonal): per-state thresholds differ')
Pd = np.diag(np.diag(P)); print('  per-state threshold 2 (P H)_i/(Pd H)_i =', np.round(2*(P@H)/(Pd@H), 3))
for f in (1.0, 2.0, 3.0):
    r, dm, s_ = vec(f, Pd, bias=np.sqrt(max(f*(H@Pd@H + v) - (H@P@H + v), 0)))
    print(f'E nu^2/Shat={r:.3f}: dMSE z {np.round(dm/s_, 1)}')
print('--- violation 2: prior error has nonzero mean mu and measurement has bias (C = second-moment cross term != 0), filter uses central covariance')
mu = np.array([0.0, 0.0, 0.12])
for bb in (+0.25, -0.25):
    # here filter P = covariance about the mean (what a filter would carry); true second moment = P + mu mu^T
    r, dm, s_ = vec(None, P, mean_prior=mu, bias=bb); print(f'bias {bb:+.2f}: E nu^2/Shat={r:.3f}: dMSE z {np.round(dm/s_, 1)}')
print('--- violation 3: second of two updates with the same constant bias (scalar, static, correct R, correct P0)')
P0, R = 1.0, 1.0
for b in (1.0, 1.3, 1.6, 2.0):
    e0 = g(P0); K1 = P0/(P0+R); e1 = (1-K1)*e0 + K1*(b + g(R)); P1 = (1-K1)*P0
    K2 = P1/(P1+R); z2 = b + g(R); e2 = (1-K2)*e1 + K2*z2; nu2 = z2 - e1
    d = e2**2 - e1**2
    print(f'b={b}: update-2 NIS mean={np.mean(nu2**2)/(P1+R):.3f}  dMSE(update2)={d.mean():+.4f}+-{se(d):.4f} ; update-1 NIS={(P0+R+b*b)/(P0+R):.3f}')

print('--- B3 P(worse) for unbiased optimal filter')
for RP in (0.1, 1, 10, 100):
    K = 1/(1+RP); em = g(1.); f = np.mean(abs((1-K)*em + K*g(RP)) > abs(em))
    print(f'R/P={RP}: MC {f:.4f}  atan(2 sqrt(R/P))/pi {np.arctan(2*np.sqrt(RP))/np.pi:.4f}')
for K, P_, M_ in ((.7, 1., 3.), (.2, 2., .5)):   # non-optimal K general formula
    em = g(P_); f = np.mean(abs((1-K)*em + K*g(M_)) > abs(em)); gm = np.sqrt(M_/P_)
    print(f'general K={K} P={P_} M={M_}: MC {f:.4f} formula {(np.arctan(gm)+np.arctan(gm/(2/K-1)))/np.pi:.4f}')
print('--- B3 worst-case loss vs a (P fixed at 10 deg prior, sigma_s=.09=believed, b_s=.35)')
sp, v, b = np.radians(10), .0081, .35
a = np.linspace(.01, 2, 2000); y = a*a*sp*sp; K = y/(y+v); ratio = (1-K)**2 + K*K*(b*b+v)/y
print(f'max MSE ratio {ratio.max():.3f} at a={a[ratio.argmax()]:.3f} (a*sigma={a[ratio.argmax()]*sp:.4f}); ratio at a=2: {ratio[-1]:.3f}; at a=.05: {ratio[4]:.3f}; formula {(b*b+v)**2/(4*b*b*v):.3f}, y*^.5={np.sqrt(v*(b*b-v)/(b*b+v)):.4f}')
am = 1.0; K = am*am*sp*sp/(am*am*sp*sp+v)
for bs in (.18, .21):
    em = g(sp*sp); d = ((1-K)*em + K*(bs + g(v))/am)**2 - em**2
    print(f'a=1, prior 10deg, b_s={bs} (limit {np.sqrt(am*am*sp*sp+v):.4f}): dMSE z={d.mean()/se(d):+.1f}')

print('--- B3 AR(1)')
m = 400_000
def F(rho, n): return (1+rho)/(1-rho) - 2*rho*(1-rho**n)/(n*(1-rho)**2)
for rho, n, P0, R in ((.3, 5, 1., 2.), (.9, 30, 1., 2.), (.6, 12, .4, 1.5)):
    x = g(P0, m); vv = g(R, m); Pf = P0
    for i in range(n):
        if i: vv = rho*vv + g(R*(1-rho**2), m)
        K = Pf/(Pf+R); x = (1-K)*x + K*vv; Pf *= 1-K
    lam = n*P0/(n*P0+R); print(f'static rho={rho} n={n}: MC true/believed {x.var()/Pf:.3f}  formula {1+lam*(F(rho, n)-1):.3f}')
for rho, K in ((.3, .2), (.9, .2), (.7, .5)):
    R = 1.; Q = K*K*R/(1-K); x = np.zeros(m); vv = g(R, m)
    for i in range(300):
        x = (1-K)*(x + g(Q, m)) + K*vv; vv = rho*vv + g(R*(1-rho**2), m)
    c = 1-K; print(f'steady rho={rho} K={K}: MC {x.var()/(K*R):.3f} formula {(c+(1+c*rho)/(1-c*rho))/(1+c):.3f}')

print('--- B3 linearisation: one EKF update, s=cos2psi, sigma_s=.09, no bias')
def ekf(xi_deg, prior_deg, M=2_000_000):
    xi, P = np.radians(xi_deg), np.radians(prior_deg)**2
    e = g(P, M); a = -2*np.sin(2*(xi+e)); K = a*P/(a*a*P+v)
    ep = e + K*(np.cos(2*xi) + g(v, M) - np.cos(2*(xi+e)))
    return np.mean(ep**2)/P, np.mean(1-K*a), abs(2*np.sin(2*xi))
for pr in (10, 5, 3):
    out = [(x_,) + ekf(x_, pr) for x_ in (0, 2, 5, 8, 12, 15, 20, 25, 30, 35, 45)]
    print(f'prior {pr} deg: xi, |a|, actual/P, believed/P, ratio')
    for x_, ac, be, aa in out: print(f'   {x_:5.1f} {aa:.2f} {ac:.3f} {be:.3f} {ac/be:.2f}')
