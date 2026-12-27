"""원본 C6 필터(ekf.run_ekf5f)와 Mb 직접파 모델(stage3/scripts/fast.py)을 한 numba 커널로 옮긴 것. 식과 순서는 같고 관측 모델과 분산만 인자로 받는다.
s 의 관측 모델 = 스테이션 표 T(x, psi+g0) + Σ w_j * eta_j * 직접파(x, y, psi+g_j; delta_j dB). 원본과의 일치는 check_kernel.py 가 확인한다."""
import os, sys
os.environ.setdefault('NUMBA_NUM_THREADS', '1')
from pathlib import Path
V = Path(os.environ.get('PALO_V', '/home/user/pv/research/palo_validation_20261222')); sys.path[:0] = [str(V/'stage3/scripts'), str(V/'stage4/gen/scripts')]
import common as C
from common import *
from fast import Fast, _ang
from numba import njit
VS0 = np.array(COV['V_s']); KS0 = COV['kappa_s']; VR0 = np.array(COV['V_r_m2'])*COV['kappa_r']; GRID = np.array(COV['horizontal_knots_m']); PR = np.array([ekf.AXd, ekf.AYd, ekf.H, *M4.c])
OUTD = Path(__file__).parents[1]/'out'

def table(m, g=0.):
    """ekf.Model -> (7, n) 배열: dx, C0, A, B 와 기울기. g(deg): psi+g 로 평가하는 표를 psi 의 표로 돌린다."""
    a = 2*np.deg2rad(g); c, s = np.cos(a), np.sin(a); r = lambda u, v: (u*c+v*s, v*c-u*s); A, B = r(m.A, m.B); dA, dB = r(m.dA, m.dB); return np.stack([m.dx, m.C0, A, B, m.dC0, dA, dB])
ZERO = np.zeros((7, 2)); ZERO[0] = [-9, 9]
def add(*p):
    """[(계수, 표)] 의 선형 결합. dx 가 같아야 한다."""
    o = p[0][1].copy(); assert all(np.array_equal(o[0], t[0]) for _, t in p); o[1:] = sum(w*t[1:] for w, t in p); return o
class SM:
    """관측 모델: 표 + 직접파 성분 [(가중치, 각도 deg, delta dB)]."""
    def __init__(s, T=None, D=()): s.T = ZERO if T is None else T; s.D = np.array([(w, np.deg2rad(g), 10**(d/10)) for w, g, d in D], float).reshape(-1, 3)
    def h(s, x, y, psi, off=(0., 0.)):
        """off: 앵커 이동(지도 m)."""
        return _hvec(np.ascontiguousarray(x, dtype=float)-off[0], np.ascontiguousarray(y, dtype=float)-off[1], np.ascontiguousarray(psi, dtype=float), s.T, s.D, *mb(), PR)
_mb = None
def mb():
    global _mb
    if _mb is None: f = Fast(); _mb = (f.a[0], f.a[1], f.Dt, np.array([f.F.AX, f.F.AY, f.F.HEIGHT, f.ph0, f.d, 6250.4e6, 1.95e6]), f.w)
    return _mb

@njit(cache=True)
def _ip(x, X, Y):
    n = len(X)
    if x <= X[0]: return Y[0]
    if x >= X[n-1]: return Y[n-1]
    j = np.searchsorted(X, x, side='right')-1; return (Y[j+1]-Y[j])/(X[j+1]-X[j])*(x-X[j])+Y[j]
@njit(cache=True)
def _tab(x, psi, T, AX):
    d = x-AX; X = T[0]; n = len(X); dc = min(max(d, X[0]), X[n-1]); c2 = np.cos(2*psi); s2 = np.sin(2*psi); a = _ip(dc, X, T[2]); b = _ip(dc, X, T[3])
    hx = _ip(dc, X, T[4])+_ip(dc, X, T[5])*c2+_ip(dc, X, T[6])*s2 if X[0] < d < X[n-1] else 0.; return _ip(dc, X, T[1])+a*c2+b*s2, hx, -2*a*s2+2*b*c2
FM = {'contract', 'reassoc', 'nsz', 'arcp'}
@njit(cache=True, fastmath=FM)
def _pt(E, a, b, ct, st, cp, sp, o):
    """fast._pat 과 같은 식을 실수부·허수부로 나눠 o (6, f) 에 쓴다."""
    i = int(a); j = int(b); u = a-i; v = b-j; w0 = (1-u)*(1-v); w1 = u*(1-v); w2 = (1-u)*v; w3 = u*v; A = E[i, j]; B_ = E[i+1, j]; C_ = E[i, j+1]; D = E[i+1, j+1]; x = ct*cp; y = ct*sp
    for f in range(E.shape[2]):
        tr = A[f, 0].real*w0+B_[f, 0].real*w1+C_[f, 0].real*w2+D[f, 0].real*w3; ti = A[f, 0].imag*w0+B_[f, 0].imag*w1+C_[f, 0].imag*w2+D[f, 0].imag*w3
        pr = A[f, 1].real*w0+B_[f, 1].real*w1+C_[f, 1].real*w2+D[f, 1].real*w3; pi = A[f, 1].imag*w0+B_[f, 1].imag*w1+C_[f, 1].imag*w2+D[f, 1].imag*w3
        o[0, f] = tr*x-pr*sp; o[1, f] = ti*x-pi*sp; o[2, f] = tr*y+pr*cp; o[3, f] = ti*y+pi*cp; o[4, f] = -tr*st; o[5, f] = -ti*st
@njit(cache=True, fastmath=FM)
def _mix(A, T, c, s, o):
    """앵커 장과 태그 패턴의 곱 (2, f). fast._V 의 마지막 식에서 창과 위상만 뺀 것."""
    for f in range(A.shape[1]):
        e0r = A[0, f]; e0i = A[1, f]; e1r = -A[2, f]; e1i = -A[3, f]; e2r = -A[4, f]; e2i = -A[5, f]; xr = c*e0r+s*e1r; xi = c*e0i+s*e1i; yr = c*e1r-s*e0r; yi = c*e1i-s*e0i
        o[0, f] = xr*T[0, f]-xi*T[1, f]+yr*T[2, f]-yi*T[3, f]+e2r*T[4, f]-e2i*T[5, f]; o[1, f] = xr*T[1, f]+xi*T[0, f]+yr*T[3, f]+yi*T[2, f]+e2r*T[5, f]+e2i*T[4, f]
@njit(cache=True, fastmath=FM)
def _dot(ar, ai, br, bi):
    r = 0.; i = 0.
    for f in range(len(ar)): r += ar[f]*br[f]-ai[f]*bi[f]; i += ar[f]*bi[f]+ai[f]*br[f]
    return r*r+i*i
@njit(cache=True)
def _dir(Ep, Em, D, G, w, x, y, psi, dl, grad, W_):
    """직접파 s 와 (x, y, psi) 미분. fast._hs 와 같은 식(미분에서 거리 위상과 탭은 고정). 첫 탭은 직선거리 지연 둘레 29개에서 찾는다(먼 탭은 문턱 0.3 아래. check_kernel 이 이전 값으로 확인)."""
    AX, AY, H, ph0, d, f0, df = G; n0 = Ep.shape[0]; n1 = Ep.shape[1]; nf = len(w); A = W_[0:6]; T = W_[6:12]; O = W_[12:16]; Q = W_[16:18]; Z = W_[18:20]
    k0 = x-AX; k1 = y-AY; r = np.sqrt(k0*k0+k1*k1+H*H); c = np.cos(psi); s = np.sin(psi)
    def geo(X, Y): a0 = X-AX; a1 = Y-AY; q = np.sqrt(a0*a0+a1*a1+H*H); return a0/q, a1/q, -H/q
    k0, k1, k2 = geo(x, y); a, b, ct, st, cp, sp = _ang(k0, -k1, -k2, ph0, d, n0, n1); _pt(Ep, a, b, ct, st, cp, sp, A); a, b, ct, st, cp, sp = _ang(-c*k0-s*k1, s*k0-c*k1, -k2, ph0, d, n0, n1)
    _pt(Ep, a, b, ct, st, cp, sp, T); _mix(A, T, c, s, O[0:2]); _pt(Em, a, b, ct, st, cp, sp, T); _mix(A, T, c, s, O[2:4]); z = np.exp(-2j*np.pi*f0*r/299792458.); dz = np.exp(-2j*np.pi*df*r/299792458.)
    for f in range(nf): Z[0, f] = w[f]*z.real; Z[1, f] = w[f]*z.imag; z *= dz
    nt = D.shape[0]; c0 = int(round(r/299792458.*4*nf*df)); lo = max(0, c0-14); hi = min(nt, c0+15); P = np.empty((hi-lo, 2)); mx = 0.
    for t in range(lo, hi):
        for f in range(nf): v = D[t, f]; Q[0, f] = Z[0, f]*v.real-Z[1, f]*v.imag; Q[1, f] = Z[0, f]*v.imag+Z[1, f]*v.real
        P[t-lo, 0] = _dot(O[0], O[1], Q[0], Q[1]); P[t-lo, 1] = _dot(O[2], O[3], Q[0], Q[1]); mx = max(mx, np.sqrt(P[t-lo, 0]+P[t-lo, 1]))
    i = 0
    while np.sqrt(P[i, 0]+P[i, 1]) < .3*mx: i += 1
    h = (dl*P[i, 1]-P[i, 0])/(P[i, 0]+dl*P[i, 1]); g = np.zeros(3)
    if grad:
        for f in range(nf): v = D[i+lo, f]; Q[0, f] = Z[0, f]*v.real-Z[1, f]*v.imag; Q[1, f] = Z[0, f]*v.imag+Z[1, f]*v.real
        for m in (2, 0, 1):
            e = np.deg2rad(.5) if m == 2 else .01; u = np.zeros(2)
            for k in range(2):
                z_ = e*(1-2*k); k0, k1, k2 = geo(x+(z_ if m == 0 else 0.), y+(z_ if m == 1 else 0.)); p = psi+(z_ if m == 2 else 0.); c = np.cos(p); s = np.sin(p)
                if m < 2: a, b, ct, st, cp, sp = _ang(k0, -k1, -k2, ph0, d, n0, n1); _pt(Ep, a, b, ct, st, cp, sp, A)
                a, b, ct, st, cp, sp = _ang(-c*k0-s*k1, s*k0-c*k1, -k2, ph0, d, n0, n1); _pt(Ep, a, b, ct, st, cp, sp, T); _mix(A, T, c, s, O[0:2]); a2 = _dot(O[0], O[1], Q[0], Q[1]); _pt(Em, a, b, ct, st, cp, sp, T); _mix(A, T, c, s, O[2:4]); b2 = dl*_dot(O[2], O[3], Q[0], Q[1]); u[k] = (b2-a2)/(a2+b2)
            g[m] = (u[0]-u[1])/(2*e)
    return h, g[0], g[1], g[2]
@njit(cache=True)
def _obs(x, y, psi, T, DC, Ep, Em, D, G, w, PR, grad, V_):
    h, hx, hp = _tab(x, psi, T, PR[0]); hy = 0.
    for j in range(len(DC)): a, b, c, d = _dir(Ep, Em, D, G, w, x, y, psi+DC[j, 1], DC[j, 2], grad, V_); q = DC[j, 0]; h += q*a; hx += q*b; hy += q*c; hp += q*d
    return h, hx, hy, hp
@njit(cache=True)
def _hvec(x, y, psi, T, DC, Ep, Em, D, G, w, PR):
    V_ = np.empty((20, len(w))); o = np.empty(len(x))
    for i in range(len(x)): o[i] = _obs(x[i], y[i], psi[i], T, DC, Ep, Em, D, G, w, PR, False, V_)[0]
    return o
@njit(cache=True)
def _up(St, P, Hr, nu, R, gate):
    n = 5; PH = np.zeros(n); S = R
    for i in range(n):
        for j in range(n): PH[i] += P[i, j]*Hr[j]
    for i in range(n): S += Hr[i]*PH[i]
    ni = nu*nu/S
    if not (ni <= gate): return ni, False
    A = np.eye(n); K = PH/S
    for i in range(n):
        St[i] += K[i]*nu
        for j in range(n): A[i, j] -= K[i]*Hr[j]
    P[:, :] = A@P@A.T
    for i in range(n):
        for j in range(n): P[i, j] += K[i]*K[j]*R
    return ni, True
@njit(cache=True)
def _run(ut, ud, uw, st0, xt, xs, xr, useR, useS, GRID, VR, RS, T, DC, Ep, Em, D, G, w, PR, gate):
    S = len(st0); ne = 0
    while ne < len(xt) and xt[ne] <= ut[-1]: ne += 1
    ep = np.zeros((ne, S, 3)); pv = np.zeros((ne, S)); nis = np.full((2, ne, S), np.nan); acc = np.zeros((2, ne, S), np.bool_); AX, AY, H, b0, b1 = PR; ARW = np.deg2rad(.08); BG = np.deg2rad(.0003)**2; RB = .01**2/100; V_ = np.empty((20, len(w)))
    for q in range(S):
        St = np.zeros(5); St[:3] = st0[q]; P = np.zeros((5, 5)); P[0, 0] = P[1, 1] = .01; P[2, 2] = np.deg2rad(3.)**2; P[3, 3] = np.deg2rad(.03)**2; P[4, 4] = .1**2; xi = 0
        for k in range(1, len(ut)):
            dt = ut[k]-ut[k-1]; ds = ud[k]; dpm = .5*(uw[k]+uw[k-1])*dt; dpe = dpm-St[3]*dt; pm = St[2]+dpe/2; c = np.cos(pm); s = np.sin(pm); St[0] += ds*c; St[1] += ds*s; St[2] += dpe
            F = np.eye(5); F[0, 2] = -ds*s; F[1, 2] = ds*c; F[2, 3] = -dt; qs = (.01*ds)**2+1e-8; P = F@P@F.T; P[0, 0] += qs*c*c+1e-8; P[1, 1] += qs*s*s+1e-8; P[0, 1] += qs*c*s; P[1, 0] += qs*c*s; P[2, 2] += ARW**2*dt+(.01*dpm)**2; P[3, 3] += BG*dt; P[4, 4] += RB*dt
            while xi < ne and xt[xi] <= ut[k]:
                if useR and .5 < xr[xi] < 15:
                    dx = St[0]-AX; dy = St[1]-AY; r2 = dx*dx+dy*dy; L2 = r2+H*H; L = np.sqrt(L2); J = 1/L+2*b1*H*H/(L2*L2); Hr = np.array([dx*J, dy*J, 0., 0., 1.]); nis[0, xi, q], acc[0, xi, q] = _up(St, P, Hr, xr[xi]-(L+b0+b1*r2/L2+St[4]), _ip(np.sqrt(r2), GRID, VR), gate)
                if useS and np.isfinite(xs[xi]):
                    h, hx, hy, hp = _obs(St[0], St[1], St[2], T, DC, Ep, Em, D, G, w, PR, True, V_); Hr = np.array([hx, hy, hp, 0., 0.]); nis[1, xi, q], acc[1, xi, q] = _up(St, P, Hr, xs[xi]-h, _ip(np.hypot(St[0]-AX, St[1]-AY), GRID, RS), gate)
                ep[xi, q] = St[:3]; pv[xi, q] = P[2, 2]; xi += 1
    return ep, pv, nis, acc
def run(r, arm, X, m=None, V=None, ks=None, rot=0, seeds=ekf.SEEDS):
    """common.run 과 같은 반환 형식. X: (t, s, 거리). V, ks: s 의 분산과 팽창(없으면 원본)."""
    z = inputs(r); U = z['U']; t0, t1 = z['win']; U = U[(U[:, 0] >= t0) & (U[:, 0] <= t1)]; X = X[(X[:, 0] >= t0) & (X[:, 0] <= t1)]; a = U[0, 0]; x0, y0, p0 = truth(r, a); g = [np.random.default_rng(s) for s in seeds]
    st = np.zeros((len(seeds), 3)); st[:, 0] = [x0+q.normal(0, .1) for q in g]; st[:, 1] = [y0+q.normal(0, .1) for q in g]; st[:, 2] = [p0+q.normal(0, np.deg2rad(3)) for q in g]
    if rot: st = rotate(rot)(st)
    m = m or SM(); RS = (VS0 if V is None else np.asarray(V))*(KS0 if ks is None else ks); ep, pv, nis, acc = _run(*(np.ascontiguousarray(U[:, i]) for i in (0, 1, 2)), st, *(np.ascontiguousarray(X[:, i]) for i in (0, 1, 2)), arm != 'H0', arm == 'H2', GRID, VR0, RS, m.T, m.D, *mb(), PR, ekf.GATE)
    t = X[:len(ep), 0]; tp = truth(r, t)[2]; h = np.rad2deg(ekf.wrap(ep[..., 2]-tp[:, None])); f = lambda i: [(tt, nis[i, k], acc[i, k]) for k, tt in enumerate(t) if np.isfinite(nis[i, k, 0])]
    return dict(t=t, h=h, St=ep, P=pv, rmse=np.sqrt((h**2).mean(0)), mirror=((np.abs(h) > 30).mean(0) > .1).astype(int), rec=dict(r=f(0), s=f(1)))
