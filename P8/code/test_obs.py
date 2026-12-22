"""감싸개 자체 점검. 저장소 루트에서: python -B test_obs.py"""
from common import *
from scipy.optimize import brentq
rng = np.random.default_rng(1); n = 200; A = rng.normal(size=(n, 5, 5)); P = A@A.swapaxes(1, 2)*.01+np.eye(5)*1e-4; h = rng.normal(size=(n, 5)); nu = rng.normal(0, 3, n); R = np.full(n, .1); x = rng.normal(size=(n, 5))
def run(mode, **k):
    o = Obs(None, np.zeros(1), np.zeros(1), n, mode=mode, **k); o.pend = True; x1, P1 = x.copy(), P.copy(); out = o.joseph(x1, P1, h, nu, R, np.inf); return x1, P1, out, o.rec
b = run('fixed'); x0, P0 = x.copy(), P.copy(); JOSEPH(x0, P0, h, nu, R, np.inf); assert np.array_equal(b[0], x0) and np.array_equal(b[1], P0)
# Huber: 고정 사전분포 MAP의 정의식 w*|백색화 사후잔차| = delta를 직접 푼 값과 비교 (기존 robust_pose_ekf.py의 brentq 식과 같다)
u = run('huber'); g = np.einsum('si,sij,sj->s', h, P, h)/R; un = nu/np.sqrt(R); m = 0
for i in range(n):
    f = lambda w: -1.345 if w == 0 else w*abs(un[i])/(1+w*g[i])-1.345
    w = 1. if abs(un[i])/(1+g[i]) <= 1.345 else brentq(f, 0, 1, xtol=1e-14); m += w < 1; assert abs(u[3]['R'][0, i]/(R[i]/w)-1) < 1e-6
assert 10 < m < n-10
s = run('soft', tau=.7); assert np.allclose(s[3]['R'][0], np.float32(R*np.maximum(1, (.7/np.maximum(abs(h[:, 2]), 1e-3))**2)), rtol=1e-6)
o = run('oracle_good'); assert (np.abs(o[3]['e1']) <= np.abs(o[3]['e0'])).all() and (np.abs(wrap(b[0][:, 2])) > np.abs(wrap(x[:, 2]))).any()
l = run('lanes', plan={0: [3, 7]}); assert np.array_equal(l[0][3], x[0]) and np.array_equal(l[1][7], P[0]) and np.array_equal(l[0][1], b[0][1])
# 헤딩 갱신 항등식 e1 = e0 + K nu
assert np.allclose(b[3]['e1'][0], wrap(x[:, 2]+b[3]['K'][0]*nu), atol=1e-5)
print('test_obs OK, Huber 작동', m)
