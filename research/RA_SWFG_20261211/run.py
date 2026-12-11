"""Run the frozen 96-condition seed-0 RA-SWFG ablation and write evidence."""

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

from research.DRSD_EKF_20261211.metrics import score
from research.RA_SWFG_20261211.preflight import (
    TRACK_A_CONFIG, bind_condition, git, json_write, load_runtime, manifest_check,
    sha, source_range_offset,
)
from research.RA_SWFG_20261211.recovery import (
    admit_b0, admit_v2, check_file, check_metadata, condition_name, load_b0, load_v2_control,
)
from research.RA_SWFG_20261211.report import score_condition, summarize
from research.RA_SWFG_20261211.sliding import STAGES, SolverConfig, replay
from run_track_a import audit_alignment, csv_write
from replay import run_variant
from update import UpdateConfig


HERE = Path(__file__).resolve().parent
CONFIG = HERE / 'track_b.yaml'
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


def read_physical_variances(path, settings):
    if sha(path) != settings['physical_variance_sha256']:
        raise ValueError('changed physical-variance source')
    data = read(path)
    if (data['git_sha'] != settings['physical_variance_git_sha'] or
            data['paired_input_manifest_sha256'] != settings['paired_input_manifest_sha256'] or
            data['seeds'] != settings['preflight_seeds']):
        raise ValueError('unexpected physical-variance lineage')
    for route in settings['routes']:
        fold = data['folds'][route]
        if fold['holdout'] != route or set(fold['development_routes']) != set(settings['routes']) - {route}:
            raise ValueError(f'incorrect physical-variance development routes for {route}')
    return {route: data['folds'][route]['values'] for route in settings['routes']}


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


def frozen_fits(cache, settings, physical, out, metadata):
    fits = {}
    joint = dict(settings['joint'])
    joint['yaw_step_rad'] = float(np.deg2rad(joint.pop('yaw_step_deg')))
    joint['bias_step_rad_s'] = float(np.deg2rad(joint.pop('bias_step_deg_s')))
    joint['pol_relinearize_rad'] = float(np.deg2rad(joint.pop('pol_relinearize_deg')))
    for route in settings['routes']:
        relative = f'loro_{route}.json'
        fold = read(check_file(cache['root'], relative, cache['hashes']))
        check_metadata(fold, cache['metadata'])
        if (fold['held_out_route'] != route or set(fold['development_routes']) != set(settings['routes']) - {route}
            or fold['physical_variance_source_sha256'] != settings['physical_variance_sha256']):
            raise ValueError(f'wrong frozen LORO development provenance {route}')
        selected = dict(fold['selected'])
        if any(selected[name] != physical[route][original]
               for name, original in (('s_nom', 'R_s_nom'), ('r_nom', 'R_r_nom'))):
            raise ValueError(f'mismatched physical nominal variances {route}')
        del selected['anchor_iter']
        selected.update(joint)
        fold = {name: value for name, value in fold.items() if name not in metadata}
        fits[route] = SolverConfig(**selected)
        json_write(out / relative, {**fold, 'selected': selected, 'fit_source': 'frozen_v2_loro',
                   'source_fold_sha256': cache['hashes'][relative]}, metadata)
    return fits


def v2_parity(D, estimate, rows):
    differences = []
    for row in rows:
        observed = score(D, estimate, row['start_s'])
        for key, value in observed.items():
            expected = row[key]
            if value is None and expected is None:
                continue
            if value is None or expected is None or abs(value - expected) > 1e-12:
                raise ValueError(f'B1_v2 score mismatch {D["case"]} {D["bias"]} {row["start_s"]} {key}')
            differences.append(abs(value - expected))
    return dict(score_checks=len(differences), max_abs_error=max(differences))


def evaluate(key, entry):
    D, estimates, _ = bind_condition(WORK['input_path'], key, entry)
    route = key[0].split('_')[0]
    observer = WORK['observer']
    certified_controls = None
    if WORK.get('b0_root') is not None:
        certificate = WORK['b0_receipts'][key]
        estimates.update(load_b0(WORK['b0_root'], certificate, D))
        certified_controls = {(row['start_s'], row['arm']): row for row in certificate['rows']}
    else:
        for arm in ('A1', 'A2'):
            estimates[arm] = WORK['a_replay'](D, arm, WORK['a_fits'][route], observer=observer)
    stages = dict.fromkeys(estimates, 'B0')
    controls, _ = score_condition(D, estimates, stages, WORK['starts'], certified_controls=certified_controls)
    parity = b0_parity(controls, key, WORK['reference'])
    b1, b1_rows = load_v2_control(WORK['v2_cache'], key, D)
    parity['B1_v2'] = v2_parity(D, b1, b1_rows)
    estimates['B1_v2'], stages['B1_v2'] = b1, 'B0'
    certified_controls.update({(row['start_s'], 'B1_v2'): row for row in b1_rows})
    base = condition_name(key)
    graph_sha = WORK['meta']['git_sha']
    online = {k: D[k] for k in ('t', 'pose_id', 'z', 'ds', 'gy', 'dt', 'spec', 'x0', 'P0')}
    traces, audits = {}, []
    for arm in STAGES:
        trace = replay(online, observer, WORK['transition'], WORK['fits'][route], arm)
        diagnostics = trace.observer_evaluations
        fit = WORK['fits'][route]
        if (diagnostics['max_accepted_yaw_step_rad'] > fit.yaw_step_rad + 1e-15 or
                diagnostics['max_accepted_bias_step_rad_s'] > fit.bias_step_rad_s + 1e-15):
            raise ValueError(f'accepted LM step exceeds trust region: {key} {arm}')
        traces[arm] = trace
        audits.append(dict(stage=arm, gate=trace.gate_invariance, marg=trace.marginal, observer=diagnostics))
    for arm in STAGES:
        trace = traces[arm]
        estimates[arm], stages[arm] = trace, arm
        np.savez_compressed(WORK['out'] / 'traces' / f'{arm}_{base}.npz',
                            **WORK['meta'], graph_execution_git_sha=graph_sha, t=D['t'], pose_id=D['pose_id'],
                            **{name: value for name, value in vars(trace).items() if isinstance(value, np.ndarray)})
    rows, guards = score_condition(D, estimates, stages, WORK['starts'], certified_controls=certified_controls)
    result = dict(**label(key), rows=rows, guards=guards, parity=parity, audits=audits,
                  graph_execution_git_sha=graph_sha)
    json_write(WORK['out'] / 'conditions' / f'{base}.json', result, WORK['meta'])
    return result


def write_results(out, complete, metadata, settings, preflight, preflight_path, v2_ablation_columns):
    rows = [row for result in complete for row in result['rows']]
    guards = [row for result in complete for row in result['guards']]
    audits = [{**{k: r[k] for k in ('case', 'channel', 'bias', 'seed')}, **a}
              for r in complete for a in r['audits']]
    gates = [{k: v for k, v in row.items() if k not in ('marg', 'observer')} for row in audits]
    marginal = [{k: v for k, v in row.items() if k != 'gate'} for row in audits]
    gate_pass = all(row['gate']['passed'] for row in gates)
    schur_pass = all(row['marg']['count'] > 0 and row['marg']['min_eigenvalue'] > 0 and
                     row['marg']['count'] == row['marg']['positive_definite'] and
                     row['marg']['nonfinite'] == 0 and row['marg']['asymmetry_max_abs'] <= 1e-12 for row in marginal)
    reports = summarize(rows, guards, settings, numerical_audits_passed=gate_pass and schur_pass)
    columns = dict.fromkeys(name for name in v2_ablation_columns if name not in metadata)
    csv_write(out / 'ablation_summary.csv', [{**columns, **row} for row in rows], metadata)
    csv_write(out / 'accurate_state_guard.csv', guards, metadata)
    for name in ('paired_distribution', 'accurate_state_distribution'):
        csv_write(out / f'{name}.csv', reports[name], metadata)
    json_write(out / 'track_b_decision.json', reports['decision'], metadata)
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


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('inputs', 'reflect', 'track-a', 'preflight', 'physical-variances', 'out', 'b0-certificate', 'track-b-v2'):
        parser.add_argument(f'--{name}', required=True, type=Path)
    parser.add_argument('--source-lock', type=Path)
    parser.add_argument('--condition-list', type=Path,
                        help='JSON list of condition keys to save as supplemental graph shards')
    parser.add_argument('--workers', type=int, default=1)
    args = parser.parse_args()
    if args.workers < 1:
        parser.error('workers must be positive')
    settings = yaml.safe_load(CONFIG.read_text(encoding='utf-8'))
    source_sha, source_digest = provenance(args.source_lock)
    input_hash = sha(args.inputs)
    if input_hash != settings['paired_input_manifest_sha256'] or sha(TRACK_A_CONFIG) != settings['track_a_config_yaml_sha256']:
        raise ValueError('changed campaign inputs')
    metadata = dict(git_sha=source_sha, config_yaml_sha256=sha(CONFIG), seeds=settings['preflight_seeds'],
                    paired_input_manifest_sha256=input_hash)
    reference, a_fits = read_baseline(args.track_a, settings)
    physical = read_physical_variances(args.physical_variances, settings)
    preflight = read(args.preflight)
    if (preflight['status'] != 'PASS_CORE_PREFLIGHT' or preflight['paired_input_manifest_sha256'] != input_hash or
            preflight['seeds'] != metadata['seeds'] or preflight['git_sha'] != metadata['git_sha'] or
            preflight['config_yaml_sha256'] != metadata['config_yaml_sha256'] or
            preflight['step_rad'] != settings['jacobian']['step_rad'] or
            preflight['error_threshold'] != settings['jacobian']['max_abs_error']):
        raise ValueError('mounted observation preflight does not bind to the input')
    entries, admission = manifest_check(args.inputs, yaml.safe_load(TRACK_A_CONFIG.read_text(encoding='utf-8')))
    if admission['status'] != 'PASS' or sorted({k[3] for k in entries}) != metadata['seeds']:
        raise ValueError(f'input preflight failed {admission}')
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
    b0_receipt, v2_cache = None, None
    exit_code = 1
    try:
        json_write(args.out / 'time_alignment_audit.json', check_alignment(entries, args.inputs), metadata)
        context = dict(reflect=args.reflect, reference=reference, a_fits=a_fits, input_path=args.inputs,
                       starts=settings['score_start_s'], meta=metadata, out=args.out)
        if sha(args.b0_certificate / 'b0_certificate.json') != settings['b0_certificate_sha256']:
            raise ValueError('changed canonical B0 certificate')
        b0_metadata = {**metadata, 'config_yaml_sha256': settings['v1_config_yaml_sha256']}
        receipts, b0_receipt = admit_b0(args.b0_certificate, entries, b0_metadata, args.track_a,
                                       context['starts'], b0_parity, reference)
        context.update(b0_root=args.b0_certificate, b0_receipts=receipts)
        worker_init(context)
        v2_cache = admit_v2(args.track_b_v2, entries, metadata, settings)
        v2_ablation = check_file(v2_cache['root'], 'ablation_summary.csv', v2_cache['hashes'])
        with v2_ablation.open(encoding='utf-8', newline='') as stream:
            v2_ablation_columns = next(csv.reader(stream))
        context.update(v2_cache=v2_cache, fits=frozen_fits(v2_cache, settings, physical, args.out, metadata))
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
            decision, passed = write_results(args.out, complete, metadata, settings, preflight, args.preflight,
                                             v2_ablation_columns)
            if not passed:
                raise RuntimeError('graph numerical audit failed')
        else:
            decision = dict(track_transition='SUPPLEMENTAL_GRAPH_SHARDS')
        exit_code = 0
    except Exception:
        errors.append(dict(error=traceback.format_exc()))
        raise
    finally:
        transition = 'STOP_TRACK_B_V3_DIAGNOSE'
        json_write(args.out / 'delivery_manifest.json', dict(
            question=settings['question'], role='IMPLEMENTER_SELF_CHECK', governance=settings['governance'],
            command=sys.argv, source_lock_sha256=source_digest, python=platform.python_version(),
            numpy=np.__version__, scipy=scipy.__version__, started_utc=start,
            finished_utc=datetime.now(timezone.utc).isoformat(), exit_code=exit_code,
            expected_conditions=len(jobs), completed_conditions=len(complete), matrix_conditions=len(entries),
            canonical_b0=b0_receipt,
            v1_execution_git_sha=settings['v1_execution_git_sha'],
            physical_variance_source_sha256=settings['physical_variance_sha256'],
            v2_frozen_baseline=dict(git_sha=settings['v2_execution_git_sha'],
                                    receipt_sha256=v2_cache['receipt_sha256']) if v2_cache else None,
            missing_adoption_seeds=sorted(set(settings['final_seeds']) - set(metadata['seeds'])),
            track_transition=decision.get('track_transition', transition) if exit_code == 0 else transition,
            errors=errors,
            output_sha256={p.relative_to(args.out).as_posix(): sha(p) for p in sorted(args.out.rglob('*')) if p.is_file()}),
                   metadata)
    return exit_code


if __name__ == '__main__':
    sys.exit(main())
