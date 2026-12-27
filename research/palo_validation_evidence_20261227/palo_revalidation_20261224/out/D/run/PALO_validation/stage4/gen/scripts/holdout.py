"""남긴 경로 판정 G1-G6. holdout.py obs (G1-G4, G6, 감도·포화 시나리오) / holdout.py filter (G5 와 성분 교체 진단)."""
from evalg import *
import json, shutil
import common as C; sys.path.append(str(V/'stage4/explore/scripts')); from explore import service
from concurrent.futures import ProcessPoolExecutor
PICK = json.loads((G/'out/picked_levels.json').read_text()); SC = [dict(sens=a, cap=b) for a in (-3., 0., 3.) for b in ('none', 'train', 'low')]; D_ = G/'cache/sets'; RT = G/'cache/roots'
CF = lambda h: fit(dict(SPLIT)[h], PICK[h]['P'], PICK[h]['R'])
def obs(j):
    h, sc = j; c = CF(h); S = [generate(h, 0, i, c, sc) for i in range(NSET)]; d, T, R = judge(h, S); tag = dict(held=h, **sc)
    if sc == BASE: [o.to_csv(D_/f'{h}_{i:02d}.csv.gz', index=False, float_format='%.9g') for i, o in enumerate(S)]
    A = pd.concat(S); fin = np.isfinite(A.s); m = 10**(A[['pA_dbm', 'pB_dbm']]/10)
    g6 = dict(n_s=int(fin.sum()), s_out=int((A.s.abs() > 1).sum()), sum_nonpos=int((m.sum(1)[fin] <= 0).sum()), zero_fill=int((m == 0).sum().sum()), lost_with_power=int(((A.missing_code != '') & A[['pA_dbm', 'pB_dbm']].notna().any(axis=1)).sum()), sat=float((A.sat_A | A.sat_B).mean()), **{'code_'+k: int(v) for k, v in A.missing_code[A.missing_code != ''].value_counts().items()})
    return dict(**tag, **d), T.assign(set=range(NSET), **tag), dict(**tag, route=h, **R), dict(**tag, **g6)
def seeds(h, i, arm, mix, X=None, txn=None, ref=None):
    """seed 별 12쪽 replay 지표. 상태는 stage3 run, 헤딩·위치·작업점·2시그마는 metrics, 1 s 격자 실패율·최장 중단은 stage4/explore 의 service 를 그대로 쓴다. ref: ekf.run 의 상태 해시. X 가 없으면 기록된 거래만(누락 슬롯 제외)."""
    base = inputs(h)
    try:
        if X is not None: C._inp[h] = {**base, 'X': X, 'txn': txn}
        o = run(h, arm)
    finally: C._inp[h] = base
    assert ref in (None, o['states']), (h, i, arm, mix); m, v = metrics(h, o), service(h, o)
    return pd.DataFrame(dict(route=h, block=h, set=i, seed=m.seed, method=arm, obs_mode=mix, missing_slots_included=X is not None, heading_rmse_deg=m.L, heading_p95_deg=np.percentile(np.abs(o['h']), 95, axis=0), position_rmse_m=np.sqrt(((o['p']/100)**2).mean(0)), position_p95_m=m.pos_p95, workpoint_p95_m=m.work_p95, failure_rate=v.fail, longest_outage_s=v.outage, heading_2sigma_exceed_rate=m.out2sig, n_grid=v.n_grid))
def extra(h):
    """G5 표에 넣지 않는 실측 기준: 기록된 거래만 H0-H2, 누락 슬롯을 넣은 H0."""
    q = slots(h); return pd.concat([seeds(h, 0, a, 'real_recorded') for a in ('H0', 'H1', 'H2')]+[seeds(h, 0, 'H0', 'real_all', np.c_[q.t, q.s, q.rng], q.txn.values)])
def check():
    """작업점 자체 점검: 위치 오차 0, 헤딩 오차 5도 -> 2*2*sin(2.5도) = 17.45 cm."""
    t = inputs('Loop')['X'][:, 0]; t = t[(t >= inputs('Loop')['win'][0]) & (t <= inputs('Loop')['win'][1])]; x, y, p = truth('Loop', t); n = len(ekf.SEEDS); e = np.full((len(t), n), 5.)
    m = metrics('Loop', dict(t=t, h=e, St=np.repeat(np.stack([x, y, p+np.deg2rad(5)], 1)[:, None], n, 1), P=np.full_like(e, .01), mirror=0, rec=dict(r=[], s=[])))
    assert m.pos_p95.max() == 0 and np.allclose(m.work_p95, 4*np.sin(np.deg2rad(2.5)), atol=1e-9) and abs(m.work_p95[0]-.1745) < 5e-5; print('작업점 점검 PASS', m.work_p95[0])
def one(j):
    """원본 ekf.run. 입력 X 와 txn 만 합성으로 바꾼 루트 폴더를 만들어 읽힌다."""
    h, i, arm, mix = j; root = RT/f'{h}_{i:02d}_{mix}_{arm}'; (root/'inputs').mkdir(parents=True, exist_ok=True); (root/'calibration').mkdir(exist_ok=True); shutil.copy(A/'c6_snapshot/calibration/stations_22.csv', root/'calibration'); o = pd.read_csv(D_/f'{h}_{i:02d}.csv.gz'); q = slots(h); X = xrows(o)
    if mix == 'real_range': X[:, 2] = q.rng
    if mix == 'real_s': X[:, 1] = q.s
    if mix == 'real_all': X[:, 1], X[:, 2] = q.s, q.rng
    np.savez(root/f'inputs/{h}.npz', **{**inputs(h), 'X': X, 'txn': o.txn.values}); ekf.ROOT = root; ekf.CONFIG['filter']['routes']['B'] = {}; p, tr, c = ekf.run(h, arm); shutil.rmtree(root)
    return seeds(h, i, arm, mix, X, o.txn.values, c['states_P']), dict(held=h, set=i, arm=arm, mix=mix, L=p.head_rmse.median(), L_min=p.head_rmse.min(), L_max=p.head_rmse.max(), xy=p.xy_rmse.median(), epochs=len(tr['t']), rej_r=c['rejected']['r'], rej_s=c['rejected']['s'])
if __name__ == '__main__':
    if sys.argv[1] == 'check': check()
    elif sys.argv[1] == 'obs':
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
        with ProcessPoolExecutor(13) as ex: E_ = ex.map(extra, ROUTES); R = list(ex.map(one, sorted(J, key=lambda j: j[0] != 'Loop'))); T = pd.DataFrame([r[1] for r in R]); pd.concat([*E_, *(r[0] for r in R)]).to_csv(G/'out/replay_per_seed.csv', index=False, float_format='%.10g')
        T.to_csv(G/'out/holdout_G5_per_set.csv', index=False, float_format='%.8g'); f0 = pd.read_csv(G/'out/f0.csv').set_index(['route', 'arm']).median_rmse_deg; L = []
        for (h, a, m), t in T.groupby(['held', 'arm', 'mix']): r = f0[h, a]; tol = max(.5, .15*r); L.append(dict(held=h, arm=a, mix=m, real=r, syn_med=t.L.median(), diff=t.L.median()-r, tol=tol, sets_ok=int((abs(t.L-r) <= tol).sum()), n=len(t), lo=t.L.min(), q1=t.L.quantile(.25), q3=t.L.quantile(.75), hi=t.L.max(), result='PASS' if abs(t.L.median()-r) <= tol else 'FAIL'))
        L = pd.DataFrame(L); L.to_csv(G/'out/holdout_G5.csv', index=False, float_format='%.6g'); print(L.round(2).to_string())
