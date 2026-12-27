"""개발 48경로 x 20벌, R0 와 R1. 경로·운동은 정책 키트 make_routes.py, RT 전력은 dev48/out/port_power_dev48.csv.gz, 관측은 gen.py(R1)와 step3 post.r0(R0) 식 그대로.
스테이션 모델의 평균과 분산만 바꾼다. 결과: out/dev48_per_input.csv.gz, dev48_mismatch.csv, dev48_check.txt. 검정용 경로는 만들지 않는다."""
import sys; from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent)); from run3 import *
KIT, EV = Path(os.environ.get('PALO_KIT', '/home/user/kit/x/PALO-policy-kit')), Path(os.environ.get('PALO_EV', '/home/user/ev/research/palo_validation_evidence_20261227/palo_policy_validation_20261224')); sys.path.insert(0, str(KIT)); import make_routes as mr
PW = {k: v for k, v in pd.read_csv(EV/'dev48/out/port_power_dev48.csv.gz', float_precision='round_trip').groupby('run')}; H6 = gen.M4.hr
def inputs48(b, f, r):
    tr, ds, wz = mr.build('dev', b, f); t = tr[:, 0]; k = np.arange(6, len(t), 6); return mr.motion(ds, wz, t, (mr.BASE['dev']+b)*100+r), tr, t[[0, -1]], np.arange(1, len(k)+1), t[k]
def table(tag, tr, txn, t):
    """gen.slots 와 같은 열. 관측은 비어 있다."""
    q = pd.DataFrame(dict(txn=txn, t=t, s=np.nan, rng=np.nan, row=True)); q['x'], q['y'], q['yaw'] = (np.interp(t, tr[:, 0], tr[:, j]) for j in (1, 2, 3)); q['rho'] = np.hypot(q.x-gen.ekf.AXd, q.y-gen.ekf.AYd); q['L'] = np.hypot(q.rho, gen.HZ); q['z'] = np.digitize(q.rho, gen.EDGE[1:3])
    p = PW[tag]; assert np.array_equal(p.txn, txn) and abs(p.t_mono_s-t).max() < 1e-9 and abs(p.x_map_m-mr.DX-q.x.values).max() < 1e-9 and abs(p.y_map_m-mr.DY-q.y.values).max() < 1e-9; return q, (p.rt_pA_db.values, p.rt_pB_db.values, p.first_tap_undetected.values.astype(bool), np.zeros(len(p), bool))
_c = {}
def job48(j):
    b, f, r = j; tag = f'dev{b:02d}_{f}'; sd = 100000+1000*b+100*mr.FAMS.index(f)+r; U, tr, win, txn, t = inputs48(b, f, r); D = Drive(U, tr, win); q, pw = table(tag, tr, txn, t)
    if not _c: _s, _p = gen.slots, gen.power; _c['c'] = gen.fit(('Loop', 'B'), 4, 2); _c['raw'] = calibrate(*synth(None, 'raw'), ks=KS6)
    c = _c['c']; keep = gen.slots, gen.power; gen.slots = lambda *a: q; gen.power = lambda *a: pw
    try: o = gen.generate(tag, 0, sd, c)
    finally: gen.slots, gen.power = keep
    C, _ = configs(c, r, biasdraw(q, c, tag, sd)); key = dict(block=b, family=f, rep=r); L = runs(D, t, o.s.values, o.range_m.values, C, dict(**key, world='R1')); x, yaw = q.x.values, q.yaw.values
    s0 = np.where(pw[2], np.nan, ratio(pw[0], pw[1])); rg = np.where(txn % 2 == 0, H6(x, q.y.values)[0]+np.random.default_rng([sd, 20261224]).standard_normal(len(q))*.06, np.nan); Mr, Vr = _c['raw'][:2]
    C0 = {'C6|C6': (M_C6, VS6, KS6), 'C6|refit': (M_C6, Vr, KS6), 'RTraw|C6': (Mr, VS6, KS6), 'RTraw|refit': (Mr, Vr, KS6)}; L += runs(D, t, s0, rg, C0, dict(**key, world='R0'))
    return L, [dict(**key, world=w, model=n, rms=rms(s-m[0].hs(x, yaw)), mean=float(np.nanmean(s-m[0].hs(x, yaw)))) for w, s, cc in (('R1', o.s.values, C), ('R0', s0, C0)) for n, m in cc.items() if n.endswith('|C6')]
if __name__ == '__main__':
    J = [(b, f, r) for b in range(6) for f in mr.FAMS for r in range(20)][::int(sys.argv[1]) if len(sys.argv) > 1 else 1]
    with ProcessPoolExecutor(4) as ex: R = list(ex.map(job48, J, chunksize=4))
    A = pd.DataFrame([v for r in R for v in r[0]]); A.to_csv(OUT/'dev48_per_input.csv.gz', index=False, float_format='%.10g', compression=dict(method='gzip', mtime=0)); pd.DataFrame([v for r in R for v in r[1]]).to_csv(OUT/'dev48_mismatch.csv', index=False, float_format='%.6g'); L = []
    for w in ('R0', 'R1'):                                                                                                      # 이전 결과(시드별)와 대조
        e = pd.read_csv(EV/f'dev48/out/{w}_by_seed.csv.gz').groupby(['block', 'family', 'rep', 'policy'])[['grid_heading_rmse_deg', 'rf_heading_rmse_deg', 's_accept']].median().reset_index(); x = A[(A.world == w) & A.model.isin(['-', 'C6|C6'])].merge(e, on=['block', 'family', 'rep', 'policy']); L.append(f"{w} 대조 {len(x)}행: 1초 RMSE 최대차 {abs(x.L-x.grid_heading_rmse_deg).max():.2e}, RF RMSE {abs(x.L_rf-x.rf_heading_rmse_deg).max():.2e}, 수용 수 {abs(x.accept-x.s_accept).max():g}")
    (OUT/'dev48_check.txt').write_text('\n'.join(L)); print('\n'.join(L))
