"""Snowball. replay.py check: Zigzag_00 against step 1 | replay.py all: 915 policy replays, 63 H1, 126 unmodified ekf.run (G5)."""
import json, platform, shutil
from policy import *
from concurrent.futures import ProcessPoolExecutor
import pandas as pd
ROOT = Path(__file__).resolve().parents[1]; WORK = ROOT/'work'; OUT = ROOT/'out'; E = WORK/'ekf/c6_snapshot'; sys.path.append(str(E/'code')); ROUTES = ('Loop', 'B', 'Zigzag'); COMBOS = ('real_all', 'real_s', 'real_range', 'syn')
def rows(route, i, combo):
    d = np.load(WORK/f'X_{route}.npz'); return np.c_[d['t'], d['s_real'] if combo in ('real_all', 'real_s') else d['s_syn'][i], d['r_real'] if combo in ('real_all', 'real_range') else d['r_syn'][i]], d['txn']
def h1(z, X):
    """Range-only arm: the same instrumented kernel with use_s=False (policy.replay needs at least one s)."""
    U, (t0, t1) = z['U'], z['win']; X = X[(X[:, 0] >= t0) & (X[:, 0] <= t1)]; ns = dict(__file__=str(KIT/'code/kernel_multi.py'), SKIP=None, TURN=None, LOG=[], HIST=[]); exec(CODE, ns)
    r = ns['run'](U, z['Tr'], t0, t1, X[:, 0], X[:, 1], X[:, 2:3], [(base.AX1, base.AY1)], MODEL, False); r.update(hist=np.array(ns['HIST']), ut=U[(U[:, 0] >= t0) & (U[:, 0] <= t1), 0]); return r
def stage4(route, i, arm, combo):
    """holdout.one(): unmodified ekf.run on a temporary root."""
    import ekf
    X, txn = rows(route, i, combo); root = WORK/f'roots/{route}_{i:02d}_{combo}_{arm}'; (root/'inputs').mkdir(parents=True); shutil.copytree(E/'calibration', root/'calibration'); np.savez(root/f'inputs/{route}.npz', **{**load(route), 'X': X, 'txn': txn}); ekf.ROOT = root; ekf.CONFIG['filter']['routes']['B'] = {}
    p, tr, c = ekf.run(route, arm); shutil.rmtree(root); return dict(held=route, set=i, arm=arm, mix=combo, L=p.head_rmse.median(), L_min=p.head_rmse.min(), L_max=p.head_rmse.max(), xy=p.xy_rmse.median(), epochs=len(tr['t']), rej_r=c['rejected']['r'], rej_s=c['rejected']['s'])
def job(j):
    kind, route, i, combo, pol = j
    if kind == 'ekf': return kind, [stage4(route, i, pol, combo)], None
    z = load(route); X, _ = rows(route, i, combo); r = h1(z, X) if kind == 'h1' else replay(z, pol, X); m, g = grid_score(r, z); key = dict(route=route, set=i, combo=combo, policy=pol)
    return kind, [dict(**key, seed=s, **{k: v[n] for k, v in m.items()}, rf_head_rmse=r['head_rmse'][n], rf_pos_rmse=r['xy_rmse'][n], rf_pos_p95=r['xy_p95'][n], rf_exceed_pct=100*((np.abs(r['eh'][:, n]) > 5) | (r['exy'][:, n] > .30)).mean(), **{k: int(v[n]) for k, v in r.get('counts', {}).items()}) for n, s in enumerate(base.SEEDS)], None if kind == 'h1' else dict(**key, **g, n_rows=r['n_rows'], n_s=r['n_s'], n_range=r['n_r'], accept_range=r['accept_r'], empty_gyro_windows=r['n_empty'], empty_at_valid_s=r['n_empty_s'], secs=r['secs'], cpu_s=r['cpu_s'])
if __name__ == '__main__':
    t0 = time.perf_counter(); check = sys.argv[1] == 'check'; W = 24
    if check: J = [('pol', 'Zigzag', 0, c, p) for c in COMBOS for p in POLICIES]
    else:
        J = [('pol', r, i, c, p) for r in ROUTES for c in COMBOS for i in ([-1] if c == 'real_all' else range(20)) for p in POLICIES]+[('h1', r, i, c, 'H1') for r in ROUTES for c, i in [('real_all', -1)]+[('syn', i) for i in range(20)]]+[('ekf', r, i, c, a) for r in ROUTES for a in ('H1', 'H2') for c, i in [('real_all', -1)]+[('syn', i) for i in range(20)]]
    shutil.rmtree(WORK/'roots', ignore_errors=True)
    with ProcessPoolExecutor(W) as ex: R = list(ex.map(job, J))
    get = lambda k: pd.DataFrame([x for a in R if a[0] == k for x in a[1]]); D = get('pol'); I = pd.DataFrame([a[2] for a in R if a[2]])
    info = dict(host=platform.node(), python=platform.python_version(), numpy=np.__version__, pandas=pd.__version__, workers=W, jobs=len(J), wall_s=time.perf_counter()-t0, replay_cpu_s=float(I.cpu_s.sum()), accounting_violations=int((D.attempts != D.nis_reject+D.policy_excluded+D.accepted).sum()), empty_gyro_windows=int(I.empty_gyro_windows.sum()), rows=len(D))
    if check:
        P = pd.read_csv(WORK/'step1_by_seed.csv').query("part=='B'"); M = D.merge(P, on=['route', 'combo', 'policy', 'seed'], suffixes=('', '_1')); assert len(M) == 400; info['max_abs_diff_vs_step1'] = {c: float(np.abs(M[c]-M[c+'_1']).max()) for c in P.columns if c+'_1' in M}
        json.dump(info, open(OUT/'server_check.json', 'w'), indent=1)
    else:
        D.to_csv(OUT/'by_seed.csv', index=False); I.to_csv(OUT/'runs.csv', index=False); get('h1').to_csv(OUT/'h1_by_seed.csv', index=False); get('ekf').to_csv(OUT/'G5_per_set.csv', index=False, float_format='%.8g'); json.dump(info, open(OUT/'server_run.json', 'w'), indent=1)
    print(json.dumps(info, indent=1))
