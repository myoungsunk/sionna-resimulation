"""out/by_seed.csv 와 관측 파일 -> 보고용 표. 집계는 step1/2와 같다: 벌마다 초기값 짝 차이의 중앙값 -> 벌 평균, 최소, 최대, 양수 개수."""
import sys; sys.dont_write_bytecode = True
import json
from post import *
O = B/'out'; K = ['route', 'condition']; CON = (('fixed', 'both'), ('fixed', 'turn'), ('turn', 'both')); SIG = np.sqrt(policy.base.COV['kappa_s']*np.interp(1.24, policy.base.GRID, policy.base.COV['V_s']))
D = pd.read_csv(O/'by_seed.csv'); C = ['attempts', 'nis_reject', 'policy_excluded', 'accepted', 'D1T1', 'D0T1', 'D1T0', 'D0T0']
assert len(D) == 2*2*20*5*20 and not D.duplicated(K+['set', 'policy', 'seed']).any() and (D.scored == 108).all() and np.isfinite(D[['head_rmse', 'pos_p95', 'fail_pct', 'longest_s']]).all().all()
assert (D.attempts == D.nis_reject+D.policy_excluded+D.accepted).all() and (D.attempts == D[C[4:]].sum(axis=1)).all() and (D.groupby(K+['set']).attempts.nunique() == 1).all()
def agg(x): return dict(mean=x.mean(), min=x.min(), max=x.max())
M = D.groupby(K+['policy', 'set'])[['head_rmse', 'pos_p95', 'fail_pct', 'longest_s']].median(); T = M.groupby(level=[0, 1, 2]).agg(['mean', 'min', 'max']); T.columns = ['_'.join(c) for c in T]; T = T.reindex(policy.POLICIES, level=2); T.reset_index().to_csv(O/'median_by_policy.csv', index=False)
W = D.set_index(K+['set', 'seed', 'policy'])[['head_rmse', 'pos_p95', 'fail_pct', 'longest_s']].unstack(); L = []
for a, b in CON:
    g = lambda s: s.groupby(level=[0, 1, 2]).median(); d = pd.DataFrame(dict(d_head=g(W['head_rmse'][a]-W['head_rmse'][b]), p95_ratio=g(W['pos_p95'][b]/W['pos_p95'][a]), fail_change=g(W['fail_pct'][b]-W['fail_pct'][a]), longest_change=g(W['longest_s'][b]-W['longest_s'][a]))).reset_index(); d['contrast'] = f'{a}-{b}'; L.append(d)
P = pd.concat(L); P.to_csv(O/'paired_all_by_set.csv', index=False)
Q = pd.DataFrame([dict(route=r, condition=c, contrast=k, n_sets=len(d), n_positive=int((d.d_head > 0).sum()), **{f'{n}_{a}': v for n in ('d_head', 'p95_ratio', 'fail_change', 'longest_change') for a, v in agg(d[n]).items()}) for (r, c, k), d in P.groupby(K+['contrast'], sort=False)]); Q.to_csv(O/'paired_summary.csv', index=False)
N = D.groupby(K+['policy'])[C+['n_range']].mean().reindex(policy.POLICIES, level=2); N.reset_index().to_csv(O/'counts_mean.csv', index=False)
R, S = [], []
for r in sorted(D.route.unique()):
    for c in ('R0', 'R1'):
        E = []
        for i in range(NSET):
            o = pd.read_csv(O/f'{r}_{c}_{i:02d}.csv.gz', float_precision='round_trip'); v = o.missing_code.fillna(''); S.append(dict(route=r, condition=c, set=i, slots=len(o), valid_s=int(o.s.notna().sum()), valid_range=int(o.range_m.notna().sum()), **{f'miss_{k}': int(n) for k, n in v[v != ''].value_counts().items()}, **{f'range_{k}': int(n) for k, n in o.range_code.fillna('')[o.range_code.notna()].value_counts().items()}))
            o['h'] = gen.M4.hs(o.x.values, o.yaw.values)[0]; o['e'] = o.s-o.h; o['D'] = np.abs((np.rad2deg(o.yaw)+45) % 90-45) > 37.5; E.append(o.assign(set=i))
        E = pd.concat(E); sl = pd.read_csv(B/f'plans/{r}_slots.csv').set_index('txn'); E['T'] = E.txn.map(sl.T_truth_gyro).astype(bool)
        for name, q in [('all', E)]+[(f'D{int(d)}T{int(t)}', g) for (d, t), g in E.groupby(['D', 'T'])]:
            q = q[q.e.notna()]; p = q.groupby('set').e; R.append(dict(route=r, condition=c, cell=name, n_per_set=len(q)/NSET, bias=q.e.mean(), rms=np.sqrt((q.e**2).mean()), rms_set_min=p.apply(lambda e: np.sqrt((e**2).mean())).min(), rms_set_max=p.apply(lambda e: np.sqrt((e**2).mean())).max(), abs_p95=q.e.abs().quantile(.95), filter_sigma_at_1p24m=SIG))
R = pd.DataFrame(R); R.to_csv(O/'s_residual_vs_M4.csv', index=False); S = pd.DataFrame(S).fillna(0); S.to_csv(O/'missing_by_set.csv', index=False)
q = json.loads((O/'qa.json').read_text(encoding='utf-8')); q['checks'] = dict(accounting_identity_rows=len(D), accounting_identity='PASS (매 시드)', empty_gyro_windows=0, empty_gyro_note='post.py job()이 재생마다 n_empty == 0 을 assert', scored_grid_points=108)
(O/'qa.json').write_text(json.dumps(q, indent=1, ensure_ascii=False), encoding='utf-8'); pd.set_option('display.width', 250, 'display.max_columns', 40)
for t in (T, Q, N, R, S.drop(columns='set').groupby(K).agg(['mean', 'min', 'max']).T): print(t.round(4).to_string(), '\n')
