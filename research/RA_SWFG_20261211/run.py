"""Run the frozen RA-SWFG ablation on the original or extended seed matrix."""

import argparse
from concurrent.futures import ProcessPoolExecutor, as_completed
import csv
from datetime import datetime, timezone
from functools import partial
import json
import multiprocessing
from pathlib import Path
import platform
import sys
import traceback

import numpy as np
import scipy
import yaml

from research.RA_SWFG_20261211.calibrate import fit_loro
from research.RA_SWFG_20261211.preflight import (
    TRACK_A_CONFIG, audit_motion, bind_condition, git, json_write, load_runtime, manifest_check,
    sha, source_range_offset,
)
from research.RA_SWFG_20261211.recovery import (
    admit_b0, admit_graph, check_file, condition_name, load_b0, load_graph,
)
from research.RA_SWFG_20261211.report import score_condition, summarize
from research.RA_SWFG_20261211.sliding import SolverConfig, replay
from run_track_a import audit_alignment, csv_write
from replay import run_variant
from update import UpdateConfig


HERE = Path(__file__).resolve().parent
CONFIG = HERE / 'track_b.yaml'
STAGES = ('B1', 'B2', 'B3')
WORK = {}


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


def provenance(source_lock):
    if source_lock is None:
        if git(['status', '--porcelain', '--', '.', '../RA_SWFG_20261211']):
            raise ValueError('campaign requires a committed source tree')
        return git(['rev-parse', 'HEAD']), None
    lock = read(source_lock)
    root = HERE.parents[1]
    paths = {p.relative_to(root).as_posix() for src in (HERE, TRACK_A_CONFIG.parent)
             for p in src.iterdir() if p.suffix in ('.py', '.yaml', '.sha256')}
    if paths != lock['files'].keys() or any(sha(root / p) != lock['files'][p] for p in paths):
        raise ValueError('source files differ from the exported committed lock')
    return lock['git_sha'], sha(source_lock)


def check_alignment(entries, path):
    rows = []
    for key, entry in sorted(entries.items()):
        D, _, aligned = bind_condition(path, key, entry)
        rejected = {}
        for name, ticks, ids in (
            ('rf_timestamp_row_shift', np.roll(D['rf_t'], 1), D['rf_pose_id']),
            ('rf_pose_id_row_shift', D['rf_t'], np.roll(D['rf_pose_id'], 1)),
        ):
            try:
                audit_alignment(D['t'], D['pose_id'], ticks, ids, D['dt'])
            except ValueError as error:
                rejected[name] = str(error)
            else:
                raise ValueError(f'injected {name} was accepted for {key}')
        rows.append({**label(key), **aligned, 'negative_checks_rejected': rejected})
    return dict(status='PASS', conditions=rows, samples=sum(row['samples'] for row in rows),
                max_rf_dr_time_error_s=max(row['max_rf_dr_time_error_s'] for row in rows),
                max_dr_increment_error_s=max(row['max_dr_increment_error_s'] for row in rows),
                rejected_injected_offsets=2 * len(rows))


def label(key):
    return dict(zip(('case', 'channel', 'bias', 'seed'), key))


def read_baseline(source, settings):
    manifest = read(source / 'run_manifest.json')
    if (manifest['git_sha'] != settings['track_a_execution_git_sha'] or
        manifest['config_yaml_sha256'] != settings['track_a_config_yaml_sha256'] or
        manifest['manifest_sha256'] != settings['paired_input_manifest_sha256']):
        raise ValueError('Track A result lineage mismatch')
    for name in ('ablation_summary.csv', *(f'loro_{route}.json' for route in settings['routes'])):
        if sha(source / name) != manifest['output_sha256'][name]:
            raise ValueError(f'changed Track A output {name}')
    with (source / 'ablation_summary.csv').open(encoding='utf-8', newline='') as stream:
        rows = list(csv.DictReader(stream))
    by_key = {(r['case'], r['channel'], r['bias'], int(r['seed']), int(r['start_s']), r['arm']): r for r in rows}
    fits = {route: UpdateConfig(**read(source / f'loro_{route}.json')['fold']['a2'])
            for route in settings['routes']}
    return by_key, fits


def worker_init(context):
    WORK.update(context)
    legacy = load_runtime(WORK['reflect'])
    from core import transition

    WORK.update(observer=legacy.C.base_model(), transition=transition,
                a_replay=partial(run_variant, predict=legacy.C.predict_one, offset=source_range_offset(),
                                 hand=legacy.HAND, joint_cutoff=legacy.GATE))


def b0_parity(rows, key, reference):
    columns = ('n', 'heading_rmse_deg', 'xy_rmse_m', 'pose_nees', 'pose_coverage95',
               'late_pose_coverage95', 'bias_rmse_deg_s', 'final_bias_deg_s', 'final_bias_sigma_deg_s',
               'pol_available', 'pol_used', 'pol_accept_rate', 'pol_residual_lag1')
    differences = []
    for row in rows:
        if row['stage'] != 'B0':
            continue
        control = reference[*key, row['start_s'], row['arm']]
        for field in columns:
            a, b = row[field], control[field]
            if a is None and b == '':
                continue
            difference = abs(a - float(b))
            if difference > 1e-12:
                raise ValueError(f'B0 parity failed {key} {row["arm"]} {row["start_s"]} {field}: {difference}')
            differences.append(difference)
    return dict(score_checks=len(differences), max_abs_error=max(differences))


def evaluate(key, entry):
    D, estimates, _ = bind_condition(WORK['input_path'], key, entry)
    route = key[0].split('_')[0]
    observer = WORK['observer']
    certified_controls = None
    if key in WORK.get('b0_receipts', {}):
        certificate = WORK['b0_receipts'][key]
        estimates.update(load_b0(WORK['b0_root'], certificate, D))
        certified_controls = {(row['start_s'], row['arm']): row for row in certificate['rows']}
    else:
        for arm in ('A1', 'A2'):
            estimates[arm] = WORK['a_replay'](D, arm, WORK['a_fits'][route], observer=observer)
    stages = dict.fromkeys(estimates, 'B0')
    controls, _ = score_condition(D, estimates, stages, WORK['starts'], certified_controls=certified_controls)
    if key[3] == 0:
        parity = {**b0_parity(controls, key, WORK['reference']), 'scope': 'archived_seed0_scores'}
    else:
        parity = dict(scope='regenerated_controls_on_same_seed', score_checks=len(controls),
                      source_audit_sha256=entry['source_audit']['sha256'])
    base = condition_name(key)
    cached, graph_sha, cache_receipt = None, WORK['meta']['git_sha'], None
    for cache in WORK.get('graph_caches', ()):
        cached = load_graph(cache, key, D, STAGES)
        if cached is not None:
            cache_receipt = cache['receipt_sha256']
            break
    if cached is None:
        # Candidate replays receive only observations, controls, geometry, and starting priors.
        online = {k: D[k] for k in ('t', 'pose_id', 'z', 'ds', 'gy', 'dt', 'spec', 'x0', 'P0')}
        traces, audits = {}, []
        for arm in STAGES:
            trace = replay(online, observer, WORK['transition'], WORK['fits'][route], arm)
            traces[arm] = trace
            audits.append(dict(stage=arm, gate=trace.gate_invariance, marg=trace.marginal,
                               observer=trace.observer_evaluations))
    else:
        traces, audits, graph_sha = cached
    for arm in STAGES:
        trace = traces[arm]
        estimates[arm], stages[arm] = trace, arm
        np.savez_compressed(WORK['out'] / 'traces' / f'{arm}_{base}.npz',
                            **WORK['meta'], graph_execution_git_sha=graph_sha, t=D['t'], pose_id=D['pose_id'],
                            **{name: value for name, value in vars(trace).items() if isinstance(value, np.ndarray)})
    rows, guards = score_condition(D, estimates, stages, WORK['starts'], certified_controls=certified_controls)
    result = dict(**label(key), rows=rows, guards=guards, parity=parity, audits=audits,
                  graph_execution_git_sha=graph_sha, reused_graph_receipt_sha256=cache_receipt)
    json_write(WORK['out'] / 'conditions' / f'{base}.json', result, WORK['meta'])
    return result


def write_results(out, complete, metadata, settings, preflight, preflight_path):
    rows = [row for result in complete for row in result['rows']]
    guards = [row for result in complete for row in result['guards']]
    reports = summarize(rows, guards, settings)
    csv_write(out / 'ablation_summary.csv', rows, metadata)
    csv_write(out / 'accurate_state_guard.csv', guards, metadata)
    for name in ('paired_distribution', 'accurate_state_distribution'):
        csv_write(out / f'{name}.csv', reports[name], metadata)
    json_write(out / 'track_b_decision.json', reports['decision'], metadata)
    audits = [{**{k: r[k] for k in ('case', 'channel', 'bias', 'seed')}, **a}
              for r in complete for a in r['audits']]
    gates = [{k: v for k, v in row.items() if k not in ('marg', 'observer')} for row in audits]
    marginal = [{k: v for k, v in row.items() if k != 'gate'} for row in audits]
    gate_pass = all(row['gate']['passed'] for row in gates)
    schur_pass = all(row['marg']['count'] > 0 and row['marg']['min_eigenvalue'] > 0 and
                     row['marg']['count'] == row['marg']['positive_definite'] and
                     row['marg']['nonfinite'] == 0 and row['marg']['asymmetry_max_abs'] <= 1e-12 for row in marginal)
    json_write(out / 'gate_invariance_test.json',
               dict(status='PASS' if gate_pass else 'FAIL', fixed_prior_only=True,
                    conditions=gates, comparisons=sum(row['gate']['comparisons'] for row in gates),
                    bit_differences=sum(row['gate']['bit_differences'] for row in gates),
                    mask_differences=sum(row['gate']['mask_differences'] for row in gates)), metadata)
    json_write(out / 'jacobian_and_marg_audit.json',
               dict(status='PASS' if schur_pass else 'FAIL', core_preflight_sha256=sha(preflight_path),
                    source_preflight_git_sha=preflight['git_sha'], heading_jacobian=preflight['conditions'],
                    source_preflight_covariance_fixture=preflight['synthetic_marginalization'],
                    replay_marginalization=marginal), metadata)
    json_write(out / 'b0_parity.json', dict(status='PASS', conditions=[
        {**{k: r[k] for k in ('case', 'channel', 'bias', 'seed')}, **r['parity']} for r in complete]), metadata)
    return reports['decision'], gate_pass and schur_pass


def admit_extended(path, original, settings, config):
    pinned_hash = settings['paired_input_manifest_sha256']
    if sha(original) != pinned_hash:
        raise ValueError('original seed-0 input lineage mismatch')
    header = read(path)
    receipt_path = path.parent / 'reproduction_receipt.json'
    if (header['original_input_manifest_sha256'] != pinned_hash or
            header['generation_receipt_sha256'] != sha(receipt_path)):
        raise ValueError('extended input receipt lineage mismatch')
    receipt = read(receipt_path)
    if receipt['status'] != 'PASS' or receipt.get('original_input_manifest_sha256') != pinned_hash:
        raise ValueError('missing passed seeded generation proof')
    seeds = settings['final_seeds']
    entries, report = manifest_check(path, {**config, 'seeds': seeds})
    if report['status'] != 'PASS' or header['seeds'] != seeds:
        raise ValueError(f'invalid extended input matrix {report}')
    seed0 = {tuple(row[k] for k in ('case', 'channel', 'bias', 'seed')): row
             for row in read(original)['conditions']}
    if any(entries[k] != row for k, row in seed0.items()):
        raise ValueError('extended input bundle changed frozen seed-0 rows')
    return entries, seed0, receipt_path


def fixed_input_preflight(entries, path, preflight, settings, transition):
    frozen = {(r['case'], r['seed']): r for r in preflight['conditions']}
    fields = ('t', 'pose_id', 'rf_t', 'rf_pose_id', 'gt', 'z', 'R', 'mu_bb', 'mu_mb', 'P0',
              'anchor_xyz', 'robot_z_m')
    for key, entry in sorted(entries.items()):
        case, channel, bias, seed = key
        if seed == 0:
            continue
        base = entries[case, channel, bias, 0]
        with np.load(path.parent / entry['data']['path'], allow_pickle=False) as actual, np.load(
                path.parent / base['data']['path'], allow_pickle=False) as expected:
            if any(not np.array_equal(actual[name], expected[name]) for name in fields):
                raise ValueError(f'changed seed-independent input {key}')
            if channel == 'Native LoS' and bias == 'B0':
                settings_jac = settings['jacobian']
                dr_error = audit_motion(actual, transition, settings_jac['step_rad'])
                if not dr_error < settings_jac['max_abs_error']:
                    raise ValueError(f'DR Jacobian check failed {key}: {dr_error}')
                frozen[case, seed] = {**frozen[case, 0], 'seed': seed,
                                      'heading_jacobian_reused_identical_pose_and_model': True,
                                      'dr_factor_jacobian_max_abs_error': dr_error}
    return {**preflight, 'conditions': [row for _, row in sorted(frozen.items())]}


def longest_first(jobs, seed0, caches):
    """Queue known long Native LoS cases before workers run out of parallel work."""
    duration = {}
    for key in seed0:
        name = condition_name(key)
        for cache in caches:
            paths = [f'traces/{stage}_{name}.npz' for stage in STAGES]
            if all(path in cache['hashes'] for path in paths):
                seconds = 0.
                for path in paths:
                    with np.load(check_file(cache['root'], path, cache['hashes']), allow_pickle=False) as trace:
                        seconds += float(trace['solve_time_ms'].sum()) / 1000
                duration[key] = seconds
                break
    return dict(sorted(jobs.items(), key=lambda item: (item[0][3] != 0,
                       duration.get((*item[0][:3], 0), 0.)), reverse=True))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('inputs', 'reflect', 'track-a', 'preflight', 'out'):
        parser.add_argument(f'--{name}', required=True, type=Path)
    parser.add_argument('--source-lock', type=Path)
    parser.add_argument('--seed-zero-inputs', type=Path,
                        help='Original pinned manifest for a certified five-seed extension')
    parser.add_argument('--b0-certificate', type=Path)
    parser.add_argument('--reuse-graph', type=Path, action='append', default=[])
    parser.add_argument('--reuse-graph-lock', type=Path, action='append', default=[])
    parser.add_argument('--condition-list', type=Path,
                        help='JSON list of condition keys to save as supplemental graph shards')
    parser.add_argument('--workers', type=int, default=1)
    args = parser.parse_args()
    if args.workers < 1:
        parser.error('workers must be positive')
    if len(args.reuse_graph) != len(args.reuse_graph_lock) or (
            args.reuse_graph and (args.source_lock is None or args.b0_certificate is None)):
        parser.error('reusing graph shards requires both locks and a checked B0 certificate')
    if args.seed_zero_inputs is not None and (not args.reuse_graph or args.condition_list is not None):
        parser.error('five-seed evaluation requires the frozen seed-0 graph receipts')
    settings = yaml.safe_load(CONFIG.read_text(encoding='utf-8'))
    source_sha, source_digest = provenance(args.source_lock)
    input_hash = sha(args.inputs)
    if sha(TRACK_A_CONFIG) != settings['track_a_config_yaml_sha256']:
        raise ValueError('changed campaign inputs')
    a_settings = yaml.safe_load(TRACK_A_CONFIG.read_text(encoding='utf-8'))
    generation_receipt = None
    if args.seed_zero_inputs is None:
        if input_hash != settings['paired_input_manifest_sha256']:
            raise ValueError('changed seed-0 campaign inputs')
        entries, admission = manifest_check(args.inputs, a_settings)
        if admission['status'] != 'PASS':
            raise ValueError(f'input preflight failed {admission}')
        seed0, seeds = entries, settings['preflight_seeds']
    else:
        entries, seed0, generation_receipt = admit_extended(args.inputs, args.seed_zero_inputs, settings, a_settings)
        seeds = settings['final_seeds']
    metadata = dict(git_sha=source_sha, config_yaml_sha256=sha(CONFIG), seeds=seeds,
                    paired_input_manifest_sha256=input_hash)
    seed0_meta = {**metadata, 'seeds': settings['preflight_seeds'],
                  'paired_input_manifest_sha256': settings['paired_input_manifest_sha256']}
    reference, a_fits = read_baseline(args.track_a, settings)
    preflight = read(args.preflight)
    if (preflight['status'] != 'PASS_CORE_PREFLIGHT' or
            preflight['paired_input_manifest_sha256'] != seed0_meta['paired_input_manifest_sha256'] or
            preflight['seeds'] != seed0_meta['seeds'] or preflight['step_rad'] != settings['jacobian']['step_rad'] or
            preflight['error_threshold'] != settings['jacobian']['max_abs_error']):
        raise ValueError('mounted observation preflight does not bind to the input')
    jobs = entries
    if args.condition_list is not None:
        keys = [tuple(key) for key in read(args.condition_list)]
        if not keys or len(set(keys)) != len(keys) or not set(keys) <= entries.keys():
            raise ValueError('invalid supplemental condition list')
        jobs = {key: entries[key] for key in keys}
    args.out.mkdir(parents=True, exist_ok=False)
    for subdir in ('conditions', 'traces'):
        (args.out / subdir).mkdir()
    start = datetime.now(timezone.utc).isoformat()
    complete, errors, decision = [], [], {}
    b0_receipt, graph_caches = None, []
    exit_code = 1
    try:
        json_write(args.out / 'time_alignment_audit.json', check_alignment(entries, args.inputs), metadata)
        context = dict(reflect=args.reflect, reference=reference, a_fits=a_fits, input_path=args.inputs,
                       starts=settings['score_start_s'], meta=metadata, out=args.out)
        if args.b0_certificate is not None:
            receipts, b0_receipt = admit_b0(args.b0_certificate, seed0, seed0_meta, args.track_a,
                                           context['starts'], b0_parity, reference)
            context.update(b0_root=args.b0_certificate, b0_receipts=receipts)
        worker_init(context)
        if generation_receipt is not None:
            preflight = fixed_input_preflight(entries, args.inputs, preflight, settings, WORK['transition'])
        else:
            calibration_data = {k: bind_condition(args.inputs, k, e)[0] for k, e in entries.items() if k[2] == 'B0'}
        fits, selected = {}, {}
        for route in settings['routes']:
            if generation_receipt is None:
                development = [data for k, data in calibration_data.items() if k[0].split('_')[0] != route]
                fits[route], audit = fit_loro(route, development, WORK['observer'], WORK['transition'],
                                             settings, source_range_offset())
            else:
                # Validate all cached sources and frozen fold hashes below before launching workers.
                fold_name = f'loro_{route}.json'
                fold_path = args.reuse_graph[0] / fold_name
                previous = read(args.reuse_graph[0] / 'delivery_manifest.json')
                if sha(fold_path) != previous['output_sha256'][fold_name]:
                    raise ValueError(f'changed frozen fold {route}')
                audit = read(fold_path)
                audit = {k: v for k, v in audit.items() if k not in metadata}
                audit['frozen_fold_sha256'] = sha(fold_path)
                fit = audit['selected']
                fits[route] = SolverConfig(**{**fit, 'dr_covariance': np.asarray(fit['dr_covariance'])})
            json_write(args.out / f'loro_{route}.json', audit, metadata)
            selected[route] = audit['selected']
            print(f'{route} LORO frozen: {audit["selected"]}', flush=True)
        WORK['fits'] = context['fits'] = fits
        graph_caches = [admit_graph(root, lock, args.source_lock, seed0_meta, selected)
                        for root, lock in zip(args.reuse_graph, args.reuse_graph_lock, strict=True)]
        if generation_receipt is not None:
            jobs = longest_first(jobs, seed0, graph_caches)
        context['graph_caches'] = graph_caches
        WORK.update(context)
        if args.workers == 1:
            for key, entry in sorted(jobs.items()):
                complete.append(evaluate(key, entry))
        else:
            method = 'spawn' if sys.platform == 'win32' else 'fork'
            initialize = worker_init if method == 'spawn' else None
            initargs = (context,) if initialize else ()
            with ProcessPoolExecutor(max_workers=args.workers, mp_context=multiprocessing.get_context(method),
                                     initializer=initialize, initargs=initargs) as pool:
                future_keys = {pool.submit(evaluate, key, entry): key for key, entry in jobs.items()}
                for future in as_completed(future_keys):
                    key = future_keys[future]
                    try:
                        complete.append(future.result())
                    except Exception:
                        errors.append({**label(key), 'error': traceback.format_exc()})
                        print(errors[-1]['error'], flush=True)
                    print(f'{len(complete)}/{len(jobs)} complete, {len(errors)} failed: {key}', flush=True)
        if len(complete) != len(jobs):
            raise RuntimeError(f'incomplete campaign {len(complete)}/{len(jobs)}')
        complete.sort(key=lambda row: (row['case'], row['channel'], row['bias'], row['seed']))
        if args.condition_list is None:
            decision, passed = write_results(args.out, complete, metadata, settings, preflight, args.preflight)
            if not passed:
                raise RuntimeError('graph numerical audit failed')
        else:
            decision = dict(track_transition='SUPPLEMENTAL_GRAPH_SHARDS')
        exit_code = 0
    except Exception:
        errors.append(dict(error=traceback.format_exc()))
        raise
    finally:
        transition = ('SEED0_COMPLETE_AWAITING_SEEDS_1_TO_4' if exit_code == 0 else 'INCOMPLETE_EVALUATION')
        json_write(args.out / 'delivery_manifest.json', dict(
            question=settings['question'], role='IMPLEMENTER_SELF_CHECK', governance=settings['governance'],
            command=sys.argv, source_lock_sha256=source_digest, python=platform.python_version(),
            numpy=np.__version__, scipy=scipy.__version__, started_utc=start,
            finished_utc=datetime.now(timezone.utc).isoformat(), exit_code=exit_code,
            expected_conditions=len(jobs), completed_conditions=len(complete), matrix_conditions=len(entries),
            seed_extension_receipt_sha256=sha(generation_receipt) if generation_receipt else None,
            original_input_manifest_sha256=seed0_meta['paired_input_manifest_sha256'],
            canonical_b0=b0_receipt,
            reused_graph=[dict(receipt_sha256=cache['receipt_sha256'], git_sha=cache['git_sha'],
                               conditions=sum(result['reused_graph_receipt_sha256'] == cache['receipt_sha256']
                                              for result in complete))
                          for cache in graph_caches],
            missing_adoption_seeds=sorted(set(settings['final_seeds']) - set(metadata['seeds'])),
            track_transition=decision.get('track_transition', transition) if exit_code == 0 else transition,
            errors=errors,
            output_sha256={p.relative_to(args.out).as_posix(): sha(p) for p in sorted(args.out.rglob('*')) if p.is_file()}),
                   metadata)
    return exit_code


if __name__ == '__main__':
    sys.exit(main())
