"""직접파 모델과 보정 모형. simulate(p) -> s. p 에 없는 매개변수는 보정 없음.
수직 편파(v)와 수평 편파(h)의 기여를 따로 들고 있어 후보 10 을 이득·위상 차로 넣을 수 있다."""
import os
for v in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS'): os.environ[v] = '1'
from pathlib import Path
import numpy as np, pandas as pd
R = Path(__file__).resolve().parents[1]; V = R.parents[1]; REPO = V.parent; C0 = 299792458.
DIR = dict(old=REPO/'artifacts/AWPL_STATION_SWEEP_EQ5_20261209_git', new=Path(r'C:\Users\Myoungsun Kim\Documents\Codex\2026-12-22\ffd\outputs\RT_257'))
RUN = ['B', 'C2', 'A1_R19B', 'A2_R19B', 'A2_R20', 'C2S_R20', 'S1_R18', 'S2_R18']; BAD = ['A2_R19B', 'C2S_R20', 'S2_R18']; MEAS = ['current', 'primary', 'sens', 'uncorr']
ANC = np.array([5.3564, 0, 1.8]); ZT = .232; STEP = 4; F0 = 6250.4e6+1.95e6*np.arange(257)
def R_(ax, d):
    a = np.deg2rad(d); c, s = np.cos(a), np.sin(a); return np.array({'x': [[1, 0, 0], [0, c, -s], [0, s, c]], 'y': [[c, 0, s], [0, 1, 0], [-s, 0, c]], 'z': [[c, -s, 0], [s, c, 0], [0, 0, 1]]}[ax], float)
def data(loop=False):
    M = pd.read_csv(R/'out/measured.csv')
    if loop:
        P = pd.read_csv(V/'stage4/gen/out/meas_txn.csv'); P = P[(P.route == 'Loop') & P.win & P.x.notna()].rename(columns={'t_all': 'tt'}); d = pd.DataFrame(dict(run='Loop', txn=P.txn, t=P.tt, x=P.x+2.0476936631970295, y=P.y+.00571432716697462, yaw=P.yaw))
    else: d = pd.read_csv(V/'ffd2/run6_p6/out/p6_four.csv')[['run', 'txn', 't', 'x', 'y', 'yaw', 'dx', 's6', 'old_orig', 'new_orig', 'old_fix', 'new_fix']]
    d = d.merge(M, on=['run', 'txn'], how='inner', validate='1:1'); d = d[d[[f's_{m}' for m in MEAS]].notna().all(axis=1)].sort_values(['run', 't'], key=lambda c: c.map({r: i for i, r in enumerate(RUN)}) if c.name == 'run' and not loop else c).reset_index(drop=True)
    d['dx'] = d.x-5.3586; d['blk'] = ((d.t-d.groupby('run').t.transform('min'))//30).astype(int); return d
class Model:
    def __init__(s, ffd, fix, d, step=STEP):
        s.f = F0[::step]; s.n = len(s.f); s.w = np.hanning(s.n); s.E = []; s.fix = fix; s.d = d
        for n in ('LP_plus45', 'LP_minus45'):
            z = np.load(DIR[ffd]/f'{n}_bank.npz'); s.E.append(np.stack([np.moveaxis(z[k][::step], 0, -1) for k in ('e_theta', 'e_phi')], 2).astype(np.complex64))    # (181, 361, 2, F)
        if fix: s.E = s.E[::-1]      # 첫째 = 앵커 송신 = 로그 B, 둘째 = 로그 A
        s.A0 = np.diag([-1., 1., -1.] if fix else [1., -1., -1.]); s.xy = d[['x', 'y', 'yaw']].values; s.runs = d.run.values
    def field(s, E, D, Rt):
        """D (n,3) 세계 방향, Rt (3,3) 또는 (n,3,3). -> 세계 벡터 (n, 3, F)"""
        L = D@Rt if Rt.ndim == 2 else np.einsum('ni,nij->nj', D, Rt); t = np.arccos(np.clip(L[:, 2], -1, 1)); p = np.arctan2(L[:, 1], L[:, 0]); a, b = np.rad2deg(t), (np.rad2deg(p)+180) % 360; i, j = np.minimum(a.astype(int), 179), np.minimum(b.astype(int), 359); u, w = (a-i)[:, None, None], (b-j)[:, None, None]
        e = (1-u)*((1-w)*E[i, j]+w*E[i, j+1])+u*((1-w)*E[i+1, j]+w*E[i+1, j+1]); ct, st, cp, sp = np.cos(t), np.sin(t), np.cos(p), np.sin(p); B = np.stack([np.stack([ct*cp, ct*sp, -st], 1), np.stack([-sp, cp, 0*sp], 1)], 2); B = np.einsum('ij,njk->nik', Rt, B) if Rt.ndim == 2 else Rt@B
        return np.einsum('nik,nkf->nif', B.astype(np.float32), e)
    def H(s, p, xyz=None):
        """-> (n, F, 포트, [v, h])"""
        x, y, w = s.pose(p.get('tau', 0.)); w = w+np.deg2rad(p.get('tag', 0.)); fw, lf = p.get('fwd', 0.), p.get('left', 0.); x, y = x+fw*np.cos(w)-lf*np.sin(w), y+fw*np.sin(w)+lf*np.cos(w)
        a = ANC+[p.get('ax', 0.), p.get('ay', 0.), p.get('az', 0.)]; k = np.stack([x, y, np.full_like(x, ZT+p.get('h', 0.))], 1)-a; r = np.linalg.norm(k, axis=1); k /= r[:, None]; s.r, s.k = r, k
        A = p['A'] if 'A' in p else s.A0; A = R_('x', p.get('tx', 0.))@R_('y', p.get('ty', 0.))@R_('z', p.get('az_rot', 0.))@A; c, q = np.cos(w), np.sin(w); T = np.zeros((len(x), 3, 3)); T[:, 0, 0] = T[:, 1, 1] = c; T[:, 1, 0] = q; T[:, 0, 1] = -q; T[:, 2, 2] = 1
        if s.fix: T = T@np.diag([-1., -1., 1.])
        g = np.hypot(k[:, 0], k[:, 1]); h = np.stack([-k[:, 1], k[:, 0], 0*g], 1)/np.maximum(g, 1e-9)[:, None]; v = np.cross(h, k); U = np.stack([v, h], 1).astype(np.float32); s.off = np.arccos(np.clip(-k[:, 2], -1, 1))
        e = np.einsum('nmi,nif->nmf', U, s.field(s.E[0], k, A)); ph = (np.exp(-2j*np.pi*s.f[None]*r[:, None]/C0)/r[:, None]*(F0[128]/s.f[None])).astype(np.complex64)
        return np.stack([np.einsum('nmi,nif->nmf', U, s.field(E, -k, T))*e*ph[:, None] for E in s.E], 3).transpose(0, 2, 3, 1)
    def pose(s, tau):
        if not tau: return s.xy.T
        o = np.empty_like(s.xy)
        for r in dict.fromkeys(s.runs):
            m = s.runs == r; t = s.d.t.values[m]
            for j in range(3): o[m, j] = np.interp(t+tau, t, np.unwrap(s.xy[m, j]) if j == 2 else s.xy[m, j])
        return o.T
def tap(H, w, rule='p6'):
    """H (n, F, 2) -> 첫 샘플 전력 (n, 2) [첫째 = B, 둘째 = A]"""
    P = np.abs(np.fft.ifft(H*w[None, :, None], n=1028 if H.shape[1] == 257 else 257, axis=1))**2; i = np.arange(len(H))
    m = P[i, :, P.max(1).argmax(1)] if rule == 'p6' else P.sum(2); j = (m >= .09*m.max(1, keepdims=True)).argmax(1); return P[i, j]
def sval(P): return (P[:, 1]-P[:, 0])/(P[:, 1]+P[:, 0])
def ports(m, H, p):
    """보정 순서: 10 수평 성분 -> 3 결합 -> 9 가중 -> 첫 샘플 -> 2 압축·잡음 -> 1d 이득. -> (n, 2) 전력"""
    q = (np.rad2deg(m.off)/60)**2; g = 10**(p.get('a10', 0.)*q/20)*np.exp(1j*np.deg2rad(p.get('b10', 0.))*q); h = H[..., 0]+g[:, None, None]*H[..., 1]
    if p.get('cm', 0.): c = p['cm']*np.exp(1j*np.deg2rad(p.get('cp', 0.))); h = h+c*h[..., ::-1]
    w = m.w if 'f0' not in p else np.exp(-.5*((m.f/1e9-p['f0'])/(p['bw']/1e3))**2); P = tap(h, p.get('w', w), p.get('rule', 'p6'))
    if 'N' in p or 'x0' in p:
        D = 10*np.log10(P)+p['cal']
        if 'x0' in p: D = np.where(D > p['x0'], p['x0']+p['k']*(D-p['x0']), D)
        P = 10**(D/10)+(10**(p['N']/10) if 'N' in p else 0)
    if 'g' in p: P = P*np.array([1, 10**(p['g']/10)])
    return P
def simulate(m, p): return sval(ports(m, m.H(p), p))
