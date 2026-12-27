"""후보마다 격자 전체의 제곱오차 합을 (매개변수, 주행, 30초 블록 홀짝, 실측 정의)로 저장한다. -> cache/sse_<ffd>_<fix>.npz"""
from engine import *
import itertools, json, sys, time
from concurrent.futures import ProcessPoolExecutor
G = lambda **k: [dict(zip(k, map(float, v))) for v in itertools.product(*k.values())]
sym = lambda *v: sorted({0., *v, *[-x for x in v]})
FACE = {f'{n}_{r}': (f, r) for n, f in dict(down=None, up=('x', 180), px=('y', 90), mx=('y', -90), py=('x', -90), my=('x', 90)).items() for r in (0, 90, 180, 270)}
GRID = {'1d': G(g=np.arange(-8, 8.01, .25)), '2a': G(N=np.arange(-115, -79.9, 1)), '2b': G(x0=np.arange(-105, -74.9, 2.5), k=np.r_[.1, .2, .3, .5, .7, .85, 1, 1.25, 1.5, 2, 2.5, 3]),
        '3': [dict(cm=0., cp=0.)]+G(cm=np.r_[.03, .06, .1, .14, .178, .25, .32, .4, .5, .7, 1.], cp=np.arange(0, 360, 15)), '4a': G(az_rot=np.arange(-45, 45.1, 1)), '4b': G(tag=np.arange(-20, 20.1, .5)), '4c': G(az_rot=np.arange(-45, 45.1, 5), tag=np.arange(-20, 20.1, 2)),
        '5a': G(tx=np.arange(-40, 40.1, 4), ty=np.arange(-40, 40.1, 4)), '5b': [dict(face=k) for k in FACE], '6a': G(ax=sym(.05, .1, .2, .4, .6), ay=sym(.05, .1, .2, .4, .6), az=sym(.05, .1, .2, .4, .6)), '6b': G(fwd=sym(.05, .1, .2, .3), left=sym(.05, .1, .2, .3), h=sym(.05, .1, .2, .3)),
        '7a': G(tau=np.arange(-6, 6.01, .3)), '7b': G(tau=np.arange(-6, 6.01, .6), tag=np.arange(-20, 20.1, 2)), '9a': G(f0=np.arange(6.25, 6.7501, .025), bw=np.r_[30., 50, 75, 100, 150, 200, 400]), '10': G(a10=np.arange(-20, 20.1, 1), b10=np.arange(-180, 180, 15)), '8d': [dict(rule='ours')], '9b': [dict(rrc=1)]}
CHEAP = ('1d', '2a', '2b', '3', '9a', '10', '8d', '9b'); W = {}
def rrc():
    f = np.abs(F0[::STEP]-6489.6e6); T = 1/499.2e6; b = .5; lo, hi = (1-b)/2/T, (1+b)/2/T; return np.where(f <= lo, 1., np.where(f >= hi, 0., .5*(1+np.cos(np.pi*T/b*(f-lo)))))      # 송신 RRC x 수신 RRC = RC
def real(m, p):
    p = dict(p)
    if 'face' in p:
        f, r = FACE[p.pop('face')]; p['A'] = m.A0@R_('z', r) if f is None else R_(*f)@np.eye(3)@R_('z', r) if f[1] != 180 else np.eye(3)@R_('z', r)
    if p.pop('rrc', 0): p['w'] = rrc()
    return p
def cals(m, H):
    P = 10*np.log10(ports(m, H, {}).mean(1)); return {k: float(np.median(m.d[f'P_{k}']-P)) for k in MEAS}
def work(j):
    ffd, fix, c, L = j; key = (ffd, fix)
    if key not in W: W.clear(); d = data(); m = Model(ffd, fix, d); H = m.H({}); W[key] = (m, H, m.off.copy(), cals(m, H), d, d.run.map({r: i for i, r in enumerate(RUN)}).values*2+d.blk.values % 2, d[[f's_{k}' for k in MEAS]].values)
    m, H, off, cal, d, g, S = W[key]; o = np.zeros((len(L), 16, 4))
    for i, p in enumerate(L):
        p = real(m, p)
        if c in CHEAP: m.off = off
        h = H if c in CHEAP else m.H(p)
        for k in range(4):
            if k and c not in ('2a', '2b'): pass
            else: s = sval(ports(m, h, p | dict(cal=cal[MEAS[k]])))
            o[i, :, k] = np.bincount(g, (S[:, k]-s)**2, 16)
    return o.reshape(len(L), 8, 2, 4)
if __name__ == '__main__':
    J = [(f, x, c, GRID[c][i:i+20]) for f in ('old', 'new') for x in (0, 1) for c in ['base']*0+list(GRID) for i in range(0, len(GRID[c]), 20)]; t = time.time(); print(len(J), sum(len(j[3]) for j in J))
    with ProcessPoolExecutor(14) as ex:
        O = []
        for n, r in enumerate(ex.map(work, J)): O.append(r); n % 100 or print(n, round(time.time()-t), flush=True)
    for f in ('old', 'new'):
        for x in (0, 1): np.savez(R/f'cache/sse_{f}_{x}.npz', **{c: np.concatenate([o for j, o in zip(J, O) if j[:3] == (f, x, c)]) for c in GRID})
    d = data(); n = np.bincount(d.run.map({r: i for i, r in enumerate(RUN)})*2+d.blk % 2, minlength=16).reshape(8, 2); np.save(R/'cache/n.npy', n); json.dump(GRID, open(R/'cache/grid.json', 'w')); print('끝', round(time.time()-t))
