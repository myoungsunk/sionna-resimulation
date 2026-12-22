"""Self-check of P1/derivation.md. usage: python P1/code/verify_p1.py  (from the research folder). Reads P0 table, writes P1/runs and P1/figures."""
import csv, hashlib, json, platform, sys, time
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
sys.path.insert(0, str(Path(__file__).parent))
import pol_model as pm

ROOT = Path(__file__).resolve().parents[2]
POSES = ROOT / 'P0/runs/pose_levels/pose_levels_899.csv'
OUT, D = {}, np.degrees
rng = np.random.default_rng(20261221)


def check(name, value, limit):
    OUT[name] = dict(value=float(value), limit=limit)
    print('%-52s %.3e  (< %.1e)' % (name, value, limit))
    assert value < limit, name


def info(name, value):
    OUT[name] = value
    print('%-52s %s' % (name, value))


def rz(a):
    return np.array([[np.cos(a), -np.sin(a), 0], [np.sin(a), np.cos(a), 0], [0, 0, 1]])


def brute(dx, dy, psi, structure, element='dipole'):
    """Direct 3-D vectors, no closed form. A = RX -45 for TD (P0 1.3)."""
    e = {+1: np.array([1, 1, 0]) / 2**.5, -1: np.array([1, -1, 0]) / 2**.5}
    k = np.array([dx, dy, -pm.H]); k /= np.linalg.norm(k)
    R_a = np.diag([1., -1., -1.])

    def field(R, p, d):
        local = R.T @ d
        if element == 'dipole':
            v = p - local * (local @ p)
        else:                                   # Huygens source: e x-d plus magnetic part
            v = (p - local * (local @ p)) + np.cross(np.cross([0, 0, 1.], p), local)
        return R @ v
    a = lambda port: field(R_a, e[port], k)
    t = lambda port: field(rz(psi), e[port], -k)
    if structure == 'TD':
        qa, qb = (t(-1) @ a(+1))**2, (t(+1) @ a(+1))**2
    else:
        qa, qb = (t(-1) @ a(+1))**2, (t(-1) @ a(-1))**2
    return (qa - qb) / (qa + qb), qa + qb


# --- 1. closed form = 3-D vectors ---
P = np.c_[rng.uniform(-5, 5, (400, 2)), rng.uniform(-np.pi, np.pi, 400)]
r, phi, psi = np.hypot(P[:, 0], P[:, 1]), np.arctan2(P[:, 1], P[:, 0]), P[:, 2]
m = pm.m_dipole(r)
for st, f, pw in (('TD', pm.s_td(psi, phi, m), pm.power_td(phi, m)), ('AD', pm.s_ad(psi, phi, m), pm.power_ad(psi, phi, m))):
    b = np.array([brute(*p, st) for p in P])
    check(f'L2 {st} closed vs 3-D vectors, s', abs(b[:, 0] - f).max(), 1e-10)
    check(f'L2 {st} closed vs 3-D vectors, power', abs(b[:, 1] - pw).max(), 1e-10)
    b = np.array([brute(*p, st, 'huygens')[0] for p in P])
    check(f'Huygens {st} = cos 2psi everywhere (L1)', abs(b - np.cos(2 * psi)).max(), 1e-10)

# --- 2. analytic = numeric derivatives, including nadir ---
S = {'TD': pm.s_td, 'AD': pm.s_ad}
G = {'TD': pm.grad_td, 'AD': pm.grad_ad}
Pn = np.vstack([P, [[0, 0, a] for a in np.linspace(-3, 3, 13)]])
for st in S:
    f = lambda q: S[st](q[:, 2], np.arctan2(q[:, 1], q[:, 0]), pm.m_dipole(np.hypot(q[:, 0], q[:, 1])))
    num = np.stack([(8 * (f(Pn + e) - f(Pn - e)) - f(Pn + 2 * e) + f(Pn - 2 * e)) / 12e-4 for e in 1e-4 * np.eye(3)], -1)   # 4th order
    check(f'{st} gradient analytic vs numeric', abs(num - G[st](*Pn.T)).max(), 1e-7)
    check(f'{st} position gradient at nadir', abs(G[st](*Pn[-13:].T)[:, :2]).max(), 1e-14)

# --- 3. AD: s0 + eta cos 2psi is the exact DC and 2-psi part, residual formula ---
grid = np.linspace(0, 2 * np.pi, 720, endpoint=False)
A = np.c_[np.ones(720), np.cos(2 * grid), np.sin(2 * grid)]
e1 = e2 = 0
for ri in (0.5, 1.5, 3.3, 5.0):
    for ph in np.radians([0, 30, 45, 100, 200]):
        s = pm.s_ad(grid, ph, pm.m_dipole(ri)); c = np.linalg.lstsq(A, s, rcond=None)[0]
        s0, eta, _, rms = pm.ad_fourier(ph, pm.m_dipole(ri))
        e1 = max(e1, abs(c - [s0, eta, 0]).max()); e2 = max(e2, abs(np.std(s - A @ c) - rms))
check('AD s0, eta, psi0 vs least squares', e1, 1e-10)
check('AD dropped-harmonic RMS', e2, 1e-10)
for ri in (1.0, 2.0, 3.3, 5.0):
    mi = pm.m_dipole(ri)
    info(f'r={ri}: theta, m, TD delta(phi=0), AD eta, AD dropped RMS', [round(float(v), 4) for v in
         (D(np.arctan(ri / pm.H)), mi, D(pm.delta_td(0, mi)), 1 - mi**2, pm.ad_fourier(0, mi)[3])])

# --- 4. practical port model: eq (5) and its order; ellipticity -> eta ---
C = np.cos(2 * grid)


def port(g, rp, rm):
    a, b = (1 + g) * (1 + rp * C), (1 - g) * (1 - rm * C)
    return (a - b) / (a + b)


res = []
for t in (1.0, 0.5):                              # halving g and the rho difference must cut the DC residual at least 4x
    g, eta, ep = .06 * t, .9, .03 * t
    res.append(abs(port(g, eta + ep, eta - ep).mean() - (g * (1 - eta**2 / 2) - eta * ep / 2)))
res = [float(v) for v in res]; info('eq(5) s0 residual at (g=.06,eps=.03) and half', res); assert res[1] < res[0] / 4
g, eta, ep = .06, .9, .03
check('4-psi coefficient -eta(eps+g eta)/2', abs(2 * (port(g, eta + ep, eta - ep) * np.cos(4 * grid)).mean() + eta * (ep + g * eta) / 2), 5e-3)
kap, dl, aa = .5, .7, -.6                         # complex kappa: v = (kappa e^{j dl} cos a, sin a)
v = np.array([kap * np.exp(1j * dl) * np.cos(aa), np.sin(aa)])
q = lambda t: abs(np.cos(t) * v[0] + np.sin(t) * v[1])**2
s = (q(grid) - q(grid + np.pi / 2)) / (abs(v)**2).sum()
eta_c = np.sqrt(1 - (kap * np.sin(2 * aa) * np.sin(dl) / (abs(v)**2).sum())**2)
check('TD elliptic wave: eta = linear pol. degree', abs(2 * abs((s * np.exp(-2j * grid)).mean()) - eta_c), 1e-10)

# --- 5. special points ---
for ri in (0, 1., 3.3):
    for ph in np.radians([0, 60, 135]):
        dlt = pm.delta_td(ph, pm.m_dipole(ri))
        z = dlt + np.arange(4) * np.pi / 2
        x, y = ri * np.cos(ph), ri * np.sin(ph)
        assert abs(pm.grad_td(x, y, z)[:, 2]).max() < 1e-12
        for st in S:                              # level crossings per turn: 4 inside, 0 outside, zeros of a_psi: 4
            sc = S[st](grid + 1e-4, ph, pm.m_dipole(ri))
            n = lambda c: int((np.diff(np.sign(np.r_[sc, sc[0]] - c)) != 0).sum())
            assert [n(-.7), n(.137), n(.8)] == [4, 4, 4], (st, ri, ph)
            a = G[st](x, y, grid + 1e-4)[:, 2]
            assert (np.diff(np.sign(np.r_[a, a[0]])) != 0).sum() == 4
            assert abs(abs(sc).max() - 1) < 2e-2   # both structures reach +-1 for real kappa > 0
info('special points: 4 zeros of a_psi, 4 headings per s', 'pass')
gm = np.radians(np.arange(0, 360, .5))
k33 = (1 - pm.m_dipole(3.3)) / (1 + pm.m_dipole(3.3))
info('TD min power: r=3.3 value (kappa^2), phi deg', [round(float(pm.power_td(gm, pm.m_dipole(3.3)).min()), 4), float(D(gm[pm.power_td(gm, pm.m_dipole(3.3)).argmin()]))])
check('TD min power = kappa^2', abs(pm.power_td(gm, pm.m_dipole(3.3)).min() - k33**2), 1e-12)
a_ad = abs(pm.grad_ad(3.3 * np.cos(.4), 3.3 * np.sin(.4), grid)[:, 2]).max()
info('AD max |s_psi| at r=3.3, phi=0.4 and bound 2/kappa', [round(float(a_ad), 3), round(2 / k33, 3)])
assert a_ad <= 2 / k33

# --- 6. Fisher information and noise propagation ---
x = np.linspace(-8, 8, 200001)


def fisher(mu, var, p, e=1e-5):
    lp = lambda q: -.5 * np.log(2 * np.pi * var(q)) - (x - mu(q))**2 / (2 * var(q))
    d = (lp(p + e) - lp(p - e)) / (2 * e)
    return np.trapezoid(d**2 * np.exp(lp(p)), x)


mu, var = lambda p: np.cos(2 * p), lambda p: .09**2 + .05 * (1 - np.cos(2 * p)**2)
err = 0
for p in (.02, .3, .7, 1.2):
    a = -2 * np.sin(2 * p); vp = -.1 * np.cos(2 * p) * a
    err = max(err, abs(sum(pm.info_psi(a, var(p), vp)) / fisher(mu, var, p) - 1))
check('Fisher incl. variance derivative vs integral', err, 1e-5)
n, T = 2_000_000, 1.0
for s_true, snr in ((0., 200.), (.6, 200.), (.98, 200.), (.6, 30.)):
    N = T / snr
    w = lambda: np.sqrt(N / 2) * (rng.standard_normal(n) + 1j * rng.standard_normal(n))
    qa, qb = (abs(np.sqrt(T * (1 + sg * s_true) / 2) + w())**2 for sg in (1, -1))
    sh = (qa - qb) / (qa + qb)
    check(f'field-noise Var(s), s={s_true} SNR={snr:.0f}: rel. err', abs(sh.var() / pm.var_s_field(s_true, snr) - 1), .15 if snr < 100 else .03)
    check(f'field-noise mean = s SNR/(SNR+2), s={s_true} SNR={snr:.0f}', abs(sh.mean() - s_true * snr / (snr + 2)), 5e-3)
qa, qb = .8 * (1 + .02 * rng.standard_normal(n)), .2 + .01 * rng.standard_normal(n)
check('general port variance formula: rel. err', abs(((qa - qb) / (qa + qb)).var() / pm.var_s_ports(.8, .2, .016**2, .01**2) - 1), .02)
sD = .3; s0 = .6                                   # dB noise on D
sh = np.tanh(np.arctanh(s0) + (np.log(10) / 20) * sD * rng.standard_normal(n))
check('dB noise: sigma_s = (1-s^2)(ln10/20) sigma_D, rel. err', abs(sh.std() / ((1 - s0**2) * np.log(10) / 20 * sD) - 1), .01)

# --- 7. position uncertainty, rank ---
err = 0
for st in S:
    for p in P[:100]:
        hs = G[st](*p); L = rng.normal(size=(3, 3)) * [[.1], [.1], [.2]]; C0 = L @ L.T + 1e-4 * np.eye(3); v = .0081
        post = np.linalg.inv(np.linalg.inv(C0) + np.outer(hs, hs) / v)
        K = C0 @ hs / (hs @ C0 @ hs + v)
        err = max(err, abs(C0 - np.outer(K, hs @ C0) - post).max(), abs((1 / post[2, 2] - 1 / C0[2, 2]) / max(1, pm.info_effective(hs, C0, v)) - pm.info_effective(hs, C0, v) / max(1, pm.info_effective(hs, C0, v))))
        assert np.linalg.matrix_rank(np.outer(hs, hs), tol=1e-9) <= 1
check('effective heading information vs 3x3 information matrix', err, 1e-6)
rank = {}
for st in S:
    for nm, dx, dy in (('nadir', 0, 0), ('centreline r=2', 2., 0.), ('r=2 phi=40', 2 * np.cos(.7), 2 * np.sin(.7))):
        J = G[st](np.full(72, float(dx)), np.full(72, float(dy)), grid[::10])
        rank[f'{st} {nm}'] = int(np.linalg.matrix_rank(J, tol=1e-8))
info('rank of stacked H_s, one place, full turn, known increments', rank)
assert rank['TD r=2 phi=40'] == 1 and rank['AD r=2 phi=40'] == 3 and rank['TD nadir'] == rank['AD nadir'] == 1
for ri in (.5, 1., 2., 3.3):
    gr = pm.grad_td(ri, 0., .3); info(f'TD d(delta)/dx at r={ri}, phi=0 [deg/m]', round(float(D(-gr[0] / gr[2])), 2))
for tau, want in ((3, .342), (5, .655), (10, .834)):
    x0 = np.clip(.09 / (2 * np.radians(tau)), 0, 1)
    info(f'eta=1, sigma_s=.09: fraction of headings with sigma_psi,eq < {tau} deg', round(float(1 - 2 * np.arcsin(x0) / np.pi), 3))
    brute_f = np.mean(D(.09 / np.maximum(abs(2 * np.sin(2 * np.linspace(0, np.pi, 1_000_001))), 1e-12)) < tau)
    assert abs(brute_f - want) < 1e-3 and abs(1 - 2 * np.arcsin(x0) / np.pi - want) < 1e-3
info('eta=1, sigma_s=.09: min sigma_psi,eq [deg]; sqrt(sigma_s/2) half width of dead zone [deg]', [round(float(D(.045)), 2), round(float(D(np.sqrt(.045))), 1)])

# --- 8. L2 against L3 on the 899 poses (existing P0 table only) ---
rows = list(csv.DictReader(open(POSES, encoding='utf-8-sig')))
g = lambda k: np.array([float(q[k]) for q in rows])
dx, dy, ps, l3 = g('x_m') - 5.3564, g('y_m'), np.radians(g('psi_deg')), g('s_L3')     # RT anchor, P0 1.1
rr, ph = np.hypot(dx, dy), np.arctan2(dy, dx)
pred = {'L1': np.cos(2 * ps), 'L2 TD': pm.s_td(ps, ph, pm.m_dipole(rr)), 'L2 AD': pm.s_ad(ps, ph, pm.m_dipole(rr))}
info('RMS of (model - s_L3), 899 centreline poses', {k: round(float(np.sqrt(np.mean((v - l3)**2))), 4) for k, v in pred.items()})
assert abs(D(.045) - 2.578) < 1e-3
assert all(abs(np.sqrt(np.mean((pred[k] - l3)**2)) - w) < 5e-4 for k, w in (('L1', .2206), ('L2 TD', .5655), ('L2 AD', .3402)))
st_id, har = np.array([q['station'] for q in rows]), []
for u in sorted(set(st_id), key=lambda u: dx[st_id == u].mean()):
    i = st_id == u; p = ps[i]
    A = np.c_[np.ones(i.sum()), *[f(k * p) for k in (1, 2, 3, 4) for f in (np.cos, np.sin)]]
    c, _, rk, _ = np.linalg.lstsq(A, l3[i], rcond=None); assert rk == 9
    har.append([dx[i].mean(), c[0], np.hypot(c[3], c[4]), D(np.arctan2(c[4], c[3]) / 2), np.hypot(c[1], c[2]), np.hypot(c[5], c[6]), np.std(l3[i] - A @ c)])
har = np.array(har)
np.savetxt(ROOT / 'P1/runs/l3_station_harmonics.csv', har, delimiter=',', fmt='%.5f', header='dx_rt_anchor_m,s0,eta2,psi0_deg,amp_1psi,amp_3psi,resid_rms', comments='')
assert abs(har[0, 3] + 7.57) < .01 and abs(har[-1, 3] - 11.18) < .01
near = abs(har[:, 0]) < .7
info('L3 psi0 slope at nadir [deg/m]', round(float(np.polyfit(har[near, 0], har[near, 3], 1)[0]), 2))
info('L3 psi0 at outermost stations [deg] vs L2 TD', [round(float(v), 2) for v in (har[0, 3], har[-1, 3], D(pm.delta_td(0, pm.m_dipole(har[0, 0]))), D(pm.delta_td(0, pm.m_dipole(har[-1, 0]))))])
info('L3 max amplitude of 1-psi and 3-psi harmonics', [round(float(v), 3) for v in har[:, 4:6].max(0)])

# --- figures ---
plt.rcParams.update({'font.size': 8, 'axes.grid': True, 'grid.color': '.9'})
fig, ax = plt.subplots(1, 3, figsize=(11, 3.2)); deg = D(grid); col = ['#0072B2', '#009E73', '#D55E00']
for c, ri in zip(col, (0.5, 2., 3.3)):
    mi, ph0 = pm.m_dipole(ri), np.radians(30)
    ax[0].plot(deg, pm.s_td(grid, ph0, mi), color=c, label=f'r = {ri} m')
    s0, eta, _, _ = pm.ad_fourier(ph0, mi)
    ax[1].plot(deg, pm.s_ad(grid, ph0, mi), color=c); ax[1].plot(deg, s0 + eta * C, color=c, ls='--', lw=.8)
    a = pm.grad_td(ri * np.cos(ph0), ri * np.sin(ph0), grid)[:, 2]
    ax[2].semilogy(deg, D(.09 / np.maximum(abs(a), 1e-9)), color=c)
ax[0].set_title('L2, tag dual port, phi = 30 deg'); ax[1].set_title('L2, anchor dual port (dashed: s0 + eta cos 2psi)')
ax[2].set_title('TD sigma_psi,eq, sigma_s = 0.09'); ax[2].set_ylim(2, 100); ax[2].set_ylabel('deg'); ax[0].legend(); ax[0].set_ylabel('s')
[q.set(xlabel='psi (deg)', xlim=(0, 180)) for q in ax]; fig.tight_layout(); fig.savefig(ROOT / 'P1/figures/fig1_curves.png', dpi=160)
fig, ax = plt.subplots(1, 3, figsize=(11, 3.2)); R, F = np.meshgrid(np.linspace(0, 5, 101), np.radians(np.arange(-180, 181, 5)))
im = ax[0].pcolormesh(D(F), R, D(pm.delta_td(F, pm.m_dipole(R))), cmap='RdBu', vmin=-45, vmax=45, shading='auto'); fig.colorbar(im, ax=ax[0]); ax[0].set_title('L2 TD phase shift Delta (deg)')
im = ax[1].pcolormesh(D(F), R, pm.ad_fourier(F, pm.m_dipole(R))[0], cmap='RdBu', vmin=-1, vmax=1, shading='auto'); fig.colorbar(im, ax=ax[1]); ax[1].set_title('L2 AD s0 (eta = 1 - m^2)')
[(q.set_xlabel('phi (deg)'), q.set_ylabel('r (m)')) for q in ax[:2]]
d = np.linspace(-3.4, 3.4, 200); ax[2].plot(d, D(pm.delta_td(np.where(d < 0, np.pi, 0), pm.m_dipole(abs(d)))), 'k', label='L2 TD')
ax[2].plot(d, 0 * d, color='.5', ls='--', label='L1'); ax[2].plot(har[:, 0], har[:, 3], 'o', ms=3.5, color=col[2], label='L3 (FFD)'); ax[2].legend()
ax[2].set_title('2psi phase on the centreline'); ax[2].set_xlabel('dx (m)'); ax[2].set_ylabel('psi0 (deg)'); fig.tight_layout(); fig.savefig(ROOT / 'P1/figures/fig2_maps_l3.png', dpi=160)

sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
json.dump(dict(created_local=time.strftime('%Y-%m-%dT%H:%M:%S%z'), command='python P1/code/verify_p1.py', cwd=str(ROOT), python=platform.python_version(), numpy=np.__version__,
               seed=20261221, inputs={'P0/runs/pose_levels/pose_levels_899.csv': sha(POSES)}, scripts={p: sha(ROOT / 'P1/code' / p) for p in ('pol_model.py', 'verify_p1.py')},
               result='PASS', values=OUT), open(ROOT / 'P1/runs/run_info.json', 'w', encoding='utf-8'), indent=1)
print('P1 PASS')
