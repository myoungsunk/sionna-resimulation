"""Run the declared Track A matrix after validating the paired input bundle."""

import argparse
from concurrent.futures import ProcessPoolExecutor
import csv
from dataclasses import replace
from datetime import datetime, timezone
from functools import partial
import hashlib
from itertools import product
import json
import os
from pathlib import Path
import platform
import subprocess
import sys

import numpy as np
import yaml

from calibration import fit_loro
from metrics import acceptance, accurate_guard, audit_alignment, paired_summary, score
from replay import Replay, gate_invariance, run_variant


HERE = Path(__file__).resolve().parent
CONFIG = HERE / 'track_a.yaml'


def sha(path):
    with open(path, 'rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def git(args):
    return subprocess.check_output(['git', '-C', HERE, *args], text=True).strip()


def provenance(config):
    tracked = [p.name for p in HERE.glob('*.py')] + [CONFIG.name, 'legacy_sources.sha256']
    git(['ls-files', '--error-unmatch', *tracked])
    subprocess.run(['git', '-C', HERE, 'diff', '--quiet', 'HEAD', '--', *tracked], check=True)
    return dict(git_sha=git(['rev-parse', 'HEAD']), config_yaml_sha256=sha(CONFIG), seeds=config['seeds'])


def json_scalar(value):
    if isinstance(value, np.bool_):
        return bool(value)
    if isinstance(value, np.integer):
        return int(value)
    if isinstance(value, np.floating):
        return float(value)
    raise TypeError(f'Unsupported JSON value: {type(value).__name__}')


def json_write(path, data, meta):
    path.write_text(json.dumps({**meta, **data}, indent=2, allow_nan=False, default=json_scalar) + '\n',
                    encoding='utf-8')


def csv_write(path, rows, meta):
    fields = list(dict.fromkeys([*meta, *(key for row in rows for key in row)]))
    with path.open('x', encoding='utf-8', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows({**meta, **row} for row in rows)


def load_runtime(reflect):
    """Import byte-pinned legacy code staged by the original fetch procedure."""
    root = Path(reflect).resolve()
    ds = root / 'legacy/research/DS_MASK_CAUSAL_X1_X2_20261026'
    folder = ds / 'mbvar_premodel_diag_20261029/code'
    required = [folder / 'diag_mbvar.py', ds / 'pol_bias_model/exp_pb.py', ds / 'reflect_model/common.py']
    if not all(path.is_file() for path in required):
        raise FileNotFoundError(f'incomplete legacy runtime: {required}')
    lock = HERE / 'legacy_sources.sha256'
    for line in lock.read_text(encoding='utf-8').splitlines():
        digest, rel = line.split(maxsplit=1)
        if sha(root / rel) != digest:
            raise ValueError(f'frozen runtime mismatch {rel}')
    os.environ['REFLECT_ROOT'] = str(root)
    sys.path.insert(0, str(folder))
    import diag_mbvar as legacy
    return legacy


def source_range_offset():
    # The forensic OFF convention is opposite to the observer's signed B_OLD.
    from source_model import B_OLD
    return B_OLD


def expected_keys(config):
    geometry = [f'{r}_a{a}_m{m}' for r, a, m in product(config['routes'], config['anchors'], config['mounts_deg'])]
    return set(product(geometry, config['channels'], config['biases'], config['seeds']))


def manifest_check(path, config):
    if not path.is_file():
        return {}, dict(status='BLOCKED', missing_manifest=str(path), expected_conditions=len(expected_keys(config)))
    entries, problems = {}, []
    for row in json.loads(path.read_text(encoding='utf-8'))['conditions']:
        previous_errors = len(problems)
        key = (row['case'], row['channel'], row['bias'], row['seed'])
        if key in entries:
            problems.append(dict(duplicate=key))
        entries[key] = row
        for name in ('data', 'a0', 'source_audit'):
            info = row.get(name)
            if not info:
                problems.append(dict(condition=key, asset=name, error='missing source binding'))
                continue
            item = path.parent / info['path']
            if not item.is_file() or sha(item) != info['sha256']:
                problems.append(dict(condition=key, asset=name, error='absent or SHA-256 mismatch'))
        if len(problems) == previous_errors:
            try:
                source_audit(path, key, row, config)
            except (OSError, ValueError, KeyError, TypeError) as error:
                problems.append(dict(condition=key, asset='source_audit', error=str(error)))
    expected = expected_keys(config)
    missing, extra = sorted(expected - entries.keys()), sorted(entries.keys() - expected)
    return entries, dict(status='PASS' if not (missing or extra or problems) else 'BLOCKED',
                         expected_conditions=len(expected), supplied_conditions=len(entries),
                         missing_conditions=missing, extra_conditions=extra, input_errors=problems)


def source_audit(path, key, row, config):
    """Require prior parity and original packet-binding receipts for the exact bundle bytes."""
    book = json.loads((path.parent / row['source_audit']['path']).read_text(encoding='utf-8'))
    if tuple(book['condition']) != key or book['data_sha256'] != row['data']['sha256'] or book['a0_sha256'] != row['a0']['sha256']:
        raise ValueError('source audit is for a different condition or file')
    audit = book['alignment']
    if (audit['status'] != 'PASS' or not audit['observation_rows_verified_against_rf'] or
            not audit['control_rows_verified_against_dr'] or audit['one_step_shift_detected'] is not True or
            not audit['rf_original_sha256'] or not audit['dr_original_sha256']):
        raise ValueError('independent RF and DR packet bindings are missing')
    arms = ('BB_ORIG', 'S4', 'DR') if key[1] == 'Full' else ('R0', 'S4', 'DR')
    sources = {'BB_ORIG': config['bb_orig_source_sha'], 'S4': config['s4_source_sha'], 'DR': config['s4_source_sha'],
               'R0': config['r0_source_sha']}
    for arm in arms:
        check = book['control_parity'][arm]
        archive_or_recipe = check.get('original_trace_sha256') or check.get('verified_baseline_recipe_sha256')
        if (not sources[arm] or check['status'] != 'PASS' or check['source_sha'] != sources[arm] or
                not archive_or_recipe or
                not 0 <= check['state_max_abs'] < 1e-7 or not 0 <= check['covariance_max_abs'] < 1e-8 or
                check['mask_mismatches'] != 0 or (arm != 'DR' and not 0 <= check['nis_max_abs'] < 1e-7)):
            raise ValueError(f'unverified A0 control {arm}')
    if key[1] == 'Full' and set(book['donor_training_routes']) != set(config['routes']) - {key[0].split('_')[0]}:
        raise ValueError('evaluation MB donor is missing its route-excluded training provenance')


def bind_condition(path, key, entry):
    case, channel, bias, seed = key
    with np.load(path.parent / entry['data']['path'], allow_pickle=False) as data:
        D = dict(data)
    alignment = audit_alignment(D['t'], D['pose_id'], D['rf_t'], D['rf_pose_id'], D['dt'])
    D['mu'] = dict(BB=D.pop('mu_bb'), MB=D.pop('mu_mb'))
    D['spec'] = dict(anchor=D.pop('anchor_xyz'), robot_z_m=float(D.pop('robot_z_m')),
                     mount_deg=float(case.rsplit('_m', 1)[1]))
    D['anchor'] = D['spec']['anchor'][:2]
    D.update(case=case, channel=channel, bias=bias, seed=seed)
    n = len(D['t'])
    shapes = dict(z=(n, 2), R=(n, 2, 2), ds=(n,), gy=(n,), x0=(4,), P0=(4, 4))
    if any(D[name].shape != shape for name, shape in shapes.items()) or D['gt'].shape not in ((n, 3), (n, 4)):
        raise ValueError(f'invalid replay data shapes {key}')
    refs = {}
    with np.load(path.parent / entry['a0']['path'], allow_pickle=False) as book:
        if not np.array_equal(book['t'], D['t']) or not np.array_equal(book['pose_id'], D['pose_id']):
            raise ValueError(f'A0 key mismatch {key}')
        arms = ('BB_ORIG', 'S4', 'DR') if channel == 'Full' else ('R0', 'S4', 'DR')
        for name in arms:
            fields = [book[f'{name}_{field}'] for field in ('X', 'P', 'range_used', 'pol_used', 'pol_nis', 'pol_residual')]
            if [field.shape for field in fields] != [(n, 4), (n, 4, 4), (n,), (n,), (n,), (n,)]:
                raise ValueError(f'A0 shape mismatch {key} {name}')
            refs[name] = Replay(*fields)
    return D, refs, alignment


def legacy_check(D, refs, legacy, model):
    """Validate BB_ORIG recursion against the supplied independently frozen trace."""
    if D['channel'] != 'Full':
        return None
    X, P, L = legacy.run(D, 'BB', 'orig', 'self', model=model)
    bb = refs['BB_ORIG']
    dx = float(np.max(np.abs(X - bb.X)))
    dp = float(np.max(np.abs(P - bb.P)))
    dn = float(np.nanmax(np.abs(L['nis'] - bb.pol_nis)))
    mismatches = int(np.count_nonzero(L['used'] != bb.pol_used))
    if dx >= 1e-10 or dp >= 1e-10 or dn >= 1e-10 or mismatches:
        raise ValueError(f"BB_ORIG parity failed {D['case']} {D['bias']}: {dx=}, {dp=}, {dn=}, {mismatches=}")
    return dict(state_max_abs=dx, covariance_max_abs=dp, joint_nis_max_abs=dn, mask_mismatches=mismatches)


def replay_fold(route, entries, path, out, config, meta, reflect):
    legacy = load_runtime(reflect)
    model = legacy.C.base_model()
    run = partial(run_variant, predict=legacy.C.predict_one, observer=model, offset=source_range_offset(),
                  hand=legacy.HAND, joint_cutoff=legacy.GATE)
    rows, guards, timing, parity, invariance = [], [], [], [], []
    conditions = {}
    for key, entry in sorted(entries.items()):
        D, refs, alignment = bind_condition(path, key, entry)
        conditions[key] = D, refs
        if not key[0].startswith(route + '_'):
            continue
        label = dict(zip(('case', 'channel', 'bias', 'seed'), key))
        timing.append({**label, **alignment})
        check = legacy_check(D, refs, legacy, model)
        if check is not None:
            parity.append({**label, **check})
    development = [(D, refs['DR']) for key, (D, refs) in conditions.items()
                   if not key[0].startswith(route + '_') and key[1] == 'Full']
    print(f'{route} baseline parity passed. Fitting the route-excluded development set.', flush=True)
    a2, a3, decision = fit_loro(route, development, model, config, run)
    json_write(out / f'loro_{route}.json', dict(fold=decision), meta)
    print(f'{route} fit complete. Replaying held-out conditions.', flush=True)
    spatial_control = replace(a3, d_corr=0., theta_corr=0.)
    for key, (D, refs) in conditions.items():
        if not key[0].startswith(route + '_'):
            continue
        label = dict(zip(('case', 'channel', 'bias', 'seed'), key))
        _, _, priors = legacy.run(D, 'MB', 'var', 'self', model=model)
        check = gate_invariance(D, priors, model, a2, legacy.GATE)
        if not check['passed']:
            raise ValueError(f'A1 same-prior invariance failed {key}')
        invariance.append({**label, **check})
        estimates = {**refs, 'A1': run(D, 'A1', a2), 'A2': run(D, 'A2', a2), 'A3': run(D, 'A3', a3)}
        estimates['A3_spatial_control'] = (run(D, 'A3', spatial_control) if spatial_control != a3 else estimates['A3'])
        for start in config['score_start_s']:
            scores = {arm: score(D, trace, start) for arm, trace in estimates.items()}
            for arm, stats in scores.items():
                row = {**label, 'start_s': start, 'stage': arm if arm.startswith('A') else 'A0',
                       'arm': arm, **stats}
                comparators = {*refs, 'A3_spatial_control'} if arm == 'A3' else refs
                for ref in sorted(comparators):
                    for name, column in (('h', 'heading_rmse_deg'), ('xy', 'xy_rmse_m'),
                                         ('bias_rmse', 'bias_rmse_deg_s')):
                        denominator = scores[ref][column]
                        row[f'{name}_ratio_{ref}'] = stats[column] / denominator if denominator else None
                    if arm.startswith('A'):
                        guard = accurate_guard(D, estimates[ref], estimates[arm], start)
                        guards.append({**label, 'start_s': start, 'stage': arm, 'control': ref, **guard})
                rows.append(row)
        if key[1] == 'Full':
            # Keep the failure times available for the user-specified Track B transition.
            trace = estimates['A3']
            np.savez_compressed(out / ('A3_' + '_'.join(map(str, key)) + '.npz'),
                                **meta, t=D['t'], pose_id=D['pose_id'], **vars(trace))
    print(f'{route} held-out replay complete.', flush=True)
    return dict(rows=rows, guards=guards, timing=timing, parity=parity, decision=decision, invariance=invariance)


def fold_runs(entries, path, out, config, meta, reflect, workers):
    run = partial(replay_fold, entries=entries, path=path, out=out, config=config, meta=meta, reflect=reflect)
    if workers == 1:
        results = list(map(run, config['routes']))
    else:
        with ProcessPoolExecutor(max_workers=min(workers, len(config['routes']))) as pool:
            results = list(pool.map(run, config['routes']))
    rows, guards, timing, parity, invariance = (
        [row for result in results for row in result[name]]
        for name in ('rows', 'guards', 'timing', 'parity', 'invariance'))
    json_write(out / 'loro_folds.json', dict(folds=[result['decision'] for result in results]), meta)
    json_write(out / 'time_alignment_audit.json', dict(status='PASS', conditions=timing), meta)
    json_write(out / 'baseline_parity.json', dict(status='PASS', bb_orig_local_replay=parity,
               control_and_packet_receipts=[entry['source_audit'] for entry in entries.values()]), meta)
    json_write(out / 'gate_invariance_test.json', dict(status='PASS', fixed_prior_only=True, conditions=invariance), meta)
    csv_write(out / 'ablation_summary.csv', rows, meta)
    csv_write(out / 'accurate_state_guard.csv', guards, meta)
    pairs = {}
    for row in rows:
        for column, value in row.items():
            if '_ratio_' in column and value is not None:
                group = (row['channel'], row['case'].rsplit('_m', 1)[1], row['start_s'], row['arm'], column)
                pairs.setdefault(group, []).append(value)
    summary = [dict(zip(('channel', 'mount_deg', 'start_s', 'arm', 'ratio'), group), **paired_summary(values))
               for group, values in sorted(pairs.items())]
    csv_write(out / 'paired_distribution.csv', summary, meta)
    decision = acceptance([row for row in rows if row['stage'] == 'A3' and row['start_s'] == 30])
    json_write(out / 'track_a_decision.json', decision, meta)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--manifest', type=Path, required=True)
    parser.add_argument('--reflect', type=Path)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--preflight', action='store_true')
    parser.add_argument('--workers', type=int, default=1, help='Independent outer LORO folds to run concurrently')
    args = parser.parse_args()
    if args.workers < 1:
        parser.error('--workers must be positive')
    if not args.preflight and args.reflect is None:
        parser.error('--reflect is required for replay')
    config = yaml.safe_load(CONFIG.read_text(encoding='utf-8'))
    meta = provenance(config)
    args.out.mkdir(parents=True, exist_ok=False)
    started = datetime.now(timezone.utc).isoformat()
    manifest_hash = sha(args.manifest) if args.manifest.is_file() else None
    exit_code, failure = 1, None
    try:
        entries, status = manifest_check(args.manifest, config)
        json_write(args.out / 'preflight.json', status, meta)
        if status['status'] != 'PASS':
            exit_code = 2
            return exit_code
        if not args.preflight:
            fold_runs(entries, args.manifest, args.out, config, meta, args.reflect, args.workers)
        exit_code = 0
        return exit_code
    except Exception as error:
        failure = repr(error)
        raise
    finally:
        json_write(args.out / 'run_manifest.json', dict(manifest_sha256=manifest_hash, command=sys.argv,
                   python=platform.python_version(), numpy=np.__version__, started_utc=started,
                   finished_utc=datetime.now(timezone.utc).isoformat(), exit_code=exit_code, failure=failure,
                   output_sha256={p.name: sha(p) for p in sorted(args.out.iterdir()) if p.is_file()}), meta)


if __name__ == '__main__':
    sys.exit(main())
