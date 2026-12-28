"""Short routes. Truth nodes every .3 s = s epochs. Lines share one 4.5 mm RT grid of 221 poses, so A1, A2, A3 use the same RT."""
import numpy as np
V = 1/33.; T = .3; TURN = np.deg2rad(5.8); XM, YM = 3.0, .5
INC = np.arange(-82.5, 90.1, 7.5); CEN = (-2.4, -1.5, -.7, .7, 1.5, 2.4)
def line_grid(th, c, flip): u = np.arange(221)/220-.5; a = np.deg2rad(th+180*flip); return np.c_[c+u*np.cos(a), u*np.sin(a), np.full(221, a)]
A1 = 2*np.arange(111); A3 = 55+np.arange(111); _k = np.arange(661) % 220; A2 = 2*np.where(_k > 110, 220-_k, _k)
def poly(x, y, head, seg):
    """turn in place + drive, sampled every .3 s"""
    P = [(x, y, head[0])]; psi = head[0]
    for h, L in zip(head, seg):
        d = (h-psi+np.pi) % (2*np.pi)-np.pi; n = int(np.ceil(abs(d)/(TURN*T)-1e-9))
        for k in range(1, n+1): P.append((x, y, psi+d*k/n))
        psi += d; n = max(1, round(L/(V*T)))
        for k in range(1, n+1): P.append((x+L*k/n*np.cos(psi), y+L*k/n*np.sin(psi), psi))
        x += L*np.cos(psi); y += L*np.sin(psi)
    return np.array(P)
inside = lambda P: np.abs(P[:, 0]).max() <= XM and np.abs(P[:, 1]).max() <= YM
def zigzag(th, c, m, flip):
    a = np.deg2rad(th); h = np.array([a, -a, a, -a])*m; L = .75; ex, ey = 4*L*np.cos(a), L*np.sin(a); P = poly(-ex/2, -m*ey/2, h, [L]*4); Q = P.copy()
    if flip: Q[:, :2] = -P[:, :2]; Q[:, 2] += np.pi
    Q[:, 0] += c; return Q
def rpoly(g, i):
    while 1:
        n = g.integers(3, 7); h = np.r_[(i+g.uniform())/40*2*np.pi, g.uniform(0, 2*np.pi, n-1)]; P = poly(g.uniform(-XM, XM), g.uniform(-YM, YM), h, g.uniform(.35, 1., n))
        if inside(P): return P
def curve(g, i):
    h0 = (i+g.uniform())/40*2*np.pi; L = g.uniform(1.5, 3.5); n = round(L/(V*T))
    while 1:
        u = np.arange(n+1)*V*T; psi = h0+sum(np.deg2rad(g.uniform(10, 50))*(np.sin(2*np.pi*u/w+p)-np.sin(p)) for w, p in zip(g.uniform(.7, 3., 2), g.uniform(0, 2*np.pi, 2)))+g.uniform(-1, 1)*u; pm = .5*(psi[1:]+psi[:-1]); P = np.c_[g.uniform(-XM, XM)+np.r_[0, np.cumsum(V*T*np.cos(pm))], g.uniform(-YM, YM)+np.r_[0, np.cumsum(V*T*np.sin(pm))], psi]
        if inside(P): return P
def build():
    J = {}; f = 0
    for i, th in enumerate(INC):
        for j, c in enumerate(CEN): J[f'A_{th:g}_{c:g}'] = line_grid(th, c, (i+j) % 2)
    for i, th in enumerate((15, 30, 45, 60, 75)):
        for j, c in enumerate((-1.6, 0., 1.6)):
            for m in (1, -1): J[f'Z_{th}_{c:g}_{m}'] = zigzag(th, c, m, (i+j+(m > 0)) % 2)
    g = np.random.default_rng(20261229)
    for i in range(40): J[f'P_{i}'] = rpoly(g, i)
    for i in range(40): J[f'C_{i}'] = curve(g, i)
    return J
if __name__ == '__main__':
    J = build(); np.savez('/home/user/w/tr/poses.npz', **J); print(len(J), 'pose sets', sum(map(len, J.values())), 'poses; all inside', all(inside(p) for p in J.values()))
    for k in 'ZPC': q = [p for n, p in J.items() if n[0] == k]; d = [np.hypot(*np.diff(p[:, :2], axis=0).T).sum() for p in q]; t = [(len(p)-1)*T for p in q]; print(k, len(q), 'length %.1f-%.1f m' % (min(d), max(d)), 'time %.0f-%.0f s' % (min(t), max(t)))
    h = np.concatenate([p[:, 2] for n, p in J.items() if n[0] in 'PC']); print('heading of P, C folded to 0-90, share per 15 deg', np.histogram(np.rad2deg(np.arcsin(np.abs(np.sin(h)))), np.arange(0, 91, 15))[0]/len(h))
