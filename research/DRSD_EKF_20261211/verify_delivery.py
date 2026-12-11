"""Verify and package a Track A run from its frozen results and input receipts."""

import argparse
from collections import defaultdict
import csv
from datetime import datetime, timezone
import json
from math import isfinite
from pathlib import Path
import platform
from statistics import median
import sys

import numpy as np
import yaml

from metrics import acceptance, audit_alignment, paired_summary
from run_track_a import CONFIG, bind_condition, csv_write, git, json_write, manifest_check, provenance, sha


META_KEYS = ('git_sha', 'config_yaml_sha256', 'seeds')
METRICS = dict(h='heading_rmse_deg', xy='xy_rmse_m', bias_rmse='bias_rmse_deg_s')
PREVIOUS_ARM = {'A2': 'A1', 'A3': 'A2'}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read_json(path):
    return json.loads(path.read_text(encoding='utf-8'))


def condition(row):
    return row['case'], row['channel'], row['bias'], int(row['seed'])


def controls(channel):
    return ('BB_ORIG' if channel == 'Full' else 'R0', 'S4', 'DR')


def run_tables(source, manifest, meta):
    tables = {}
    for filename in ('ablation_summary.csv', 'accurate_state_guard.csv',
                     'gate_invariance_test.json', 'time_alignment_audit.json'):
        path = source / filename
        require(sha(path) == manifest['output_sha256'][filename], f'Changed run output {path}')
        if path.suffix == '.csv':
            with path.open(encoding='utf-8', newline='') as stream:
                rows = list(csv.DictReader(stream))
            require(all(row['git_sha'] == meta['git_sha'] and
                        row['config_yaml_sha256'] == meta['config_yaml_sha256'] and
                        json.loads(row['seeds']) == meta['seeds'] for row in rows),
                    f'CSV provenance mismatch {path}')
            tables[filename] = rows
        else:
            book = read_json(path)
            require(all(book[key] == meta[key] for key in META_KEYS), f'JSON provenance mismatch {path}')
            tables[filename] = book
    return tables


def validate_grid(ablation, guards, entries, starts):
    ablation_index = {(*condition(row), int(row['start_s']), row['arm']): row for row in ablation}
    candidates = ('A1', 'A2', 'A3', 'A3_spatial_control')
    expected = {(*key, t, arm) for key in entries for t in starts for arm in (*controls(key[1]), *candidates)}
    require(len(ablation) == len(ablation_index) and ablation_index.keys() == expected, 'Incomplete or duplicate metrics')
    for key, row in ablation_index.items():
        arm = key[-1]
        require(row['stage'] == (arm if arm in candidates else 'A0'), f'Incorrect stage {key}')
        fields = (*METRICS.values(), 'pose_nees', 'pose_coverage95', 'final_bias_deg_s', 'pol_accept_rate')
        require(all(isfinite(float(row[field])) for field in fields), f'Nonfinite metric {key}')
        lag = row['pol_residual_lag1']
        require((not lag and arm == 'DR' and int(row['pol_used']) == 0) or
                (lag and abs(float(lag)) <= 1 + 1e-12), f'Missing or invalid lag-1 {key}')
    expected = {(*key, t, arm, ref) for key in entries for t in starts for arm in candidates
                for ref in (*controls(key[1]), *(('A3_spatial_control',) if arm == 'A3' else ()))}
    guard_keys = {(*condition(row), int(row['start_s']), row['stage'], row['control']) for row in guards}
    require(len(guards) == len(guard_keys) and guard_keys == expected, 'Incomplete or duplicate departure counts')
    for row in guards:
        eligible, base, trial = (int(row[name]) for name in ('eligible', 'baseline_departures', 'candidate_departures'))
        require(0 <= base <= eligible and 0 <= trial <= eligible, 'Invalid paired departure counts')
    return ablation_index


def groups(row):
    route, anchor, mount = row['case'].split('_')
    key = (row['channel'], int(mount[1:]), int(row['start_s']))
    yield (*key, 'mount', 'all', 'all', 'all')
    yield (*key, 'route', route, 'all', 'all')
    yield (*key, 'route_seed', route, 'all', int(row['seed']))
    yield (*key, 'geometry_seed', route, anchor[1:], int(row['seed']))


def group_label(group):
    return dict(zip(('channel', 'mount_deg', 'start_s', 'scope', 'route', 'anchor', 'seed'), group))


def worst_label(row):
    case, _, bias, seed = condition(row)
    return dict(worst_case=case, worst_bias=bias, worst_seed=seed)


def distributions(index, guards):
    pairs, departures = defaultdict(list), defaultdict(list)
    for key, row in index.items():
        arm = row['arm']
        refs = (*controls(row['channel']), *(('A3_spatial_control',) if arm == 'A3' else ()))
        if arm in PREVIOUS_ARM:
            refs += (PREVIOUS_ARM[arm],)
        for ref in refs:
            baseline = index[(*key[:-1], ref)]
            require(row['n'] == baseline['n'], f'Mismatched score samples {key} {ref}')
            for metric, column in METRICS.items():
                bottom = float(baseline[column])
                ratio = float(row[column]) / bottom if bottom else None
                saved = row.get(f'{metric}_ratio_{ref}', '')
                if ref != PREVIOUS_ARM.get(arm):
                    require(ratio == (float(saved) if saved else None), f'Ratio mismatch {key} {metric} {ref}')
                for group in groups(row):
                    pairs[(*group, arm, ref, metric)].append((ratio, row))
    for row in guards:
        delta = int(row['candidate_departures']) - int(row['baseline_departures'])
        for group in groups(row):
            departures[(*group, row['stage'], row['control'])].append((delta, row))

    ratios, guard_rows = [], []
    for key, pairs_for_key in sorted(pairs.items()):
        group, (arm, ref, metric) = key[:-3], key[-3:]
        kept = [(ratio, row) for ratio, row in pairs_for_key if ratio is not None]
        stats = dict(improved=0, worsened=0, same=0)
        if kept:
            stats = paired_summary([ratio for ratio, _ in kept])
            stats.update(worst_label(max(kept, key=lambda item: item[0])[1]))
        ratios.append({**group_label(group), 'arm': arm, 'control': ref, 'metric': metric,
                       'pairs': len(kept), 'undefined_zero_control': len(pairs_for_key) - len(kept), **stats})
    for key, observations in sorted(departures.items()):
        group, (arm, ref) = key[:-2], key[-2:]
        kept = [(delta, row) for delta, row in observations if int(row['eligible'])]
        values = [delta for delta, _ in kept]
        stats = dict(improved=sum(v < 0 for v in values), worsened=sum(v > 0 for v in values), same=values.count(0))
        if kept:
            worst, row = max(kept, key=lambda item: item[0])
            stats.update(median=median(values), worst=worst, **worst_label(row))
        guard_rows.append({**group_label(group), 'stage': arm, 'control': ref, 'pairs': len(kept),
                           'no_eligible_samples': len(observations) - len(kept), **stats})
    return ratios, guard_rows


def check_gate(gate, entries):
    rows = gate['conditions']
    require(gate['status'] == 'PASS' and gate['fixed_prior_only'] and len(rows) == len(entries) and
            {condition(row) for row in rows} == entries.keys(), 'Incomplete fixed-prior gate audit')
    require(all(row['passed'] and row['update_variance_multipliers'] == [1, 2, 4] and
                row['priors'] > 0 and row['comparisons'] == 2 * row['priors'] and
                row['mask_differences'] == row['bit_differences'] == 0 for row in rows), 'Gate audit failed')
    return dict(conditions=len(rows), priors=sum(row['priors'] for row in rows),
                comparisons=sum(row['comparisons'] for row in rows), bit_differences=0, mask_differences=0)


def check_time(timing, entries, path, raw_path, index, starts):
    raw = read_json(raw_path)
    raw_keys = {(key[0], key[2]) for key in entries}
    raw_rows = {(row['case'], row['bias']): row for row in raw['alignment']}
    require(raw['status'] == 'PASS_RAW_RF_AND_MOTION' and raw['condition_count'] == len(entries) and
            len(raw['alignment']) == len(raw_keys) and raw_rows.keys() == raw_keys and
            all(row['shifted_pose_ids_detected'] for row in raw['alignment']), 'Original offset audit failed')
    expected = {condition(row): row for row in timing['conditions']}
    require(timing['status'] == 'PASS' and len(timing['conditions']) == len(entries) and
            expected.keys() == entries.keys(), 'Incomplete timing audit')
    results = []
    for key, entry in sorted(entries.items()):
        receipt = read_json(path.parent / entry['source_audit']['path'])
        require(receipt['alignment']['persisted_alignment'] == raw_rows[key[0], key[2]],
                f'Original timing receipt mismatch {key}')
        data, _, positive = bind_condition(path, key, entry)
        label = dict(zip(('case', 'channel', 'bias', 'seed'), key))
        require(expected[key] == {**label, **positive}, f'Timing receipt mismatch {key}')
        for start in starts:
            n = np.count_nonzero(data['t'] >= start - 1e-9)
            require(int(index[(*key, start, 'A3')]['n']) == n, f'Score window mismatch {key} {start}')
        negatives = {}
        for name, rf_t, rf_ids in (('rf_pose_id_row_shift', data['rf_t'], np.roll(data['rf_pose_id'], 1)),
                                   ('rf_timestamp_row_shift', np.roll(data['rf_t'], 1), data['rf_pose_id'])):
            try:
                audit_alignment(data['t'], data['pose_id'], rf_t, rf_ids, data['dt'])
            except ValueError as error:
                negatives[name] = str(error)
            else:
                raise ValueError(f'Injected {name} escaped alignment checks {key}')
        results.append({**label, **positive, 'negative_checks_rejected': negatives})
    return dict(status='PASS', conditions=results,
                paired_conditions=len(results), paired_samples=sum(row['samples'] for row in results),
                max_rf_dr_time_error_s=max(row['max_rf_dr_time_error_s'] for row in results),
                max_dr_increment_error_s=max(row['max_dr_increment_error_s'] for row in results),
                rejected_injected_offsets=2 * len(results),
                raw_audit=dict(path=str(raw_path), sha256=sha(raw_path),
                               **{key: raw[key] for key in META_KEYS}, rejected_rf_pose_id_shifts=len(raw_keys)))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ('source', 'inputs', 'raw-timing', 'recovered-decision', 'out'):
        parser.add_argument(f'--{arg}', required=True, type=Path)
    args = parser.parse_args()
    started = datetime.now(timezone.utc).isoformat()
    config = yaml.safe_load(CONFIG.read_text(encoding='utf-8'))
    reporter = provenance(config)
    run_manifest_path = args.source / 'run_manifest.json'
    run = read_json(run_manifest_path)
    meta = {key: run[key] for key in META_KEYS}
    require(meta['config_yaml_sha256'] == reporter['config_yaml_sha256'] and meta['seeds'] == reporter['seeds'],
            'Reporter configuration differs from the source run')
    require(git(['rev-parse', f"{meta['git_sha']}^{{commit}}"]) == meta['git_sha'], 'Invalid source commit')
    require(sha(args.inputs) == run['manifest_sha256'], 'Paired input manifest differs from the source run')
    entries, preflight = manifest_check(args.inputs, config)
    require(preflight['status'] == 'PASS', f'Input validation failed: {preflight}')
    tables = run_tables(args.source, run, meta)
    ablation = tables['ablation_summary.csv']
    guards = tables['accurate_state_guard.csv']
    starts = config['score_start_s']
    index = validate_grid(ablation, guards, entries, starts)
    ratios, guard_distribution = distributions(index, guards)
    gate = tables['gate_invariance_test.json']
    gate['summary'] = check_gate(gate, entries)
    gate['comparison_scope'] = 'Same stored MB_VAR prior: polarization and joint NIS bytes and A1 joint acceptance mask'
    timing = check_time(tables['time_alignment_audit.json'], entries, args.inputs, args.raw_timing, index, starts)
    decision = read_json(args.recovered_decision)
    numeric = ('h_ratio_', 'xy_ratio_', 'bias_rmse_ratio_', 'pose_', 'late_pose_', 'final_bias_')
    a3_primary = []
    for row in ablation:
        if row['arm'] == 'A3' and int(row['start_s']) == 30:
            fields = {name: float(value) for name, value in row.items() if name.startswith(numeric) and value}
            a3_primary.append({**row, **fields, 'n': int(row['n'])})
    recomputed = acceptance(a3_primary)
    require(all(decision[key] == meta[key] for key in META_KEYS) and
            decision['ablation_summary_sha256'] == sha(args.source / 'ablation_summary.csv') and
            all(decision[key] == value for key, value in recomputed.items()), 'Recovered decision differs from metrics')

    args.out.mkdir(parents=True, exist_ok=False)
    report_meta = {**meta, 'reporting_git_sha': reporter['git_sha']}
    for filename in ('ablation_summary.csv', 'accurate_state_guard.csv'):
        (args.out / filename).write_bytes((args.source / filename).read_bytes())
    csv_write(args.out / 'paired_distribution.csv', ratios, report_meta)
    csv_write(args.out / 'accurate_state_distribution.csv', guard_distribution, report_meta)
    for filename, book in (('gate_invariance_test.json', gate), ('time_alignment_audit.json', timing)):
        json_write(args.out / filename, {**book, 'paired_input_manifest_sha256': run['manifest_sha256'],
                   'source_result_sha256': run['output_sha256'][filename]}, report_meta)
    json_write(args.out / 'delivery_manifest.json', dict(
        status='PASS_DELIVERY_VERIFICATION', question=config['question'], role='IMPLEMENTER_SELF_CHECK',
        governance=config['governance'], started_utc=started, finished_utc=datetime.now(timezone.utc).isoformat(),
        command=sys.argv, python=platform.python_version(), numpy=np.__version__,
        source_run_manifest_sha256=sha(run_manifest_path), source_run_exit_code=run['exit_code'],
        source_run_failure=run['failure'], paired_input_manifest_sha256=run['manifest_sha256'],
        recovered_decision_sha256=sha(args.recovered_decision), conditions=len(entries),
        ablation_rows=len(ablation), guard_rows=len(guards), score_start_s=starts,
        track_transition=decision['track_transition'], b1_included=False,
        output_sha256={path.name: sha(path) for path in sorted(args.out.iterdir())}), report_meta)


if __name__ == '__main__':
    main()
