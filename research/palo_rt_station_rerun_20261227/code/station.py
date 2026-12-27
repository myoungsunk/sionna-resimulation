"""합성 스테이션 자료와 C6 보정 절차. calibrate(poses, packets) 는 awpl_c6_range_error_20261217/code/calibrate.py 의 편파 부분과 같은 계산이다."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent)); from kern import *
import pandas as pd
sys.path.insert(0, str(Path(os.environ.get('PALO_V', '/home/user/pv/research/palo_validation_20261222'))/'stage4/gen/scripts')); import gen
from gen import hat, depth, series, marg, KN
C6 = W/'c6/research/awpl_c6_range_error_20261217'; rd = lambda f: pd.read_csv(f, float_precision='round_trip')
PO, PK, SW = rd(C6/'inputs/poses.csv'), rd(C6/'inputs/polarization.csv').sort_values(['pose_row', 'txn']).reset_index(drop=True), rd(C6/'calibration/sweeps_26.csv')
PK['pose_row'] = PO.pose_row.searchsorted(PK.pose_row); assert len(set(PK.pose_row)) == len(PO) == 895   # 자세 번호를 0..894 로
q = rd(C6/'calibration/stations_22.csv'); M_C6 = Station(q.dx, q.c0, q.a, q.b)

def calibrate(sp, row, sk, ks=None):
    """sp: 자세별 s(895), row·sk: 패킷의 자세 번호와 s. 반환: 모델, V_s, kappa_s, 자세 적합 RMS."""
    psi = 2*np.deg2rad(PO.psi_deg.values); D = np.c_[np.ones(len(psi)), np.cos(psi), np.sin(psi)]; R = []; ok = np.isfinite(sp); st = PO.station.values
    for n in SW.station: k = ok & (st == n); R.append([np.median(PO.dx_m.values[st == n]), *np.linalg.lstsq(D[k], sp[k], rcond=None)[0]])
    R = np.array(R); g = np.cumsum(np.r_[0, np.diff(R[:, 0])] >= .05); M = Station(*np.stack([R[g == i].mean(0) for i in range(g[-1]+1)]).T); pred = np.full(len(psi), np.nan); zone = np.zeros(len(psi), int)
    for i, n in enumerate(SW.station):
        k = st == n; Q = np.delete(R, i, 0); c = np.stack([np.interp(PO.dx_m.values[k], Q[:, 0], Q[:, j]) for j in (1, 2, 3)], 1); pred[k] = (c*D[k]).sum(1); zone[k] = np.digitize(abs(R[i, 0]), COV['bin_edges_m'][1:-1])
    f = np.isfinite(sk); row, sk = row[f], sk[f]; e = sk-pred[row]; m = row[1:] == row[:-1]; r1 = np.corrcoef(e[1:][m], e[:-1][m])[0, 1]; sig = pd.Series(sk).groupby(row).std().median(); e2 = (sp-pred)**2
    return M, np.array([np.nanmean(e2[zone == z]) for z in range(3)])+np.nan_to_num(sig)**2, (1+r1)/(1-r1) if ks is None else ks, dict(sigma=sig, lag1=r1, fit_rms=np.sqrt(np.nanmean((sp-M.hs(PO.dx_m.values+AX, psi/2))**2)))

def rt_station():
    """895 자세의 RT 첫 경로 전력 dB (실측 A, B). 주행 RT 와 같은 fp_obs."""
    P = pd.read_csv(W/'rf/POSES.csv'); S = np.load(W/'rf/H_full.npy', mmap_mode='r'); k = P.reset_index().sort_values('eligible_for_comparison', ascending=False, kind='stable').drop_duplicates(['attempt', 'yaw_deg'])   # 같은 스윕·yaw 의 재시도는 RT 자세가 같다
    j = PO.merge(k[['index', 'attempt', 'yaw_deg']], left_on=['station', 'psi_deg'], right_on=['attempt', 'yaw_deg'], how='left', validate='one_to_one'); assert j['index'].notna().all() and len(j) == 895
    h = S[j['index'].astype(int).values][..., 0]; n = h.shape[1]; Pw = np.abs(np.fft.ifft(h*np.hanning(n)[:, None], n=4*n, axis=1))**2; A = np.sqrt(Pw.sum(-1)); i = np.argmax(A >= .3*A.max(1, keepdims=True), 1); p = Pw[np.arange(len(h)), i]; assert (i > 0).all(); return 10*np.log10(p[:, 1]), 10*np.log10(p[:, 0])
ratio = lambda a, b: (10**(a/10)-10**(b/10))/(10**(a/10)+10**(b/10))
A0, B0_ = rt_station(); ZS = np.digitize(abs(PO.dx_m.values), gen.EDGE[1:3])
# 패킷 슬롯: 자세마다 실측 기록의 첫 거래부터 마지막 거래까지 (0.3 s 간격)
_g = PK.groupby('pose_row').txn.agg(['min', 'max']); SL = np.concatenate([np.full(b-a+1, r) for r, a, b in _g.itertuples()]); FIRST = np.r_[0, np.flatnonzero(np.diff(SL))+1, len(SL)]

def synth(c, kind, seed=0, extra=(0., 0.)):
    """kind: raw / det / gen. c: gen.fit 계수. gen.generate 의 전력, 수신 판정, s 계산과 같은 식."""
    if kind == 'raw': s = ratio(A0, B0_); return s, SL, s[SL]
    HH = hat(depth(A0, B0_), KN); mu = HH@c['dmean']+np.repeat(c['bias']+np.asarray(extra), 895)
    if kind == 'det': s = ratio(A0+mu[:895], B0_+mu[895:]); return s, SL, s[SL]
    n = len(SL); g = np.random.default_rng([20261227, seed]); u = np.zeros((3, n))
    for a, b in zip(FIRST[:-1], FIRST[1:]):
        for k in range(3): u[k, a:b] = series(g, b-a, c['w'], c['tau'])
    v = [np.sqrt(c['rho'])*u[0]+np.sqrt(1-c['rho'])*k for k in u[1:]]
    if c['marg'] is not None: v = [marg(k, c['marg']) for k in v]
    sd = np.sum(HH*c['sd'][np.r_[ZS, ZS]], 1); p = np.stack([A0[SL]+mu[:895][SL]+v[0]*sd[:895][SL], B0_[SL]+mu[895:][SL]+v[1]*sd[895:][SL]]); below = p < c['pmin']; p = np.minimum(p, c['pmax'])
    to = g.random((2, n)) < 1/(1+np.exp(-(c['miss'][0]+c['miss'][1]*(p+100)/10))); U = g.random((2, n)); lost = (U[0] < c['link']) | (U[1] < c['diag']) | below.any(0) | to.any(0); p[:, lost] = np.nan
    w = pd.DataFrame(10**(p.T/10)).groupby(SL).mean().reindex(range(895)).values; return (w[:, 0]-w[:, 1])/(w[:, 0]+w[:, 1]), SL, ratio(p[0], p[1])   # 자세 대표값은 포트별 mW 평균 (실측 PRIMARY 와 같음)

if __name__ == '__main__':
    M, V, k, i = calibrate(PO.s_PRIMARY.values, PK.pose_row.values, PK.s.values); print('실측 재현: 모델 최대차', max(abs(M.T-M_C6.T).max(1)), 'V_s 차', abs(V-VS6).max(), 'kappa', k, i)
    z = PK.assign(p=PO.s_PRIMARY.values[PK.pose_row]).groupby('pose_row').agg(m=('s', 'mean'), p=('p', 'first')); print('패킷 s 평균 대 자세 s RMS', np.sqrt(((z.m-z.p)**2).mean()), '패킷', len(PK), '슬롯', len(SL))
    eta = lambda M: np.hypot(M.A, M.B); print('eta C6', eta(M_C6).round(2)); M, V, k, i = calibrate(*synth(None, 'raw')); print('RTraw eta', eta(M).round(2), 'V_s', V.round(4), 'kappa', k, i)
    for h, t, p, r in (('Loop', ('B', 'Zigzag'), 3, 5), ('B', ('Loop', 'Zigzag'), 3, 2), ('Zigzag', ('Loop', 'B'), 4, 2)):
        c = gen.fit(t, p, r)
        for kind in ('det', 'gen'):
            o = synth(c, kind, 0); M, V, k, i = calibrate(*o); print(h, kind, 'eta', eta(M).round(2), 'V_s', V.round(4), 'kappa', round(k, 2), {a: round(float(b), 3) for a, b in i.items()}, 'miss', np.isnan(o[2]).mean().round(3))
