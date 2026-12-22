"""Independent audit of P1 (own implementation; does not import P1 code)."""
import csv, sys
import numpy as np
rng = np.random.default_rng(777)
h = 1.568
d2r, r2d = np.radians, np.degrees

def ang(a):  # horizontal unit vector at map angle a
    return np.array([np.cos(a), np.sin(a), 0.0])

def dip(p_t, p_a, k):  # dipole-dipole LoS coupling: p_t . (p_a - k (k.p_a))
    return p_t @ (p_a - k * (k @ p_a))

def brute(r, phi, psi, mode):
    k = np.array([r*np.cos(phi), r*np.sin(phi), -h]); k /= np.linalg.norm(k)
    # anchor local +45 = (1,1,0)/sqrt2 -> diag(1,-1,-1) -> map angle -45 deg ; local -45 -> map +45
    if mode == 'TD':   # anchor +45 port only; tag A = local -45 (map psi-45), B = local +45
        qa = dip(ang(psi - np.pi/4), ang(-np.pi/4), k)**2
        qb = dip(ang(psi + np.pi/4), ang(-np.pi/4), k)**2
    else:              # AD: anchor A=+45 (map -45), B=-45 (map +45); tag single -45 port
        qa = dip(ang(psi - np.pi/4), ang(-np.pi/4), k)**2
        qb = dip(ang(psi - np.pi/4), ang(+np.pi/4), k)**2
    return (qa - qb) / (qa + qb)

def Delta(r, phi):
    m = r*r / (r*r + 2*h*h)
    return -np.arctan2(m*np.cos(2*phi), 1 + m*np.sin(2*phi))

def s_ad(r, phi, psi):
    m = r*r / (r*r + 2*h*h); z = np.exp(2j*(psi - np.pi/4 - phi))
    return (1j*np.exp(2j*phi) * (z - m)/(1 - m*z)).real

print('--- A2: 24 random poses, brute 3-D vs cos2(psi-Delta) and AD closed form')
mx = [0, 0]
for i in range(24):
    r, phi, psi = rng.uniform(0, 5), rng.uniform(-np.pi, np.pi), rng.uniform(-np.pi, np.pi)
    e1 = brute(r, phi, psi, 'TD') - np.cos(2*(psi - Delta(r, phi)))
    e2 = brute(r, phi, psi, 'AD') - s_ad(r, phi, psi)
    mx = [max(mx[0], abs(e1)), max(mx[1], abs(e2))]
    if i < 5: print(f'r={r:.3f} phi={r2d(phi):8.2f} psi={r2d(psi):8.2f}  TD brute={brute(r,phi,psi,"TD"):+.12f} err={e1:+.1e}  AD err={e2:+.1e}')
print('max |err| TD, AD:', mx)
# Cartesian form (P1-3) and r->0
for dx, dy in ((0.01, 0.003), (1e-4, -2e-4), (1.2, -0.7), (-3.3, 0.0), (3.06, 0.0)):
    r, phi = np.hypot(dx, dy), np.arctan2(dy, dx)
    c = -np.arctan2(dx*dx - dy*dy, 2*h*h + (dx+dy)**2)
    print(f'dx={dx} dy={dy}: Delta polar={r2d(Delta(r,phi)):.6f} deg, cartesian={r2d(c):.6f}, small-r approx={r2d(-(dx*dx-dy*dy)/(2*h*h)):.6f}')
print('TD at r=0 vs cos2psi:', max(abs(brute(0.0, 0.0, p, 'TD') - np.cos(2*p)) for p in np.linspace(-3, 3, 31)),
      ' AD:', max(abs(brute(0.0, 0.0, p, 'AD') - np.cos(2*p)) for p in np.linspace(-3, 3, 31)))
# anchor -45 port variant sign
def brute_m45(r, phi, psi):
    k = np.array([r*np.cos(phi), r*np.sin(phi), -h]); k /= np.linalg.norm(k)
    qa = dip(ang(psi - np.pi/4), ang(np.pi/4), k)**2; qb = dip(ang(psi + np.pi/4), ang(np.pi/4), k)**2
    return (qa - qb)/(qa + qb)
r, phi = 2.0, 0.3; m = r*r/(r*r+2*h*h); pg = np.linspace(0, np.pi, 7)
dm = np.arctan2(m*np.cos(2*phi), 1 - m*np.sin(2*phi))
print('anchor -45 port: s = -cos2(psi - D\'), tanD\'=+m cos2phi/(1-m sin2phi): err',
      max(abs(brute_m45(r, phi, p) + np.cos(2*(p - dm))) for p in pg))

print('--- A3: sensitivity, zeros, ambiguity, sigma_eq numbers (brute on a fine grid)')
psi = np.linspace(0, 2*np.pi, 720000, endpoint=False)
for r, phi in ((0, 0), (1.3, 0.8), (3.3, 2.4)):
    s = np.array([np.cos(2*(psi - Delta(r, phi)))])[0]
    a_num = np.gradient(np.array([brute(r, phi, p, 'TD') for p in psi[::2000]]), psi[::2000])
    a_an = -2*np.sin(2*(psi[::2000] - Delta(r, phi)))
    a = -2*np.sin(2*(psi - Delta(r, phi)))
    nz = int((np.diff(np.sign(np.r_[a, a[0]])) != 0).sum())
    amb = [int((np.diff(np.sign(np.r_[s, s[0]] - c)) != 0).sum()) for c in (-0.9, 0.0, 0.5)]
    print(f'r={r} phi={phi}: max|a_num-a_an|(coarse FD)={abs(a_num[1:-1]-a_an[1:-1]).max():.2e}, zeros of a per turn={nz}, headings per s level={amb}')
a = np.abs(-2*np.sin(2*psi)); sig = 0.09
se = sig/np.maximum(a, 1e-300)
print('min sigma_eq deg:', r2d(se.min()), ' fractions <3,5,10 deg:', [(se < d2r(t)).mean() for t in (3, 5, 10)])
print('formula fractions:', [1 - 2/np.pi*np.arcsin(sig/(2*d2r(t))) for t in (3, 5, 10)], ' mean info*sig^2:', (a*a).mean())
# Fisher with psi-dependent variance: MC score variance
N = 4_000_000; p0 = 0.4
mu = lambda p: np.cos(2*p); var = lambda p: 0.09**2 + 0.05*np.sin(2*p)**2
x = mu(p0) + np.sqrt(var(p0))*rng.standard_normal(N); e = 1e-5
ll = lambda p: -0.5*np.log(var(p)) - (x - mu(p))**2/(2*var(p))
score = (ll(p0+e) - ll(p0-e))/(2*e)
a0 = -2*np.sin(2*p0); vp = 0.05*2*np.sin(2*p0)*np.cos(2*p0)*2
print('Fisher MC (score variance):', score.var(), ' formula a^2/V + V\'^2/(2V^2):', a0*a0/var(p0) + vp*vp/(2*var(p0)**2), ' mean term only:', a0*a0/var(p0))
# noise propagation
N = 2_000_000
for s0, snr in ((0.0, 200), (0.6, 200), (0.6, 30), (0.95, 50)):
    T = 1.0; Nn = T/snr
    w = lambda: np.sqrt(Nn/2)*(rng.standard_normal(N) + 1j*rng.standard_normal(N))
    qa = abs(np.sqrt(T*(1+s0)/2) + w())**2; qb = abs(np.sqrt(T*(1-s0)/2) + w())**2
    sh = (qa-qb)/(qa+qb)
    print(f's={s0} SNR={snr}: MC var={sh.var():.5e} formula={2*(1-s0**2)/snr + 2*(1+s0**2)/snr**2:.5e}  MC mean={sh.mean():.5f} formula={s0*snr/(snr+2):.5f}')
qa = 0.7 + 0.02*rng.standard_normal(N); qb = 0.3 + 0.02*rng.standard_normal(N)
print('additive equal noise: MC var', ((qa-qb)/(qa+qb)).var(), ' formula 2 sn^2 (1+s^2)/T^2 =', 2*0.02**2*(1+0.4**2)/1.0)

print('--- A4: position-uncertainty version')
def grad_fd(dx, dy, p, e=1e-6):
    f = lambda q: brute(np.hypot(q[0], q[1]), np.arctan2(q[1], q[0]), q[2], 'TD')
    q0 = np.array([dx, dy, p]); return np.array([(f(q0 + e*np.eye(3)[i]) - f(q0 - e*np.eye(3)[i]))/(2*e) for i in range(3)])
def grad_an(dx, dy, p):
    Nn, Dd = dx*dx - dy*dy, 2*h*h + (dx+dy)**2; q = Nn*Nn + Dd*Dd
    Dx = -(2*dx*Dd - 2*Nn*(dx+dy))/q; Dy = -(-2*dy*Dd - 2*Nn*(dx+dy))/q
    a = -2*np.sin(2*(p + np.arctan2(Nn, Dd))); return np.array([-a*Dx, -a*Dy, a])
er = 0; er2 = 0; er3 = 0
for _ in range(30):
    dx, dy, p = rng.uniform(-4, 4), rng.uniform(-4, 4), rng.uniform(-3, 3)
    H = grad_an(dx, dy, p); er = max(er, abs(H - grad_fd(dx, dy, p)).max())
    L = rng.normal(size=(3, 3))*np.array([[.1], [.1], [.2]]); P = L@L.T + 1e-4*np.eye(3); v = 0.0081
    post = np.linalg.inv(np.linalg.inv(P) + np.outer(H, H)/v)
    b = P[:2, 2]/P[2, 2]; Pc = P[:2, :2] - np.outer(P[:2, 2], P[:2, 2])/P[2, 2]
    Ieff = (H[2] + H[:2]@b)**2/(v + H[:2]@Pc@H[:2])
    er2 = max(er2, abs((1/post[2, 2] - 1/P[2, 2])/Ieff - 1))
    # uncorrelated: sigma_eff^2 = (v + Hp Ppp Hp)/s_psi^2  <=> added info = 1/sigma_eff^2
    P0 = np.diag(np.diag(P)); post0 = np.linalg.inv(np.linalg.inv(P0) + np.outer(H, H)/v)
    er3 = max(er3, abs((1/post0[2, 2] - 1/P0[2, 2])*((v + H[:2]@P0[:2, :2]@H[:2])/H[2]**2) - 1))
print('H_s analytic vs FD of brute:', er, ' I_eff vs 3x3 (rel):', er2, ' sigma_eff uncorrelated (rel):', er3)
Hn = grad_fd(0.0, 0.0, 0.5); print('brute FD position gradient at nadir:', Hn[:2], ' s_psi:', Hn[2])
for nm, dx, dy in (('nadir', 0, 0), ('r=2 centre', 2, 0), ('r=2 phi=40', 2*np.cos(.7), 2*np.sin(.7))):
    J = np.array([grad_fd(dx, dy, p) for p in np.linspace(0, 2*np.pi, 36, endpoint=False)])
    fad = lambda q: brute(np.hypot(q[0], q[1]), np.arctan2(q[1], q[0]), q[2], 'AD')
    JA = np.array([[(fad(np.array([dx, dy, p]) + 1e-6*np.eye(3)[i]) - fad(np.array([dx, dy, p]) - 1e-6*np.eye(3)[i]))/2e-6 for i in range(3)] for p in np.linspace(0, 2*np.pi, 36, endpoint=False)])
    print(nm, 'singular values TD:', np.round(np.linalg.svd(J, compute_uv=False), 6), ' AD:', np.round(np.linalg.svd(JA, compute_uv=False), 6))

print('--- A5: L1/L2 vs s_L3 on 899 poses')
rows = list(csv.DictReader(open(sys.argv[1], encoding='utf-8-sig')))
g = lambda k: np.array([float(q[k]) for q in rows])
x, y, ps, l3, l5, l6 = g('x_m'), g('y_m'), d2r(g('psi_deg')), g('s_L3'), g('s_L5'), g('s_L6')
rms = lambda v: float(np.sqrt(np.mean(v*v)))
print('n =', len(rows), ' max|y - 0.0156| =', abs(y-0.0156).max(), ' max|y| =', abs(y).max())
for nm, ax, ay in (('RT anchor (5.3564,0)', 5.3564, 0.0), ('meas anchor (5.3586,0.0156)', 5.3586, 0.0156)):
    dx, dy = x-ax, y-ay; r, ph = np.hypot(dx, dy), np.arctan2(dy, dx)
    td = np.cos(2*(ps - Delta(r, ph))); ad = s_ad(r, ph, ps)
    tdflip = np.cos(2*(ps + Delta(r, ph)))
    print(nm, ': RMS L1 %.4f  L2 TD %.4f  L2 AD %.4f  (L2 TD with opposite Delta sign %.4f)' % (rms(np.cos(2*ps)-l3), rms(td-l3), rms(ad-l3), rms(tdflip-l3)))
    if ax == 5.3564: td_rt = td; r_rt = r
    else:
        print('  max |L2TD(RT anchor) - L2TD(meas anchor)| all poses: %.4f ; for r<0.1 m: %.5f (n=%d, min r RT %.4f, meas %.4f)' % (abs(td-td_rt).max(), abs(td-td_rt)[r_rt < 0.1].max(), (r_rt < 0.1).sum(), r_rt.min(), r.min()))
print('RMS(s_L5 - s_L6) =', rms(l5-l6))
st = np.array([q['station'] for q in rows]); out = []
for u in sorted(set(st), key=lambda u: x[st == u].mean()):
    i = st == u; p = ps[i]
    A = np.c_[np.ones(i.sum()), np.cos(p), np.sin(p), np.cos(2*p), np.sin(2*p), np.cos(3*p), np.sin(3*p), np.cos(4*p), np.sin(4*p)]
    c = np.linalg.lstsq(A, l3[i], rcond=None)[0]
    A2 = A[:, [0, 3, 4]]; c2 = np.linalg.lstsq(A2, l3[i], rcond=None)[0]
    out.append((x[i].mean()-5.3564, i.sum(), r2d(np.arctan2(c[4], c[3]))/2, r2d(np.arctan2(c2[2], c2[1]))/2, np.hypot(c[3], c[4]), np.hypot(c[1], c[2]), np.hypot(c[5], c[6]), np.linalg.cond(A)))
print('dx  n  psi0(9-term)  psi0(3-term)  eta2  a1  a3  cond')
for o in out: print('%+.3f %3d %+7.2f %+7.2f %.3f %.3f %.3f %.1f' % o)
o = np.array(out); nr = abs(o[:, 0]) < 0.7
print('slope of psi0 near nadir deg/m:', np.polyfit(o[nr, 0], o[nr, 2], 1)[0], ' sign(psi0)*sign(dx) all same for |dx|>0.2:', set(np.sign(o[abs(o[:, 0]) > .2, 2]*o[abs(o[:, 0]) > .2, 0])))
