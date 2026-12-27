"""replay_07.csv, paired_07.csv, parity_07.csv, manifest_07.csv, tables.md from run_*/ . One run value = median over 20 initial-value seeds;
pairs are (layout, noise set) within one route. Usage: python -B analyze.py"""
import sys, hashlib, platform, json
from pathlib import Path
import numpy as np, pandas as pd
O = Path(__file__).resolve().parents[1]; W = O.parents[1]; ST = O / 'lf_7a82dd8d/research/awpl_dlp_vs_anchors_20261221/results'
suites = [s for s in ('original', 'cross', 'degrade', 'tune', 'tuned', 'designs') if (O / f'run_{s}/replay_per_seed.csv').exists()]; NM = dict(keep_default_na=False, na_values=[''])
def mode(d):
    two = (d.s_mode == 's_all') | (d.schedule == 'budget2') | ((d.n_anchors == 2) & (d.schedule == 'rate'))
    return np.select([d.n_anchors == 0, two, (d.n_anchors > 2) & (d.schedule == 'rate')], ['no_rf', 'equal_2slots', 'extra_per_link_rate'], 'equal_1slot')
def load(f, s): d = pd.read_csv(O / f'run_{s}' / f, dtype=dict(noise_set=str), **NM); d.insert(0, 'suite', s); d['resource_mode'] = mode(d); return d
P = pd.concat([load('replay_per_seed.csv', s) for s in suites]); R = pd.concat([load('runs.csv', s) for s in suites])
P = P.rename(columns=dict(drive='route', config='method', xy_rmse='pos_rmse_m', xy_p95='pos_p95_m', work_p95='workpoint_2m_p95_m', head_rmse='head_rmse_deg', head_p95='head_p95_deg', outage_s='longest_outage_s', provenance='data_provenance'))
RK = ['suite', 'drive', 'env', 'config', 'layout', 'realisation', 'schedule', 's_mode', 'design', 'degradation', 'noise_set', 'kr', 'ks', 'rb0']
far = R.set_index(RK).frac_beyond_3p3m; assert far.index.is_unique
P['frac_beyond_3p3m'] = far.reindex(pd.MultiIndex.from_frame(P.rename(columns=dict(route='drive', method='config'))[RK])).values; P['extrapolated'] = (P.frac_beyond_3p3m > 0).astype(int); assert P.frac_beyond_3p3m.notna().all()
_k = pd.MultiIndex.from_frame(P.rename(columns=dict(route='drive', method='config'))[RK]); R['fail_mean'] = P.fail_rate.groupby(_k).mean().reindex(pd.MultiIndex.from_frame(R[RK])).to_numpy(); R['outage_med'] = P.longest_outage_s.groupby(_k).median().reindex(pd.MultiIndex.from_frame(R[RK])).to_numpy(); R['mirror_frac'] = R.mirror_seeds / 20; assert R.fail_mean.notna().all()
P['magnitudes'] = np.where(P.degradation.isin(['none', 'noextrap']) & (P.env != 'E2'), 'no_assumed_degradation', np.where(P.degradation.str.startswith('c4'), 'RT_line_of_sight', 'assumption'))
F = ['suite', 'design', 'coef_sha16', 'stations_sha16', 's_mode', 'resource_mode', 'schedule', 'route', 'env', 'layout', 'noise_set', 'degradation', 'magnitudes', 'kr', 'ks', 'rb0', 'seed', 'method', 'n_anchors', 'head_rmse_deg', 'head_p95_deg', 'pos_rmse_m', 'pos_p95_m', 'workpoint_2m_p95_m', 'fail_rate', 'longest_outage_s', 'over_2sigma', 'data_provenance', 'extrapolated', 'frac_beyond_3p3m']
P[F].to_csv(O / 'replay_07.csv', index=False, float_format='%.6g'); print('replay rows', len(P))
LOG = ['slots_reserved', 'range_received', 's_received', 'range_accepted', 's_accepted', 'link_interval_s', 'longest_reception_gap_s', 'switches', 'frac_beyond_3p3m', 'max_horizontal_m']
g = R[R.suite.isin(['cross', 'degrade'])].groupby(['drive', 'env', 'degradation', 'resource_mode', 'config', 's_mode'])[LOG].mean().reset_index()
for c in ('transmit_attempts', 'packet_airtime_s', 'queue_or_contention_wait_s'): g[c] = 'NOT_MODELLED'
g.to_csv(O / 'resource_07.csv', index=False, float_format='%.5g')
MET = dict(head_rmse='head_rmse_med', head_p95='head_p95_med', pos_rmse='xy_rmse_med', pos_p95='xy_p95_med', work_p95='work_p95_med', fail='fail_rate_med', fail_mean='fail_mean', outage='outage_med', over_2sigma='over_2sigma_med')
def paired(R, suite):
    out = []; Q = R[R.suite == suite]; H = Q[Q.config == 'DR+1R+DLP']
    Q = Q[(Q.n_anchors >= 2) & (Q.noise_set != 'original')]; Q = Q.assign(family=np.where(Q.layout.str.startswith('rnd'), 'rnd', Q.layout))
    for (d, e, g, des, k, f, m), q in Q.groupby(['drive', 'env', 'degradation', 'design', 'config', 'family', 'resource_mode']):
        for sm in (('s_rng',) if m == 'equal_1slot' else ('s_all',) if m == 'equal_2slots' else ('s_all', 's_rng')):
            h = H[(H.drive == d) & (H.env == e) & (H.design == des) & (H.s_mode == sm) & (H.degradation == (g if g in set(H.degradation) else 'none'))].set_index('noise_set')
            if h.empty: continue
            i = q.noise_set if len(h) > 1 else ['0'] * len(q); a = {n: h[c].loc[i].to_numpy() for n, c in MET.items()}; b = {n: q[c].to_numpy() for n, c in MET.items()}
            w = pd.DataFrame({n: a[n] <= b[n] for n in MET}).assign(both_rmse=(a['head_rmse'] <= b['head_rmse']) & (a['pos_rmse'] <= b['pos_rmse']), both_p95=(a['head_p95'] <= b['head_p95']) & (a['pos_p95'] <= b['pos_p95']),
                R_both_rmse=(a['head_rmse'] >= b['head_rmse']) & (a['pos_rmse'] >= b['pos_rmse']), R_both_p95=(a['head_p95'] >= b['head_p95']) & (a['pos_p95'] >= b['pos_p95']))
            r = dict(suite=suite, design=des, route=d, env=e, degradation=g, family=f, resource_mode=m, h2_s_mode=sm, method=k, n_pairs=len(q), extrapolated_frac=q.frac_beyond_3p3m.mean())
            for n in MET: x = a[n] - b[n]; r |= {f'H2_{n}': np.median(a[n]), f'R_{n}': np.median(b[n]), f'diff_{n}_med': np.median(x), f'diff_{n}_min': x.min(), f'diff_{n}_max': x.max()}
            for n in w: s = w[n].groupby(q.noise_set.to_numpy()).sum(); r |= {f'win_{n}': int(w[n].sum()), f'win_{n}_per_noise': f'{s.min()}-{s.max()}'}
            r['win_both_rmse_diag'] = r['win_both_p95_diag'] = r['R_both_rmse_diag'] = r['R_both_p95_diag'] = ''
            if f == 'rnd':
                z = (q.layout.str[3:] == q.noise_set).to_numpy(); r |= {f'{n}_diag': int(w[c][z].sum()) for n, c in (('win_both_rmse', 'both_rmse'), ('win_both_p95', 'both_p95'), ('R_both_rmse', 'R_both_rmse'), ('R_both_p95', 'R_both_p95'))}
            out.append(r)
    return out
A = pd.DataFrame([r for s in suites if s in ('cross', 'degrade', 'tuned', 'designs') for r in paired(R, s)]); A.to_csv(O / 'paired_07.csv', index=False, float_format='%.5g')
# parity
rows = []; add = lambda i, o, r, tol, why='', st=None: rows.append(dict(item=i, original=o, rerun=r, diff='' if r == '' else abs(float(r) - float(o)), tolerance=tol, mismatch_reason=why, adopted='yes' if (st or ('MATCH' if r != '' and abs(float(r) - float(o)) <= tol else 'MISMATCH')) == 'MATCH' else 'no', status=st or ('MATCH' if r != '' and abs(float(r) - float(o)) <= tol else 'MISMATCH')))
sc = pd.read_csv(O / 'selfcheck.csv')
for q in sc.itertuples(): add(f'max abs diff over {q.rows} rows, {q.item}', 0, q.diff, 1e-9)
LD = pd.read_csv(O.parent / 'D/replay_D.csv', encoding='utf-8-sig'); LD = LD[LD.obs_mode == 'real_recorded'].set_index(['route', 'method', 'seed']); o = P[(P.suite == 'original') & (P.data_provenance == 'measured') & (P.s_mode != 's_rng')]; o = o.assign(method=o.method.map({'DR': 'H0', 'DR+1R': 'H1', 'DR+1R+DLP': 'H2'})).set_index(['route', 'method', 'seed']); assert len(o) == 120
for a, b in dict(head_rmse_deg='heading_rmse_deg', head_p95_deg='heading_p95_deg', pos_rmse_m='position_rmse_m', pos_p95_m='position_p95_m', workpoint_2m_p95_m='workpoint_p95_m', fail_rate='failure_rate', longest_outage_s='longest_outage_s', over_2sigma='heading_2sigma_exceed_rate').items():
    x = LD[b].astype(float).loc[o.index]; d = np.abs(o[a] - x); rel = float((d / np.maximum(np.abs(x), 1e-12)).max()); add(f'lane D replay_D.csv real_recorded, H0-H2, 2 routes, 20 seeds: max relative diff {a}', 0, rel, 1e-5, 'stored with 6 significant digits' if rel else '')
G = R[(R.suite == 'original') & (R.env == 'E0')]; med = lambda d, c, **k: G[(G.drive == d) & (G.config == c) & np.logical_and.reduce([G[a] == b for a, b in k.items()])]
for d, v in dict(Loop=(5.36, 4.04, 3.58, 2.80), Zigzag=(2.03, 2.12, 3.93, 3.83)).items():
    add(f'{d} C6 H2 s_all E0 heading RMSE deg', v[0], med(d, 'DR+1R+DLP', s_mode='s_all').head_rmse_med.iloc[0], .005); add(f'{d} H2 s_rng E0 heading RMSE deg', v[1], med(d, 'DR+1R+DLP', s_mode='s_rng').head_rmse_med.iloc[0], .005)
    for K, u in ((2, v[2]), (4, v[3])): q = med(d, f'DR+{K}R', schedule='budget'); add(f'{d} {K}R E0 budget heading RMSE deg, median of rnd0-7', u, q[q.layout.str.startswith('rnd')].head_rmse_med.median(), .005)
for d, v in dict(Loop=8.23, Zigzag=4.80).items(): add(f'{d} H2 Mb heading RMSE deg (64173c59 stage5/est/out/repro.txt)', v, '', .005, 'not in 7a82dd8d; referenced only, rerun belongs to lane D', 'NOT_RUN')
def cell(d, k): return A[(A.suite == 'cross') & (A.route == d) & (A.env == 'E0') & (A.degradation == 'none') & (A.family == 'rnd') & (A.resource_mode == 'equal_1slot') & (A.method == k)].iloc[0]
if 'designs' in suites:
    k = ['drive', 'env', 'config', 'layout', 'realisation', 'schedule', 's_mode']; x = R[R.design == 'C6_S22_path'].set_index(k); y = R[(R.suite == 'cross') & (R.degradation == 'none')].set_index(k).loc[x.index]; num = ['head_rmse_med', 'xy_rmse_med', 'head_p95_med', 'xy_p95_med', 'fail_mean']
    add(f'design-path mechanism: C6 files given by path vs built-in, {len(x)} runs, max abs diff', 0, float(np.abs(x[num] - y[num]).to_numpy().max()), 1e-9)
if 'cross' in suites:
    a, b = cell('Loop', 'DR+2R'), cell('Zigzag', 'DR+4R')
    for i, o, r in (('Loop layouts of 8 where 2R <= H2 s_rng in heading and position, RMSE', 6, a.R_both_rmse_diag), ('same, P95', 2, a.R_both_p95_diag), ('Zigzag layouts of 8 where H2 s_rng <= 4R in heading and position, RMSE', 5, b.win_both_rmse_diag), ('same, P95', 4, b.win_both_p95_diag)): add(i, o, r, 0)
pd.DataFrame(rows).to_csv(O / 'parity_07.csv', index=False)
# manifest
sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest(); M = []; C = W / 'wt_07/research/awpl_dlp_vs_anchors_20261221'; ver = dict(python=platform.python_version() + ' ' + platform.system(), numpy=np.__version__, pandas=pd.__version__)
for p in [*sorted((C / 'c6_snapshot').rglob('*')), *sorted((O / 'inputs/designs').glob('*')), O.parent / '04core/calib.pkl', O.parent / 'D/replay_D.csv', O / 'run_compare.diff', O / 'tune_choice.json', *sorted((C / 'code').glob('*.py')), *sorted((O / 'inputs').glob('*')), *sorted((O / 'scripts').glob('*')), *sorted(ST.glob('*')), W / 'wt_DE/research/palo_validation_20261222/stage5/rt/placement_log.csv', W / 'wt_DE/research/palo_validation_20261222/stage5/rt/out/positions_C4.csv.gz', *[q for s in suites for q in sorted((O / f'run_{s}').glob('*'))]]:
    if p.is_file(): M.append(dict(kind='output' if 'run_' in str(p.relative_to(W)).split('07')[-1] and p.suffix != '.py' else 'input_or_code', commit='64173c59' if 'wt_DE' in str(p) else '7a82dd8df6574fa56567021a51cb35a731ef5f0e' + (' + run_compare.diff' if p.parent.name == 'code' and p.name in ('run_compare.py', 'kernel_multi.py') and 'wt_07' in str(p) else ''), path=p.as_posix(), sha256=sha(p), **ver, command='', exit_code='', host=''))
for l in (O / 'logs/commands.tsv').read_text().splitlines(): s, e, x, c = l.split('\t'); M.append(dict(kind='command', commit='7a82dd8df6574fa56567021a51cb35a731ef5f0e + run_compare.diff', path=f'{s} .. {e}', sha256='', **ver, command=c, exit_code=x, host='local PC MYOUNGSUNKIM (Windows 11, i5-13400); nothing run on Snowball'))
pd.DataFrame(M).to_csv(O / 'manifest_07.csv', index=False); print(pd.DataFrame(rows).tail(18).to_string()); print(len(A), 'paired rows')
