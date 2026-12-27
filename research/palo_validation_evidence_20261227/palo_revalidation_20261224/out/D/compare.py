"""재실행 out/ 과 저장된 out/ 을 대조해 parity_D.csv, gates_G1_G6_before.csv, manifest_D.csv 를 쓴다."""
import sys, json, hashlib, platform
from pathlib import Path
import numpy as np, pandas as pd, scipy
D = Path(__file__).resolve().parent; O = D/'original_out'; V = D/'run/PALO_validation'; N = V/'stage4/gen/out'; COMMIT = '64173c59'; C = []
def add(item, o, r, tol, why='', adopted='original'):
    if r is None: C.append((item, o, '', '', tol, why, '', 'NOT_RUN')); return
    num = all(isinstance(v, (int, float, np.number)) and not isinstance(v, bool) for v in (o, r)); d = r-o if num else ''
    ok = abs(d) <= tol if num else o == r; C.append((item, o, r, d, tol, '' if ok else why or 'UNEXPLAINED', 'rerun=original' if ok else 'pending', 'MATCH' if ok else 'MISMATCH'))
def table(name, keys, rtol=2e-5):
    """CSV 전체: 숫자는 상대 rtol(저장 자릿수의 반올림), 문자는 완전 일치."""
    if not (N/name).exists(): add(name+' 전체', '', None, rtol, '출력 없음'); return
    a, b = (pd.read_csv(p/name, keep_default_na=True) for p in (O, N)); assert list(a) == list(b) and len(a) == len(b), name
    worst, bad = 0., 0
    for c in a:
        x, y = a[c], b[c]
        if x.dtype.kind in 'fiu' and y.dtype.kind in 'fiu':
            x, y = x.values.astype(float), y.values.astype(float); nn = np.isnan(x) != np.isnan(y); e = np.nan_to_num(np.abs(x-y)/np.maximum(np.abs(x), 1e-6)); worst = max(worst, e.max(initial=0)); bad += int(nn.sum()+(e > rtol).sum())
        else: bad += int((x.fillna('') .astype(str) != y.fillna('').astype(str)).sum())
    C.append((f'{name} 전체 ({len(a)}행×{len(a.columns)}열)', f'{a.size}셀', f'다른 셀 {bad}', f'최대 상대차 {worst:.2e}', f'상대 {rtol:g}', '' if not bad else 'UNEXPLAINED', 'rerun=original' if not bad else 'pending', 'MATCH' if not bad else 'MISMATCH'))
g = {'syn': '전부 합성', 'real_range': '거리만 실측', 'real_s': '편파만 실측', 'real_all': '실측(누락 슬롯 포함)'}
a, b = (pd.read_csv(p/'holdout_G5.csv').set_index(['held', 'arm', 'mix']) for p in (O, N))
f, fo = (pd.read_csv(p/'f0.csv').set_index(['route', 'arm']) for p in (N, O))
for r, h1, v in (('Loop', 40.35, (5.36, 7.16, 7.35, 6.25)), ('Zigzag', None, (2.03, 6.61, 6.54, 2.08)), ('B', None, (3.79, 7.29, 7.68, 3.98))):
    add(f'가이드05 {r} H2 실측(누락 슬롯 제외)', v[0], round(float(f.median_rmse_deg[r, 'H2']), 2), 0.0051)
    for m, x in zip(('syn', 'real_range', 'real_s'), v[1:]): add(f'가이드05 {r} H2 {g[m]}', x, round(float(b.syn_med[r, 'H2', m]), 2), 0.0051)
add('가이드05 Loop H1 실측', 40.35, round(float(f.median_rmse_deg['Loop', 'H1']), 2), 0.0051); add('가이드05 Loop H1 전부 합성', 21.65, round(float(b.syn_med['Loop', 'H1', 'syn']), 2), 0.0051)
for k in fo.index: add(f'f0 {k[0]} {k[1]} 중앙값', float(fo.median_rmse_deg[k]), float(f.median_rmse_deg[k]), 1e-9)
for k in a.index: add(f'holdout_G5 {k[0]} {k[1]} {g[k[2]]} 중앙값', float(a.syn_med[k]), float(b.syn_med[k]), 1e-4); add(f'holdout_G5 {k[0]} {k[1]} {g[k[2]]} 판정', a.result[k], b.result[k], '일치')
for n in ('meas_txn', 'term_ladder', 'holdout_G1_G4', 'holdout_G6', 'real_stats', 'holdout_per_set', 'holdout_G5', 'holdout_G5_per_set', 'angle_summary', 'signed_predictions', 'g7_ambiguous', 'g7_fixed_vs_joint', 'g7_joint_check'): table(n+'.csv', None, 1.1e-4 if n in ('term_ladder', 'angle_summary', 'signed_predictions') else 1e-3 if n in ('g7_ambiguous', 'g7_joint_check') else 2e-5)
add('picked_levels.json', json.dumps(json.loads((O/'picked_levels.json').read_text()), sort_keys=True), json.dumps(json.loads((N/'picked_levels.json').read_text()), sort_keys=True), '일치')
lf = lambda p: p.read_bytes().replace(b'\r\n', b'\n')
for p in sorted(O.iterdir()):
    if p.name in ('sha256.txt', 'PRERUN_CHOICES_KO.md'): continue
    if (N/p.name).exists(): add(f'{p.name} 바이트(줄 끝 LF 통일)', hashlib.sha256(lf(p)).hexdigest(), hashlib.sha256(lf(N/p.name)).hexdigest(), '일치')
    else: add(p.name, 'stored', None, '', '사후 진단. 이번 과제 범위 밖')
add('G1-G6 변경 후 표', '', None, '', '생성기 변경이 이번 과제에 없음')
# 12쪽 replay 확장
Q = pd.read_csv(N/'replay_per_seed.csv'); KEY = ['route', 'method', 'obs_mode']; MET = ['heading_rmse_deg', 'heading_p95_deg', 'position_rmse_m', 'position_p95_m', 'workpoint_p95_m', 'failure_rate', 'longest_outage_s', 'heading_2sigma_exceed_rate']
assert Q[MET].notna().all().all() and not Q.duplicated(['route', 'set', 'seed', 'method', 'obs_mode']).any() and sorted(Q.seed.unique()) == list(range(10, 30))
ps = pd.read_csv(N/'holdout_G5_per_set.csv').set_index(['held', 'arm', 'mix', 'set']); z = Q[Q.obs_mode != 'real_recorded'].groupby(KEY+['set'])[['heading_rmse_deg', 'position_rmse_m']].median(); z = z.loc[ps.index]
add('replay_D seed 중앙값 vs holdout_G5_per_set L 최대차(°)', 0., float(np.abs(z.heading_rmse_deg.values-ps.L.values).max()), 1e-6); add('replay_D seed 중앙값 vs holdout_G5_per_set xy 최대차(m)', 0., float(np.abs(z.position_rmse_m.values-ps.xy.values).max()), 1e-6)
e = pd.read_csv(D/'lf_export/research/palo_validation_20261222/stage4/explore/out/arms_per_set.csv'); e = e[(e.resid == 'real') & e.model.isin(['H0', '-', 'M4'])].set_index(['route', 'arm'])
for (r_, a_), v in Q[Q.obs_mode == 'real_recorded'].groupby(['route', 'method']):
    for c, s, f_ in (('heading_rmse_deg', 'L', 'median'), ('position_p95_m', 'p95', 'median'), ('failure_rate', 'fail', 'mean'), ('longest_outage_s', 'outage', 'mean'), ('heading_2sigma_exceed_rate', 'out2', 'mean')): o_ = float(e.loc[(r_, a_), s]); add(f'replay {r_} {a_} 실측(기록 거래) {c} {f_} vs stage4/explore 저장값', o_, float(v[c].agg(f_)), max(1e-6, 1e-7*abs(o_)))
add('작업점 5° 자체 점검(m)', .1745, float((D/'logs/holdout_check.log').read_text(encoding='utf-8').split('PASS')[1]), 5e-5)
Q['note'] = Q.obs_mode.map({'real_recorded': '원본 기준과 같은 입력(기록된 거래만)'}).fillna(''); gap = []
for r_ in ('Loop', 'Zigzag', 'B'):
    gap += [dict(route=r_, block=r_, method='H1', obs_mode=m_, note=f'NOT_RUN: 기존 코드에 거리만·편파만 실측은 H2만 있음. H1은 편파를 쓰지 않아 {w}의 H1과 입력이 같다') for m_, w in (('real_range', 'real_all'), ('real_s', 'syn'))]
    gap += [dict(route=r_, block=r_, method='H0', obs_mode=m_, note='NOT_RUN: H0는 거리·편파를 쓰지 않아 real_all의 H0와 같다') for m_ in ('syn', 'real_range', 'real_s')]
pd.concat([Q, pd.DataFrame(gap)]).to_csv(D/'replay_D.csv', index=False, encoding='utf-8-sig')
U = Q.groupby(KEY+['set'])[MET].median().groupby(KEY).median(); U.to_csv(D/'replay_D_summary.csv', encoding='utf-8-sig')
pd.DataFrame(C, columns=['item', 'original', 'rerun', 'diff', 'tolerance', 'mismatch_reason', 'adopted', 'status']).to_csv(D/'parity_D.csv', index=False, encoding='utf-8-sig')
# G1-G6 재현표 (변경 전). 경계와 판정식은 evalg.LIM, holdout.py 와 같다
LIM = dict(G1_sd_ratio=(.8, 1.25), G1_ks=(0, .10), G2_tau_ratio=(.5, 2), G3_miss_diff=(-.02, .02), G3_run_ratio=(.5, 2), G4_mean_diff=(-.05, .05), G4_sd_ratio=(.8, 1.25), G4_tau_ratio=(.5, 2)); T = []
def base(p, n): q = pd.read_csv(p/n); return q[(q.sens == 0) & (q.cap == 'train')].set_index('held')
h, ho, g6, g6o = base(N, 'holdout_G1_G4.csv'), base(O, 'holdout_G1_G4.csv'), base(N, 'holdout_G6.csv'), base(O, 'holdout_G6.csv')
for r in ('Loop', 'Zigzag', 'B'):
    for k, (lo, hi) in LIM.items(): p = lambda v: 'PASS' if lo <= v <= hi else 'FAIL'; T.append((k[:2], r, k[3:], '', h[k][r], f'[{lo}, {hi}]', p(h[k][r]), ho[k][r], p(ho[k][r])))
    for arm in ('H1', 'H2'): q, qo = b.loc[(r, arm, 'syn')], a.loc[(r, arm, 'syn')]; T.append(('G5', r, arm+'_heading_rmse_median_deg', q.real, q.syn_med, f'|합성-실측| <= {q.tol:.3f}', q.result, qo.syn_med, qo.result))
    for k in ('s_out', 'sum_nonpos', 'zero_fill'): T.append(('G6', r, k, '', g6[k][r], '0', 'PASS' if g6[k][r] == 0 else 'FAIL', g6o[k][r], 'PASS' if g6o[k][r] == 0 else 'FAIL'))
T = pd.DataFrame(T, columns=['gate', 'route', 'metric', 'real_reference', 'rerun_value', 'threshold', 'rerun_result', 'stored_value', 'stored_result']); T['stage'] = 'before_change'
S = T.groupby(['gate', 'route'], sort=False).rerun_result.agg(lambda s: 'PASS' if (s == 'PASS').all() else 'FAIL').unstack(); T['gate_route_result'] = [S.loc[k, r] for k, r in zip(T.gate, T.route)]; T.to_csv(D/'gates_G1_G6_before.csv', index=False, encoding='utf-8-sig')
# manifest
ec = {l.split(',')[0]: l.strip().split(',') for l in (D/'logs/exitcodes.csv').read_text().splitlines()}; ver = f'python {platform.python_version()}; numpy {np.__version__}; scipy {scipy.__version__}; pandas {pd.__version__}'; M = []
def m(p, role, cm='', cmd='', step=''): p = Path(p); e = ec.get(step, [''] * 5); M.append((cm, str(p), hashlib.file_digest(open('\\\\?\\'+str(p), 'rb'), 'sha256').hexdigest(), role, ver, cmd or e[1], e[2], e[4] or pd.Timestamp(p.stat().st_mtime, unit='s', tz='Asia/Seoul').isoformat(timespec='seconds')))
for p in sorted((V/'stage4/gen/scripts').glob('*.py')): m(p, 'code (CRLF 사본)' if p.name != 'holdout.py' else 'code (64173c59 + holdout.diff)', COMMIT)
m(V/'stage4/explore/scripts/explore.py', 'code (service 재사용)', COMMIT)
for p in (V/'stage3/scripts/common.py', V/'stage3/scripts/f0.py', V/'stage2/post/scripts/rtpost.py', V/'stage1/scripts/s1.py'): m(p, 'code (CRLF 사본)', COMMIT)
for p in (V/'stage2/post/out/loop/obs.npz', V/'stage2/post/out/bz/obs.npz', V/'stage2/post/out/rot/q_epochs.csv.gz'): m(p, 'input RT observations', COMMIT)
A = V/'stage0/src/repo_A/research/awpl_heading_rmse_vs_axes_20261221'
for p in (A/'c6_snapshot/code/ekf.py', A/'c6_snapshot/calibration/stations_22.csv', A/'c6_snapshot/inputs/Loop.npz', A/'c6_snapshot/inputs/Zigzag.npz', A/'supplementary_inputs/B.npz', A/'results/receipt.json'): m(p, 'input C6 copy', '4d93b472')
m(V/'stage0/src/repo/research/awpl_rotation_info_20261221/results/meas_drive_epochs.csv.gz', 'input', 'a0274f1e')
for p in sorted((V/'stage3/cache/rootB').rglob('*.*')): m(p, 'input rootB cache (not in repo)')
R = Path(r'D:\SLAM_bot')
sys.path.insert(0, str(R/'research/awpl_rxlevel_recal_mw_20261213')); sys.dont_write_bytecode = True; import drive_recal as dr
for k, r in (('Loop', None), ('B', 'B'), ('C2', 'C2')):
    for p in ([R/'artifacts/F6_LEFT_SWEEP_SHADOW_20261127/pi_fafb13c7_06d_E_20261209/E12_lidar_rf_06i/s2_c707_20261210/r7_runs/runs_r30/r30_b_loop3_rf.tar'] if r is None else [dr.RAW[r][0]/n for n in dr.RAW[r][1]]): m(p, f'input raw capture {k}')
for p in (R/'research/pol_heading_causal_20261221/P4/server_trace/DYNAMIC_8RUNS_POSES.csv', R/'PALO_validation/stage2/loop_rt/trace/LOOP_POSES.csv', R/'PALO_validation/stage2/loop_rt/trace/SERVER_SHA256SUMS'): m(p, 'input pose list / trace hashes')
STEP = dict(f0='f0', meas_txn='meas', picked_levels='select_terms', term_ladder='select_terms', holdout_G5='holdout_filter_ext', holdout_G5_per_set='holdout_filter_ext', replay_per_seed='holdout_filter_ext', angle_summary='check', signed_predictions='g7', g7_ambiguous='g7', g7_fixed_vs_joint='g7', g7_joint_check='g7')
for p in sorted(N.iterdir()): m(p, 'output', '', '', STEP.get(p.stem, 'holdout_obs'))
for k in ec: m(D/f'logs/{k}.log', 'log', '', '', k)
for n in ('parity_D.csv', 'gates_G1_G6_before.csv', 'compare.py', 'step.sh', 'holdout.diff', 'replay_D.csv', 'replay_D_summary.csv'): m(D/n, 'deliverable')
pd.DataFrame(M, columns=['commit', 'path', 'sha256', 'role', 'versions', 'command', 'exit_code', 'timestamp']).to_csv(D/'manifest_D.csv', index=False, encoding='utf-8-sig')
pd.set_option('display.width', 250, 'display.max_rows', 200, 'display.max_columns', 20); P = pd.read_csv(D/'parity_D.csv'); print(P.status.value_counts()); print(P[P.status != 'MATCH'].to_string()); print(P[P.item.str.contains('전체|json')].to_string()); print(T.round(4).to_string()); print(S)
print(U.round(3).to_string())
