"""C6 필터(kernel_multi.run, K=1)와 policy_replay.py 의 정책·지표를 numba 로 옮긴 것. 수식과 순서는 원본 그대로이고, 스테이션 모델과 V_s, kappa_s 만 인자로 받는다.
원본과의 일치는 check_kernel.py 가 확인한다."""
import json, os
from pathlib import Path
import numpy as np, numba as nb
W = Path(os.environ.get('RERUN_WORK', '/home/user/w'))
CMP = W/'research/awpl_dlp_vs_anchors_20261221'
CFG = json.loads((CMP/'c6_snapshot/coefficients.json').read_bytes()); COV = CFG['covariance']
AX, AY = CFG['geometry']['drive_anchor_m']; H = CFG['geometry']['height_difference_m']; SEEDS = CFG['filter']['seeds']; GATE = CFG['filter']['gate_nis']
GRID = np.array(COV['horizontal_knots_m']); B0 = CFG['range_model']['b0_m_fixed']; B1 = CFG['range_model']['b1_m_fitted']
VR = COV['kappa_r']*np.array(COV['V_r_m2']); VS6 = np.array(COV['V_s']); KS6 = COV['kappa_s']
POL = ['H0', 'H1', 'fixed', 'diag', 'turn', 'both', 'ctl', 'axis', 'flat', 'flat15']

class Station:
    """c0 + a cos 2psi + b sin 2psi. 보간과 기울기는 C6 StationModel 과 같다."""
    def __init__(s, dx, c0, a, b):
        s.dx, s.C0, s.A, s.B = (np.asarray(v, float) for v in (dx, c0, a, b)); s.T = np.stack([s.dx, s.C0, s.A, s.B, *(np.gradient(v, s.dx) for v in (s.C0, s.A, s.B))])
    def hs(s, x, psi):
        d = np.clip(np.asarray(x)-AX, s.dx[0], s.dx[-1]); return np.interp(d, s.dx, s.C0)+np.interp(d, s.dx, s.A)*np.cos(2*psi)+np.interp(d, s.dx, s.B)*np.sin(2*psi)

@nb.njit(cache=True)
def _ip(x, X, Y):
    n = len(X)
    if x <= X[0]: return Y[0]
    if x >= X[n-1]: return Y[n-1]
    j = np.searchsorted(X, x, side='right')-1
    return (Y[j+1]-Y[j])/(X[j+1]-X[j])*(x-X[j])+Y[j]

@nb.njit(cache=True)
def _upd(St, P, Hr, nu, R, drop):
    n = 5; PH = np.zeros(n)
    for i in range(n):
        for j in range(n): PH[i] += P[i, j]*Hr[j]
    S = R
    for i in range(n): S += Hr[i]*PH[i]
    if not (nu*nu/S <= GATE): return 1
    if drop: return 2
    K = PH/S; A = np.eye(n)
    for i in range(n):
        St[i] += K[i]*nu
        for j in range(n): A[i, j] -= K[i]*Hr[j]
    P[:, :] = A@P@A.T
    for i in range(n):
        for j in range(n): P[i, j] += K[i]*K[j]*R
    return 0

@nb.njit(cache=True)
def _run(ut, ud, uw, st0, xt, xs, xz, speed, T, vs, ks, pol, out, cnt, sy0, Pyy, nis, krm, ctl, chosen):
    """st0 (S, 3) 초기 자세. out (len(u), S, 3) 운동 갱신 뒤 자세, 반환 (epoch, S, 3) RF 시점 자세."""
    S = len(st0); n = 5; ne = 0
    while ne < len(xt) and xt[ne] <= ut[-1]: ne += 1
    ep = np.zeros((ne, S, 3)); ARW = np.deg2rad(.08); BG = np.deg2rad(.0003)**2; RB = .01**2/100
    for q in range(S):
        St = np.zeros(n); St[:3] = st0[q]; P = np.zeros((n, n)); P[0, 0] = P[1, 1] = .01; P[2, 2] = sy0**2; P[3, 3] = np.deg2rad(.03)**2; P[4, 4] = .1**2; xi = 0; out[0, q] = St[:3]
        for k in range(1, len(ut)):
            dt = ut[k]-ut[k-1]; ds = ud[k]; dpm = .5*(uw[k]+uw[k-1])*dt; dpe = dpm-St[3]*dt; pm = St[2]+dpe/2; c = np.cos(pm); s = np.sin(pm)
            St[0] += ds*c; St[1] += ds*s; St[2] += dpe
            a = -ds*s; b = ds*c                                                             # P = F P F' + Q
            for j in range(n): P[0, j] += a*P[2, j]; P[1, j] += b*P[2, j]; P[2, j] -= dt*P[3, j]
            for j in range(n): P[j, 0] += a*P[j, 2]; P[j, 1] += b*P[j, 2]; P[j, 2] -= dt*P[j, 3]
            qs = (.01*ds)**2+1e-8; P[0, 0] += qs*c*c+1e-8; P[1, 1] += qs*s*s+1e-8; P[0, 1] += qs*c*s; P[1, 0] += qs*c*s; P[2, 2] += ARW**2*dt+(.01*dpm)**2; P[3, 3] += BG*dt; P[4, 4] += RB*dt
            while xi < ne and xt[xi] <= ut[k]:
                z = xz[xi]
                if pol >= 1 and z > .5 and z < 15:
                    dx = St[0]-AX; dy = St[1]-AY; r2 = dx*dx+dy*dy; L2 = r2+H*H; L = np.sqrt(L2); J = 1/L+2*B1*H*H/(L2*L2); Hr = np.zeros(n); Hr[0] = dx*J; Hr[1] = dy*J; Hr[4] = 1.
                    _upd(St, P, Hr, z-(L+B0+B1*r2/L2+St[4]), krm*_ip(np.sqrt(r2), GRID, VR), False)
                if pol >= 2 and np.isfinite(xs[xi]):
                    d = St[0]-AX; dc = min(max(d, T[0, 0]), T[0, -1]); c2 = np.cos(2*St[2]); s2 = np.sin(2*St[2]); A_ = _ip(dc, T[0], T[2]); B_ = _ip(dc, T[0], T[3])
                    Hr = np.zeros(n); Hr[2] = -2*A_*s2+2*B_*c2
                    if d > T[0, 0] and d < T[0, -1]: Hr[0] = _ip(dc, T[0], T[4])+_ip(dc, T[0], T[5])*c2+_ip(dc, T[0], T[6])*s2
                    diag = abs((np.rad2deg(St[2])+45) % 90-45) > 37.5; turn = speed[xi] >= 2.
                    drop = (pol == 3 and diag) or (pol == 4 and turn) or (pol == 5 and diag and turn) or (pol == 6 and ctl[xi, q]) or (pol == 7 and abs((np.rad2deg(St[2])+45) % 90-45) < 7.5) or (pol >= 8 and abs(Hr[2]) < (np.sin(np.deg2rad(15.)) if pol == 8 else .5)*2*np.hypot(A_, B_)); chosen[xi, q] = drop
                    nn = xs[xi]-(_ip(dc, T[0], T[1])+A_*c2+B_*s2); SS = ks*_ip(np.sqrt((St[0]-AX)**2+(St[1]-AY)**2), GRID, vs)
                    for i_ in range(n):
                        for j_ in range(n): SS += Hr[i_]*P[i_, j_]*Hr[j_]
                    nis[q, 0] += nn*nn/SS; nis[q, 1] += 1
                    f = _upd(St, P, Hr, xs[xi]-(_ip(dc, T[0], T[1])+A_*c2+B_*s2), ks*_ip(np.sqrt((St[0]-AX)**2+(St[1]-AY)**2), GRID, vs), drop)
                    cnt[q, 0] += 1; cnt[q, 1] += f == 1; cnt[q, 2] += f == 2; cnt[q, 3] += f == 0
                ep[xi, q] = St[:3]; Pyy[xi, q] = P[2, 2]; xi += 1
            out[k, q] = St[:3]
    return ep

wrap = lambda a: (a+np.pi) % (2*np.pi)-np.pi
class Drive:
    """한 입력의 고정 부분. X 는 (t, s, 거리)."""
    def __init__(s, U, Tr, win):
        s.U = U[(U[:, 0] >= win[0]) & (U[:, 0] <= win[1])]; s.Tr = Tr; s.w = win; u = s.U; a = u[0, 0]; P0 = [np.interp(a, Tr[:, 0], Tr[:, j]) for j in (1, 2, 3)]; s.st0 = np.zeros((len(SEEDS), 3))
        for i, q in enumerate(SEEDS): g = np.random.default_rng(q); s.st0[i] = [P0[0]+g.normal(0, .1), P0[1]+g.normal(0, .1), P0[2]+g.normal(0, np.deg2rad(3))]
        s.cum = np.r_[0., np.cumsum(abs(np.rad2deg(u[:, 2])))]; g = s.w[0]+np.arange(1, int(np.floor(win[1]-win[0]))+1); s.g = g; s.kk = np.searchsorted(u[:, 0], g, 'right')-1
        age = g-u[np.maximum(s.kk, 0), 0]; st = (s.kk < 1) | (age > 1.); ind = np.searchsorted(Tr[:, 0], g); gap = np.diff(Tr[:, 0])[np.clip(ind-1, 0, len(Tr)-2)]; s.valid = (g >= Tr[0, 0]) & (g <= Tr[-1, 0]) & (gap <= .5) & ~st
        s.true = np.stack([np.interp(g, Tr[:, 0], Tr[:, j]) for j in (1, 2, 3)], 1)
    def yaw0(s, deg):
        """same seeds, initial yaw error scaled from 3 deg to deg"""
        g = s.st0.copy(); a = np.interp(s.U[0, 0], s.Tr[:, 0], s.Tr[:, 3]); g[:, 2] = a+(g[:, 2]-a)*deg/3; return g
    def speed(s, X):
        t = X[(X[:, 0] >= s.w[0]) & (X[:, 0] <= s.w[1]), 0]; u = s.U; l = np.searchsorted(u[:, 0], t-.5); h = np.searchsorted(u[:, 0], t, 'right'); return (s.cum[h]-s.cum[l])/np.maximum(h-l, 1)
    def run(s, X, pol, model=None, vs=VS6, ks=KS6, y0=3., full=False, krm=1., ctl=None):
        x = X[(X[:, 0] >= s.w[0]) & (X[:, 0] <= s.w[1])]; u = s.U; t = x[:, 0].copy(); l = np.searchsorted(u[:, 0], t-.5); h = np.searchsorted(u[:, 0], t, 'right'); sp = (s.cum[h]-s.cum[l])/np.maximum(h-l, 1)
        S = len(SEEDS); out = np.zeros((len(u), S, 3)); cnt = np.zeros((S, 4), np.int64); T = np.zeros((7, 2)) if model is None else model.T; Pyy = np.zeros((len(t), S)); nis = np.zeros((S, 2)); chosen = np.zeros((len(t), S), np.bool_)
        ep = _run(u[:, 0].copy(), u[:, 1].copy(), u[:, 2].copy(), s.st0 if y0 == 3 else s.yaw0(y0), t, x[:, 1].copy(), x[:, 2].copy(), sp, np.ascontiguousarray(T), np.asarray(vs, float), float(ks), POL.index(pol), out, cnt, np.deg2rad(y0), Pyy, nis, float(krm), np.zeros((len(t), S), np.bool_) if ctl is None else np.r_[ctl, np.zeros((len(t)-len(ctl), S), np.bool_)], chosen)
        st = out[np.maximum(s.kk, 0)]; y = np.rad2deg(wrap(st[:, :, 2]-s.true[:, None, 2]))[s.valid]; L = np.sqrt((y**2).mean(0))
        if not full: return L
        n = len(ep); e = wrap(ep[:, :, 2]-np.interp(t[:n], s.Tr[:, 0], s.Tr[:, 3])[:, None]); return L, dict(pos=np.sqrt(((st[:, :, :2]-s.true[:, None, :2])[s.valid]**2).sum(2).mean(0)), chosen=chosen, cnt=cnt, y=y, g=s.g[s.valid]-s.w[0], nees=(e**2/Pyy[:n]).mean(0), nis=nis[:, 0]/np.maximum(nis[:, 1], 1), nisrej=cnt[:, 1]/np.maximum(cnt[:, 0], 1), Pend=np.rad2deg(np.sqrt(Pyy[n-1])))
