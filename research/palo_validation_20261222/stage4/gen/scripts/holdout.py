"""남긴 경로 판정 G1-G6. holdout.py obs (G1-G4, G6, 감도·포화 시나리오) / holdout.py filter (G5 와 성분 교체 진단)."""
from evalg import *
import json, shutil
from concurrent.futures import ProcessPoolExecutor
PICK = json.loads((G/'out/picked_levels.json').read_text()); SC = [dict(sens=a, cap=b) for a in (-3., 0., 3.) for b in ('none', 'train', 'low')]; D_ = G/'cache/sets'; RT = G/'cache/roots'
CF = lambda h: fit(dict(SPLIT)[h], PICK[h]['P'], PICK[h]['R'])
def obs(j):
    h, sc = j; c = CF(h); S = [generate(h, 0, i, c, sc) for i in range(NSET)]; d, T, R = judge(h, S); tag = dict(held=h, **sc)
    if sc == BASE: [o.to_csv(D_/f'{h}_{i:02d}.csv.gz', index=False, float_format='%.9g') for i, o in enumerate(S)]
    A = pd.concat(S); fin = np.isfinite(A.s); m = 10**(A[['pA_dbm', 'pB_dbm']]/10)
    g6 = dict(n_s=int(fin.sum()), s_out=int((A.s.abs() > 1).sum()), sum_nonpos=int((m.sum(1)[fin] <= 0).sum()), zero_fill=int((m == 0).sum().sum()), lost_with_power=int(((A.missing_code != '') & A[['pA_dbm', 'pB_dbm']].notna().any(axis=1)).sum()), sat=float((A.sat_A | A.sat_B).mean()), **{'code_'+k: int(v) for k, v in A.missing_code[A.missing_code != ''].value_counts().items()})
    return dict(**tag, **d), T.assign(set=range(NSET), **tag), dict(**tag, route=h, **R), dict(**tag, **g6)
def one(j):
    """원본 ekf.run. 입력 X 와 txn 만 합성으로 바꾼 루트 폴더를 만들어 읽힌다."""
    h, i, arm, mix = j; root = RT/f'{h}_{i:02d}_{mix}_{arm}'; (root/'inputs').mkdir(parents=True, exist_ok=True); (root/'calibration').mkdir(exist_ok=True); shutil.copy(A/'c6_snapshot/calibration/stations_22.csv', root/'calibration'); o = pd.read_csv(D_/f'{h}_{i:02d}.csv.gz'); q = slots(h); X = xrows(o)
    if mix == 'real_range': X[:, 2] = q.rng
    if mix == 'real_s': X[:, 1] = q.s
    if mix == 'real_all': X[:, 1], X[:, 2] = q.s, q.rng
    np.savez(root/f'inputs/{h}.npz', **{**inputs(h), 'X': X, 'txn': o.txn.values}); ekf.ROOT = root; ekf.CONFIG['filter']['routes']['B'] = {}; p, tr, c = ekf.run(h, arm); shutil.rmtree(root)
    return dict(held=h, set=i, arm=arm, mix=mix, L=p.head_rmse.median(), L_min=p.head_rmse.min(), L_max=p.head_rmse.max(), xy=p.xy_rmse.median(), epochs=len(tr['t']), rej_r=c['rejected']['r'], rej_s=c['rejected']['s'])
if __name__ == '__main__':
    if sys.argv[1] == 'obs':
        D_.mkdir(exist_ok=True)
        with ProcessPoolExecutor(12) as ex: R = list(ex.map(obs, [(h, s) for h, _ in SPLIT for s in SC]))
        for n, k in (('holdout_G1_G4', 0), ('holdout_G6', 3), ('real_stats', 2)): pd.DataFrame([r[k] for r in R]).to_csv(G/f'out/{n}.csv', index=False, float_format='%.6g')
        pd.concat([r[1] for r in R]).to_csv(G/'out/holdout_per_set.csv', index=False, float_format='%.6g')
        json.dump({h: {k: (v.tolist() if isinstance(v, np.ndarray) else v) for k, v in CF(h).items()} for h, _ in SPLIT}, open(G/'out/coefficients.json', 'w'), indent=1, default=float)
        for h, _ in SPLIT:
            d = next(r[0] for r in R if r[0]['held'] == h and all(r[0][k] == BASE[k] for k in BASE)); print(h, {k: (round(d[k], 3), 'PASS' if ok(k, d[k]) else 'FAIL') for k in LIM})
        print(pd.DataFrame([r[0] for r in R])[['held', 'sens', 'cap', 'G1_sd_ratio', 'G1_ks', 'G3_miss_diff', 'G3_run_ratio']].round(3).to_string()); print(pd.DataFrame([r[3] for r in R]).fillna(0).to_string()); print(pd.DataFrame([r[2] for r in R]).drop_duplicates('held').round(4).to_string())
    else:
        J = [(h, i, a, 'syn') for h, _ in SPLIT for i in range(NSET) for a in ('H1', 'H2')]+[(h, i, 'H2', m) for h, _ in SPLIT for i in range(NSET) for m in ('real_range', 'real_s')]+[(h, 0, a, 'real_all') for h, _ in SPLIT for a in ('H1', 'H2')]
        with ProcessPoolExecutor(13) as ex: T = pd.DataFrame(ex.map(one, sorted(J, key=lambda j: j[0] != 'Loop')))
        T.to_csv(G/'out/holdout_G5_per_set.csv', index=False, float_format='%.8g'); f0 = pd.read_csv(G/'out/f0.csv').set_index(['route', 'arm']).median_rmse_deg; L = []
        for (h, a, m), t in T.groupby(['held', 'arm', 'mix']): r = f0[h, a]; tol = max(.5, .15*r); L.append(dict(held=h, arm=a, mix=m, real=r, syn_med=t.L.median(), diff=t.L.median()-r, tol=tol, sets_ok=int((abs(t.L-r) <= tol).sum()), n=len(t), lo=t.L.min(), q1=t.L.quantile(.25), q3=t.L.quantile(.75), hi=t.L.max(), result='PASS' if abs(t.L.median()-r) <= tol else 'FAIL'))
        L = pd.DataFrame(L); L.to_csv(G/'out/holdout_G5.csv', index=False, float_format='%.6g'); print(L.round(2).to_string())
