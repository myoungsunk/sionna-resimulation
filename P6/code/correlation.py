"""P6 2단계: 편향·ACF·공간 상관·부호 지속·N_eff. 저장소 루트에서: python -B correlation.py <결과폴더> (residuals.csv가 있는 곳)
통계 단위는 run과 30초 시간 블록이다. GT(map-ICP)를 쓰므로 모두 원인 규명용이다."""
import sys
from pathlib import Path
import numpy as np, pandas as pd
from scipy.stats import chi2
DT = .3; out = Path(sys.argv[1])

def acf(slot, e, kmax=None, center=True):
    """누락 슬롯을 건너뛰지 않고 lag를 실제 시간 간격으로 센다."""
    x = np.full(slot.max()-slot.min()+1, np.nan); x[slot-slot.min()] = e-(e.mean() if center else 0); v = np.nanmean(x**2)
    K = min(kmax or len(x)//2, len(x)//2); r = [1.]; n = [np.isfinite(x).sum()]
    for k in range(1, K+1):
        p = x[k:]*x[:-k]; m = np.isfinite(p); n.append(m.sum()); r.append(p[m].mean()/v if m.any() else np.nan)
    return np.array(r), np.array(n)

def neff_acf(r, n):
    """Geyer 초기 양의 수열: 이웃한 두 lag의 합이 0 이하가 되기 전까지만 더한다."""
    s = 0.; k = 1; r = np.nan_to_num(r)
    while k+1 < len(r) and r[k]+r[k+1] > 0: s += (1-k/n)*r[k]+(1-(k+1)/n)*r[k+1]; k += 2
    return n/(1+2*s), k*DT

def ljung(r, n, m): return n*(n+2)*np.sum(r[1:m+1]**2/(n-np.arange(1, m+1)))

def signs(t, e, path):
    """같은 부호가 이어진 구간. 0.95초보다 긴 공백(3거래 이상 누락)에서는 끊는다."""
    c = np.flatnonzero((np.sign(e[1:]) != np.sign(e[:-1])) | (np.diff(t) > .95))+1; a = np.r_[0, c]; b = np.r_[c, len(e)]
    return np.array([(t[j-1]-t[i]+DT, path[j-1]-path[i]) for i, j in zip(a, b)])

def state(g):
    """±0.45초 이동량으로 구간을 나눈다. 속도는 0.5 mm/s 근처와 29 mm/s 근처로 갈라져 문턱 3 mm/s에 둔감하다."""
    t = g.t.to_numpy(); d = lambda c: (np.interp(t+.45, t, g[c])-np.interp(t-.45, t, g[c]))/.9
    v, w = d('path_m'), np.degrees(d('turn_rad')); return np.where(v >= .003, 'move', np.where(w >= .3, 'turn', 'still'))

def selftest():
    q = np.random.default_rng(0); n = 40000; z = q.normal(size=n); x = np.zeros(n)
    for i in range(1, n): x[i] = .8*x[i-1]+z[i]
    keep = q.random(n) > .1; r, _ = acf(np.flatnonzero(keep), x[keep], 60)
    assert abs(r[1]-.8) < .02 and abs(r[5]-.8**5) < .03; assert abs(neff_acf(r, n)[0]/(n*.2/1.8)-1) < .15
    s = signs(np.arange(6)*.3, np.array([1, 1, -1, -1, -1, 1.]), np.zeros(6)); assert np.allclose(s[:, 0], [.6, .9, .3])
selftest()

d = pd.read_csv(out/'residuals.csv', float_precision='round_trip'); runs = list(dict.fromkeys(d.run)); d['state'] = np.concatenate([state(g) for _, g in d.groupby('run', sort=False)])
d['seg'] = d.groupby('run', sort=False, group_keys=False).apply(lambda g: ((g.state != g.state.shift()) | (g.slot.diff() > 3)).cumsum(), include_groups=False)
S, A, B, V, P, W, G = [], [], [], [], [], [], []

def metrics(run, name, subset, g, e):
    t, sl = g.t.to_numpy(), g.slot.to_numpy(); n = len(e); r, m = acf(sl, e); sd = e.std(ddof=1); row = dict(run=run, residual=name, subset=subset, n=n, bias=e.mean(), sd=sd, rmse=np.sqrt(np.mean(e**2)), p95_abs=np.quantile(abs(e), .95), p99_abs=np.quantile(abs(e), .99))
    phi = r[2]/r[1]; na, cut = neff_acf(r, n); ar = n*(1-r[1])/(1+r[1]); b = pd.Series(e).groupby(((t-t[0])//30).astype(int)).agg(['mean', 'size']); b = b[b['size'] >= 30]
    x = np.full(sl.max()-sl.min()+1, np.nan); x[sl-sl.min()] = e-e.mean(); u = x[1:]-r[1]*x[:-1]; u = u[np.isfinite(u)]; ur = acf(np.arange(len(u)), u, 40)[0]; Q = ljung(ur, len(u), 20)
    ug, _ = acf(np.flatnonzero(np.isfinite(ug0 := x[1:]-r[1]*x[:-1])), ug0[np.isfinite(ug0)], 40); Qg = ljung(ug, len(u), 20)   # 누락 슬롯을 유지한 판
    pe = np.diff(sl) == 1; pearson = np.corrcoef(e[1:][pe], e[:-1][pe])[0, 1]
    sg = signs(t, e, g.path_m.to_numpy()); ex = r[1:] < np.exp(-1); tau = (np.argmax(ex)+1)*DT if ex.any() else np.nan
    row.update(lag1=r[1], lag1_pearson=pearson, innov_lag1_gapped=ug[1], ljung20_gapped=Qg, ljung20_gapped_p=chi2.sf(Qg, 19), lag2=r[2], rho_1s=np.interp(1, np.arange(len(r))*DT, r), rho_3s=r[10], rho_10s=np.interp(10, np.arange(len(r))*DT, r), rho_30s=np.interp(30, np.arange(len(r))*DT, r), ar1_3s=r[1]**10, ar1_10s=r[1]**(10/DT), tau_1e_s=tau, phi_from_lag2=phi, innov_lag1=ur[1], innov_ci95=1.96/np.sqrt(len(u)), ljung20=Q, ljung20_p=chi2.sf(Q, 19),
        neff_ar1=ar, neff_acf=na, acf_cut_s=cut, neff_block30=sd**2/(b['mean'].var(ddof=1)/len(b)) if len(b) > 2 else np.nan, n_block30=len(b), bias_se_acf=sd/np.sqrt(na),
        sign_med_s=np.median(sg[:, 0]), sign_p95_s=np.quantile(sg[:, 0], .95), sign_max_s=sg[:, 0].max(), sign_time_weighted_med_s=float(np.sort(sg[:, 0])[np.searchsorted(np.cumsum(np.sort(sg[:, 0])), sg[:, 0].sum()/2)]), sign_max_m=sg[:, 1].max(), time_frac_same_sign_ge5s=sg[sg[:, 0] >= 5, 0].sum()/sg[:, 0].sum())
    S.append(row); return r, m

def pairs(g, kmax):
    i, j = np.triu_indices(len(g), 1); sl = g.slot.to_numpy(); m = sl[j]-sl[i] <= kmax; return i[m], j[m]

for run, g in d.groupby('run', sort=False):
    cases = [('e63', g)]
    if g.e65.notna().any(): h = g[g.e65.notna()]; cases += [('e65', h), ('e63_same_as_e65', h.assign(e63_same_as_e65=h.e63))]
    for name, h in cases:
        e = h[name].to_numpy(); r, m = metrics(run, name, 'all', h, e)
        A += [dict(run=run, residual=name, lag=k, lag_s=k*DT, rho=r[k], ar1=r[1]**k, pairs=m[k]) for k in range(min(len(r), 201))]
        for i, q in h.assign(e=e).groupby(((h.t-h.t.iloc[0])//30).astype(int)): B.append(dict(run=run, residual=name, block=i, t0_s=i*30, n=len(q), bias=q.e.mean(), sd=q.e.std(), rmse=np.sqrt((q.e**2).mean()), move_frac=(q.state == 'move').mean()))
        for st in ('still', 'turn', 'move'):
            q = h[h.state == st]; e1 = q[name].to_numpy(); s = [x for _, x in q.groupby('seg') if len(x) >= 8]
            row = dict(run=run, residual=name, state=st, n=len(q), segments=len(s), bias=e1.mean(), sd=e1.std(ddof=1), rmse=np.sqrt(np.mean(e1**2)))
            if s:   # 구간 평균을 뺀 잔차의 lag-1. 유한 구간 평균 제거의 편향(-1/n)을 1차 보정해 함께 적는다
                c = [(x[name]-x[name].mean()).to_numpy() for x in s]; N = sum(map(len, c)); K = [x.slot.to_numpy() for x in s]; num = den = cnt = 0
                for x, k in zip(c, K): z = np.diff(k) == 1; num += (x[1:]*x[:-1])[z].sum(); cnt += z.sum()
                den = sum((x**2).sum() for x in c)/N; row.update(within_seg_sd=np.sqrt(den*N/(N-len(s))), within_seg_lag1=num/cnt/den, within_seg_lag1_corr=num/cnt/den+len(s)/N, between_seg_sd=np.std([x[name].mean() for x in s], ddof=1) if len(s) > 1 else np.nan)
            G.append(row)
            # 구조함수 0.5*E[(e_i-e_j)^2]: 평균 제거가 필요 없어 짧은 정지 구간과 이동 구간을 같은 잣대로 비교할 수 있다
            acc = {}
            for x in s:
                i, j = pairs(x, 33); k = x.slot.to_numpy(); E = x[name].to_numpy(); pm, tr = x.path_m.to_numpy(), np.degrees(x.turn_rad.to_numpy())
                for kk, dd, aa, gg in zip(k[j]-k[i], pm[j]-pm[i], tr[j]-tr[i], .5*(E[j]-E[i])**2): acc.setdefault(kk, []).append((dd, aa, gg))
            V += [dict(run=run, residual=name, state=st, lag_s=k*DT, dist_m=np.mean([a[0] for a in v]), turn_deg=np.mean([a[1] for a in v]), gamma=np.mean([a[2] for a in v]), pairs=len(v)) for k, v in sorted(acc.items()) if len(v) >= 15]
        # 공간 상관: 이동 구간끼리만, 두 시점 사이 누적 회전이 10도 이하인 쌍만 써서 헤딩 변화의 영향을 줄인다
        q = h[h.state == 'move']; E = q[name].to_numpy()-q[name].mean(); pm, tr = q.path_m.to_numpy(), np.degrees(q.turn_rad.to_numpy()); i, j = np.triu_indices(len(q), 1); dd, aa = pm[j]-pm[i], tr[j]-tr[i]; ok = (dd <= 2) & (aa <= 10); b = np.floor(dd[ok]/.05).astype(int); sg = q.seg.to_numpy()[i[ok]]
        # 칸마다 그 칸에 든 쌍 자체의 제곱평균으로 나누고(|rho|<=1), 이동 구간이 3개 이상 기여한 칸만 쓴다
        c = pd.DataFrame(dict(b=b, p=(E[i]*E[j])[ok], ii=(E[i]**2)[ok], jj=(E[j]**2)[ok], sg=sg)).groupby('b').agg(p=('p', 'mean'), ii=('ii', 'mean'), jj=('jj', 'mean'), size=('p', 'size'), lanes=('sg', 'nunique')); c = c[(c['size'] >= 50) & (c.lanes >= 3)]; x, y = (c.index.to_numpy()+.5)*.05, (c.p/np.sqrt(c.ii*c.jj)).to_numpy()
        P += [dict(run=run, residual=name, dist_m=a, rho=f, pairs=n, lanes=l) for a, f, n, l in zip(x, y, c['size'], c.lanes)]
        L = lambda th: float(x[np.argmax(y < th)]) if (y < th).any() else np.nan
        W.append(dict(run=run, residual=name, n_move=len(q), path_m=pm[-1]-pm[0], rho_first_5cm=y[0], L_1e_m=L(np.exp(-1)), L_1e_rel_first_m=L(y[0]*np.exp(-1)), L_half_m=L(.5), L_zero_m=L(0), max_dist_m=x[-1]))

# 재방문: 같은 자리·같은 방향을 30초 넘게 지나 다시 지날 때와 다른 run에서 지날 때의 잔차 비교. 쌍마다 시간 블록(10 s) 평균으로 묶어 프레임 중복을 줄인다
d['blk'] = ((d.t-d.groupby('run').t.transform('first'))//10).astype(int); R = []
from scipy.spatial import cKDTree
z = np.column_stack((d.x/.05, d.y/.05, np.cos(d.yaw)/np.radians(5), np.sin(d.yaw)/np.radians(5))); ij = cKDTree(z).query_pairs(1., output_type='ndarray'); a, b = d.iloc[ij[:, 0]].reset_index(drop=True), d.iloc[ij[:, 1]].reset_index(drop=True)
q = pd.DataFrame(dict(ra=a.run, rb=b.run, ba=a.blk, bb=b.blk, ea=a.e63, eb=b.e63, r_m=a.r, dt=(a.t-b.t).abs())); q['kind'] = np.where(q.ra != q.rb, 'cross_run', np.where(q.dt > 30, 'same_run_gt30s', 'near'))
q = q[q.kind != 'near']; bl = q.groupby(['kind', 'ra', 'rb', 'ba', 'bb'])[['ea', 'eb', 'r_m']].mean().reset_index(); bl.to_csv(out/'revisit_blocks.csv', index=False)
RS = [dict(kind=k, subset=s, block_pairs=len(x), run_pairs=x.groupby(['ra', 'rb']).ngroups, corr=np.corrcoef(x.ea, x.eb)[0, 1], same_sign=(np.sign(x.ea) == np.sign(x.eb)).mean(), rms_diff=np.sqrt(((x.ea-x.eb)**2).mean()), rms_level=np.sqrt(((x.ea**2+x.eb**2)/2).mean())) for k, y in bl.groupby('kind') for s, x in (('all', y), ('r<2m', y[y.r_m < 2]), ('r>=2m', y[y.r_m >= 2]))]
RZ = [dict(run=r0, zone=z0, n=len(x), frac=len(x)/len(g), bias=x.e63.mean(), rmse=np.sqrt((x.e63**2).mean()), sse_frac=(x.e63**2).sum()/(g.e63**2).sum()) for r0, g in d.groupby('run', sort=False) for z0, x in (('r<2m', g[g.r < 2]), ('r>=2m', g[g.r >= 2]))]
for (kind, ra, rb), x in bl.groupby(['kind', 'ra', 'rb']): R.append(dict(kind=kind, run_a=ra, run_b=rb, block_pairs=len(x), corr=np.corrcoef(x.ea, x.eb)[0, 1] if len(x) >= 5 else np.nan, same_sign=(np.sign(x.ea) == np.sign(x.eb)).mean(), rms_diff=np.sqrt(((x.ea-x.eb)**2).mean()), rms_level=np.sqrt(((x.ea**2+x.eb**2)/2).mean())))

# 보조: 정지 스윕 899 pose의 pose 안 거래간 상관. 위치·방향이 고정된 순수 시간 상관이다
# 정지 s_meas의 정의 그대로: txn_ok=1, POLL 제외, 포트별 dB 평균, 거래별 s
T = pd.read_csv('meas_ffd_ekf_results/phase1_inputs/bc2/station_sweep/DATA_FUSION_20261206/rf_probes_r5.csv', usecols=['new_name', 'rf_dir', 'txn', 'txn_ok', 'probe', 'route', 'fp_dbm']); T = T[(T.probe != 'POLL') & (T.txn_ok == 1)]
T = T.groupby(['new_name', 'rf_dir', 'txn', 'route']).fp_dbm.mean().unstack().dropna(); T = np.tanh((T.A-T.B)*np.log(10)/20).rename('s').reset_index()
K = pd.read_csv('research/pol_heading_causal_20261221/P0/runs/pose_levels/pose_levels_899.csv'); T = T.merge(K[['station', 'rf_dir', 'physical_block', 's_L6']], left_on=['new_name', 'rf_dir'], right_on=['station', 'rf_dir']); assert T.groupby(['new_name', 'rf_dir']).ngroups == 899
c = T.groupby(['new_name', 'rf_dir']).agg(s=('s', 'mean'), L=('s_L6', 'first')); assert (c.s-c.L).abs().max() < 1e-12
rows = []
for (st, rd), x in T.groupby(['new_name', 'rf_dir']):
    if len(x) < 15: continue
    e = x.s-x.s.mean(); k = x.txn.to_numpy(int); y = np.full(k.max()-k.min()+1, np.nan); y[k-k.min()] = e; v = np.nanmean(y**2)
    if v > 0: rows.append(dict(block=x.physical_block.iloc[0], station=st, rf_dir=rd, n=len(x), sd=x.s.std(), **{f'r{l}': np.nanmean(y[l:]*y[:-l])/v+1/len(x) for l in range(1, 11) if len(y) > l+5}))
T = pd.DataFrame(rows); T.to_csv(out/'static_pose_acf.csv', index=False); tb = T.groupby('block')[[f'r{l}' for l in range(1, 11)]].mean(); q = np.random.default_rng(0); bs = np.array([tb.iloc[q.integers(0, len(tb), len(tb))].mean() for _ in range(2000)])
pd.DataFrame(dict(lag=range(1, 11), lag_s=np.arange(1, 11)*DT, rho=tb.mean().to_numpy(), lo=np.quantile(bs, .025, 0), hi=np.quantile(bs, .975, 0), blocks=len(tb), poses=len(T))).to_csv(out/'static_acf_summary.csv', index=False)

sens = [dict(run=r, variant=c, bias=g[c].mean(), sd=g[c].std(), rmse=np.sqrt((g[c]**2).mean()), lag1=acf(g.slot.to_numpy(), g[c].to_numpy(), 2)[0][1]) for r, g in d.groupby('run', sort=False) for c in ('e63', 'e63_v4', 'e63_yaw_p1', 'e63_yaw_m1', 'e63_dt-300ms', 'e63_dt-150ms', 'e63_dt+150ms', 'e63_dt+300ms')]
for n, x in (('run_metrics', S), ('acf', A), ('blocks_30s', B), ('structure_function', V), ('spatial_corr', P), ('spatial_length', W), ('state_metrics', G), ('revisit', R), ('sensitivity', sens), ('revisit_summary', RS), ('range_zone', RZ)): pd.DataFrame(x).to_csv(out/f'{n}.csv', index=False)
d.drop(columns='blk').to_csv(out/'residuals_states.csv', index=False)
