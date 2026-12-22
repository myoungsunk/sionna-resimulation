"""P4(Q_s 해석): 정지 Train+Val 거래로 온라인 값에서 편파 잔차의 평균과 분산을 예측. 식은 기존 D8 fit_ridge(ridge 10, 로그 중심화 제곱잔차). GT는 정지 차체 헤딩 psi_deg - m."""
from common import *
F = ('s', 'range_direct_m', 'fp_max', 'rx_minus_fp', 'fp_A', 'fp_B')
def feats(s, r, fa, fb, ra, rb):
    m = np.fmax(fa, fb); q = np.column_stack((s, r, m, np.fmax(ra, rb)-m, fa, fb)).astype(float); assert np.isfinite(q).all(); return q
def fit(fw, m):
    G = pd.read_csv(D/'P5/results/poses.csv', float_precision='round_trip')[['station', 'rf_dir', 'split', 'x_m', 'y_m', 'psi_deg']]
    G['h'] = fw.bank.q_map(np.column_stack((G.x_m, G.y_m, np.radians(G.psi_deg-m))), V4_ANCHOR)
    R = pd.read_csv(I/'bc2/station_sweep/DATA_FUSION_20261206/rf_probes_r5.csv', usecols=['new_name', 'rf_dir', 'txn', 'txn_ok', 'probe', 'route', 'fp_dbm', 'rx_dbm', 'range_direct_m'], encoding='utf-8-sig').rename(columns={'new_name': 'station'})
    k = ['station', 'rf_dir', 'txn']; R = R[(R.probe != 'POLL') & (R.txn_ok == 1)]; w = R.assign(fp=10**(R.fp_dbm/10), rx=10**(R.rx_dbm/10)).groupby(k+['route'])[['fp', 'rx']].mean().unstack('route').dropna(); rg = R.groupby(k).range_direct_m.first()
    d = pd.DataFrame(dict(fa=10*np.log10(w[('fp', 'A')]), fb=10*np.log10(w[('fp', 'B')]), ra=10*np.log10(w[('rx', 'A')]), rb=10*np.log10(w[('rx', 'B')]), s=(w[('fp', 'A')]-w[('fp', 'B')])/(w[('fp', 'A')]+w[('fp', 'B')]))).join(rg).reset_index().merge(G, on=['station', 'rf_dir'], validate='m:1').dropna()
    X = feats(d.s, d.range_direct_m, d.fa, d.fb, d.ra, d.rb); e = (d.s-d.h).to_numpy(); tv = (d.split != 'test').to_numpy(); rid = d8_ridge(); ap = lambda p, X: p['center']+((X-np.array(p['mu']))/np.array(p['sd']))@np.array(p['coef'])
    mu = rid(X[tv], e[tv], 10.); va = rid(X[tv], np.log((e[tv]-ap(mu, X[tv]))**2+1e-4), 10.); pred = lambda X: (ap(mu, X), np.clip(np.exp(ap(va, X)), 1e-4, 4.))
    b, v = pred(X); info = dict(n_txn=int(tv.sum()), n_pose=int(d[tv].groupby(['station', 'rf_dir']).ngroups), feature=F, mean=mu, logvar=va)
    for q, z in (('trainval', tv), ('test', ~tv)): info[q] = dict(rmse_raw=float(np.sqrt(np.mean(e[z]**2))), rmse_corrected=float(np.sqrt(np.mean((e-b)[z]**2))), nis=float(np.mean((e-b)[z]**2/v[z])), var_median=float(np.median(v[z])))
    return pred, info
def drive(pred, X):
    ok = np.isfinite(X.s.to_numpy(float)); z = X[ok]; b, v = pred(feats(z.s, z.range_direct_m, z.fp_A_dbm, z.fp_B_dbm, z.rx_A_dbm, z.rx_B_dbm)); s = X.s.to_numpy(float).copy(); s[ok] -= b; return s, v
if __name__ == '__main__':
    import json; p, i = fit(forward(), 2.3); print(json.dumps(i, indent=1)); s, v = drive(p, load('S1_R18', 2.3)[1]); print(np.nanstd(s), np.quantile(v, [.05, .5, .95]))
