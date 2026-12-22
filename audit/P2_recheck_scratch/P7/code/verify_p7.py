"""Self-check of P7/derivation.md with scalar Monte Carlo. usage: python P7/code/verify_p7.py (from the research folder)."""
import hashlib, json, platform, sys, time
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).parent))
import fusion_model as fm

ROOT = Path(__file__).resolve().parents[2]
rng, OUT, N = np.random.default_rng(20261221), {}, 1_000_000
D = np.degrees


def key(name):
    """JSON key; an indented follow-up line carries the name of the line above it. Duplicates are an error."""
    global LAST
    if name.startswith('  '): name = LAST + ' |' + name[1:]
    else: LAST = name
    assert name not in OUT, name
    return name


def check(name, value, limit):
    OUT[key(name)] = dict(value=float(value), limit=limit)
    print('%-64s %.3e  (< %.1e)' % (name, value, limit)); assert value < limit, name


def info(name, value):
    OUT[key(name)] = value; print('%-64s %s' % (name, value))


def normal(v, n=N):
    return np.sqrt(v) * rng.standard_normal(n)


# 1. pointwise region: same sign, opposite sign, |e_z|>|e-|
e, q, K = rng.normal(size=N), rng.uniform(-30, 30, N), rng.uniform(1e-3, 1, N)
ep = (1 - K) * e + K * q * e
gap = np.minimum(abs(q - 1), abs(q - 1 + 2 / K)) > 1e-9
assert ((abs(ep) > abs(e)) == fm.worse_point(q, K))[gap].all()
w = fm.worse_point(q, K)
assert (abs(q[w]) > 1).all() and (~w & (q < -1)).any() and w[q > 1 + 1e-9].all()
info('pointwise worsening region (1e6 random q, K)', 'pass')

# 2. mean square with bias, variance mismatch, correlation: sign of the change on both sides of the boundary
err = 0
for P, R, b, C in ((1, .5, 0, 0), (1, 1, 1.5, 0), (1, 2, .5, .6), (1, .8, 0, -.5), (.3, 1, .2, .35), (1, 4, 0, 1.2)):
    L = np.linalg.cholesky([[P, C], [C, R]]); x = L @ rng.standard_normal((2, N)); em, ez = x[0], x[1] + b
    M = R + b * b; kl = fm.k_limit(P, M, C)
    for K in [k for k in (.05, kl * .93, kl * 1.07, .95) if 0 < k <= 1]:
        d = ((1 - K) * em + K * ez)**2 - em**2
        err = max(err, abs(d.mean() - (fm.mse_post(K, P, M, C) - P)) / (d.std() / N**.5))
        assert (fm.mse_post(K, P, M, C) > P) == (K > kl)
        if abs(d.mean()) > 5 * d.std() / N**.5: assert (d.mean() > 0) == (K > kl)
check('MSE change vs formula, worst z-score of 6 cases', err, 5)
for c in (1.5, 2.0, 3.0):                          # true R = c * assumed R, P/Rhat = 0.5 -> limit c = 2.5
    K = .5 / 1.5; chg = fm.mse_post(K, .5, c) / .5 - 1; mc = np.mean(((1 - K) * normal(.5) + K * normal(c))**2) / .5 - 1
    info(f'assumed R too small by {c}x, P/Rhat=.5: MSE change formula, MC', [round(float(chg), 4), round(float(mc), 4)]); assert abs(chg - mc) < .01
    assert (chg > 0) == (c > 2.5)

z = []
for seed in range(1, 11):
    g = np.random.default_rng(seed)
    for P, R, b, C in ((1, .5, 0, 0), (1, 1, 1.5, 0), (1, 2, .5, .6), (1, .8, 0, -.5), (.3, 1, .2, .35), (1, 4, 0, 1.2)):
        x = np.linalg.cholesky([[P, C], [C, R]]) @ g.standard_normal((2, N)); d = (.6 * x[0] + .4 * (x[1] + b))**2 - x[0]**2
        z.append((d.mean() - fm.mse_post(.4, P, R + b * b, C) + P) / (d.std() / N**.5))
z = np.array(z); info('10 other seeds, 60 z-scores: mean, sd, max|z|', [round(float(t), 2) for t in (z.mean(), z.std(), abs(z).max())])
assert abs(z.mean()) < .5 and z.std() < 1.4

# 3. repeated constant bias
for K in (.1, .4):
    for q in (-3., -1.2, -.8, .5, 1.5):
        e, hist = 1.0, []
        for n in range(200):
            e = (1 - K) * e + K * q; hist.append(abs(e) > 1 + 1e-12)
        lam = 1 - (1 - K)**np.arange(1, 201)
        assert (np.array(hist) == ((q > 1) | (q < 1 - 2 / lam))).all()
        if q < -1:
            n1 = int(np.floor(np.log(1 - 2 / (1 - q)) / np.log(1 - K))) + 1
            assert hist.index(True) + 1 == n1
            info(f'K={K}, b/e0={q}: first worse update', n1)
P, R, b, e = 1., 2., .7, 3.                        # Kalman gain, static state
for n in range(1, 51):
    K = P / (P + R); e = (1 - K) * e + K * b; P = (1 - K) * P
check('static KF, n equal biases: e0 R/(nP+R) + b nP/(nP+R)', abs(e - (3 * 2 + .7 * 50) / 52), 1e-12)
K, b, d, e = .2, .3, .05, 0.
for _ in range(400): e = (1 - K) * (e + d) + K * b
check('steady error with dead-reckoning drift d: b + d(1-K)/K', abs(e - (b + d * (1 - K) / K)), 1e-12)

# 4. boundary in (a, b_s, sigma_s, sigma_psi) and worst case
rows = []
for a in (.2, .5, 1., 1.8):
    for sp in np.radians([3, 5, 10]):
        v, vh, P = .09**2, .09**2, sp**2; bl = fm.bias_limit(a, P, v, vh); K = fm.gain_s(a, P, vh)
        for f in (.9, 1.1):
            d = ((1 - K) * (em0 := normal(P)) + K * (f * bl + normal(v)) / a)**2 - em0**2
            th = fm.mse_post(K, P, ((f * bl)**2 + v) / a**2) - P
            assert (th > 0) == (f > 1) and abs(d.mean() - th) < 5 * d.std() / N**.5
        rows.append([a, round(float(D(sp)), 1), round(float(bl), 4)])
info('[a, prior sigma deg, bias limit] sigma_s=.09 matched', rows)
for b in (.15, .25, .35):
    y = np.geomspace(1e-6, 10, 400001); K = y / (y + .0081); r = (1 - K)**2 + K**2 * (b * b + .0081) / y
    rt, ys = fm.worst_ratio(b, .0081)
    check(f'worst-case MSE ratio, b={b}', abs(r.max() - rt) + abs(y[r.argmax()] / ys - 1), 1e-3)
    info(f'b={b}: worst MSE ratio, RMS ratio, a*sigma_psi there', [round(float(v), 3) for v in (rt, rt**.5, ys**.5)])

# 5. probability of worsening for a perfect filter
for RP in (.1, 1., 10.):
    K = 1 / (1 + RP); em = normal(1.); f = np.mean(abs((1 - K) * em + K * normal(RP)) > abs(em))
    check(f'P(worse), optimal K, R/P={RP}: MC - atan(2 sqrt(R/P))/pi', abs(f - np.arctan(2 * RP**.5) / np.pi), 3e-3)
    check(f'  general formula agrees, R/P={RP}', abs(fm.p_worse(K, 1, RP) - np.arctan(2 * RP**.5) / np.pi), 1e-12)
    info(f'  R/P={RP}: P(worse), MSE ratio', [round(float(f), 3), round(RP / (1 + RP), 3)])

# 6. AR(1) treated as white
m = 200_000
for rho in (.3, .7, .9):
    P0, R, Q = 1., 2., None
    x, v, P = normal(P0, m), normal(R, m), P0
    for n in range(1, 31):
        if n > 1: v = rho * v + normal(R * (1 - rho**2), m)
        K = P / (P + R); x = (1 - K) * x + K * v; P *= 1 - K
        if n in (5, 30):
            th = fm.ar1_static_ratio(rho, n, P0, R)
            check(f'AR(1) static rho={rho} n={n}: ratio rel. err', abs(x.var() / P / th - 1), .02); info('  true/believed variance', round(float(th), 3))
            lam = n * P0 / (n * P0 + R); F = fm.ar1_f(rho, n)
            assert (P * th > P0) == (F > 2 + n * P0 / R)
    K = .2; Q = K * K * R / (1 - K); x, v = np.zeros(m), normal(R, m)
    for n in range(80):
        x = (1 - K) * (x + normal(Q, m)) + K * v; v = rho * v + normal(R * (1 - rho**2), m)
    check(f'AR(1) steady K=.2 rho={rho}: ratio rel. err', abs(x.var() / (K * R) / fm.ar1_steady_ratio(rho, K) - 1), .02)
    info('  true/believed variance', round(float(fm.ar1_steady_ratio(rho, K)), 3))
P0, R, rho, n = .1, 2., .95, 20                    # case where the whole batch is worse than no update
x, v, P = normal(P0, m), normal(R, m), P0
for i in range(n):
    if i: v = rho * v + normal(R * (1 - rho**2), m)
    K = P / (P + R); x = (1 - K) * x + K * v; P *= 1 - K
info('AR(1) batch worse than prior (P=.1,R=2,rho=.95,n=20): F, limit, MC var/P0', [round(float(t), 3) for t in (fm.ar1_f(rho, n), 2 + n * P0 / R, x.var() / P0)])
assert x.var() > P0 and fm.ar1_f(rho, n) > 2 + n * P0 / R

# 7. persistence
z = rng.normal(size=12); P0, R = 1., 2.
def static(skip):
    e, P = .8, P0
    for i, zi in enumerate(z):
        if i == skip: continue
        K = P / (P + R); e = (1 - K) * e + K * zi; P *= 1 - K
    return e
check('static KF leave-one-out: (z_j - e_without)/(R/P0+n)', max(abs(static(None) - static(j) - (z[j] - static(j)) / (R / P0 + 12)) for j in range(12)), 1e-12)
for e0, d0, b, K in ((1., -.3, 0., .2), (1., -.3, -1.5, .2), (1., .3, 0., .2), (-.5, .3, 1., .1)):
    x = np.array([e0 + d0, e0]); J = x[0]**2 - x[1]**2
    for _ in range(3000): x = (1 - K) * x + K * b; J += x[0]**2 - x[1]**2
    check(f'cumulative change e0={e0} d0={d0} b={b} K={K}', abs(J - fm.cumulative(e0, d0, b, K)), 1e-9)
    info('  immediate, cumulative', [round((e0 + d0)**2 - e0**2, 3), round(float(J), 3)])

# 8. limit of the linearisation: s = cos 2psi, perfect noise, no bias
for xi in np.radians([0, 5, 12, 25, 45]):
    P, v = np.radians(10)**2, .0081
    e = normal(P); a = -2 * np.sin(2 * (xi + e)); K = a * P / (a * a * P + v)     # filter linearises at its own estimate xi+e
    ep = e + K * (np.cos(2 * xi) + normal(v) - np.cos(2 * (xi + e)))
    a0 = 4 * np.sin(2 * xi)**2; lin = v / (a0 * P + v)
    info(f'true xi={D(xi):.0f} deg, prior 10 deg: MSE+/P linear at truth, EKF actual, EKF believed', [round(float(t), 3) for t in (lin, np.mean(ep**2) / P, np.mean(1 - K * a))])

# 8b. overconfidence of one EKF update, by quadrature (no bias, sigma_s = .09)
def overconf(xi, P, v=.0081):
    t = np.linspace(-8, 8, 40001); w = np.exp(-t * t / 2); w /= w.sum(); e = np.sqrt(P) * t
    a = -2 * np.sin(2 * (xi + e)); K = a * P / (a * a * P + v)
    act = w @ ((e + K * (np.cos(2 * xi) - np.cos(2 * (xi + e))))**2 + K * K * v)
    return act / (w @ (1 - K * a) * P)


xis = np.arange(0, 45.5, .5); tab = {}
for sp in (3, 5, 10):
    o = np.array([overconf(x, np.radians(sp)**2) for x in np.radians(xis)]); tab[sp] = o
    info(f'prior {sp} deg: actual/believed variance at xi = 0,5,10,15,20,25,30,45', [round(float(o[int(2 * x)]), 2) for x in (0, 5, 10, 15, 20, 25, 30, 45)])
    info('  max, at xi deg', [round(float(o.max()), 3), float(xis[o.argmax()])])
assert abs(tab[10].max() - 1.97) < .02 and 13 <= xis[tab[10].argmax()] <= 17 and tab[5].max() < 1.13 and tab[3].max() < 1.03
rng_x = xis[tab[10] > 1.5]; info('prior 10 deg: xi range with ratio > 1.5, |a|/max there', [float(rng_x[0]), float(rng_x[-1]), *[round(float(np.sin(2 * np.radians(x))), 2) for x in (rng_x[0], rng_x[-1])]])

# 9. vector state: every component worsens iff E nu^2 > 2 Shat
Hs = np.array([.3, -.2, 1.1]); L = np.array([[.05, 0, 0], [.01, .04, 0], [.03, -.02, .08]]); P = L @ L.T
Sh = Hs @ P @ Hs + .0081; K = P @ Hs / Sh; em = rng.standard_normal((N, 3)) @ L.T
for f in (.8, 1.2):                                # E nu^2 = f * 2 Shat through bias
    b = np.sqrt(2 * Sh * f - Sh); nu = b + normal(.0081) - em @ Hs; d = (em + np.outer(nu, K))**2 - em**2
    z = d.mean(0) / (d.std(0) / N**.5); th = (P @ Hs)**2 * (2 * Sh * f - 2 * Sh) / Sh**2
    assert (np.sign(z) == np.sign(f - 1)).all() and (abs(z) > 5).all() and (abs(d.mean(0) - th) < 5 * d.std(0) / N**.5).all()
    info(f'3-state, E nu^2/Shat = {2 * f}: MSE change / P per state', [round(float(t), 3) for t in d.mean(0) / np.diag(P)])

# 9b. where NIS > 2 is NOT the limit (scalar, H = 1); MC of the general limit nis_limit
def one(em, es, Phat, Rhat):
    Sh = Phat + Rhat; nu = es - em; K = Phat / Sh; d = (em + K * nu)**2 - em**2
    lim = fm.nis_limit(np.mean(em**2) - np.mean(em * es), Phat); nis = np.mean(nu**2) / Sh
    assert abs(d.mean()) > 5 * d.std() / N**.5 and (d.mean() > 0) == (nis > lim)
    return [round(float(t), 3) for t in (nis, lim, d.mean() / np.mean(em**2))]


r = one(normal(1.), normal(.25), 3., .25); info('Phat = 3P: NIS, limit, MSE change/P', r); assert abs(r[1] - 2 / 3) < .01 and r[0] < r[1]
r = one(normal(1.), normal(1.) + 1.5, 3., .25); info('Phat = 3P, bias 1.5: NIS, limit, MSE change/P', r); assert 2 / 3 < r[0] < 2 and r[2] > 0
r = one(normal(1.), normal(1.) + 1.5, 1 / 3, 1.); info('Phat = P/3, bias 1.5: NIS, limit, MSE change/P', r); assert 2 < r[0] < 6 and r[2] < 0
r = one(normal(1.) + 1., normal(1.) + 2., 1., 1.); info('prior mean 1 + obs bias 2: NIS, limit, MSE change/P', r); assert r[0] < 2 and r[2] > 0
b = 1.5**.5; e0 = normal(1.); e1 = .5 * e0 + .5 * (b + normal(1.))
r = one(e1, normal(1.) + b, .5, 1.); info('second update with the same bias: NIS, limit, MSE change/P', r); assert r[0] < 2 and r[2] > 0

sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
json.dump(dict(created_local=time.strftime('%Y-%m-%dT%H:%M:%S%z'), command='python P7/code/verify_p7.py', cwd=str(ROOT), python=platform.python_version(), numpy=np.__version__,
               seed=20261221, inputs={}, scripts={p: sha(ROOT / 'P7/code' / p) for p in ('fusion_model.py', 'verify_p7.py')}, result='PASS', values=OUT),
          open(ROOT / 'P7/runs/run_info.json', 'w', encoding='utf-8'), indent=1)
print('P7 PASS')
