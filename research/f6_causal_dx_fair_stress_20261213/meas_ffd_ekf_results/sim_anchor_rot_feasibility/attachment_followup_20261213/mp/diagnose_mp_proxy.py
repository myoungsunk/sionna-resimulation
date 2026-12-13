"""Reproduce P0-3 power gaps and the frozen Step 1B multipath multiplier."""
import hashlib
import io
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[3]
sys.path.insert(0, str(ROOT))
from anchor_rot_open_loop import _power_features, LEAKAGE, load_cache

RESULTS = ROOT / 'meas_ffd_ekf_results'
OPEN = RESULTS / 'sim_anchor_rot_feasibility'
PREFLIGHT = RESULTS / 'sim_anchor_rot_preflight_20261213'
STEP1B = RESULTS / 'step1b_across_freeze'
POLICY = Path('C:/Users/Myoungsun Kim/.codex/research-governance')
PORTS = ('A', 'B')
SHORT6 = {'A1_R19B', 'A2_R19B', 'A2_R20', 'S1_R18', 'S2_R18', 'C2S_R20'}


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def read_csv(path):
    return pd.read_csv(path, float_precision='round_trip')


def checked(path, digest):
    assert sha(path) == digest, path
    return path


def groups(frame):
    yield from frame.groupby(['run', 'zone'], sort=True)
    for label, subset in [('All8', frame), ('Short6', frame[frame.run.isin(SHORT6)])]:
        for zone, part in subset.groupby('zone', sort=True):
            yield (label, zone), part


def describe(out, prefix, series):
    out[prefix + '_n'] = int(series.notna().sum())
    out[prefix + '_p05'], out[prefix + '_p50'], out[prefix + '_p95'], out[prefix + '_max'] = series.quantile(
        [.05, .50, .95, 1]).tolist()


def main():
    pose_receipt_path = PREFLIGHT / 'DYNAMIC_8RUNS_POSE_MANIFEST.json'
    pose_receipt = json.loads(pose_receipt_path.read_bytes())
    checked(Path(pose_receipt['source']), pose_receipt['source_sha256'])
    pose_file = checked(PREFLIGHT / 'DYNAMIC_8RUNS_POSES.csv', pose_receipt['output_sha256'])
    poses = read_csv(pose_file)
    two_column_path = PREFLIGHT / 'DYNAMIC_8RUNS_MEASURED_Rf.csv'
    mp_receipt = json.loads(two_column_path.with_suffix('.json').read_bytes())
    checked(pose_receipt_path, mp_receipt['parent_manifest_sha256'])
    derived = read_csv(checked(two_column_path, mp_receipt['output_sha256']))
    parity = json.loads((STEP1B / 'step1b_parity.json').read_bytes())
    audit = read_csv(OPEN / 'p03_realism_audit.csv')
    run_summary = read_csv(checked(STEP1B / 'step1b_stageB_summary.csv',
                                  parity['output_sha256']['step1b_stageB_summary.csv']))
    threshold = parity['stationary_calibration']['mp_p90_db']

    paths = [Path(__file__), pose_receipt_path, pose_file, two_column_path, two_column_path.with_suffix('.json'),
             Path(pose_receipt['source']), OPEN / 'p03_realism_audit.csv', ROOT / 'anchor_rot_open_loop.py',
             ROOT / 'run_anchor_rot_hybrid_eval.py', ROOT / 'run_step1b_across_freeze.py',
             ROOT / 'sim_corridor_anchor_rot_rt.py', ROOT / 'export_short_routes.py',
             RESULTS / 'phase1_inputs/analysis/load.py', STEP1B / 'step1b_parity.json',
             STEP1B / 'step1b_stageB_summary.csv', OPEN / 'rt_cache/RT_CACHE_MANIFEST_DYNAMIC.json',
             OPEN / 'rt_cache/RT_CACHE_MANIFEST_STATIC.json', OPEN / 'rt_cache/frequencies_hz.npy']
    tables = []
    for run, entry in pose_receipt['runs'].items():
        (name, expected), = [(key, val) for key, val in entry['input_sha256'].items()
                             if 'rf' in Path(key).name]
        src = Path(name)
        if src.is_file():
            table = read_csv(checked(src, expected))
        else:
            assert run in {'B', 'C2'}
            src = RESULTS / 'phase1_inputs/bc2/ekf_export' / f'rf_txn_{run}.csv'
            table = pd.read_csv(src)
            # Recreate the removed Step1B legacy staging input byte-for-byte.
            table['t'] = table.t_begin_mono_ns * 1e-9
            content = table.to_csv(index=False)
            assert hashlib.sha256(content.encode()).hexdigest() == expected, run
            table = pd.read_csv(io.StringIO(content), float_precision='round_trip')
        paths.append(src)
        selected = table.loc[table.ok.eq(True) & table.t.between(*entry['window_s'])].sort_values('t')
        pose = poses[poses.run.eq(run)]
        np.testing.assert_array_equal(selected.txn, pose.txn)
        np.testing.assert_array_equal(selected.t, pose.t_mono_s)
        assert len(selected) == entry['n_txn']
        cols = [f'{q}_{port}_dbm{suffix}' for port in PORTS
                for q, suffix in [('fp', ''), ('rx', ''), ('fp', '_uncorrected')]]
        data = pose[['run', 'txn', 'x_map_m', 'y_map_m']].copy()
        data[cols] = selected[cols].to_numpy()
        data['s'] = selected.s.to_numpy()
        tables.append(data)

    rf = pd.concat(tables, ignore_index=True)
    for port in PORTS:
        rf[f'mp_{port}_db'] = rf[f'rx_{port}_dbm'] - rf[f'fp_{port}_dbm']
    rf['mp_db'] = np.fmax(rf.mp_A_db, rf.mp_B_db)
    rf['alpha_mp'] = np.clip(1 + (rf.mp_db - threshold) / 3, 1, 4)
    rf['fp_strong_dbm'] = np.fmax(rf.fp_A_dbm, rf.fp_B_dbm)
    rf['rx_on_fp_strong_port_dbm'] = np.where(rf.fp_A_dbm >= rf.fp_B_dbm, rf.rx_A_dbm, rf.rx_B_dbm)
    rf['dx_m'] = rf.x_map_m - pose_receipt['dynamic_anchor_map_xyz_m'][0]
    rf['zone'] = np.select([abs(rf.dx_m) < .8, abs(rf.dx_m) < 2], ['Near', 'Mid'], default='Far')
    rf = rf.merge(derived, on=['run', 'txn'], validate='one_to_one')
    np.testing.assert_array_equal(rf.mp_db, rf.delta_MP_db_meas)
    np.testing.assert_array_equal(rf.s, rf.s_meas)
    assert len(rf) == 9482
    stats = []
    for (run, zone), g in groups(rf):
        p50, p95 = g.mp_db.quantile([.50, .95]).tolist()
        row = dict(run=run, zone=zone, n_txn=len(g), mp_db_p50=p50, mp_db_p95=p95,
                   alpha_mp_mean=g.alpha_mp.mean(), alpha_mp_active_frac=(g.alpha_mp > 1).mean(),
                   mp_p95_tail_chosen_B_frac=(g.loc[g.mp_db >= p95, 'mp_B_db'] ==
                                             g.loc[g.mp_db >= p95, 'mp_db']).mean())
        for port in PORTS:
            describe(row, f'fp_{port}_dbm', g[f'fp_{port}_dbm'])
            describe(row, f'uncorr_fp_{port}_dbm', g[f'fp_{port}_dbm_uncorrected'])
            describe(row, f'rx_{port}_dbm', g[f'rx_{port}_dbm'])
        describe(row, 'fp_strong_dbm', g.fp_strong_dbm)
        describe(row, 'rx_on_fp_strong_port_dbm', g.rx_on_fp_strong_port_dbm)
        row['fp_strong_within_0p5db_of_minus75_count'] = (abs(g.fp_strong_dbm + 75) <= .5).sum()
        row['fp_strong_above_minus75_count'] = (g.fp_strong_dbm > -75).sum()
        stats.append(row)
    zone_stats = pd.DataFrame(stats)
    replay = zone_stats.merge(audit.rename(columns={'dataset': 'run'}), on=['run', 'zone'],
                              validate='one_to_one', suffixes=('', '_p03'))
    assert len(replay) == 25
    np.testing.assert_array_equal(replay.n_txn, replay.n_txn_p03)
    np.testing.assert_allclose(replay[['mp_db_p50', 'mp_db_p95']],
                               replay[['measured_mp_p50', 'measured_mp_p95']], rtol=0, atol=1e-12)
    frozen = run_summary[run_summary.aggregation.eq('recording') & run_summary.model.eq('M3_global')
                         & run_summary.variant.isin(['S4_A3Cross', 'S5_FullCross', 'S5_FullCross_H2s'])]
    assert len(frozen) > 0 and frozen.run.nunique() == 8
    check = frozen.merge(rf.groupby('run', as_index=False).alpha_mp.mean(), on='run', validate='many_to_one')
    np.testing.assert_allclose(check.mean_alpha_mp, check.alpha_mp, atol=1e-12, rtol=0)

    sets = load_cache(OPEN / 'rt_cache')
    sim_rows = []
    for dataset, frame in sets.items():
        if not dataset.startswith('dynamic_'):
            continue
        a = frame[frame.alpha_deg.eq(0)].copy()
        hardware = _power_features(a, 1.5, LEAKAGE)
        for port in PORTS:
            a[f'mp_{port}_db'] = hardware[f'rx_{port}_dbm'] - hardware[f'fp_{port}_dbm']
        a['rx_minus_fp_db'] = hardware['delta_MP_db']
        keys = ['pose_row', 'zone']
        c0 = a[a.max_depth.eq(0)].set_index(keys)
        c3 = a[a.max_depth.eq(3)].set_index(keys)
        d = (c3[['mp_A_db', 'mp_B_db', 'rx_minus_fp_db']] -
             c0[['mp_A_db', 'mp_B_db', 'rx_minus_fp_db']]).reset_index()
        d['rt_direct_db'] = c0.rx_minus_fp_db.to_numpy()
        d['rt_full_db'] = c3.rx_minus_fp_db.to_numpy()
        d['run'] = dataset.removeprefix('dynamic_')
        sim_rows.append(d)
    sim = pd.concat(sim_rows, ignore_index=True)
    stats = []
    for (run, zone), g in groups(sim):
        row = dict(run=run, zone=zone, n_txn=len(g))
        for col in ['rt_direct_db', 'rt_full_db', 'rx_minus_fp_db', 'mp_A_db', 'mp_B_db']:
            describe(row, col, g[col])
        stats.append(row)
    sim_stats = pd.DataFrame(stats)
    matched = sim_stats.merge(audit.rename(columns={'dataset': 'run'}), on=['run', 'zone'],
                              validate='one_to_one')
    assert len(matched) == 25
    np.testing.assert_array_equal(matched.n_txn_x, matched.n_txn_y)
    np.testing.assert_allclose(matched[['rt_full_db_p50', 'rt_full_db_p95']],
                               matched[['simulated_mp_p50', 'simulated_mp_p95']], atol=1e-12, rtol=0)
    f = np.load(OPEN / 'rt_cache/frequencies_hz.npy')
    w = np.hanning(len(f))
    w /= w.sum()
    window_amplitude = np.exp(2j * np.pi * np.arange(3)[:, None] * 1e-9 * (f - f[0])) @ w
    pure_dft = dict(fp=float(np.sum(np.abs(window_amplitude)**2)), rx=float(2048 * np.sum(w*w)))
    pure_dft['rx_minus_fp_db'] = float(10 * np.log10(pure_dft['rx'] / pure_dft['fp']))
    for filename, data in [('measured_rf_by_zone.csv', zone_stats), ('rt_power_gap_by_zone.csv', sim_stats)]:
        data.to_csv(OUT / filename, index=False, mode='x')
    payload = dict(question_id='F6_ANCHOR_ROT_ATTACHMENT/MP_PROXY_DIAGNOSTIC', role='IMPLEMENTER',
                   command=[sys.executable, '-X', 'utf8', str(Path(__file__))],
                   completed_at=pd.Timestamp.now(tz='Asia/Seoul').isoformat(),
                   runtime=dict(python=sys.version.split()[0], pandas=pd.__version__, numpy=np.__version__),
                   provenance='Standalone scripts under D:/SLAM_bot. No Git revision on this workspace root.',
                   future_claim_scope='Offline RF power diagnostic, no change to legacy sensor model or decision.',
                   verification_history='An initial unsealed aggregation included 36 nadir rows; excluded by matching the frozen dynamic_ cache sets.',
                   criterion_db=threshold, n_txn=len(rf), measured_zones_matched=len(replay),
                   rt_zones_matched=len(matched), alpha_rows_matched=len(check), flat_single_path_dft=pure_dft,
                   input_sha256={str(p): sha(p) for p in paths},
                   governance_sha256={n: sha(POLICY/n) for n in ('COMMON_CONTRACT.md','ROLE_IMPLEMENTER.md')},
                   output_sha256={p.name: sha(p) for p in OUT.glob('*.csv')})
    with (OUT / 'MANIFEST.json').open('x', encoding='utf-8') as stream:
        json.dump(payload, stream, indent=2, allow_nan=False)
        stream.write('\n')
    print(json.dumps({k: payload[k] for k in ('n_txn','measured_zones_matched','rt_zones_matched',
                                               'alpha_rows_matched','flat_single_path_dft')}, indent=2))
    print(zone_stats[zone_stats.run.isin(['All8','A1_R19B','A2_R20'])][['run','zone','n_txn','mp_db_p50',
            'mp_db_p95','alpha_mp_mean','alpha_mp_active_frac','mp_p95_tail_chosen_B_frac',
            'fp_strong_above_minus75_count']].to_string(index=False))
    print(sim_stats[sim_stats.run.eq('All8')][['zone','rt_direct_db_p50',
          'rt_full_db_p50','rx_minus_fp_db_p50','mp_A_db_p50','mp_B_db_p50']].to_string(index=False))


if __name__ == '__main__':
    main()


