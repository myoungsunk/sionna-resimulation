"""Merge lane outputs into the four CSV deliverables and refresh the count table in decision.md. No computation beyond counting.
Run: python -B build.py            (section 07 is included when out/07/summary_07.md exists)"""
import re
from pathlib import Path
import pandas as pd

D = Path(__file__).resolve().parent
W = D.parent
O = W / 'out'
DEV = 'development'
HAS07 = (O / '07/summary_07.md').exists()


def rd(p, lane):
    d = pd.read_csv(W / p, dtype=str, keep_default_na=False, encoding='utf-8-sig')
    d.insert(0, 'lane', lane); d.insert(1, 'source_file', p); d.insert(2, 'source_row', range(2, len(d) + 2))
    return d


def save(d, name, first):
    d = d.fillna('')
    d = d[[c for c in first if c in d] + [c for c in d if c not in first]]
    d = d.apply(lambda s: s.str.replace('PC MYOUNGSUNKIM', 'PC', regex=False) if s.dtype == object else s)
    d.to_csv(D / name, index=False, encoding='utf-8', lineterminator='\n')
    txt = (D / name).read_text(encoding='utf-8')
    bad = re.search(r'(?<![\d.])(?:\d{1,3}\.){3}\d{1,3}(?![\d.])|\b(?:[0-9a-fA-F]{2}:){5}[0-9a-fA-F]{2}\b|MYOUNGSUNKIM', txt)
    assert not bad, (name, bad)
    print(name, len(d), 'rows', round((D / name).stat().st_size / 1e6, 1), 'MB', d.lane.value_counts(sort=False).to_dict())
    return d


# ---------- manifest ----------
PC = 'this PC'
ALIAS = 'C6 files: Loop = b_loop3_rf (R30), Zigzag = C2 (R13), B = R13 B; the 2026-12-15 CIR README calls R13 B "Loop"'
EPOCH = 'RMSE/P95/2sigma at filter output epochs; failure and outage on a 1 s grid'
# lane-level settings, each taken from the notes file named in source_file
LANES = [
    ('A', 'out/A/NOTES_A.md', '7a82dd8d (Mb rows: 64173c59)', 'C6 PRIMARY M4, 22 stations; Mb = Stage 5 2-D direct-path model', 'filter epochs, as in run_compare.py', 'box (win in c6_snapshot inputs, per out/B/NOTES_B.md)', 'Python 3.13.15, NumPy 2.5.3, pandas 3.0.5'),
    ('B', 'out/B/NOTES_B.md', 'a676f5d6; filter fd350ad', 'Round 9 M4/M5, subsets S26/P22/T2/T3/T4/LUT5', 'filter epochs, as in run9.py', 'P01 (first ok transaction or reference - 0.5 s)', 'Python 3.13.15, NumPy 2.2.4, pandas 2.2.3, SciPy 1.15.2'),
    ('C', 'out/C/NOTES_C.md', '76dbd698', 'cost scenarios (no filter)', 'not applicable', 'not applicable', 'Python 3.13.15, NumPy 2.2.4, pandas 2.2.3, matplotlib 3.11.1'),
    ('D', 'out/D/NOTES_D.md', '64173c59', 'C6 M4 filter with the Stage 4 observation generator', EPOCH, 'as in stage4/gen f0.py and holdout.py', 'Python 3.13.15, NumPy 2.3.5, SciPy 1.17.0, pandas 2.2.3'),
    ('E', 'out/E/NOTES_E.md', '64173c59 kit46', 'judgement tools, synthetic inputs only', 'not applicable', 'not applicable', 'Python 3.13.15, NumPy 2.2.4, SciPy 1.15.2 (part also WSL Python 3.10.12)'),
    ('04core', 'out/04core/summary_04core.md', 'a676f5d6; filter fd350ad; sweep a5b3b7e', 'M4 (main), M5 (sensitivity), retrained per design', EPOCH, 'P01', 'Python 3.13.15, NumPy 2.2.4, pandas 2.2.3, SciPy 1.15.2'),
    ('04alt', 'out/04alt/summary_04alt.md', 'a676f5d6; filter fd350ad; d9b130b5; 564419c2', 'FFD / bench level / online / few-point polarization models, common P22 range model', EPOCH, 'reference-based start, same rule for all arms', 'PC: Python 3.13.15, NumPy 2.2.4; Snowball: Python 3.11.15, NumPy 2.4.6'),
    ('07', 'out/07/summary_07.md', '7a82dd8d + run_compare.diff', 'C6 PRIMARY M4 for H2; EKF with 1-4 range links', EPOCH, 'box (as in lane A)', 'Python 3.13.15, NumPy 2.5.3, pandas 3.0.5'),
]
where = {k: PC for k in 'ABCDE'} | {'04core': PC, '07': PC, '04alt': 'Snowball (main batch), this PC (heldout batch and summaries)'}
m = [pd.DataFrame([dict(lane=l, source_file=s, role='lane settings', commit=c, model=mo, eval_grid=g, start_point=st, versions=v,
     session_alias=ALIAS if l not in 'CE' else '', data_split='development evidence only' if l not in 'CE' else 'no drive data',
     where_run=where[l], status='done' if l != '07' or HAS07 else 'pending') for l, s, c, mo, g, st, v in LANES])]
REN = {'file_path': 'path', 'kind': 'role', 'item': 'name', 'split': 'data_split', 'timestamp_utc': 'timestamp', 'host': 'where_run'}
for l in ['A', 'B', 'C', 'D', 'E', '04core', '04alt'] + ['07'] * HAS07:
    d = rd(f'out/{l}/manifest_{l}.csv', l).rename(columns=REN)
    if 'python' in d:
        d['versions'] = 'Python ' + d.pop('python') + '; NumPy ' + d.pop('numpy') + '; pandas ' + d.pop('pandas')
    if l == '04alt':  # columns kind,item,value,sha256,note
        d = d.rename(columns={'value': 'note_value'})
        c = d.role.eq('command')
        d.loc[c, 'command'] = d.name[c]; d.loc[c, 'exit_code'] = d.note_value[c].str.extract(r'exit (\d+)')[0]
        d.loc[c, 'where_run'] = d.note[c].where(d.note[c].str.match(r'(PC|Snowball)\b'), '')  # other notes stay in `note`
        d.loc[d.role.eq('commit'), 'commit'] = d.name[d.role.eq('commit')]
        p = d.role.str.startswith(('input', 'code', 'output', 'snapshot')); d.loc[p, 'path'] = d.name[p]
    if l == '04core':
        c = d.role.eq('command'); d.loc[c, 'command'] = d.name[c]
    if 'where_run' not in d: d['where_run'] = ''
    d['where_run'] = d.where_run.fillna('')
    if l != '04alt':
        d.loc[d.command.ne('') & d.where_run.eq('') if 'command' in d else [False] * len(d), 'where_run'] = where[l]
    m.append(d)
d = rd('inputs/INVENTORY.csv', 'inputs').rename(columns={'need': 'name', 'staged_path': 'path', 'group': 'role', 'source': 'origin'})
assert (d.status == 'MISSING').sum() == 3
m.append(d)
manifest = save(pd.concat(m), 'manifest.csv', ['lane', 'source_file', 'source_row', 'role', 'name', 'status', 'commit', 'path', 'sha256', 'session_alias', 'model',
    'eval_grid', 'data_split', 'start_point', 's_mode', 'versions', 'command', 'exit_code', 'where_run', 'timestamp', 'note'])

# ---------- calibration ----------
SUP = 'blank: supervision hours are not recorded in any file'
mp = rd('out/B/PALO-sweep-map.reconstructed.csv', 'B')
cov = pd.read_csv(O / 'B/direction_coverage_36.csv', dtype=str, keep_default_na=False).set_index('station')
SETS = ['S26', 'P22', 'T2', 'T3', 'T4', 'LUT5']
key = {'p22_index_0based': 'map_merge_group', 'p22_center_dx_m': 'map_merge_center_dx_m', **{s: 'map_in_' + s for s in SETS}}
core = rd('out/04core/calibration.csv', '04core').rename(columns={'design': 'design_id', 'kappa_cal_source': 'kappa_source'})
core = core.merge(mp[['sweep_id', *key]].rename(columns=key), on='sweep_id', how='left', validate='m:1')
assert core.map_merge_group.notna().all()
core['status'] = 'RUN'
r9 = pd.concat([mp[mp[s] == '1'].assign(design_id='R9_' + s) for s in SETS]).rename(columns={**key, 'dx_m': 'position_dx_m', 'n_poses': 'n_dir'})
assert len(r9) == 26 + 26 + 12 + 8 + 6 + 5
r9['merged_dx_m'] = r9.map_merge_center_dx_m
r9['missing_deg'] = [' '.join(str(10 * int(i)) for i in cov.missing_index[s].split()) for s in r9.sweep_id]
r9['directions_deg'] = [' '.join(str(10 * i) for i in range(36) if str(i) not in cov.missing_index[s].split()) for s in r9.sweep_id]
assert (r9.directions_deg.str.split().str.len() == r9.n_dir.astype(int)).all()
r9['selection_reason'] = 'original Round 9 set, unmodified sub.py rule (reconstructed map)'
r9['kappa_source'] = 'own / sweep 7.803 / heldout 12.119, all with the 26-sweep model'
r9['status'] = 'RUN (reproduction)'
alt = rd('out/04alt/calibration_04alt.csv', '04alt').rename(columns={'design': 'design_id', 'positions_directions': 'positions_directions_text', 'coefficients': 'coefficients_text',
    'noise_source': 'kappa_source', 'kappa_s': 'kappa_s_used', 'R_ss_zones': 'Rss_zones_text', 'training_ids': 'pol_coef_training_ids', 'noise_ids': 'var_training_ids'})
c = [r9, core, alt]
if HAS07:
    rep07 = rd('out/07/replay_07.csv', '07')
    x = rep07[rep07.design != ''].drop_duplicates('design')[['lane', 'source_file', 'source_row', 'design', 'coef_sha16', 'stations_sha16']].rename(columns={'design': 'design_id'})
    x['selection_reason'] = 'C6 PRIMARY rows at the positions of the design; b1 refitted; sensitivity only (summary_07.md section 5)'
    x['kappa_source'] = 'V_s, V_r, kappa kept at the 22-station values'
    x['status'] = 'RUN (sensitivity)'
    c.append(x)
cal = pd.concat(c)
cal['supervision_person_h'] = ''
cal['supervision_note'] = SUP
save(cal, 'calibration.csv', ['lane', 'source_file', 'source_row', 'design_id', 'status', 'sweep_id', 'position_dx_m', 'merged_dx_m', 'map_merge_group', 'map_merge_center_dx_m',
    *['map_in_' + s for s in SETS], 'directions_deg', 'n_dir', 'missing_deg', 'positions_directions_text', 'selection_reason', 'c0', 'a', 'b', 'b0_m', 'b1_m', 'coefficients_text',
    'kappa_source', 'kappa_dev_source', 'kappa_s_cal', 'kappa_s_dev', 'kappa_s_used', 'kappa_r', 'retries', 'retry_required_dirs', 'measured_machine_min', 'supervision_person_h', 'supervision_note'])

# ---------- replay ----------
M = {'head_rmse_deg': 'heading_rmse_deg', 'head_p95_deg': 'heading_p95_deg', 'xy_rmse_m': 'position_rmse_m', 'pos_rmse_m': 'position_rmse_m', 'xy_p95_m': 'position_p95_m',
     'pos_p95_m': 'position_p95_m', 'wp2m_p95_m': 'workpoint_p95_m', 'workpoint_2m_p95_m': 'workpoint_p95_m', 'fail_rate': 'failure_rate', 'out2sig': 'heading_2sigma_exceed_rate',
     'over_2sigma': 'heading_2sigma_exceed_rate', 'kappa_src': 'kappa_source'}
OBS = {'real_recorded': 'measured', 'real_all': 'measured', 'syn': 'synthetic', 'real_range': 'mixed', 'real_s': 'mixed'}
DRIVE = {'Loop': 'b_loop3_rf', 'Zigzag': 'C2', 'B': 'B'}
cond = lambda d, cs: pd.Series([';'.join(f'{k}={v}' for k, v in zip(cs, r) if v not in ('', '-')) for r in d[cs].itertuples(index=False)], index=d.index)
d = rd('out/D/replay_D.csv', 'D')
d['seed'] = d.seed.str.replace(r'\.0$', '', regex=True); d['synthetic_set'] = d.pop('set').str.replace(r'\.0$', '', regex=True)
d['design'] = 'C6_P22_0deg'; d['run'] = d.route.map(DRIVE); d['provenance'] = d.obs_mode.map(OBS); d['condition'] = cond(d, ['missing_slots_included', 'n_grid'])
d['status'] = ['NOT_RUN' if n.startswith('NOT_RUN') else 'RUN' for n in d.note]
d = d.drop(columns=['missing_slots_included', 'n_grid'])
k = rd('out/04core/replay.csv', '04core').rename(columns=M)
k['provenance'] = 'measured'; k['obs_mode'] = 'real_recorded'
k['condition'] = cond(k, ['mode', 's_mode', 'start', 'kappa_s', 'kappa_r', 'range_offset_m'])
k = k.drop(columns=['mode', 's_mode', 'start', 'kappa_s', 'kappa_r', 'range_offset_m', 'evidence', 'nees3', 'mirror', 'stale_frac', 'n_grid', 'n_epoch', 'rej_s'])
a = rd('out/04alt/replay_04alt.csv', '04alt').rename(columns=M)
a['run'] = a.route; a['provenance'] = 'measured'; a['obs_mode'] = 'real_recorded'
a['pol_model_source'] = ['simulation (HFSS)' if s.startswith(('FFD', 'BENCH', 'ONLINE')) else '' for s in a.design]
a['reused_from'] = a.source.where(a.source != '04alt', '')
a['condition'] = cond(a, ['kappa_s']); a = a.drop(columns=['source', 'kappa_s', 'rej_s', 'head_gt5_longest_s'])
r = [d, k, a]
if HAS07:
    s = rep07.rename(columns=M)
    s['run'] = s.route.map(DRIVE); s['block'] = s.route
    s['provenance'] = s.data_provenance.where(s.magnitudes != 'assumption', 'assumption')
    cs = ['suite', 's_mode', 'resource_mode', 'schedule', 'env', 'layout', 'noise_set', 'degradation', 'magnitudes', 'kr', 'ks', 'rb0', 'n_anchors', 'extrapolated', 'frac_beyond_3p3m', 'data_provenance']
    s['condition'] = cond(s, cs); s = s.drop(columns=cs + ['coef_sha16', 'stations_sha16'])
    r.append(s)
n = sum(map(len, r)); r = pd.concat(r)
r['evidence_class'] = DEV; r['status'] = r.status.fillna('RUN')
assert len(r) == n and r.provenance.isin(['measured', 'synthetic', 'mixed', 'assumption']).all() and r.run.ne('').all() and r.run.notna().all()
MET = ['heading_rmse_deg', 'heading_p95_deg', 'position_rmse_m', 'position_p95_m', 'workpoint_p95_m', 'failure_rate', 'longest_outage_s', 'heading_2sigma_exceed_rate']
ran = r.status == 'RUN'
assert r.loc[ran, MET].notna().all().all() and (r.loc[ran, MET] != '').all().all()
assert (~ran).sum() == 15 and (r.loc[~ran, MET] == '').all().all()  # guide 05 input mixes the stored code never runs for H0/H1
save(r, 'replay.csv', ['lane', 'source_file', 'source_row', 'design', 'route', 'block', 'run', 'seed', 'synthetic_set', 'status', 'method', 'model', 'range_arm', 'kappa_source', *MET,
    'obs_mode', 'provenance', 'evidence_class', 'pol_model_source', 'reused_from', 'note', 'condition'])
assert (D / 'replay.csv').stat().st_size < 100e6, 'switch to per-drive summaries'

# ---------- parity ----------
p = pd.concat([rd(f'out/{f}', l) for l, f in [('A', 'A/parity_A.csv'), ('B', 'B/parity_B.csv'), ('C', 'C/parity_C.csv'), ('D', 'D/parity_D.csv'), ('E', 'E/parity_E.csv'),
    ('04core', '04core/parity_04core.csv'), ('04alt', '04alt/parity_04alt.csv')] + [('07', '07/parity_07.csv')] * HAS07])
p = p.rename(columns={'adopted': 'adopted_source'})
p['adopted'] = ['yes' if v in ('yes', 'rerun', 'recomputed', 'rerun=original') else 'no' for v in p.adopted_source]
ST = ['MATCH', 'MISMATCH', 'NOT_RUN']
assert p.status.isin(ST).all()
save(p, 'parity.csv', ['lane', 'source_file', 'source_row', 'item', 'original', 'rerun', 'diff', 'tolerance', 'mismatch_reason', 'adopted', 'status'])
t = pd.crosstab(p.lane, p.status).reindex(p.lane.unique()).reindex(columns=ST, fill_value=0)
LAB = {'A': 'A 앵커 비교', 'B': 'B Round 9', 'C': 'C 비용', 'D': 'D 0° 재생', 'E': 'E 판정 도구', '04core': '04쪽 실행군 A–D', '04alt': '04쪽 실행군 E', '07': '07쪽 보완'}
row = lambda n, v: f'| {n} | {sum(v)} | ' + ' | '.join(map(str, v)) + ' |'
tab = ['| 구분 | 대조 항목 | 일치 | 불일치 | 미실행 |', '|---|---:|---:|---:|---:|'] + [row(LAB[i], list(v)) for i, v in zip(t.index, t.values.tolist())] + [row('합계', t.sum().tolist())]
if not HAS07: tab.append('\n07쪽: pending')
print('\n'.join(tab))
f = D / 'decision.md'
if f.exists():
    s = f.read_text(encoding='utf-8')
    new, k = re.subn(r'(<!-- counts -->\n).*?(\n<!-- /counts -->)', lambda g: g[1] + '\n'.join(tab) + g[2], s, flags=re.S)
    assert k == 1
    f.write_text(new, encoding='utf-8', newline='\n')
