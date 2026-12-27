"""스테이션 sweep 자료와 C6 보정 절차(awpl_c6_range_error_20261217/code/calibrate.py 의 편파 부분)."""
from kern import *
import gen
from gen import hat, depth, series, marg, KN
C6 = Path(os.environ.get('C6_DIR', '/home/user/w/c6/research/awpl_c6_range_error_20261217')); RF = Path(os.environ.get('RF_SWEEP', '/home/user/w/rf')); rd = lambda f: pd.read_csv(f, float_precision='round_trip')
PO, PK, SW = rd(C6/'inputs/poses.csv'), rd(C6/'inputs/polarization.csv').sort_values(['pose_row', 'txn']).reset_index(drop=True), rd(C6/'calibration/sweeps_26.csv'); PK['row'] = PO.pose_row.searchsorted(PK.pose_row); assert (PO.pose_row.values[PK.row] == PK.pose_row).all()
NP = len(PO); PSI = np.deg2rad(PO.psi_deg.values); DX = PO.dx_m.values; PX = DX+ekf.AXd; PY = PO.y_m.values-.0156+ekf.AYd; ST = PO.station.values; NM = list(SW.station); DES = np.c_[np.ones(NP), np.cos(2*PSI), np.sin(2*PSI)]; IDX = [np.flatnonzero(ST == n) for n in NM]; SDX = np.array([np.median(DX[i]) for i in IDX]); GRP = np.cumsum(np.r_[0, np.diff(SDX)] >= .05); ZS = np.digitize(np.abs(SDX), COV['bin_edges_m'][1:-1]); PZ = np.empty(NP, int)
for i, z in zip(IDX, ZS): PZ[i] = z
# 패킷 슬롯: 자세마다 첫 거래부터 마지막 거래까지 0.3 s 간격
_g = PK.groupby('row').txn.agg(['min', 'max']); SL = np.concatenate([np.full(b-a+1, r) for r, a, b in _g.itertuples()]); FIRST = np.r_[0, np.flatnonzero(np.diff(SL))+1, len(SL)]

def fit(sp, base=None):
    """자세별 s(또는 s - base) 를 sweep 마다 조화식으로 맞추고 22개 지점으로 합친다. 반환: ekf.Model, LOSO 예측."""
    y = sp if base is None else sp-base; ok = np.isfinite(y); R = np.stack([np.linalg.lstsq(DES[i[ok[i]]], y[i[ok[i]]], rcond=None)[0] for i in IDX]); q = pd.DataFrame(np.c_[SDX, R], columns=['dx', 'c0', 'a', 'b']).groupby(GRP).mean(); pred = np.empty(NP)
    for k, i in enumerate(IDX): Q = np.delete(np.c_[SDX, R], k, 0); pred[i] = sum(np.interp(DX[i], Q[:, 0], Q[:, j+1])*DES[i, j] for j in range(3))
    return ekf.Model(q), pred+(0 if base is None else base)
def refit(sp, pred, row, sk):
    """V_s 와 kappa_s: sweep 하나를 뺀 예측 오차(구간별) + 자세 안 패킷 표준편차 중앙값의 제곱, 같은 자세 안 이웃 패킷 잔차 상관. C6 와 같은 정의."""
    f = np.isfinite(sk); row, sk = row[f], sk[f]; e = sk-pred[row]; m = row[1:] == row[:-1]; r1 = np.corrcoef(e[1:][m], e[:-1][m])[0, 1]; sg = pd.Series(sk).groupby(row).std().median(); e2 = (sp-pred)**2
    return np.array([np.nanmean(e2[PZ == z]) for z in range(3)])+sg**2, (1+r1)/(1-r1), dict(sigma=sg, lag1=r1)

def _rt():
    P = pd.read_csv(RF/'POSES.csv'); S = np.load(RF/'H_full.npy', mmap_mode='r'); k = P.reset_index().sort_values('eligible_for_comparison', ascending=False, kind='stable').drop_duplicates(['attempt', 'yaw_deg']); j = PO.merge(k[['index', 'attempt', 'yaw_deg']], left_on=['station', 'psi_deg'], right_on=['attempt', 'yaw_deg'], how='left', validate='one_to_one'); assert j['index'].notna().all()
    h = S[j['index'].astype(int).values][..., 0]; n = h.shape[1]; Pw = np.abs(np.fft.ifft(h*np.hanning(n)[:, None], n=4*n, axis=1))**2; A = np.sqrt(Pw.sum(-1)); i = np.argmax(A >= .3*A.max(1, keepdims=True), 1); p = Pw[np.arange(len(h)), i]; return 10*np.log10(p[:, 1]), 10*np.log10(p[:, 0])
RTA, RTB = _rt()                                   # RT sweep 의 첫 경로 전력 dB, 실측 포트 이름(A = LP-45)
ratio = lambda a, b: np.tanh(np.log(10)/20*(np.asarray(a)-np.asarray(b))); RTS = ratio(RTA, RTB); RTT = 10*np.log10(10**(RTA/10)+10**(RTB/10))
MB_ = {}
def mb_sweep(g, off=(0., 0.)):
    """sweep 자세에서 태그 g 의 직접파 s."""
    k = (g, *off)
    if k not in MB_: MB_[k] = SM(None, [(1, g, 0)]).h(PX, PY, PSI, off)
    return MB_[k]
def rt_at(g):
    """태그를 g(deg) 돌렸을 때(= 안테나 방향 psi+g) sweep 자세의 RT (A dB, B dB). 직접파와의 차(rms 0.03)와 두 포트 합만 sweep 안 이웃 방향 사이에서 선형으로 잇는다."""
    if g == 0: return RTA, RTB
    d, t = np.empty(NP), np.empty(NP); e = RTS-mb_sweep(0)
    for i in IDX:
        for v, u in ((e, d), (RTT, t)): u[i] = np.interp(PSI[i]+np.deg2rad(g), *(lambda p, o: (p, v[i][o]))(*(lambda o: (PSI[i][o] % (2*np.pi), o))(np.argsort(PSI[i] % (2*np.pi)))), period=2*np.pi)
    s = np.clip(mb_sweep(g)+d, -1+1e-5, 1-1e-5); return t+10*np.log10((1+s)/2), t+10*np.log10((1-s)/2)
if __name__ == '__main__':
    M, p = fit(PO.s_PRIMARY.values); print('M4 재현 최대차', max(np.abs(getattr(M, k)-getattr(M4, k)).max() for k in ('C0', 'A', 'B'))); V_, k_, i_ = refit(PO.s_PRIMARY.values, p, PK.row.values, PK.s.values); print('V_s, kappa 재현', V_-VS0, k_, KS0, i_)
    q = pd.read_csv(B/'inputs/station_pose_vs_rt.csv'); j = PO.merge(q, on=['station', 'psi_deg'], how='left').drop_duplicates('pose_row'); print('RT s 대 s_sim', len(j), np.nanmax(np.abs(j.s_sim.values-RTS)), 'rms', np.sqrt(np.nanmean((j.s_sim.values-RTS)**2)), 's_sim-Mb rms', np.sqrt(np.nanmean((j.s_sim.values-mb_sweep(0))**2)), 'NaN', j.s_sim.isna().sum()); MA = ma(); M, p = fit(RTS); print('Ma 재현 최대차', max(np.abs(getattr(M, k)-getattr(MA, k)).max() for k in ('C0', 'A', 'B')))
    print('자세 간격 최대(deg)', max(np.rad2deg(np.diff(np.sort(PSI[i] % (2*np.pi)))).max() for i in IDX), '|y| 최대', np.abs(PY-ekf.AYd).max()); mbs = {g: mb_sweep(g) for g in (0, 17.5, 22.5, 45, -22.5)}
    for g, h in mbs.items(): a, b = rt_at(g); print('sweep RT - Mb', g, 'rms', np.sqrt(np.mean((ratio(a, b)-h)**2)))
