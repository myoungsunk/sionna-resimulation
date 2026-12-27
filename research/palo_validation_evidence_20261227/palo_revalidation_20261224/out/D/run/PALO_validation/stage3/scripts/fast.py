"""Direct 와 같은 식을 numba 로 옮긴 것. 속도용이며 common.Direct 와의 일치는 이 파일을 실행해 확인한다."""
from common import *
sys.path.append(str(S3/'pylib'))
os.environ["NUMBA_CACHE_DIR"] = str(CACHE/"nb"); from numba import njit
@njit(cache=True)
def _pat(E, a, b, c, ct, st, cp, sp, out):
    """out (f, 3): 국소 직교 성분"""
    i = int(a); j = int(b); u = a-i; v = b-j; w0 = (1-u)*(1-v); w1 = u*(1-v); w2 = (1-u)*v; w3 = u*v
    A = E[i, j]; B_ = E[i+1, j]; C = E[i, j+1]; D = E[i+1, j+1]
    for f in range(A.shape[0]):
        t = A[f, 0]*w0+B_[f, 0]*w1+C[f, 0]*w2+D[f, 0]*w3; p = A[f, 1]*w0+B_[f, 1]*w1+C[f, 1]*w2+D[f, 1]*w3
        out[f, 0] = t*(ct*cp)-p*sp; out[f, 1] = t*(ct*sp)+p*cp; out[f, 2] = -t*st
@njit(cache=True)
def _ang(k0, k1, k2, ph0, d, n0, n1):
    th = np.arccos(min(max(k2, -1.), 1.)); ph = np.arctan2(k1, k0); a = min(max(th/d, 0.), n0-1-1e-9); b = min(max(((ph-ph0) % (2*np.pi))/d, 0.), n1-1-1e-9)
    return a, b, np.cos(th), np.sin(th), np.cos(ph), np.sin(ph)
@njit(cache=True)
def _V(Ep, Em, x, y, psi, L, AX, AY, H, ph0, d, w, f0, df, V):
    """V (2, f): 창, 1/f, 지연 위상을 곱한 포트 응답. L<0 이면 기하 거리를 쓴다."""
    k0 = x-AX; k1 = y-AY; k2 = -H; r = np.sqrt(k0*k0+k1*k1+k2*k2); k0 /= r; k1 /= r; k2 /= r; L = r if L < 0 else L; n = len(w); A = np.empty((n, 3), np.complex128); T = np.empty((n, 3), np.complex128)
    a, b, ct, st, cp, sp = _ang(k0, -k1, -k2, ph0, d, Ep.shape[0], Ep.shape[1]); _pat(Ep, a, b, 0, ct, st, cp, sp, A)      # 앵커: RX180 = diag(1,-1,-1)
    c = np.cos(psi); s = np.sin(psi); a, b, ct, st, cp, sp = _ang(-c*k0-s*k1, s*k0-c*k1, -k2, ph0, d, Ep.shape[0], Ep.shape[1]); z = np.exp(-2j*np.pi*f0*L/299792458.); dz = np.exp(-2j*np.pi*df*L/299792458.)
    for q in range(2):
        _pat(Ep if q == 0 else Em, a, b, 0, ct, st, cp, sp, T); g = z
        for f in range(n):
            e0 = A[f, 0]; e1 = -A[f, 1]; e2 = -A[f, 2]; V[q, f] = ((c*e0+s*e1)*T[f, 0]+(c*e1-s*e0)*T[f, 1]+e2*T[f, 2])*w[f]*g; g *= dz
    return r
@njit(cache=True)
def _hs(Ep, Em, D, x, y, psi, AX, AY, H, ph0, d, w, f0, df, dx, dp, free):
    N = len(x); out = np.empty((N, 4)); tap = np.empty(N, np.int64); V = np.empty((2, len(w)), np.complex128); nt = D.shape[0]; P = np.empty((2, nt))
    for n in range(N):
        r = _V(Ep, Em, x[n], y[n], psi[n], -1., AX, AY, H, ph0, d, w, f0, df, V); mx = 0.
        for t in range(nt):
            for q in range(2):
                a = 0j
                for f in range(len(w)): a += V[q, f]*D[t, f]
                P[q, t] = a.real**2+a.imag**2
            mx = max(mx, np.sqrt(P[0, t]+P[1, t]))
        i = 0
        while np.sqrt(P[0, i]+P[1, i]) < .3*mx: i += 1
        tap[n] = i; out[n, 0] = (P[1, i]-P[0, i])/(P[0, i]+P[1, i])
        for m in range(3):
            s = [0., 0.]
            for g in range(2):
                e = 1-2*g; _V(Ep, Em, x[n]+(e*dx if m == 0 else 0.), y[n]+(e*dx if m == 1 else 0.), psi[n]+(e*dp if m == 2 else 0.), -1. if free else r, AX, AY, H, ph0, d, w, f0, df, V); a = 0j; b = 0j
                for f in range(len(w)): a += V[0, f]*D[i, f]; b += V[1, f]*D[i, f]
                a2 = a.real**2+a.imag**2; b2 = b.real**2+b.imag**2; s[g] = (b2-a2)/(a2+b2)
            out[n, m+1] = (s[0]-s[1])/(2*(dp if m == 2 else dx))
    return out, tap
class Fast(Direct):
    def __init__(self): super().__init__(); self.Dt = self.D.T.copy(); self.a = tuple(np.asarray(e) for e in self.E)
    def model(self, tag, free=False):
        g = np.deg2rad(tag); F = self.F
        def f(x, y, psi):
            o, _ = _hs(*self.a, self.Dt, np.ascontiguousarray(x), np.ascontiguousarray(y), psi+g, F.AX, F.AY, F.HEIGHT, self.ph0, self.d, self.w, 6250.4e6, 1.95e6, .01, np.deg2rad(.5), free); return o.T
        return f
if __name__ == '__main__':
    import time
    a, b = Direct(), Fast(); g = np.random.default_rng(1); m = np.zeros(4); T = [0, 0]
    for k in range(120):
        r = ROUTES[k % 3]; T_ = inputs(r)['Tr']; q = T_[g.integers(0, len(T_), 20)]; x, y, p = q[:, 1]+g.normal(0, .3, 20), q[:, 2]+g.normal(0, .3, 20), q[:, 3]+g.normal(0, .3, 20); tag = TAGS[k % 13]; fr = k % 5 == 0
        t = time.time(); u = np.array(a.model(tag, fr)(x, y, p)); T[0] += time.time()-t; t = time.time(); v = np.array(b.model(tag, fr)(x, y, p)); T[1] += (time.time()-t)*(k > 0); m = np.maximum(m, np.abs(u-v).max(1))
    print('Direct vs Fast 최대차 h hx hy hpsi', m, 'ms/호출', T[0]/120*1e3, T[1]/119*1e3); sys.exit(int(m.max() > 1e-8))
