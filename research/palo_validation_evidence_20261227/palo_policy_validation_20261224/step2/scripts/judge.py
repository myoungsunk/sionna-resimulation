"""Local. Paired tables, G1-G6 on the cached sets, and the literal p.09 / p.05-3 readings."""
import sys, json, hashlib, platform; from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]; S1 = ROOT.parent/'step1'; sys.path[:0] = [str(ROOT/'work/gen/scripts'), str(S1/'scripts')]
from run import paired   # step 1 pairing code, unchanged; before holdout, whose path has another run.py
from holdout import *
OUT = ROOT/'out'; ROUTES3 = ('Loop', 'B', 'Zigzag'); C = ['real_all', 'real_s', 'real_range', 'syn']; POL = ['fixed', 'diag', 'turn', 'both', 'turn_other']; qa = {}
D = pd.read_csv(OUT/'by_seed.csv'); assert len(D) == 18300 and not D.duplicated(['route', 'set', 'combo', 'policy', 'seed']).any()
P = paired(D.rename(columns={'set': 'part'})).rename(columns={'part': 'set'}); P = P[['route', 'set', 'combo', *P.columns[3:]]]; P.to_csv(OUT/'paired_by_set.csv', index=False)
def agg(v): return dict(mean=v.mean(), min=v.min(), max=v.max(), sd=v.std())
L = []
for (r, c, k), d in P.groupby(['route', 'combo', 'contrast'], sort=False): L.append(dict(route=r, combo=c, contrast=k, n_sets=len(d), **{'d_head_'+a: b for a, b in agg(d.d_head_med).items()}, n_sets_positive=int((d.d_head_med > 0).sum()), **{f'{n}_{a}': b for n in ('p95_ratio', 'fail_change', 'longest_change') for a, b in agg(d[n+'_med']).items()}))
Q = pd.DataFrame(L); Q.to_csv(OUT/'paired_summary.csv', index=False)
M = D.groupby(['route', 'combo', 'policy', 'set'])[['head_rmse', 'rf_head_rmse', 'pos_p95', 'fail_pct', 'longest_s']].median(); T = M.groupby(level=[0, 1, 2]).agg(['mean', 'min', 'max']); T.columns = ['_'.join(c) for c in T]; T.reset_index().to_csv(OUT/'median_rmse.csv', index=False)
# G1-G4, G6 on the cached sets
g, g6, per = [], [], []
for r, _ in SPLIT:
    S = [pd.read_csv(D_/f'{r}_{i:02d}.csv.gz') for i in range(NSET)]; d, t, R = judge(r, S); g.append(dict(held=r, **d)); per.append(t.assign(held=r, set=range(NSET))); X = pd.concat(S); X['missing_code'] = X.missing_code.fillna(''); fin = np.isfinite(X.s); m = 10**(X[['pA_dbm', 'pB_dbm']]/10)
    g6.append(dict(held=r, n_s=int(fin.sum()), s_out=int((X.s.abs() > 1).sum()), sum_nonpos=int((m.sum(axis=1)[fin] <= 0).sum()), zero_fill=int((m == 0).sum().sum()), lost_with_power=int(((X.missing_code != '') & X[['pA_dbm', 'pB_dbm']].notna().any(axis=1)).sum()), s_exact_zero=int((X.s == 0).sum()), s_zero_both_saturated=int(((X.s == 0) & X.sat_A & X.sat_B).sum())))
g, g6 = pd.DataFrame(g).set_index('held'), pd.DataFrame(g6).set_index('held'); pd.concat(per).to_csv(OUT/'G1_G4_per_set.csv', index=False)
O = V/'stage4/gen/out'; old = pd.read_csv(O/'holdout_G1_G4.csv').query("sens==0 and cap=='train'").set_index('held'); o6 = pd.read_csv(O/'holdout_G6.csv').query("sens==0 and cap=='train'").set_index('held')
# G5 with the Stage 4A convention, and the 1 s grid column that is not judged
N = pd.read_csv(OUT/'G5_per_set.csv'); f0 = pd.read_csv(G/'out/f0.csv').set_index(['route', 'arm']).median_rmse_deg; oS = pd.read_csv(O/'holdout_G5_per_set.csv'); H = pd.read_csv(OUT/'h1_by_seed.csv'); g5 = []
gr = {'H1': H.groupby(['route', 'combo', 'set'])[['head_rmse', 'rf_head_rmse']].median(), 'H2': D[D.policy == 'fixed'].groupby(['route', 'combo', 'set'])[['head_rmse', 'rf_head_rmse']].median()}
for r, _ in SPLIT:
    for a in ('H1', 'H2'):
        t = N.query("held==@r and arm==@a and mix=='syn'"); o = oS.query("held==@r and arm==@a and mix=='syn'"); real = f0[r, a]; tol = max(.5, .15*real); diff = t.L.median()-real; k = gr[a].loc[r]; gs, gt = k.loc['syn'].head_rmse, k.loc['real_all'].head_rmse.iloc[0]
        g5.append(dict(held=r, arm=a, real=real, syn_med=t.L.median(), diff=diff, tol=tol, sets_ok=int((abs(t.L-real) <= tol).sum()), result='PASS' if abs(diff) <= tol else 'FAIL', existing_syn_med=o.L.median(), max_abs_diff_per_set=float(np.abs(t.set_index('set').L-o.set_index('set').L).max()), GRID_real_all_not_judged=gt, GRID_syn_med_not_judged=gs.median(), GRID_syn_min=gs.min(), GRID_syn_max=gs.max(), GRID_diff_not_judged=gs.median()-gt))
g5 = pd.DataFrame(g5); g5.to_csv(OUT/'G5.csv', index=False); rows = []
for r, _ in SPLIT:
    for k in LIM: rows.append(dict(route=r, gate=k[:2], metric=k, value=g[k][r], existing=old[k][r], diff=g[k][r]-old[k][r], result='PASS' if ok(k, g[k][r]) else 'FAIL', existing_result='PASS' if ok(k, old[k][r]) else 'FAIL'))
    for x in g5[g5.held == r].itertuples(): rows.append(dict(route=r, gate='G5', metric=x.arm+'_diff_deg', value=x.diff, existing=x.existing_syn_med-x.real, diff=x.syn_med-x.existing_syn_med, result=x.result, existing_result='PASS' if abs(x.existing_syn_med-x.real) <= x.tol else 'FAIL'))
    for k in ('s_out', 'sum_nonpos', 'zero_fill', 'n_s'): rows.append(dict(route=r, gate='G6', metric=k, value=g6[k][r], existing=o6[k][r], diff=g6[k][r]-o6[k][r], result='' if k == 'n_s' else ('PASS' if g6[k][r] == 0 else 'FAIL'), existing_result='' if k == 'n_s' else ('PASS' if o6[k][r] == 0 else 'FAIL')))
J = pd.DataFrame(rows); J.to_csv(OUT/'G1_G6.csv', index=False); W = J[J.result != ''].groupby(['gate', 'route'])[['result', 'existing_result']].agg(lambda x: 'FAIL' if (x == 'FAIL').any() else 'PASS'); W.to_csv(OUT/'G1_G6_verdict.csv')
# p.09 and p.05-3
g_ = Q.pivot(index=['route', 'contrast'], columns='combo', values='d_head_mean'); A9, A5 = [], []
for r in ROUTES3:
    for k in ('fixed-both', 'fixed-turn', 'turn-both'):
        v = g_.loc[(r, k)]; R = v.real_all; same = {c: bool(np.sign(v[c]) == np.sign(R)) for c in C[1:]}; s = tuple(same.values())
        cls = {(True,)*3: '항상', (True, False, False): '실측 s일 때만', (False, True, False): '실측 거리일 때만', (False,)*3: '양쪽을 바꿔야만'}.get(s, '그 밖: '+', '.join(c for c in same if same[c])); A5.append(dict(route=r, contrast=k, **{c: v[c] for c in C}, **{'same_sign_'+c: x for c, x in same.items()}, reading=cls, real_abs_le_0p2=bool(abs(R) <= .2)))
        if k != 'turn-both':
            for c in C[1:]: e = abs(R-v[c]); need = abs(R) > .2; A9.append(dict(route=r, contrast=k, combo=c, judged=c == 'syn', real_gain=R, combo_gain=v[c], abs_diff=e, within_0p3=bool(e <= .3), sign_required=bool(need), sign_equal=same[c], result='PASS' if e <= .3 and (same[c] or not need) else 'FAIL'))
A9, A5 = pd.DataFrame(A9), pd.DataFrame(A5); A9.to_csv(OUT/'p09_gain_transfer.csv', index=False); A5.to_csv(OUT/'p05_sign_recovery.csv', index=False)
# checks
s1 = pd.read_csv(S1/'out/by_seed.csv'); a = D[D.combo == 'real_all'].merge(s1[s1.part == 'A'], on=['route', 'policy', 'seed'], suffixes=('', '_1')); assert len(a) == 300
z = D[(D.route == 'Zigzag') & D.set.isin([-1, 0])].merge(s1[s1.part == 'B'], on=['route', 'combo', 'policy', 'seed'], suffixes=('', '_1')); assert len(z) == 400
md = lambda t, by=None: {c: float(np.abs(t[c]-t[c+'_1']).max()) for c in ('head_rmse', 'pos_p95', 'fail_pct', 'longest_s', 'accepted', 'policy_excluded', 'rf_head_rmse')}
qa['real_all_vs_step1_partA_max_abs'] = {r: md(t) for r, t in a.groupby('route')}; qa['Zigzag_00_vs_step1_partB_max_abs'] = md(z)
I = pd.read_csv(OUT/'runs.csv'); qa['accounting_violations'] = int((D.attempts != D.nis_reject+D.policy_excluded+D.accepted).sum()); qa['nis_rejects_total'] = {f'{r}/{c}': int(v) for (r, c), v in D.groupby(['route', 'combo']).nis_reject.sum().items()}; qa['empty_gyro_windows'] = int(I.empty_gyro_windows.sum()); qa['grid'] = {r: {k: sorted({int(x) for x in t[k]}) for k in ('grid', 'scored', 'out_of_ref', 'ref_gap', 'stale', 'n_rows')} for r, t in I.groupby('route')}
qa['range_updates_same_for_all_policies'] = bool((I.groupby(['route', 'set', 'combo']).n_range.nunique() == 1).all()); qa['range_accept_min'] = float(I.accept_range.min())
n = N.assign(set=N.set).set_index(['held', 'mix', 'set', 'arm']).L; qa['ekf_run_vs_kernel_multi_rf_median_max_abs'] = {k: float(max(abs(n[(r, c, s, k)]-v) for (r, c, s), v in gr[k].rf_head_rmse.items() if (r, c, s, k) in n.index)) for k in gr}
b = gr['H2'].rf_head_rmse; e = oS.query("arm=='H2' and mix!='real_all'"); qa['fixed_rf_median_vs_existing_H2_per_set_max_abs'] = {m: float(max(abs(b[(x.held, x.mix, x.set)]-x.L) for x in t.itertuples())) for m, t in e.groupby('mix')}
qa['g6_extra'] = g6.to_dict('index'); qa['server'] = {k: json.loads((OUT/f'server_{k}.json').read_text()) for k in ('check', 'run')}; qa['load'] = {k: (OUT/f'load_{k}.txt').read_text().splitlines() for k in ('check', 'all')}; qa['local_versions'] = dict(python=platform.python_version(), numpy=np.__version__, pandas=pd.__version__)
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest(); qa['B_time_rounding_check'] = (ROOT/'work/check_time_rounding.log').read_text().splitlines(); qa['policy_py_identical_to_step1'] = sha(ROOT/'scripts/policy.py') == sha(S1/'scripts/policy.py'); qa['cached_sets_identical_to_stage4A'] = all(sha(p) == sha(V/'stage4/gen/cache/sets'/p.name) for p in D_.glob('*.gz'))
qa['sha256'] = {p.relative_to(ROOT).as_posix(): sha(p) for p in sorted(ROOT.rglob('*')) if p.is_file() and p.name not in ('qa.json', 'REPORT_KO.md', 'judge.log') and '__pycache__' not in p.parts}; json.dump(qa, open(OUT/'qa.json', 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
pd.set_option('display.width', 250, 'display.max_columns', 40, 'display.max_rows', 200)
print(T[[c for c in T if c.startswith('head_rmse')]].round(3).to_string()); print(T[['fail_pct_mean', 'longest_s_mean', 'pos_p95_mean', 'rf_head_rmse_mean']].round(3).to_string()); print(Q.round(3).to_string()); print(J.round(4).to_string()); print(W.unstack().to_string()); print(g5.round(3).to_string()); print(A9.round(3).to_string()); print(A5.round(3).to_string()); print(json.dumps({k: v for k, v in qa.items() if k != 'sha256'}, indent=1, ensure_ascii=False))
