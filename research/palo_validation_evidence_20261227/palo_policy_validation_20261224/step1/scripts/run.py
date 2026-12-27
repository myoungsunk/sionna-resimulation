"""Step 1. Part A: three real replays. Part B: Zigzag set 00, four input mixes. Writes step1/out only."""
import json, platform, shutil, csv
from policy import *
from concurrent.futures import ProcessPoolExecutor
import pandas as pd
ROOT = Path(__file__).resolve().parents[1]; OUT = ROOT/'out'; WORK = ROOT/'work'; V = Path('D:/SLAM_bot/PALO_validation'); GEN = V/'stage4/gen'
PILOT = ROOT.parent/'inputs/pilot_zip/PALO-fixed-mount-pilot'; ROUTES = ('Loop', 'B', 'Zigzag'); MIXES = ('real_all', 'syn', 'real_s', 'real_range'); SET = 'Zigzag_00'
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()

def stage4():
    sys.path.insert(0, str(GEN/'scripts')); import holdout; holdout.RT = WORK/'roots'; return holdout   # its temp roots go under step1/work
def mix_rows(h, mix):
    """holdout.one() mix rule: real_range = synthetic s + real range, real_s = real s + synthetic range."""
    o = pd.read_csv(h.D_/f'{SET}.csv.gz'); q = h.slots('Zigzag'); X = h.xrows(o); assert (o.txn.values == q.txn.values).all()
    if mix in ('real_range', 'real_all'): X[:, 2] = q.rng
    if mix in ('real_s', 'real_all'): X[:, 1] = q.s
    return X, o, q

def job(j):
    part, route, combo, pol = j; z = load(route); X = np.load(WORK/f'X_{combo}.npy') if part == 'B' else None
    r = replay(z, pol, X); m, g = grid_score(r, z); np.savez(WORK/f'trace_{part}_{route}_{combo}_{pol}.npz', **{k: r[k] for k in ('t', 'eh', 'exy', 'hist', 'ut')})
    info = dict(part=part, route=route, combo=combo, policy=pol, **g, n_rows=r['n_rows'], n_range=r['n_r'], accept_range=r['accept_r'], empty_gyro_windows=r['n_empty'], empty_at_valid_s=r['n_empty_s'], secs=r['secs'], cpu_s=r['cpu_s'])
    if pol == 'fixed':
        o = replay(z, pol, X, original=True); info['identical_to_unmodified'] = all(np.array_equal(o[k], r[k]) for k in ('t', 'eh', 'exy'))
    rows = [dict(part=part, route=route, combo=combo, policy=pol, seed=s, **{k: v[i] for k, v in m.items()}, **{k: int(v[i]) for k, v in r['counts'].items()},
                 rf_head_rmse=r['head_rmse'][i], rf_pos_rmse=r['xy_rmse'][i], rf_pos_p95=r['xy_p95'][i], rf_exceed_pct=100*((np.abs(r['eh'][:, i]) > 5) | (r['exy'][:, i] > .30)).mean()) for i, s in enumerate(base.SEEDS)]
    return rows, info

def causal(pol):
    """Reference shifted by a large amount from 1 s after start: the filter states must not change."""
    z = load('Zigzag'); z2 = dict(z, Tr=z['Tr'].copy()); z2['Tr'][z2['Tr'][:, 0] > z['win'][0]+1, 1:] += 7; return pol, bool(np.array_equal(replay(z, pol)['hist'], replay(z2, pol)['hist']))

def stage4_filter(mix):
    """Unmodified Stage 4A ekf.run through holdout.one on the same input."""
    h = stage4(); keep = {}; run = h.ekf.run
    def spy(route, arm):
        with np.load(h.ekf.ROOT/f'inputs/{route}.npz') as f: keep['X'] = f['X']
        p, tr, c = run(route, arm); keep.update(tr); return p, tr, c
    h.ekf.run = spy; (WORK/'roots').mkdir(exist_ok=True); d = h.one(('Zigzag', 0, 'H2', mix)); return mix, d, keep['X'], keep['t'], keep['h'], keep['p']/100

def paired(D):
    L = []
    for key, d in D.groupby(['part', 'route', 'combo'], sort=False):
        p = {k: v.set_index('seed') for k, v in d.groupby('policy')}
        for name, a, b in (('fixed-both', 'fixed', 'both'), ('fixed-turn', 'fixed', 'turn'), ('turn-both', 'turn', 'both'), ('fixed-diag', 'fixed', 'diag'), ('fixed-turn_other', 'fixed', 'turn_other')):
            x = p[a].head_rmse-p[b].head_rmse; f = lambda c: p[b][c]-p[a][c]
            L.append(dict(zip(('part', 'route', 'combo'), key), contrast=name, d_head_med=x.median(), d_head_min=x.min(), d_head_max=x.max(), n_positive=int((x > 0).sum()), p95_ratio_med=(p[b].pos_p95/p[a].pos_p95).median(), fail_change_med=f('fail_pct').median(), longest_change_med=f('longest_s').median()))   # ratio and changes: second policy relative to first
    return pd.DataFrame(L)

if __name__ == '__main__':
    t0 = time.perf_counter(); h = stage4(); qa = {}
    for m in MIXES: X, o, q = mix_rows(h, m); np.save(WORK/f'X_{m}.npy', X)
    jobs = [('A', r, 'real', p) for r in ROUTES for p in POLICIES]+[('B', 'Zigzag', m, p) for m in MIXES for p in POLICIES]
    with ProcessPoolExecutor(3) as ex:
        R = list(ex.map(job, jobs)); C = dict(ex.map(causal, POLICIES)); F = list(ex.map(stage4_filter, MIXES))
    D = pd.DataFrame([x for r in R for x in r[0]]); I = pd.DataFrame([r[1] for r in R]); D.to_csv(OUT/'by_seed.csv', index=False); I.to_csv(OUT/'runs.csv', index=False); paired(D).to_csv(OUT/'paired.csv', index=False)
    ref = pd.read_csv(GEN/'out/holdout_G5_per_set.csv').query("held=='Zigzag' and set==0 and arm=='H2'").set_index('mix'); qa['stage4_filter_vs_kernel_multi'] = {}
    for mix, d, X, t, hd, p in F:
        k = np.load(WORK/f'trace_B_Zigzag_{mix}_fixed.npz'); qa['stage4_filter_vs_kernel_multi'][mix] = dict(input_identical=bool(np.array_equal(X, np.load(WORK/f'X_{mix}.npy'), equal_nan=True)), t_identical=bool(np.array_equal(t, k['t'])), heading_array_identical=bool(np.array_equal(hd, k['eh'])), max_abs_heading_deg=float(np.abs(hd-k['eh']).max()), max_abs_pos_m=float(np.abs(p-k['exy']).max()), rf_median_kernel=float(D.query("part=='B' and combo==@mix and policy=='fixed'").rf_head_rmse.median()), rf_median_ekf=float(d['L']), published_per_set=float(ref.L[mix]))
    # pilot seed.csv
    P = pd.read_csv(PILOT/'seed.csv'); P = P[P.policy.isin(['fixed', 'diag']) | (P.policy.isin(['turn', 'both']) & (P.threshold_dps == 2))]; M = D[(D.part == 'A') & (D.policy != 'turn_other')].merge(P, left_on=['route', 'policy', 'seed'], right_on=['drive', 'policy', 'seed'])
    M['acc_all'] = M.groupby(['route', 'policy']).accepted.transform('sum')/M.groupby(['route', 'policy']).attempts.transform('sum')*100
    M = M.rename(columns={'rf_exceed_pct_x': 'rf_exceed_pct'}); qa['pilot_seed'] = dict(rows=len(M), max_abs_diff={a: float(np.abs(M[a]-M[b]).max()) for a, b in (('rf_head_rmse', 'heading_rmse_deg'), ('rf_pos_rmse', 'position_rmse_m'), ('rf_pos_p95', 'position_p95_m'), ('rf_exceed_pct', 'rf_exceed_pct_y'), ('acc_all', 'accepted_s_pct_all_seeds'))})
    # plan p.05 step 2: slots, time, pose, port sign
    X, o, q = mix_rows(h, 'syn'); z = load('Zigzag'); w = z['win']; k = (z['X'][:, 0] >= w[0]) & (z['X'][:, 0] <= w[1]); pa_b = 10**((o.pA_dbm-o.pB_dbm)/10); a, b, _, filled = h.power('Zigzag', 0); m = 10**((a-b)/10); s0 = (m-1)/(m+1); mt = pd.read_csv(GEN/'out/meas_txn.csv').query("route=='Zigzag'").set_index('txn').reindex(q.txn)
    model = MODEL.hs(q.x.values, q.yaw.values)[0]; cor = lambda x, y: float(pd.Series(np.asarray(x)).corr(pd.Series(np.asarray(y)))); real_r = q.rng.between(.5, 15, inclusive='neither')
    f0 = lambda x: int(np.isfinite(x).sum())
    qa['alignment_Zigzag_00'] = dict(slots=len(q), rows_in_window=int(k.sum()), restored_slots=int((~q.row).sum()), txn_equal=bool((o.txn == q.txn).all()), txn_contiguous=bool((np.diff(q.txn) == 1).all()), time_monotone=bool((np.diff(q.t) > 0).all()), max_dt_syn_vs_slot_s=float(np.abs(o.t-q.t).max()), existing_rows_time_exact=bool(np.array_equal(q.t[q.row].values, z['X'][k, 0])),
        max_dpos_m=float(np.hypot(o.x-q.x, o.y-q.y).max()), max_dyaw_rad=float(np.abs(base.wrap(o.yaw-q.yaw)).max()), rt_nearest_filled_slots=int(filled.sum()), valid_s=dict(real=f0(q.s), syn=f0(o.s), both=int((q.s.notna() & o.s.notna()).sum()), real_only=int((q.s.notna() & o.s.isna()).sum()), syn_only=int((q.s.isna() & o.s.notna()).sum())),
        valid_range=dict(real_finite=f0(q.rng), real_in_gate=int(real_r.sum()), syn=f0(o.range_m), real_on_odd_txn=int((real_r & (q.txn % 2 == 1)).sum()), syn_on_odd_txn=int((o.range_m.notna() & (o.txn % 2 == 1)).sum())),
        sign=dict(syn_s_vs_own_A_minus_B_max_abs=float(np.nanmax(np.abs(o.s-(pa_b-1)/(pa_b+1)))), real_s_vs_measured_A_minus_B_max_abs=float(np.nanmax(np.abs(q.s.values-mt.s_P.values))), corr_real_syn=cor(q.s, o.s), corr_real_RT=cor(q.s, s0), corr_syn_RT=cor(o.s, s0), corr_real_M4_at_reference=cor(q.s, model), corr_syn_M4_at_reference=cor(o.s, model), rms_real_minus_M4=float(np.sqrt(np.nanmean((q.s-model)**2))), rms_syn_minus_M4=float(np.sqrt(np.nanmean((o.s-model)**2))), rms_syn_flipped_minus_M4=float(np.sqrt(np.nanmean((-o.s-model)**2))), mean_real_minus_RT=float(np.nanmean(q.s-s0)), mean_syn_minus_RT=float(np.nanmean(o.s-s0))))
    A = V/'stage0/src/repo_A/research/awpl_heading_rmse_vs_axes_20261221'; E = h.ekf.Model(pd.read_csv(A/'c6_snapshot/calibration/stations_22.csv', float_precision='round_trip'))
    qa['constants'] = dict(kappa_r=base.COV['kappa_r'], kappa_s=base.COV['kappa_s'], gate=base.GATE, seeds=base.SEEDS, stations=len(MODEL.dx), stage4_config_equal=json.loads((KIT/'c6_snapshot/coefficients.json').read_text()) == json.loads((A/'c6_snapshot/coefficients.json').read_text()), stage4_stations_equal=all(np.array_equal(getattr(E, x), getattr(MODEL, x)) for x in ('dx', 'C0', 'A', 'B')))
    qa['accounting'] = dict(asserted_per_seed=True, rows=len(D), violations=int((D.attempts != D.nis_reject+D.policy_excluded+D.accepted).sum())); qa['causal_states_unchanged_when_reference_changes'] = C
    qa['fixed_identical_to_unmodified'] = {f"{r.route}/{r.combo}": bool(r.identical_to_unmodified) for r in I[I.policy == 'fixed'].itertuples()}
    qa['range_updates_same_for_all_policies'] = bool((I.groupby(['part', 'route', 'combo']).n_range.nunique() == 1).all()); qa['range_accept_min'] = float(I.accept_range.min())
    qa['empty_gyro_windows'] = {'/'.join(k): [int(v.empty_gyro_windows.max()), int(v.empty_at_valid_s.max())] for k, v in I.groupby(['part', 'route', 'combo'])}
    qa['timing'] = dict(workers=3, wall_total_s=time.perf_counter()-t0, **{r: dict(wall_mean_s=float(v.secs.mean()), wall_max_s=float(v.secs.max()), cpu_mean_s=float(v.cpu_s.mean())) for r, v in I.groupby('route')})
    qa['versions'] = dict(python=platform.python_version(), numpy=np.__version__, pandas=pd.__version__, exe=sys.executable)
    files = [KIT/l.split()[1] for l in (KIT/'INPUT_SHA256SUMS').read_text().splitlines()]+[PILOT/'seed.csv', PILOT/'run.py', PILOT/'prepare.py', GEN/f'cache/sets/{SET}.csv.gz', GEN/'out/meas_txn.csv', GEN/'out/holdout_G5_per_set.csv', GEN/'out/picked_levels.json', *(GEN/'scripts'/f for f in ('gen.py', 'evalg.py', 'holdout.py')), V/'stage3/scripts/common.py', V/'stage2/post/out/bz/obs.npz', V.parent/'research/pol_heading_causal_20261221/P4/server_trace/DYNAMIC_8RUNS_POSES.csv', A/'c6_snapshot/code/ekf.py', A/'c6_snapshot/coefficients.json', A/'c6_snapshot/calibration/stations_22.csv', A/'c6_snapshot/inputs/Zigzag.npz', ROOT.parent/'inputs/plan/PALO-policy-validation.pdf', ROOT.parent/'inputs/plan/PALO-policy-validation.txt', WORK/'PRERUN_CHOICES_KO.md', ROOT/'scripts/policy.py', ROOT/'scripts/run.py']
    qa['sha256'] = {Path(f).as_posix(): sha(f) for f in files}; json.dump(qa, open(OUT/'qa.json', 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
    print(json.dumps({k: v for k, v in qa.items() if k != 'sha256'}, indent=1))
